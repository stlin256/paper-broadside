import test from "node:test";
import assert from "node:assert/strict";
import {
  COMMENT_MARKER,
  checkQuota,
  checkSelfConfirmation,
  countAuthorSubmissionPrs,
  decideLabels,
  evaluateSubmissionPr,
  extractPaperIdentifiers,
  findDuplicates,
  findExistingBotComment,
  inspectSubmissionMarkdown,
  isInFlightSubmissionPath,
  loadConfig,
  matchShaPrefix,
  renderTriageComment,
  runForPr,
} from "./pr-triage.mjs";

const LEGACY_EIGHT_SECTION = `# 新主张 · 示例论文

## 一句话标题
示例基准脚本在过滤空值时漏掉了一半样本。

## 一分钟读懂
这个评测脚本原本想统计模型在 100 道题上的准确率，但在代码第 42 行直接跳过了空输出，导致分母从 100 缩成 50，实测得分虚高了一倍。

## 原说法
论文表 1 声称在全量 100 道公开题上平均准确率达到 80%。

## 动手核对
打开官方仓库评测脚本第 42 行，把 50 条空回答输入进去再算平均分。

## 核对结果
实测脚本只对非空的 50 条求平均，得出 80%，按全量 100 条复算实际为 40%。

## 证据边界
仅验证公开评测脚本默认分支；作者论文实验可能使用了未公开的内部清理版本。

## 来源定位
https://arxiv.org/abs/2501.12345v1 表 1 第 4 页；https://github.com/example/repo/blob/abc1234/eval.py#L42

## 调查记录
复算脚本见附件，采用最小样例验证。
`;

const VALID_EXCERPTS_BLOCK = `
## 证据摘抄

### 差异 · 代码
来源 https://github.com/example/repo/blob/abc1234/eval.py#L42
定位 提交 abc1234 eval.py 第 42 行
批注 这里直接跳过空输出，缩小了平均分母。
~~~
scores = [s for s in raw if ⟦s is not None⟧]
~~~
`;

const VALID_SUBMISSION = LEGACY_EIGHT_SECTION + VALID_EXCERPTS_BLOCK;

const BAD_EXCERPTS_SUBMISSION =
  LEGACY_EIGHT_SECTION +
  `
## 证据摘抄

### 差异 · 代码
没有来源的一行文字
`;

function mockResponse(status, body, isText = false) {
  return {
    ok: status >= 200 && status < 300,
    status,
    async json() {
      return body;
    },
    async text() {
      return isText ? String(body) : JSON.stringify(body);
    },
  };
}

test("空正文、在途缺摘抄、新稿缺摘抄、坏摘抄与完整含摘抄稿件校验区分清晰", () => {
  const emptyRes = inspectSubmissionMarkdown("\n", "submissions/demo/README.md");
  assert.equal(emptyRes.ok, false);
  assert.equal(emptyRes.empty, true);
  assert.match(emptyRes.errors[0], /正文为空/);

  // 1) 新稿（inTransit=false）缺摘抄 => 必须报错
  const newMissingExcerpt = inspectSubmissionMarkdown(
    LEGACY_EIGHT_SECTION,
    "submissions/demo/README.md",
    { inTransit: false },
  );
  assert.equal(newMissingExcerpt.ok, false);
  assert.match(newMissingExcerpt.errors.join(" "), /至少需要一条证据摘抄/);

  // 2) 在途旧稿（inTransit=true）缺摘抄 => 放行并附提示
  const inFlightMissingExcerpt = inspectSubmissionMarkdown(
    LEGACY_EIGHT_SECTION,
    "submissions/terminal-bench-pytest-skip/README.md",
    { inTransit: true },
  );
  assert.equal(inFlightMissingExcerpt.ok, true);
  assert.equal(inFlightMissingExcerpt.hasExcerpts, false);
  assert.match(inFlightMissingExcerpt.warnings.join(" "), /在途旧稿/);

  // 3) 坏摘抄（缺来源）：无论新稿还是在途旧稿都必须报错
  const badNew = inspectSubmissionMarkdown(BAD_EXCERPTS_SUBMISSION, "submissions/demo/README.md", {
    inTransit: false,
  });
  const badInFlight = inspectSubmissionMarkdown(
    BAD_EXCERPTS_SUBMISSION,
    "submissions/terminal-bench-pytest-skip/README.md",
    { inTransit: true },
  );
  assert.equal(badNew.ok, false);
  assert.equal(badInFlight.ok, false);
  assert.match(badNew.errors.join(" "), /摘抄缺少「来源」/);
  assert.match(badInFlight.errors.join(" "), /摘抄缺少「来源」/);

  // 4) 合法含摘抄稿件 => 新旧模式均通过
  const okRes = inspectSubmissionMarkdown(VALID_SUBMISSION, "submissions/demo/README.md", {
    inTransit: false,
  });
  assert.equal(okRes.ok, true);
  assert.equal(okRes.hasExcerpts, true);
  assert.equal(okRes.excerptCount, 1);
  assert.equal(okRes.errors.length, 0);
});

