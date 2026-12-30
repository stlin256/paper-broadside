import { readers } from "../scripts/readers.mjs";
import guides from "../data/explanations.json" with { type: "json" };
import archives from "../data/archive-topics.json" with { type: "json" };
import cards from "../data/genui.json" with { type: "json" };

export function evidenceLabel(e) {
  return e.position + (e.response ? " · 作者回应" : "");
}

export function explain(c, evidence) {
  const archive = archives[c.id];
  if (
    archive &&
    (c.journal !== "PLOS ONE" || c.status !== "撤稿" || guides[c.id])
  )
    throw Error(c.id + " 公告导读登记冲突");
  return resolveGuide(
    c,
    evidence,
    archive ?? guides[c.id],
    readers,
    Boolean(archive),
  );
}

export function resolveGuide(c, evidence, guide, entries, archive = false) {
  if (!guide?.evidenceId) throw Error(c.id + " 导读缺少 evidenceId");
  const { evidenceId, relatedIds = [], demo } = guide;
  const ids = [evidenceId, ...relatedIds];
  if (new Set(ids).size !== ids.length) throw Error(c.id + " 导读证据重复");
  const refs = ids.map((id) => {
    const e = evidence.find((e) => e.id === id && e.caseId === c.id);
    if (!e) throw Error(c.id + " 导读证据不存在或属于其他案件 " + id);
    return e;
  });
  const primary = refs[0];
  if (
    primary.response ||
    !(primary.position === "支持" || (archive && primary.position === "背景"))
  )
    throw Error(c.id + " 导读主证据不能使用反证、回应或普通背景 " + evidenceId);
  if (demo && cards[demo]?.evidence !== evidenceId)
    throw Error(c.id + " 演示和导读主证据不一致");
  const sources = refs.map((e) => ({
    id: e.id,
    label: evidenceLabel(e),
    url: e.source,
  }));
  if (archive) {
    const batch = c.claim.includes("批次");
    const figure = c.claim.match(/^图 (\S+) 所示/);
    return {
      sources,
      headline:
        guide.topic +
        " · " +
        (batch
          ? "期刊对这批投稿提出疑问，哪些涉及本文？"
          : figure
            ? "图 " + figure[1] + " 的结果能从原始数据中核实吗？"
            : c.claim),
      summary: refs.map((e) => e.description).join(""),
      limit:
        "这里转述 PLOS ONE 撤稿公告，本站没有独立核查原始数据。" +
        (batch
          ? "核查单篇时还需找到针对本文的材料。"
          : "具体争议范围请对照公告和论文原文。"),
    };
  }
  if (guide.headline || guide.summary || guide.limit)
    return { ...guide, sources };
  const lead = entries[evidenceId];
  if (!lead) throw Error(c.id + " 缺少主证据对应的读者卡 " + evidenceId);
  return {
    sources,
    demo,
    headline: lead.一句话标题,
    summary: lead.一分钟读懂,
    limit: lead.证据边界,
  };
}
