import type { JourneyView } from "./swarm-location";
import type { LoadText } from "./swarm-index";
import { filters, revealResults } from "./swarm-filters";
import { createStagePointers } from "./swarm-interaction.mjs";
import { listResistance } from "./swarm-scroll.mjs";
import { projectShape, subjects, subfields } from "./field-shapes";
import { animateVisible, compact, reduced, seconds } from "./particle-motion";
import { canvasRatio } from "./particle-budget";
import {
  bound,
  breakdown,
  ease,
  isDiscipline,
  mix,
  positions,
  type Point,
} from "./journey-layout";
import { issueStyle, type Group, type Item } from "./swarm-layout";

type Anchor = Point & { size: number };
type Origin = Anchor & {
  yaw: number;
  pitch: number;
  source: HTMLElement;
  returnTarget?: () => Anchor;
};
const stops = [0, 0.38, 0.72, 1];
const idleAdvanceDelay = 1500;
const closest = (p: number) =>
  stops.reduce(
    (j, v, i) => (Math.abs(v - p) < Math.abs(stops[j] - p) ? i : j),
    0,
  );
const touch = matchMedia("(pointer: coarse)");

const plainClick = (e: MouseEvent) =>
  e.button === 0 && !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey;

export function createJourney(
  container: HTMLElement,
  loadText: LoadText,
  onStep: (
    key: string,
    step: number,
    recordId?: string,
    within?: string,
  ) => boolean,
  previousStep: () => number,
  onLeave: () => void,
) {
  const dialog = container instanceof HTMLDialogElement ? container : undefined;
  const isOpen = () => !dialog || dialog.open;
  const footer = document.querySelector<HTMLElement>("body > footer")!;
  const afterFooter = footer.nextSibling;
  let groupKey = "";
  let accents: string[] = [],
    cardGroups: number[] = [];
  // Keep a common hue family. Separate adjacent groups in OKLCH while
  // preserving contrast, and use the same accent for each group's records.
  function colorize() {
    const dark = document.documentElement.dataset.theme === "dark";
    const colors = subjects[code] ?? subjects.other;
    tone = issue ? issueStyle(groupKey).tone : colors[dark ? 2 : 1];
    root.style.setProperty("--tone", tone);
    accents = parts.map((_, k) => {
      const angle = (((k * 0.618033989 + 0.5) % 1) - 0.5) * 72;
      const lightness = Math.sin(k * 2.06) * 0.021;
      const color = `oklch(from ${tone} calc(l + ${lightness.toFixed(3)}) max(c, 0.06) calc(h + ${angle.toFixed(2)}))`;
      const accent = CSS.supports("color", color) ? color : tone;
      labels[k].style.setProperty("--tone", accent);
      return accent;
    });
    cards.forEach((el, i) => {
      const accent = accents[cardGroups[i]];
      el.style.setProperty("--tone", accent);
      rows[i].style.setProperty("--tone", accent);
    });
  }
  const root = container.querySelector<HTMLElement>(".journey")!;
  const get = (s: string) => root.querySelector<HTMLElement>(s)!;
  const stage = get(".journey-stage");
  const canvas = root.querySelector("canvas")!;
  const ctx = canvas.getContext("2d")!;
  const veil = get(".veil"),
    top = get(".journey-top"),
    foot = get(".journey-foot");
  const topics = get(".topics"),
    headlines = get(".headlines"),
    listView = get(".list-view"),
    listSearch = get(".list-search"),
    records = get(".records");
  const empty = get(".no-matches");
  const form = root.querySelector<HTMLFormElement>(".case-search")!;
  let groupItems: Item[] = [];
  let atlasLabel = "";
  let within = "";
  const filter = filters(form, loadText, (query, animate) => {
    if (within === query) return;
    cancelPull();
    searchList(query);
    positionList();
    if (animate) revealResults(records);
    onStep(groupKey, 3, undefined, within);
  });
  const back = get(".return"),
    cue = get(".cue"),
    rail = get(".rail");
  const controls = [
    ...root.querySelectorAll<HTMLButtonElement>(".stops button"),
  ];
  const overview = [...container.children].filter(
    (e): e is HTMLElement => e instanceof HTMLElement && e !== root,
  );
  let origin: Origin,
    issue = false,
    code = "",
    tone = "";
  let parts: Group[] = [];
  let labels: HTMLElement[] = [],
    cards: HTMLElement[] = [],
    rows: HTMLAnchorElement[] = [];
  let mounted = 0;
  let selectedRow: HTMLAnchorElement | undefined;
  let focusedTopic = -1;
  let currentCard = -1,
    currentTopic = -1;
  let zoomUntil = 0,
    zoomDirection = 0;
  let cluster: Point[] = [],
    wall: Point[] = [],
    rowCenters: Point[] = [];
  let w = 0,
    h = 0,
    height = 0,
    cy = 0,
    ratio = 1,
    mobile = false,
    topicScale = 1,
    titleScale = 1;
  let entrance = 0,
    closing = false,
    target = 0,
    progress = 0,
    step = -1;
  const atList = () => target === 1 && progress >= 0.95 && !closing;
  let resetList = false;
  let raf = 0,
    lastTime = 0,
    retreat = 0,
    settle = 0,
    idleAdvance = 0;
  let panX = 0,
    panY = 0,
    goalX = 0,
    goalY = 0,
    limitX = 0,
    limitY = 0;
  let yaw = 0,
    pitch = 0,
    aimYaw = 0,
    aimPitch = 0;

  function cancelIdleAdvance() {
    if (!idleAdvance) return;
    window.clearTimeout(idleAdvance);
    idleAdvance = 0;
  }

  function scheduleIdleAdvance(view?: JourneyView) {
    cancelIdleAdvance();
    // A shared link already names the view the reader asked for. The idle
    // cue is only for a reader who clicked into the graphic from its parent.
    if (view) return;
    idleAdvance = window.setTimeout(() => {
      idleAdvance = 0;
      if (!root.hidden && !closing && target === stops[0] && progress < 0.03)
        go(1);
    }, idleAdvanceDelay);
  }

  function searchList(query: string, resetPanel = false) {
    within = query;
    const matches = filter(groupItems, query, resetPanel);
    const urls = new Map(matches.map((item) => [item.id, item.url]));
    rows.forEach((row) => {
      const url = urls.get(row.dataset.id!);
      row.hidden = !url;
      if (url && row.getAttribute("href") !== url) row.href = url;
    });
    empty.hidden = !!matches.length;
  }

  function markRow(row?: HTMLAnchorElement) {
    if (row === selectedRow) return;
    selectedRow?.removeAttribute("aria-current");
    selectedRow = row;
    row?.setAttribute("aria-current", "true");
  }

  function positionList(row?: HTMLAnchorElement) {
    markRow(row);
    if (row) mountResults(rows.length);
    // Position the native list before it fades in. Its height includes the space
    // vacated by the controls, and the browser clamps the first and last rows.
    records.scrollTop = row
      ? row.offsetTop + (row.offsetHeight - records.clientHeight) / 2
      : 0;
  }

  // Keep the way back independent of the list's scroll position and of the
  // topic used to enter the wall. A different paper can be opened from there.
  function remember(card: number, topic = cardGroups[card] ?? -1) {
    cards[currentCard]?.removeAttribute("aria-current");
    labels[currentTopic]?.removeAttribute("aria-current");
    currentCard = card;
    currentTopic = topic;
    cards[card]?.setAttribute("aria-current", "true");
    labels[topic]?.setAttribute("aria-current", "true");
  }

  function selectedNode() {
    if (target === stops[2]) return cards[currentCard];
    if (target === stops[1]) return labels[currentTopic];
  }

  function center(node: HTMLElement) {
    const topic = labels.indexOf(node);
    const point = topic >= 0 ? cluster[topic] : wall[cards.indexOf(node)];
    if (!point) return;
    const scale = topic >= 0 ? topicScale : titleScale;
    goalX = -point.x * scale;
    goalY = -point.y * scale;
    request();
  }

  function arrangeTitles() {
    const slots = positions(cards.length, w, h, false);
    if (focusedTopic < 0) {
      wall = slots;
      return;
    }
    // Assign the closest slots to this topic without changing card/row identity.
    const center = slots[0];
    const nearby = slots
      .map(({ x, y }) => ({ x: x - center.x, y: y - center.y }))
      .sort((a, b) => Math.hypot(a.x, a.y) - Math.hypot(b.x, b.y));
    let next = 0,
      rest = parts[focusedTopic].items.length;
    wall = cardGroups.map(
      (group) => nearby[group === focusedTopic ? next++ : rest++],
    );
  }

  function focusTopic(index: number) {
    focusedTopic = index;
    cards.forEach((card, i) =>
      card.toggleAttribute("data-topic", cardGroups[i] === index),
    );
    arrangeTitles();
  }

  function openTopic(index: number) {
    remember(-1, index);
    focusTopic(index);
    go(2);
  }

  function build(group: Group) {
    groupKey = group.code ?? group.name;
    groupItems = group.items;
    issue = !group.code;
    code = group.code ?? issueStyle(group.name).shape;
    parts = breakdown(group);
    const discipline = isDiscipline(group.code);
    const arxiv = !issue && !discipline && code !== "pending";
    const label = discipline ? "子学科" : issue ? "学科分组" : "问题类型";
    controls[1].textContent = discipline ? label : "分类";
    atlasLabel = issue ? "问题类型" : arxiv ? "arXiv 专题" : "全部学科";
    updateReturn();
    get("#journey-name").textContent = group.name;
    get(".identity small").textContent = [
      discipline ? "OpenAlex 自动分类" : arxiv && code !== "other" ? code : "",
      group.items.length + " 条案件",
    ]
      .filter(Boolean)
      .join(" · ");
    get(".index").textContent =
      parts.length + " 个" + label + "  /  " + group.items.length + " 条案件";
    cards = [];
    rows = [];
    cardGroups = [];
    labels = parts.map(({ name, items }, index) => {
      const button = document.createElement("button");
      const count = document.createElement("small");
      count.textContent = items.length + " 条";
      button.append(name, count);
      button.onclick = () => openTopic(index);
      for (const item of items) {
        const a = document.createElement("a");
        a.draggable = false;
        a.href = item.url;
        const meta = document.createElement("small");
        meta.textContent = name + " · " + item.id;
        const title = document.createElement("b");
        title.textContent = item.title;
        a.append(meta, title);
        cards.push(a);
        cardGroups.push(index);
        const row = a.cloneNode(true) as HTMLAnchorElement;
        row.querySelector("small")!.textContent = [
          item.id,
          item.citation,
          item.subfield ? subfields[item.subfield] : "待分类",
          item.category,
          item.subject,
        ]
          .filter(Boolean)
          .join(" · ");
        meta.textContent = name + "  ·  " + item.id.slice(-4);
        const paper = document.createElement("span");
        paper.className = "paper-name";
        paper.textContent = item.paper;
        row.append(paper);
        row.dataset.id = item.id;
        row.draggable = true;
        rows.push(row);
        a.onclick = (event) => {
          if (!plainClick(event)) return;
          event.preventDefault();
          go(3, row);
        };
        row.onclick = (event) => {
          if (!plainClick(event)) return;
          markRow(row);
          onStep(groupKey, 3, item.id, within);
        };
      }
      return button;
    });
    colorize();
    topics.replaceChildren(...labels);
    mounted = 0;
    headlines.replaceChildren();
    // Move the live site footer into the native scroller. Restore it on exit.
    footer.inert = false;
    records.replaceChildren(empty, footer);
  }

  // Spread text layout over the pause after the flight. Complete it synchronously
  // for deep links, reduced motion and jumps straight to a selected row.
  function mountResults(count: number) {
    if (mounted === rows.length) return;
    const end = Math.min(rows.length, mounted + count);
    headlines.append(...cards.slice(mounted, end));
    footer.before(...rows.slice(mounted, end));
    mounted = end;
    if (mounted === rows.length) measureRows();
  }

  function measure(force = false) {
    if (root.hidden) return;
    const width = stage.clientWidth,
      nextHeight = root.clientHeight;
    const nextH = stage.clientHeight - foot.offsetHeight;
    const nextRatio = canvasRatio(
      width,
      nextHeight,
      devicePixelRatio,
      compact.matches,
    );
    if (
      !force &&
      w === width &&
      height === nextHeight &&
      h === nextH &&
      ratio === nextRatio
    )
      return;
    w = width;
    height = nextHeight;
    h = nextH;
    cy = stage.offsetTop + h / 2;
    mobile = w < 620;
    topicScale = mobile ? 0.79 : 1;
    titleScale = mobile ? 0.94 : 1;
    ratio = nextRatio;
    canvas.width = Math.round(w * ratio);
    canvas.height = Math.round(height * ratio);
    cluster = positions(labels.length, w, h, true);
    arrangeTitles();
    // A resize can move the selected item to a completely different grid row.
    const selected = selectedNode();
    if (selected) {
      center(selected);
      panX = goalX;
      panY = goalY;
    }
    measureRows();
    paint();
  }

  function measureRows() {
    if (mounted !== rows.length) return;
    rowCenters = rows.map((row) => ({
      x: row.offsetLeft + row.offsetWidth / 2,
      y: records.offsetTop + row.offsetTop + row.offsetHeight / 2,
    }));
  }

  function updateReturn() {
    const label = controls[previousStep()]?.textContent ?? atlasLabel;
    get(".return span").textContent = label;
    back.setAttribute("aria-label", "返回" + label);
    get(".pull-hint").textContent = "继续滑动返回" + label;
  }

  function updateStep() {
    const current = atList() ? 3 : Math.min(2, closest(progress));
    if (current === step) return;
    if (current === 3) cancelPull(performance.now());
    step = current;
    root.dataset.stop = String(step);
    controls.forEach((b, i) => {
      if (i === step) b.setAttribute("aria-current", "step");
      else b.removeAttribute("aria-current");
    });
    get(".cue span").textContent = [
      touch.matches
        ? "上滑展开分类 · 双指收拢返回"
        : "向下滚动展开分类 · 向上滚动返回",
      touch.matches
        ? "双指放大或点击分类 · 拖动平移"
        : "指向分类，向下滚动查看标题 · 拖动平移",
      touch.matches
        ? "上滑查看列表 · 点击标题定位"
        : "向下滚动查看列表 · 指向标题滚动可定位",
      touch.matches
        ? "返回" + get(".return span").textContent
        : "在列表顶部向上滚动返回",
    ][step];
  }

  function layer(el: HTMLElement, opacity: number, enabled: boolean) {
    el.style.opacity = String(opacity);
    el.style.pointerEvents = enabled ? "" : "none";
    if (!enabled && el.contains(document.activeElement))
      stage.focus({ preventScroll: true });
    if (el.inert === enabled) el.inert = !enabled;
  }

  function place(el: HTMLElement, x: number, y: number, scale: number) {
    el.style.transform = `translate3d(${x}px,${y}px,0) translate(-50%,-50%) scale(${scale})`;
  }

  let hasParticles = false;
  function paint() {
    const p = progress;
    if (p >= 0.5) mountResults(rows.length);
    if (resetList && p <= 0.79) {
      resetList = false;
      searchList("", true);
      measureRows();
    }
    if (focusedTopic >= 0 && p <= stops[1] && target <= stops[1])
      focusTopic(-1);
    if (selectedRow && p <= stops[2] && target <= stops[2]) positionList();
    const flight = ease(0, 1, entrance);
    const reveal = ease(0.32, 0.97, entrance);
    veil.style.opacity = String(ease(0.025, 0.7, entrance));
    const hideCue = ease(0.82, 0.975, p);
    top.style.opacity = String(reveal);
    foot.style.opacity = String(reveal * (1 - hideCue));
    foot.style.visibility = hideCue === 1 ? "hidden" : "";
    if (hideCue === 1 && foot.contains(document.activeElement))
      stage.focus({ preventScroll: true });
    top.style.transform = `translateY(${(reveal - 1) * 12}px)`;
    foot.style.transform = `translateY(${(1 - reveal) * 14}px) translateY(${hideCue * 100}%)`;
    updateStep();
    const segment = p < stops[1] ? 0 : p < stops[2] ? 1 : 2;
    rail.style.setProperty(
      "--progress",
      String(
        (segment +
          (p - stops[segment]) / (stops[segment + 1] - stops[segment])) /
          3,
      ),
    );

    const spread = ease(0.09, 0.37, p),
      dissolve = ease(0.415, 0.57, p),
      align = ease(0.73, 0.945, p);
    const topicOpacity = ease(0.24, 0.345, p) * (1 - ease(0.435, 0.545, p));
    const titleOpacity = ease(0.591, 0.693, p) * (1 - ease(0.815, 0.919, p));
    const listOpacity = ease(0.79, 0.94, p);
    const zoom =
      (0.55 + spread * 0.45 + 0.65 * ease(0.38, 0.605, p)) * topicScale;
    const wallZoom = (0.338 + 0.662 * ease(0.54, 0.72, p)) * titleScale;
    const active = atList();
    stage.toggleAttribute("data-list", active);
    layer(topics, topicOpacity, topicOpacity > 0.65);
    layer(headlines, titleOpacity, titleOpacity > 0.65);
    // Reveal the fixed search bar with the first rows, before the motion
    // settles on its last frame. Keep it outside the native list scroller.
    listView.style.visibility = listOpacity ? "" : "hidden";
    listSearch.style.transform = `translateY(${(listOpacity - 1) * 16}px)`;
    records.style.opacity = String(ease(0.825, 0.95, p));
    layer(listView, listOpacity, active);
    if (active && document.activeElement === stage)
      (selectedRow ?? records).focus({ preventScroll: true });
    const drift = (axis: "x" | "y") =>
      mix(
        Math.max(...cluster.map((pt) => Math.abs(pt[axis]))) * zoom,
        Math.max(...wall.map((pt) => Math.abs(pt[axis]))) * wallZoom,
        dissolve,
      );
    limitX = drift("x");
    limitY = drift("y");
    const focus = cluster[focusedTopic];
    const pull =
      target >= stops[2] ? ease(stops[1], 0.51, p) * (1 - dissolve) * zoom : 0;
    const dx = bound(panX, limitX, -limitX) * spread - (focus?.x ?? 0) * pull;
    const dy = bound(panY, limitY, -limitY) * spread - (focus?.y ?? 0) * pull;
    if (topicOpacity)
      labels.forEach((el, i) => {
        place(
          el,
          w / 2 + cluster[i].x * zoom + dx,
          h / 2 + cluster[i].y * zoom + dy,
          zoom * (0.72 + 0.28 * topicOpacity),
        );
      });
    if (titleOpacity) {
      const scrollY = align ? records.scrollTop : 0;
      cards.forEach((el, i) => {
        const x = w / 2 + wall[i].x * wallZoom + dx;
        const y = h / 2 + wall[i].y * wallZoom + dy;
        const row = rowCenters[i];
        const near = selectedRow ? rows[i] === selectedRow : i < 4;
        el.style.opacity = near ? "1" : String(1 - ease(0.735, 0.847, p));
        const displacement = 1 + align * 0.92;
        place(
          el,
          near ? mix(x, row.x, align) : (x - w / 2) * displacement + w / 2,
          near
            ? mix(y, row.y - scrollY, align)
            : (y - h / 2) * displacement + h / 2,
          mix(wallZoom, near ? 1.18 : 1.48, align),
        );
      });
    }
    if (listOpacity)
      rows.forEach((row, i) => {
        const slide = 1 - ease(0.82 + Math.min(i, 8) * 0.005, 0.98, p);
        row.style.transform =
          active || selectedRow
            ? ""
            : `translateY(${(32 + Math.min(i, 8) * 11) * slide}px)`;
      });

    if (hasParticles) {
      ctx.resetTransform();
      ctx.clearRect(0, 0, canvas.width, canvas.height);
    }
    hasParticles = p < 0.671;
    if (!hasParticles) return;
    ctx.save();
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    if (entrance === 1) {
      ctx.beginPath();
      ctx.rect(0, cy - h / 2, w, h);
      ctx.clip();
    }
    ctx.translate(mix(origin.x, w / 2, flight), mix(origin.y, cy, flight));
    const size =
      mix(origin.size, Math.min(w * 0.305, h * 0.375), flight) *
      (1 + 1.06 * ease(0, 0.245, p));
    if (p < 0.635)
      paintParticles(size, flight, zoom, wallZoom, dissolve, dx, dy);
    if (p > 0.505) {
      ctx.globalAlpha =
        ease(0.505, 0.56, p) * (1 - ease(0.594, 0.671, p)) * 0.85;
      wall.forEach(({ x, y }, i) => {
        ctx.save();
        ctx.fillStyle = accents[cardGroups[i]];
        ctx.translate(x * wallZoom + dx, y * wallZoom + dy);
        ctx.scale(wallZoom, wallZoom);
        for (let line = 0; line < 4; line++) {
          const width =
            line === 0 ? 80 : line === 3 ? 90 + ((i * 33) % 90) : 185;
          for (let u = 0; u < width; u += 56) {
            ctx.fillRect(u - 93, -37 + line * 23, Math.min(49, width - u), 3.1);
          }
        }
        ctx.restore();
      });
    }
    ctx.restore();
  }

  function paintParticles(
    size: number,
    flight: number,
    zoom: number,
    wallZoom: number,
    dissolve: number,
    dx: number,
    dy: number,
  ) {
    const p = progress;
    const split = ease(0.14, 0.32, p);
    const paths = Array.from(
      { length: split ? 8 * parts.length : 8 },
      () => new Path2D(),
    );
    const time = seconds;
    const density = mix(0.42, 1, flight) * (1 - 0.55 * ease(0.1, 0.32, p));
    const radiusScale = mix(0.7, 1, flight);
    // Keep each point attached to its original surface until its own
    // release time. Then gather into orbits, then into lines of microtype.
    projectShape(
      code,
      size,
      mix(origin.yaw, yaw, flight),
      mix(origin.pitch, pitch, flight),
      (x, y, r, l, i) => {
        r *= (0.77 + 0.36 * ((i * 0.44573) % 1)) * radiusScale;
        if (p > 0.075) {
          const seed = (i * 0.373027692) % 1;
          const release = ease(0.075 + 0.081 * seed, 0.31 + 0.062 * seed, p);
          const k = i % cluster.length,
            point = cluster[k];
          // Several inclined, softly scattered bands. Different orbital
          // periods prevent points in small groups from tracing a single line.
          const phase = (i * 0.754877666) % 1;
          const angle = i * 2.39996323 + time * (0.11 + 0.12 * seed) + k;
          const wave = Math.sin(i * 1.791 + time * 0.67);
          const ring = 0.76 + 0.4 * phase + 0.14 * seed ** 6 + 0.046 * wave;
          const weight = Math.min(1, Math.sqrt(parts[k].items.length / 12));
          const size = cluster.length < 4 && !mobile ? 1.32 : 1;
          const rx =
            (77 + weight * 14 + Math.max(0, parts[k].name.length - 5) * 5) *
            size;
          const ry = (51 + weight * 7) * size;
          const tx = rx * ring * Math.cos(angle);
          const ty =
            ry * ring * Math.sin(angle) +
            tx * (0.14 * Math.cos(k * 4.3 + time * 0.21) + 0.065 * wave);
          const swirl = release * (1 - release);
          x = mix(x, (point.x + tx) * zoom, release) - swirl * point.y * 0.72;
          y = mix(y, (point.y + ty) * zoom, release) + swirl * point.x * 0.72;
          r = mix(
            r,
            (0.49 + 0.126 * l + 0.21 * weight) * Math.min(zoom, 1.3),
            release,
          );
          if (dissolve) {
            const j = i % wall.length;
            const line = Math.floor(i / wall.length) % 4;
            const u = phase;
            const width = line === 0 ? 82 : line === 3 ? 130 : 190;
            const travel = ease(0.415 + 0.052 * seed, 0.53 + 0.04 * seed, p);
            x = mix(x, (wall[j].x - 94 + u * width) * wallZoom, travel);
            y = mix(
              y,
              (wall[j].y - 37 + line * 23 + wave * 2) * wallZoom,
              travel,
            );
            r = mix(r, 1.02, travel);
          }
          x += dx;
          y += dy;
        }
        const path = paths[(split ? (i % parts.length) * 8 : 0) + l];
        path.moveTo(x + r, y);
        path.arc(x, y, r, 0, Math.PI * 2);
      },
      true,
      density,
    );
    ctx.fillStyle = tone;
    paths.forEach((path, i) => {
      if (split && i % 8 === 0) {
        const accent = accents[i / 8];
        ctx.fillStyle =
          split === 1
            ? accent
            : `color-mix(in oklab, ${tone}, ${accent} ${split * 100}%)`;
      }
      ctx.globalAlpha = (0.2 + 0.11 * (i % 8)) * (1 - ease(0.535, 0.635, p));
      ctx.fill(path);
    });
  }

  function request() {
    if (!root.hidden && !raf) raf = requestAnimationFrame(frame);
  }

  function frame(now: number) {
    raf = 0;
    const dt = bound(now - lastTime, 48, 1);
    lastTime = now;
    if (!closing || progress === 0) {
      entrance = reduced.matches
        ? Number(!closing)
        : bound(entrance + dt / (closing ? -525 : 735));
    }
    const approach = (
      a: number,
      b: number,
      tolerance: number,
      speed: number,
    ) =>
      reduced.matches || Math.abs(a - b) < tolerance
        ? b
        : mix(a, b, 1 - Math.exp(-dt / speed));
    if (entrance === 1 || closing) {
      const eased = approach(progress, target, 0.00075, closing ? 88 : 114);
      const delta = dt / (closing ? 520 : 1000);
      progress = reduced.matches
        ? eased
        : bound(eased, progress + delta, progress - delta);
    }
    yaw = approach(yaw, aimYaw, 0.001, 110);
    pitch = approach(pitch, aimPitch, 0.001, 110);
    panX = approach(panX, goalX, 0.2, 85);
    panY = approach(panY, goalY, 0.2, 85);
    if (closing && entrance === 0) return finish();
    paint();
    if (!closing && entrance === 1) mountResults(5);
    if (
      closing ||
      entrance < 1 ||
      mounted < rows.length ||
      progress !== target ||
      panX !== goalX ||
      panY !== goalY ||
      yaw !== aimYaw ||
      pitch !== aimPitch
    )
      request();
  }

  function go(index: number, row?: HTMLAnchorElement, restoring = false) {
    if (closing) return;
    cancelIdleAdvance();
    clearTimeout(settle);
    pointers.clear();
    index = bound(index, 3);
    if (
      !restoring &&
      !onStep(groupKey, index, row?.dataset.id, index === 3 ? within : "")
    )
      return;
    updateReturn();
    if (!restoring) zoomUntil = 0;
    retreat = 0;
    const from = closest(target);
    if (from === 3 && index < 3) cancelPull();
    if (from === 3 && index < 3 && selectedRow) {
      remember(rows.indexOf(selectedRow));
      if (currentTopic !== focusedTopic) focusTopic(currentTopic);
    }
    if (index === 0) remember(-1);
    if (index === 3) resetList = false;
    else if (from === 3) {
      filter.cancel();
      resetList = true;
    }
    if (row) positionList(row);
    if (index < 3 && !selectedRow) records.scrollTop = 0;
    target = stops[index];
    const selected = selectedNode();
    if (selected) center(selected);
    else if (index < 2 || !selectedRow) goalX = goalY = 0;
    request();
  }

  const resistance = listResistance();
  let rebound = 0;
  function cancelPull(now?: number) {
    clearTimeout(rebound);
    resistance.reset(now);
    listView.removeAttribute("data-pulling");
    listView.style.removeProperty("--pull");
  }

  function pullList(fraction: number, x: number, y: number) {
    if (fraction <= 0 || !atList()) return;
    if (fraction < 1) {
      listView.toggleAttribute("data-pulling", true);
      listView.style.setProperty("--pull", String(Math.sqrt(fraction)));
      return;
    }
    if (!selectedRow) {
      const link = document
        .elementFromPoint(x, y)
        ?.closest<HTMLAnchorElement>(".records > a");
      markRow(link ?? rows.find((row) => row === document.activeElement));
    }
    goBack();
    zoomDirection = -1;
    zoomUntil = performance.now() + 190;
  }

  // Resolve the visible target at the gesture coordinates. Wheel events and
  // captured touches can still target the element where the gesture began.
  function zoomAt(amount: number, x: number, y: number) {
    if (!amount || closing) return false;
    cancelIdleAdvance();
    const now = performance.now();
    // Consume the tail of a pinch or trackpad scroll so it cannot skip the
    // title wall or scroll the highlighted row out of view.
    if (now < zoomUntil && Math.sign(amount) === zoomDirection) {
      zoomUntil = now + 140;
      return true;
    }
    const from = closest(target);
    if (amount < 0) {
      if (target === 1) {
        if (atList()) {
          clearTimeout(rebound);
          rebound = window.setTimeout(cancelPull, 260);
          pullList(resistance.pull(-amount * 1880, now), x, y);
        }
        return true;
      }
      if (from < 2 || target + amount > stops[from] - 0.025) return false;
      if (from === 2 && currentTopic < 0) {
        const card = document
          .elementFromPoint(x, y)
          ?.closest<HTMLElement>(".headlines a");
        if (card) remember(cards.indexOf(card));
      }
      goBack();
    } else {
      if (topics.inert && headlines.inert) return false;
      const toList = from === 2 && progress >= 0.67;
      if (target + amount < stops[step] + (toList ? 0.003 : 0.025))
        return false;
      const node = document
        .elementFromPoint(x, y)
        ?.closest<HTMLElement>(".topics button, .headlines a");
      const topic = node ? labels.indexOf(node) : -1;
      const row = node ? rows[cards.indexOf(node)] : undefined;
      if (topic >= 0) openTopic(topic);
      else if (row || toList) go(3, row);
      else return false;
    }
    zoomDirection = Math.sign(amount);
    zoomUntil = now + 140;
    return true;
  }

  function advance(amount: number) {
    if (closing || !amount) return;
    cancelIdleAdvance();
    if (target === 1 && amount < 0) return;
    clearTimeout(settle);
    // A deliberate outward scroll at the first stop returns to the atlas.
    // Do not let a few pixels of trackpad recoil trigger navigation.
    if (amount < 0 && target === 0 && progress < 0.02) {
      retreat -= amount;
      if (retreat >= 0.04) return leave();
      settle = window.setTimeout(() => (retreat = 0), 240);
      return;
    }
    retreat = 0;
    target = bound(target + amount);
    if (target < 0.16 || target === 1) goalX = goalY = 0;
    // No intermediate resting states with illegible labels.
    settle = window.setTimeout(() => {
      const index = closest(target);
      const offset = target - stops[index];
      // A single wheel detent is enough to move forward or back, while
      // small trackpad tails near a stop stay anchored to that stop.
      const adjust =
        Math.sign(offset) === Math.sign(amount) && Math.abs(offset) > 0.048;
      go(index + (adjust ? Math.sign(offset) : 0));
    }, 305);
    request();
  }

  function pan(x: number, y: number) {
    if (x || y) cancelIdleAdvance();
    goalX = bound(goalX + x, limitX, -limitX);
    goalY = bound(goalY + y, limitY, -limitY);
    request();
  }
  root.addEventListener(
    "wheel",
    (e) => {
      if (form.contains(e.target as Node)) return;
      cancelIdleAdvance();
      const inList = atList() && !e.ctrlKey;
      const dy =
        e.deltaY * (e.deltaMode === 1 ? 18 : e.deltaMode === 2 ? h : 1);
      const amount = e.ctrlKey ? -dy / 360 : dy / 1880;
      const horizontal = Math.abs(e.deltaX) > Math.abs(dy);
      if (target === 1 && horizontal) return;
      if (inList && (dy > 0 || records.scrollTop > 0))
        cancelPull(performance.now());
      if (
        !horizontal &&
        !(inList && dy < 0 && records.scrollTop > 0) &&
        zoomAt(amount, e.clientX, e.clientY)
      ) {
        e.preventDefault();
        return;
      }
      if (inList && (dy >= 0 || records.scrollTop > 0)) {
        if (!records.contains(e.target as Node)) {
          e.preventDefault();
          records.scrollTop += dy;
        }
        return;
      }
      e.preventDefault();
      if (entrance < 1 && (e.ctrlKey ? dy < 0 : dy > 0)) return;
      if (horizontal && progress > 0.2 && progress < 0.9) pan(-e.deltaX, 0);
      else advance(amount);
    },
    { passive: false },
  );

  // Only a fresh pull starting at the top can leave a touch scroller.
  // Swiping upward from the title wall opens the list in one gesture.
  let touchStart: (Point & { time: number; list: boolean }) | undefined;
  stage.addEventListener(
    "touchstart",
    (event) => {
      touchStart = undefined;
      if (event.touches.length !== 1 || form.contains(event.target as Node))
        return;
      cancelIdleAdvance();
      if (
        atList()
          ? records.scrollTop > 0
          : step !== 2 || progress < 0.67 || target !== stops[2]
      )
        return;
      const { clientX: x, clientY: y } = event.touches[0];
      touchStart = { x, y, time: performance.now(), list: atList() };
    },
    { passive: true },
  );
  stage.addEventListener(
    "touchmove",
    (event) => {
      if (!touchStart || event.touches.length !== 1) return;
      const { x, y, time, list } = touchStart;
      const dx = event.touches[0].clientX - x,
        dy = event.touches[0].clientY - y;
      if (list) {
        if (records.scrollTop > 0 || dy < 0) {
          touchStart = undefined;
          cancelPull();
          return;
        }
        if (event.cancelable) event.preventDefault();
        pullList(dy / 112, x, y);
        if (!atList()) touchStart = undefined;
      } else if (
        dy < -56 &&
        -dy > Math.abs(dx) * 1.8 &&
        performance.now() - time < 340
      ) {
        const card = document
          .elementFromPoint(x, y)
          ?.closest<HTMLElement>(".headlines a");
        go(3, card ? rows[cards.indexOf(card)] : undefined);
        touchStart = undefined;
        pointers.clear();
      }
    },
    { passive: false },
  );
  function endTouch() {
    if (touchStart?.list) cancelPull();
    touchStart = undefined;
  }
  stage.addEventListener("touchend", endTouch);
  stage.addEventListener("touchcancel", endTouch);

  const pointers = createStagePointers({
    isClosing: () => closing,
    atList,
    getProgress: () => progress,
    inForm: (target: EventTarget | null) => form.contains(target as Node),
    isListTouchPull: () => !!touchStart?.list,
    onStart: cancelIdleAdvance,
    onCapture: (e: PointerEvent) => {
      const node = (e.target as HTMLElement).closest("a,button") ?? stage;
      node.setPointerCapture(e.pointerId);
    },
    onHover: (e: PointerEvent) => {
      if (progress < 0.22 && e.pointerType !== "touch" && !reduced.matches) {
        aimYaw = (e.clientX / w - 0.5) * 0.76;
        aimPitch =
          ((cy + root.getBoundingClientRect().top - e.clientY) / h) * 0.64;
        request();
      }
    },
    onDragChange: (active: boolean) =>
      stage.toggleAttribute("data-drag", active),
    onPinch: (amount: number, x: number, y: number) => {
      if (!zoomAt(amount, x, y)) advance(amount);
    },
    onSwipe: advance,
    onPan: pan,
    onCancelPull: () => cancelPull(),
  });
  stage.onpointerdown = pointers.onPointerDown;
  stage.onpointermove = pointers.onPointerMove;
  stage.onlostpointercapture = (e: PointerEvent) =>
    pointers.onPointerRelease(e.pointerId);
  window.addEventListener(
    "pointerup",
    (e) => pointers.onPointerRelease(e.pointerId),
    true,
  );
  window.addEventListener(
    "pointercancel",
    (e) => pointers.onPointerRelease(e.pointerId),
    true,
  );
  window.addEventListener("blur", pointers.clear);
  stage.addEventListener(
    "click",
    (e) => {
      if (!pointers.shouldSuppressClick() || !e.detail || progress === 1)
        return;
      e.preventDefault();
      e.stopPropagation();
    },
    true,
  );
  stage.addEventListener("focusin", (e) => {
    const node = e.target as HTMLElement;
    if (node.matches(":focus-visible")) center(node);
  });
  root.onkeydown = (e) => {
    if (
      form.contains(e.target as Node) ||
      e.isComposing ||
      e.ctrlKey ||
      e.altKey ||
      e.metaKey
    )
      return;
    if (atList() && !["ArrowLeft", "Home"].includes(e.key)) {
      if (
        !records.contains(e.target as Node) &&
        ["ArrowDown", "ArrowUp", "PageDown", "PageUp", "End"].includes(e.key)
      )
        records.focus({ preventScroll: true });
      return;
    }
    if (e.key === "ArrowRight" || e.key === "PageDown" || e.key === "ArrowDown")
      go(closest(target) + 1);
    else if (
      e.key === "ArrowLeft" ||
      e.key === "PageUp" ||
      e.key === "ArrowUp"
    ) {
      goBack();
    } else if (e.key === "Home") go(0);
    else if (e.key === "End") go(3);
    else return;
    e.preventDefault();
  };
  controls.forEach((b, i) => (b.onclick = () => go(i)));
  cue.onclick = () => (step === 3 ? goBack() : go(step + 1));

  function finish() {
    if (root.hidden) return;
    cancelIdleAdvance();
    cancelPull();
    filter.cancel();
    document.body.insertBefore(footer, afterFooter);
    footer.inert = !!dialog?.open;
    cancelAnimationFrame(raf);
    clearTimeout(settle);
    raf = 0;
    root.hidden = true;
    container.removeAttribute("data-covered");
    for (const node of overview) node.inert = false;
    if (origin.source instanceof HTMLCanvasElement)
      origin.source.style.visibility = "";
    touchStart = undefined;
    pointers.reset();
    if (isOpen())
      (origin.source.closest("button") ?? origin.source).focus({
        preventScroll: true,
      });
  }

  function leave(navigate = true) {
    if (root.hidden || closing) return;
    go(0, undefined, true);
    closing = true;
    // While the detail covers the atlas, fit all fields and measure the
    // real destination again. This also handles orientation changes.
    if (origin.returnTarget) {
      const { x, y, size } = origin.returnTarget();
      origin = { ...origin, x, y: y - root.getBoundingClientRect().top, size };
    }
    if (navigate) onLeave();
    request();
  }

  function goBack() {
    const previous = previousStep();
    if (previous < 0) leave();
    else go(previous);
  }

  back.onclick = goBack;
  get(".exit").onclick = () => (dialog ? dialog.close() : leave());
  dialog?.addEventListener("close", finish);
  new MutationObserver(() => {
    if (root.hidden) return;
    colorize();
    request();
  }).observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-theme"],
  });
  new ResizeObserver(() => measure()).observe(stage);
  animateVisible(canvas, () => {
    if (!root.hidden && !raf && progress < 0.671) paint();
  });

  function enter(group: Group, from: Origin, view?: JourneyView) {
    if (!root.hidden) return;
    closing = false;
    touchStart = undefined;
    pointers.reset();
    currentCard = currentTopic = -1;
    focusedTopic = -1;
    zoomUntil = 0;
    retreat = 0;
    // Freeze the atlas as soon as the transition starts, including the
    // return flight. The last painted thumbnails stay visible behind it.
    container.setAttribute("data-covered", "");
    entrance = reduced.matches || view ? 1 : 0;
    step = -1;
    resetList = false;
    aimYaw =
      aimPitch =
      yaw =
      pitch =
      progress =
      target =
      panX =
      panY =
      goalX =
      goalY =
        0;
    if (view) progress = target = stops[view.step];
    build(group);
    searchList(view?.step === 3 ? (view.within ?? "") : "", true);
    for (const node of overview) node.inert = true;
    if (from.source instanceof HTMLCanvasElement)
      from.source.style.visibility = "hidden";
    // Discard the previous group's DOM while hidden, before measuring the new one.
    root.hidden = false;
    origin = { ...from, y: from.y - root.getBoundingClientRect().top };
    positionList(
      rows.find((row) => !row.hidden && row.dataset.id === view?.recordId),
    );
    stage.focus({ preventScroll: true });
    lastTime = performance.now();
    measure(true);
    request();
    scheduleIdleAdvance(view);
  }
  function restore(key: string, view: JourneyView) {
    if (root.hidden || closing || key !== groupKey) return false;
    if (view.step === 3) {
      searchList(view.within ?? "", true);
      positionList(
        rows.find((row) => !row.hidden && row.dataset.id === view.recordId),
      );
    }
    go(view.step, undefined, true);
    return true;
  }

  return {
    enter,
    restore,
    reset: finish,
    leave: () => leave(false),
    back: goBack,
    cancelPending: () => filter.cancel(),
  };
}
