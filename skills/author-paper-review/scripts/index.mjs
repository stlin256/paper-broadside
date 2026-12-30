import { arxivVersion, doiUrl, normalizeDoi, safeUrl } from "./identity.mjs";

const orcid = "https://pub.orcid.org/v3.0/",
  s2 = "https://api.semanticscholar.org/graph/v1/author/";
async function get(url) {
  const r = await fetch(url, {
    headers: { Accept: "application/json" },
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
  q = q
    .trim()
    .replace(/^https?:\/\/(?:www\.)?orcid.org\//i, "")
    .replace(/\/$/, "");
  if (oid.test(q)) {
    const id = q.toUpperCase();
    return [{ id, name: (await personName(id)) || id }];
  }
  if (/^\d+$/.test(q)) return [{ id: q, name: q }];
  if (!q) throw Error("请输入姓名或作者 ID");
  if (source === "s2") {
    const r = await get(
      s2 +
        "search?fields=name,affiliations,paperCount&limit=20&query=" +
        encodeURIComponent(q),
    );
    return (r.data ?? []).map((a) => ({
      name: a.name,
      id: a.authorId,
      info: [...(a.affiliations || []), a.paperCount + " 篇"].join(" · "),
    }));
  }
  const r = await get(
    orcid +
      "expanded-search/?rows=20&q=" +
      encodeURIComponent('"' + q.replace(/["\\]/g, "") + '"'),
  );
  return (r["expanded-result"] || []).map((a) => ({
    id: a["orcid-id"],
    name: a["credit-name"] || [a["given-names"], a["family-names"]].join(" "),
    info: (a["institution-name"] || []).slice(0, 3).join(" · "),
  }));
}
export function paper(title, year, doi, arxiv, fallback) {
  doi = normalizeDoi(doi) || normalizeDoi(fallback);
  arxiv = arxivVersion(arxiv) || arxivVersion(fallback);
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
export async function collect(id, progress = () => {}) {
  const rows = [];
  const add = (p) => rows.push(p);
  let error = "";
  if (oid.test(id)) {
    const r = await get(orcid + id + "/works");
    for (const g of r.group || []) {
      const w = g["work-summary"]?.[0];
      if (!w) continue;
      const ids = [
        ...(g["external-ids"]?.["external-id"] ?? []),
        ...(w["external-ids"]?.["external-id"] ?? []),
      ];
      const val = (k) =>
        ids.find(
          (x) =>
            x["external-id-type"] === k &&
            x["external-id-relationship"] !== "part-of",
        )?.["external-id-value"];
      add(
        paper(
          w.title?.title?.value,
          w["publication-date"]?.year?.value,
          val("doi"),
          val("arxiv"),
          "https://orcid.org/" + id + "/work/" + w["put-code"],
        ),
      );
    }
  } else if (/^\d+$/.test(id)) {
    let offset = 0;
    do {
      try {
        const r = await get(
          s2 +
            id +
            "/papers?fields=title,year,externalIds,url&limit=100&offset=" +
            offset,
        );
        for (const w of r.data)
          add(
            paper(
              w.title,
              w.year,
              w.externalIds?.DOI,
              w.externalIds?.ArXiv,
              "https://www.semanticscholar.org/paper/" + w.paperId,
            ),
          );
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
  } else throw Error("无效的作者编号");
  return {
    id,
    source: oid.test(id) ? "ORCID" : "Semantic Scholar",
    retrieved: new Date().toISOString(),
    error,
    papers: rows.sort((a, b) => (b.year || 0) - (a.year || 0)),
  };
}
export async function crossref(id, progress = () => {}) {
  if (!oid.test(id)) throw Error("请提供 ORCID");
  const papers = [];
  let cursor = "*",
    error = "";
  try {
    while (cursor) {
      const query = new URLSearchParams({
        filter: "orcid:" + id,
        rows: "200",
        cursor,
        select: "DOI,title,published",
      });
      const { message: m } = await get(
        "https://api.crossref.org/works?" + query,
      );
      for (const w of m.items)
        papers.push(
          paper(w.title?.[0], w.published?.["date-parts"]?.[0]?.[0], w.DOI),
        );
      progress(papers.length);
      if (m.items.length < 200 || papers.length >= m["total-results"]) break;
      if (cursor === m["next-cursor"] && !m.items.length)
        throw Error("分页停滞");
      cursor = m["next-cursor"];
      if (!cursor) throw Error("缺少下一页游标");
    }
  } catch (e) {
    if (!papers.length) throw e;
    error = e.message;
  }
  return { source: "Crossref", id, error, papers };
}
