import { mergeReports } from "../skills/author-paper-review/scripts/merge.mjs";

export function mergeLibrary(items, r) {
  // Revisit all observations so a late conflicting record can invalidate
  // a provisional match. No transient keys are required after a JSON reload.
  const rows = mergeReports([{ papers: items }, r], { library: true });
  items.length = 0;
  for (const row of rows) items.push(row);
}

export function mergeCoverage(sources, r) {
  const seen = new Set(sources.map((s) => JSON.stringify(s)));
  const add = (s) => {
    const entry = {
      from: s.from || s.source || "",
      count: s.count,
      error: s.error || "",
      ...(s.retrieved ? { retrieved: s.retrieved } : {}),
    };
    const key = JSON.stringify(entry);
    if (!seen.has(key)) {
      seen.add(key);
      sources.push(entry);
    }
  };
  const upstream =
    Array.isArray(r.sources) && r.sources.length ? r.sources : null;
  if (!upstream) {
    add({
      ...r,
      from: [r.source, r.id, r.query].filter(Boolean).join(" "),
      count: r.papers.length,
    });
    return;
  }
  const stack = upstream.slice().reverse();
  while (stack.length) {
    const s = stack.pop();
    if (!s || typeof s !== "object") continue;
    if (Array.isArray(s.upstream) && s.upstream.length) {
      for (let i = s.upstream.length - 1; i >= 0; i--)
        stack.push(s.upstream[i]);
    } else add(s);
  }
}