test("按冻结快照区分在途 PR 与新 PR，且确认声明区分仅确认正文 vs 明确覆盖摘抄", () => {
  const config = loadConfig();
  const sha = "abcd123" + "0".repeat(33);

  // 快照判定：#598 原冻结路径为在途，同 PR 新增非冻结路径不豁免，新 PR #9999 不豁免
  assert.equal(
    isInFlightSubmissionPath({
      prNumber: 598,
      filePath: "submissions/terminal-bench-pytest-skip/README.md",
    }),
    true,
  );
  assert.equal(
    isInFlightSubmissionPath({
      prNumber: 598,
      filePath: "submissions/another-new-file/README.md",
    }),
    false,
  );
  assert.equal(
    isInFlightSubmissionPath({
      prNumber: 9999,
      prCreatedAt: "2027-01-02T01:00:00Z",
      filePath: "submissions/brand-new/README.md",
    }),
    false,
  );

  // 1) 在途旧稿（#598 原路径，无摘抄）+ 已确认正文和 SHA => 保持 ok，不重新催告
  const inFlightOldConfirmed = evaluateSubmissionPr({
    prNumber: 598,
    prTitle: "[新主张] Terminal-Bench 示例",
    prAuthor: "alice",
    authorAssociation: "NONE",
    headSha: sha,
    isDraft: false,
    prBody: `本人已亲自核对 ${sha} 的正文与附件并同意公开。`,
    authorComments: [],
    changedFiles: ["submissions/terminal-bench-pytest-skip/README.md"],
    submissionContents: new Map([
      ["submissions/terminal-bench-pytest-skip/README.md", LEGACY_EIGHT_SECTION],
    ]),
    openCountByAuthor: 1,
    registeredCases: [],
    openPrSummaries: [],
    config,
  });
  assert.equal(inFlightOldConfirmed.formatStatus, "ok");
  assert.equal(inFlightOldConfirmed.hasExcerpts, false);
  assert.equal(inFlightOldConfirmed.confirmation.status, "ok");
  assert.ok(!decideLabels(inFlightOldConfirmed, config).add.includes(config.labels.needsConfirm));

  // 2) 含证据摘抄的新稿：确认句只写正文和 SHA 未提摘抄 => 返回 partial（⚠️ 且挂 triage:needs-confirm）
  const partialConfirm = evaluateSubmissionPr({
    prNumber: 9999,
    prTitle: "[新主张] 含摘抄新稿",
    prAuthor: "alice",
    prCreatedAt: "2027-01-02T02:00:00Z",
    authorAssociation: "NONE",
    headSha: sha,
    isDraft: false,
    prBody: `本人已亲自核对 ${sha} 的正文与附件并同意公开。`,
    authorComments: [],
    changedFiles: ["submissions/new-case/README.md"],
    submissionContents: new Map([["submissions/new-case/README.md", VALID_SUBMISSION]]),
    openCountByAuthor: 1,
    registeredCases: [],
    openPrSummaries: [],
    config,
  });
  assert.equal(partialConfirm.formatStatus, "ok");
  assert.equal(partialConfirm.hasExcerpts, true);
  assert.equal(partialConfirm.confirmation.status, "partial");
  assert.ok(decideLabels(partialConfirm, config).add.includes(config.labels.needsConfirm));
  assert.match(renderTriageComment(partialConfirm), /未明确覆盖「证据摘抄」/);

  // 3) 含证据摘抄的新稿：确认句明确覆盖正文与证据摘抄 => 返回 ok（✅）
  const fullConfirm = evaluateSubmissionPr({
    prNumber: 9999,
    prTitle: "[新主张] 含摘抄新稿",
    prAuthor: "alice",
    prCreatedAt: "2027-01-02T02:00:00Z",
    authorAssociation: "NONE",
    headSha: sha,
    isDraft: false,
    prBody: `本人已亲自核对 ${sha} 的正文、附件和证据摘抄并同意公开。`,
    authorComments: [],
    changedFiles: ["submissions/new-case/README.md"],
    submissionContents: new Map([["submissions/new-case/README.md", VALID_SUBMISSION]]),
    openCountByAuthor: 1,
    registeredCases: [],
    openPrSummaries: [],
    config,
  });
  assert.equal(fullConfirm.confirmation.status, "ok");
  assert.equal(fullConfirm.confirmation.excerptsCovered, true);
  assert.ok(decideLabels(fullConfirm, config).remove.includes(config.labels.needsConfirm));
  assert.match(renderTriageComment(fullConfirm), /已覆盖正文与证据摘抄/);
});

