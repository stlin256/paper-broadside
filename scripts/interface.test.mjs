import { existsSync } from "node:fs";
import { visualAssets } from "../src/checkMotion.mjs";
import { posts } from "../src/posts.mjs";
import { kinds, jobKind, jobPath } from "../src/jobs.mjs";
import {
  associate,
  blankTrace,
  parseTrace,
  issue,
  maxSteps,
  sourceFor,
  isSource,
  forAgent,
  shareCode,
  readCode,
  handoff,
  traceText,
} from "../src/trace.mjs";
import test from "node:test";
import assert from "node:assert/strict";
import { data } from "./check.mjs";
import { buildCases, paperLinks } from "../src/cases.mjs";
import { explain } from "../src/explain.mjs";
import { brief } from "../src/briefs.mjs";
import {
  matches,
  identifiers,
  indexText,
  queryFor,
  evidenceTarget,
} from "../src/find.mjs";
import { lessons, outcome } from "../src/labStories.mjs";
import { editions, sum, recomputed, second } from "../src/revisions.mjs";
import { formulas } from "../src/demo.mjs";

const records = buildCases(data, explain);
const lookup = records.map((c) => ({
  c,
  ids: identifiers(c),
  text: indexText([c, brief(c)]),
}));
function search(q) {
  const query = queryFor(q);
  return lookup.filter((x) => matches(query, x.ids, x.text));
}

test("case and evidence numbers resolve to a single record, including pasted reader URLs", () => {
  for (const { c, ids } of lookup) {
    assert.deepEqual(
      search(c.id).map((x) => x.c.id),
      [c.id],
    );
    for (const e of c.evidence) {
      const link =
        "https://stlin256.github.io/paper-broadside/cases/" +
        c.id +
        "/?v=0#reader-" +
        e.id;
      for (const input of [e.id, link]) {
        assert.deepEqual(
          search(input).map((x) => x.c.id),
          [c.id],
        );
        assert.equal(evidenceTarget(queryFor(input), ids), e.id);
      }
    }
    assert.equal(
      evidenceTarget(
        queryFor("https://example.org/cases/" + c.id + "/#EVID-999999"),
        ids,
      ),
      "",
    );
  }
});

test("DOI, arXiv, multiple keywords and original titles still work after editing", () => {
  for (const { c, ids, text } of lookup) {
    if (c.doi) {
      assert(matches(queryFor("https://doi.org/" + c.doi), ids, text), c.doi);
      for (const { href } of paperLinks(c))
        assert(matches(queryFor(href), ids, text), href);
    }
    if (c.paperUrl)
      assert(matches(queryFor(c.paperUrl), ids, text), c.paperUrl);
    assert(matches(queryFor(c.title), ids, text), c.id);
  }
  for (const input of [
    "2310.11513",
    "arXiv:2310.11513v1",
    "https://arxiv.org/pdf/2310.11513v2.pdf#page=2",
    "doi:10.48550/arXiv.2310.11513",
  ]) {
    assert(
      search(input).some(({ c }) => c.id === "PIR-2026-000079"),
      input,
    );
  }
  assert(search("word2vec 高频词").some(({ c }) => c.id === "PIR-2026-000158"));
  assert(!search("EVID-00000").length);
});
test("the short lead is tied to the cited evidence and preserves the published record", () => {
  for (const { c } of lookup) {
    const before = JSON.stringify(c);
    const lead = brief(c);
    if (!lead) continue;
    assert(
      c.evidence.some((e) => e.id === c.explanation.sources[0].id),
      c.id,
    );
    assert(lead.title.includes(" · ") && lead.excerpt.trim().length, c.id);
    assert.equal(
      brief({ ...c, explanation: { ...c.explanation, sources: [] } }),
      undefined,
    );
    assert.equal(before, JSON.stringify(c));
  }
});
test("version comparisons use the cited event and official paper links", () => {
  for (const [id, v] of Object.entries(editions)) {
    const c = records.find((x) => x.events.some((e) => e.id === id));
    assert(
      c?.evidence.some((e) => e.id === v.evidence),
      id,
    );
    assert.notEqual(v.url1, v.url2);
    assert.notEqual(v.before, v.after);
  }
  assert.equal(sum, 1284);
  assert.equal(recomputed, 321);
  assert.equal(recomputed, second);
  assert.deepEqual(
    outcome("starvla", 1).map((pair) => pair[1]),
    ["48.3%", "32.1%"],
  );
});
test("each carousel choice leads to the same calculation as the detailed check", () => {
  for (const l of lessons.filter((l) => l.id !== "starvla")) {
    assert(
      records.some((c) => c.explanation.demo === l.id),
      l.id,
    );
    for (const [value] of l.choices) {
      assert.equal(outcome(l.id, value).length, 2);
      const [, display] = outcome(l.id, value)[1];
      const result = formulas[l.id](value)[1].split(" · ")[1];
      if (l.id === "order") assert.equal(parseInt(display), parseInt(result));
      else if (l.id === "position" && result === "未通过")
        assert.equal(display, "不算在左边");
      else assert.equal(display, result);
    }
  }
});

test("illustrations and stills are available before the animation player loads", () => {
  const artwork = (name) =>
    assert(existsSync("public/" + name + ".webp"), name);
  for (const name of [
    "mark",
    "journal",
    "desk480",
    "desk850",
    "desk1200",
    "accent",
    "plane",
    "reading",
  ])
    artwork("coast/" + name);
  for (const { id } of lessons) {
    if (id === "order") continue;
    artwork("checks/" + id + "-cover");
    for (const asset of visualAssets[id]) artwork("checks/" + asset);
  }
});

