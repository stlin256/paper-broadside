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
};
