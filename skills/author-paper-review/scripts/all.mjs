import {
  collect,
  crossref,
  paper,
  parseAuthorId,
  personName,
  requestHeaders,
  search,
} from "./index.mjs";
const pause = (ms) => new Promise((r) => setTimeout(r, ms));
async function json(url) {
  const headers = requestHeaders(url);
  const r = await fetch(url, {
    ...(Object.keys(headers).length ? { headers } : {}),
    signal: AbortSignal.timeout(15000),
  });
  if (!r.ok) throw Error("HTTP " + r.status);
  return r.json();
}
export async function candidates(q) {
  const direct = parseAuthorId(q);
  const out = await Promise.allSettled(
    (direct ? [direct.kind] : ["orcid", "s2"]).map((k) => search(q, k)),
  );
  return {
    people: out.flatMap((r) => r.value || []),
    errors: out.flatMap((r, i) =>
      r.reason
        ? [
            ((direct ? direct.kind === "s2" : i === 1)
              ? "Semantic Scholar"
              : "ORCID") +
              " " +
              r.reason.message,
          ]
        : [],
    ),
  };
}
const pageSize = 100;
function extractResults(r, source) {
  if (!r || typeof r !== "object" || Array.isArray(r)) {
    throw Error("响应格式错误");
  }
  const raw =
    source === "OpenAlex"
      ? r.results
      : r.resultList &&
          typeof r.resultList === "object" &&
          !Array.isArray(r.resultList)
        ? r.resultList.result
        : null;
  if (!Array.isArray(raw)) throw Error("响应格式错误");
  return raw;
}
async function paged(id, source) {
  const papers = [];
  let cursor = "*",
    fetched = 0,
    error = "";
  const seen = new Set();
  try {
    while (cursor) {
      if (seen.has(cursor)) throw Error("分页停滞");
      seen.add(cursor);
      const mark = encodeURIComponent(cursor);
      if (source === "OpenAlex") {
        const r = await json(
          "https://api.openalex.org/works?filter=author.orcid:" +
            id +
            "&per_page=" +
            pageSize +
            "&cursor=" +
            mark +
            "&select=id,title,publication_year,doi",
        );
        const results = extractResults(r, source);
        fetched += results.length;
        for (const w of results) {
          if (!w || typeof w !== "object") continue;
          papers.push(paper(w.title, w.publication_year, w.doi, null, w.id));
        }
        const total = Number.isFinite(r.meta?.count) ? r.meta.count : null;
        const next =
          typeof r.meta?.next_cursor === "string" ? r.meta.next_cursor : "";
        if (!results.length) {
          if (total !== null && total > fetched) {
            throw Error(`分页提前结束，仅获取 ${fetched}/${total} 条`);
          }
          cursor = null;
        } else if (next) {
          cursor = next;
        } else if (total !== null && total > fetched) {
          throw Error("缺少下一页游标");
        } else {
          cursor = null;
        }
      } else {
        const r = await json(
          "https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=AUTHORID:" +
            id +
            "&format=json&pageSize=" +
            pageSize +
            "&cursorMark=" +
            mark,
        );
        const results = extractResults(r, source);
        fetched += results.length;
        for (const w of results) {
          if (!w || typeof w !== "object") continue;
          papers.push(
            paper(
              w.title,
              w.pubYear,
              w.doi,
              null,
              w.source && w.id
                ? "https://europepmc.org/article/" + w.source + "/" + w.id
                : undefined,
            ),
          );
        }
        const total = Number.isFinite(r.hitCount) ? r.hitCount : null;
        const next =
          typeof r.nextCursorMark === "string" ? r.nextCursorMark : "";
        if (!results.length) {
          if (total !== null && total > fetched) {
            throw Error(`分页提前结束，仅获取 ${fetched}/${total} 条`);
          }
          cursor = null;
        } else if (total !== null && fetched >= total) {
          cursor = null;
        } else if (!next) {
          if (total !== null && total > fetched) throw Error("缺少下一页游标");
          cursor = null;
        } else if (
          next === cursor &&
          cursor !== "*" &&
          results.length < pageSize
        ) {
          if (total !== null && total > fetched) {
            throw Error(`分页提前结束，仅获取 ${fetched}/${total} 条`);
          }
          cursor = null;
        } else {
          cursor = next;
        }
      }
    }
  } catch (e) {
    error = e.message;
  }
  return { id, source, papers, error };
}
function linkedOrcids(author) {
  const ids = new Set();
  for (const value of [author?.externalIds?.ORCID].flat()) {
    const parsed = parseAuthorId(value);
    if (parsed?.kind === "orcid") ids.add(parsed.id);
  }
  return ids;
}
export async function gather(person, update = () => {}) {
  const oid = person.id.includes("-");
  const id = oid ? person.id.toUpperCase() : person.id;
  if (oid && (!person.name || person.name.toUpperCase() === id)) {
    const name = await personName(id);
    if (name) person = { ...person, name };
  }
  const tasks = new Map();
  const launch = (name, fn) => {
    const task = Promise.resolve()
      .then(fn)
      .catch((e) => ({ source: name, id, papers: [], error: e.message }));
    tasks.set(name, task);
    task.then((r) => update(name, r.papers.length, r.error, r));
    return task;
  };
  let orcid = oid ? id : null;
  let linkError = "未找到可用的 ORCID";
  if (oid) {
    launch("ORCID", () => collect(id));
  } else {
    try {
      const a = await json(
        "https://api.semanticscholar.org/graph/v1/author/" +
          id +
          "?fields=externalIds",
      );
      const ids = linkedOrcids(a);
      if (ids.size === 1) [orcid] = ids;
      else if (ids.size > 1) linkError = "关联了多个 ORCID，请核对作者身份";
    } catch (e) {
      linkError = "Semantic Scholar 查询 ORCID 失败：" + e.message;
    }
    launch("Semantic Scholar", async () => {
      await pause(1100);
      return collect(id);
    });
  }
  if (orcid) {
    launch("Crossref", () => crossref(orcid));
    for (const k of ["OpenAlex", "Europe PMC"])
      launch(k, () => paged(orcid, k));
    if (oid)
      launch("Semantic Scholar", async () => {
        const name = person.name;
        if (!name || name.toUpperCase() === id) throw Error("缺少可核对的姓名");
        const r = await json(
          "https://api.semanticscholar.org/graph/v1/author/search?fields=name,externalIds&limit=20&query=" +
            encodeURIComponent(name),
        );
        const match = (r?.data || []).filter((a) => linkedOrcids(a).has(id));
        if (match.length !== 1 || linkedOrcids(match[0]).size !== 1)
          throw Error("无唯一 ORCID 匹配");
        await pause(1100);
        return collect(match[0].authorId);
      });
  } else
    launch("ORCID 关联来源", () => {
      throw Error(linkError);
    });
  return Promise.all(tasks.values());
}
