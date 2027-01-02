// Parametric point sculptures. Each point keeps its depth so the surface can
// turn towards the pointer without resampling or stretching a bitmap.
import { animateVisible, compact, seconds } from "./particle-motion";
import { modelSpacing } from "./particle-budget";
import { model } from "./point-models";
import catalog from "./disciplines.json";

const { cos, sin, PI } = Math;
const tau = 2 * PI;

export const subjects: Record<string, [string, string, string]> = {
  "cs.CL": ["计算与语言", "#284cba", "#91baff"],
  "cs.RO": ["机器人学", "#bc4925", "#ff986f"],
  "cs.CV": ["计算机视觉", "#00776b", "#65d9c6"],
  "cs.LG": ["机器学习", "#7441ad", "#c7a5ff"],
  "cs.AI": ["人工智能", "#ab6810", "#ffc371"],
  "eess.AS": ["音频与语音处理", "#9a395f", "#ff92b2"],
  "cs.SD": ["声音计算", "#026b91", "#7ed4fd"],
  "cs.SE": ["软件工程", "#477535", "#add885"],
  "cs.AR": ["硬件架构", "#965022", "#f5b18a"],
  "cs.CR": ["密码学与安全", "#534fa5", "#aaa9ff"],
  "cs.CY": ["计算机与社会", "#9b4050", "#ff9a9e"],
  "cs.DC": ["分布式与并行计算", "#0b7664", "#65ccb0"],
  "cs.PL": ["编程语言", "#315fa4", "#81baff"],
  "cs.SI": ["社会与信息网络", "#8b4c96", "#e5a0ea"],
  "physics.ao-ph": ["大气与海洋物理", "#18638d", "#89cff3"],
  other: ["无 arXiv 分类", "#696961", "#c8c6bc"],
  pending: ["待分类", "#676760", "#c8c6bc"],
};
const hues = [
  ["#315bb8", "#94b8ff"], ["#00776b", "#65d9c6"], ["#ae481e", "#ff996b"],
  ["#7943a9", "#c7a5ff"], ["#9e395d", "#ff95b8"], ["#316f30", "#a6da83"],
  ["#96600b", "#ffcb72"], ["#06678c", "#7ed4fd"], ["#514fad", "#aaa9ff"],
  ["#9b4050", "#ff9a9e"], ["#804681", "#efa6ed"],
];
const paletteOrder = ["17", "22", "27", "20", "13", "33", "14", "19", "24", "28", "35"];
for (const [index, [key, field]] of Object.entries(catalog.fields).entries()) {
  const i = paletteOrder.indexOf(key);
  const [light, dark] = hues[i < 0 ? index % hues.length : i];
  subjects[key] = [field.name, light, dark];
}
export const subfields: Record<string, string> = Object.assign(
  {}, ...Object.values(catalog.fields).map((field) => field.subfields),
);

