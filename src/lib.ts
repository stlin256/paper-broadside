import { explain } from "./explain.mjs";
import { data } from "../scripts/check.mjs";
import { buildCases } from "./cases.mjs";
export const base = import.meta.env.BASE_URL.replace(/\/?$/, "/");
export const repo = "https://github.com/stlin256/paper-broadside";
export const link = (id: string) => base + "cases/" + id + "/";
export const positions = ["支持", "反证", "背景"];
export const levelLabels: Record<string, string> = {
  E0: "E0 待核查",
  E1: "E1 有原始材料可查",
  E2: "E2 可按步骤复查",
  E3: "E3 已获独立印证",
};
export const assessmentLabels: Record<string, string> = {
  未评估: "尚未作出判断",
  初步支持: "已有初步支持",
  存在争议: "现有证据有冲突",
  依据不足: "支持证据不足",
  已驳回: "已被反证推翻",
};
export const statusLabels: Record<string, string> = {
  未发现公开处理: "未查到公开处理",
  作者回应: "作者已回应",
  关注声明: "已发关注声明",
  更正: "论文已更正",
  撤稿: "论文已撤稿",
};
export const cases = buildCases(data, explain);
export const tasks = cases.flatMap((c: any) =>
  c.open.map((q: any, i: number) => ({
    caseId: c.id,
    doi: c.doi,
    paperUrl: c.paperUrl,
    scope: c.scope,
    task: q.text,
    url: link(c.id) + "#questions",
    claim:
      repo +
      "/issues/new?title=" +
      encodeURIComponent("[认领] " + c.id + " / " + (i + 1)) +
      "&body=" +
      encodeURIComponent(q.text + "\n计划与预计完成时间："),
  })),
);
export { data };
