#!/usr/bin/env node
/**
 * Paper Broadside 自动化 PR 分拣脚本（零外部依赖，支持 GitHub Actions 与本地 --dry-run）。
 *
 * 安全边界：
 * - 不检出也不执行来自 PR / Fork 的任何代码或附件；
 * - 仅使用受信任 main 分支上的解析器（src/submission.mjs、src/figures.mjs）
 *   对通过 GitHub API 读取的纯文本 Markdown（上限 1 MiB）做静态检查；
 * - 仅使用专属 triage:* 标签，不改动维护者手动添加的通用标签（如 question）；
 * - 仅原地更新由发卡机器人账号自身（默认 github-actions[bot]）发布的带固定锚点体检评论。
 */
import { readFileSync, readdirSync, existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { parseSubmission } from "../src/submission.mjs";
import { parseFigures } from "../src/figures.mjs";
import { parseExcerpts } from "../src/excerpts.mjs";
import inFlight from "./in-flight-submissions.json" with { type: "json" };

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const DEFAULT_CONFIG_PATH = path.join(ROOT, ".github", "triage-config.json");
const CASES_DIR = path.join(ROOT, "data", "cases");
export const COMMENT_MARKER = "<!-- paper-broadside:pr-triage -->";
export const DEFAULT_BOT_LOGIN = "github-actions[bot]";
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

/**
 * 复用 scripts/in-flight-submissions.json 的冻结快照区分在途旧稿与新稿：
 * - 若快照记录了该 PR 号，仅对其冻结清单中的正文路径放行缺摘抄；
 * - 若快照中无该 PR 号，仅当 prCreatedAt 明确早于 capturedAt（如关闭后重开的历史 PR）视为在途；
 * - 新投稿或快照之外新增的正文路径一律按新规校验证据摘抄。
 */
export function isInFlightSubmissionPath({
  prNumber,
  prCreatedAt,
  filePath,
  inFlightSnapshot = inFlight,
}) {
  const key = prNumber != null ? String(prNumber) : "";
  if (key && Object.prototype.hasOwnProperty.call(inFlightSnapshot.paths || {}, key)) {
    const allowed = inFlightSnapshot.paths[key];
    return Array.isArray(allowed) && allowed.includes(filePath);
  }
  if (!prCreatedAt) return false;
  const opened = Date.parse(prCreatedAt);
  const captured = Date.parse(inFlightSnapshot.capturedAt);
  return Number.isFinite(opened) && Number.isFinite(captured) && opened < captured;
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
  /本人已亲自核对|操作者本人已亲自核对|操作者已亲自核对|本人已逐项核对|已逐项核对.*(?:并|确认|同意公开)|亲自核对.*同意公开|已亲自核对.*(?:正文|附件|清单|版本|摘抄)|沿用(?:原有|此前|先前)?确认|无实质变化.*沿用/;
const CONFIRM_EXCERPTS_RE = /证据摘抄|摘抄|全部确认|全量确认/;
const CONFIRM_CARRYOVER_RE = /沿用(?:原有|此前|先前)?确认|无实质变化.*沿用/;
const CONFIRM_WITHDRAW_RE =
  /撤回(?:对[^\n。；;]{0,60})?(?:公开|授权|确认|投稿|提交|合并|合入)|撤销(?:对[^\n。；;]{0,60})?(?:公开|授权|确认)|取消公开|暂缓合[并入]|暂停合[并入]|停止合[并入]|暂不合[并入]|先别合|不要合[并入]|不请求合入|不得请求合入/;
const CONFIRM_NEGATIVE_RE =
  /尚未核对|未核对|尚未确认|未确认|待核对|待确认|暂未核对|暂未确认|还未核对|还未确认|未完成核对|未完成确认|仍在核对|正在核对|核对中|核对尚未完成|未逐项核对|暂不公开|待补齐确认|待补充确认/;

function isExplicitBatchList(msg, headSha, prNumber) {
  // 多稿批次清单：显式用 #编号 对应提交 SHA（若传入 prNumber，则需在同清单行匹配 #prNumber 与当前 SHA）
  const entries = [...msg.matchAll(/#(\d+)[^\n]{0,40}?\b([0-9a-f]{7,40})\b/gi)];
  if (entries.length < 2) return false;
  if (prNumber) {
    return entries.some((m) => Number(m[1]) === Number(prNumber) && matchShaPrefix(headSha, m[2]));
  }
  return entries.some((m) => matchShaPrefix(headSha, m[2]));
}

function hasAmbiguousMixedVersions(msg, headSha, tokens, prNumber) {
  const uniqueTokens = [...new Set(tokens)];
  const currentTokens = uniqueTokens.filter((t) => matchShaPrefix(headSha, t));
  const otherTokens = uniqueTokens.filter((t) => !matchShaPrefix(headSha, t));
  if (currentTokens.length === 0 || otherTokens.length === 0) return false;

  // 允许明确的多稿批次清单（#编号 + SHA 一一对应）
  if (isExplicitBatchList(msg, headSha, prNumber)) return false;
  // 允许明确的“沿用原有确认”说明（例如对照旧 SHA 差异无实质变化，沿用原有确认覆盖当前 SHA）
  if (CONFIRM_CARRYOVER_RE.test(msg)) return false;

  // 其余单条消息内同时出现旧 SHA 与当前 SHA：按分句（含逗号）核查含当前 SHA 的分句本身是否明确带正向确认词，
  // 且禁止“确认词 + 旧 SHA ... 新 SHA”语序把旧版确认错绑到新提交
  const clauses = msg.split(/[\n。；;，,]+/).filter((s) => s.trim());
  const currentClauses = clauses.filter((clause) =>
    [...clause.matchAll(/\b[0-9a-f]{7,40}\b/gi)].some((m) => matchShaPrefix(headSha, m[0])),
  );
  const currentClauseConfirmed = currentClauses.some((clause) => {
    if (!CONFIRM_POSITIVE_RE.test(clause)) return false;
    const clauseTokens = [...clause.matchAll(/\b[0-9a-f]{7,40}\b/gi)].map((m) => m[0].toLowerCase());
    return !clauseTokens.some((t) => !matchShaPrefix(headSha, t));
  });
  return !currentClauseConfirmed;
}

/**
 * 按时间倒序单条消息独立校验确认语句与当前 head SHA 绑定关系：
 * - 不将不同评论拼接匹配，避免旧版确认 + 新版未确认被误判为 ok；
 * - 任一较新评论出现明确撤回授权 / 暂缓合并 / 暂停合入表述，立刻转人工复核（pending）；
 * - 任一条提及当前 head SHA 的消息含否定/待核对/核对中表述，或同条混写新旧版本范围不清时，转人工复核（pending）；
 * - 保留明确逐稿批次确认清单及无实质变化沿用说明的正向通过。
 */
export function checkSelfConfirmation({
  headSha,
  prAuthor,
  prBody,
  authorComments = [],
  prNumber = null,
  hasExcerpts = false,
}) {
  const sha = String(headSha || "").toLowerCase();
  const shortSha = sha.slice(0, 7);
  // 按时间倒序检查（最新评论优先于较早评论与正文）
  const messages = [...authorComments.slice().reverse(), prBody].map((m) => stripQuotedAndTemplates(m));

  let sawHistoricalPositive = false;

  for (const msg of messages) {
    if (!msg.trim()) continue;
    const tokens = [...msg.matchAll(/\b[0-9a-f]{7,40}\b/gi)].map((m) => m[0].toLowerCase());
    const hasCurrentSha = tokens.some((tok) => matchShaPrefix(sha, tok));
    const hasPositive = CONFIRM_POSITIVE_RE.test(msg);
    const hasWithdraw = CONFIRM_WITHDRAW_RE.test(msg);
    const hasNegative = CONFIRM_NEGATIVE_RE.test(msg);

    // 1. 明确撤回公开授权 / 暂缓合并（无论是否重复写 SHA，只要出现在最新消息中即立刻拦截）
    if (hasWithdraw) {
      return {
        status: "pending",
        excerptsCovered: false,
        detail: `检测到操作者撤回授权或暂缓合并说明（涉及当前提交 \`${shortSha}\`），已转人工复核`,
      };
    }

    // 2. 涉及当前 SHA 且存在未核对/待确认/核对中表述，立即拦截
    if (hasCurrentSha && hasNegative) {
      return {
        status: "pending",
        excerptsCovered: false,
        detail: `检测到涉及当前提交 \`${shortSha}\` 的待核对/核对中说明，需操作者完成核对后再由人工复核`,
      };
    }

    // 3. 涉及当前 SHA 且有正向确认词：再核查是否混写新旧版本、以及含摘抄时是否明确覆盖摘抄
    if (hasCurrentSha && hasPositive) {
      if (hasAmbiguousMixedVersions(msg, sha, tokens, prNumber)) {
        return {
          status: "pending",
          excerptsCovered: false,
          detail: `同条消息混写多个不同提交 SHA 且未明确区分旧版与当前提交 \`${shortSha}\` 的核对范围，已转人工复核`,
        };
      }
      if (hasExcerpts) {
        const coversExcerpts = CONFIRM_EXCERPTS_RE.test(msg);
        if (!coversExcerpts) {
          return {
            status: "partial",
            excerptsCovered: false,
            detail: `已检测到 @${prAuthor} 对提交 \`${shortSha}\` 正文的确认声明，但未明确覆盖「证据摘抄」部分（请补充确认摘抄或交维护者核对）`,
          };
        }
        return {
          status: "ok",
          excerptsCovered: true,
          detail: `已检测到 @${prAuthor} 对应当前提交 \`${shortSha}\` 的本人确认声明（已覆盖正文与证据摘抄）`,
        };
      }
      return {
        status: "ok",
        excerptsCovered: false,
        detail: `已检测到 @${prAuthor} 对应当前提交 \`${shortSha}\` 的本人确认声明`,
      };
    }

    if (hasPositive && !hasNegative) {
      sawHistoricalPositive = true;
    }
  }

  if (sawHistoricalPositive) {
    return {
      status: "stale",
      excerptsCovered: false,
      detail: `存在历史确认声明，但无单条声明精确匹配当前最新提交 \`${shortSha}\`（请核对新 SHA 位数并补充确认或沿用说明）`,
    };
  }
  return {
    status: "missing",
    excerptsCovered: false,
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

export function inspectSubmissionMarkdown(md, filePath, { inTransit = false } = {}) {
  const errors = [];
  const warnings = [];
  const raw = String(md ?? "");
  if (!raw.trim()) {
    return {
      ok: false,
      empty: true,
      hasExcerpts: false,
      excerptCount: 0,
      inTransit: Boolean(inTransit),
      errors: [`\`${filePath}\` 正文为空（可能是自动化提交漏写内容）`],
      warnings,
    };
  }
  try {
    parseSubmission(raw);
  } catch (err) {
    errors.push(`\`${filePath}\` 八段格式校验未通过：${err.message}`);
  }
  let figures = [];
  try {
    figures = parseFigures(raw);
  } catch (err) {
    errors.push(`\`${filePath}\` 配图格式校验未通过：${err.message}`);
  }
  let excerpts = [];
  try {
    excerpts = parseExcerpts(raw, figures, { historical: Boolean(inTransit) });
    if (inTransit && excerpts.length === 0) {
      warnings.push(`\`${filePath}\` 属在途旧稿且暂缺「证据摘抄」，已按冻结名单放行（已确认未改的旧稿无需重复催告）`);
    }
  } catch (err) {
    errors.push(`\`${filePath}\` 证据摘抄校验未通过：${err.message}`);
  }
  return {
    ok: errors.length === 0,
    empty: false,
    hasExcerpts: excerpts.length > 0,
    excerptCount: excerpts.length,
    inTransit: Boolean(inTransit),
    errors,
    warnings,
  };
}

export function evaluateSubmissionPr({
  prNumber,
  prTitle,
  prAuthor,
  prCreatedAt = null,
  authorAssociation,
  headSha,
  isDraft,
  prBody,
  authorComments,
  changedFiles,
  submissionContents,
  existingMainFiles = [],
  missingMainFiles = [],
  unreadableMainFiles = [],
  filesTruncated = false,
  openCountByAuthor,
  openCountAtLeast = false,
  registeredCases,
  openPrSummaries,
  config,
  inFlightSnapshot = inFlight,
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

  const existingSet = new Set(existingMainFiles);
  const unreadableSet = new Set(unreadableMainFiles);
  const missingSet = new Set(missingMainFiles);

  // 按目录合并核查：每个涉及附件的子目录都必须各自校验主 README.md（即使 PR 同时改了其他目录的主正文）
  const expectedFromAttachments = deriveExpectedMainFiles(changedFiles);
  const mainsToCheckSet = new Set([...changedMainFiles, ...existingMainFiles]);

  for (const expectedMain of expectedFromAttachments) {
    if (mainsToCheckSet.has(expectedMain)) continue;
    if (submissionContents.has(expectedMain)) {
      mainsToCheckSet.add(expectedMain);
      existingSet.add(expectedMain);
    } else if (unreadableSet.has(expectedMain)) {
      // 明确标记为读取失败（例如 503 / 超 1 MiB），保留给下方 unchecked 分支处理
    } else {
      missingSet.add(expectedMain);
    }
  }

  const mainsToCheck = [...mainsToCheckSet];
  const supplementedMains = mainsToCheck.filter((f) => !changedMainFiles.includes(f));

  if (supplementedMains.length > 0) {
    formatWarnings.push(
      `以下目录本次仅更新附件，已按当前提交同目录已有正文一并复核八段格式：${supplementedMains.map((f) => `\`${f}\``).join("、")}`,
    );
  }

  // 1) 检查缺失主正文的目录（包括根目录孤立非 .md 文件）
  if (missingSet.size > 0) {
    for (const mf of missingSet) {
      formatErrors.push(`缺少投稿主 Markdown 正文 \`${mf}\`，仅提交附件无法生成通俗导读与证据卡`);
    }
  } else if (mainsToCheck.length === 0 && unreadableSet.size === 0) {
    formatErrors.push("缺少投稿主 Markdown 正文，仅提交附件无法生成通俗导读与证据卡");
  }

  // 2) 逐份校验所有已获取的主正文（结合在途冻结名单区分缺摘抄与坏摘抄）
  let anyHasExcerpts = false;
  for (const f of mainsToCheck) {
    const content = submissionContents.get(f);
    if (content === undefined) {
      unreadableSet.add(f);
      continue;
    }
    const inTransit = isInFlightSubmissionPath({
      prNumber,
      prCreatedAt,
      filePath: f,
      inFlightSnapshot,
    });
    const res = inspectSubmissionMarkdown(content, f, { inTransit });
    if (res.empty) hasEmptyMain = true;
    if (res.hasExcerpts) anyHasExcerpts = true;
    formatErrors.push(...res.errors);
    formatWarnings.push(...res.warnings);

    const ids = extractPaperIdentifiers(content);
    for (const a of ids.arxiv) combinedArxiv.add(a);
    for (const d of ids.doi) combinedDoi.add(d);
  }

  // 3) 记录未能读取的目录正文（如接口 503 或超 1 MiB）
  if (unreadableSet.size > 0) {
    formatWarnings.push(
      `未能读取以下主正文（可能接口瞬时失败或超 1 MiB）：${[...unreadableSet].map((f) => `\`${f}\``).join("、")}，已保留原待修状态`,
    );
  }

  if (filesTruncated) {
    formatWarnings.push("该 PR 变更文件数超过预检单次读取上限，未覆盖全部目录，已保留原待修状态交人工复核");
  }

  // 4) 按最严格优先规则汇总目录结果：明确错误/缺件 > 无法读取或文件清单截断（unchecked）> 全目录通过（ok）
  let formatStatus;
  if (formatErrors.length > 0) {
    formatStatus = mainsToCheck.length === 0 && missingSet.size > 0 ? "missing-main" : "error";
  } else if (unreadableSet.size > 0 || filesTruncated || mainsToCheck.length === 0) {
    formatStatus = "unchecked";
  } else {
    formatStatus = "ok";
  }

  const titleAndBodyIds = extractPaperIdentifiers(`${prTitle}\n${prBody}`);
  for (const a of titleAndBodyIds.arxiv) combinedArxiv.add(a);
  for (const d of titleAndBodyIds.doi) combinedDoi.add(d);

  const identifiers = { arxiv: [...combinedArxiv], doi: [...combinedDoi] };
  const confirmation = checkSelfConfirmation({
    headSha,
    prAuthor,
    prBody,
    authorComments,
    prNumber,
    hasExcerpts: anyHasExcerpts,
  });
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
    missingMainFiles: [...missingSet],
    unreadableMainFiles: [...unreadableSet],
    hasEmptyMain,
    hasExcerpts: anyHasExcerpts,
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

  // formatStatus === "unchecked"（存在未能读取的目录正文且无明确错误）时保留原有待修标签，不误删
  if (result.formatStatus !== "unchecked") {
    sync(L.needsFix, result.formatStatus !== "ok");
  }
  sync(L.needsConfirm, result.confirmation.status !== "ok");
  sync(L.quotaExceeded, result.quota.exceeded);
  sync(L.duplicateSuspect, result.duplicates.length > 0);

  return { add, remove, managed };
}

/**
 * 仅匹配由发卡机器人账号自身发布的体检评论，防止普通用户或其他第三方机器人引用标记被误修改。
 */
export function findExistingBotComment(comments, botLogin = DEFAULT_BOT_LOGIN) {
  if (!Array.isArray(comments)) return null;
  const expected = String(botLogin || DEFAULT_BOT_LOGIN).toLowerCase();
  return (
    comments.find(
      (c) =>
        typeof c?.body === "string" &&
        c.body.includes(COMMENT_MARKER) &&
        String(c.user?.login || "").toLowerCase() === expected,
    ) || null
  );
}

function escapeInline(s) {
  return String(s || "")
    .replaceAll("`", "'")
    .replaceAll("|", "\\|")
    .replaceAll("\r", "")
    .replaceAll("\n", " ");
}

export function renderTriageComment(result) {
  const fmtIcon = result.formatStatus === "ok" ? "✅" : result.formatStatus === "unchecked" ? "⚠️" : "❌";
  const fmtDesc =
    result.formatStatus === "ok"
      ? `通过（已核对 ${result.mainFiles.length} 份正文）`
      : result.formatStatus === "unchecked"
        ? result.unreadableMainFiles?.length
          ? `部分目录正文未能读取（${escapeInline(result.unreadableMainFiles.join("、"))}），未做完整八段复核，已保留原待修标签`
          : "文件清单超过预检读取上限，未做完整八段复核，已保留原待修标签"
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
    `| 正文、八段与证据摘抄 | ${fmtIcon} | ${fmtDesc} |`,
    `| 本人确认声明（SHA） | ${confIcon} | ${escapeInline(result.confirmation.detail)} |`,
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

async function ghFetch(url, token, options = {}, fetchImpl = fetch) {
  const headers = {
    Accept: options.accept || "application/vnd.github+json",
    "User-Agent": "paper-broadside-pr-triage",
    "X-GitHub-Api-Version": "2022-11-28",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };
  const res = await fetchImpl(url, { ...options, headers });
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

async function ghPaginate(baseUrl, token, maxPages = 10, fetchImpl = fetch) {
  const out = [];
  for (let page = 1; page <= maxPages; page++) {
    const sep = baseUrl.includes("?") ? "&" : "?";
    const items = await ghFetch(`${baseUrl}${sep}per_page=100&page=${page}`, token, {}, fetchImpl);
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

async function ensureLabelsExist(repo, labels, token, fetchImpl = fetch) {
  for (const name of labels) {
    const meta = LABEL_DEFAULTS[name];
    if (!meta) continue;
    try {
      await ghFetch(
        `https://api.github.com/repos/${repo}/labels`,
        token,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name, color: meta.color, description: meta.description }),
        },
        fetchImpl,
      );
    } catch {
      // 已存在或无权限创建时忽略
    }
  }
}

async function fetchRawFileAtRef(targetRepo, filePath, ref, token, fetchImpl = fetch) {
  const encodedPath = filePath.split("/").map(encodeURIComponent).join("/");
  const raw = await ghFetch(
    `https://api.github.com/repos/${targetRepo}/contents/${encodedPath}?ref=${encodeURIComponent(ref)}`,
    token,
    { accept: "application/vnd.github.raw+json", raw: true },
    fetchImpl,
  );
  if (Buffer.byteLength(raw, "utf8") > MAX_MD_BYTES) {
    const err = new Error("file exceeds 1 MiB limit");
    err.status = 413;
    throw err;
  }
  return raw;
}

export async function runForPr({
  repo,
  prNumber,
  token,
  dryRun = false,
  fetchImpl = fetch,
  botLogin = DEFAULT_BOT_LOGIN,
  configPath = DEFAULT_CONFIG_PATH,
  casesDir = CASES_DIR,
  quiet = false,
}) {
  const config = loadConfig(configPath);
  const pr = await ghFetch(`https://api.github.com/repos/${repo}/pulls/${prNumber}`, token, {}, fetchImpl);
  if (pr.state && pr.state !== "open" && !dryRun) {
    if (!quiet) console.log(`PR #${prNumber} 已关闭（state=${pr.state}），跳过自动体检写入。`);
    return { result: { isSubmission: false, reason: "PR 已关闭" }, labelPlan: { add: [], remove: [], managed: [] }, commentBody: "" };
  }
  const files = await ghPaginate(`https://api.github.com/repos/${repo}/pulls/${prNumber}/files`, token, 5, fetchImpl);
  const filesTruncated = typeof pr.changed_files === "number" && pr.changed_files > files.length;
  const comments = await ghPaginate(`https://api.github.com/repos/${repo}/issues/${prNumber}/comments`, token, 5, fetchImpl);
  const openPrs = await ghPaginate(`https://api.github.com/repos/${repo}/pulls?state=open`, token, 10, fetchImpl);

  const changedFiles = files.filter((f) => f.status !== "removed").map((f) => f.filename);
  const mainFiles = changedFiles.filter(isMainSubmissionFile);
  const mainFilesSet = new Set(mainFiles);
  const headSha = pr.head?.sha || "";
  const headRepo = pr.head?.repo?.full_name || repo;

  const submissionContents = new Map();
  const existingMainFiles = [];
  const missingMainFiles = [];
  const unreadableMainFiles = [];

  for (const f of mainFiles) {
    const meta = files.find((x) => x.filename === f);
    if (meta && meta.changes > 25000) {
      unreadableMainFiles.push(f);
      continue;
    }
    try {
      const raw = await fetchRawFileAtRef(headRepo, f, headSha, token, fetchImpl);
      submissionContents.set(f, raw);
    } catch (err) {
      if (err && err.status === 404) missingMainFiles.push(f);
      else unreadableMainFiles.push(f);
    }
  }

  // 无论 PR 是否同时修改了其他目录的正文，都按目录逐个补读涉及附件但未改主 README 的目录正文
  for (const candidateMain of deriveExpectedMainFiles(changedFiles)) {
    if (mainFilesSet.has(candidateMain)) continue;
    try {
      const raw = await fetchRawFileAtRef(headRepo, candidateMain, headSha, token, fetchImpl);
      submissionContents.set(candidateMain, raw);
      existingMainFiles.push(candidateMain);
    } catch (err) {
      if (err && err.status === 404) {
        missingMainFiles.push(candidateMain);
      } else {
        unreadableMainFiles.push(candidateMain);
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
    const pFiles = await ghPaginate(`https://api.github.com/repos/${repo}/pulls/${p.number}/files`, token, 2, fetchImpl);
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

  const registeredCases = loadRegisteredCases(casesDir);
  const result = evaluateSubmissionPr({
    prNumber: pr.number,
    prTitle: pr.title || "",
    prAuthor: authorLogin,
    prCreatedAt: pr.created_at || null,
    authorAssociation: pr.author_association || "NONE",
    headSha,
    isDraft: pr.draft,
    prBody: pr.body || "",
    authorComments,
    changedFiles,
    submissionContents,
    existingMainFiles,
    missingMainFiles,
    unreadableMainFiles,
    filesTruncated,
    openCountByAuthor,
    openCountAtLeast: truncatedCount,
    registeredCases,
    openPrSummaries,
    config,
  });

  if (!result.isSubmission) {
    if (!quiet) console.log(`PR #${prNumber}: ${result.reason}，跳过投稿自动体检。`);
    return { result, labelPlan: { add: [], remove: [], managed: [] }, commentBody: "" };
  }

  const labelPlan = decideLabels(result, config);
  const commentBody = renderTriageComment(result);

  if (dryRun) {
    if (!quiet) {
      console.log(JSON.stringify({ result, labelPlan }, null, 2));
      console.log("\n--- 拟输出评论预览 ---\n" + commentBody);
    }
    return { result, labelPlan, commentBody };
  }

  const existingLabels = new Set((pr.labels || []).map((l) => l.name));
  const toAdd = labelPlan.add.filter((l) => !existingLabels.has(l));
  const toRemove = labelPlan.remove.filter((l) => existingLabels.has(l));

  if (toAdd.length) {
    await ensureLabelsExist(repo, toAdd, token, fetchImpl);
    await ghFetch(
      `https://api.github.com/repos/${repo}/issues/${prNumber}/labels`,
      token,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ labels: toAdd }),
      },
      fetchImpl,
    );
  }
  for (const name of toRemove) {
    try {
      await ghFetch(
        `https://api.github.com/repos/${repo}/issues/${prNumber}/labels/${encodeURIComponent(name)}`,
        token,
        { method: "DELETE" },
        fetchImpl,
      );
    } catch {
      // 忽略已移除标签
    }
  }

  const existingBotComment = findExistingBotComment(comments, botLogin);
  if (existingBotComment) {
    if (existingBotComment.body.trim() !== commentBody.trim()) {
      await ghFetch(
        `https://api.github.com/repos/${repo}/issues/comments/${existingBotComment.id}`,
        token,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ body: commentBody }),
        },
        fetchImpl,
      );
    }
  } else {
    await ghFetch(
      `https://api.github.com/repos/${repo}/issues/${prNumber}/comments`,
      token,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ body: commentBody }),
      },
      fetchImpl,
    );
  }

  if (!quiet) console.log(`PR #${prNumber} 体检完成：add=[${toAdd.join(",")}] remove=[${toRemove.join(",")}]`);
  return { result, labelPlan, commentBody };
}

async function refreshQuotaForAuthor({ repo, closedPrNumber, token, dryRun, fetchImpl = fetch }) {
  const config = loadConfig();
  const quotaLabel = config.labels.quotaExceeded;
  const closedPr = await ghFetch(`https://api.github.com/repos/${repo}/pulls/${closedPrNumber}`, token, {}, fetchImpl);
  const author = closedPr.user?.login;
  if (!author) return;
  const openPrs = await ghPaginate(`https://api.github.com/repos/${repo}/pulls?state=open`, token, 10, fetchImpl);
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
    await runForPr({ repo, prNumber: t.number, token, dryRun, fetchImpl });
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
  if (!Number.isInteger(cli.pr) || cli.pr <= 0) {
    console.error("用法：node scripts/pr-triage.mjs --pr <正整数编号> [--repo owner/name] [--on-closed] [--dry-run]");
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
