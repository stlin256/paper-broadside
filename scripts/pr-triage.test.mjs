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
  loadConfig,
  matchShaPrefix,
  renderTriageComment,
} from "./pr-triage.mjs";

const VALID_SUBMISSION = `# 新主张 · 示例论文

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

test("空正文与合法八段稿件校验区分清晰", () => {
  const emptyRes = inspectSubmissionMarkdown("\n", "submissions/demo/README.md");
  assert.equal(emptyRes.ok, false);
  assert.equal(emptyRes.empty, true);
  assert.match(emptyRes.errors[0], /正文为空/);

  const okRes = inspectSubmissionMarkdown(VALID_SUBMISSION, "submissions/demo/README.md");
  assert.equal(okRes.ok, true);
  assert.equal(okRes.empty, false);
  assert.equal(okRes.errors.length, 0);
});

test("本人确认声明按单条消息绑定、拒绝旧确认拼串、拒绝否定句与长 SHA 第 8 位不符", () => {
  const headSha = "abcd123" + "0".repeat(33);

  // 反例 1：旧版正文已确认 + 新评论说明更新到当前 SHA 但尚未核对 => 必须不返回 ok
  const crossVersion = checkSelfConfirmation({
    headSha,
    prAuthor: "alice",
    prBody: "本人已亲自核对 6666666 并同意公开。",
    authorComments: ["更新到 abcd123 尚未核对"],
  });
  assert.equal(crossVersion.status, "pending");

  // 反例 2：长 SHA 前 7 位相同但第 8 位不符（abcd123f vs abcd1230...）=> 必须不返回 ok
  assert.equal(matchShaPrefix(headSha, "abcd123f"), false);
  assert.equal(matchShaPrefix(headSha, "abcd1230"), true);
  const wrong8th = checkSelfConfirmation({
    headSha,
    prAuthor: "alice",
    prBody: "本人已亲自核对 abcd123f 并同意公开。",
    authorComments: [],
  });
  assert.equal(wrong8th.status, "stale");

  // 反例 3：完全不匹配的旧 SHA
  const stale = checkSelfConfirmation({
    headSha,
    prAuthor: "alice",
    prBody: "",
    authorComments: ["本人已亲自核对提交 8888888 的正文与附件并同意公开。"],
  });
  assert.equal(stale.status, "stale");

  // 正例 1：完整 SHA 确认
  const exactFull = checkSelfConfirmation({
    headSha,
    prAuthor: "alice",
    prBody: "> 本人已亲自核对模板引用行不应算作确认",
    authorComments: [`操作者本人已亲自核对当前提交 \`${headSha}\` 的正文和全部附件，同意公开。`],
  });
  assert.equal(exactFull.status, "ok");

  // 正例 2：正常多稿批次确认清单
  const batchOk = checkSelfConfirmation({
    headSha,
    prAuthor: "alice",
    prBody: "",
    authorComments: [
      `本人已亲自核对以下 2 份稿件清单并同意公开：\n- #501 1111111\n- #503 abcd123000`,
    ],
  });
  assert.equal(batchOk.status, "ok");

  // 正例 3：无实质变化沿用原有确认
  const carryOver = checkSelfConfirmation({
    headSha,
    prAuthor: "alice",
    prBody: "本人已亲自核对 6666666 并同意公开。",
    authorComments: ["仅修正标点无实质变化，沿用原有确认覆盖当前提交 abcd1230。"],
  });
  assert.equal(carryOver.status, "ok");
});

test("单人并发配额支持普通上限、白名单放宽、维护者豁免与工程 PR 混合剔除", () => {
  const config = {
    defaultMaxOpen: 5,
    allowlistMaxOpen: 10,
    allowlist: ["prolificuser"],
    labels: loadConfig().labels,
  };

  assert.equal(
    checkQuota({ author: "newbie", authorAssociation: "NONE", openCountByAuthor: 5, config }).exceeded,
    false,
  );
  assert.equal(
    checkQuota({ author: "newbie", authorAssociation: "NONE", openCountByAuthor: 6, config }).exceeded,
    true,
  );
  assert.equal(
    checkQuota({ author: "ProlificUser", authorAssociation: "CONTRIBUTOR", openCountByAuthor: 10, config }).exceeded,
    false,
  );
  assert.equal(
    checkQuota({ author: "ProlificUser", authorAssociation: "CONTRIBUTOR", openCountByAuthor: 11, config }).exceeded,
    true,
  );
  assert.equal(
    checkQuota({ author: "maintainer", authorAssociation: "COLLABORATOR", openCountByAuthor: 30, config }).exceeded,
    false,
  );

  // 4 投稿 + 1 工程 + 新开第 5 投稿 => 实际仅 5 稿，不超限
  const mixedAtLimit = [
    { number: 1, changedFiles: ["submissions/a/README.md"] },
    { number: 2, changedFiles: ["submissions/b/README.md"] },
    { number: 3, changedFiles: ["submissions/c/README.md"] },
    { number: 4, changedFiles: ["submissions/d/README.md"] },
    { number: 5, changedFiles: ["src/style.css", "scripts/verify.mjs"] },
    { number: 6, changedFiles: ["submissions/e/README.md"] },
  ];
  assert.equal(countAuthorSubmissionPrs(mixedAtLimit), 5);
  assert.equal(
    checkQuota({ author: "normaluser", authorAssociation: "NONE", openCountByAuthor: 5, config }).exceeded,
    false,
  );

  // 再多开第 6 投稿 => 投稿为 6 稿，超限
  const mixedOverLimit = [...mixedAtLimit, { number: 7, changedFiles: ["submissions/f/README.md"] }];
  assert.equal(countAuthorSubmissionPrs(mixedOverLimit), 6);
  assert.equal(
    checkQuota({ author: "normaluser", authorAssociation: "NONE", openCountByAuthor: 6, config }).exceeded,
    true,
  );
});

