import test from "node:test";
import assert from "node:assert/strict";
import { assertUniqueClaims } from "./case-duplicates.mjs";
import { data, validate } from "./check.mjs";

// Only the identifiers and claims vary. Supply valid evidence for every PIR so
// a missing source cannot make a negative test pass for the wrong reason.
function registry(...rows) {
  const cases = rows.map((row, i) => {
    const c = { ...data.cases[0] };
    delete c.doi;
    delete c.paperUrl;
    return {
      ...c,
      id: `PIR-2026-90000${i}`,
      level: "E1",
      status: "未发现公开处理",
      claim: "第 １ 组 F1 偏高",
      ...row,
    };
  });
  const evidence = cases.map((c, i) => ({
    ...data.evidence[0],
    id: `EVID-90000${i}`,
    caseId: c.id,
    parents: [],
  }));
  return { cases, evidence, events: [] };
}

function duplicate(left, right, reason) {
  for (const pair of [
    [left, right],
    [right, left],
  ]) {
    assert.throws(
      () => validate(registry(...pair)),
      (err) => {
        assert.match(err.message, /重复案件/);
        assert.match(err.message, /PIR-2026-900000/);
        assert.match(err.message, /PIR-2026-900001/);
        assert.match(err.message, reason);
        return true;
      },
    );
  }
}

const v1 = "https://arxiv.org/abs/2311.07911v1";
const v2 = "https://arxiv.org/pdf/2311.07911v2.pdf";
const alias = "10.48550/arXiv.2311.07911";
const article = "https://example.org/Paper/1";

test("登记查重：原文链接相同但只在一边填 DOI，保留主张的 NFKC、大小写和空白规范化", () => {
  duplicate(
    { doi: "10.1000/a", paperUrl: article },
    { paperUrl: article, claim: "第1组f1偏高" },
    /URL/,
  );
  duplicate({ doi: alias, paperUrl: v1 }, { paperUrl: v1 }, /arXiv/);
  duplicate({ doi: "10.1000/a", paperUrl: v1 }, { paperUrl: v1 }, /arXiv/);
});

test("登记查重：DOI 别名、同版本 arXiv 摘要与 PDF、无版本 arXiv 与 DataCite", () => {
  duplicate(
    { doi: "10.1000/ABC/item" },
    { paperUrl: "https://doi.org/10.1000/abc%2Fitem" },
    /DOI/,
  );
  duplicate(
    { paperUrl: v1 },
    { paperUrl: "https://arxiv.org/pdf/2311.07911v1.pdf" },
    /arXiv/,
  );
  duplicate(
    { doi: alias },
    { paperUrl: "https://arxiv.org/abs/2311.07911" },
    /arXiv/,
  );
  duplicate({ doi: alias + "v1" }, { paperUrl: v1 }, /arXiv/);
});

test("登记查重：不跨字段拼接、不折叠普通 URL 路径大小写，允许同文不同问题", () => {
  validate(
    registry(
      { paperUrl: article, claim: "23 组实验" },
      { paperUrl: article + "2", claim: "3 组实验" },
      { paperUrl: article.toLowerCase(), claim: "23 组实验" },
      { paperUrl: article, claim: "不同问题" },
    ),
  );
});

test("登记查重：版本不一致或标识冲突不借共同链接、标题或 DOI 推断重复", () => {
  for (const pair of [
    [{ paperUrl: v1 }, { paperUrl: v2 }],
    [{ paperUrl: v1 }, { doi: alias }],
    [
      { doi: alias, paperUrl: v1 },
      { doi: alias, paperUrl: v2 },
    ],
    [
      { doi: "10.1000/a", paperUrl: v1 },
      { doi: "10.1000/b", paperUrl: v1 },
    ],
    [
      { doi: "10.1000/a", paperUrl: v1 },
      { doi: "10.1000/a", paperUrl: "https://arxiv.org/abs/2401.00001v1" },
    ],
    [
      { doi: "10.1000/a", paperUrl: "https://doi.org/10.1000/b" },
      { doi: "10.1000/b" },
    ],
    [
      { doi: alias, paperUrl: "https://arxiv.org/abs/2401.00001v1" },
      { paperUrl: "https://arxiv.org/abs/2401.00001v1" },
    ],
    [{ doi: alias + "v2", paperUrl: v1 }, { paperUrl: v1 }],
  ]) {
    validate(registry(...pair));
    validate(registry(...pair.reverse()));
  }
});

test("登记查重：冲突候选不能遮住后续匹配，也不能放行完全相同的原始记录", () => {
  const a = { doi: "10.1000/a", paperUrl: article };
  const b = { doi: "10.1000/b", paperUrl: article };
  assert.throws(() => validate(registry(a, b, b)), /重复案件.*900001.*900002/);
  const inconsistent = { doi: alias + "v2", paperUrl: v1 };
  duplicate(inconsistent, inconsistent, /标识/);
});

test("登记查重：百分号编码的旧版 arXiv 链接与未编码链接同版本判重、异版本放行且畸形编码不崩溃", () => {
  const decodedV1 = "https://arxiv.org/abs/hep-th/9901001v1";
  const encodedV1 = "https://arxiv.org/abs/hep-th%2F9901001v1";
  const encodedPdfV1 = "https://arxiv.org/pdf/hep-th%2F9901001v1.pdf";
  const encodedV2 = "https://arxiv.org/abs/hep-th%2F9901001v2";
  const legacyAlias = "10.48550/arXiv.hep-th/9901001";

  duplicate({ paperUrl: decodedV1 }, { paperUrl: encodedV1 }, /arXiv/);
  duplicate({ paperUrl: decodedV1 }, { paperUrl: encodedPdfV1 }, /arXiv/);
  duplicate({ doi: legacyAlias + "v1" }, { paperUrl: encodedV1 }, /arXiv/);
  duplicate(
    { doi: legacyAlias },
    { paperUrl: "https://arxiv.org/abs/hep-th%2F9901001" },
    /arXiv/,
  );

  // Different versions and malformed percent-encoding do not falsely collide or throw URIError.
  validate(registry({ paperUrl: decodedV1 }, { paperUrl: encodedV2 }));
  validate(registry({ paperUrl: encodedV2 }, { paperUrl: decodedV1 }));
  assertUniqueClaims(
    registry(
      { paperUrl: decodedV1 },
      { paperUrl: "https://arxiv.org/abs/hep-th%ZZ9901001v1" },
    ).cases,
  );
});
