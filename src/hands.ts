// Keep the server-rendered cover until the art for this question is ready.
// #340's drawing uses 111 frames at 30 fps. Only the active canvas needs a clock.
function createPainter() {
  let frame = 0;
  let request = 0;
  const images = new Map<string, Promise<unknown>>();
  return async (slide: HTMLElement, visible: boolean, animate: boolean) => {
    const token = ++request;
    cancelAnimationFrame(frame);
    const canvas = slide.querySelector("canvas");
    if (!canvas || !visible) return;
    const id = slide.dataset.lesson!;
    const value = Number(slide.dataset.value);
    const cover = slide.querySelector<HTMLImageElement>(".plate img")!;
    const changed =
      ["average", "position", "mean"].includes(id) &&
      value !== Number(slide.dataset.start);
    cover.style.visibility = changed ? "hidden" : "";
    canvas.hidden = true;
    if (!animate && !changed) return;

    try {
      const { loadScene, drawScene } = await import("./checkMotion.mjs");
      if (token !== request) return;
      if (!images.has(id)) {
        const base = new URL("../", cover.src);
        images.set(
          id,
          loadScene(id, (src: string) => new URL(src, base).href),
        );
      }
      const art = await images.get(id);
      if (token !== request) return;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      const width = Math.ceil((cover.clientWidth * devicePixelRatio) / 3) * 3;
      canvas.width = Math.min(1200, Math.max(540, width));
      canvas.height = (canvas.width * 2) / 3;
      ctx.setTransform(canvas.width / 1200, 0, 0, canvas.width / 1200, 0, 0);
      const start = performance.now();
      let last = -1;
      function draw(now: number) {
        const f = animate
          ? Math.min(110, Math.floor((now - start) * 0.03))
          : 110;
        if (last !== f) drawScene(ctx, id, art, f, value);
        last = f;
        if (f < 110) frame = requestAnimationFrame(draw);
      }
      draw(start);
      cover.style.visibility = "hidden";
      canvas.hidden = false;
    } catch {
      // A failed image must not suppress the condition, result or evidence link.
      images.delete(id);
    }
  };
}

function selectValue(slide: HTMLElement, value: number) {
  slide.dataset.value = String(value);
  for (const el of slide.querySelectorAll<HTMLElement>("[data-result]"))
    el.hidden = Number(el.dataset.result) !== value;
  for (const button of slide.querySelectorAll<HTMLButtonElement>(
    "[data-preset]",
  ))
    button.setAttribute(
      "aria-pressed",
      String(Number(button.dataset.preset) === value),
    );

  const toggle = slide.querySelector<HTMLButtonElement>(".recalculate");
  if (toggle) {
    toggle.setAttribute("aria-pressed", String(!!value));
    toggle.querySelector("span")!.textContent = value ? "收起算式" : "看怎么算";
    return;
  }
  const link = slide.querySelector<HTMLAnchorElement>("[data-detail]")!;
  const url = new URL(link.href);
  url.searchParams.set("v", String(value));
  link.href = url.href;
  const counter = slide.querySelector(".chart-label b");
  if (counter) counter.textContent = String(value);
  const votes = slide.querySelector(".vote-grid");
  if (votes) {
    votes.setAttribute(
      "aria-label",
      value + " 人答是，" + (10 - value) + " 人答否",
    );
    votes.querySelectorAll("i").forEach((vote, i) => {
      vote.textContent = i < value ? "是" : "否";
      vote.classList.toggle("yes", i < value);
    });
  }
  const order = slide.querySelector(".order-visual");
  if (order) {
    const pair = order.querySelector("div:last-of-type")!.children;
    pair[0].textContent = value ? "对调后" : "答案顺序";
    pair[1].textContent = value ? "B" : "A";
    pair[2].textContent = value ? "A" : "B";
    order.querySelector("small")!.textContent = value
      ? "调过顺序的 " + value + " 对，全部猜错"
      : "每对都是 A、B，固定猜法全对";
  }
}

