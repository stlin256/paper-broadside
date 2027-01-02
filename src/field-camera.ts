import { bound, ease, type Point } from "./journey-layout";

// Both maps enter the group under the cursor at the same zoom level.
export const enterZoom = 2.6;

export function wheelZoom(event: WheelEvent, height: number) {
  const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? height : 1;
  return Math.exp(event.deltaY * unit * (event.ctrlKey ? -0.014 : 0.0033));
}

export function fieldCamera(gallery: HTMLElement, reset: HTMLElement) {
  const content = gallery.querySelector<HTMLElement>(".atlas")!;
  let zoom = 1,
    x = 0,
    y = 0,
    moved = false,
    settleTimer = 0,
    settleFrame = 0;
  const points = new Map<number, Point>();

  function cancelSettle() {
    window.clearTimeout(settleTimer);
    settleTimer = 0;
    if (settleFrame) {
      cancelAnimationFrame(settleFrame);
      settleFrame = 0;
    }
  }

  function apply() {
    if (zoom === 1) x = y = 0;
    else {
      x = bound(x, 0, gallery.clientWidth * (1 - zoom));
      y = bound(y, 0, gallery.clientHeight - content.scrollHeight * zoom);
    }
    content.style.transform = zoom === 1 ? "" : `translate(${x}px,${y}px) scale(${zoom})`;
    gallery.toggleAttribute("data-zoom", zoom > 1);
    const style = content.style;
    style.setProperty("--size", String(1 - 0.43 * ease(1, 2.1, zoom)));
    style.setProperty("--text", String((1 + 0.18 * ease(1, 2.4, zoom)) / zoom));
    style.setProperty("--pair1", String(ease(1.58, 2.03, zoom)));
    style.setProperty("--pair2", String(ease(1.84, 2.32, zoom)));
    style.setProperty("--pair3", String(ease(2.02, enterZoom, zoom)));
    reset.hidden = zoom === 1;
  }

  function settle() {
    settleTimer = 0;
    if (zoom <= 1 || gallery.hidden || gallery.closest("[inert]")) return;
    const start = performance.now();
    const startZoom = zoom,
      startX = x,
      startY = y;
    function tick(now: number) {
      const t = Math.min(1, (now - start) / 560);
      // Critically damped return with a small decaying oscillation. It feels
      // elastic while always landing on the stable atlas scale.
      const spring = Math.min(1, Math.max(0, 1 - Math.exp(-8 * t) * (1 + 8 * t)
        + Math.sin(t * 18) * Math.exp(-6 * t) * 0.08));
      zoom = startZoom + (1 - startZoom) * spring;
      x = startX * (1 - spring);
      y = startY * (1 - spring);
      apply();
      if (t < 1) settleFrame = requestAnimationFrame(tick);
      else {
        settleFrame = 0;
        zoom = 1;
        x = y = 0;
        apply();
      }
    }
    settleFrame = requestAnimationFrame(tick);
  }

  function queueSettle() {
    window.clearTimeout(settleTimer);
    if (zoom <= 1 || gallery.hidden || gallery.closest("[inert]")) return;
    settleTimer = window.setTimeout(settle, 180);
  }

  function magnify(factor: number, cx: number, cy: number) {
    if (gallery.closest("[inert]")) return;
    cancelSettle();
    const rect = gallery.getBoundingClientRect();
    const z = bound(zoom * factor, enterZoom, 1);
    // The browser can deliver the whole gesture to the first wheel target
    // or to a captured finger, even after the pointer has moved.
    if (z === enterZoom && factor > 1) {
      const field = document.elementFromPoint(cx, cy)?.closest<HTMLButtonElement>(".field");
      if (field && content.contains(field)) {
        points.clear();
        gallery.removeAttribute("data-pan");
        zoom = 1;
        x = y = 0;
        apply();
        field.click();
        return;
      }
    }
    if (z === zoom) return;
    const u = cx - rect.left,
      v = cy - rect.top;
    x = u + ((x - u) * z) / zoom;
    y = v + ((y - v - gallery.scrollTop) * z) / zoom;
    gallery.scrollTop = 0;
    zoom = z;
    apply();
  }
  function home(anchor?: HTMLElement) {
    cancelSettle();
    zoom = 1;
    points.clear();
    gallery.removeAttribute("data-pan");
    if (!anchor) gallery.scrollTop = 0;
    apply();
    // On phones the original row may be far below the fold.
    anchor?.closest("button")?.scrollIntoView({ block: "nearest", behavior: "instant" });
  }
  gallery.addEventListener(
    "wheel",
    (e) => {
      // With matching rows below the atlas, let a normal wheel reach them.
      if (zoom === 1 && !e.ctrlKey &&
          (gallery.scrollHeight > gallery.clientHeight + 1 || gallery.closest("[data-query]"))) return;
      e.preventDefault();
      magnify(wheelZoom(e, gallery.clientHeight), e.clientX, e.clientY);
      queueSettle();
    },
    { passive: false },
  );
  gallery.onpointerdown = (e) => {
    if (e.button !== 0) return;
    cancelSettle();
    moved = false;
    points.set(e.pointerId, { x: e.clientX, y: e.clientY });
  };
  gallery.onpointermove = (e) => {
    const prev = points.get(e.pointerId);
    if (!prev) return;
    const dx = e.clientX - prev.x,
      dy = e.clientY - prev.y;
    if (!moved && Math.hypot(dx, dy) < 5) return;
    if (points.size < 2 && zoom === 1) return;
    moved = true;
    gallery.setPointerCapture(e.pointerId);
    gallery.toggleAttribute("data-pan", true);
    points.delete(e.pointerId);
    const other = points.values().next().value;
    points.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (other) {
      const before = Math.hypot(prev.x - other.x, prev.y - other.y);
      if (before)
        magnify(
          (Math.hypot(e.clientX - other.x, e.clientY - other.y) / before) ** 2,
          (e.clientX + other.x) / 2,
          (e.clientY + other.y) / 2,
        );
    } else {
      x += dx;
      y += dy;
      apply();
    }
  };
  gallery.onpointerup = gallery.onpointercancel = (e) => {
    points.delete(e.pointerId);
    if (!points.size) {
      gallery.removeAttribute("data-pan");
      queueSettle();
    }
  };
  gallery.onpointerleave = (e) => {
    points.delete(e.pointerId);
    if (!points.size) queueSettle();
  };
  gallery.addEventListener(
    "click",
    (e) => {
      if (moved && e.detail) {
        e.preventDefault();
        e.stopPropagation();
      }
    },
    true,
  );
  reset.onclick = () => home();
  new ResizeObserver(() => {
    if (!gallery.hidden) apply();
  }).observe(gallery);
  return home;
}
