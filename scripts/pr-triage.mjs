#!/usr/bin/env node
/**
 * Paper Broadside 自动化 PR 分拣脚本（零外部依赖，支持 GitHub Actions 与本地 --dry-run）。
 *
 * 安全边界：
 * - 不检出也不执行来自 PR / Fork 的任何代码或附件；
 * - 仅使用受信任 main 分支上的解析器（src/submission.mjs、src/figures.mjs）
 *   对通过 GitHub API 读取的纯文本 Markdown（上限 1 MiB）做静态检查；
 * - 在同一 PR 下仅原地更新一条带固定锚点的体检评论，不重复刷屏。
 */
import { readFileSync, readdirSync, existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { parseSubmission } from "../src/submission.mjs";
import { parseFigures } from "../src/figures.mjs";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const DEFAULT_CONFIG_PATH = path.join(ROOT, ".github", "triage-config.json");
const CASES_DIR = path.join(ROOT, "data", "cases");
export const COMMENT_MARKER = "<!-- paper-broadside:pr-triage -->";
const MAX_MD_BYTES = 1024 * 1024;
const MAIN_SUBMISSION_RE = /^submissions\/(?:[^/]+\.md|[^/]+\/README\.md)$/;
const EXEMPT_ASSOCIATIONS = new Set(["OWNER", "MEMBER", "COLLABORATOR"]);

const DEFAULT_CONFIG = {
  defaultMaxOpen: 5,
  allowlistMaxOpen: 10,
  allowlist: [],
  labels: {
    needsConfirm: "question",
    needsFix: "triage:needs-fix",
    quotaExceeded: "triage:quota",
    duplicateSuspect: "triage:duplicate-check",
  },
};

export function loadConfig(configPath = DEFAULT_CONFIG_PATH) {
  if (!existsSync(configPath)) return structuredClone(DEFAULT_CONFIG);
  const raw = JSON.parse(readFileSync(configPath, "utf8"));
  return {
    defaultMaxOpen: Number(raw.defaultMaxOpen) > 0 ? Number(raw.defaultMaxOpen) : DEFAULT_CONFIG.defaultMaxOpen,
    allowlistMaxOpen: Number(raw.allowlistMaxOpen) > 0 ? Number(raw.allowlistMaxOpen) : DEFAULT_CONFIG.allowlistMaxOpen,
    allowlist: Array.isArray(raw.allowlist) ? raw.allowlist.map((x) => String(x).toLowerCase()) : [],
    labels: { ...DEFAULT_CONFIG.labels, ...(raw.labels || {}) },
  };
}

export function isSubmissionFile(filePath) {
  return (
    typeof filePath === "string" &&
    filePath.startsWith("submissions/") &&
    filePath !== "submissions/TEMPLATE.md"
  );
}

export function isMainSubmissionFile(filePath) {
  return isSubmissionFile(filePath) && MAIN_SUBMISSION_RE.test(filePath);
}

export function extractPaperIdentifiers(text) {
  const s = String(text || "");
  const arxiv = new Set();
  const doi = new Set();

  for (const m of s.matchAll(/arxiv(?:\.org\/(?:abs|pdf)\/|\s*[:：]\s*)(\d{4}\.\d{4,5})(?:v\d+)?/gi)) {
    arxiv.add(m[1].toLowerCase());
  }
  for (const m of s.matchAll(/\b(10\.\d{4,9}\/[-a-z0-9._;()/]+)/gi)) {
    doi.add(m[1].toLowerCase().replace(/[.),;\]>]+$/, ""));
  }
  return { arxiv: [...arxiv], doi: [...doi] };
}

