import assert from "node:assert/strict";
import test from "node:test";
import { listResistance } from "../src/swarm-scroll.mjs";

test("滚到列表顶部的惯性和单次大滚轮都不会退出", () => {
  const pull = listResistance();
  pull.reset(1000);
  for (const t of [1004, 1020, 1110, 1160]) assert.equal(pull.pull(120, t), 0);
  const first = pull.pull(1000, 1300);
  assert(first > 0 && first < 1);
  assert.equal(pull.pull(1000, 1800), first);
});

test("持续反向滚动可退出，停顿或反向后重新积累", () => {
  const pull = listResistance();
  const first = pull.pull(80, 0);
  const second = pull.pull(80, 85);
  assert(second > first && second < 1);
  assert.equal(pull.pull(80, 150), 1);
  pull.reset();
  assert.equal(pull.pull(80, 240), first);
  assert.equal(pull.pull(80, 610), first);
  for (let i = 1; i <= 28; i++) pull.pull(5, 610 + i * 10);
  assert.equal(pull.pull(1, 900), 1);
});