const cache = new Map<string, ReturnType<typeof model>>();
export function projectShape(
  code: string,
  size: number,
  yaw: number,
  pitch: number,
  emit: (x: number, y: number, radius: number, layer: number, index: number) => void,
  fine = false,
  density = 1,
) {
  const spacing = modelSpacing(fine, compact.matches);
  const key = code + "@" + spacing;
  if (!cache.has(key)) cache.set(key, model(code, spacing));
  const points = cache.get(key)!;
  // Keep the face readable even at the extremes of the idle motion.
  const t = seconds;
  yaw += 0.15 * sin(t * 0.76);
  pitch += 0.1 * sin(t * 0.93);
  const cy = cos(yaw), sy = sin(yaw), cp = cos(pitch), sp = sin(pitch);
  const swing = 0.5 - 0.5 * cos(t * 1.7);
  const pivot = code === "gauge" ? 0.38 * sin(t) : 0.22 * swing;
  const c = cos(pivot), s = sin(pivot);
  for (let i = 0; i < points.length; i++) {
    // Thin the moving surface before projecting it. Preserve point identities
    // so the same dots follow their orbits while moving in either direction.
    if (density < 1 && (i * 0.569840291) % 1 > density) continue;
    let [x, y, z, part] = points[i];
    if (code === "cs.SD") y *= 0.87 + 0.21 * sin(t * 3.7 - x * 0.047);
    if (part) {
      // Rotate each jaw about its pin. Keep the workpiece and wrist fixed.
      if (code === "cs.RO" || code === "gauge") {
        const ox = code === "cs.RO" ? 76 + part * 13 : 0;
        const oy = code === "cs.RO" ? -5 : 22;
        const dx = x - ox, dy = y - oy;
        x = ox + dx * c + dy * s * part;
        y = oy + dy * c - dx * s * part;
      } else if (code === "cs.CV") {
        x += 12 * sin(t * 1.1);
      } else if (code === "physics.ao-ph") {
        y += 9 * sin(x * 0.072 - t * 2.3);
      }
    }
    x /= 100;
    y /= 100;
    z /= 100;
    const depth = z * cy - x * sy;
    const front = depth * cp + y * sp;
    const scale = size * (1 + front * 0.085);
    const px = (x * cy + z * sy) * scale;
    const py = (y * cp - depth * sp) * scale;
    const layer = Math.max(0, Math.min(7, Math.floor(4 + 5 * front)));
    // Widen sparser dots to retain the silhouette at thumbnail size.
    const r = fine
      ? Math.min(3, (0.0035 + 0.00048 * layer) * Math.max(135, size) * spacing / 1.8)
      : size * (0.009 + layer * 0.0014) * spacing / 3.6;
    emit(px, py, r, layer, i);
  }
}

function drawShape(ctx: CanvasRenderingContext2D, code: string, size: number, yaw: number, pitch: number) {
  const color = subjects[code] ?? subjects.other;
  const layers = Array.from({ length: 8 }, () => new Path2D());
  projectShape(code, size, yaw, pitch, (px, py, r, layer) => {
    layers[layer].moveTo(px + r, py);
    layers[layer].arc(px, py, r, 0, tau);
  });
  ctx.fillStyle = document.documentElement.dataset.theme === "dark" ? color[2] : color[1];
  layers.forEach((path, index) => {
    ctx.globalAlpha = 0.2 + index * 0.11;
    ctx.fill(path);
  });
  ctx.globalAlpha = 1;
}

export function fieldIcon(button: HTMLButtonElement, code: string, caption: string, still: MediaQueryList) {
  const canvas = button.querySelector("canvas")!;
  const scale = compact.matches ? 0.5 : 0.75;
  canvas.width *= scale;
  canvas.height *= scale;
  const ctx = canvas.getContext("2d")!;
  const [name, light, dark] = subjects[code] ?? [code, "#696961", "#c8c6bc"];
  button.querySelector("strong")!.textContent = name;
  button.querySelector("small")!.textContent = caption;
  let yaw = 0,
    pitch = 0,
    dx = 0,
    dy = 0;
  function draw() {
    button.style.setProperty("--tone", document.documentElement.dataset.theme === "dark" ? dark : light);
    yaw += (dx - yaw) * 0.25;
    pitch += (dy - pitch) * 0.25;
    ctx.setTransform(scale, 0, 0, scale, canvas.width / 2, canvas.height / 2);
    ctx.clearRect(-280, -188, 560, 376);
    drawShape(ctx, code, 142, yaw, pitch);
  }
  button.onpointermove = (e) => {
    if (still.matches || e.pointerType === "touch") return;
    const box = button.getBoundingClientRect();
    dx = (e.clientX - box.left) / box.width - 0.5;
    dy = 0.5 - (e.clientY - box.top) / box.height;
  };
  button.onpointerleave = () => {
    dx = dy = 0;
  };
  draw();
  const dispose = animateVisible(canvas, () => {
    if (!button.closest("[data-covered], [data-flying]")) draw();
  });
  return Object.assign(draw, { dispose, pose: () => ({ yaw, pitch }) });
}