test("each blog guide points to evidence for the same paper", () => {
  assert.equal(new Set(posts.map((x) => x.slug)).size, posts.length);
  for (const post of posts) {
    const record = records.find((c) => c.id === post.caseId);
    assert(record && post.evidence.length, post.slug);
    assert(existsSync("public/" + post.art + ".webp"), post.art);
    for (const id of post.evidence)
      assert(
        record.evidence.some((e) => e.id === id),
        id,
      );
  }
});

test("open tasks keep their question number after earlier answers are published", () => {
  for (const record of records) {
    assert(kinds.includes(jobKind(record)), record.id);
    for (const q of record.open) {
      const params = new URL(jobPath(record, q.text), "https://example.org")
        .searchParams;
      assert.equal(params.get("case"), record.id);
      assert.equal(
        record.questions[Number(params.get("task")) - 1].text,
        q.text,
      );
    }
  }
  const item = {
    id: "PIR-2026-000001",
    questions: [{ text: "甲", resolved: true }, { text: "乙" }],
  };
  assert(jobPath(item, "乙").endsWith("&task=2"));
});

function completeTrace() {
  return {
    ...blankTrace(),
    caseId: "PIR-2026-000137",
    paper: "StarVLA",
    question: "平均值相同吗？",
    where: "第 1 版，表 3",
    source: "https://arxiv.org/pdf/2604.05014v1#page=12",
    claim: "表 3 的均值是 48.3%。",
    steps: [
      { method: "人工核对", action: "对照四个数。", result: "各项相同。" },
      {
        method: "脚本复算",
        action: "取算术平均。",
        result: "π₀-FAST 的均值为 32.1%。",
      },
    ],
    boundary: "没有重跑实验。",
  };
}

test("workbench checks each field, accepts public paper identifiers and keeps incomplete drafts", () => {
  const blank = blankTrace(),
    record = completeTrace();
  assert.deepEqual(parseTrace(JSON.stringify(blank)), blank);
  assert.equal(issue(blank, 0).key, "paper");
  assert.equal(issue({ ...record, source: "file:///local" }, 0).key, "source");
  assert.equal(
    issue({ ...record, steps: [...record.steps, ...blank.steps] }, 1).key,
    "action2",
  );
  assert.equal(issue({ ...record, boundary: "  " }, 1).key, "boundary");
  assert.equal(issue(record, 0), null);
  assert.equal(issue(record, 1), null);
  assert.equal(
    sourceFor("doi: 10.1371/journal.pone.0011241"),
    "https://doi.org/10.1371/journal.pone.0011241",
  );
  assert.equal(
    sourceFor("arXiv:2604.05014v2"),
    "https://arxiv.org/abs/2604.05014v2",
  );
  for (const s of [
    "",
    "https://",
    "http://example.org",
    "https://name@example.org/",
    "a title",
    "file:///draft",
    "https://example.org/a b",
  ]) {
    assert(!isSource(s), s);
    assert.equal(sourceFor(s), "");
  }
});

test("shared records round-trip Unicode and discard foreign fields and mismatched associations", () => {
  const t = completeTrace(),
    catalog = { [t.caseId]: { paper: t.paper } };
  const code = shareCode(t);
  assert.match(code, /^[\w-]+$/);
  assert.deepEqual(readCode(code), t);
  assert.deepEqual(associate(readCode(code), catalog), t);
  assert.equal(associate({ ...t, paper: "另一篇论文" }, catalog).caseId, "");
  assert.deepEqual(
    parseTrace(
      JSON.stringify({
        ...t,
        extra: "outside",
        steps: t.steps.map((x) => ({ ...x, extra: "ignore" })),
      }),
    ),
    t,
  );
  for (const text of [
    "{",
    "null",
    "[]",
    ...[
      { version: 2 },
      { caseId: "../article" },
      { steps: [] },
      { steps: [{ ...t.steps[0], method: "?" }] },
      { where: 14 },
      { paper: "a".repeat(1001) },
      { steps: Array(maxSteps + 1).fill(t.steps[0]) },
    ].map((bad) => JSON.stringify({ ...t, ...bad })),
  ])
    assert.throws(() => parseTrace(text));
  for (const code of ["", "?", "x".repeat(6201), "bad"])
    assert.throws(() => readCode(code));
  const long = {
    ...t,
    steps: t.steps.map((s) => ({ ...s, action: "文".repeat(1500) })),
  };
  assert.throws(() => shareCode(long), /JSON/);
  assert.deepEqual(parseTrace(JSON.stringify(long)), long);
});

test("instructions share only the question and source. Handoff preserves details for manual review", () => {
  const t = completeTrace(),
    text = forAgent(t),
    { ref, body } = handoff(t);
  for (const field of [t.paper, t.question, t.source, t.where])
    assert(text.includes(field));
  for (const field of [
    t.steps[0].action,
    t.steps[1].result,
    t.claim,
    t.boundary,
  ])
    assert(!text.includes(field));
  assert.equal(ref, t.caseId);
  assert.equal(body.调查记录, traceText(t));
  assert.equal(body.核对结果, t.steps[1].result);
  assert.equal(body.一分钟读懂, undefined);
  const long = handoff({
    ...t,
    caseId: "",
    question: "文字".repeat(30),
    boundary: "说明\n## 其他内容",
  });
  assert.equal(long.ref, t.source);
  assert.equal(long.body.一句话标题, "");
  assert(long.body.调查记录.includes("文字".repeat(30)));
  assert(!long.body.调查记录.includes("\n## "));
});
