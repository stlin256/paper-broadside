#!/usr/bin/env node
/**
 * Paper Broadside 自动化 PR 分拣脚本（零外部依赖，支持 GitHub Actions 与本地 --dry-run）。
 *
 * 安全边界：
 * - 不检出也不执行来自 PR / Fork 的任何代码或附件；
 * - 仅使用受信任 main 分支上的解析器（src/submission.mjs、src/figures.mjs）
 *   对通过 GitHub API 读取的纯文本 Markdown（上限 1 MiB）做静态检查；
 * - 仅使用专属 triage:* 标签，不改动维护者手动添加的通用标签（如 question）；
 * - 仅原地更新由机器人账号发布的带固定锚点体检评论，不误改普通用户评论。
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
const SUBDIR_ATTACHMENT_RE = /^submissions\/([^/]+)\/.+$/;
const EXEMPT_ASSOCIATIONS = new Set(["OWNER", "MEMBER", "COLLABORATOR"]);

const DEFAULT_CONFIG = {
  defaultMaxOpen: 5,
  allowlistMaxOpen: 10,
  allowlist: [],
  labels: {
    needsConfirm: "triage:needs-confirm",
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

export function deriveExpectedMainFiles(changedFiles) {
  const dirs = new Set();
  for (const f of changedFiles) {
    if (!isSubmissionFile(f) || isMainSubmissionFile(f)) continue;
    const m = f.match(SUBDIR_ATTACHMENT_RE);
    if (m) dirs.add(`submissions/${m[1]}/README.md`);
  }
  return [...dirs];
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

/**
 * 严格按声明给出的全部位数匹配当前提交 SHA 前缀（不再仅截断比前 7 位）。
 */
export function matchShaPrefix(headSha, token) {
  const sha = String(headSha || "").toLowerCase();
  const tok = String(token || "").toLowerCase();
  return Boolean(sha && tok.length >= 7 && tok.length <= sha.length && sha.startsWith(tok));
}

const CONFIRM_POSITIVE_RE =
  /本人已亲自核对|操作者本人已亲自核对|操作者已亲自核对|本人已逐项核对|已逐项核对.*(?:并|确认|同意公开)|亲自核对.*同意公开|已亲自核对.*(?:正文|附件|清单|版本)|沿用(?:原有|此前|先前)?确认|无实质变化.*沿用/;
const CONFIRM_NEGATIVE_RE =
  /尚未核对|未核对|尚未确认|未确认|待核对|待确认|暂未核对|暂未确认|还未核对|还未确认|未完成核对|未完成确认|不得请求合入|不请求合入|暂不合入/;

/**
 * 按单条消息独立校验确认语句与当前 head SHA 绑定关系：
 * - 不将不同评论拼接匹配，避免旧版确认 + 新版未确认被误判为 ok；
 * - 任一条提及当前 head SHA 的消息含否定/待核对表述时，交人工复核（pending）；
 * - 支持同条消息内的正常多稿批次确认清单及无实质变化沿用说明。
 */
export function checkSelfConfirmation({ headSha, prAuthor, prBody, authorComments = [] }) {
  const sha = String(headSha || "").toLowerCase();
  const shortSha = sha.slice(0, 7);
  // 按时间倒序检查（最新评论优先于较早评论与正文）
  const messages = [
    ...authorComments.slice().reverse(),
    prBody,
  ].map((m) => stripQuotedAndTemplates(m));

  let sawHistoricalPositive = false;
  let sawPendingCurrent = false;

  for (const msg of messages) {
    if (!msg.trim()) continue;
    const tokens = [...msg.matchAll(/\b[0-9a-f]{7,40}\b/gi)].map((m) => m[0].toLowerCase());
    const hasCurrentSha = tokens.some((tok) => matchShaPrefix(sha, tok));
    const hasPositive = CONFIRM_POSITIVE_RE.test(msg);
    const hasNegative = CONFIRM_NEGATIVE_RE.test(msg);

    if (hasCurrentSha && hasNegative) {
      sawPendingCurrent = true;
      return {
        status: "pending",
        detail: `检测到涉及当前提交 \`${shortSha}\` 的待核对/未确认说明，需操作者完成核对后再由人工复核`,
      };
    }
    if (hasCurrentSha && hasPositive) {
      return {
        status: "ok",
        detail: `已检测到 @${prAuthor} 对应当前提交 \`${shortSha}\` 的本人确认声明`,
      };
    }
    if (hasPositive && !hasNegative) {
      sawHistoricalPositive = true;
    }
  }

  if (sawPendingCurrent) {
    return {
      status: "pending",
      detail: `当前提交 \`${shortSha}\` 仍处于待核对状态，暂交人工复核`,
    };
  }
  if (sawHistoricalPositive) {
    return {
      status: "stale",
      detail: `存在历史确认声明，但无单条声明精确匹配当前最新提交 \`${shortSha}\`（请核对新 SHA 位数并补充确认或沿用说明）`,
    };
  }
  return {
    status: "missing",
    detail: `未检测到对应当前提交 \`${shortSha}\` 的操作者本人确认声明（按 CONTRIBUTING 规则须由操作者亲自核对后声明，AI 自查不能替代）`,
  };
}

