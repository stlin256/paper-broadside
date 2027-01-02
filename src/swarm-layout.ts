import { scatter } from "./hero-particles";

export type Item = {
  url: string;
  id: string;
  category: string;
  title: string;
  paper: string;
  ids: string;
  fields: string[];
  text: string;
  arxiv?: string;
  subject?: string;
  field?: string;
  subfield?: string;
  topic?: string;
  work?: string;
  citation: string;
  venues: { name: string; year: string }[];
  scope: string;
};
export type Group = { name: string; items: Item[]; code?: string };

// Key by name so a change in case counts cannot swap the legend colors.
const issueStyles: Record<string, [shape: string, light: string, dark: string]> = {
  评测与结论: ["gauge", "#2655be", "#90baff"],
  评分实现: ["checklist", "#00786b", "#54d9bf"],
  具身与机器人: ["cs.RO", "#b8401b", "#ff9368"],
  数值与统计: ["chart", "#b03165", "#ff8dba"],
  基准与数据质量: ["database", "#7341b6", "#c5a1ff"],
  可复现性: ["repeat", "#3e731d", "#a5d977"],
  图表与图像: ["table", "#925906", "#ffca60"],
  公式与推导: ["formula", "#00709a", "#60cafa"],
  出版与伦理: ["folder", "#8e438e", "#f2a1e3"],
};

export function issueStyle(name: string) {
  const [shape, light, dark] = issueStyles[name] ?? ["folder", "#436380", "#a0c8de"];
  return { shape, tone: document.documentElement.dataset.theme === "dark" ? dark : light };
}

export function byIssue(items: Item[]): Group[] {
  const groups = new Map<string, Item[]>();
  for (const item of items) {
    const name = issueGroup(item.category);
    if (!groups.has(name)) groups.set(name, []);
    groups.get(name)!.push(item);
  }
  return Array.from(groups, ([name, items]) => ({ name, items }))
    .sort((a, b) => b.items.length - a.items.length);
}

// Group across disciplines. The original registry category stays on each row.
function issueGroup(category: string) {
  if (Object.hasOwn(issueStyles, category)) return category;
  if (category === "评测口径" || category === "结论") return "评测与结论";
  if (/^图|表格/.test(category)) return "图表与图像";
  if (/统计|指标复算/.test(category)) return "数值与统计";
  if (/公式|数学推导|证明条件|算法定义/.test(category)) return "公式与推导";
  if (/数据|标签|标注|任务划分/.test(category)) return "基准与数据质量";
  if (/出版|伦理|引用/.test(category)) return "出版与伦理";
  if (/实现|答案核对|裁判参考/.test(category)) return "评分实现";
  if (/检查点|任务配置/.test(category)) return "可复现性";
  return "其他问题";
}

type Point = { x: number; y: number; radius: number };

// A Voronoi cell per topic. Dots are a texture, counts come from the index.
const seeds = [
  [0.46, 0.44],
  [0.2, 0.75],
  [0.82, 0.78],
  [0.22, 0.15],
  [0.51, 0.1],
  [0.93, 0.48],
  [0.07, 0.4],
  [0.8, 0.2],
  [0.51, 0.85],
  [0.69, 0.51],
];

export function layout(groups: Group[], portrait: boolean) {
  const width = portrait ? 620 : 960;
  const height = portrait ? 900 : 620;
  const maxLabel = portrait ? 158 : 200;
  const countFont = portrait ? 22 : 16;
  const cells = groups.map((group, i) => {
    const [u, v] = seeds[i];
    return {
      group,
      x: (portrait ? v : u) * width,
      y: (portrait ? u : v) * height,
      layers: Array.from({ length: 4 }, () => new Path2D()),
      points: [] as Point[],
      font: portrait ? 26 : Math.min(27, 19 + group.items.length / 5),
    };
  });

  function nearest(x: number, y: number) {
    // Bend the cell boundaries slightly, including the hit regions.
    x += Math.sin(y / 58) * 12;
    y += Math.sin(x / 74) * 15;
    let first = Infinity,
      second = Infinity,
      index = -1;
    for (let i = 0; i < cells.length; i++) {
      const distance = (cells[i].x - x) ** 2 + (cells[i].y - y) ** 2;
      if (distance < first) {
        second = first;
        first = distance;
        index = i;
      } else if (distance < second) second = distance;
    }
    return Math.sqrt(second) - Math.sqrt(first) < 9 ? -1 : index;
  }

  // Use the same border for drawing and hit testing, even at a tight fit.
  function hit(x: number, y: number) {
    const dx = Math.max(0, 26 - Math.min(x, width - x));
    const dy = Math.max(0, 26 - Math.min(y, height - y));
    return dx * dx + dy * dy > 22 ** 2 ? -1 : nearest(x, y);
  }
  scatter(width, height, portrait ? 21 : 16, 4.5, (x, y, noise) => {
    const radius = (portrait ? 1.68 : 1.23) + 0.88 * noise;
    cells[hit(x, y)]?.points.push({ x, y, radius });
  });

  const clusters = cells.map(({ group, points, layers, font }) => {
    const x = points.reduce((sum, p) => sum + p.x, 0) / points.length;
    const y = points.reduce((sum, p) => sum + p.y, 0) / points.length;
    const lines = portrait && group.name === "基准与数据质量" ? ["基准与", "数据质量"] : [group.name];
    const halfLabel = Math.min(Math.max(...lines.map((line) => line.length)) * font, maxLabel) / 2;
    const halfHeight = (portrait ? 14 : 9) + (lines.length - 1) * 16;
    for (const [i, point] of points.entries()) {
      const dx = Math.max(0, Math.abs(point.x - x) - halfLabel + 14);
      const dy = Math.max(0, Math.abs(point.y - y) - halfHeight);
      if (dx * dx + dy * dy < 32 ** 2) continue;
      const path = layers[i % layers.length];
      path.moveTo(point.x + point.radius, point.y);
      path.arc(point.x, point.y, point.radius, 0, Math.PI * 2);
    }
    return { group, x, y, layers, font, lines };
  });
  return { width, height, clusters, hit, maxLabel, countFont };
}