export function normalizeTitle(title) {
  return String(title || "")
    .replace(/^\[[^\]]+\]\s*/g, "")
    .toLowerCase()
    .replace(/[\s·•:：\-—–_.,，。！？!?()（）【】[\]'"“”‘’]+/g, "");
}

export function stripQuotedAndTemplates(text) {
  return String(text || "")
    .replace(/<!--[\s\S]*?-->/g, "")
    .replace(/^\s*-\s*\[\s\]\s.*$/gm, "")
    .replace(/^>.*$/gm, "");
}

export function checkSelfConfirmation({ headSha, prAuthor, prBody, authorComments = [] }) {
  const sha = String(headSha || "").toLowerCase();
  const shortSha = sha.slice(0, 7);
  const sources = [
    stripQuotedAndTemplates(prBody),
    ...authorComments.map((c) => stripQuotedAndTemplates(c)),
  ];
  const combined = sources.join("\n");

  const hasStatement =
    /本人已亲自核对|操作者本人已亲自核对|操作者已亲自核对|本人已逐项核对|亲自核对.*同意公开|已亲自核对.*(?:正文|附件)/.test(
      combined,
    );
  const shaTokens = [...combined.matchAll(/\b[0-9a-f]{7,40}\b/gi)].map((m) => m[0].toLowerCase());
  const shaMatched = Boolean(
    sha && shaTokens.some((tok) => sha.startsWith(tok) || (tok.length >= 7 && tok.startsWith(shortSha))),
  );

  if (hasStatement && shaMatched) {
    return { status: "ok", detail: `已检测到 @${prAuthor} 对应当前提交 \`${shortSha}\` 的本人确认声明` };
  }
  if (hasStatement && !shaMatched) {
    return {
      status: "stale",
      detail: `存在确认声明文本，但未匹配当前最新提交 \`${shortSha}\`（修改后需补充对应新 SHA 的确认或说明沿用范围）`,
    };
  }
  return {
    status: "missing",
    detail: `未检测到对应当前提交 \`${shortSha}\` 的操作者本人确认声明（按 CONTRIBUTING 规则须由操作者亲自核对后声明，AI 自查不能替代）`,
  };
}

export function isLikelyEngineeringTitle(title) {
  const t = String(title || "");
  if (/\[(新主张|反证|支持|补充|纠错|回应|挑战)\]/.test(t)) return false;
  return /^\[工程\]|^\[(?:feat|fix|docs|ci|refactor|perf|test|chore)\b|^(?:feat|fix|docs|ci|refactor|perf|test|chore)(?:\([^)]+\))?:/i.test(t);
}

/**
 * 统计作者当前同时开放的「投稿 PR」数（与 CONTRIBUTING 口径一致，不计工程/纯文档 PR）。
 * @param {Array<{number:number, changedFiles?:string[], isSubmission?:boolean}>} authorOpenPrs
 */
export function countAuthorSubmissionPrs(authorOpenPrs) {
  let count = 0;
  for (const p of authorOpenPrs) {
    if (typeof p.isSubmission === "boolean") {
      if (p.isSubmission) count += 1;
    } else if (Array.isArray(p.changedFiles)) {
      if (p.changedFiles.some(isSubmissionFile)) count += 1;
    }
  }
  return count;
}

export function checkQuota({ author, authorAssociation, openCountByAuthor, countAtLeast = false, config }) {
  const login = String(author || "").toLowerCase();
  const count = Number(openCountByAuthor) || 0;
  if (EXEMPT_ASSOCIATIONS.has(String(authorAssociation || "").toUpperCase())) {
    return { exceeded: false, exempt: true, limit: Infinity, count, countAtLeast: false, tier: "maintainer" };
  }
  const inAllowlist = (config.allowlist || []).includes(login);
  const limit = inAllowlist ? config.allowlistMaxOpen : config.defaultMaxOpen;
  return {
    exceeded: count > limit,
    exempt: false,
    limit,
    count,
    countAtLeast: Boolean(countAtLeast),
    tier: inAllowlist ? "allowlist" : "default",
  };
}

export function loadRegisteredCases(casesDir = CASES_DIR) {
  if (!existsSync(casesDir)) return [];
  const cases = [];
  for (const name of readdirSync(casesDir)) {
    if (!name.endsWith(".json")) continue;
    try {
      const parsed = JSON.parse(readFileSync(path.join(casesDir, name), "utf8"));
      const arr = Array.isArray(parsed) ? parsed : [parsed];
      for (const c of arr) {
        if (!c || !c.id) continue;
        const ids = extractPaperIdentifiers(`${c.paperUrl || ""} ${c.doi || ""} ${c.title || ""}`);
        cases.push({
          id: c.id,
          title: c.title || "",
          normTitle: normalizeTitle(c.title || ""),
          arxiv: ids.arxiv,
          doi: ids.doi,
        });
      }
    } catch {
      // 忽略个别非案例文件
    }
  }
  return cases;
}

export function findDuplicates({ prNumber, prTitle, identifiers, registeredCases, openPrSummaries }) {
  const hits = [];
  const seen = new Set();
  const normPr = normalizeTitle(prTitle);

  for (const c of registeredCases) {
    const matchedArxiv = identifiers.arxiv.find((a) => c.arxiv.includes(a));
    const matchedDoi = identifiers.doi.find((d) => c.doi.includes(d));
    const titleHit = normPr.length >= 12 && c.normTitle.length >= 12 && (normPr.includes(c.normTitle) || c.normTitle.includes(normPr));
    if (matchedArxiv || matchedDoi || titleHit) {
      const key = `case:${c.id}`;
      if (!seen.has(key)) {
        seen.add(key);
        hits.push({
          kind: "case",
          ref: c.id,
          title: c.title,
          reason: matchedArxiv ? `arXiv:${matchedArxiv}` : matchedDoi ? `DOI:${matchedDoi}` : "标题高度相似",
        });
      }
    }
  }

  for (const other of openPrSummaries) {
    if (other.number === prNumber) continue;
    const matchedArxiv = identifiers.arxiv.find((a) => other.arxiv.includes(a));
    const matchedDoi = identifiers.doi.find((d) => other.doi.includes(d));
    if (matchedArxiv || matchedDoi) {
      const key = `pr:${other.number}`;
      if (!seen.has(key)) {
        seen.add(key);
        hits.push({
          kind: "pr",
          ref: `#${other.number}`,
          title: other.title,
          reason: matchedArxiv ? `arXiv:${matchedArxiv}` : `DOI:${matchedDoi}`,
        });
      }
    }
  }
  return hits;
}

export function inspectSubmissionMarkdown(md, filePath) {
  const errors = [];
  const warnings = [];
  const raw = String(md ?? "");
  if (!raw.trim()) {
    return { ok: false, empty: true, errors: [`\`${filePath}\` 正文为空（可能是自动化提交漏写内容）`], warnings };
  }
  try {
    parseSubmission(raw);
  } catch (err) {
    errors.push(`\`${filePath}\` 八段格式校验未通过：${err.message}`);
  }
  try {
    parseFigures(raw);
  } catch (err) {
    errors.push(`\`${filePath}\` 配图格式校验未通过：${err.message}`);
  }
  return { ok: errors.length === 0, empty: false, errors, warnings };
}

export function evaluateSubmissionPr({
  prNumber,
  prTitle,
  prAuthor,
  authorAssociation,
  headSha,
  isDraft,
  prBody,
  authorComments,
  changedFiles,
  submissionContents,
  openCountByAuthor,
  openCountAtLeast = false,
  registeredCases,
  openPrSummaries,
  config,
}) {
  const subFiles = changedFiles.filter(isSubmissionFile);
  const mainFiles = subFiles.filter(isMainSubmissionFile);

  // 非投稿类 PR（纯工程/文档/维护登记）跳过研究投稿体检
  if (subFiles.length === 0) {
    return { isSubmission: false, reason: "非研究投稿 PR（未涉及 submissions/ 稿件）" };
  }

  const formatErrors = [];
  const formatWarnings = [];
  let hasEmptyMain = false;
  const combinedArxiv = new Set();
  const combinedDoi = new Set();

  if (mainFiles.length === 0) {
    formatWarnings.push("本次改动仅包含附件文件，未包含投稿主 Markdown（`submissions/<短名>/README.md` 或 `submissions/<短名>.md`）");
  }

  for (const f of mainFiles) {
    const content = submissionContents.get(f);
    if (content === undefined) {
      formatErrors.push(`未能读取投稿主文件 \`${f}\`（可能超 1 MiB 限制或已被删除）`);
      continue;
    }
    const res = inspectSubmissionMarkdown(content, f);
    if (res.empty) hasEmptyMain = true;
    formatErrors.push(...res.errors);
    formatWarnings.push(...res.warnings);

    const ids = extractPaperIdentifiers(content);
    for (const a of ids.arxiv) combinedArxiv.add(a);
    for (const d of ids.doi) combinedDoi.add(d);
  }

  const titleAndBodyIds = extractPaperIdentifiers(`${prTitle}\n${prBody}`);
  for (const a of titleAndBodyIds.arxiv) combinedArxiv.add(a);
  for (const d of titleAndBodyIds.doi) combinedDoi.add(d);

  const identifiers = { arxiv: [...combinedArxiv], doi: [...combinedDoi] };
  const confirmation = checkSelfConfirmation({ headSha, prAuthor, prBody, authorComments });
  const duplicates = findDuplicates({
    prNumber,
    prTitle,
    identifiers,
    registeredCases,
    openPrSummaries,
  });
  const quota = checkQuota({
    author: prAuthor,
    authorAssociation,
    openCountByAuthor,
    countAtLeast: openCountAtLeast,
    config,
  });

  return {
    isSubmission: true,
    prNumber,
    prAuthor,
    headSha: String(headSha || "").slice(0, 7),
    isDraft: Boolean(isDraft),
    mainFiles,
    hasEmptyMain,
    formatOk: formatErrors.length === 0,
    formatErrors,
    formatWarnings,
    confirmation,
    duplicates,
    quota,
  };
}

export function decideLabels(result, config) {
  const L = config.labels;
  const managed = [L.needsConfirm, L.needsFix, L.quotaExceeded, L.duplicateSuspect].filter(Boolean);
  const add = [];
  const remove = [];

  if (!result.isSubmission) return { add, remove, managed };

  const sync = (label, active) => {
    if (!label) return;
    if (active) add.push(label);
    else remove.push(label);
  };

  sync(L.needsFix, !result.formatOk);
  sync(L.needsConfirm, result.confirmation.status !== "ok");
  sync(L.quotaExceeded, result.quota.exceeded);
  sync(L.duplicateSuspect, result.duplicates.length > 0);

  return { add, remove, managed };
}

function escapeInline(s) {
  return String(s || "").replaceAll("`", "'").replaceAll("\r", "").replaceAll("\n", " ");
}

export function renderTriageComment(result) {
  const fmtIcon = result.formatOk ? "✅" : "❌";
  const confIcon = result.confirmation.status === "ok" ? "✅" : "⚠️";
  const dupIcon = result.duplicates.length === 0 ? "✅" : "🔎";
  const quotaIcon = result.quota.exceeded ? "🚧" : "✅";

  const lines = [
    COMMENT_MARKER,
    `### 自动体检摘要（提交 \`${escapeInline(result.headSha)}\`）`,
    "",
    "| 检查项 | 状态 | 说明 |",
    "| --- | --- | --- |",
    `| 正文与八段格式 | ${fmtIcon} | ${result.formatOk ? `通过（已核对 ${result.mainFiles.length} 份正文）` : escapeInline(result.formatErrors.join("；"))} |`,
    `| 本人确认声明（SHA） | ${confIcon} | ${result.confirmation.detail} |`,
    `| 论文查重（库内 / Open PR） | ${dupIcon} | ${result.duplicates.length === 0 ? "未发现同 arXiv / DOI 冲突（仍请人工复核标题）" : result.duplicates.slice(0, 5).map((d) => `${d.ref}（${escapeInline(d.reason)}）`).join("、")} |`,
    `| 单人并发配额 | ${quotaIcon} | ${result.quota.exempt ? `维护者豁免（当前开放投稿 ${result.quota.count} 个）` : result.quota.exceeded ? `当前同时挂起 **${result.quota.countAtLeast ? `至少 ${result.quota.count}` : result.quota.count}** 个开放投稿 PR，超过上限 **${result.quota.limit}** 个（请先完成或收拢旧稿再继续开新 PR）` : `正常（当前开放投稿 ${result.quota.count} / ${result.quota.limit}）`} |`,
  ];

  if (result.formatWarnings.length) {
    lines.push("", "**附加提示：**", ...result.formatWarnings.map((w) => `- ${escapeInline(w)}`));
  }

  lines.push(
    "",
    "> 本卡片仅做格式、查重、SHA 确认与并发配额预检，不能替代维护者独立复核与人工判断。每次更新提交或补充确认评论后会自动原地刷新。",
  );
  return lines.join("\n");
}

// ---------------- GitHub REST API 客户端 ----------------

async function ghFetch(url, token, options = {}) {
  const headers = {
    Accept: options.accept || "application/vnd.github+json",
    "User-Agent": "paper-broadside-pr-triage",
    "X-GitHub-Api-Version": "2022-11-28",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };
  const res = await fetch(url, { ...options, headers });
  if (!res.ok) {
    const errText = await res.text().catch(() => "");
    throw new Error(`GitHub API ${options.method || "GET"} ${url} 失败（${res.status}）：${errText.slice(0, 200)}`);
  }
  if (options.raw) return res.text();
  if (res.status === 204) return null;
  return res.json();
}

async function ghPaginate(baseUrl, token, maxPages = 10) {
  const out = [];
  for (let page = 1; page <= maxPages; page++) {
    const sep = baseUrl.includes("?") ? "&" : "?";
    const items = await ghFetch(`${baseUrl}${sep}per_page=100&page=${page}`, token);
    if (!Array.isArray(items) || items.length === 0) break;
    out.push(...items);
    if (items.length < 100) break;
  }
  return out;
}

const LABEL_DEFAULTS = {
  "triage:needs-fix": { color: "d73a4a", description: "正文为空或未通过八段/配图格式检查" },
  "triage:quota": { color: "fbca04", description: "超出单人并发 Open PR 配额，建议先处理旧稿" },
  "triage:duplicate-check": { color: "d4c5f9", description: "检测到同 arXiv/DOI 的已有案件或开放 PR，待核对是否重复" },
};

async function ensureLabelsExist(repo, labels, token) {
  for (const name of labels) {
    const meta = LABEL_DEFAULTS[name];
    if (!meta) continue;
    try {
      await ghFetch(`https://api.github.com/repos/${repo}/labels`, token, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, color: meta.color, description: meta.description }),
      });
    } catch {
      // 已存在或无权限创建时忽略
    }
  }
}

