import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import {
  assess,
  batches,
  inspect,
  markdown,
  paperKeys,
} from "./replay-triage.mjs";
import { fields } from "../src/submission.mjs";
import inFlight from "./in-flight-submissions.json" with { type: "json" };
const path = "submissions/test/README.md";
const tree = new Map([[path, { mode: "100644", size: 12 }]]);
const excerpt = `

## 证据摘抄

### 原文 · 文本
来源 https://example.org/paper
定位 v1 表 1
批注 核对两轮的分母
~~~
两轮⟦平均⟧
~~~

`;
const md =
  fields
    .map(
      ([k]) =>
        "## " +
        k +
        "\n" +
        (k === "来源定位" ? "https://example.org v1 p3" : k + "内容"),
    )
    .join("\n") +
  excerpt +
  "## 附录\n";
const p = {
  number: 2,
  headRefOid: "a".repeat(40),
  createdAt: "2026-12-31",
  baseRefName: "main",
  author: { login: "a" },
  comments: [],
  reviews: [],
  body: "",
  changedFiles: 1,
  files: [{ path, changeType: "ADDED" }],
  statusCheckRollup: [
    { name: "build", workflowName: "PR Check", conclusion: "SUCCESS" },
  ],
};
test("空白稿只报根因，旧稿不按新模板退回", () => {
  assert.deepEqual(assess(p, tree, () => "\n").errors, ["正文为空"]);
  assert.equal(
    assess(
      { ...p, number: 999999, createdAt: "2026-12-29" },
      tree,
      () => "旧正文",
    ).state,
    "旧稿待适配",
  );
  assert.equal(assess(p, tree, () => "旧正文").state, "待修复");
  assert.equal(
    inspect(md + " [证据](evidence/a)", path, tree, false).notes.length,
    1,
  );
});
test("批量记录按投稿人、编号和版本关联", () => {
  const c = {
    body: "**第二组** 原有确认不必重做 #2 aaaaaaaa",
    author: { login: "x" },
    url: "test",
  };
  const src = { ...p, number: 3, comments: [c] };
  assert.ok(batches([src, p]).get(2).partial);
  assert.equal(batches([src, { ...p, headRefOid: "b".repeat(40) }]).size, 0);
  assert.equal(batches([src, { ...p, author: { login: "other" } }]).size, 0);
});
test("声明只给候选，Draft 不自动拦截，缺数据和明确保留不进入候选", () => {
  const q = {
    ...p,
    isDraft: true,
    body:
      p.headRefOid +
      " 投稿人已核对正文附件摘抄互动分享，利益关系无，同意公开并授权 MITNC CC BY，已脱敏 GPT-6",
  };
  const route = (x) => assess({ ...q, ...x }, tree, () => md).state;
  assert.equal(route({}), "独立核查候选");
  assert.equal(route({ changedFiles: 2 }), "数据不全");
  assert.equal(route({ body: q.body + " 保留 Draft" }), "待确认核对");
  assert.equal(
    route({ body: q.body.replace(p.headRefOid, "bbbbbbb") }),
    "人工分流",
  );
  assert.equal(route({ statusCheckRollup: [] }), "等待系统");
  assert.equal(route({ files: [{ path: "src/test.js" }] }), "非投稿");
});
test("评论中的代填模板、他人声明或已撤回的授权不可放行", () => {
  const body =
    p.headRefOid +
    " 投稿人已核对正文附件摘抄互动分享，利益关系无，同意公开并授权 MITNC CC BY，已脱敏 GPT-6";
  for (const change of [
    { body: "<!-- " + body + " -->" },
    { body: "> " + body },
    { comments: [{ author: { login: "b" }, body }] },
    { body: body + "撤回授权" },
    { body, reviewDecision: "CHANGES_REQUESTED" },
  ]) {
    assert.notEqual(
      assess({ ...p, ...change }, tree, () => md).state,
      "独立核查候选",
    );
  }
});
test("附件异常、工程混改和孤立附件需要人工判断", () => {
  const attachment = {
    path: "submissions/test/evidence/a",
    changeType: "ADDED",
  };
  const q = { ...p, changedFiles: 2, files: [...p.files, attachment] };
  const t = new Map(tree).set(attachment.path, { size: 0, mode: "100644" });
  assert.equal(assess(q, t, () => md).state, "人工分流");
  assert.equal(
    assess({ ...p, files: [attachment] }, t, () => md).state,
    "人工分流",
  );
  assert.equal(
    assess({ ...q, files: [...p.files, { path: "src/a.js" }] }, t, () => md)
      .state,
    "人工分流",
  );
});
test("历史 Registry 的 PR 构建可识别，当前检查优先", () => {
  const old = [
    { name: "build", workflowName: "Registry", conclusion: "SUCCESS" },
    { name: "deploy", workflowName: "Registry", conclusion: "SKIPPED" },
  ];
  const check = (checks) =>
    assess({ ...p, statusCheckRollup: checks }, tree, () => md).build;
  assert.equal(check(old), "SUCCESS");
  assert.equal(check(old.slice(0, 1)), "UNKNOWN");
  assert.equal(
    check([
      ...old,
      { name: "build", workflowName: "PR Check", conclusion: "FAILURE" },
    ]),
    "FAILURE",
  );
});

const makeSubmission = (source, extra = "") =>
  fields
    .map(([k]) => "## " + k + "\n" + (k === "来源定位" ? source : k + "内容"))
    .join("\n") + extra;