/**
 * 统计作者当前同时开放的「投稿 PR」数（与 CONTRIBUTING 口径一致，不计工程/纯文档 PR）。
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

function isSimilarNormalizedTitle(a, b) {
  if (!a || !b || a.length < 12 || b.length < 12) return false;
  return a === b || a.includes(b) || b.includes(a);
}

export function findDuplicates({ prNumber, prTitle, identifiers, registeredCases, openPrSummaries }) {
  const hits = [];
  const seen = new Set();
  const normPr = normalizeTitle(prTitle);

  for (const c of registeredCases) {
    const matchedArxiv = identifiers.arxiv.find((a) => c.arxiv.includes(a));
    const matchedDoi = identifiers.doi.find((d) => c.doi.includes(d));
    const titleHit = isSimilarNormalizedTitle(normPr, c.normTitle);
    if (matchedArxiv || matchedDoi || titleHit) {
      const key = `case:${c.id}`;
      if (!seen.has(key)) {
        seen.add(key);
        hits.push({
          kind: "case",
          ref: c.id,
          title: c.title,
          reason: matchedArxiv ? `arXiv:${matchedArxiv}` : matchedDoi ? `DOI:${matchedDoi}` : "库内标题高度相似",
        });
      }
    }
  }

  for (const other of openPrSummaries) {
    if (other.number === prNumber) continue;
    const matchedArxiv = identifiers.arxiv.find((a) => other.arxiv.includes(a));
    const matchedDoi = identifiers.doi.find((d) => other.doi.includes(d));
    const otherNorm = other.normTitle ?? normalizeTitle(other.title);
    const titleHit = isSimilarNormalizedTitle(normPr, otherNorm);
    if (matchedArxiv || matchedDoi || titleHit) {
      const key = `pr:${other.number}`;
      if (!seen.has(key)) {
        seen.add(key);
        hits.push({
          kind: "pr",
          ref: `#${other.number}`,
          title: other.title,
          reason: matchedArxiv ? `arXiv:${matchedArxiv}` : matchedDoi ? `DOI:${matchedDoi}` : "开放 PR 标题高度相似",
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
  existingMainFiles = [],
  unreadableMainFiles = [],
  openCountByAuthor,
  openCountAtLeast = false,
  registeredCases,
  openPrSummaries,
  config,
}) {
  const subFiles = changedFiles.filter(isSubmissionFile);
  const changedMainFiles = subFiles.filter(isMainSubmissionFile);

  if (subFiles.length === 0) {
    return { isSubmission: false, reason: "非研究投稿 PR（未涉及 submissions/ 稿件）" };
  }

  const formatErrors = [];
  const formatWarnings = [];
  let hasEmptyMain = false;
  const combinedArxiv = new Set();
  const combinedDoi = new Set();

  // 合并本次改动的主正文 + 旧稿仅改附件时读取到的同目录已有主正文
  const mainsToCheck = [...new Set([...changedMainFiles, ...existingMainFiles])];
  const expectedFromAttachments = deriveExpectedMainFiles(changedFiles);
  let formatStatus = "ok";

  if (mainsToCheck.length === 0) {
    if (unreadableMainFiles.length > 0) {
      // 已有旧稿仅改附件，但本次未能读取到已有主正文：标为未检查并保留原待修状态
      formatStatus = "unchecked";
      formatWarnings.push(
        `本次仅包含附件改动，未能读取同目录已有主正文（${unreadableMainFiles.map((f) => `\`${f}\``).join("、")}），未做八段正文复核`,
      );
    } else {
      // 新投稿目录缺少主 Markdown：明确报缺件，绝不判通过
      formatStatus = "missing-main";
      const hint = expectedFromAttachments.length
        ? `（预期路径：${expectedFromAttachments.map((f) => `\`${f}\``).join("、")}）`
        : "";
      formatErrors.push(`缺少投稿主 Markdown 正文${hint}，仅提交附件无法生成通俗导读与证据卡`);
    }
  } else {
    if (changedMainFiles.length === 0 && existingMainFiles.length > 0) {
      formatWarnings.push(
        `本次仅更新附件，已按当前提交同目录已有正文（${existingMainFiles.map((f) => `\`${f}\``).join("、")}）一并复核八段格式`,
      );
    }
    for (const f of mainsToCheck) {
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
    if (formatErrors.length > 0) formatStatus = "error";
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
    mainFiles: mainsToCheck,
    hasEmptyMain,
    formatStatus,
    formatOk: formatStatus === "ok" ? true : formatStatus === "unchecked" ? null : false,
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

  // formatStatus === "unchecked"（旧稿仅改附件且未能读到主正文）时保留原有待修标签，不误删
  if (result.formatStatus !== "unchecked") {
    sync(L.needsFix, result.formatStatus !== "ok");
  }
  sync(L.needsConfirm, result.confirmation.status !== "ok");
  sync(L.quotaExceeded, result.quota.exceeded);
  sync(L.duplicateSuspect, result.duplicates.length > 0);

  return { add, remove, managed };
}

/**
 * 仅匹配由机器人账号发布的体检评论，防止普通用户引用标记后被误修改。
 */