test("本人确认声明拦截旧确认拼串、撤回暂停、同消息新旧混写与长 SHA 第 8 位不符，并保留逐稿清单与沿用正例", () => {
  const headSha = "abcd123" + "0".repeat(33);

  const crossVersion = checkSelfConfirmation({
    headSha,
    prAuthor: "alice",
    prBody: "本人已亲自核对 6666666 并同意公开。",
    authorComments: ["更新到 abcd123 尚未核对"],
  });
  assert.equal(crossVersion.status, "pending");

  const withdrawnWithSha = checkSelfConfirmation({
    headSha,
    prAuthor: "alice",
    prBody: `本人已亲自核对 ${headSha} 并同意公开。`,
    authorComments: [`撤回对 ${headSha} 的公开授权，暂缓合并。`],
  });
  assert.equal(withdrawnWithSha.status, "pending");

  const withdrawnNoSha = checkSelfConfirmation({
    headSha,
    prAuthor: "alice",
    prBody: `本人已亲自核对 ${headSha} 并同意公开。`,
    authorComments: ["刚发现图注有误，先撤回公开授权并暂停合并。"],
  });
  assert.equal(withdrawnNoSha.status, "pending");

  const sameMsgInProgress = checkSelfConfirmation({
    headSha,
    prAuthor: "alice",
    prBody: "本人已亲自核对旧版 6666666 并同意公开；新版 abcd123 仍在核对中。",
    authorComments: [],
  });
  assert.equal(sameMsgInProgress.status, "pending");

  const ambiguousMixed = checkSelfConfirmation({
    headSha,
    prAuthor: "alice",
    prBody: "本人已亲自核对旧版 6666666 并同意公开，刚才又顺手推了 abcd1230。",
    authorComments: [],
  });
  assert.equal(ambiguousMixed.status, "pending");

  const wrongPrInBatch = checkSelfConfirmation({
    headSha,
    prAuthor: "alice",
    prNumber: 503,
    prBody: "",
    authorComments: [
      "本人已亲自核对以下 2 份稿件清单并同意公开：\n- #501 1111111\n- #502 abcd123000",
    ],
  });
  assert.equal(wrongPrInBatch.status, "pending");

  assert.equal(matchShaPrefix(headSha, "abcd123f"), false);
  assert.equal(matchShaPrefix(headSha, "abcd1230"), true);
  const wrong8th = checkSelfConfirmation({
    headSha,
    prAuthor: "alice",
    prBody: "本人已亲自核对 abcd123f 并同意公开。",
    authorComments: [],
  });
  assert.equal(wrong8th.status, "stale");

  const exactFull = checkSelfConfirmation({
    headSha,
    prAuthor: "alice",
    prBody: "> 本人已亲自核对模板引用行不应算作确认",
    authorComments: [`操作者本人已亲自核对当前提交 \`${headSha}\` 的正文和全部附件，同意公开。`],
  });
  assert.equal(exactFull.status, "ok");

  const batchOk = checkSelfConfirmation({
    headSha,
    prAuthor: "alice",
    prNumber: 503,
    prBody: "",
    authorComments: [
      "本人已亲自核对以下 2 份稿件清单并同意公开：\n- #501 1111111\n- #503 abcd123000",
    ],
  });
  assert.equal(batchOk.status, "ok");

  const carryOver = checkSelfConfirmation({
    headSha,
    prAuthor: "alice",
    prBody: "本人已亲自核对 6666666 并同意公开。",
    authorComments: ["对照 6666666 仅修标点无实质变化，沿用原有确认覆盖当前提交 abcd1230。"],
  });
  assert.equal(carryOver.status, "ok");

  const confirmedLater = checkSelfConfirmation({
    headSha,
    prAuthor: "alice",
    prBody: "",
    authorComments: [
      "更新到 abcd1230 尚未核对",
      "操作者本人已亲自核对当前提交 abcd1230 的正文与全部附件并同意公开。",
    ],
  });
  assert.equal(confirmedLater.status, "ok");
});

