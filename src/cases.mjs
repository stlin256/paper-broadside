import {
  arxivFromDoi,
  arxivVersion,
  doiUrl,
  identities,
  normalizeDoi,
  publisherDois,
} from "../skills/author-paper-review/scripts/identity.mjs";
import { indexRegistryCases, matchRegistryCases } from "./library.mjs";

export function independentCount(evidence) {
  return new Set(
    evidence
      .filter((e) => e.replicated && e.position === "支持")
      .map((e) => e.group),
  ).size;
}

const compareText = (a, b) => String(a ?? "").localeCompare(String(b ?? ""));

export function compareCases(a, b) {
  return compareText(b.updated, a.updated) || compareText(b.id, a.id);
}

export function compareEvents(a, b) {
  return compareText(a.date, b.date) || compareText(a.id, b.id);
}

export function compareLatest(a, b) {
  return compareText(b.date, a.date) || compareText(b.id, a.id);
}

export function selectHomeUpdates(cases, limit = 3) {
  return cases
    .flatMap((c) =>
      (c.evidence ?? [])
        .filter((e) => e.response || e.position === "反证")
        .map((e) => ({ c, e })),
    )
    .sort((a, b) => compareLatest(a.e, b.e) || compareText(b.c?.id, a.c?.id))
    .slice(0, limit);
}

export function paperIdentity(c) {
  const ids = identities({ doi: c.doi, url: c.paperUrl });
  const pubDois = publisherDois(ids.doi, ids.arxiv);
  return {
    conflicted: pubDois.size > 1 || ids.arxiv.length > 1,
    pubDoi: pubDois.size === 1 ? [...pubDois][0] : undefined,
    arxiv: ids.arxiv.length === 1 ? ids.arxiv[0] : undefined,
  };
}

// The bibliography index supplies candidates, never a transitive paper identity.
// Build once per getStaticPaths call, preserving the registry's display order.
export function indexPaperCases(cases) {
  const index = indexRegistryCases(cases);
  const papers = new Map(cases.map((c) => [c, paperIdentity(c)]));
  return (current) => {
    const result = { related: [], candidates: [] };
    const a = papers.get(current) ?? paperIdentity(current);
    if (a.conflicted) return result;
    const { doi, paperUrl: url, title } = current;
    for (const record of matchRegistryCases(index, { doi, url, title })) {
      if (record.id === current.id) continue;
      const b = papers.get(record);
      if (b.conflicted) continue;
      if (a.pubDoi && b.pubDoi && a.pubDoi !== b.pubDoi) continue;
      if (a.arxiv && b.arxiv && a.arxiv !== b.arxiv) continue;
      let reason;
      if (a.pubDoi && b.pubDoi) reason = "出版 DOI 相同";
      else if (a.arxiv && b.arxiv) reason = "arXiv 编号相同";
      else if (url && url === record.paperUrl) reason = "原文链接相同";
      if (reason) result.related.push({ record, reason });
      else if (
        title?.trim() &&
        title.trim() === record.title?.trim() &&
        ((a.arxiv && b.pubDoi) || (a.pubDoi && b.arxiv))
      ) {
        // The only remaining pairing is arXiv-only vs publisher-DOI-only.
        result.candidates.push({ record });
      }
    }
    return result;
  };
}

export function otherCasesForPaper(cases, current) {
  return indexPaperCases(cases)(current).related.map(({ record }) => record);
}

export function primaryPaperUrl(c) {
  return (
    c.paperUrl || (c.doi ? doiUrl(c.doi) || "https://doi.org/" + c.doi : "")
  );
}

export function paperLinks(c) {
  const links = [];
  const normDoi = c.doi ? normalizeDoi(c.doi) : undefined;
  const doiHref = c.doi
    ? doiUrl(c.doi) || "https://doi.org/" + c.doi
    : undefined;
  const sameAsDoi = Boolean(
    normDoi && c.paperUrl && normalizeDoi(c.paperUrl) === normDoi,
  );
  if (c.paperUrl && !sameAsDoi) {
    links.push({ href: c.paperUrl, label: "论文原文" });
  }
  if (doiHref) {
    links.push({ href: doiHref, label: "DOI " + c.doi });
  }
  return links;
}

function revision(href) {
  const id = arxivVersion(href) ?? arxivFromDoi(href);
  const version = id?.match(/v\d+$/)?.[0];
  if (version) return { work: id.slice(0, -version.length), version, href };
}

export function registeredRevision(c) {
  const pins = paperLinks(c)
    .map(({ href }) => revision(href))
    .filter(Boolean);
  if (!pins.length || paperIdentity(c).conflicted) return;
  if (pins.every((p) => p.version === pins[0].version)) return pins[0];
}

// Use the exact pinned links, including any source fragment. An unversioned
// URL cannot tell us which revision a reader or contributor saw.
export function revisionComparison(c) {
  const registered = registeredRevision(c);
  if (!registered) return;
  const { work, version, href } = registered;
  const cited = [];
  for (const e of c.evidence) {
    const pin = revision(e.source);
    if (pin?.work === work && pin.version !== version)
      cited.push({ id: e.id, version: pin.version, href: pin.href });
  }
  if (cited.length) return { registered: { version, href }, cited };
}

export function correctionIssueUrl(repoUrl, caseId) {
  const base = repoUrl + "/issues/new?template=correction.md";
  return typeof caseId === "string" && /^PIR-\d{4}-\d{6}$/.test(caseId)
    ? base + "&title=" + encodeURIComponent("[纠错] " + caseId)
    : base;
}

export function buildCases(data, explain = () => undefined) {
  return data.cases
    .map((c) => {
      const evidence = data.evidence.filter((e) => e.caseId === c.id);
      const events = data.events
        .filter((e) => e.caseId === c.id)
        .sort(compareEvents);
      const open = c.questions.filter((q) => !q.resolved);
      return {
        ...c,
        explanation: explain(c, evidence),
        evidence,
        events,
        open,
        independent: independentCount(evidence),
        response: evidence.some((e) => e.response) ? "有回应" : "未登记回应",
      };
    })
    .sort(compareCases);
}