export function findExistingBotComment(comments) {
  if (!Array.isArray(comments)) return null;
  return (
    comments.find(
      (c) =>
        typeof c?.body === "string" &&
        c.body.includes(COMMENT_MARKER) &&
        (c.user?.type === "Bot" || c.user?.login === "github-actions[bot]"),
    ) || null
  );
}

function escapeInline(s) {
  return String(s || "").replaceAll("`", "'").replaceAll("\r", "").replaceAll("\n", " ");
}

export function renderTriageComment(result) {
  const fmtIcon = result.formatStatus === "ok" ? "✅" : result.formatStatus === "unchecked" ? "⚠️" : "❌";
  const fmtDesc =
    result.formatStatus === "ok"
      ? `通过（已核对 ${result.mainFiles.length} 份正文）`
      : result.formatStatus === "unchecked"
        ? "仅含附件改动，未能读取已有主正文（未做八段正文复核，已保留原待修标签）"
        : escapeInline(result.formatErrors.join("；"));
  const confIcon = result.confirmation.status === "ok" ? "✅" : "⚠️";
  const dupIcon = result.duplicates.length === 0 ? "✅" : "🔎";
  const quotaIcon = result.quota.exceeded ? "🚧" : "✅";

  const lines = [
    COMMENT_MARKER,
    `### 自动体检摘要（提交 \`${escapeInline(result.headSha)}\`）`,
    "",
    "| 检查项 | 状态 | 说明 |",
    "| --- | --- | --- |",
    `| 正文与八段格式 | ${fmtIcon} | ${fmtDesc} |`,
    `| 本人确认声明（SHA） | ${confIcon} | ${result.confirmation.detail} |`,
    `| 论文查重（库内 / Open PR） | ${dupIcon} | ${result.duplicates.length === 0 ? "未发现同 arXiv / DOI 或高度相似标题冲突（覆盖已登记库与当前开放 PR，未命中仍请人工检索）" : result.duplicates.slice(0, 5).map((d) => `${d.ref}（${escapeInline(d.reason)}）`).join("、")} |`,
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
    const err = new Error(`GitHub API ${options.method || "GET"} ${url} 失败（${res.status}）：${errText.slice(0, 200)}`);
    err.status = res.status;
    throw err;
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
  "triage:needs-confirm": { color: "e99695", description: "缺少对应当前提交 SHA 的操作者本人确认声明" },
  "triage:needs-fix": { color: "d73a4a", description: "缺少主正文、正文为空或未通过八段/配图格式检查" },
  "triage:quota": { color: "fbca04", description: "超出单人并发开放投稿 PR 配额，建议先处理旧稿" },
  "triage:duplicate-check": { color: "d4c5f9", description: "检测到同 arXiv/DOI 或高度相似标题的已有案件/开放 PR，待核对" },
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

async function fetchRawFileAtRef(targetRepo, filePath, ref, token) {
  const encodedPath = filePath.split("/").map(encodeURIComponent).join("/");
  const raw = await ghFetch(
    `https://api.github.com/repos/${targetRepo}/contents/${encodedPath}?ref=${encodeURIComponent(ref)}`,
    token,
    { accept: "application/vnd.github.raw+json", raw: true },
  );
  if (Buffer.byteLength(raw, "utf8") > MAX_MD_BYTES) {
    const err = new Error("file exceeds 1 MiB limit");
    err.status = 413;
    throw err;
  }
  return raw;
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
  const existingMainFiles = [];
  const unreadableMainFiles = [];

  for (const f of mainFiles) {
    const meta = files.find((x) => x.filename === f);
    if (meta && meta.changes > 25000) continue;
    try {
      const raw = await fetchRawFileAtRef(headRepo, f, headSha, token);
      submissionContents.set(f, raw);
    } catch {
      // 读取失败留给 evaluateSubmissionPr 报错
    }
  }

  // 若本次仅改附件未改主正文，尝试读取同一提交里同目录已有的主正文以区分「旧稿补附件」vs「新目录缺正文」
  if (mainFiles.length === 0) {
    for (const candidateMain of deriveExpectedMainFiles(changedFiles)) {
      try {
        const raw = await fetchRawFileAtRef(headRepo, candidateMain, headSha, token);
        submissionContents.set(candidateMain, raw);
        existingMainFiles.push(candidateMain);
      } catch (err) {
        if (err && err.status !== 404) {
          unreadableMainFiles.push(candidateMain);
        }
      }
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
    return {
      number: p.number,
      title: p.title || "",
      normTitle: normalizeTitle(p.title || ""),
      arxiv: ids.arxiv,
      doi: ids.doi,
    };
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
    existingMainFiles,
    unreadableMainFiles,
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

  const existingBotComment = findExistingBotComment(comments);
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