export function setupHands(root: HTMLElement) {
  const slides = [...root.querySelectorAll<HTMLElement>("[data-lesson]")];
  const stage = root.querySelector<HTMLElement>(".slides")!;
  const reel = root.querySelector<HTMLElement>(".reel")!;
  const rotation = reel.querySelector("button")!;
  const which = reel.querySelector<HTMLButtonElement>(".which")!;
  const menu = reel.querySelector<HTMLElement>("#all-lessons")!;
  const buttons = [...menu.querySelectorAll("button")];
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const saveData = (
    navigator as Navigator & { connection?: { saveData?: boolean } }
  ).connection?.saveData;
  const saved = history.state?.hands;
  const paint = createPainter();
  const swarm = document.querySelector<HTMLDialogElement>("#swarm");
  let index = Math.max(
    0,
    slides.findIndex((s) => s.dataset.lesson === saved?.id),
  );
  let running = !reduced.matches && !saveData && !saved?.paused;
  let hovered = false;
  let inView = false;
  let timer = 0;

  function remember() {
    const values = Object.fromEntries(
      slides.map((s) => [s.dataset.lesson, s.dataset.value]),
    );
    const hands = {
      id: slides[index].dataset.lesson,
      values,
      paused: !running,
    };
    history.replaceState({ ...history.state, hands }, "");
  }
  function visible() {
    return (
      inView &&
      !document.hidden &&
      !swarm?.open &&
      !document.activeElement?.closest(".hero form")
    );
  }
  function schedule() {
    clearTimeout(timer);
    const cycling = running && visible() && !hovered && menu.hidden;
    root.toggleAttribute("data-advancing", cycling);
    root.toggleAttribute("data-running", running);
    stage.setAttribute("aria-live", cycling ? "off" : "polite");
    rotation.title = running ? "暂停轮播" : "播放轮播";
    rotation.setAttribute("aria-label", rotation.title);
    if (cycling) timer = window.setTimeout(() => show(index + 1), 12500);
  }
  function updateMotion() {
    schedule();
    paint(slides[index], visible(), running && !reduced.matches && !saveData);
  }
  function openMenu(open: boolean) {
    menu.hidden = !open;
    which.setAttribute("aria-expanded", String(open));
    schedule();
  }
  function show(next: number, manual = false) {
    if (manual) running = false;
    if (!menu.hidden) {
      openMenu(false);
      which.focus({ preventScroll: true });
    }
    index = (next + slides.length) % slides.length;
    root.dataset.slide = slides[index].dataset.lesson;
    which.querySelector("span")!.textContent =
      index + 1 + " / " + slides.length;
    slides.forEach((slide, i) => {
      slide.hidden = i !== index;
      buttons[i].setAttribute("aria-pressed", String(i === index));
    });
    if (manual) remember();
    schedule();
    paint(
      slides[index],
      visible(),
      !reduced.matches && !saveData && (manual || running),
    );
  }
  function pause() {
    running = false;
    remember();
    updateMotion();
  }
  for (const slide of slides) {
    const value = saved?.values?.[slide.dataset.lesson!];
    const valid = [
      ...slide.querySelectorAll<HTMLElement>("[data-result]"),
    ].some((el) => el.dataset.result === value);
    selectValue(slide, Number(valid ? value : slide.dataset.start));
    slide
      .querySelectorAll<HTMLButtonElement>("[data-preset], .recalculate")
      .forEach((button) => {
        button.onclick = () => {
          selectValue(
            slide,
            button.dataset.preset === undefined
              ? 1 - Number(slide.dataset.value)
              : Number(button.dataset.preset),
          );
          pause();
        };
      });
    slide.querySelector<HTMLAnchorElement>("[data-detail]")!.onclick = pause;
  }
  rotation.onclick = () => {
    running = !running;
    hovered = false;
    remember();
    updateMotion();
  };
  for (const arrow of reel.querySelectorAll<HTMLButtonElement>("[data-step]"))
    arrow.onclick = () => show(index + Number(arrow.dataset.step), true);
  buttons.forEach((button, i) => (button.onclick = () => show(i, true)));
  which.onclick = () => openMenu(menu.hidden);
  root.addEventListener("keydown", (event) => {
    if (event.altKey || event.metaKey || event.ctrlKey) return;
    const key = event.key;
    if (key === "Escape" && !menu.hidden) {
      openMenu(false);
      which.focus();
    } else if (key === "ArrowLeft" || key === "ArrowRight") {
      show(index + (key === "ArrowRight" ? 1 : -1), true);
    } else if (
      event.target === which &&
      ["ArrowUp", "ArrowDown"].includes(key)
    ) {
      openMenu(true);
      buttons[index].focus();
    } else if (
      menu.contains(event.target as Node) &&
      ["ArrowDown", "ArrowUp", "Home", "End"].includes(key)
    ) {
      const next =
        buttons.indexOf(event.target as HTMLButtonElement) +
        (key === "ArrowDown" ? 1 : -1);
      buttons[
        key === "Home"
          ? 0
          : key === "End"
            ? buttons.length - 1
            : (next + buttons.length) % buttons.length
      ].focus();
    } else return;
    event.preventDefault();
  });
  for (const name of ["pointerdown", "focusin"])
    document.addEventListener(name, (e) => {
      if (!menu.hidden && !which.parentElement!.contains(e.target as Node))
        openMenu(false);
    });
  root.addEventListener("focusin", (e) => {
    if (
      (e.target as Element).matches(":focus-visible") &&
      !root.contains(e.relatedTarget as Node)
    )
      pause();
  });
  root.addEventListener("mouseenter", () => {
    hovered = matchMedia("(hover: hover)").matches;
    schedule();
  });
  root.addEventListener("mouseleave", () => {
    hovered = false;
    schedule();
  });
  let start: Touch | undefined;
  stage.addEventListener(
    "touchstart",
    (e) => {
      start =
        e.touches.length === 1 && !(e.target as Element).closest("button, a")
          ? e.touches[0]
          : undefined;
    },
    { passive: true },
  );
  stage.addEventListener("touchcancel", () => (start = undefined));
  stage.addEventListener("touchend", (e) => {
    if (!start) return;
    const dx = e.changedTouches[0].clientX - start.clientX;
    const dy = e.changedTouches[0].clientY - start.clientY;
    start = undefined;
    if (Math.abs(dx) > Math.max(54, 1.6 * Math.abs(dy)))
      show(index + (dx < 0 ? 1 : -1), true);
  });
  reduced.addEventListener("change", pause);
  document.addEventListener("visibilitychange", updateMotion);
  const search = document.querySelector(".hero form");
  search?.addEventListener("focusin", updateMotion);
  search?.addEventListener("focusout", () =>
    requestAnimationFrame(updateMotion),
  );
  if (swarm)
    new MutationObserver(updateMotion).observe(swarm, {
      attributeFilter: ["open"],
    });
  new IntersectionObserver(
    ([entry]) => {
      inView = entry.intersectionRatio >= 0.25;
      updateMotion();
    },
    { threshold: 0.25 },
  ).observe(root);
  show(index);
  reel.hidden = false;
  root.setAttribute("data-ready", "");
}
