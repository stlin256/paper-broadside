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
  inspectSubmissionMarkdown,
  loadConfig,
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

test("本人确认声明检查要求同时具备声明语句与当前 head SHA 匹配", () => {
  const sha = "a1b2c3d4e5f60708090a0b0c0d0e0f1011121314";

  const missing = checkSelfConfirmation({
    headSha: sha,
    prAuthor: "alice",
    prBody: "AI 自查完成，请合入。",
    authorComments: [],
  });
  assert.equal(missing.status, "missing");

  const stale = checkSelfConfirmation({
    headSha: sha,
    prAuthor: "alice",
    prBody: "",
    authorComments: ["本人已亲自核对提交 9999999 的正文与附件并同意公开。"],
  });
  assert.equal(stale.status, "stale");

  const matched = checkSelfConfirmation({
    headSha: sha,
    prAuthor: "alice",
    prBody: "> 本人已亲自核对模板引用行不应算作确认",
    authorComments: ["操作者本人已亲自核对当前提交 `a1b2c3d` 的正文和全部附件，同意公开。"],
  });
  assert.equal(matched.status, "ok");
});

test("单人并发配额支持普通上限、白名单放宽与维护者豁免", () => {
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
});

test("混合工程 PR 与投稿 PR 计数时，工程 PR 不占用投稿并发配额", () => {
  const config = loadConfig();
  // 4 个未结投稿 + 1 个工程修复 + 新开第 5 个投稿 => 实际仅 5 稿，不应超限
  const mixedAtLimit = [
    { number: 1, changedFiles: ["submissions/a/README.md"] },
    { number: 2, changedFiles: ["submissions/b/README.md"] },
    { number: 3, changedFiles: ["submissions/c/README.md"] },
    { number: 4, changedFiles: ["submissions/d/README.md"] },
    { number: 5, changedFiles: ["src/style.css", "scripts/verify.mjs"] },
    { number: 6, changedFiles: ["submissions/e/README.md"] },
  ];
  const subCount5 = countAuthorSubmissionPrs(mixedAtLimit);
  assert.equal(subCount5, 5);
  assert.equal(
    checkQuota({ author: "normaluser", authorAssociation: "NONE", openCountByAuthor: subCount5, config }).exceeded,
    false,
  );

  // 再多开第 6 个投稿（含 1 个工程 PR，共 7 Open）=> 投稿为 6 稿，触发超限
  const mixedOverLimit = [
    ...mixedAtLimit,
    { number: 7, changedFiles: ["submissions/f/README.md"] },
  ];
  const subCount6 = countAuthorSubmissionPrs(mixedOverLimit);
  assert.equal(subCount6, 6);
  assert.equal(
    checkQuota({ author: "normaluser", authorAssociation: "NONE", openCountByAuthor: subCount6, config }).exceeded,
    true,
  );
});

test("arXiv 与 DOI 标识符提取及库内/开放 PR 查重准确命中", () => {
  const ids = extractPaperIdentifiers("见 https://arxiv.org/pdf/2501.12345v2 和 DOI 10.1234/test.2025.01.");
  assert.deepEqual(ids.arxiv, ["2501.12345"]);
  assert.deepEqual(ids.doi, ["10.1234/test.2025.01"]);

  const hits = findDuplicates({
    prNumber: 500,
    prTitle: "[新主张] Demo",
    identifiers: ids,
    registeredCases: [
      { id: "PIR-2026-000099", title: "Demo Paper", normTitle: "demopaper", arxiv: ["2501.12345"], doi: [] },
    ],
    openPrSummaries: [
      { number: 500, title: "[新主张] Demo", arxiv: ["2501.12345"], doi: [] },
      { number: 488, title: "[新主张] Another", arxiv: [], doi: ["10.1234/test.2025.01"] },
    ],
  });
  assert.equal(hits.length, 2);
  assert.equal(hits[0].ref, "PIR-2026-000099");
  assert.equal(hits[1].ref, "#488");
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