test("摘抄过渡以在途稿件路径为界，旧 PR 增加新稿仍严格检查", () => {
  const [number, [original]] = Object.entries(inFlight.paths).find(
    ([, paths]) => paths.length,
  );
  const old = makeSubmission("https://example.org v1 p3");
  const run = (paths, text, change = {}) =>
    assess(
      {
        ...p,
        number: Number(number),
        files: paths.map((path) => ({ path, changeType: "ADDED" })),
        changedFiles: paths.length,
        ...change,
      },
      new Map(paths.map((path) => [path, { mode: "100644", size: 10 }])),
      () => text,
    );
  // Switching to Ready or updating a head doesn't upgrade an existing manuscript.
  const result = run([original], old, {
    isDraft: false,
    headRefOid: "b".repeat(40),
  });
  assert.equal(result.state, "旧稿待适配");
  assert.deepEqual(result.errors, []);
  assert.match(result.notes[0], /摘抄/);
  assert.equal(run([original], "").state, "待修复");
  assert.equal(run([original], "缺少八段").state, "待修复");
  assert.equal(
    run([original], old + excerpt.replace("⟦平均⟧", "平均")).state,
    "待修复",
  );
  const mixed = run([original, path], old);
  assert.equal(mixed.state, "待修复");
  assert.equal(mixed.errors.length, 1);
  assert.match(mixed.errors[0], /摘抄/);
  assert.equal(run([path], old, { createdAt: "2026-12-28" }).state, "待修复");
  // A previously closed PR needs manual adaptation. New PRs use the strict contract.
  assert.equal(run([path], old, { number: 999999 }).state, "旧稿待适配");
  assert.equal(
    run([original], old, { number: 999999, createdAt: inFlight.capturedAt })
      .state,
    "待修复",
  );
});

test("含摘抄的新版本确认需要明确覆盖摘抄，区分末条确认与补充线索", () => {
  const body =
    p.headRefOid +
    " 投稿人已核对正文附件互动分享，利益关系无，同意公开并授权 MITNC CC BY，已脱敏 GPT-6";
  const route = (body) =>
    assess(
      { ...p, comments: [{ author: p.author, body, url: "reply" }] },
      tree,
      () => md,
    );
  assert.equal(route(body).state, "人工分流");
  assert.equal(route(body).followup, "reply");
  assert.equal(route(body + " 已核对摘抄").state, "独立核查候选");
});

test("已注销账号（author: null）在批量记录与分流评估中不崩溃且不可冒充投稿人", () => {
  const ghostComment = {
    body: "**第一组** 确认 #2 aaaaaaaa",
    author: null,
    url: "https://github.com/stlin256/paper-broadside/pull/3#issuecomment-1",
    createdAt: "2026-12-31T01:00:00Z",
  };
  const src = { ...p, number: 3, comments: [ghostComment] };
  const map = batches([src, p, { ...p, number: 4, author: null }]);
  assert.equal(map.get(2)?.authorReply, false);
  assert.equal(map.has(4), false);

  const validDeclaration =
    p.headRefOid +
    " 投稿人已核对正文附件摘抄互动分享，利益关系无，同意公开并授权 MITNC CC BY，已脱敏 GPT-6";
  // Ghost comment carrying declaration + followup wording must neither throw nor pass as own.
  const withGhostFollowup = assess(
    {
      ...p,
      comments: [
        {
          author: null,
          body: validDeclaration + " 已核对",
          url: "https://github.com/stlin256/paper-broadside/pull/2#issuecomment-2",
          createdAt: "2026-12-31T02:00:00Z",
        },
      ],
    },
    tree,
    () => md,
  );
  assert.equal(withGhostFollowup.followup, undefined);
  assert.notEqual(withGhostFollowup.state, "独立核查候选");

  // Ghost comment carrying a review hint still routes safely without throwing.
  const withGhostHint = assess(
    {
      ...p,
      comments: [
        {
          author: null,
          body: "请操作者补充确认",
          url: "https://github.com/stlin256/paper-broadside/pull/2#issuecomment-3",
          createdAt: "2026-12-31T03:00:00Z",
        },
      ],
    },
    tree,
    () => md,
  );
  assert.equal(
    withGhostHint.hint,
    "https://github.com/stlin256/paper-broadside/pull/2#issuecomment-3",
  );
  assert.equal(withGhostHint.state, "待确认核对");

  // Ghost PR author routes to manual triage safely.
  assert.equal(
    assess({ ...p, author: null }, tree, () => md).state,
    "人工分流",
  );
});

test("batches 大小写不敏感匹配 SHA 且容忍缺失 headRefOid", () => {
  const upperComment = {
    body: "**第一组** 确认 #2 AAAAAAAA #3 BbBbBbBb",
    author: { login: "a" },
    url: "https://github.com/stlin256/paper-broadside/pull/9#issuecomment-1",
  };
  const pr2 = { ...p, number: 2, headRefOid: "a".repeat(40) };
  const pr3 = { ...p, number: 3, headRefOid: "B".repeat(40) };
  const pr4 = { ...p, number: 4, headRefOid: undefined };
  const src = { ...p, number: 9, comments: [upperComment] };
  const found = batches([src, pr2, pr3, pr4]);
  assert.equal(found.get(2)?.authorReply, true);
  assert.equal(found.get(3)?.authorReply, true);
  assert.equal(found.has(4), false);

  const upperBody =
    p.headRefOid.toUpperCase() +
    " 投稿人已核对正文附件摘抄互动分享，利益关系无，同意公开并授权 MITNC CC BY，已脱敏 GPT-6";
  const res = assess({ ...p, body: upperBody }, tree, () => md);
  assert.equal(res.binding, "完整 SHA");
  assert.equal(res.state, "独立核查候选");
});

