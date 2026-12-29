import { data } from "../scripts/check.mjs";
export const base = import.meta.env.BASE_URL.replace(/\/?$/, "/");
export const repo = "https://github.com/stlin256/paper-broadside";
export const link = (id: string) => base + "cases/" + id + "/";
export const positions = ["支持", "反证", "背景"];
export const evidenceByGroup = Map.groupBy(data.evidence, (e: any) => e.group);
export const cases = data.cases
  .map((c: any) => {
    const evidence = data.evidence.filter((e: any) => e.caseId === c.id);
    const events = data.events
      .filter((e: any) => e.caseId === c.id)
      .sort((a: any, b: any) => a.date.localeCompare(b.date));
    const open = c.questions.filter((q: any) => !q.resolved);
    const independent = new Set(
      evidence.filter((e: any) => e.replicated).map((e: any) => e.group),
    ).size;
    return {
      ...c,
      evidence,
      events,
      open,
      independent,
      response: evidence.some((e: any) => e.response) ? "有回应" : "未登记回应",
    };
  })
  .sort(
    (a: any, b: any) =>
      b.updated.localeCompare(a.updated) || a.id.localeCompare(b.id),
  );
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
