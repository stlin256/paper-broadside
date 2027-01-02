import test from "node:test";
import assert from "node:assert/strict";
import { queryFor, identifiers, matches } from "../src/find.mjs";

const arxivCase = {
  id: "PIR-2026-000032",
  paperUrl: "https://arxiv.org/abs/2311.07911v1",
  doi: "10.48550/arxiv.2311.07911",
  evidence: [],
};
const doiCase = {
  id: "PIR-2026-000031",
  paperUrl: "https://aclanthology.org/2023.emnlp-main.20/",
  doi: "10.18653/v1/2023.emnlp-main.20",
  evidence: [{ id: "EVID-000035" }],
};

test("参考文献里的 arXiv 编号带分类标签或 export 域名时仍按编号匹配", () => {
  const ids = identifiers(arxivCase);
  for (const q of [
    "arXiv:2311.07911v1 [cs.CL]",
    "arXiv:2311.07911v1[cs.CL]",
    "arXiv:2311.07911 [cs.CL]",
    "arXiv: 2311.07911v1 [cs.CL].",
    "https://export.arxiv.org/abs/2311.07911v1",
    "https://export.arxiv.org/pdf/2311.07911v2.pdf",
    "export.arxiv.org/abs/2311.07911",
  ]) {
    assert.deepEqual(queryFor(q), { id: "2311.07911", kind: "arxiv" }, q);
    assert(matches(queryFor(q), ids, ""), q);
  }
  for (const q of [
    "arXiv:2311.079 [cs.CL]",
    "arXiv:2311.07911 [cs.CL] appendix",
    "https://example.org/abs/2311.07911",
  ]) {
    assert.notEqual(queryFor(q).kind, "arxiv", q);
    assert(!matches(queryFor(q), ids, ""), q);
  }
});

test("标识末尾的句读不改变 DOI 与记录编号的精确匹配", () => {
  const ids = identifiers(doiCase);
  for (const q of [
    "https://doi.org/10.18653/v1/2023.emnlp-main.20.",
    "https://doi.org/10.18653/v1/2023.emnlp-main.20,",
    "doi:10.18653/v1/2023.emnlp-main.20;",
    "10.18653/v1/2023.emnlp-main.20.",
  ]) {
    assert.deepEqual(
      queryFor(q),
      { id: "10.18653/v1/2023.emnlp-main.20", kind: "doi" },
      q,
    );
    assert(matches(queryFor(q), ids, ""), q);
  }
  assert(!matches(queryFor("10.18653/v1/2023.emnlp-main.21."), ids, ""));
  for (const q of ["PIR-2026-000031.", " PIR-2026-000031, ", "EVID-000035;"]) {
    const query = queryFor(q);
    assert.equal(query.kind, "record", q);
    assert.equal(query.id, q.trim().replace(/[.,;]+$/, "").toLowerCase(), q);
  }
  // Plain words keep their punctuation so text search is unchanged.
  assert.deepEqual(queryFor("Context Size."), {
    kind: "text",
    terms: ["context", "size."],
  });
});
