import assert from "node:assert/strict";
import test from "node:test";
import { indexPaperCases, revisionComparison } from "../src/cases.mjs";

const title = "A study";
const preprint = {
  id: "A",
  title,
  paperUrl: "https://arxiv.org/abs/2404.06654v3",
};
const published = { id: "B", title, doi: "10.1234/paper" };
const both = { ...preprint, id: "C", doi: published.doi };
const alias = { id: "D", doi: "10.48550/arXiv.2404.06654" };
const ids = (rows) => rows.map(({ record }) => record.id);

test("同题预印本与出版 DOI 只列作双向候选，不沿第三案传递同篇关系", () => {
  const find = indexPaperCases([published, both, preprint, alias]);
  assert.deepEqual(ids(find(preprint).related), ["C", "D"]);
  assert.deepEqual(ids(find(preprint).candidates), ["B"]);
  assert.deepEqual(ids(find(published).related), ["C"]);
  assert.deepEqual(ids(find(published).candidates), ["A"]);
  assert.deepEqual(ids(find(both).related), ["B", "A", "D"]);
  assert.deepEqual(find(both).candidates, []);
  assert.deepEqual(find(alias).candidates, []);
  assert.deepEqual(indexPaperCases([preprint])(preprint).candidates, []);
});

test("题名不足以覆盖冲突、补全缺失编号或近似匹配", () => {
  const conflict = {
    ...published,
    id: "E",
    paperUrl: "https://doi.org/10.1234/other",
  };
  const rows = [
    preprint,
    { ...published, title: "A study II" },
    { id: "X", title, paperUrl: "https://example.org/other" },
    { id: "Y", title, doi: "10.48550/arXiv.2404.00001" },
    conflict,
  ];
  const find = indexPaperCases(rows);
  for (const c of rows) {
    assert.deepEqual(find(c).candidates, []);
    assert.deepEqual(find(c).related, []);
  }
  const wrongDoi = { ...both, id: "W", doi: "10.1234/different" };
  const otherArxiv = {
    ...both,
    id: "Z",
    paperUrl: "https://arxiv.org/abs/2404.00001v1",
  };
  assert.deepEqual(indexPaperCases([both, wrongDoi, otherArxiv])(both), {
    related: [],
    candidates: [],
  });
});

test("同篇只显示最强匹配依据，原文链接精确相同时不重复列为同题", () => {
  const url = "https://example.org/p";
  const a = { ...alias, title, paperUrl: url };
  const b = { ...published, paperUrl: url };
  const find = indexPaperCases([a, b, both, preprint]);
  assert.deepEqual(
    find(a).related.map((r) => r.reason),
    ["原文链接相同", "arXiv 编号相同", "arXiv 编号相同"],
  );
  assert.deepEqual(find(a).candidates, []);
  assert.equal(find(b).related[1].reason, "出版 DOI 相同");
});

test("仅提示同一 arXiv 作品的显式不同版本，保留页码和证据归属", () => {
  const source = "https://arxiv.org/pdf/2404.06654v1#page=12";
  const evidence = [
    { id: "1", source },
    { id: "2", source: preprint.paperUrl },
    { id: "3", source: "https://arxiv.org/pdf/2404.06654" },
    { id: "4", source: "https://arxiv.org/pdf/2404.00001v1" },
    { id: "5", source: "https://example.org/abs/2404.06654v1" },
    { id: "6", source: "https://doi.org/10.48550/arXiv.2404.06654v2" },
  ];
  assert.deepEqual(revisionComparison({ ...preprint, evidence }), {
    registered: { version: "v3", href: preprint.paperUrl },
    cited: [
      { id: "1", version: "v1", href: source },
      { id: "6", version: "v2", href: evidence[5].source },
    ],
  });
  assert.equal(revisionComparison({ ...alias, evidence }), undefined);
  assert.equal(
    revisionComparison({ ...preprint, evidence: evidence.slice(1, 5) }),
    undefined,
  );
});

test("版本 DOI 不指向未固定版本的链接，冲突版本和冲突编号不推断", () => {
  const evidence = [{ id: "1", source: preprint.paperUrl }];
  const doi = alias.doi + "v2";
  const c = { doi, evidence, paperUrl: "https://arxiv.org/abs/2404.06654" };
  assert.equal(
    revisionComparison(c).registered.href,
    "https://doi.org/10.48550/arxiv.2404.06654v2",
  );
  assert.equal(
    revisionComparison({
      ...c,
      paperUrl: "https://arxiv.org/abs/2404.06654v1",
    }),
    undefined,
  );
  assert.equal(
    revisionComparison({
      ...c,
      paperUrl: "https://arxiv.org/abs/2404.00001v2",
    }),
    undefined,
  );
});

test("查找已索引的论文时不再读取无关案件的标识", () => {
  let reads = 0;
  const other = {
    id: "unrelated",
    title: "Other",
    get paperUrl() {
      reads++;
      return "https://example.org/unrelated";
    },
  };
  const find = indexPaperCases([other, preprint, both]);
  reads = 0;
  assert.deepEqual(ids(find(preprint).related), ["C"]);
  assert.deepEqual(ids(find(both).related), ["A"]);
  assert.equal(reads, 0);
});
