import assert from "node:assert/strict";
import test from "node:test";
import { caseOrigin } from "../src/case-return.mjs";

const library = new URL("https://example.org/paper-broadside/cases/");
const current = new URL("PIR-2026-000001/#record", library);
function from(...urls) {
  const entries = [...urls, current.href].map((url) => ({ url }));
  return caseOrigin(library, current, {
    entries: () => entries,
    currentEntry: { index: entries.length - 1 },
  });
}

test("详情页跳过本案证据锚点，保留原列表的查询、分组和组内搜索", () => {
  const href = library + "?q=AI#swarm/fields/17/list?within=q%3DPIR";
  assert.deepEqual(from(library.href, href, current.href, current.href + "-2"), { href, index: 1, list: true });
  assert.equal(from(library + "#swarm/list").list, true);
});

test("详情页能返回其他站内页面，直接打开或从项目外进入则保留案件库入口", () => {
  for (const path of ["../", "../authors/?q=AI", "PIR-2026-000002/#story"]) {
    const href = new URL(path, library).href;
    assert.deepEqual(from(href), { href, index: 0, list: false });
    assert.deepEqual(caseOrigin(library, current, undefined, href), { href, index: undefined, list: false });
  }
  assert.equal(from(), undefined);
  assert.equal(from(library.href, "https://example.org/another-project/"), undefined);
  assert.equal(from("https://other.example.org/paper-broadside/"), undefined);
  assert.equal(caseOrigin(library, current, undefined, ""), undefined);
});
