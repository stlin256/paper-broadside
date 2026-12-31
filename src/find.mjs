import { normalizeDoi } from "../skills/author-paper-review/scripts/identity.mjs";

// The same parser powers typeahead, saved search URLs and the work queue.
export function normalize(text = "") {
  return text
    .normalize("NFKC")
    .trim()
    .toLowerCase()
    .replace(/[‐‑‒–—−]/g, "-")
    .replace(/\s+/gu, " ");
}

function paperURL(url) {
  try {
    const parsed = new URL(url);
    if (!/^https?:$/.test(parsed.protocol)) return "";
    // A paper URL may contain a meaningful id query (e.g. OpenReview).
    parsed.hash = "";
    for (const key of Array.from(parsed.searchParams.keys())) {
      if (/^(?:utm_|fbclid$|gclid$)/i.test(key))
        parsed.searchParams.delete(key);
    }
    return normalize(parsed.href.replace(/\/$/, ""));
  } catch {
    return "";
  }
}

export function queryFor(input) {
  const q = normalize(input);
  const arxiv = q.match(
    /^(?:(?:https?:\/\/)?(?:www\.)?arxiv\.org\/(?:pdf|abs|html)\/|arxiv\s*:\s*|(?:doi\s*:\s*|(?:https?:\/\/)?(?:dx\.)?doi\.org\/)?10\.48550\/arxiv\.)?(\d{4}\.\d{4,5})(?:v\d+)?(?:\.pdf)?\/?(?:[?#].*)?$/,
  );
  if (arxiv) return { id: arxiv[1], kind: "arxiv" };
  const doi = normalizeDoi(q.replace(/^(?:dx\.)?doi\.org\//, "https://doi.org/"));
  if (doi) return { id: doi.replace(/\/$/, ""), kind: "doi" };
  const record = q.match(
    /^(?:https?:\/\/[^ ]+\/cases\/)?(pir-\d{4}-\d+|evid-\d+)(?:\/)?(?:\?[^#]*)?(?:#(.*))?$/,
  );
  if (record) {
    const [, id, hash] = record;
    const requested = hash?.match(/^(?:reader-)?(evid-\d{6})$/)?.[1];
    return {
      id,
      kind: "record",
      evidence: (id.startsWith("evid-") ? id : requested)?.toUpperCase(),
    };
  }
  const url = paperURL(q);
  if (url) return { kind: "url", id: url };
  return { kind: "text", terms: q.split(" ").filter(Boolean) };
}

export function identifiers(c) {
  const ids = new Set(
    [c.id, c.doi, c.paperUrl, c.journal, ...c.evidence.map((e) => e.id)]
      .filter(Boolean)
      .map(normalize),
  );
  if (c.paperUrl) ids.add(paperURL(c.paperUrl));
  for (const id of [...ids]) {
    const parsed = queryFor(id);
    if (parsed.kind === "arxiv" || parsed.kind === "doi") ids.add(parsed.id);
  }
  return [...ids].filter(Boolean).join(" ");
}

export function indexText(obj) {
  const values = [];
  function append(field) {
    if (Array.isArray(field)) field.forEach(append);
    else if (field && typeof field === "object")
      Object.values(field).forEach(append);
    else if (typeof field === "string" && field) values.push(field);
  }
  append(obj);
  return normalize([...new Set(values)].join(" "));
}

export function matches(query, ids, text) {
  if (query.kind === "text")
    return query.terms.every(
      (term) => text.includes(term) || ids.includes(term),
    );
  if (query.kind === "url")
    return ids.split(" ").includes(query.id) || text.includes(query.id);
  return ids.split(" ").includes(query.id);
}

export function evidenceTarget(query, ids) {
  return query.evidence && ids.split(" ").includes(query.evidence.toLowerCase())
    ? query.evidence
    : "";
}
