import assert from "node:assert/strict";
import test from "node:test";
import { canvasRatio, modelSpacing } from "../src/particle-budget.ts";
import { model } from "../src/point-models.ts";
import { textIndex } from "../src/swarm-index.ts";

test("高分屏笔记本、外接大屏和手机都限制全屏画布的像素开销", () => {
  for (const [w, h, dpr, compact] of [
    [1440, 900, 2, false],
    [3840, 2160, 1, false],
    [390, 844, 3, true],
    [1024, 768, 2, true],
  ]) {
    const ratio = canvasRatio(w, h, dpr, compact);
    assert(ratio > 0 && ratio <= dpr);
    assert(w * h * ratio ** 2 <= (compact ? 900_000 : 1_800_000) + 1);
  }
  assert.equal(canvasRatio(1280, 720, 1, false), 1);
});

test("缩略图和详情均从源模型降低采样量，保留模型的各个活动部件", () => {
  for (const code of ["17", "cs.RO", "cs.CV", "gauge"]) {
    const original = model(code, 1.8);
    const parts = new Set(original.map((p) => p[3]));
    for (const compact of [false, true]) {
      const icon = model(code, modelSpacing(false, compact));
      const detail = model(code, modelSpacing(true, compact));
      assert(icon.length < detail.length);
      assert(detail.length < original.length / 3);
      for (const points of [icon, detail]) {
        assert.deepEqual(new Set(points.map((p) => p[3])), parts);
      }
    }
  }
});

test("全文索引按需加载，两个搜索框共用请求，按编号填入已有分组", async (t) => {
  const rows = [{ id: "a", text: "" }, { id: "b", text: "" }];
  const load = textIndex("/swarm.json", rows);
  const request = t.mock.method(globalThis, "fetch", async () =>
    Response.json([{ id: "b", text: "乙" }, { id: "a", text: "甲" }]),
  );
  assert.equal(request.mock.callCount(), 0);
  const first = load();
  assert.equal(load(), first);
  await first;
  assert.deepEqual(rows.map((row) => row.text), ["甲", "乙"]);
  assert.equal(load(), undefined);
  assert.equal(request.mock.callCount(), 1);
});

test("索引缺失或请求失败时不混用部分结果，后续搜索可以重试", async (t) => {
  const rows = [{ id: "a", text: "" }, { id: "b", text: "" }];
  const load = textIndex("/swarm.json", rows);
  const request = t.mock.method(globalThis, "fetch", async () =>
    Response.json([{ id: "a", text: "甲" }, { id: "b", text: "乙" }]),
  );
  request.mock.mockImplementationOnce(async () => new Response(null, { status: 503 }));
  await assert.rejects(load());
  request.mock.mockImplementationOnce(async () => Response.json([{ id: "a", text: "旧" }]));
  await assert.rejects(load());
  assert.deepEqual(rows.map((row) => row.text), ["", ""]);
  await load();
  assert.deepEqual(rows.map((row) => row.text), ["甲", "乙"]);
});
