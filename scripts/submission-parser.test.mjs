import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolveGuide } from "../src/explain.mjs";
import { figureSection, parseFigures } from "../src/figures.mjs";
import { parseSubmission } from "../src/submission.mjs";

test("投稿与配图解析跳过围栏代码块、拦截波浪线围栏与超长图注，手写导读须三项齐全", () => {
  const example = readFileSync("docs/READER-EXAMPLE.md", "utf8");
  const baseEntry = parseSubmission(example);

  // Code blocks inside 调查记录 containing ## headings, comments or ## 互动配图 must not break or truncate parsing.
  // Insert the fixture inside the record, before the separate excerpt section.
  const withCode =
    example.split("## 证据摘抄")[0] +
    "\n<!--\n示例注释内含围栏：\n```md\n## 原说法\n```\n-->\n```python\n## 原说法\n## step 1\n## 互动配图\n<!-- keep html comment -->\nprint('ok')\n```\n\n~~~bash\n## 核对结果\necho done\n~~~\n";
  const parsed = parseSubmission(withCode);
  assert.equal(parsed.原说法, baseEntry.原说法);
  assert(!parsed.调查记录.includes("示例注释内含围栏"));
  assert(parsed.调查记录.includes("print('ok')"));
  assert(parsed.调查记录.includes("echo done"));
  assert(parsed.调查记录.includes("<!-- keep html comment -->"));
  assert.deepEqual(parseFigures(withCode), []);

  // Tilde fences in short fields must be rejected just like backtick fences.
  assert.throws(
    () => parseSubmission(example.replace(baseEntry.原说法, "~~~\ncode\n~~~")),
    /普通文字/,
  );

  // 来源定位 with only URLs and no location text must fail; Markdown link + location must pass.
  assert.throws(
    () =>
      parseSubmission(
        example.replace(
          baseEntry.来源定位,
          "https://example.org/a https://example.org/b",
        ),
      ),
    /来源定位/,
  );
  const withMdLink = parseSubmission(
    example.replace(
      baseEntry.来源定位,
      "[arXiv](https://arxiv.org/abs/2311.07911v1) Table 1",
    ),
  );
  assert.match(withMdLink.来源定位, /Table 1/);

  // figureSection must enforce the same 180-character caption limit as parseFigures.
  assert.throws(
    () =>
      figureSection([
        {
          stage: "核对结果",
          caption: "a".repeat(181),
          path: "evidence/figure-1.png",
        },
      ]),
    /180 字以内/,
  );
  const exact180 = figureSection([
    {
      stage: "核对结果",
      caption: "a".repeat(180),
      path: "evidence/figure-1.png",
    },
  ]);
  assert.equal(parseFigures(withCode + exact180).length, 1);

  // Manual guide must provide all three of headline, summary and limit.
  const c = { id: "PIR-2026-999999" };
  const ev = [
    {
      id: "EVID-999999",
      caseId: c.id,
      position: "支持",
      source: "https://example.org/a",
    },
  ];
  for (const partial of [
    { evidenceId: "EVID-999999", headline: "只有标题" },
    { evidenceId: "EVID-999999", headline: "标", summary: "摘", limit: "  " },
    { evidenceId: "EVID-999999", summary: "只有摘要" },
  ]) {
    assert.throws(() => resolveGuide(c, ev, partial, {}), /手写导读/);
  }
  const complete = resolveGuide(
    c,
    ev,
    { evidenceId: "EVID-999999", headline: "标", summary: "摘", limit: "界" },
    {},
  );
  assert.equal(complete.headline, "标");
  assert.equal(complete.summary, "摘");
  assert.equal(complete.limit, "界");
});

test("配图解析与正文共用注释/围栏识别，支持闭合围栏尾随制表符并拦截重复配图区块", () => {
  const example = readFileSync("docs/READER-EXAMPLE.md", "utf8");

  // 1) Comment containing an unclosed tilde fence before a real ## 互动配图 must not swallow the figure.
  const commentFenceDoc =
    example +
    "\n<!--\n~~~md\n-->\n\n## 互动配图\n\n![核对结果 · 对照图](evidence/check.png)\n";
  assert.equal(
    parseSubmission(commentFenceDoc).原说法,
    parseSubmission(example).原说法,
  );
  assert.deepEqual(parseFigures(commentFenceDoc), [
    { stage: "核对结果", caption: "对照图", path: "evidence/check.png" },
  ]);

  // 2) Fake ## 互动配图 inside HTML comments or fenced code blocks must be ignored; closing fence with trailing tab must close cleanly.
  const fakeAndTabDoc =
    example +
    "\n~~~bash\n## 互动配图\n![核对结果 · 代码假图](evidence/fake-code.png)\n~~~\t\n\n```md\n## 互动配图\n![核对结果 · 反引号假图](evidence/fake-bt.png)\n``` \t\n\n<!--\n## 互动配图\n![核对结果 · 注释假图](evidence/fake-comment.png)\n-->\n\n## 互动配图\n\n![原说法 · 真实图](evidence/real.png)\n";
  assert.equal(
    parseSubmission(fakeAndTabDoc).原说法,
    parseSubmission(example).原说法,
  );
  assert.deepEqual(parseFigures(fakeAndTabDoc), [
    { stage: "原说法", caption: "真实图", path: "evidence/real.png" },
  ]);

  // 3) Only fake figure headings (comment / code block) yield no figures.
  const onlyFakeDoc =
    example +
    "\n<!--\n## 互动配图\n![核对结果 · 假图](evidence/fake.png)\n-->\n~~~md\n## 互动配图\n![核对结果 · 假图2](evidence/fake2.png)\n~~~\t\n";
  assert.deepEqual(parseFigures(onlyFakeDoc), []);

  // 4) Two real ## 互动配图 sections must still fail.
  const duplicateRealDoc =
    commentFenceDoc +
    "\n## 互动配图\n\n![全程显示 · 第二张](evidence/two.png)\n";
  assert.throws(() => parseFigures(duplicateRealDoc), /只能有一个互动配图区块/);
});
