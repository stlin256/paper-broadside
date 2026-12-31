// These figures are transcribed from the corresponding entries in the archive.
// Keep tenths of a percentage point as integers throughout the arithmetic.
export const trials = [
  ["spoon", "放勺子", "勺子放到毛巾上", 291],
  ["carrot", "装盘", "胡萝卜放进盘子", 219],
  ["stack", "叠积木", "绿积木叠在黄积木上", 108],
  ["basket", "放茄子", "茄子放进黄篮子", 666],
];
export const sum = trials.reduce((s, t) => s + t[3], 0);
export const recomputed = sum / trials.length;
export const first = 483;
export const second = 321;
export const pct = (n) => (n / 10).toFixed(1) + "%";
export const editions = {
  "EVT-000160": {
    name: "StarVLA",
    table: "表 3 · π₀-FAST",
    evidence: "EVID-000164",
    heading: "机器人的平均成功率算对了吗？",
    before: pct(first),
    after: pct(second),
    left: "第 1 版",
    right: "第 2 版",
    url1: "https://arxiv.org/html/2604.05014v1#S5.T3",
    url2: "https://arxiv.org/html/2604.05014v2#S5.T3",
    lead: "π₀-FAST 的四项成功率没变。第 2 版把平均值改为 32.1%，和复算结果一致。",
    scope: "这里只核对表 3 的一行。修改原因和原始实验都需要另外核实。",
  },
  "EVT-000167": {
    name: "π0",
    table: "第 5 页 · 训练目标",
    evidence: "EVID-000171",
    heading: "机器人学动作，公式里的减法写反了吗？",
    before: "ε − A",
    after: "A − ε",
    left: "第 1 至 3 版",
    right: "第 4 版",
    url1: "https://arxiv.org/pdf/2410.24164v3#page=5",
    url2: "https://arxiv.org/pdf/2410.24164v4#page=5",
    lead: "从噪声 ε 走向动作 A，方向应该是终点减起点。第 4 版改正了公式里的正负号。",
    scope:
      "公开代码把时间反过来计，公式与这个约定相符。原实验是否受影响仍待核实。",
  },
};
