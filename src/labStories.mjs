import { formulas } from "./demo.mjs";
import { editions, pct, recomputed, trials } from "./revisions.mjs";
const chapter = editions["EVT-000160"];
export const lessons = [
  {
    id: "starvla",
    project: "StarVLA",
    topic: "表格复算",
    title: chapter.heading,
    setup: "四项数据没变，论文第 2 版改了平均值。",
    choices: [
      [0, "看原表"],
      [1, "看算式"],
    ],
    alt: "放大镜与四个实验项目",
  },
  {
    id: "position",
    project: "GenEval",
    topic: "位置判定",
    title: "挪 1 像素，就不算在左边了？",
    setup: "苹果在杯子左侧，试试上下移动它。",
    initial: 160,
    choices: [
      [0, "同一高度"],
      [159, "上移 159"],
      [160, "上移 160"],
    ],
    alt: "苹果与茶杯的相对位置",
  },
  {
    id: "average",
    project: "ALFRED",
    topic: "两种平均",
    title: "同一份家务，怎么有两种分数？",
    setup: "第一轮做完了唯一一件。第二轮呢？",
    choices: [
      [0, "完成 0 件"],
      [2, "完成 2 件"],
      [4, "完成 4 件"],
    ],
    alt: "扫帚与餐盘，方格表示第二轮的四件事",
  },
  {
    id: "vote",
    project: "VQA v2",
    topic: "评分规则",
    title: "只有 4 人同意，AI 就拿满分？",
    setup: "两张图中 AI 都答“是”，第一张全票同意。第二张有几人同意？",
    initial: 4,
    choices: [
      [3, "3 人同意"],
      [4, "4 人同意"],
      [6, "6 人同意"],
    ],
    alt: "星星与十票的分布",
  },
  {
    id: "order",
    project: "MMVP",
    topic: "读图测试",
    title: "不看图，也能全答对吗？",
    setup: "每对都猜 A、B，两题都对才得分。",
    choices: [
      [0, "原题序"],
      [75, "对调一半"],
      [150, "全部对调"],
    ],
    alt: "固定选择 A、B 与公开答案逐对核对",
  },
  {
    id: "mean",
    project: "VSI-Bench",
    topic: "八项均值",
    title: "表里的 34.0 分是怎么算的？",
    setup: "只改方向题的算法，比较八项平均分。",
    choices: [
      [479, "按含义 47.9"],
      [363, "按字母 36.3"],
    ],
    alt: "放大镜旁的柱状图突出显示第六项",
  },
];
export function outcome(id, n) {
  if (id === "starvla")
    return [
      [chapter.left, chapter.before],
      ...(n ? [["复算结果", pct(recomputed)], [chapter.right, chapter.after]] : []),
    ];
  const [a, b] = formulas[id](n);
  const pair = (s) => s.split(" · ");
  switch (id) {
    case "order":
      return [
        ["原题序", "150 / 150 对"],
        ["当前得分", 150 - n + " / 150 对"],
      ];
    case "position":
      return [
        pair(a),
        ["公开代码", pair(b)[1] === "未通过" ? "不算在左边" : "在左边"],
      ];
    case "average":
      return [pair(a), ["按件平均", pair(b)[1]]];
    case "vote":
      return [
        ["同意的人数", n + " / 10 人"],
        ["AI 得分", pair(b)[1]],
      ];
    case "mean":
      return [["论文表格", "34.0"], pair(b)];
    default:
      throw new Error("Unknown calculation: " + id);
  }
}

export function explanation(id, n) {
  if (id !== "starvla") return formulas[id](n)[2];
  const values = trials.map(t => pct(t[3])).join(" + ");
  return n ? "(" + values + ") ÷ 4 = " + pct(recomputed) + "。" + chapter.scope : "表 3 · π₀-FAST 的四项成功率为 " + values.replaceAll(" + ", "、") + "。";
}
