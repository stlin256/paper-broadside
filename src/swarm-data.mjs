// Build-time metadata only. New records without a unique match stay visible.
import arxiv from "./arxiv-subjects.json" with { type: "json" };
import snapshot from "./openalex-topics.json" with { type: "json" };
import catalog from "./disciplines.json" with { type: "json" };
import { facets } from "./case-search.mjs";
import { identifiers as searchIds, normalize as searchText } from "./find.mjs";

// Index public values once, without turning JSON property names into hits.
function collectText(value, terms) {
  if (typeof value === "string" || typeof value === "number") terms.add(searchText(String(value)));
  else if (value && typeof value === "object")
    for (const child of Object.values(value)) collectText(child, terms);
}

// The atlas only needs metadata. Full-text queries share the complete
// swarm.json index instead of embedding all evidence in the page as well.
export function swarmItem(c, url, fullText = true) {
  const meta = metadata(c);
  const field = catalog.fields[meta.field];
  const ids = new Set(searchIds(c).split(" "));
  if (meta.arxiv) ids.add(meta.arxiv);
  const fields = facets.map(([, value]) => value(c));
  const terms = new Set();
  if (fullText) collectText([c, fields, field?.name, field?.subfields[meta.subfield], meta.subject], terms);
  return {
    url,
    id: c.id,
    category: c.category,
    title: c.explanation?.headline ?? c.claim,
    paper: c.title,
    scope: c.scope,
    ...meta,
    ids: [...ids].join(" "),
    fields,
    ...(fullText && { text: [...terms].join(" ") }),
  };
}

const normalize = (title) =>
  title
    .normalize("NFKC")
    .toLowerCase()
    .replaceAll("α", "alpha")
    .replace(/[^\p{L}\p{N}]/gu, "");

const byId = new Map();
for (const [id, work] of Object.entries(snapshot.works)) {
  for (const key of work.ids) {
    if (!byId.has(key)) byId.set(key, []);
    byId.get(key).push(id);
  }
}

export function identifiers(c) {
  const arxivId =
    c.paperUrl?.match(/^https:\/\/arxiv\.org\/(?:abs|pdf|html)\/(\d{4}\.\d+)/)?.[1] ??
    arxiv.publicationToArxiv[c.paperUrl] ??
    c.doi?.match(/^10\.48550\/arxiv\.(\d{4}\.\d+)/i)?.[1];
  const identifiers = [
    c.doi,
    c.paperUrl?.match(/^https:\/\/(?:dx\.)?doi\.org\/([^?#]+)/i)?.[1],
    arxivId && "10.48550/arxiv." + arxivId,
  ]
    .filter(Boolean)
    .map((id) => id.toLowerCase());
  return { arxivId, keys: [...new Set(identifiers)] };
}

function primaryTopic(c, keys) {
  const matches = new Set();
  for (const key of keys) {
    for (const work of byId.get(key) ?? []) {
      if (normalize(snapshot.works[work].title) === normalize(c.title)) matches.add(work);
    }
  }
  if (matches.size !== 1) return;
  const [work] = matches;
  const topic = snapshot.works[work].topic;
  const subfield = snapshot.topics[topic].subfield;
  const field = subfield.slice(0, 2);
  if (catalog.fields[field]?.subfields[subfield]) return { work, topic, field, subfield };
}

// Use the registry's cited edition. A link to a preprint, or an inferred
// OpenAlex source, alone does not establish acceptance at a conference.
export function venues(journal, published) {
  const fallback = published?.match(/^\d{4}/)?.[0] ?? "";
  const sources = [];
  for (const part of (journal || "来源待补").split(/\s+·\s+/)) {
    if (/^(PMLR \d+|DOI 登记日|\d+[–-]\d+)$/.test(part)) continue;
    if (/^arXiv\b/i.test(part)) {
      sources.push({ name: "arXiv", year: fallback });
      continue;
    }
    const label = part
      .replace(/，PMLR \d+.*$/, "")
      .replace(/（(?:作者公开稿|会议首日|页面出版日期|arXiv v\d+)）$/, "")
      .replace(/^Computer Vision – ECCV /, "ECCV ")
      .replace(/^Transactions of the Association for Computational Linguistics$/, "TACL");
    const match = label.match(/^(.+?)\s+((?:19|20)\d{2})(?: Datasets and Benchmarks)?$/);
    sources.push({ name: match?.[1] ?? label, year: match?.[2] ?? fallback });
  }
  return sources.length ? sources : [{ name: journal || "来源待补", year: fallback }];
}

export function metadata(c) {
  const { arxivId, keys } = identifiers(c);
  return {
    arxiv: arxivId,
    subject: arxivId && arxiv.primary[arxivId],
    ...primaryTopic(c, keys),
    citation: c.journal,
    venues: venues(c.journal, c.published),
  };
}