test("paperKeys 正确解码百分号 DOI、剔除末尾标点并统一 arXiv 变体与 DataCite DOI", () => {
  // Percent-encoded DOIs must decode and never truncate at % into colliding prefixes.
  assert.deepEqual(
    paperKeys("https://doi.org/10.18653/v1%2F2023.emnlp-main.20"),
    ["10.18653/v1/2023.emnlp-main.20"],
  );
  assert.deepEqual(
    paperKeys("https://doi.org/10.18653/v1%2F2024.acl-long.99"),
    ["10.18653/v1/2024.acl-long.99"],
  );
  assert.deepEqual(paperKeys("DOI: 10.18653/v1%2F2023.emnlp-main.20."), [
    "10.18653/v1/2023.emnlp-main.20",
  ]);
  assert.deepEqual(
    paperKeys("https://dl.acm.org/doi/10.18653/v1%2F2023.emnlp-main.20"),
    ["10.18653/v1/2023.emnlp-main.20"],
  );
  assert.deepEqual(
    paperKeys(
      "https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0053834",
    ),
    ["10.1371/journal.pone.0053834"],
  );
  // Malformed percent-encoding in doi.org URL must neither throw nor truncate to 10.18653/v1.
  assert.deepEqual(paperKeys("https://doi.org/10.18653/v1%ZZ"), []);

  // Trailing punctuation, balanced parentheses, and adjacent links.
  for (const sample of [
    "https://doi.org/10.1000/abc.",
    "(https://doi.org/10.1000/abc),",
    "https://doi.org/10.1000/abc;",
    "https://doi.org/10.1000/abc），见表1",
    "[论文](https://doi.org/10.1000/abc).",
    "https://doi.org/10.1000/abc/",
    "10.1000/abc/表1",
    "doi={10.1000/abc}",
  ])
    assert.deepEqual(paperKeys(sample), ["10.1000/abc"], sample);

  // Lookalike schemeless hostnames must not falsely match arxiv.org.
  assert.deepEqual(paperKeys("evil-arxiv.org/abs/2406.01574"), []);
  assert.deepEqual(paperKeys("url={https://arxiv.org/abs/2406.01574}"), [
    "2406.01574",
  ]);

  assert.deepEqual(
    paperKeys("[论文](https://doi.org/10.1016/S0140-6736(20)30183-5)."),
    ["10.1016/s0140-6736(20)30183-5"],
  );
  assert.deepEqual(
    paperKeys("[https://doi.org/10.1000/a](https://arxiv.org/abs/2401.12345)"),
    ["10.1000/a", "2401.12345"],
  );

  // Modern arXiv URLs (/abs, /pdf, /html, export.arxiv.org), prefixes, and DataCite DOIs.
  for (const sample of [
    "https://arxiv.org/abs/2406.01574v6",
    "https://arxiv.org/pdf/2406.01574v6.pdf",
    "https://arxiv.org/html/2406.01574v1",
    "https://arxiv.org/html/2406.01574v1/#S3.T1",
    "https://export.arxiv.org/abs/2406.01574v2",
    "https://export.arxiv.org/html/2406.01574v1",
    "https://www.arxiv.org/pdf/2406.01574.pdf",
    "arxiv.org/html/2406.01574v1",
    "arXiv:2406.01574v3",
    "arXiv：2406.01574",
    "10.48550/arXiv.2406.01574",
    "https://doi.org/10.48550/arXiv.2406.01574v2",
    "https://dx.doi.org/10.48550/ARXIV.2406.01574/",
  ])
    assert.deepEqual(paperKeys(sample), ["2406.01574"], sample);

  // Old-style arXiv IDs across URLs, prefixes, percent-encoding, and DataCite DOIs.
  for (const sample of [
    "https://arxiv.org/abs/hep-th/9901001v2",
    "https://arxiv.org/html/hep-th/9901001",
    "https://export.arxiv.org/pdf/hep-th/9901001v1.pdf",
    "https://arxiv.org/abs/hep-th%2F9901001",
    "export.arxiv.org/abs/hep-th/9901001",
    "arXiv:hep-th/9901001v2",
    "arXiv：hep-th/9901001",
    "10.48550/arXiv.hep-th/9901001",
    "https://doi.org/10.48550/arXiv.hep-th%2F9901001v1",
  ])
    assert.deepEqual(paperKeys(sample), ["hep-th/9901001"], sample);

  assert.deepEqual(paperKeys("https://arxiv.org/abs/math.GT/0309136v2"), [
    "math.gt/0309136",
  ]);
  assert.deepEqual(paperKeys(""), []);
  assert.deepEqual(paperKeys(null), []);
});

test("来源定位提取忽略注释与代码围栏内的伪标题和示例标识符", () => {
  const docWithDecoys =
    "<!--\r\n```md\r\n## 来源定位\r\nhttps://arxiv.org/abs/2401.99999\r\n-->\r\n" +
    "~~~md\r\n## 来源定位\r\nhttps://doi.org/10.18653/v1%2F2024.acl-long.99\r\n~~~\t\r\n" +
    makeSubmission(
      "<!-- https://arxiv.org/abs/2401.88888 -->\r\nhttps://doi.org/10.18653/v1%2F2023.emnlp-main.20 v1 p3",
      "\r\n```md\r\n## 来源定位\r\nhttps://arxiv.org/abs/2401.77777\r\n```\r\n",
    );
  const res = assess(p, tree, () => docWithDecoys);
  assert.deepEqual(res.keys, ["10.18653/v1/2023.emnlp-main.20"]);

  // Legacy submission without ## 来源定位 still ignores commented and fenced decoys.
  const legacyDoc = [
    "<!-- https://arxiv.org/abs/2401.99999 -->",
    "~~~md",
    "## 来源定位",
    "https://arxiv.org/abs/2401.88888",
    "~~~",
    "实际核对论文：https://export.arxiv.org/html/hep-th/9901001v2",
  ].join("\r\n");
  const legacyRes = assess(
    { ...p, createdAt: "2026-12-29" },
    tree,
    () => legacyDoc,
  );
  assert.deepEqual(legacyRes.keys, ["hep-th/9901001"]);
});

