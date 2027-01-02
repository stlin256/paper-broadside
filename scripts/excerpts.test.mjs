import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { parseSubmission } from "../src/submission.mjs";
import {
  appendEvidence,
  excerptBlock,
  kinds,
  markRange,
  parseExcerpts,
  parts,
  region,
} from "../src/excerpts.mjs";
import { figureSection, parseFigures, stages } from "../src/figures.mjs";
import { formatEvidenceCopy } from "../src/submit-helpers.mjs";

const sample = readFileSync("docs/READER-EXAMPLE.md", "utf8");
const example = readFileSync("docs/ifeval-excerpts/README.md", "utf8");
const base = {
  role: "原文",
  kind: "文本",
  source: "https://example.org/table#row-4",
  location: "v2 表 2 行 4",
  note: "请核对单位",
  text: "命中 ⟦17⟧ 项",
};
const doc = (block) => "## 调查记录\n复算\n## 证据摘抄\n" + block;
const pic = {
  stage: "全程显示",
  caption: "复算图，投稿人自绘",
  path: "evidence/figure-1.png",
};

test("手写模板、完整示例与定位参考可按同一份规约交稿", () => {
  const template = readFileSync("submissions/TEMPLATE.md", "utf8");
  assert.throws(() => parseExcerpts(template));
  const entry = parseSubmission(sample);
  const [clip] = parseExcerpts(sample);
  assert.equal(clip.kind, "代码");
  assert.equal(parts(clip.text)[1], "total_goal_conditions");
  let filled = template.replaceAll("\r\n", "\n");
  for (const [name, value] of Object.entries(entry))
    filled = filled.replace("## " + name + "\n", (h) => h + value + "\n");
  filled += "\n" + excerptBlock(clip);
  assert.deepEqual(parseSubmission(filled), entry);
  assert.deepEqual(parseExcerpts(filled), [clip]);
  const guide = readFileSync(
    "skills/paper-evidence-review/references/evidence-location.md",
    "utf8",
  );
  const fixtures = [...guide.matchAll(/```markdown\r?\n([\s\S]+?)```/g)];
  assert.equal(fixtures.length, 2);
  for (const [, fixture] of fixtures)
    assert.equal(parseExcerpts("## 调查记录\n示例\n" + fixture).length, 1);
});

test("六种摘抄往返保留缩进、标记、围栏里的伪标题和原图顺序", () => {
  const text = "  ## 调查记录\n## 证据摘抄\n  <!-- ⟦17⟧ -->";
  const items = kinds
    .filter((k) => k !== "图片")
    .map((kind) => ({ ...base, kind, text }));
  const box = [77.3, 33, 5.4, 39];
  const image = { ...base, kind: "图片", path: pic.path, box };
  const figs = [{ ...pic, stage: "核对结果", path: "evidence/later.png" }, pic];
  const md =
    doc([...items, image].map(excerptBlock).join("\n\n")) + figureSection(figs);
  const parsed = parseExcerpts(md.replaceAll("\n", "\r\n"));
  assert.deepEqual(parsed.slice(0, -1), items);
  assert.deepEqual(parsed.at(-1).box, box);
  assert.equal(parsed.at(-1).image, 1);
  assert.throws(() =>
    parseExcerpts(md + "\n## 证据摘抄\n" + excerptBlock(base)),
  );
  assert.throws(() => parseExcerpts(excerptBlock(base)));
  assert.throws(() =>
    parseExcerpts("## 证据摘抄\n" + excerptBlock(base) + "\n## 调查记录"),
  );
  assert.throws(() => parseExcerpts(doc(""), [], { historical: true }));
});

test("图片摘抄只绑定唯一、全程可见且在原图内的选区", () => {
  const block = doc(
    excerptBlock({
      ...base,
      kind: "图片",
      path: pic.path,
      box: [10, 10, 90, 90],
    }),
  );
  for (const figs of [
    [],
    [pic, pic],
    [{ ...pic, stage: "原说法" }],
    [pic, { ...pic, stage: "核对结果" }],
  ])
    assert.throws(() => parseExcerpts(block, figs), /全程显示/);
  for (const box of [
    [0, 0, 0, 20],
    [1, 2, 3, 99],
    [-1, 0, 20, 20],
    [0, 0, 5],
    ["1e1", 2, 3, 4],
  ])
    assert.throws(() => region(box));
  assert.deepEqual(region(["0", "0", "100", "100"]), [0, 0, 100, 100]);
});

test("拒绝无效来源、越界选区、嵌套重点和未闭合的摘抄", () => {
  for (const source of [
    "http://example.org",
    "https://user@example.org",
    "https://example.org\n批注 x",
  ])
    assert.throws(() => excerptBlock({ ...base, source }));
  assert.equal(markRange("甲乙丙", 1, 2), "甲⟦乙⟧丙");
  for (const range of [
    [0, 0],
    [-1, 3],
    [1, 4],
    [1, 2.5],
  ])
    assert.throws(() => markRange("甲乙丙", ...range));
  for (const text of [
    "缺少高亮",
    "⟦  ⟧",
    "⟦甲⟦乙⟧⟧",
    "⟦甲⟧\n~~~",
    "⟦a⟧" + "b".repeat(600),
  ])
    assert.throws(() => excerptBlock({ ...base, text }));
  assert.throws(
    () => parseExcerpts(doc(excerptBlock(base).slice(0, -3))),
    /结束/,
  );
});

test("编辑示例的分享文案包括三条摘抄、原始定位、选区、边界与回链", () => {
  const entry = parseSubmission(example);
  const images = parseFigures(example).map((pic) => ({
    ...pic,
    src: "/figures/check.png",
  }));
  const excerpts = parseExcerpts(example);
  assert.deepEqual(
    excerpts.map((e) => e.kind),
    ["文本", "代码", "图片"],
  );
  const loc = new URL("https://example.org/cases/test/");
  const copy = formatEvidenceCopy(
    { ...entry, images, excerpts },
    stages.slice(1),
    "reader-test",
    loc,
  );
  for (const item of excerpts)
    for (const value of [item.location, item.source, item.note])
      assert.ok(copy.includes(value));
  for (const value of [
    entry.证据边界,
    "77.3% / 33% / 5.4% / 39%",
    loc.href + "#reader-test",
    "https://example.org/figures/check.png",
  ])
    assert.ok(copy.includes(value));
});

test("工作台只接受摘抄条目，原文围栏中的二级标题保留，手填分区不能截断后续材料", () => {
  const body = sample.split("## 证据摘抄")[0];
  const block = excerptBlock({ ...base, text: "## 互动配图\n⟦原文⟧" });
  const photos = [
    {
      ...pic,
      excerpt: excerptBlock({
        ...base,
        kind: "图片",
        path: pic.path,
        box: [5, 6, 7, 8],
      }),
    },
  ];
  const out = appendEvidence(body, block, photos);
  assert.deepEqual(
    parseExcerpts(out).map((e) => e.kind),
    ["文本", "图片"],
  );
  assert.deepEqual(parseSubmission(out), parseSubmission(sample));
  assert.throws(
    () => appendEvidence(body, block + "\n## 附录", photos),
    /二级标题/,
  );
  assert.throws(() => appendEvidence(sample, block, []), /下方/);
  assert.throws(() => parseExcerpts(appendEvidence(body, "", [])), /至少需要一条/);
});
