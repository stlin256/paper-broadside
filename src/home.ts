import { selectHomeUpdates } from "./cases.mjs";
import { cases, tasks, link } from "./lib";
import { lab } from "./lab";
const updates = selectHomeUpdates(cases, 3);
const feeds = [
  cases.slice(0, 4),
  [...cases]
    .sort(
      (a, b) => b.created.localeCompare(a.created) || b.id.localeCompare(a.id),
    )
    .slice(0, 4),
];
const shown = new Set([
  ...lab.map((item) => item.caseId),
  ...feeds.flat().map((c) => c.id),
  ...updates.map(({ c }) => c.id),
  ...tasks.slice(0, 3).map((t) => t.caseId),
]);
const pool = cases
  .filter(
    (c) => c.scope === "泛 AI" && c.explanation?.summary && !shown.has(c.id),
  )
  .map((c) => ({
    url: link(c.id) + "#story",
    category: c.category,
    headline: c.explanation.headline,
    summary: c.explanation.summary,
  }));

export { updates, feeds, pool };
