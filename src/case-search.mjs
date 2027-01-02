import { evidenceTarget, matches, queryFor } from "./find.mjs";

// f0–f8 are part of existing /cases/ links. Keep their order stable.
/** @type {[string, (record: any) => string][]} */
export const facets = [
  ["问题类型", (c) => c.category],
  ["证据等级", (c) => c.level],
  ["主张评估", (c) => c.assessment],
  ["作者回应", (c) => c.response],
  ["出版状态", (c) => c.status],
  ["发表年份", (c) => c.published.slice(0, 4)],
  ["登记年份", (c) => c.created.slice(0, 4)],
  ["任务状态", (c) => c.open.length ? "待调查" : "无开放任务"],
  ["领域", (c) => c.scope],
];

export function searchCases(items, params) {
  const query = queryFor(params.get("q") || "");
  const field = params.get("field");
  const venue = params.get("venue");
  const year = params.get("year");
  const values = facets.map((_, i) => params.get("f" + i));
  const selected = [];
  const counts = new Map();
  function count(name, value) {
    if (!value) return;
    if (!counts.has(name)) counts.set(name, new Map());
    const map = counts.get(name);
    map.set(value, (map.get(value) ?? 0) + 1);
  }
  for (const item of items) {
    if (!matches(query, item.ids, item.text)) continue;
    // Count each facet with all the other constraints applied. A case citing
    // two proceedings must match the venue and year on the same edition.
    const misses = [];
    if (field && (item.field ?? "pending") !== field && item.subfield !== field) misses.push("field");
    values.forEach((value, i) => {
      if (value && item.fields[i] !== value) misses.push("f" + i);
    });
    if (misses.length > 1) continue;
    const sources = new Set(), years = new Set();
    let edition = false;
    for (const source of item.venues) {
      if (!year || source.year === year) sources.add(source.name);
      if (!venue || source.name === venue) years.add(source.year);
      if ((!year || source.year === year) && (!venue || source.name === venue)) edition = true;
    }
    if (!misses.length) {
      for (const name of sources) count("venue", name);
      for (const date of years) count("year", date);
    }
    if (!edition) continue;
    if (!misses.length || misses[0] === "field") {
      count("field", item.field ?? "pending");
      count("field", item.subfield);
    }
    item.fields.forEach((value, i) => {
      if (!misses.length || misses[0] === "f" + i) count("f" + i, value);
    });
    if (misses.length) continue;
    const anchor = evidenceTarget(query, item.ids);
    selected.push(anchor ? { ...item, url: item.url.split("#")[0] + "#" + anchor } : item);
  }
  return { selected, counts };
}