test("仅提交附件时区分新目录缺正文与旧稿仅改附件，绝不误判为通过 0 份正文", () => {
  const config = loadConfig();
  const baseArgs = {
    prNumber: 601,
    prTitle: "[新主张] 仅传附件测试",
    prAuthor: "alice",
    authorAssociation: "NONE",
    headSha: "1234567abcdef0000000",
    isDraft: true,
    prBody: "本人已亲自核对 1234567abcdef 并同意公开。",
    authorComments: [],
    changedFiles: ["submissions/demo/evidence/results.csv"],
    openCountByAuthor: 1,
    registeredCases: [],
    openPrSummaries: [],
    config,
  };

  // 1) 新目录仅传附件、无主正文 => 必须报缺件并添加 triage:needs-fix
  const missingMain = evaluateSubmissionPr({
    ...baseArgs,
    submissionContents: new Map(),
    existingMainFiles: [],
    unreadableMainFiles: [],
  });
  assert.equal(missingMain.formatStatus, "missing-main");
  assert.equal(missingMain.formatOk, false);
  const missingPlan = decideLabels(missingMain, config);
  assert.ok(missingPlan.add.includes(config.labels.needsFix));
  assert.doesNotMatch(renderTriageComment(missingMain), /通过（已核对 0 份正文）/);

  // 2) 旧稿仅改附件且读取到同目录合规主正文 => 正常核对通过
  const existingOk = evaluateSubmissionPr({
    ...baseArgs,
    submissionContents: new Map([["submissions/demo/README.md", VALID_SUBMISSION]]),
    existingMainFiles: ["submissions/demo/README.md"],
    unreadableMainFiles: [],
  });
  assert.equal(existingOk.formatStatus, "ok");
  assert.equal(existingOk.formatOk, true);
  assert.equal(existingOk.mainFiles.length, 1);

  // 3) 旧稿仅改附件但未能读到主正文 => 标 unchecked 且不移除已有 triage:needs-fix
  const unchecked = evaluateSubmissionPr({
    ...baseArgs,
    submissionContents: new Map(),
    existingMainFiles: [],
    unreadableMainFiles: ["submissions/demo/README.md"],
  });
  assert.equal(unchecked.formatStatus, "unchecked");
  const uncheckedPlan = decideLabels(unchecked, config);
  assert.ok(!uncheckedPlan.add.includes(config.labels.needsFix));
  assert.ok(!uncheckedPlan.remove.includes(config.labels.needsFix));
  assert.match(renderTriageComment(unchecked), /未做八段正文复核/);
});

test("专属标签不误删维护者手动 question 标签，且只更新机器人自身发布的评论", () => {
  const config = loadConfig();
  assert.notEqual(config.labels.needsConfirm, "question");

  const okSub = evaluateSubmissionPr({
    prNumber: 602,
    prTitle: "[新主张] 正常稿件",
    prAuthor: "alice",
    authorAssociation: "NONE",
    headSha: "abcdef1234567890",
    isDraft: false,
    prBody: "本人已亲自核对 abcdef1234567890 并同意公开。",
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

  // 普通用户评论引用了 COMMENT_MARKER 不应被选中更新
  const humanQuoted = {
    id: 101,
    body: `引用测试：${COMMENT_MARKER}\n正文`,
    user: { login: "alice", type: "User" },
  };
  const botOwn = {
    id: 202,
    body: `${COMMENT_MARKER}\n### 自动体检摘要`,
    user: { login: "github-actions[bot]", type: "Bot" },
  };
  assert.equal(findExistingBotComment([humanQuoted]), null);
  assert.equal(findExistingBotComment([humanQuoted, botOwn])?.id, 202);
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