test("单人并发配额支持普通上限、白名单放宽、维护者豁免与工程 PR 混合剔除", () => {
  const config = {
    defaultMaxOpen: 5,
    allowlistMaxOpen: 10,
    allowlist: ["prolificuser"],
    labels: loadConfig().labels,
  };

  assert.equal(checkQuota({ author: "newbie", authorAssociation: "NONE", openCountByAuthor: 5, config }).exceeded, false);
  assert.equal(checkQuota({ author: "newbie", authorAssociation: "NONE", openCountByAuthor: 6, config }).exceeded, true);
  assert.equal(checkQuota({ author: "ProlificUser", authorAssociation: "CONTRIBUTOR", openCountByAuthor: 10, config }).exceeded, false);
  assert.equal(checkQuota({ author: "ProlificUser", authorAssociation: "CONTRIBUTOR", openCountByAuthor: 11, config }).exceeded, true);
  assert.equal(checkQuota({ author: "maintainer", authorAssociation: "COLLABORATOR", openCountByAuthor: 30, config }).exceeded, false);

  const mixedAtLimit = [
    { number: 1, changedFiles: ["submissions/a/README.md"] },
    { number: 2, changedFiles: ["submissions/b/README.md"] },
    { number: 3, changedFiles: ["submissions/c/README.md"] },
    { number: 4, changedFiles: ["submissions/d/README.md"] },
    { number: 5, changedFiles: ["src/style.css", "scripts/verify.mjs"] },
    { number: 6, changedFiles: ["submissions/e/README.md"] },
  ];
  assert.equal(countAuthorSubmissionPrs(mixedAtLimit), 5);
  assert.equal(checkQuota({ author: "normaluser", authorAssociation: "NONE", openCountByAuthor: 5, config }).exceeded, false);

  const mixedOverLimit = [...mixedAtLimit, { number: 7, changedFiles: ["submissions/f/README.md"] }];
  assert.equal(countAuthorSubmissionPrs(mixedOverLimit), 6);
  assert.equal(checkQuota({ author: "normaluser", authorAssociation: "NONE", openCountByAuthor: 6, config }).exceeded, true);
});

