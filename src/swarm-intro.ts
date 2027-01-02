import { width, height, type Palette } from "./hero-particles";
import { projectShape, subjects } from "./field-shapes";
import { ease, mix } from "./journey-layout";
import type { Group } from "./swarm-layout";

// Start at the actual, pointer-displaced cover frame. Sample each destination
// once instead of reprojecting all fifteen surfaces on every frame in flight.
export function openAtlas(gallery: HTMLElement, fields: Group[], palette: Palette) {
  const cover = document.querySelector<HTMLCanvasElement>(".swarm-trigger canvas")!;
  const source = cover.getBoundingClientRect();
  const fit = Math.min(source.width / (1.2 * width), source.height / (1.2 * height));
  const overlay = document.createElement("canvas");
  overlay.style.cssText = "position:absolute;inset:0;width:100%;height:100%;pointer-events:none";
  const screen = gallery.closest("dialog")!;
  const origin = screen.getBoundingClientRect();
  const ratio = Math.min(2, devicePixelRatio);
  overlay.width = screen.clientWidth * ratio;
  overlay.height = screen.clientHeight * ratio;
  const ctx = overlay.getContext("2d")!;
  ctx.scale(ratio, ratio);
  const area = gallery.getBoundingClientRect();
  const shapes = [...gallery.querySelectorAll("canvas")].flatMap((el, index) => {
    const rect = el.getBoundingClientRect();
    if (rect.top >= area.bottom || rect.bottom <= area.top) return [];
    const code = fields[index].code!;
    const tone = (subjects[code] ?? subjects.other)[
      document.documentElement.dataset.theme === "dark" ? 2 : 1
    ];
    const x = rect.left + rect.width / 2 - origin.left,
      y = rect.top + rect.height / 2 - origin.top;
    const size = 142 * Math.min(rect.width / 560, rect.height / 376);
    const points: { x: number; y: number; r: number }[] = [];
    projectShape(code, size, 0, 0, (a, b, r, _, i) => {
      if (i % 3 === 0) points.push({ x: x + a, y: y + b, r });
    });
    return [{ tone, points }];
  });
  if (!shapes.length) {
    screen.removeAttribute("data-opening");
    return;
  }
  const sx = source.left + source.width / 2 - origin.left;
  const sy = source.top + source.height / 2 - origin.top;
  let serial = 0;
  const colors = Array.from(palette, ([color, dots]) => ({
    color,
    dots: dots.map((dot) => {
      const i = serial++;
      const index = Math.floor(shapes.length * ((i * 0.618033989) % 1));
      const { points } = shapes[index];
      const dest = points[(i * 719) % points.length];
      const x = sx + (dot.px - width / 2) * fit,
        y = sy + (dot.py - height / 2) * fit;
      const u = (i * 0.75487766) % 1;
      return { x, y, r: dot.radius * fit, index, dest, delay: 0.16 * u, curve: 0.38 + u * 0.58 };
    }),
  }));
  screen.append(overlay);
  screen.setAttribute("data-flying", "");
  cover.style.visibility = "hidden";
  let frame = 0;
  const start = performance.now();
  function finish() {
    cancelAnimationFrame(frame);
    gallery.style.opacity = "";
    screen.removeAttribute("data-flying");
    screen.removeAttribute("data-opening");
    overlay.remove();
    cover.style.visibility = "";
    gallery.removeEventListener("pointerdown", finish);
    gallery.removeEventListener("wheel", finish);
    gallery.removeEventListener("scroll", finish);
    window.removeEventListener("resize", finish);
  }
  function tick(now: number) {
    const t = (now - start) / 1320;
    if (t >= 1 || gallery.hidden || !screen.open) return finish();
    gallery.style.opacity = String(ease(0.595, 0.97, t));
    if (t > 0.57) screen.removeAttribute("data-flying");
    ctx.clearRect(0, 0, overlay.width, overlay.height);
    const tint = ease(0.08, 0.51, t);
    const paths = shapes.map(() => new Path2D());
    for (const { color, dots } of colors) {
      if (tint < 1) ctx.beginPath();
      for (const { x, y, r, index, dest, delay, curve } of dots) {
        const f = ease(delay, 0.74 + delay, t);
        const bend = f * (1 - f) * curve;
        const a = mix(x, dest.x, f) - bend * (y - dest.y);
        const b = mix(y, dest.y, f) + bend * (x - dest.x);
        const radius = mix(r, dest.r, f);
        if (tint < 1) {
          ctx.moveTo(a + radius, b);
          ctx.arc(a, b, radius, 0, Math.PI * 2);
        }
        if (tint > 0) {
          const path = paths[index];
          path.moveTo(a + radius, b);
          path.arc(a, b, radius, 0, Math.PI * 2);
        }
      }
      if (tint < 1) {
        ctx.globalAlpha = 1 - tint;
        ctx.fillStyle = color;
        ctx.fill();
      }
    }
    ctx.globalAlpha = tint * (1 - ease(0.62, 0.92, t)) * 0.82;
    paths.forEach((path, i) => {
      ctx.fillStyle = shapes[i].tone;
      ctx.fill(path);
    });
    frame = requestAnimationFrame(tick);
  }
  gallery.addEventListener("pointerdown", finish);
  gallery.addEventListener("wheel", finish);
  gallery.addEventListener("scroll", finish);
  window.addEventListener("resize", finish);
  tick(start);
  return finish;
}