test("inspect 忽略 HTML 注释与反引号/波浪线围栏中的示例 evidence 链接，且不被注释内未闭合围栏迷惑", () => {
  const withIgnoredExamples =
    md +
    "\r\n<!-- [注释示例](evidence/comment.png) -->\r\n" +
    "<!--\r\n多行注释 [示例](evidence/multiline.png)\r\n-->\r\n" +
    "```markdown\r\n[反引号示例](evidence/backtick.png)\r\n```\t\r\n" +
    "~~~markdown\r\n[波浪线示例](evidence/tilde.png)\r\n~~~\t\r\n" +
    "````md\r\n```\r\n[嵌套示例](evidence/nested.png)\r\n```\r\n````\r\n";
  assert.deepEqual(inspect(withIgnoredExamples, path, tree, false), {
    errors: [],
    notes: [],
  });

  // Unclosed backtick or tilde fence inside an HTML comment must NOT hide real links after it.
  for (const opener of ["```md", "~~~md"]) {
    const doc =
      md +
      `\r\n<!--\r\n${opener}\r\n[注释内示例](evidence/ignored.png)\r\n-->\r\n` +
      "[真实缺失](evidence/missing.png)\r\n";
    assert.deepEqual(inspect(doc, path, tree, false).notes, [
      "本地附件链接未匹配",
    ]);
  }

  // Unclosed HTML comment inside a fence must NOT hide real links after the fence.
  const commentInFence =
    md +
    "\r\n~~~html\r\n<!-- unclosed\r\n[围栏内示例](evidence/ignored.png)\r\n~~~\t\r\n" +
    "[真实缺失](evidence/missing.png)\r\n";
  assert.deepEqual(inspect(commentInFence, path, tree, false).notes, [
    "本地附件链接未匹配",
  ]);

  // Inline comment followed by backticks on the same line must NOT open a fence.
  const inlineCommentTicks =
    md + "\r\n<!-- note --> ```\r\n[真实缺失](evidence/missing.png)\r\n";
  assert.deepEqual(inspect(inlineCommentTicks, path, tree, false).notes, [
    "本地附件链接未匹配",
  ]);

  // Unclosed <!-- typo earlier in prose must NOT stop a later fenced code block from being stripped.
  const unclosedCommentBeforeFence =
    md +
    "\r\n<!-- typo without closing\r\n```md\r\n[围栏示例](evidence/ignored.png)\r\n```\r\n";
  assert.deepEqual(
    inspect(unclosedCommentBeforeFence, path, tree, false).notes,
    [],
  );
});

test("markdown 转义表格单元格中的竖线、反斜杠竖线和换行", () => {
  const lines = [];
  const orig = console.log;
  console.log = (...args) => lines.push(args.join(" "));
  try {
    markdown([
      {
        number: 42,
        sha: "abcdef1234567890",
        draft: true,
        state: "待修复",
        build: "FAIL|1\n2",
        binding: "短 SHA\r\n|测试",
        errors: ["错误 A | B\r\n第二行", "反斜杠\\|竖线"],
        notes: ["注释\n续行"],
        matches: ["PIR-1|2"],
      },
    ]);
  } finally {
    console.log = orig;
  }
  const output = lines.join("\n");
  const dataRow = output.split("\n").filter((l) => l.startsWith("| [#42]"));
  assert.equal(dataRow.length, 1);
  // Every unescaped pipe divides the 5 columns -> exactly 6 unescaped pipes in a 5-column row.
  const unescapedPipes = dataRow[0].match(/(?<!\\)(?:\\\\)*\|/g);
  assert.equal(unescapedPipes?.length, 6, dataRow[0]);
  assert.match(dataRow[0], /错误 A \\\| B 第二行/);
  assert.match(dataRow[0], /反斜杠\\\\\\\|竖线/);
  assert.match(dataRow[0], /FAIL\\\|1 2/);
  assert.match(dataRow[0], /短 SHA \\\|测试/);
  assert.match(dataRow[0], /PIR-1\\\|2/);
});