test("多目录混合与仅附件投稿按目录合并检查：缺件/空正文报错，任一目录 503 无法读取则保留待修状态", async () => {
  const headSha = "1234567abcdef0000000";

  function makeMockFetch({ prFiles, contentsByPath }) {
    return async (url) => {
      const u = String(url);
      if (u.endsWith("/pulls/610")) {
        return mockResponse(200, {
          number: 610,
          title: "[新主张] 多目录模拟测试",
          created_at: "2027-01-02T01:00:00Z",
          draft: false,
          body: `本人已亲自核对 ${headSha} 的正文、附件和证据摘抄并同意公开。`,
          author_association: "NONE",
          user: { login: "alice" },
          head: { sha: headSha, repo: { full_name: "alice/paper-broadside" } },
          labels: [{ name: "triage:needs-fix" }],
        });
      }
      if (u.includes("/pulls/610/files")) return mockResponse(200, prFiles);
      if (u.includes("/issues/610/comments")) return mockResponse(200, []);
      if (u.includes("/pulls?state=open")) return mockResponse(200, []);
      if (u.includes("/contents/")) {
        const rawPath = decodeURIComponent(u.split("/contents/")[1].split("?")[0]);
        const entry = contentsByPath[rawPath];
        if (!entry) return mockResponse(404, { message: "Not Found" });
        if (entry.status !== 200) return mockResponse(entry.status, { message: "Error" });
        return mockResponse(200, entry.body, true);
      }
      return mockResponse(404, { message: "Unhandled " + u });
    };
  }

  const case1 = await runForPr({
    repo: "stlin256/paper-broadside",
    prNumber: 610,
    token: "test",
    dryRun: true,
    quiet: true,
    fetchImpl: makeMockFetch({
      prFiles: [
        { filename: "submissions/dir-a/README.md", status: "added", changes: 30 },
        { filename: "submissions/dir-b/evidence/output.csv", status: "added", changes: 5 },
      ],
      contentsByPath: {
        "submissions/dir-a/README.md": { status: 200, body: VALID_SUBMISSION },
      },
    }),
  });
  assert.equal(case1.result.formatStatus, "error");
  assert.ok(case1.labelPlan.add.includes("triage:needs-fix"));
  assert.ok(!case1.labelPlan.remove.includes("triage:needs-fix"));

  const case2 = await runForPr({
    repo: "stlin256/paper-broadside",
    prNumber: 610,
    token: "test",
    dryRun: true,
    quiet: true,
    fetchImpl: makeMockFetch({
      prFiles: [
        { filename: "submissions/dir-a/README.md", status: "added", changes: 30 },
        { filename: "submissions/dir-b/evidence/output.csv", status: "added", changes: 5 },
      ],
      contentsByPath: {
        "submissions/dir-a/README.md": { status: 200, body: VALID_SUBMISSION },
        "submissions/dir-b/README.md": { status: 200, body: "\n" },
      },
    }),
  });
  assert.equal(case2.result.formatStatus, "error");
  assert.equal(case2.result.hasEmptyMain, true);
  assert.ok(case2.labelPlan.add.includes("triage:needs-fix"));

  const case3 = await runForPr({
    repo: "stlin256/paper-broadside",
    prNumber: 610,
    token: "test",
    dryRun: true,
    quiet: true,
    fetchImpl: makeMockFetch({
      prFiles: [
        { filename: "submissions/dir-a/evidence/a.csv", status: "modified", changes: 2 },
        { filename: "submissions/dir-b/evidence/b.csv", status: "modified", changes: 2 },
      ],
      contentsByPath: {
        "submissions/dir-a/README.md": { status: 200, body: VALID_SUBMISSION },
        "submissions/dir-b/README.md": { status: 503, body: "" },
      },
    }),
  });
  assert.equal(case3.result.formatStatus, "unchecked");
  assert.ok(!case3.labelPlan.add.includes("triage:needs-fix"));
  assert.ok(!case3.labelPlan.remove.includes("triage:needs-fix"));

  const case4 = await runForPr({
    repo: "stlin256/paper-broadside",
    prNumber: 610,
    token: "test",
    dryRun: true,
    quiet: true,
    fetchImpl: makeMockFetch({
      prFiles: [
        { filename: "submissions/dir-a/evidence/a.csv", status: "modified", changes: 2 },
        { filename: "submissions/dir-b/evidence/b.csv", status: "modified", changes: 2 },
      ],
      contentsByPath: {
        "submissions/dir-a/README.md": { status: 200, body: VALID_SUBMISSION },
        "submissions/dir-b/README.md": { status: 200, body: VALID_SUBMISSION },
      },
    }),
  });
  assert.equal(case4.result.formatStatus, "ok");
  assert.equal(case4.result.mainFiles.length, 2);
  assert.ok(case4.labelPlan.remove.includes("triage:needs-fix"));
});

test("专属标签不误删维护者手动 question 标签，且只更新实际发卡账号 github-actions[bot] 的评论", () => {
  const config = loadConfig();
  assert.notEqual(config.labels.needsConfirm, "question");

  const okSub = evaluateSubmissionPr({
    prNumber: 9001,
    prTitle: "[新主张] 正常稿件",
    prAuthor: "alice",
    prCreatedAt: "2027-01-02T01:00:00Z",
    authorAssociation: "NONE",
    headSha: "abcdef1234567890",
    isDraft: false,
    prBody: "本人已亲自核对 abcdef1234567890 的正文、附件和证据摘抄并同意公开。",
    authorComments: [],
    changedFiles: ["submissions/demo/README.md"],
    submissionContents: new Map([["submissions/demo/README.md", VALID_SUBMISSION]]),
    openCountByAuthor: 1,
    registeredCases: [],
    openPrSummaries: [],
    config,
  });
  const plan = decideLabels(okSub, config);
  assert.ok(!plan.managed.includes("question"));
  assert.ok(!plan.remove.includes("question"));
  assert.ok(plan.remove.includes("triage:needs-confirm"));

  const humanQuoted = {
    id: 101,
    body: `引用测试：${COMMENT_MARKER}\n正文`,
    user: { login: "alice", type: "User" },
  };
  const thirdPartyBotQuoted = {
    id: 150,
    body: `第三方审稿机器人引用：${COMMENT_MARKER}\n正文`,
    user: { login: "chatgpt-codex-connector[bot]", type: "Bot" },
  };
  const ownBot = {
    id: 202,
    body: `${COMMENT_MARKER}\n### 自动体检摘要`,
    user: { login: "github-actions[bot]", type: "Bot" },
  };
  assert.equal(findExistingBotComment([humanQuoted, thirdPartyBotQuoted]), null);
  assert.equal(findExistingBotComment([humanQuoted, thirdPartyBotQuoted, ownBot])?.id, 202);
});

