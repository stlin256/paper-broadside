import { explain } from "./explain.mjs";
import { data } from "../scripts/check.mjs";
import { buildCases } from "./cases.mjs";
export const base = import.meta.env.BASE_URL.replace(/\/?$/, "/");
export const repo = "https://github.com/stlin256/paper-broadside";
export const link = (id: string) => base + "cases/" + id + "/";
export const positions = ["支持", "反证", "背景"];
export const evidenceByGroup = Map.groupBy(data.evidence, (e: any) => e.group);
export const cases = buildCases(data, explain);
export const tasks = cases.flatMap((c: any) =>
  // Keep the original question number when earlier questions are resolved.
  c.questions.flatMap((q: any, i: number) => {
    if (q.resolved) return [];
    return {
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
    };
  }),
);
export { data };