test("CLI 入口守卫在直接执行时正常运行 --offline --json", (t) => {
  const dir = mkdtempSync(join(tmpdir(), "replay-triage-cli-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  mkdirSync(join(dir, "outputs", "triage"), { recursive: true });
  mkdirSync(join(dir, "data", "cases"), { recursive: true });
  writeFileSync(join(dir, "outputs", "triage", "open.json"), "[]");
  const script = join(import.meta.dirname, "replay-triage.mjs");
  const res = spawnSync(process.execPath, [script, "--offline", "--json"], {
    cwd: dir,
    encoding: "utf8",
  });
  assert.equal(res.status, 0, res.stderr);
  assert.deepEqual(JSON.parse(res.stdout), []);
});

test("statusCheckRollup 容忍 null/非法项并按最新检查运行而非首个匹配项判定构建状态", () => {
  const q = {
    ...p,
    body:
      p.headRefOid +
      " 投稿人已核对正文附件摘抄互动分享，利益关系无，同意公开并授权 MITNC CC BY，已脱敏 GPT-6",
  };
  const evalRollup = (statusCheckRollup) =>
    assess({ ...q, statusCheckRollup }, tree, () => md);

  // Null / undefined / sparse rollup must not throw.
  for (const empty of [null, undefined]) {
    const res = evalRollup(empty);
    assert.equal(res.build, "UNKNOWN");
    assert.equal(res.state, "等待系统");
  }
  const withGarbage = evalRollup([
    null,
    "invalid",
    { name: "build", workflowName: "PR Check", conclusion: "SUCCESS" },
  ]);
  assert.equal(withGarbage.build, "SUCCESS");
  assert.equal(withGarbage.state, "独立核查候选");

  // Multi-run ordering: newest completed run wins regardless of array order.
  const failOld = {
    name: "build",
    workflowName: "PR Check",
    status: "COMPLETED",
    startedAt: "2026-12-31T01:00:00Z",
    completedAt: "2026-12-31T01:02:00Z",
    conclusion: "FAILURE",
  };
  const passNew = {
    name: "build",
    workflowName: "PR Check",
    status: "COMPLETED",
    startedAt: "2026-12-31T02:00:00Z",
    completedAt: "2026-12-31T02:02:00Z",
    conclusion: "SUCCESS",
  };
  assert.equal(evalRollup([failOld, passNew]).build, "SUCCESS");
  assert.equal(evalRollup([failOld, passNew]).state, "独立核查候选");
  assert.equal(evalRollup([passNew, failOld]).build, "SUCCESS");

  const passOld = { ...failOld, conclusion: "SUCCESS" };
  const failNew = { ...passNew, conclusion: "FAILURE" };
  assert.equal(evalRollup([passOld, failNew]).build, "FAILURE");
  assert.equal(evalRollup([passOld, failNew]).state, "等待系统");
  assert.equal(evalRollup([failNew, passOld]).build, "FAILURE");

  // completedAt-only fixtures (no startedAt) also pick the newest run.
  assert.equal(
    evalRollup([
      {
        name: "build",
        workflowName: "PR Check",
        completedAt: "2026-12-31T01:00:00Z",
        conclusion: "FAILURE",
      },
      {
        name: "build",
        workflowName: "PR Check",
        completedAt: "2026-12-31T02:00:00Z",
        conclusion: "SUCCESS",
      },
    ]).build,
    "SUCCESS",
  );
  // Fractional seconds compare chronologically rather than lexicographically.
  assert.equal(
    evalRollup([
      {
        name: "build",
        workflowName: "PR Check",
        completedAt: "2026-12-31T01:00:00.500Z",
        conclusion: "FAILURE",
      },
      {
        name: "build",
        workflowName: "PR Check",
        completedAt: "2026-12-31T01:00:00Z",
        conclusion: "SUCCESS",
      },
    ]).build,
    "FAILURE",
  );

  // Ties without timestamps break toward the later array entry.
  assert.equal(
    evalRollup([
      { name: "build", workflowName: "PR Check", conclusion: "FAILURE" },
      { name: "build", workflowName: "PR Check", conclusion: "SUCCESS" },
    ]).build,
    "SUCCESS",
  );
  assert.equal(
    evalRollup([
      { name: "build", workflowName: "PR Check", conclusion: "SUCCESS" },
      { name: "build", workflowName: "PR Check", conclusion: "FAILURE" },
    ]).build,
    "FAILURE",
  );

  // Newer IN_PROGRESS run (including overlapping cancel-in-progress and Go zero time) overrides stale SUCCESS.
  const inProgressNewer = {
    name: "build",
    workflowName: "PR Check",
    status: "IN_PROGRESS",
    startedAt: "2026-12-31T02:05:00Z",
    completedAt: "0001-01-01T00:00:00Z",
    conclusion: "",
  };
  assert.equal(evalRollup([passNew, inProgressNewer]).build, "UNKNOWN");
  assert.equal(evalRollup([passNew, inProgressNewer]).state, "等待系统");
  assert.equal(evalRollup([inProgressNewer, passNew]).build, "UNKNOWN");

  const slowOldSuccess = {
    name: "build",
    workflowName: "PR Check",
    status: "COMPLETED",
    startedAt: "2026-12-31T01:00:00Z",
    completedAt: "2026-12-31T01:10:00Z",
    conclusion: "SUCCESS",
  };
  const overlappingInProgress = {
    name: "build",
    workflowName: "PR Check",
    status: "IN_PROGRESS",
    startedAt: "2026-12-31T01:02:00Z",
    completedAt: "",
    conclusion: null,
  };
  assert.equal(
    evalRollup([slowOldSuccess, overlappingInProgress]).build,
    "UNKNOWN",
  );
  assert.equal(
    evalRollup([slowOldSuccess, overlappingInProgress]).state,
    "等待系统",
  );

  // Newer QUEUED run without timestamps overrides older COMPLETED run in either order.
  const queuedNoTime = {
    name: "build",
    workflowName: "PR Check",
    status: "QUEUED",
    startedAt: "",
    completedAt: "",
    conclusion: "",
  };
  assert.equal(evalRollup([passNew, queuedNoTime]).build, "UNKNOWN");
  assert.equal(evalRollup([queuedNoTime, passNew]).build, "UNKNOWN");

  // Older stuck IN_PROGRESS does not override a newer COMPLETED re-run.
  const stuckOld = {
    name: "build",
    workflowName: "PR Check",
    status: "IN_PROGRESS",
    startedAt: "2026-12-31T01:00:00Z",
    completedAt: "",
    conclusion: "",
  };
  assert.equal(evalRollup([stuckOld, passNew]).build, "SUCCESS");
  assert.equal(evalRollup([stuckOld, passNew]).state, "独立核查候选");

  // Multi-run legacy Registry builds also pick the newest run.
  const legacyRollup = [
    {
      name: "build",
      workflowName: "Registry",
      startedAt: "2026-12-31T01:00:00Z",
      completedAt: "2026-12-31T01:01:00Z",
      conclusion: "FAILURE",
    },
    {
      name: "build",
      workflowName: "Registry",
      startedAt: "2026-12-31T02:00:00Z",
      completedAt: "2026-12-31T02:01:00Z",
      conclusion: "SUCCESS",
    },
    { name: "deploy", workflowName: "Registry", conclusion: "SKIPPED" },
  ];
  assert.equal(evalRollup(legacyRollup).build, "SUCCESS");
  assert.equal(evalRollup(legacyRollup).state, "独立核查候选");
});

test("r.followup 仅检查清洗后的最新回复且不拦截完整的 explicit 确认评论", () => {
  const commentUrl =
    "https://github.com/stlin256/paper-broadside/pull/2#issuecomment-10";
  const explicitWithYiHeDui =
    p.headRefOid +
    " 投稿人已核对正文附件摘抄互动分享，利益关系无，同意公开并授权 MITNC CC BY，已脱敏 GPT-6";
  const explicitWithQinZi = explicitWithYiHeDui.replace("已核对", "已亲自核对");

  // Complete explicit confirmation in a comment using "已核对" must match "已亲自核对".
  const viaYiHeDui = assess(
    {
      ...p,
      comments: [
        {
          author: { login: "a" },
          body: explicitWithYiHeDui,
          url: commentUrl,
          createdAt: "2026-12-31T01:00:00Z",
        },
      ],
    },
    tree,
    () => md,
  );
  const viaQinZi = assess(
    {
      ...p,
      comments: [
        {
          author: { login: "a" },
          body: explicitWithQinZi,
          url: commentUrl,
          createdAt: "2026-12-31T01:00:00Z",
        },
      ],
    },
    tree,
    () => md,
  );
  assert.equal(viaYiHeDui.followup, undefined);
  assert.equal(viaYiHeDui.state, "独立核查候选");
  assert.equal(viaQinZi.state, "独立核查候选");

  // Explicit comment that also mentions "核对范围" still routes to 独立核查候选.
  const explicitWithScopeWord = assess(
    {
      ...p,
      comments: [
        {
          author: { login: "a" },
          body: "核对范围：" + explicitWithYiHeDui,
          url: commentUrl,
          createdAt: "2026-12-31T01:00:00Z",
        },
      ],
    },
    tree,
    () => md,
  );
  assert.equal(explicitWithScopeWord.followup, undefined);
  assert.equal(explicitWithScopeWord.state, "独立核查候选");

  // Quoted maintainer text, unchecked checkboxes, and HTML comments in last.body must not trigger r.followup.
  for (const noise of [
    `> 请确认 ${p.headRefOid} 的核对范围\n收到，谢谢`,
    `  > 请确认 ${p.headRefOid} 与核对稿一致\n了解`,
    `- [ ] ${p.headRefOid} 已核对\n已补充说明`,
    `<!-- ${p.headRefOid} 已核对 核对范围 -->\n谢谢提醒`,
  ]) {
    const res = assess(
      {
        ...p,
        body: explicitWithYiHeDui,
        comments: [
          {
            author: { login: "a" },
            body: noise,
            url: commentUrl,
            createdAt: "2026-12-31T01:00:00Z",
          },
        ],
      },
      tree,
      () => md,
    );
    assert.equal(res.followup, undefined, noise);
    assert.equal(res.state, "独立核查候选", noise);
  }

  // Pending PR where author only quotes maintainer's hint stays in 待确认核对.
  const pendingWithQuote = assess(
    {
      ...p,
      body: "待本人核对",
      comments: [
        {
          author: { login: "a" },
          body: `> 请确认 ${p.headRefOid} 的核对范围\n稍后核对`,
          url: commentUrl,
          createdAt: "2026-12-31T01:00:00Z",
        },
      ],
    },
    tree,
    () => md,
  );
  assert.equal(pendingWithQuote.followup, undefined);
  assert.equal(pendingWithQuote.state, "待确认核对");

  // Genuine partial/ambiguous follow-ups still trigger r.followup -> 人工分流 (even if PR body was explicit or pending).
  for (const reply of [
    `${p.headRefOid} 已核对`,
    `${p.headRefOid} 核对范围仅含表 1`,
    `${p.headRefOid} 与核对稿一致`,
  ]) {
    for (const prBody of [explicitWithYiHeDui, "待本人核对"]) {
      const res = assess(
        {
          ...p,
          body: prBody,
          comments: [
            {
              author: { login: "a" },
              body: reply,
              url: commentUrl,
              createdAt: "2026-12-31T02:00:00Z",
            },
          ],
        },
        tree,
        () => md,
      );
      assert.equal(res.followup, commentUrl, `${prBody} / ${reply}`);
      assert.equal(res.state, "人工分流", `${prBody} / ${reply}`);
    }
  }

  // Complete explicit comment still respects pending/withdrawal and maintainer hold flags.
  const heldByMaintainer = assess(
    {
      ...p,
      comments: [
        {
          author: { login: "maintainer" },
          body: "请修订来源页码",
          url: "https://github.com/stlin256/paper-broadside/pull/2#issuecomment-1",
          createdAt: "2026-12-31T00:30:00Z",
        },
        {
          author: { login: "a" },
          body: explicitWithYiHeDui,
          url: commentUrl,
          createdAt: "2026-12-31T01:00:00Z",
        },
      ],
    },
    tree,
    () => md,
  );
  assert.equal(heldByMaintainer.state, "人工分流");

  const withDraftHold = assess(
    {
      ...p,
      body: "保留 Draft",
      comments: [
        {
          author: { login: "a" },
          body: explicitWithYiHeDui,
          url: commentUrl,
          createdAt: "2026-12-31T01:00:00Z",
        },
      ],
    },
    tree,
    () => md,
  );
  assert.equal(withDraftHold.state, "待确认核对");
});

test("replay --offline 在 refs/replay/<n> 缺失时不崩溃并降级为数据不全", (t) => {
  const dir = mkdtempSync(join(tmpdir(), "replay-triage-missing-ref-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const bare = join(dir, "outputs", "triage", "objects.git");
  const work = join(dir, "work");
  mkdirSync(join(dir, "outputs", "triage"), { recursive: true });
  mkdirSync(join(dir, "data", "cases"), { recursive: true });
  mkdirSync(join(work, "submissions", "ok"), { recursive: true });

  const git = (cwd, args) => {
    const out = spawnSync("git", args, {
      cwd,
      encoding: "utf8",
      env: {
        ...process.env,
        GIT_AUTHOR_NAME: "Test",
        GIT_AUTHOR_EMAIL: "test@example.com",
        GIT_COMMITTER_NAME: "Test",
        GIT_COMMITTER_EMAIL: "test@example.com",
      },
    });
    assert.equal(out.status, 0, out.stderr || out.stdout);
    return out.stdout.trim();
  };

  git(dir, ["init", "--bare", "-q", bare]);
  git(work, ["init", "-q"]);
  const submissionMd = makeSubmission(
    "https://arxiv.org/abs/2406.01574 v1 p3",
    excerpt,
  );
  writeFileSync(join(work, "submissions", "ok", "README.md"), submissionMd);
  git(work, ["add", "submissions/ok/README.md"]);
  git(work, ["commit", "-q", "-m", "add submission"]);
  const okSha = git(work, ["rev-parse", "HEAD"]);
  git(work, ["push", "-q", bare, "HEAD:refs/replay/100"]);

  const snapshot = [
    {
      ...p,
      number: 99,
      headRefOid: "b".repeat(40),
      files: [{ path: "submissions/missing/README.md", changeType: "ADDED" }],
    },
    {
      ...p,
      number: 100,
      headRefOid: okSha,
      files: [{ path: "submissions/ok/README.md", changeType: "ADDED" }],
      body:
        okSha +
        " 投稿人已核对正文附件摘抄互动分享，利益关系无，同意公开并授权 MITNC CC BY，已脱敏 GPT-6",
    },
    {
      ...p,
      number: 101,
      headRefOid: "c".repeat(40),
      files: [{ path: "src/helper.mjs", changeType: "MODIFIED" }],
    },
    {
      ...p,
      number: 102,
      headRefOid: null,
      files: [{ path: "submissions/nullsha/README.md", changeType: "ADDED" }],
    },
  ];
  writeFileSync(
    join(dir, "outputs", "triage", "open.json"),
    JSON.stringify(snapshot),
  );

  const script = join(import.meta.dirname, "replay-triage.mjs");
  const res = spawnSync(process.execPath, [script, "--offline", "--json"], {
    cwd: dir,
    encoding: "utf8",
  });
  assert.equal(res.status, 0, res.stderr);
  const rows = JSON.parse(res.stdout);
  const byNum = new Map(rows.map((r) => [r.number, r]));
  assert.equal(byNum.get(99).state, "数据不全");
  assert.equal(byNum.get(100).state, "独立核查候选");
  assert.deepEqual(byNum.get(100).keys, ["2406.01574"]);
  assert.equal(byNum.get(101).state, "非投稿");
  assert.equal(byNum.get(102).state, "数据不全");
});

test("stripCommentsAndFences 不将未闭合 <!-- 与代码围栏内的 --> 配对，同时保留合法注释内未闭合围栏的行为", () => {
  const withDecoyInTree = new Map(tree).set(
    "submissions/test/evidence/decoy.png",
    {
      mode: "100644",
      size: 12,
    },
  );
  const withRealInTree = new Map(tree).set(
    "submissions/test/evidence/real.png",
    {
      mode: "100644",
      size: 12,
    },
  );

  // Unclosed <!-- before fenced code block containing <!-- comment -->: neither FP on decoy nor FN on real link.
  const unclosedBeforeFenceComment =
    md +
    "\r\n<!-- unclosed typo\r\n" +
    "```md\r\n" +
    "<!-- template comment -->\r\n" +
    "[围栏示例](evidence/decoy.png)\r\n" +
    "```\r\n" +
    "[真实链接](evidence/real.png)\r\n";
  assert.deepEqual(
    inspect(unclosedBeforeFenceComment, path, withRealInTree, false).notes,
    [],
  );
  assert.deepEqual(
    inspect(unclosedBeforeFenceComment, path, withDecoyInTree, false).notes,
    ["本地附件链接未匹配"],
  );
  assert.deepEqual(
    inspect(unclosedBeforeFenceComment, path, tree, false).notes,
    ["本地附件链接未匹配"],
  );

  // Bare --> (e.g. ASCII arrow) inside a fence after unclosed <!-- also must not close the prose comment.
  const unclosedBeforeBareArrowFence =
    md +
    "\n<!-- unclosed typo\n" +
    "```python\n" +
    "# a --> b\n" +
    "[围栏示例](evidence/decoy.png)\n" +
    "```\n" +
    "[真实链接](evidence/real.png)\n";
  assert.deepEqual(
    inspect(unclosedBeforeBareArrowFence, path, withRealInTree, false).notes,
    [],
  );
  assert.deepEqual(
    inspect(unclosedBeforeBareArrowFence, path, withDecoyInTree, false).notes,
    ["本地附件链接未匹配"],
  );

  // Unclosed <!-- before two fenced code blocks (first contains <!-- comment -->) keeps both fences stripped.
  const unclosedBeforeTwoFences =
    md +
    "\n<!-- unclosed typo\n" +
    "```md\n" +
    "<!-- comment -->\n" +
    "[围栏1](evidence/decoy1.png)\n" +
    "```\n" +
    "[真实链接](evidence/real.png)\n" +
    "```md\n" +
    "[围栏2](evidence/decoy2.png)\n" +
    "```\n";
  assert.deepEqual(
    inspect(unclosedBeforeTwoFences, path, withRealInTree, false).notes,
    [],
  );
  assert.deepEqual(
    inspect(unclosedBeforeTwoFences, path, withDecoyInTree, false).notes,
    ["本地附件链接未匹配"],
  );

  // Unclosed <!-- before a fence without --> followed by a normal comment after real prose.
  const unclosedBeforeFenceThenLaterComment =
    md +
    "\n<!-- unclosed typo\n" +
    "~~~md\n" +
    "[围栏示例](evidence/decoy.png)\n" +
    "~~~\n" +
    "[真实链接](evidence/real.png)\n" +
    "<!-- normal comment -->\n";
  assert.deepEqual(
    inspect(unclosedBeforeFenceThenLaterComment, path, withRealInTree, false)
      .notes,
    [],
  );
  assert.deepEqual(
    inspect(unclosedBeforeFenceThenLaterComment, path, withDecoyInTree, false)
      .notes,
    ["本地附件链接未匹配"],
  );

  // Legitimately closed multi-line HTML comment containing an unclosed fence AND a later real fence.
  for (const laterFence of [
    "```md\n[后面围栏](evidence/decoy.png)\n```\n",
    "```\n[后面围栏](evidence/decoy.png)\n```\n",
  ]) {
    const commentWithUnclosedFenceAndLaterRealFence =
      md +
      "\n<!--\n" +
      "```md\n" +
      "[注释内示例](evidence/decoy.png)\n" +
      "-->\n" +
      "[真实链接](evidence/real.png)\n" +
      laterFence;
    assert.deepEqual(
      inspect(
        commentWithUnclosedFenceAndLaterRealFence,
        path,
        withRealInTree,
        false,
      ).notes,
      [],
    );
    assert.deepEqual(
      inspect(
        commentWithUnclosedFenceAndLaterRealFence,
        path,
        withDecoyInTree,
        false,
      ).notes,
      ["本地附件链接未匹配"],
    );
  }

  // Legitimately closed HTML comment wrapping a closed fence followed by --> still strips both.
  const commentWrappingClosedFence =
    md +
    "\n<!--\n" +
    "```md\n" +
    "[注释内围栏](evidence/decoy.png)\n" +
    "```\n" +
    "-->\n" +
    "[真实链接](evidence/real.png)\n";
  assert.deepEqual(
    inspect(commentWrappingClosedFence, path, withRealInTree, false).notes,
    [],
  );
  assert.deepEqual(
    inspect(commentWrappingClosedFence, path, withDecoyInTree, false).notes,
    ["本地附件链接未匹配"],
  );

  // Legacy sourceSection fallback (no ## 来源定位) ignores decoy keys inside fence after unclosed <!--.
  const legacyWithUnclosedAndFenceComment = [
    "<!-- unclosed typo",
    "```md",
    "<!-- template -->",
    "https://arxiv.org/abs/2401.99999",
    "```",
    "实际论文：https://arxiv.org/abs/2406.01574v2",
  ].join("\n");
  const legacyRes = assess(
    { ...p, createdAt: "2026-12-29" },
    tree,
    () => legacyWithUnclosedAndFenceComment,
  );
  assert.deepEqual(legacyRes.keys, ["2406.01574"]);
});

test("paperKeys 剔除 Markdown 强调符（* / ~）且保留 DOI 中间字符", () => {
  for (const sample of [
    "**https://arxiv.org/abs/2406.01574**",
    "*https://arxiv.org/abs/2406.01574*",
    "***https://arxiv.org/abs/2406.01574***",
    "~~https://arxiv.org/abs/2406.01574v2~~",
    "~~**https://arxiv.org/abs/2406.01574**~~",
    "**https://arxiv.org/abs/2406.01574.**",
    "**https://arxiv.org/abs/2406.01574**.",
    "(**https://arxiv.org/abs/2406.01574**).",
    "**arxiv.org/abs/2406.01574**",
    "**arXiv:2406.01574v3**",
  ])
    assert.deepEqual(paperKeys(sample), ["2406.01574"], sample);

  for (const sample of [
    "**https://doi.org/10.1000/abc**",
    "*https://doi.org/10.1000/abc*",
    "~~https://doi.org/10.1000/abc~~",
    "**https://doi.org/10.1000/abc.**",
    "**https://doi.org/10.1000/abc**.",
    "(**https://doi.org/10.1000/abc**),",
    "**10.1000/abc**",
    "*10.1000/abc*",
    "~~10.1000/abc~~",
    "(*10.1000/abc*)",
    "**10.1000/abc/**",
    "~~doi.org/10.1000/abc~~",
  ])
    assert.deepEqual(paperKeys(sample), ["10.1000/abc"], sample);

  // Mid-token * and ~ and balanced parens in DOIs are preserved while stripping wrapping emphasis.
  assert.deepEqual(paperKeys("**10.1000/a*b**"), ["10.1000/a*b"]);
  assert.deepEqual(paperKeys("~~https://doi.org/10.1000/a~b~~"), [
    "10.1000/a~b",
  ]);
  assert.deepEqual(
    paperKeys("**https://doi.org/10.1016/S0140-6736(20)30183-5**"),
    ["10.1016/s0140-6736(20)30183-5"],
  );
  assert.deepEqual(
    paperKeys(
      "[**https://doi.org/10.1000/a**](https://arxiv.org/abs/2401.12345)",
    ),
    ["10.1000/a", "2401.12345"],
  );
});