test("arXiv、DOI 与标题查重同时覆盖已登记库与开放 PR（含无标识符同标题 PR）", () => {
  const ids = extractPaperIdentifiers("见 https://arxiv.org/pdf/2501.12345v2 和 DOI 10.1234/test.2025.01.");
  assert.deepEqual(ids.arxiv, ["2501.12345"]);
  assert.deepEqual(ids.doi, ["10.1234/test.2025.01"]);

  const hits = findDuplicates({
    prNumber: 500,
    prTitle: "[新主张] Demo Paper Benchmark Scoring Bug Analysis",
    identifiers: ids,
    registeredCases: [
      { id: "PIR-2026-000099", title: "Demo Paper", normTitle: "demopaper", arxiv: ["2501.12345"], doi: [] },
    ],
    openPrSummaries: [
      { number: 500, title: "[新主张] Demo Paper Benchmark Scoring Bug Analysis", arxiv: ["2501.12345"], doi: [] },
      { number: 488, title: "[新主张] Another", arxiv: [], doi: ["10.1234/test.2025.01"] },
      { number: 499, title: "[新主张] Demo Paper Benchmark Scoring Bug Analysis", arxiv: [], doi: [] },
    ],
  });
  assert.equal(hits.length, 3);
  assert.equal(hits[0].ref, "PIR-2026-000099");
  assert.equal(hits[1].ref, "#488");
  assert.equal(hits[2].ref, "#499");
  assert.match(hits[2].reason, /开放 PR 标题/);
});

test("完整投稿评估生成预期标签和单条原地更新评论，非投稿 PR 跳过", () => {
  const config = loadConfig();

  const eng = evaluateSubmissionPr({
    prNumber: 453,
    prTitle: "[工程] 汇总进展",
    prAuthor: "dev",
    authorAssociation: "COLLABORATOR",
    headSha: "1234567abcdef",
    isDraft: false,
    prBody: "",
    authorComments: [],
    changedFiles: ["src/pages/progress.astro"],
    submissionContents: new Map(),
    openCountByAuthor: 2,
    registeredCases: [],
    openPrSummaries: [],
    config,
  });
  assert.equal(eng.isSubmission, false);

  const badSub = evaluateSubmissionPr({
    prNumber: 495,
    prTitle: "[新主张] 空壳稿测试",
    prAuthor: "spammer",
    authorAssociation: "NONE",
    headSha: "4f71adf123456",
    isDraft: true,
    prBody: "自动批量提交",
    authorComments: [],
    changedFiles: ["submissions/empty-demo/README.md"],
    submissionContents: new Map([["submissions/empty-demo/README.md", "\n"]]),
    openCountByAuthor: 12,
    registeredCases: [],
    openPrSummaries: [],
    config,
  });
  assert.equal(badSub.isSubmission, true);
  assert.equal(badSub.formatOk, false);
  assert.equal(badSub.quota.exceeded, true);

  const plan = decideLabels(badSub, config);
  assert.ok(plan.add.includes(config.labels.needsFix));
  assert.ok(plan.add.includes(config.labels.needsConfirm));
  assert.ok(plan.add.includes(config.labels.quotaExceeded));

  const md = renderTriageComment(badSub);
  assert.ok(md.startsWith(COMMENT_MARKER));
  assert.match(md, /正文为空/);
  assert.match(md, /超过上限/);
});
