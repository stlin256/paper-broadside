import test from "node:test";
import assert from "node:assert/strict";
import { data, validate } from "./check.mjs";

const main = {
  ...data.cases[0],
  id: "PIR-2026-900001",
  level: "E1",
  status: "未发现公开处理",
};
const other = { ...main, id: "PIR-2026-900002", claim: "另一项核查" };
const id = (n) => "EVID-" + String(n).padStart(6, "0");
const row = (n, parents = [], c = main) => ({
  ...data.evidence[0],
  id: id(n),
  caseId: c.id,
  parents: parents.map(id),
});
const check = (evidence, cases = [main], events = []) =>
  validate({ cases, evidence, events });

test("深证据链正反两种输入顺序都能校验，闭合后报循环引用而非栈溢出", () => {
  const size = 12_000;
  const chain = Array.from({ length: size }, (_, i) =>
    row(i, i + 1 < size ? [i + 1] : []),
  );
  check(chain);
  check(chain.toReversed());
  chain.at(-1).parents = [id(0)];
  assert.throws(() => check(chain), /循环引用 EVID-000000/);
});

test("共享上游和多父引用合法；已完成的分支不掩盖另一条分支中的环", () => {
  const graph = [row(1, [2, 3]), row(2, [4]), row(3, [4]), row(4), row(5)];
  check(graph);
  check(graph.toReversed());
  graph[2].parents.push(id(1));
  assert.throws(() => check(graph), /循环引用 EVID-000001/);
  assert.throws(() => check([row(1, [1])]), /循环引用 EVID-000001/);
});

test("不存在或已在另一案访问过的上游均不能引用，报错定位引用的两端", () => {
  assert.throws(
    () => check([row(1, [2])]),
    /错误引用 EVID-000002.*EVID-000001/,
  );
  const graph = [row(2, [], other), row(1, [2])];
  for (const rows of [graph, graph.toReversed()]) {
    assert.throws(
      () => check(rows, [main, other]),
      /错误引用 EVID-000002.*EVID-000001/,
    );
  }
});

test("证据及事件仍须引用已登记案件", () => {
  assert.throws(
    () => check([row(1), row(2, [], other)]),
    /案件不存在 EVID-000002/,
  );
  const event = { ...data.events[0], id: "EVT-900001", caseId: other.id };
  assert.throws(
    () => check([row(1)], [main], [event]),
    /案件不存在 EVT-900001/,
  );
});
