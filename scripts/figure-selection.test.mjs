import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { imageRegion } from "../src/excerpt-input.ts";
import { parseExcerpts } from "../src/excerpts.mjs";
import { figureSection, parseFigures } from "../src/figures.mjs";

test("上传区只限制缩略图尺寸，不压缩框选原图", () => {
  const styles = readFileSync("src/Submit.astro", "utf8");
  assert.doesNotMatch(styles, /#pasteArea\s+:global\(img\)/);
  assert.match(styles, /#pasteArea\s+:global\(li > img\)/);
});

function editor(initialStage) {
  const enabled = {};
  const stage = { value: initialStage };
  const inputs = [77.3, 33, 5.4, 39].map(String).map((value) => ({ value }));
  const overlay = { style: {} };
  const values = {
    "[data-role]": "原文",
    "[data-source]": "https://example.org/",
    "[data-location]": "图 2",
    "[data-note]": "核对最后三格",
  };
  const meta = {
    append() {},
    querySelector: (key) => ({ value: values[key] }),
  };
  const frame = {
    querySelector: (key) => (key === "img" ? {} : overlay),
    getBoundingClientRect: () => ({
      left: 30,
      top: 40,
      width: 500,
      height: 200,
    }),
    setPointerCapture(id) {
      this.id = id;
    },
    hasPointerCapture(id) {
      return this.id === id;
    },
  };
  const panel = {
    querySelector: (key) => (key === "[data-meta]" ? meta : frame),
    querySelectorAll: () => inputs,
  };
  const li = {
    append() {},
    querySelector: (key) =>
      ({ select: stage, fieldset: panel, "[data-enable]": enabled })[key],
  };
  const toggle = (checked) => {
    enabled.checked = checked;
    enabled.onchange();
  };
  const previous = globalThis.document;
  try {
    globalThis.document = {
      querySelector: () => ({ content: { cloneNode() {} } }),
    };
    const excerpt = imageRegion(li, "blob:figure", () => {});
    return { stage, toggle, inputs, overlay, frame, excerpt };
  } finally {
    if (previous === undefined) delete globalThis.document;
    else globalThis.document = previous;
  }
}

test("取消框选时，每张配图都恢复自己最近选择的显示步骤", () => {
  const a = editor("动手核对");
  const b = editor("核对结果");
  a.toggle(true);
  b.toggle(true);
  assert.equal(b.stage.value, "全程显示");
  assert.equal(b.stage.disabled, true);
  b.toggle(false);
  assert.equal(b.stage.disabled, false);
  assert.equal(a.stage.value, "全程显示");
  const path = "evidence/figure-2.png";
  assert.equal(b.excerpt(path), "");
  const markdown = figureSection([
    { path, caption: "结果", stage: b.stage.value },
  ]);
  assert.equal(parseFigures(markdown)[0].stage, "核对结果");
  b.stage.value = "原说法";
  b.toggle(true);
  b.toggle(false);
  assert.equal(b.stage.value, "原说法");
  a.toggle(false);
  assert.equal(a.stage.value, "动手核对");
});

test("手输与反向拖动的框选位置和草稿百分比一致，越界时禁止导出", () => {
  const { toggle, inputs, overlay, frame, excerpt } = editor("原说法");
  toggle(true);
  inputs[0].oninput();
  const path = "evidence/figure-2.png";
  const figures = [{ path, caption: "统计表", stage: "全程显示" }];
  const check = (box) => {
    const md =
      "## 调查记录\n\n## 证据摘抄\n" + excerpt(path) + figureSection(figures);
    assert.deepEqual(parseExcerpts(md)[0].box, box);
    assert.equal(overlay.hidden, false);
    assert.deepEqual(
      ["left", "top", "width", "height"].map((key) => overlay.style[key]),
      box.map((value) => value + "%"),
    );
  };
  check([77.3, 33, 5.4, 39]);
  frame.onpointerdown({
    isPrimary: true,
    button: 0,
    pointerId: 1,
    clientX: 480,
    clientY: 180,
  });
  frame.onpointerup({ pointerId: 1, clientX: 80, clientY: 100 });
  check([10, 30, 80, 40]);
  inputs[2].value = "99";
  inputs[2].oninput();
  assert.equal(overlay.hidden, true);
  assert.throws(() => excerpt(path), /越界/);
});
