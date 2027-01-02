import {
  arxivFromDoi,
  arxivVersion,
  doiUrl,
  normalizeDoi,
  publisherDois,
  safeUrl,
} from "./identity.mjs";

const orcid = "https://pub.orcid.org/v3.0/",
  s2 = "https://api.semanticscholar.org/graph/v1/author/";
const isNode = typeof window === "undefined" && typeof process !== "undefined";

export function requestHeaders(url, extra = {}) {
  const headers = { ...extra };
  if (isNode) {
    headers["User-Agent"] =
      "paper-broadside-author-review/1.0 (+https://github.com/stlin256/paper-broadside)";
    if (
      url.startsWith("https://api.semanticscholar.org/") &&
      process.env?.S2_API_KEY
    ) {
      headers["x-api-key"] = process.env.S2_API_KEY;
    }
  }
  return headers;
}

async function get(url) {
  const r = await fetch(url, {
    headers: requestHeaders(url, { Accept: "application/json" }),
    signal: AbortSignal.timeout(30000),
  });
  if (!r.ok)
    throw Error(
      r.status === 429
        ? "来源限流，请稍后再试或切换来源"
        : "请求失败 " + r.status,
    );
  return r.json();
}
const oid = /^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$/i;
const s2AuthorUrl =
  /^https?:\/\/(?:www\.)?semanticscholar\.org\/author\/(?:[^/?#]+\/)?(\d+)\/?(?:[?#].*)?$/i;

export function parseAuthorId(value) {
  if (typeof value !== "string") return null;
  const trimmed = value.trim();
  const s2Match = trimmed.match(s2AuthorUrl);
  if (s2Match) return { kind: "s2", id: s2Match[1] };
  if (/^\d+$/.test(trimmed)) return { kind: "s2", id: trimmed };
  const cleaned = trimmed
    .replace(/^https?:\/\/(?:www\.)?orcid\.org\//i, "")
    .replace(/[?#].*$/, "")
    .replace(/\/+$/, "");
  if (oid.test(cleaned)) return { kind: "orcid", id: cleaned.toUpperCase() };
  return null;
}

export async function personName(id) {
  try {
    const r = await get(orcid + id + "/person");
    const n = r.name;
    return (
      n?.["credit-name"]?.value ||
      [n?.["given-names"]?.value, n?.["family-name"]?.value]
        .filter(Boolean)
        .join(" ")
    );
  } catch {
    return "";
  }
}
export async function search(q, source = "orcid") {
  const normalizedSource =
    typeof source === "string" ? source.trim().toLowerCase() : "";
  if (normalizedSource !== "orcid" && normalizedSource !== "s2") {
    throw Error("不支持的检索来源：" + source + "（仅支持 orcid 或 s2）");
  }
  const direct = parseAuthorId(q);
  if (direct?.kind === "orcid") {
    return [
      { id: direct.id, name: (await personName(direct.id)) || direct.id },
    ];
  }
  if (direct?.kind === "s2") {
    return [{ id: direct.id, name: direct.id }];
  }
  q = typeof q === "string" ? q.trim() : "";
  if (!q) throw Error("请输入姓名或作者 ID");
  if (normalizedSource === "s2") {
    const r = await get(
      s2 +
        "search?fields=name,affiliations,paperCount&limit=20&query=" +
        encodeURIComponent(q),
    );
    return (r.data ?? []).map((a) => ({
      name: a.name,
      id: a.authorId,
      info: [
        ...(a.affiliations || []),
        a.paperCount != null ? a.paperCount + " 篇" : "",
      ]
        .filter(Boolean)
        .join(" · "),
    }));
  }
  const r = await get(
    orcid +
      "expanded-search/?rows=20&q=" +
      encodeURIComponent('"' + q.replace(/["\\]/g, "") + '"'),
  );
  return (r["expanded-result"] || []).map((a) => ({
    id: a["orcid-id"],
    name:
      a["credit-name"] ||
      [a["given-names"], a["family-names"]].filter(Boolean).join(" ") ||
      a["orcid-id"],
    info: (a["institution-name"] || []).slice(0, 3).join(" · "),
  }));
}
export function paper(title, year, doi, arxiv, fallback) {
  doi = normalizeDoi(doi) || normalizeDoi(fallback);
  arxiv = arxivVersion(arxiv) || arxivVersion(fallback) || arxivFromDoi(doi);
  return {
    title: title || "未提供标题",
    year,
    doi,
    arxiv,
    url:
      safeUrl(fallback) ||
      doiUrl(doi) ||
      (arxiv ? "https://arxiv.org/abs/" + arxiv : undefined),
  };
}
function extractOrcidIds(list) {
  const dois = new Set();
  const arxivs = new Set();
  for (const x of Array.isArray(list) ? list : []) {
    if (!x || typeof x !== "object") continue;
    if (String(x["external-id-relationship"] || "").toLowerCase() === "part-of")
      continue;
    const type = String(x["external-id-type"] || "").toLowerCase();
    const raw = x["external-id-value"];
    if (type === "doi") {
      const d = normalizeDoi(raw);
      if (d) {
        dois.add(d);
        const ax = arxivFromDoi(d);
        if (ax) arxivs.add(ax);
      }
    } else if (type === "arxiv") {
      const ax = arxivVersion(raw);
      if (ax) arxivs.add(ax);
    }
  }
  const doiList = [...dois];
  const arxivList = [...arxivs];
  const baseArxivs = new Set(arxivList.map((a) => a.replace(/v\d+$/, "")));
  const pubDois = publisherDois(doiList, baseArxivs);
  const versionedArxiv = arxivList.find((a) => /v\d+$/i.test(a));
  return {
    dois: doiList,
    arxivs: arxivList,
    pubDois,
    baseArxivs,
    doi: [...pubDois][0] || doiList[0],
    arxiv: versionedArxiv || arxivList[0],
    conflicted: pubDois.size > 1 || baseArxivs.size > 1,
  };
}

function compatibleOrcidIds(a, b) {
  if (a.conflicted || b.conflicted) return false;
  const baseArxivs = new Set([...a.baseArxivs, ...b.baseArxivs]);
  if (baseArxivs.size > 1) return false;
  const pubDois = publisherDois([...a.dois, ...b.dois], baseArxivs);
  return pubDois.size <= 1;
}

function sharesOrcidId(a, b) {
  for (const d of a.pubDois) if (b.pubDois.has(d)) return true;
  for (const x of a.baseArxivs) if (b.baseArxivs.has(x)) return true;
  return false;
}

function mergeOrcidIds(a, b) {
  const dois = [...new Set([...a.dois, ...b.dois])];
  const arxivs = [...new Set([...a.arxivs, ...b.arxivs])];
  const baseArxivs = new Set([...a.baseArxivs, ...b.baseArxivs]);
  const pubDois = publisherDois(dois, baseArxivs);
  const versionedArxiv = arxivs.find((x) => /v\d+$/i.test(x));
  return {
    dois,
    arxivs,
    pubDois,
    baseArxivs,
    doi: [...pubDois][0] || dois[0],
    arxiv: versionedArxiv || arxivs[0],
    conflicted:
      a.conflicted || b.conflicted || pubDois.size > 1 || baseArxivs.size > 1,
  };
}

export async function collect(id, progress = () => {}) {
  const parsed = parseAuthorId(id);
  if (!parsed) throw Error("无效的作者编号");
  const normId = parsed.id;
  const rows = [];
  const add = (p) => rows.push(p);
  let error = "";
  if (parsed.kind === "orcid") {
    const r = await get(orcid + normId + "/works");
    for (const g of r.group || []) {
      if (!g || typeof g !== "object") continue;
      const summaries = (
        Array.isArray(g["work-summary"]) ? g["work-summary"] : []
      ).filter((s) => s && typeof s === "object");
      if (!summaries.length) continue;
      const parsed = summaries.map((s) => ({
        title: s.title?.title?.value,
        year: s["publication-date"]?.year?.value,
        putCode: s["put-code"],
        ids: extractOrcidIds(s["external-ids"]?.["external-id"]),
      }));
      const allBaseArxivs = new Set(
        parsed.flatMap((p) => [...p.ids.baseArxivs]),
      );
      const allPubDois = publisherDois(
        parsed.flatMap((p) => p.ids.dois),
        allBaseArxivs,
      );
      const groupConflicted =
        parsed.some((p) => p.ids.conflicted) ||
        allPubDois.size > 1 ||
        allBaseArxivs.size > 1;
      const buckets = [];
      for (const item of parsed) {
        const target = buckets.find(
          (b) =>
            compatibleOrcidIds(b.ids, item.ids) &&
            (!groupConflicted || sharesOrcidId(b.ids, item.ids)),
        );
        if (target) {
          target.title ||= item.title;
          target.year ||= item.year;
          target.putCode ??= item.putCode;
          target.ids = mergeOrcidIds(target.ids, item.ids);
        } else {
          buckets.push({ ...item });
        }
      }
      if (!groupConflicted && buckets.length === 1) {
        const groupIds = extractOrcidIds(g["external-ids"]?.["external-id"]);
        if (compatibleOrcidIds(buckets[0].ids, groupIds)) {
          buckets[0].ids = mergeOrcidIds(buckets[0].ids, groupIds);
        }
      }
      for (const b of buckets) {
        add(
          paper(
            b.title,
            b.year,
            b.ids.doi,
            b.ids.arxiv,
            b.putCode != null
              ? "https://orcid.org/" + normId + "/work/" + b.putCode
              : undefined,
          ),
        );
      }
    }
  } else {
    let offset = 0;
    do {
      try {
        const r = await get(
          s2 +
            normId +
            "/papers?fields=title,year,externalIds,url&limit=100&offset=" +
            offset,
        );
        for (const w of r.data || []) {
          if (!w || typeof w !== "object") continue;
          add(
            paper(
              w.title,
              w.year,
              w.externalIds?.DOI,
              w.externalIds?.ArXiv,
              safeUrl(w.url) ||
                (w.paperId
                  ? "https://www.semanticscholar.org/paper/" + w.paperId
                  : undefined),
            ),
          );
        }
        progress(rows.length);
        if (r.next == null) break;
        if (r.next <= offset) throw Error("分页未推进");
        offset = r.next;
        await new Promise((resolve) => setTimeout(resolve, 1100));
      } catch (e) {
        if (!rows.length) throw e;
        error = e.message;
        break;
      }
    } while (true);
  }
  return {
    id: normId,
    source: parsed.kind === "orcid" ? "ORCID" : "Semantic Scholar",
    retrieved: new Date().toISOString(),
    error,
    papers: rows.sort((a, b) => (b.year || 0) - (a.year || 0)),
  };
}
export async function crossref(id, progress = () => {}) {
  const parsed = parseAuthorId(id);
  if (parsed?.kind !== "orcid") throw Error("请提供 ORCID");
  const normId = parsed.id;
  const papers = [];
  const seen = new Set();
  let cursor = "*",
    error = "";
  try {
    while (cursor) {
      if (seen.has(cursor)) throw Error("分页停滞");
      seen.add(cursor);
      const query = new URLSearchParams({
        filter: "orcid:" + normId,
        rows: "200",
        cursor,
        select: "DOI,title,published",
      });
      const { message: m } = await get(
        "https://api.crossref.org/works?" + query,
      );
      const items = m?.items || [];
      for (const w of items) {
        if (!w || typeof w !== "object") continue;
        papers.push(
          paper(w.title?.[0], w.published?.["date-parts"]?.[0]?.[0], w.DOI),
        );
      }
      progress(papers.length);
      if (
        items.length < 200 ||
        (typeof m?.["total-results"] === "number" &&
          papers.length >= m["total-results"])
      )
        break;
      cursor = m?.["next-cursor"];
      if (!cursor) throw Error("缺少下一页游标");
    }
  } catch (e) {
    if (!papers.length) throw e;
    error = e.message;
  }
  return { source: "Crossref", id: normId, error, papers };
}
