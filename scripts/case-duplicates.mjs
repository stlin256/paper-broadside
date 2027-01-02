import assert from "node:assert/strict";
import { paperIdentity } from "../src/cases.mjs";
import {
  arxivFromDoi,
  arxivVersion,
} from "../skills/author-paper-review/scripts/identity.mjs";

// The detail page groups versions of a work. A duplicate check must retain
// explicit revisions: neither an unversioned alias nor a shared DOI pins one.
function claimPaper(c) {
  const paper = paperIdentity(c);
  const versions = new Set(
    [
      arxivVersion(c.paperUrl),
      arxivFromDoi(c.doi),
      arxivFromDoi(c.paperUrl),
    ].filter((v) => v && /v\d+$/.test(v)),
  );
  if (paper.conflicted || versions.size > 1) {
    // Don't infer aliases from contradictory metadata. Still reject a copy.
    return { id: c.id, keys: [["原始标识", [c.doi, c.paperUrl]]] };
  }
  const arxiv = versions.values().next().value ?? paper.arxiv;
  return {
    id: c.id,
    doi: paper.pubDoi,
    arxiv,
    keys: [
      ["DOI", paper.pubDoi],
      ["arXiv", arxiv],
      ["URL", c.paperUrl],
    ],
  };
}

export function assertUniqueClaims(cases) {
  const groups = Map.groupBy(cases, (c) =>
    c.claim.normalize("NFKC").toLowerCase().replace(/\s/g, ""),
  );
  for (const group of groups.values()) {
    if (group.length < 2) continue;
    const seen = new Map();
    for (const c of group) {
      const paper = claimPaper(c);
      for (const [kind, value] of paper.keys) {
        if (!value) continue;
        const key = JSON.stringify([kind, value]);
        const candidates = seen.get(key) ?? [];
        // Keep every candidate: the same URL can carry incompatible DOIs.
        const match = candidates.find(
          (p) =>
            (!p.doi || !paper.doi || p.doi === paper.doi) &&
            (!p.arxiv || !paper.arxiv || p.arxiv === paper.arxiv),
        );
        if (match)
          assert.fail(
            `重复案件 ${match.id} 与 ${c.id}（${kind} 匹配，主张相同）`,
          );
        candidates.push(paper);
        seen.set(key, candidates);
      }
    }
  }
}
