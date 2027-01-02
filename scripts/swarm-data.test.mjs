import assert from "node:assert/strict";
import test from "node:test";
import catalog from "../src/disciplines.json" with { type: "json" };
import snapshot from "../src/openalex-topics.json" with { type: "json" };
import { metadata, venues } from "../src/swarm-data.mjs";

test("学科目录的子学科归属唯一，快照中的主题均可定位", () => {
  const fields = Object.entries(catalog.fields);
  const subfields = fields.flatMap(([id, field]) => {
    const children = Object.keys(field.subfields);
    assert.ok(children.length && children.every((key) => key.startsWith(id)));
    return children;
  });
  assert.equal(fields.length, 26);
  assert.equal(new Set(subfields).size, 252);
  for (const work of Object.values(snapshot.works)) {
    assert.ok(work.ids.length && work.title);
    assert.ok(subfields.includes(snapshot.topics[work.topic].subfield));
  }
});

test("有 DOI 的期刊可以独立分类，标题变化或缺少标识符时不套用", () => {
  const title = "Tim-3 expression in cervical cancer promotes tumor metastasis.";
  const doi = "10.1371/journal.pone.0053834";
  const row = metadata({ title, doi, journal: "PLOS ONE" });
  assert.equal(row.subject, undefined);
  assert.equal(row.field, "27");
  assert.equal(row.subfield, "2730");
  assert.equal(metadata({ title, paperUrl: "https://doi.org/" + doi }).work, row.work);
  assert.equal(metadata({ title, journal: "PLOS ONE" }).field, undefined);
  assert.equal(metadata({ title: "An unrelated study", doi }).field, undefined);
});

test("两个同名候选保留 arXiv 专题，不擅自指定主学科", () => {
  const row = metadata({
    title: "DROP: A Reading Comprehension Benchmark Requiring Discrete Reasoning Over Paragraphs",
    doi: "10.18653/v1/N19-1246",
    paperUrl: "https://aclanthology.org/N19-1246/",
  });
  assert.equal(row.subject, "cs.CL");
  assert.equal(row.field, undefined);
});

test("会议名称不设白名单，不要求 DOI 或预印本", () => {
  const row = metadata({ title: "Sample", journal: "New Humanities Forum 2028", published: "2029-03-01" });
  assert.deepEqual(row.venues, [{ name: "New Humanities Forum", year: "2028" }]);
  assert.equal(row.field, undefined);
  assert.deepEqual(venues("USENIX ATC 2024"), [{ name: "USENIX ATC", year: "2024" }]);
});

test("多篇论文的会议年份不串联，保留分会场和原始引用，排除卷页及投稿备注", () => {
  assert.deepEqual(venues("NeurIPS 2023 · ICML 2025"), [
    { name: "NeurIPS", year: "2023" },
    { name: "ICML", year: "2025" },
  ]);
  assert.deepEqual(venues("Findings of ACL 2024 · 8731–8772"), [{ name: "Findings of ACL", year: "2024" }]);
  const journal = "ICML 2025，PMLR 267（页面出版日期）";
  const row = metadata({ journal });
  assert.equal(row.citation, journal);
  assert.deepEqual(row.venues, [{ name: "ICML", year: "2025" }]);
  assert.deepEqual(venues("arXiv:2609.32635v2（ICLR 2027 公开稿）", "2026-09-30"), [
    { name: "arXiv", year: "2026" },
  ]);
});
