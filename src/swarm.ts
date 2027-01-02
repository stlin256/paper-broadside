import type { Palette } from "./hero-particles";
import { animateVisible, compact, reduced, seconds } from "./particle-motion";
import { canvasRatio } from "./particle-budget";
import { routes, type JourneyView } from "./swarm-location";
import { filters, revealResults } from "./swarm-filters";
import { createLibraryNavigator } from "./swarm-interaction.mjs";
import { textIndex } from "./swarm-index";
import { openAtlas } from "./swarm-intro";
import { breakdown } from "./journey-layout";
import { createJourney } from "./swarm-journey";
import { enterZoom, fieldCamera, wheelZoom } from "./field-camera";
import { fieldIcon, subjects } from "./field-shapes";
import {
  layout,
  byIssue,
  issueStyle,
  type Group,
  type Item,
} from "./swarm-layout";

type Point = { x: number; y: number };
const clamp = (value: number, limit: number) =>
  Math.max(-limit, Math.min(limit, value));

export function swarm(container: HTMLElement) {
  const dialog = container instanceof HTMLDialogElement ? container : undefined;
  const isOpen = () => !dialog || dialog.open;
  const {
    readRoute,
    pushView,
    visitStep,
    previousStep,
    replaceView,
    leaveView,
  } = routes(!dialog);
  const results = container.querySelector<HTMLElement>(".library-results");
  const rows = [
    ...container.querySelectorAll<HTMLElement>("[data-swarm-item]"),
  ];
  let records: Item[] | undefined = results
    ? rows.map((row) => ({
        ...JSON.parse(row.dataset.swarmItem!),
        text: "",
      }))
    : undefined;
  const loadText = records
    ? textIndex(container.dataset.url!, records)
    : () => undefined;
  const find = (selector: string) =>
    container.querySelector<HTMLElement>(selector)!;
  const canvas = container.querySelector<HTMLCanvasElement>(".viewport")!;
  const ctx = canvas.getContext("2d")!;
  // Leave the site's header live. Only the content covered by the explorer
  // is inert, so navigation, theme and the Star button remain interactive.
  const page = [
    ...document.querySelectorAll<HTMLElement>("body > main, body > footer"),
  ];
  const trigger = document.querySelector<HTMLButtonElement>(".swarm-trigger");
  const tabs = [
    ...container.querySelectorAll<HTMLButtonElement>("[data-mode]"),
  ];
  const list = find(".groups");
  const unavailable = find(".unavailable");
  const reset = find(".reset");
  const journey = createJourney(
    container,
    loadText,
    (key, step, id, within) => visitStep(mode, key, step, id, within),
    previousStep,
    () => leaveView(false),
  );
  const enter = journey.enter;
  let palette: Palette | undefined;
  const gallery = find(".gallery");
  const summary = find(".field-summary");
  const atlas = find(".atlas");
  const home = fieldCamera(gallery, find(".fit-fields"));
  const icons: ReturnType<typeof fieldIcon>[] = [];
  let fields: Group[] = [],
    issues: Group[] = [];
  let mode = "fields";
  const inFields = () => mode === "fields" || mode === "arxiv";
  let query = "";
  const search = container.querySelector<HTMLFormElement>(".case-search")!;
  const filter = filters(
    search,
    loadText,
    (value, animate) => {
      if (value === query) return;
      replaceView(mode, "", 0, undefined, value);
      switchMode(mode, animate);
      if (animate && results) revealResults(results);
    },
    () => {
      if (results) chooseMode("list");
    },
  );
  let diagram: ReturnType<typeof layout> | undefined;
  let hover = -1,
    loading = false;
  let w = 0,
    h = 0,
    fit = 1,
    ratio = 1;
  let zoom = 1,
    tx = 0,
    ty = 0;
  let zoomAnchor: Point | undefined;
  let animation = 0;
  let opening = false;
  let endIntro: (() => void) | undefined;

  function draw() {
    if (!isOpen() || mode !== "cases" || !diagram) return;
    ctx.resetTransform();
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const scale = zoom * fit;
    ctx.scale(ratio, ratio);
    ctx.translate(w / 2 + tx, h / 2 + ty);
    ctx.scale(scale, scale);
    ctx.translate(-diagram.width / 2, -diagram.height / 2);
    const { maxLabel, countFont } = diagram;
    const active = hover;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    diagram.clusters.forEach(({ group, layers, x, y, font, lines }, i) => {
      const highlighted = active === i;
      const faded = active >= 0 && !highlighted;
      ctx.fillStyle = issueStyle(group.name).tone;
      ctx.globalAlpha = faded ? 0.25 : highlighted ? 1 : 0.86;
      layers.forEach((path, layer) => {
        const angle = seconds * 1.6 + (layer * Math.PI) / 2 + i;
        ctx.save();
        ctx.translate(Math.cos(angle) * 0.9, Math.sin(angle) * 0.9);
        ctx.fill(path);
        ctx.restore();
      });
      ctx.globalAlpha = faded ? 0.6 : 1;
      ctx.font = `600 ${font}px system-ui, sans-serif`;
      const top = y - 13 - (lines.length - 1) * 16;
      lines.forEach((line, j) => ctx.fillText(line, x, top + j * 32, maxLabel));
      ctx.font = `${countFont}px system-ui, sans-serif`;
      ctx.fillText(group.items.length + " 条 ›", x, top + lines.length * 32);
    });
    ctx.globalAlpha = 1;
  }

  function position(z: number, x: number, y: number) {
    if (!diagram) return;
    zoom = z;
    tx = clamp(x, (z * fit * diagram.width) / 2);
    ty = clamp(y, (z * fit * diagram.height) / 2);
    reset.textContent = Math.round(zoom * 100) + "%";
    draw();
  }

  function resetView(animate = true) {
    cancelAnimationFrame(animation);
    zoomAnchor = undefined;
    const z = 1,
      x = 0,
      y = 0;
    if (!animate || reduced.matches) return position(z, x, y);
    const start = performance.now(),
      startZ = zoom,
      startX = tx,
      startY = ty;
    function tick(now: number) {
      const t = 1 - Math.max(0, 1 - Math.max(0, now - start) / 390) ** 3;
      position(
        startZ + (z - startZ) * t,
        startX + (x - startX) * t,
        startY + (y - startY) * t,
      );
      if (t < 1) animation = requestAnimationFrame(tick);
    }
    animation = requestAnimationFrame(tick);
  }

  function resize() {
    if (!isOpen() || mode !== "cases" || !issues.length) return;
    const width = canvas.clientWidth,
      height = canvas.clientHeight;
    const nextRatio = canvasRatio(
      width,
      height,
      devicePixelRatio,
      compact.matches,
    );
    if (diagram && w === width && h === height && ratio === nextRatio) return;
    w = width;
    h = height;
    ratio = nextRatio;
    canvas.width = Math.round(w * ratio);
    canvas.height = Math.round(h * ratio);
    if (!diagram || diagram.width < diagram.height !== w < h) {
      diagram = layout(issues, w < h);
    }
    fit = Math.min(w / diagram.width, h / diagram.height);
    resetView(false);
  }

  function highlight(index: number) {
    if (hover === index) return;
    hover = index;
    [...list.children].forEach((item, i) =>
      item.classList.toggle("active", i === index),
    );
    draw();
  }

  function showGallery(show: boolean) {
    gallery.hidden = summary.hidden = !show;
    container.toggleAttribute("data-overview", show);
    canvas.hidden = show;
  }

  function issueAnchor(index: number, point?: Point) {
    const { clusters, width, height } = diagram!;
    const cell = clusters[index];
    const box = canvas.getBoundingClientRect();
    const scale = fit * zoom;
    const x = point?.x ?? tx + scale * (cell.x - width / 2);
    const y = point?.y ?? ty + scale * (cell.y - height / 2);
    return {
      x: box.left + (0.5 + x / w) * box.width,
      y: box.top + (0.5 + y / h) * box.height,
      size: 55 * scale,
    };
  }

  function select(index: number, view?: JourneyView, point?: Point) {
    endIntro?.();
    if (!view) {
      const group = (inFields() ? fields : issues)[index];
      pushView(mode, group.code ?? group.name);
    }
    if (inFields()) {
      const icon = icons[index];
      const source = atlas.children[index].querySelector("canvas")!;
      function anchor() {
        const box = source.getBoundingClientRect();
        return {
          x: box.left + box.width / 2,
          y: box.top + box.height / 2,
          size: 142 * Math.min(box.width / 560, box.height / 376),
        };
      }
      enter(
        fields[index],
        {
          source,
          ...anchor(),
          returnTarget() {
            home(source);
            return anchor();
          },
          ...icon.pose(),
        },
        view,
      );
      return;
    }
    if (!diagram) return;
    cancelAnimationFrame(animation);
    enter(
      issues[index],
      {
        source: list.children[index] as HTMLElement,
        ...issueAnchor(index, point),
        returnTarget() {
          resetView(false);
          return issueAnchor(index);
        },
        yaw: 0,
        pitch: 0,
      },
      view,
    );
  }

  function buildFields(items: Item[]) {
    const arxiv = mode === "arxiv";
    const missing = arxiv ? "other" : "pending";
    const grouped = new Map<string, Item[]>();
    for (const item of items) {
      const code = (arxiv ? item.subject : item.field) ?? missing;
      if (!grouped.has(code)) grouped.set(code, []);
      grouped.get(code)!.push(item);
    }
    fields = Array.from(grouped, ([code, items]) => ({
      code,
      name: subjects[code]?.[0] ?? code,
      items,
    })).sort(
      (a, b) =>
        Number(a.code === missing) - Number(b.code === missing) ||
        b.items.length - a.items.length ||
        a.code.localeCompare(b.code),
    );
    const template = container.querySelector("template")!;
    const n = fields.length;
    const cols =
      n <= 3 || n === 6 || n === 9
        ? 3
        : n === 5 || n === 10 || (n > 12 && n !== 16)
          ? 5
          : 4;
    atlas.style.setProperty("--cols", String(cols));
    atlas.style.setProperty("--n", String(fields.length));
    atlas.toggleAttribute("data-few", fields.length <= 2);
    atlas.replaceChildren(
      ...fields.map((field, i) => {
        const button = template.content.firstElementChild!.cloneNode(
          true,
        ) as HTMLButtonElement;
        const parts = breakdown(field);
        const prefix =
          field.code === missing
            ? ""
            : (arxiv ? field.code : parts.length + " 个子学科") + " · ";
        icons.push(
          fieldIcon(
            button,
            field.code!,
            prefix + field.items.length + " 条",
            reduced,
          ),
        );
        const detail = button.querySelector(".satellites")!;
        for (const part of parts.slice(0, 6)) {
          const label = document.createElement("span");
          label.textContent = part.name + " · " + part.items.length;
          detail.append(label);
        }
        button.onclick = () => select(i);
        return button;
      }),
    );
    const unknown = grouped.get(missing)?.length ?? 0;
    gallery.setAttribute(
      "aria-label",
      arxiv ? "按 arXiv 主分类浏览" : "按学科浏览",
    );
    find(".field-summary span").textContent =
      items.length +
      " 条案件 · " +
      (fields.length - Number(unknown > 0)) +
      (arxiv ? " 个专题" : " 个学科");
    find(".provenance").textContent = arxiv
      ? "arXiv 主分类"
      : "OpenAlex 自动分类";
    home();
  }

  function colorGroups() {
    issues.forEach(({ name }, i) => {
      (list.children[i] as HTMLElement).style.setProperty(
        "--tone",
        issueStyle(name).tone,
      );
    });
  }

  function regroup(preservePending = false) {
    const nextQuery = readRoute()?.query ?? "";
    const keepPending = preservePending && nextQuery === query;
    query = nextQuery;
    const items = filter(records!, query, false, keepPending);
    if (results) {
      const hasQuery = !!new URLSearchParams(query).get("q")?.trim();
      container.toggleAttribute("data-query", hasQuery);
      container.toggleAttribute("data-list-only", mode === "list");
      results.hidden = !items.length || (!hasQuery && mode !== "list");
      if (!results.hidden) {
        const urls = new Map(items.map((item) => [item.id, item.url]));
        rows.forEach((row, i) => {
          const url = urls.get(records![i].id);
          row.hidden = !url;
          if (url) {
            const title = row.querySelector("strong")!.closest("a")!;
            if (title.getAttribute("href") !== url) {
              title.href = url;
              row.querySelector("code")!.closest("a")!.href = url;
            }
          }
        });
      }
    }
    icons.splice(0).forEach((icon) => icon.dispose());
    atlas.replaceChildren();
    diagram = undefined;
    fields = [];
    container.toggleAttribute("data-empty", !items.length);
    find(".empty").hidden = !!items.length;
    if (inFields() && items.length) buildFields(items);
    issues = mode === "cases" ? byIssue(items) : [];
    find(".overview-list h2").textContent = items.length + " 条案件";
    list.replaceChildren(
      ...issues.map(({ name, items }, index) => {
        const button = document.createElement("button");
        const count = document.createElement("small");
        count.textContent = String(items.length);
        button.append(name, count);
        button.onpointerenter = () => highlight(index);
        button.onpointerleave = () => highlight(-1);
        button.onfocus = () => highlight(index);
        button.onblur = () => highlight(-1);
        button.onclick = () => select(index);
        return button;
      }),
    );
    colorGroups();
  }

  async function loadGroups() {
    if (records || loading) return;
    loading = true;
    unavailable.hidden = true;
    list.textContent = "正在载入案件…";
    try {
      const response = await fetch(container.dataset.url!);
      if (!response.ok) throw new Error(response.statusText);
      records = await response.json();
      if (isOpen()) {
        switchMode(mode);
        restoreDetail();
      }
    } catch {
      records = undefined;
      container.removeAttribute("data-opening");
      list.textContent = "";
      unavailable.hidden = false;
    } finally {
      loading = false;
    }
  }

  function reveal() {
    if (reduced.matches) return;
    if (!gallery.hidden && opening && palette) {
      opening = false;
      endIntro = openAtlas(gallery, fields, palette);
      return;
    }
    (gallery.hidden ? canvas : gallery).animate(
      [
        { transform: "scale(.9)", opacity: 0 },
        { transform: "scale(1)", opacity: 1 },
      ],
      { duration: 340, easing: "cubic-bezier(.2,.7,.25,1)" },
    );
  }

  function switchMode(next: string, animate = true, preservePending = false) {
    cancelAnimationFrame(animation);
    endIntro?.();
    endIntro = undefined;
    if (next !== "fields") {
      opening = false;
      container.removeAttribute("data-opening");
    }
    mode = next;
    canvas.style.cursor = "grab";
    tabs.forEach((tab) =>
      tab.setAttribute("aria-pressed", String(tab.dataset.mode === mode)),
    );
    highlight(-1);
    if (records) regroup(preservePending);
    showGallery(inFields() && fields.length > 0);
    resize();
    if (!records) void loadGroups();
    else if ((fields.length || issues.length) && animate) reveal();
  }

  // Wheel and pinch can enter a group. Buttons and keys only change scale.
  function magnify(factor: number, gesture?: Point) {
    if (!diagram || inFields() || canvas.closest("[inert]")) return;
    cancelAnimationFrame(animation);
    if (gesture) zoomAnchor = gesture;
    const { x, y } = zoomAnchor ?? { x: 0, y: 0 };
    const z = Math.max(0.65, Math.min(10, zoom * factor));
    if (gesture && factor > 1 && z >= enterZoom) {
      // A wheel sequence can move between groups without a new hover event.
      const index = hit(gesture);
      if (index >= 0) {
        pointers.clear();
        start = undefined;
        select(index, undefined, gesture);
        return;
      }
    }
    position(z, x + ((tx - x) * z) / zoom, y + ((ty - y) * z) / zoom);
  }
  function hit(point: Point) {
    if (
      !diagram ||
      inFields() ||
      Math.abs(point.x) > w / 2 ||
      Math.abs(point.y) > h / 2
    )
      return -1;
    return diagram.hit(
      (point.x - tx) / (zoom * fit) + diagram.width / 2,
      (point.y - ty) / (zoom * fit) + diagram.height / 2,
    );
  }
  const pointers = new Map<number, Point>();
  let start: Point | undefined;
  function local(event: MouseEvent) {
    const box = canvas.getBoundingClientRect();
    return {
      x: ((event.clientX - box.left) / box.width - 0.5) * w,
      y: ((event.clientY - box.top) / box.height - 0.5) * h,
    };
  }
  canvas.onwheel = (event) => {
    if (container.hasAttribute("data-query") && zoom === 1 && !event.ctrlKey)
      return;
    event.preventDefault();
    magnify(wheelZoom(event, h), local(event));
  };
  canvas.onpointerdown = (event) => {
    if (event.button !== 0) return;
    cancelAnimationFrame(animation);
    canvas.setPointerCapture(event.pointerId);
    const p = local(event);
    start = pointers.size ? undefined : p;
    pointers.set(event.pointerId, p);
  };
  canvas.onpointermove = (event) => {
    const p = local(event);
    zoomAnchor = p;
    const prev = pointers.get(event.pointerId);
    if (!prev) {
      const index = hit(p);
      canvas.style.cursor = index < 0 ? "grab" : "pointer";
      highlight(index);
      return;
    }
    if (start && Math.hypot(p.x - start.x, p.y - start.y) < 5) return;
    start = undefined;
    pointers.set(event.pointerId, p);
    highlight(-1);
    if (pointers.size === 2) {
      const other = [...pointers.values()].find((q) => q !== p)!;
      const old = Math.hypot(prev.x - other.x, prev.y - other.y);
      const distance = Math.hypot(p.x - other.x, p.y - other.y);
      if (old > 0) {
        tx += (p.x - prev.x) / 2;
        ty += (p.y - prev.y) / 2;
        magnify(distance / old, {
          x: (p.x + other.x) / 2,
          y: (p.y + other.y) / 2,
        });
      }
    } else position(zoom, tx + p.x - prev.x, ty + p.y - prev.y);
  };
  canvas.onpointerup = (event) => {
    const index = start ? hit(start) : -1;
    if (index >= 0) select(index);
    pointers.delete(event.pointerId);
    start = undefined;
  };
  canvas.onpointercancel = () => {
    start = undefined;
  };
  canvas.onlostpointercapture = (event) => pointers.delete(event.pointerId);
  canvas.onpointerleave = () => highlight(-1);
  canvas.onkeydown = (event) => {
    const key = event.key;
    if (key === "+" || key === "=") magnify(1.4);
    else if (key === "-") magnify(1 / 1.4);
    else if (key === "0") resetView();
    else if (key.startsWith("Arrow")) {
      cancelAnimationFrame(animation);
      position(
        zoom,
        tx + (key === "ArrowLeft" ? 48 : key === "ArrowRight" ? -48 : 0),
        ty + (key === "ArrowUp" ? 48 : key === "ArrowDown" ? -48 : 0),
      );
    } else return;
    event.preventDefault();
  };

  function chooseMode(next: string) {
    if (next === mode) return;
    pushView(next);
    switchMode(next, true, true);
  }
  tabs.forEach((tab) => (tab.onclick = () => chooseMode(tab.dataset.mode!)));
  if (dialog) find(".close-view").onclick = () => dialog.close();
  find(".retry").onclick = loadGroups;
  reset.onclick = () => resetView();
  find(".plus").onclick = () => magnify(1.4);
  find(".minus").onclick = () => magnify(1 / 1.4);
  const observer = new ResizeObserver(resize);
  animateVisible(canvas, () => {
    if (!container.hasAttribute("data-covered")) draw();
  });
  document.addEventListener("keydown", (e) => {
    if (!isOpen() || e.defaultPrevented || e.key !== "Escape" || e.isComposing)
      return;
    if (!find(".journey").hidden) journey.back();
    else if (dialog) dialog.close();
    else return;
    e.preventDefault();
  });
  document
    .querySelectorAll<HTMLAnchorElement>(
      "header a.brand, header nav a[aria-current]",
    )
    .forEach((a) => {
      a.addEventListener("click", (e) => {
        if (!dialog?.open || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey)
          return;
        e.preventDefault();
        dialog.close();
      });
    });
  trigger?.addEventListener("pointerenter", loadGroups, { once: true });
  trigger?.addEventListener("focus", loadGroups, { once: true });
  new MutationObserver(() => {
    icons.forEach((render) => render());
    colorGroups();
    if (isOpen()) draw();
  }).observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-theme"],
  });
  if (dialog)
    dialog.onclose = () => {
      leaveView(true);
      endIntro?.();
      endIntro = undefined;
      for (const node of page) node.inert = false;
      trigger?.focus({ preventScroll: true });
      observer.disconnect();
      cancelAnimationFrame(animation);
      pointers.clear();
    };
  function show(next: string, animate: boolean) {
    opening = animate && !reduced.matches;
    container.toggleAttribute("data-opening", opening);
    if (dialog) {
      dialog.show();
      for (const node of page) node.inert = true;
    }
    switchMode(next, !!dialog);
    observer.observe(canvas);
  }
  function restoreDetail() {
    const route = readRoute();
    if (!route || !route.key || !(fields.length || issues.length)) return;
    const index = (inFields() ? fields : issues).findIndex(
      (g) => (g.code ?? g.name) === route.key,
    );
    if (index < 0) return replaceView(mode);
    if (inFields() && atlas.children[index])
      atlas.children[index].scrollIntoView({
        block: "nearest",
        behavior: "instant",
      });
    select(index, route);
  }
  function restore() {
    if (dialog && !palette) return;
    const route = readRoute();
    if (!route) {
      if (dialog?.open) dialog.close();
      return;
    }
    if (!isOpen()) show(route.mode, false);
    else if (
      route.mode === mode &&
      route.query === query &&
      route.key &&
      journey.restore(route.key, route)
    )
      return;
    else if (route.mode !== mode || route.query !== query || route.key) {
      journey.reset();
      if (mode !== route.mode || route.query !== query) switchMode(route.mode);
    } else journey.leave();
    restoreDetail();
  }
  function cancelPending() {
    filter.cancel();
    journey.cancelPending();
  }
  const loadingMessage = results ? find(".library-loading span") : undefined;
  const retrySearch = results ? find(".retry-search") : undefined;
  const libraryNav = results
    ? createLibraryNavigator({
        readRoute: () => readRoute()!,
        getHref: () => location.href,
        loadText,
        isReady: () => container.hasAttribute("data-ready"),
        setReady: (ready: boolean) =>
          container.toggleAttribute("data-ready", ready),
        setLoadingState: (message: string, showRetry: boolean) => {
          loadingMessage!.textContent = message;
          retrySearch!.hidden = !showRetry;
        },
        onCancelPending: cancelPending,
        onFailureReset: () => {
          journey.reset();
          showGallery(false);
          results.hidden = false;
          rows.forEach((row) => (row.hidden = false));
        },
        onRestore: restore,
        onReveal: (nextMode: string) => {
          // Reveal the requested view and its first paint in the same task.
          show(nextMode, false);
          restoreDetail();
        },
      })
    : undefined;
  function navigate() {
    if (!libraryNav) {
      cancelPending();
      return restore();
    }
    void libraryNav.navigate();
  }
  window.addEventListener("popstate", navigate);
  if (libraryNav) {
    retrySearch!.onclick = () => {
      void libraryNav.retry();
    };
    navigate();
  }
  return {
    ready(colors: Palette) {
      const initial = !palette;
      palette = colors;
      if (initial) restore();
    },
    open() {
      pushView("fields");
      show("fields", true);
    },
  };
}
