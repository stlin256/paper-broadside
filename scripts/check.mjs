import Ajv from "ajv";
import formats from "ajv-formats";
import { readFileSync, readdirSync } from "node:fs";
import assert from "node:assert/strict";
import { independentCount } from "../src/cases.mjs";
const read = (p) => JSON.parse(readFileSync(p, "utf8"));
const ajv = formats(new Ajv());
const sets = { cases: "case", evidence: "evidence", events: "event" };
export const data = {};
const validators = {};
for (const [key, name] of Object.entries(sets)) {
  validators[key] = ajv.compile(read("schema/" + name + ".schema.json"));
  data[key] = readdirSync("data/" + key)
    .filter((x) => x.endsWith(".json"))
    .flatMap((x) => read("data/" + key + "/" + x));
}
export function validate(d) {
  const ids = new Set(),
    seen = new Set();
  for (const key in sets)
    for (const r of d[key]) {
      const valid = validators[key];
      assert(valid(r), r.id + " " + ajv.errorsText(valid.errors));
      assert(!ids.has(r.id), "重复编号 " + r.id);
      ids.add(r.id);
    }
  for (const c of d.cases) {
    const key = ((c.doi ?? c.paperUrl) + " " + c.claim)
      .normalize("NFKC")
      .toLowerCase()
      .replace(/\s/g, "");
    assert(!seen.has(key), "重复案件 " + c.id);
    seen.add(key);
    assert(
      c.created <= c.updated &&
        c.questions.every((q) => !q.resolved || q.answer),
      c.id,
    );
    const es = d.evidence.filter((e) => e.caseId === c.id);
    assert(es.length, "缺少来源 " + c.id);
    const latest = d.events
      .filter((e) => e.caseId === c.id && e.status)
      .sort((a, b) => b.date.localeCompare(a.date))[0];
    assert.equal(latest?.status ?? "未发现公开处理", c.status, c.id);
    if (c.level === "E3") assert(independentCount(es) >= 2, c.id);
  }
  const visited = new Set();
  function visit(e, path = new Set()) {
    assert(!path.has(e.id), "循环引用 " + e.id);
    if (visited.has(e.id)) return;
    path.add(e.id);
    for (const id of e.parents) {
      const p = d.evidence.find((x) => x.id === id);
      assert(p && p.caseId === e.caseId, "错误引用 " + id);
      visit(p, path);
    }
    path.delete(e.id);
    visited.add(e.id);
  }
  for (const e of [...d.evidence, ...d.events]) {
    assert(
      d.cases.some((c) => c.id === e.caseId),
      "案件不存在 " + e.id,
    );
    if (e.parents) visit(e);
  }
}
validate(data);
