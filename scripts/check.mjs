import Ajv from "ajv";
import formats from "ajv-formats";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import assert from "node:assert/strict";
import { compareLatest, independentCount } from "../src/cases.mjs";
import { assertUniqueClaims } from "./case-duplicates.mjs";
const read = (p) => JSON.parse(readFileSync(p, "utf8"));
const ajv = formats(new Ajv());
const sets = { cases: "case", evidence: "evidence", events: "event" };
export function loadDir(dir, list = readdirSync) {
  return list(dir)
    .filter((x) => x.endsWith(".json"))
    .sort()
    .flatMap((x) => read(join(dir, x)));
}
export const data = {};
const validators = {};
for (const [key, name] of Object.entries(sets)) {
  validators[key] = ajv.compile(read("schema/" + name + ".schema.json"));
  data[key] = loadDir("data/" + key);
}
export function validate(d) {
  const ids = new Set();
  for (const key in sets)
    for (const r of d[key]) {
      const valid = validators[key];
      assert(valid(r), r.id + " " + ajv.errorsText(valid.errors));
      assert(!ids.has(r.id), "重复编号 " + r.id);
      ids.add(r.id);
    }
  assertUniqueClaims(d.cases);
  for (const c of d.cases) {
    assert(
      c.created <= c.updated &&
        c.questions.every((q) => !q.resolved || q.answer),
      c.id,
    );
    const es = d.evidence.filter((e) => e.caseId === c.id);
    assert(es.length, "缺少来源 " + c.id);
    const latest = d.events
      .filter((e) => e.caseId === c.id && e.status)
      .sort(compareLatest)[0];
    assert.equal(latest?.status ?? "未发现公开处理", c.status, c.id);
    if (c.level === "E3") assert(independentCount(es) >= 2, c.id);
  }
  // Only cases can have a PIR id, as checked by the schemas above.
  for (const rows of [d.evidence, d.events])
    for (const row of rows) assert(ids.has(row.caseId), "案件不存在 " + row.id);
  validateParents(d.evidence);
}

function validateParents(evidence) {
  const byId = new Map(evidence.map((e) => [e.id, e]));
  const active = new Set();
  const done = new Set();
  for (const root of evidence) {
    if (done.has(root.id)) continue;
    // Resume each record at its next parent, without recursive JS calls.
    const stack = [{ row: root, next: 0 }];
    active.add(root.id);
    while (stack.length) {
      const frame = stack.at(-1);
      const { row } = frame;
      if (frame.next === row.parents.length) {
        active.delete(row.id);
        done.add(row.id);
        stack.pop();
        continue;
      }
      const id = row.parents[frame.next++];
      const parent = byId.get(id);
      // Even a fully checked parent may belong to another case.
      assert(parent?.caseId === row.caseId, `错误引用 ${id}（来自 ${row.id}）`);
      assert(!active.has(id), `循环引用 ${id}（来自 ${row.id}）`);
      if (done.has(id)) continue;
      active.add(id);
      stack.push({ row: parent, next: 0 });
    }
  }
}
validate(data);