async function runForPr({ repo, prNumber, token, dryRun }) {
  const config = loadConfig();
  const pr = await ghFetch(`https://api.github.com/repos/${repo}/pulls/${prNumber}`, token);
  const files = await ghPaginate(`https://api.github.com/repos/${repo}/pulls/${prNumber}/files`, token, 5);
  const comments = await ghPaginate(`https://api.github.com/repos/${repo}/issues/${prNumber}/comments`, token, 5);
  const openPrs = await ghPaginate(`https://api.github.com/repos/${repo}/pulls?state=open`, token, 10);

  const changedFiles = files.filter((f) => f.status !== "removed").map((f) => f.filename);
  const mainFiles = changedFiles.filter(isMainSubmissionFile);
  const headSha = pr.head?.sha || "";
  const headRepo = pr.head?.repo?.full_name || repo;

  const submissionContents = new Map();
  for (const f of mainFiles) {
    const meta = files.find((x) => x.filename === f);
    if (meta && meta.changes > 25000) continue;
    try {
      const encodedPath = f.split("/").map(encodeURIComponent).join("/");
      const raw = await ghFetch(
        `https://api.github.com/repos/${headRepo}/contents/${encodedPath}?ref=${encodeURIComponent(headSha)}`,
        token,
        { accept: "application/vnd.github.raw+json", raw: true },
      );
      if (Buffer.byteLength(raw, "utf8") <= MAX_MD_BYTES) {
        submissionContents.set(f, raw);
      }
    } catch {
      // 读取失败留给 evaluateSubmissionPr 报错
    }
  }

  const authorLogin = pr.user?.login || "";
  const authorComments = comments
    .filter((c) => c.user?.login === authorLogin)
    .map((c) => c.body || "");

  const authorOpenPrs = openPrs.filter((p) => p.user?.login?.toLowerCase() === authorLogin.toLowerCase());
  const limitForAuthor = config.allowlist.includes(authorLogin.toLowerCase())
    ? config.allowlistMaxOpen
    : config.defaultMaxOpen;
  // 按实际改动文件精确统计该作者同时开放的「投稿 PR」数（剔除工程/纯文档 PR）；
  // 达到超限阈值 + 1 即可提前停止额外拉取，避免超大堆积账号触发 API 限流。
  const authorSubRecords = [];
  let countedSubs = 0;
  let truncatedCount = false;
  const maxInspect = Math.max(limitForAuthor + 5, 15);
  for (const p of authorOpenPrs) {
    if (p.number === pr.number) {
      const isSub = changedFiles.some(isSubmissionFile);
      authorSubRecords.push({ number: p.number, isSubmission: isSub });
      if (isSub) countedSubs += 1;
      continue;
    }
    if (authorSubRecords.length >= maxInspect && countedSubs > limitForAuthor) {
      truncatedCount = true;
      break;
    }
    const pFiles = await ghPaginate(`https://api.github.com/repos/${repo}/pulls/${p.number}/files`, token, 2);
    const names = pFiles.filter((f) => f.status !== "removed").map((f) => f.filename);
    const isSub = names.some(isSubmissionFile);
    authorSubRecords.push({ number: p.number, isSubmission: isSub });
    if (isSub) countedSubs += 1;
  }
  const openCountByAuthor = countAuthorSubmissionPrs(authorSubRecords);
  const openPrSummaries = openPrs.map((p) => {
    const ids = extractPaperIdentifiers(`${p.title || ""}\n${p.body || ""}`);
    return { number: p.number, title: p.title || "", arxiv: ids.arxiv, doi: ids.doi };
  });

  const registeredCases = loadRegisteredCases();
  const result = evaluateSubmissionPr({
    prNumber: pr.number,
    prTitle: pr.title || "",
    prAuthor: authorLogin,
    authorAssociation: pr.author_association || "NONE",
    headSha,
    isDraft: pr.draft,
    prBody: pr.body || "",
    authorComments,
    changedFiles,
    submissionContents,
    openCountByAuthor,
    openCountAtLeast: truncatedCount,
    registeredCases,
    openPrSummaries,
    config,
  });

  if (!result.isSubmission) {
    console.log(`PR #${prNumber}: ${result.reason}，跳过投稿自动体检。`);
    return result;
  }

  const labelPlan = decideLabels(result, config);
  const commentBody = renderTriageComment(result);

  if (dryRun) {
    console.log(JSON.stringify({ result, labelPlan }, null, 2));
    console.log("\n--- 拟输出评论预览 ---\n" + commentBody);
    return result;
  }

  const existingLabels = new Set((pr.labels || []).map((l) => l.name));
  const toAdd = labelPlan.add.filter((l) => !existingLabels.has(l));
  const toRemove = labelPlan.remove.filter((l) => existingLabels.has(l));

  if (toAdd.length) {
    await ensureLabelsExist(repo, toAdd, token);
    await ghFetch(`https://api.github.com/repos/${repo}/issues/${prNumber}/labels`, token, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ labels: toAdd }),
    });
  }
  for (const name of toRemove) {
    try {
      await ghFetch(
        `https://api.github.com/repos/${repo}/issues/${prNumber}/labels/${encodeURIComponent(name)}`,
        token,
        { method: "DELETE" },
      );
    } catch {
      // 忽略已移除标签
    }
  }

  const existingBotComment = comments.find((c) => typeof c.body === "string" && c.body.includes(COMMENT_MARKER));
  if (existingBotComment) {
    if (existingBotComment.body.trim() !== commentBody.trim()) {
      await ghFetch(`https://api.github.com/repos/${repo}/issues/comments/${existingBotComment.id}`, token, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ body: commentBody }),
      });
    }
  } else {
    await ghFetch(`https://api.github.com/repos/${repo}/issues/${prNumber}/comments`, token, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ body: commentBody }),
    });
  }

  console.log(`PR #${prNumber} 体检完成：add=[${toAdd.join(",")}] remove=[${toRemove.join(",")}]`);
  return result;
}

