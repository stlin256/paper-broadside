import { animateVisible, reduced, seconds } from "./particle-motion";

// The home illustration and the transition into the atlas share coordinates.
export const width = 480;
export const height = 320;

// A sunflower spiral avoids grid lines. Keep the jitter stable across themes.
export function scatter(
  width: number,
  height: number,
  step: number,
  jitter: number,
  add: (x: number, y: number, noise: number) => void,
) {
  const goldenAngle = Math.PI * (3 - Math.sqrt(5));
  let seed = 42;
  const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const limit = (width ** 2 + height ** 2) / (4 * step);
  for (let n = 0; n < limit; n++) {
    const distance = Math.sqrt(n * step);
    const x = width / 2 + Math.cos(n * goldenAngle) * distance + (random() - 0.5) * jitter;
    const y = height / 2 + Math.sin(n * goldenAngle) * distance + (random() - 0.5) * jitter;
    if (x >= 0 && y >= 0 && x < width && y < height) add(x, y, random());
  }
}

type Dot = {
  x: number;
  y: number;
  radius: number;
  dx: number;
  dy: number;
  px: number;
  py: number;
  float?: boolean;
};
export type Palette = Map<string, Dot[]>;

function sample(image: HTMLImageElement, dark: boolean) {
  const source = document.createElement("canvas");
  source.width = width;
  source.height = height;
  const ctx = source.getContext("2d");
  const colors: Palette = new Map();
  if (!ctx) return colors;
  ctx.drawImage(image, 0, 0, width, height);
  const pixels = ctx.getImageData(0, 0, width, height).data;

  // A tighter sampling keeps the still frame close to the source artwork. The
  // cached frame means the denser point cloud does not add work to idle frames.
  scatter(width, height, 1.55, 0.65, (x, y, noise) => {
    const i = (Math.floor(y) * width + Math.floor(x)) * 4;
    const alpha = pixels[i + 3] / 255;
    if (alpha < 0.25) return;

    const r = pixels[i],
      g = pixels[i + 1],
      b = pixels[i + 2];
    const gray = 0.3 * r + 0.6 * g + 0.1 * b;
    // Vary ink coverage with contrast, and batch similar colors in one path.
    const contrast = dark ? gray / 255 : 1 - gray / 255;
    const radius = (0.49 + contrast * 0.55 + noise * 0.18) * Math.sqrt(alpha);
    const tone = dark ? Math.pow(gray / 255, 0.43) * 255 : gray * 0.9;
    const tint = (v: number) => Math.round((tone + (v - gray) * 1.65) / 16) * 16;
    const color = `rgb(${tint(r)} ${tint(g)} ${tint(b)})`;
    if (!colors.has(color)) colors.set(color, []);
    colors.get(color)!.push({
      x,
      y,
      radius,
      dx: 0,
      dy: 0,
      px: x,
      py: y,
    });
  });
  return colors;
}

type FloatDot = { dot: Dot; phase: number; speed: number; ampX: number; ampY: number };
type FloatPalette = Map<string, FloatDot[]>;

function selectFloatDots(colors: Palette) {
  const floating: FloatPalette = new Map();
  let serial = 0;
  for (const [color, dots] of colors) {
    for (const dot of dots) {
      const i = serial++;
      // Keep most points fixed so the silhouette stays faithful and the idle
      // frame remains cheap. The cadence is deterministic across reloads.
      if (i % 19 !== 0) continue;
      dot.float = true;
      if (!floating.has(color)) floating.set(color, []);
      floating.get(color)!.push({
        dot,
        phase: (i * 0.75487766) % (Math.PI * 2),
        speed: 0.42 + (i % 5) * 0.025,
        ampX: 0.22 + (i % 3) * 0.08,
        ampY: 0.52 + (i % 4) * 0.08,
      });
    }
  }
  return floating;
}

function paintFloatDots(ctx: CanvasRenderingContext2D, floating: FloatPalette, time: number) {
  for (const [color, dots] of floating) {
    ctx.fillStyle = color;
    ctx.beginPath();
    for (const { dot, phase, speed, ampX, ampY } of dots) {
      const dx = (Math.sin(phase + time * speed) - Math.sin(phase)) * ampX;
      const dy = (Math.sin(phase * 0.73 + time * speed * 0.82) - Math.sin(phase * 0.73)) * ampY;
      const x = dot.x + dx;
      const y = dot.y + dy;
      dot.px = x;
      dot.py = y;
      ctx.moveTo(x + dot.radius, y);
      ctx.arc(x, y, dot.radius, 0, Math.PI * 2);
    }
    ctx.fill();
  }
}

