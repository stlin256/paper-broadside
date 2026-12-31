// Navigation facets only. Preserve the registry's research categories and evidence.
export const kinds = ["数据复算", "代码复现", "材料核验"];
export function jobKind(c) {
  if (c.scope === "跨领域") return "材料核验";
  if (/复算|统计|数值|推导|证明|图表|公式更正/.test(c.category))
    return "数据复算";
  if (/实现|可复现|算法定义|任务配置|评测口径|具身|检查点/.test(c.category))
    return "代码复现";
  return "材料核验";
}
// The index is in the full list, so answering an earlier question does not
// silently shift a saved link to the next open question.
export function jobPath(c, text) {
  const i = c.questions.findIndex((q) => q.text === text);
  return "workbench/?case=" + c.id + (i < 0 ? "" : "&task=" + (i + 1));
}