async function refreshQuotaForAuthor({ repo, closedPrNumber, token, dryRun }) {
  const config = loadConfig();
  const quotaLabel = config.labels.quotaExceeded;
  const closedPr = await ghFetch(`https://api.github.com/repos/${repo}/pulls/${closedPrNumber}`, token);
  const author = closedPr.user?.login;
  if (!author) return;
  const openPrs = await ghPaginate(`https://api.github.com/repos/${repo}/pulls?state=open`, token, 10);
  const targets = openPrs
    .filter(
      (p) =>
        p.user?.login?.toLowerCase() === author.toLowerCase() &&
        (p.labels || []).some((l) => l.name === quotaLabel),
    )
    .slice(0, 10);
  if (!targets.length) {
    console.log(`PR #${closedPrNumber} 关闭：@${author} 无挂着 ${quotaLabel} 的剩余 Open PR，无需刷新。`);
    return;
  }
  console.log(`PR #${closedPrNumber} 关闭：刷新 @${author} 挂着 ${quotaLabel} 的 ${targets.length} 个剩余 Open PR…`);
  for (const t of targets) {
    await runForPr({ repo, prNumber: t.number, token, dryRun });
  }
}

function parseCliArgs(argv) {
  const args = {
    repo: process.env.GITHUB_REPOSITORY || "stlin256/paper-broadside",
    pr: Number(process.env.PR_NUMBER || 0),
    refreshAuthorOfClosedPr: process.env.PR_ACTION === "closed",
    dryRun: false,
  };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--pr" && argv[i + 1]) args.pr = Number(argv[++i]);
    else if (argv[i] === "--repo" && argv[i + 1]) args.repo = argv[++i];
    else if (argv[i] === "--on-closed") args.refreshAuthorOfClosedPr = true;
    else if (argv[i] === "--dry-run") args.dryRun = true;
  }
  return args;
}

const isDirectRun = process.argv[1] && pathToFileURL(path.resolve(process.argv[1])).href === import.meta.url;
if (isDirectRun) {
  const cli = parseCliArgs(process.argv.slice(2));
  const token = process.env.GITHUB_TOKEN || process.env.GH_TOKEN || "";
  if (!cli.pr || Number.isNaN(cli.pr)) {
    console.error("用法：node scripts/pr-triage.mjs --pr <编号> [--repo owner/name] [--on-closed] [--dry-run]");
    process.exit(1);
  }
  const task = cli.refreshAuthorOfClosedPr
    ? refreshQuotaForAuthor({ repo: cli.repo, closedPrNumber: cli.pr, token, dryRun: cli.dryRun })
    : runForPr({ repo: cli.repo, prNumber: cli.pr, token, dryRun: cli.dryRun });
  task.catch((err) => {
    console.error(err);
    process.exit(1);
  });
}