function paintArt(
  ctx: CanvasRenderingContext2D,
  colors: Palette,
  decay: number,
  disturbed: boolean,
  skipFloat: boolean,
) {
  let moving = false;
  for (const [color, dots] of colors) {
    ctx.fillStyle = color;
    ctx.beginPath();
    for (const dot of dots) {
      if (skipFloat && dot.float) continue;
      if (disturbed) {
        dot.dx *= decay;
        dot.dy *= decay;
        if (Math.abs(dot.dx) + Math.abs(dot.dy) > 0.02) moving = true;
        else dot.dx = dot.dy = 0;
      }
      let x = dot.x + dot.dx;
      let y = dot.y + dot.dy;
      dot.px = x;
      dot.py = y;
      ctx.moveTo(x + dot.radius, y);
      ctx.arc(x, y, dot.radius, 0, Math.PI * 2);
    }
    ctx.fill();
  }
  return moving;
}

export function heroParticles(
  art: HTMLElement,
  viewer: { ready: (colors: Palette) => void; open: () => void },
) {
  const image = art.querySelector("img")!;
  const button = art.querySelector<HTMLButtonElement>(".swarm-trigger")!;
  const canvas = button.querySelector("canvas")!;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const scale = Math.min(2, Math.max(1.25, window.devicePixelRatio || 1));
  canvas.width = width * 1.2 * scale;
  canvas.height = height * 1.2 * scale;
  const setArtTransform = (context: CanvasRenderingContext2D) =>
    context.setTransform(scale, 0, 0, scale, width * 0.1 * scale, height * 0.1 * scale);
  setArtTransform(ctx);
  let colors: Palette = new Map();
  let floating: FloatPalette = new Map();
  let staticFrame: HTMLCanvasElement | undefined;
  let frame = 0,
    lastTime = 0,
    disturbed = false;

  const draw = (time = 0) => {
    const now = time || performance.now();
    const decay = lastTime ? Math.exp(-Math.max(0, now - lastTime) / 155) : 0;
    lastTime = now;
    if (disturbed) {
      setArtTransform(ctx);
      ctx.clearRect(-width / 10, -height / 10, width * 1.2, height * 1.2);
      disturbed = paintArt(ctx, colors, decay, true, false);
    } else if (staticFrame) {
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(staticFrame, 0, 0);
      setArtTransform(ctx);
      paintFloatDots(ctx, floating, seconds);
    }
    frame = disturbed ? requestAnimationFrame(draw) : 0;
  };

  function load() {
    if (!image.naturalWidth) return;
    colors = sample(image, document.documentElement.dataset.theme === "dark");
    if (!colors.size) return;
    floating = selectFloatDots(colors);
    const base = document.createElement("canvas");
    base.width = canvas.width;
    base.height = canvas.height;
    const baseCtx = base.getContext("2d");
    if (!baseCtx) return;
    setArtTransform(baseCtx);
    paintArt(baseCtx, colors, 0, false, true);
    staticFrame = base;
    disturbed = false;
    cancelAnimationFrame(frame);
    frame = 0;
    draw();
    button.hidden = false;
    art.dataset.ready = "";
    viewer.ready(colors);
  }

  let previous: { x: number; y: number } | undefined;
  let down: { x: number; y: number } | undefined;
  button.addEventListener("pointerdown", (event) => {
    down = { x: event.clientX, y: event.clientY };
  });
  button.addEventListener("pointermove", (event) => {
    if (reduced.matches || !event.isPrimary) return;
    const box = button.getBoundingClientRect();
    const scale = Math.min(box.width / width, box.height / height);
    const x = (event.clientX - box.left - box.width / 2) / scale + width / 2;
    const y = (event.clientY - box.top - box.height / 2) / scale + height / 2;
    const vx = previous ? x - previous.x : event.movementX / scale;
    const vy = previous ? y - previous.y : event.movementY / scale;
    previous = { x, y };
    const speed = Math.min(1, Math.hypot(vx, vy) / 16);
    const pushX = Math.max(-24, Math.min(24, vx));
    const pushY = Math.max(-24, Math.min(24, vy));
    for (const dots of colors.values()) {
      for (const dot of dots) {
        const dx = dot.x + dot.dx - x;
        const dy = dot.y + dot.dy - y;
        const distance = (dx * dx + dy * dy) / (72 * 72);
        if (distance >= 1) continue;
        const force = (1 - distance) ** 2 * dot.radius * 0.47;
        dot.dx += force * (dx * speed + pushX);
        dot.dy += force * (dy * speed + pushY);
      }
    }
    disturbed = true;
    if (!frame) {
      lastTime = performance.now();
      frame = requestAnimationFrame(draw);
    }
  });
  button.addEventListener("pointerleave", () => {
    previous = undefined;
  });
  button.addEventListener("click", (event) => {
    if (event.detail && down && Math.hypot(event.clientX - down.x, event.clientY - down.y) > 7) return;
    cancelAnimationFrame(frame);
    frame = 0;
    viewer.open();
  });
  reduced.addEventListener("change", load);
  const dialog = document.querySelector<HTMLDialogElement>("#swarm")!;
  animateVisible(art, () => {
    if (!frame && colors.size && !dialog.open) draw();
  });
  new MutationObserver(load).observe(document.documentElement, {
    attributeFilter: ["data-theme"],
  });
  image.addEventListener("load", load);
  if (image.complete) load();
}
