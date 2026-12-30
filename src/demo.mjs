// Each demo accepts one bounded integer. Never load executable content from submissions.
export const formulas = {
  mean(n) {
    return [
      "方向题 · " + (n / 10).toFixed(1),
      "八项均值 · " + ((2358 + n) / 80).toFixed(4),
      "其余七项合计 235.8，加上方向题得分再除以 8。试算只替换一项。",
    ];
  },
  vote(n) {
    return [
      "第一张 · 满分",
      "第二张 · " + (n >= 4 ? "满分" : "未满分"),
      "第二张有 " +
        n +
        " 人答“是”，" +
        (10 - n) +
        " 人答“否”。四票就能拿满分，六票才过半。",
    ];
  },
  position(y) {
    const score = 100 / Math.hypot(120, y);
    return [
      "论文公式 · 在左边",
      "公开代码 · " + (score > 0.5 ? "在左边" : "未通过"),
      "扣掉宽度容差后，水平距离还剩 100。除以两点直线距离得 " +
        score.toFixed(4) +
        "，代码要求严格大于 0.5。",
    ];
  },
  average(n) {
    return [
      "按轮平均 · " + (1 + n / 4) * 50 + "%",
      "按项平均 · " + (1 + n) * 20 + "%",
      "两轮平分权重时，算 (100% + " +
        n * 25 +
        "%) ÷ 2。每项平分权重时，算 " +
        (1 + n) +
        " ÷ 5。",
    ];
  },
  order(n) {
    return [
      "原顺序 · 150 对全对",
      "调整后 · " + (150 - n) + " 对全对",
      "每交换一对，正确顺序就从 A、B 变成 B、A。固定猜法会把这两题都猜错。这里没有运行模型。",
    ];
  },
};
export function readValue(demo, raw) {
  const n = Number(raw);
  return raw !== null &&
    /^\d+$/.test(raw) &&
    Number.isInteger(n) &&
    n >= 0 &&
    n <= demo.max
    ? n
    : demo.start;
}

export function demoFor(spec) {
  const control = spec.elements.control.props;
  return {
    ...control,
    start: spec.state.value,
    results: formulas[spec.elements.result.props.formula],
  };
}
