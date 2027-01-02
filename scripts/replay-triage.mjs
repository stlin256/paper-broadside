import { execFileSync } from "node:child_process";
import {
  existsSync,
  readFileSync,
  readdirSync,
  realpathSync,
  mkdtempSync,
  rmSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { posix, join } from "node:path";
import { parseSections, parseSubmission } from "../src/submission.mjs";
import { parseFigures } from "../src/figures.mjs";
import { parseExcerpts } from "../src/excerpts.mjs";
import inFlight from "./in-flight-submissions.json" with { type: "json" };
import {
  arxivFromDoi,
  arxivVersion,
  normalizeDoi,
} from "../skills/author-paper-review/scripts/identity.mjs";

const repo = "stlin256/paper-broadside";
const fields =
  "number,url,title,createdAt,updatedAt,author,headRefOid,baseRefName,isDraft,body,comments,reviews,files,changedFiles,statusCheckRollup,reviewDecision";
const run = (cmd, args, input) =>
  execFileSync(cmd, args, {
    input,
    encoding: "utf8",
    maxBuffer: 64 * 1024 * 1024,
  });
const gh = (...args) => JSON.parse(run("gh", args));
const list = (keys) =>
  gh(
    "pr",
    "list",
    "-R",
    repo,
    "--state",
    "open",
    "--limit",
    "1000",
    "--json",
    keys,
  );
const mainPath = /^submissions\/(?:[^/]+\.md|[^/]+\/README\.md)$/;
const isPaper = (f) =>
  f.path.startsWith("submissions/") && f.path !== "submissions/TEMPLATE.md";
const shaIn = (s, sha) =>
  Boolean(sha) &&
  [...(s || "").matchAll(/\b[a-f\d]{7,40}\b/gi)].some((m) =>
    sha.toLowerCase().startsWith(m[0].toLowerCase()),
  );
function openFence(line) {
  const match = line.match(/^ {0,3}(`{3,}|~{3,})(.*)$/);
  if (!match) return null;
  if (match[1][0] === "`" && match[2].includes("`")) return null;
  return {
    char: match[1][0],
    len: match[1].length,
    hasInfo: match[2].trim().length > 0,
  };
}
function isClosingFence(line, fence) {
  const match = line.match(/^ {0,3}(`{3,}|~{3,})[ \t]*$/);
  return Boolean(
    match && match[1][0] === fence.char && match[1].length >= fence.len,
  );
}
function stripFences(text) {
  const out = [];
  let fence = null;
  for (const line of text.replace(/\r/g, "").split("\n")) {
    if (!fence) {
      const opened = openFence(line);
      if (opened) fence = opened;
      else out.push(line);
    } else if (isClosingFence(line, fence)) {
      fence = null;
    }
  }
  return out.join("\n");
}
function fenceDefects(lines, fromLine) {
  let fence = null;
  let swallowed = 0;
  for (let i = fromLine; i < lines.length; i++) {
    const line = lines[i];
    if (!fence) {
      fence = openFence(line);
    } else if (isClosingFence(line, fence)) {
      fence = null;
    } else {
      const inner = openFence(line);
      if (
        inner &&
        inner.hasInfo &&
        inner.char === fence.char &&
        inner.len >= fence.len
      )
        swallowed++;
    }
  }
  return [fence ? 1 : 0, swallowed];
}
function isBetterFenceParse(a, b) {
  return a[0] < b[0] || (a[0] === b[0] && a[1] < b[1]);
}
function commentCloses(lines, lineIdx, afterOpenCol) {
  if (lines[lineIdx].indexOf("-->", afterOpenCol) >= 0) return true;
  let endLine = -1;
  let endCol = -1;
  for (let i = lineIdx + 1; i < lines.length; i++) {
    const col = lines[i].indexOf("-->");
    if (col >= 0) {
      endLine = i;
      endCol = col;
      break;
    }
  }
  if (endLine < 0) return false;
  let fence = null;
  let fenceStart = -1;
  let sawClosedFence = false;
  let openerAfterClosedFence = false;
  for (let i = lineIdx + 1; i <= endLine; i++) {
    const line = lines[i];
    if (!fence) {
      const opened = openFence(line);
      if (opened) {
        fence = opened;
        fenceStart = i;
        continue;
      }
      if (sawClosedFence) {
        const prefix = i === endLine ? line.slice(0, endCol) : line;
        if (prefix.includes("<!--")) openerAfterClosedFence = true;
      }
    } else if (i < endLine && isClosingFence(line, fence)) {
      fence = null;
      fenceStart = -1;
      sawClosedFence = true;
      openerAfterClosedFence = false;
    }
  }
  if (!fence) return !(sawClosedFence && openerAfterClosedFence);
  const keepFence = fenceDefects(lines, fenceStart);
  const closeComment = fenceDefects(lines, endLine + 1);
  return isBetterFenceParse(closeComment, keepFence);
}
function stripCommentsAndFences(md) {
  const lines = md.replace(/\r/g, "").split("\n");
  const parts = [];
  let fence = null;
  let inComment = false;
  let plain = [];
  const flushPlain = () => {
    if (!plain.length) return;
    parts.push(plain.join("\n").replace(/<!--[\s\S]*?-->/g, ""));
    plain = [];
  };
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (!fence) {
      if (!inComment) {
        const opened = openFence(line);
        if (opened) {
          flushPlain();
          fence = opened;
          continue;
        }
      }
      plain.push(line);
      let cursor = 0;
      while (cursor < line.length) {
        if (!inComment) {
          const start = line.indexOf("<!--", cursor);
          if (start < 0) break;
          if (!commentCloses(lines, i, start + 4)) break;
          inComment = true;
          cursor = start + 4;
        } else {
          const end = line.indexOf("-->", cursor);
          if (end < 0) break;
          inComment = false;
          cursor = end + 3;
        }
      }
    } else if (isClosingFence(line, fence)) {
      fence = null;
    }
  }
  flushPlain();
  return parts.join("\n");
}
function sourceSection(md) {
  const { text, headings } = parseSections(md);
  const matches = headings.filter((h) => h.title === "来源定位");
  if (matches.length)
    return matches
      .map((h) => {
        const idx = headings.indexOf(h);
        return stripFences(
          text.slice(h.index + h.length, headings[idx + 1]?.index),
        );
      })
      .join("\n");
  return stripCommentsAndFences(md);
}
export function batches(prs) {
  const byId = new Map(prs.map((p) => [p.number, p])),
    out = new Map();
  for (const p of prs)
    for (const c of p.comments || []) {
      if (!c.body || !/确认/.test(c.body)) continue;
      for (const m of c.body.matchAll(/#(\d+)\s+([a-f\d]{7,40})\b/gi)) {
        const q = byId.get(+m[1]);
        if (
          !q ||
          !p.author?.login ||
          q.author?.login !== p.author.login ||
          !q.headRefOid?.toLowerCase().startsWith(m[2].toLowerCase())
        )
          continue;
        const section = c.body
          .slice(0, m.index)
          .split(/\*\*第.{1,4}组\*\*/)
          .at(-1);
        out.set(q.number, {
          source: c.url,
          authorReply: c.author?.login === q.author.login,
          partial: /原有确认不必重做/.test(section),
        });
      }
    }
  return out;
}
// Only replay uses the in-flight snapshot. It never exempts a new file from
// build checks. An old PR missing from the snapshot may have been reopened.
function predatesExcerpts(pr, path) {
  const paths = inFlight.paths[pr.number];
  if (paths) return paths.includes(path);
  const opened = checkTimestamp(pr.createdAt);
  return opened === null || opened < Date.parse(inFlight.capturedAt);
}

export function inspect(md, path, tree, legacy, inTransit = false) {
  const errors = [],
    notes = [];
  if (!md.trim()) return { errors: ["正文为空"], notes };
  try {
    parseSubmission(md);
    const excerpts = parseExcerpts(md, parseFigures(md), {
      historical: inTransit,
    });
    if (!excerpts.length)
      notes.push("旧稿待适配 · 在途稿件缺少摘抄，需维护者核对原始范围");
  } catch (e) {
    (legacy ? notes : errors).push((legacy ? "旧稿待适配 · " : "") + e.message);
  }
  for (const m of stripCommentsAndFences(md).matchAll(
    /\]\(<?((?:\.\/)?evidence\/[^\s)>]+)>?\)/g,
  )) {
    let target;
    try {
      target = decodeURIComponent(m[1].split(/[?#]/)[0]);
    } catch {
      notes.push("链接编码待核");
      continue;
    }
    const dest = posix.join(posix.dirname(path), target);
    if (!dest.startsWith(posix.dirname(path) + "/evidence/"))
      notes.push("越界引用待核");
    else if (!tree.has(dest)) notes.push("本地附件链接未匹配");
  }
  return { errors, notes };
}
function cleanToken(raw) {
  let token = raw.replace(/^[*~]+/, "");
  while (token) {
    const opens = [];
    let end = token.length;
    for (let i = 0; i < token.length; i++) {
      const ch = token[i];
      if (ch === "(" || ch === "[" || ch === "{") {
        opens.push({ ch, i });
      } else if (ch === ")" || ch === "]" || ch === "}") {
        const want = ch === ")" ? "(" : ch === "]" ? "[" : "{";
        if (!opens.length || opens.at(-1).ch !== want) {
          end = i;
          break;
        }
        opens.pop();
      }
    }
    if (opens.length) end = Math.min(end, opens[0].i);
    const next = token.slice(0, end).replace(/[.,;:!?'"`>*~]+$/, "");
    if (next === token) break;
    token = next;
  }
  return token;
}
function addKeyFromArxiv(keys, raw) {
  const id = arxivVersion(raw);
  if (!id) return false;
  keys.add(id.replace(/v\d+$/, ""));
  return true;
}
function addKeyFromDoi(keys, raw) {
  const doi = normalizeDoi(raw);
  if (!doi) return false;
  const trimmed = doi.replace(/\/+$/, "");
  if (!/^10\.\d{4,}\/\S+$/i.test(trimmed)) return false;
  const arxiv = arxivFromDoi(trimmed);
  keys.add(arxiv ? arxiv.replace(/v\d+$/, "") : trimmed);
  return true;
}
function extractFromUrl(keys, urlStr) {
  if (addKeyFromArxiv(keys, urlStr)) return;
  if (addKeyFromDoi(keys, urlStr)) return;
  let url;
  try {
    url = new URL(urlStr);
  } catch {
    return;
  }
  if (!/^https?:$/.test(url.protocol)) return;
  if (
    ["arxiv.org", "www.arxiv.org", "export.arxiv.org"].includes(url.hostname) &&
    url.pathname.includes("%")
  ) {
    try {
      const decoded = decodeURIComponent(url.pathname)
        .replace(/^\/(?:abs|pdf|html)\//i, "")
        .replace(/(?:\.pdf|\/)$/i, "");
      if (addKeyFromArxiv(keys, decoded)) return;
    } catch {
      return;
    }
  }
  if (["doi.org", "dx.doi.org", "www.doi.org"].includes(url.hostname)) return;
  let pathname = url.pathname;
  if (pathname.includes("%")) {
    try {
      pathname = decodeURIComponent(pathname);
    } catch {
      pathname = "";
    }
  }
  const pathMatch = pathname.match(/(?:^|\/)(10\.\d{4,9}\/[^?#\s]+)/i);
  if (pathMatch) addKeyFromDoi(keys, cleanToken(pathMatch[1]));
  for (const val of url.searchParams.values()) {
    const paramMatch = val.match(/\b10\.\d{4,9}\/\S+/i);
    if (paramMatch) addKeyFromDoi(keys, cleanToken(paramMatch[0]));
  }
}
function consumeMatches(text, re, onToken) {
  let out = "";
  let prev = 0;
  re.lastIndex = 0;
  for (let m; (m = re.exec(text));) {
    const token = cleanToken(m[0]);
    if (!token) continue;
    onToken(token);
    out += text.slice(prev, m.index) + " ";
    const offset = m[0].indexOf(token);
    prev = m.index + (offset >= 0 ? offset : 0) + token.length;
    re.lastIndex = prev;
  }
  return out + text.slice(prev);
}
export function paperKeys(s) {
  if (!s) return [];
  const keys = new Set();
  let rest = consumeMatches(
    String(s),
    /https?:\/\/[^\s<>"'`\u3000-\u303f\uff00-\uffef\p{Script=Han}]+/giu,
    (token) => extractFromUrl(keys, token),
  );
  rest = consumeMatches(
    rest,
    /(?<![a-z0-9.-])(?:(?:www|export)\.)?arxiv\.org\/(?:abs|pdf|html)\/[^\s<>"'`\u3000-\u303f\uff00-\uffef\p{Script=Han}]+/giu,
    (token) => extractFromUrl(keys, "https://" + token),
  );
  rest = consumeMatches(
    rest,
    /(?<![a-z0-9.-])(?:(?:www|dx)\.)?doi\.org\/[^\s<>"'`\u3000-\u303f\uff00-\uffef\p{Script=Han}]+/giu,
    (token) => extractFromUrl(keys, "https://" + token),
  );
  for (const m of rest.matchAll(
    /\barxiv\s*[:：]\s*((?:\d{4}\.\d{4,5}|[a-z][\w.-]*\/\d{7})(?:v\d+)?)(?![a-z0-9])/gi,
  ))
    addKeyFromArxiv(keys, m[1]);
  consumeMatches(
    rest,
    /\b10\.\d{4,9}(?:\/|%2f)[^\s<>"'`\u3000-\u303f\uff00-\uffef\p{Script=Han}]+/giu,
    (raw) => {
      let token = raw;
      if (token.includes("%")) {
        try {
          token = decodeURIComponent(token);
        } catch {
          // Keep malformed percent sequence intact rather than truncating at %.
        }
      }
      addKeyFromDoi(keys, token);
    },
  );
  return [...keys];
}
function checkTimestamp(value) {
  if (typeof value !== "string" || !value) return null;
  const ms = Date.parse(value);
  return Number.isFinite(ms) && ms > 0 ? ms : null;
}
function isActiveCheck(c) {
  return (
    !c.conclusion &&
    /^(?:IN_PROGRESS|QUEUED|PENDING|WAITING|REQUESTED)$/i.test(c.status || "")
  );
}
function latestCheck(checks, predicate) {
  const matched = checks.filter(predicate);
  if (!matched.length) return undefined;
  const meta = matched.map((c, index) => ({
    c,
    index,
    started: checkTimestamp(c.startedAt),
    completed: checkTimestamp(c.completedAt),
    active: isActiveCheck(c),
  }));
  const allHaveStartOrActive = meta.every(
    (m) => m.started !== null || m.active,
  );
  const rank = (m) =>
    allHaveStartOrActive
      ? [
          m.started ?? Infinity,
          m.completed ?? (m.active ? Infinity : -Infinity),
          m.index,
        ]
      : [
          m.completed ?? m.started ?? (m.active ? Infinity : -Infinity),
          m.started ?? (m.active ? Infinity : -Infinity),
          m.index,
        ];
  let best = meta[0];
  let bestRank = rank(best);
  for (let i = 1; i < meta.length; i++) {
    const curRank = rank(meta[i]);
    if (
      curRank[0] > bestRank[0] ||
      (curRank[0] === bestRank[0] &&
        (curRank[1] > bestRank[1] ||
          (curRank[1] === bestRank[1] && curRank[2] > bestRank[2])))
    ) {
      best = meta[i];
      bestRank = curRank;
    }
  }
  return best.c;
}
export function assess(p, tree, read, batch) {
  const sha = p.headRefOid,
    legacy = p.createdAt < "2026-12-30T06:53:48Z";
  const files = p.files.filter(isPaper),
    mains = files.filter((f) => mainPath.test(f.path));
  const checks = Array.isArray(p.statusCheckRollup)
    ? p.statusCheckRollup.filter((c) => c && typeof c === "object")
    : [];
  // Registry ran pull_request builds before the workflow split in e94dfa8.
  const hasLegacyRegistryDeploySkip = checks.some(
    (d) =>
      d.name === "deploy" &&
      d.workflowName === "Registry" &&
      d.conclusion === "SKIPPED",
  );
  const check =
    latestCheck(
      checks,
      (c) => c.name === "build" && c.workflowName === "PR Check",
    ) ??
    (hasLegacyRegistryDeploySkip
      ? latestCheck(
          checks,
          (c) => c.name === "build" && c.workflowName === "Registry",
        )
      : undefined);
  const r = {
    number: p.number,
    sha,
    draft: p.isDraft,
    legacy,
    errors: [],
    notes: [],
    keys: [],
    matches: [],
    batch,
    workflow: check?.workflowName,
    build: check?.conclusion || "UNKNOWN",
  };
  const done = (state) => ({ ...r, state });
  if (
    p.changedFiles !== p.files.length ||
    p.comments.length >= 100 ||
    p.reviews.length >= 100
  )
    return done("数据不全");
  if (!files.length) return done("非投稿");
  if (!p.author?.login) return done("人工分流");
  if (
    !mains.length ||
    files.length !== p.files.length ||
    files.some((f) => f.changeType !== "ADDED") ||
    p.baseRefName !== "main"
  )
    return done("人工分流");
  if (!tree) return done("数据不全");
  let text = "";
  for (const f of files) {
    const obj = tree.get(f.path);
    if (!obj) return done("数据不全");
    if (!/^100(644|755)$/.test(obj.mode)) {
      r.errors.push("非常规文件");
      continue;
    }
    if (!mainPath.test(f.path)) {
      if (!obj.size) r.notes.push("零字节附件");
      continue;
    }
    if (obj.size > 2 ** 20) return done("人工分流");
    const md = read(obj.oid);
    const inTransit = predatesExcerpts(p, f.path);
    const { errors, notes } = inspect(
      md,
      f.path,
      tree,
      legacy && inTransit,
      inTransit,
    );
    r.errors.push(...errors);
    r.notes.push(...notes);
    text += md + "\n";
    r.keys.push(...paperKeys(sourceSection(md)));
  }
  r.keys = [...new Set(r.keys)];
  r.attachments = files.length - mains.length;
  const own = [
    p,
    ...p.comments.filter((c) => c.author?.login === p.author.login),
  ];
  const cleaned = own.map((c) => ({
    ...c,
    body: (c.body || "")
      .replace(/<!--[\s\S]*?-->/g, "")
      .replace(/^\s*- \[ \].*$/gm, "")
      .replace(/^ {0,3}>.*$/gm, ""),
  }));
  const declaration = cleaned.map((c) => c.body).join("\n");
  r.binding =
    sha && declaration.toLowerCase().includes(sha.toLowerCase())
      ? "完整 SHA"
      : shaIn(declaration, sha)
        ? "短 SHA"
        : "未匹配";
  r.model =
    /GPT[- ]?\d|Gemini\s*\d|DeepSeek(?:[- ]?[VR]\d|（DeepSeek Harness）)|Qwen[- ]?\d|未使用\s*AI/i.test(
      declaration + text,
    );
  if (!r.model) r.notes.push("模型名称待核");
  const other = p.comments.filter((c) => c.author?.login !== p.author.login);
  r.hint = other.findLast((c) =>
    /本人|操作者|待确认|请.{0,25}确认|补充.{0,25}确认/.test(c.body || ""),
  )?.url;
  r.attestation = cleaned.findLast(
    (c) =>
      shaIn(c.body, sha) &&
      /(本人|操作者|投稿人).{0,50}核对/.test(c.body) &&
      /同意公开|同意上述授权/.test(c.body),
  )?.url;
  const isExplicit = (body) =>
    shaIn(body, sha) &&
    [
      "正文",
      "附件",
      "摘抄",
      "互动",
      "分享",
      "利益",
      "MITNC",
      "CC BY",
      "脱敏",
    ].every((k) => body.includes(k)) &&
    /(?:本人|投稿人|操作者).{0,35}已(?:亲自)?核对/.test(body) &&
    /同意.{0,30}授权/.test(body) &&
    /公开/.test(body);
  const last = p.comments.at(-1);
  const lastCleaned =
    last && last.author?.login === p.author.login ? cleaned.at(-1) : undefined;
  if (
    lastCleaned &&
    shaIn(lastCleaned.body, sha) &&
    /核对范围|核对稿一致|已核对/.test(lastCleaned.body) &&
    !isExplicit(lastCleaned.body)
  )
    r.followup = last.url;
  const explicit = cleaned.some((c) => isExplicit(c.body));
  const pending =
    /尚未提供|待.{0,14}(本人|操作者)确认|待本人核对|未完成.{0,10}确认|保持 Draft|保留 Draft|撤回授权/.test(
      declaration,
    );
  if (r.errors.length) return done("待修复");
  if (r.notes.some((n) => n.startsWith("旧稿待适配")))
    return done("旧稿待适配");
  if (r.build !== "SUCCESS") return done("等待系统");
  if (
    r.followup ||
    batch?.authorReply ||
    p.reviewDecision === "CHANGES_REQUESTED" ||
    p.reviews.some((c) => c.state === "CHANGES_REQUESTED") ||
    mains.length > 1 ||
    r.notes.some((n) => !n.includes("模型"))
  )
    return done("人工分流");
  if (
    explicit &&
    !pending &&
    r.model &&
    !batch &&
    !other.some((c) => /暂缓合并|请修订|请补充|需要修改/.test(c.body || ""))
  )
    return done("独立核查候选");
  if (
    pending ||
    batch ||
    (r.hint &&
      !explicit &&
      !r.attestation &&
      own.at(-1).createdAt <= other.at(-1).createdAt)
  )
    return done("待确认核对");
  return done("人工分流");
}
function replay(prs, dir) {
  const git = (...args) => run("git", ["-C", dir, ...args]);
  const resolveRef = (ref) => {
    try {
      return execFileSync(
        "git",
        ["-C", dir, "rev-parse", "--verify", "--quiet", ref],
        { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] },
      ).trim();
    } catch {
      return null;
    }
  };
  const groups = batches(prs);
  const rows = prs.map((p) => {
    let tree;
    const refOid = p.files.some(isPaper)
      ? resolveRef("refs/replay/" + p.number)
      : null;
    if (
      refOid &&
      typeof p.headRefOid === "string" &&
      refOid.toLowerCase() === p.headRefOid.toLowerCase()
    ) {
      tree = new Map(
        git(
          "--literal-pathspecs",
          "ls-tree",
          "-rlz",
          refOid,
          "--",
          ...p.files.filter(isPaper).map((f) => f.path),
        )
          .split("\0")
          .filter(Boolean)
          .map((line) => {
            const [mode, , oid, size] = line
              .slice(0, line.indexOf("\t"))
              .split(/ +/);
            return [
              line.slice(line.indexOf("\t") + 1),
              { mode, oid, size: Number(size) },
            ];
          }),
      );
    }
    return assess(
      p,
      tree,
      (oid) => git("cat-file", "blob", oid),
      groups.get(p.number),
    );
  });
  const index = new Map();
  function add(id, keys) {
    for (const k of keys) {
      if (!index.has(k)) index.set(k, new Set());
      index.get(k).add(id);
    }
  }
  for (const file of readdirSync("data/cases").filter((f) =>
    f.endsWith(".json"),
  ))
    for (const c of [JSON.parse(readFileSync("data/cases/" + file))].flat())
      add(c.id, paperKeys([c.doi, c.paperUrl].join(" ")));
  for (const r of rows) add("#" + r.number, r.keys);
  for (const r of rows)
    r.matches = [...new Set(r.keys.flatMap((k) => [...index.get(k)]))].filter(
      (x) => x !== "#" + r.number,
    );
  return rows;
}
const cell = (value) =>
  String(value ?? "")
    .replace(/[\r\n]+/g, " ")
    .replace(/(\\*)\|/g, (_, bs) => bs + bs + "\\|");
export function markdown(rows) {
  const groups = Object.groupBy(rows, (r) => r.state);
  console.log("# 开放 PR 只读分流\n");
  console.log(
    "共 " +
      rows.length +
      " 条，Draft " +
      rows.filter((r) => r.draft).length +
      " 条。仅供核对。候选需人工查验，提示和标识符命中都不代表已确认或重复。\n",
  );
  for (const [state, list] of Object.entries(groups))
    console.log("- " + state + " " + list.length);
  for (const [state, list] of Object.entries(groups)) {
    console.log(
      "\n## " +
        state +
        "\n\n| PR | head | build | 投稿人声明 | 线索 |\n|---|---|---|---|---|",
    );
    for (const r of list) {
      const links = [
        ...new Set(
          [r.batch?.source, r.hint, r.attestation, r.followup].filter(Boolean),
        ),
      ]
        .filter((u) => u.startsWith("https://github.com/" + repo + "/pull/"))
        .map((u) => "[讨论](" + u + ")");
      const notes = [
        ...(r.errors || []),
        ...(r.notes || []),
        ...links,
        r.followup ? "优先核对最新回复" : r.attestation ? "有版本确认线索" : "",
        r.batch?.partial ? "批次已有部分确认" : r.batch ? "批次记录" : "",
        ...(r.matches || []),
      ];
      console.log(
        "| [#" +
          r.number +
          "](https://github.com/" +
          repo +
          "/pull/" +
          r.number +
          ") " +
          (r.draft ? "D" : "") +
          " | " +
          cell((r.sha || "").slice(0, 9)) +
          " | " +
          cell(r.build) +
          " | " +
          cell(r.binding || "—") +
          " | " +
          cell(notes.filter(Boolean).join(" · ")) +
          " |",
      );
    }
  }
}
function printInFlight(prs, capturedAt) {
  const heads = new Map(
    list("number,headRefOid").map((p) => [p.number, p.headRefOid]),
  );
  if (
    heads.size !== prs.length ||
    prs.some(
      (p) =>
        !p.headRefOid ||
        heads.get(p.number) !== p.headRefOid ||
        p.files.length !== p.changedFiles,
    )
  )
    throw Error("冻结期间 PR 或文件清单变化，请重试");
  const paths = Object.fromEntries(
    prs.map((p) => [
      p.number,
      p.files
        .filter(
          (f) =>
            isPaper(f) && mainPath.test(f.path) && f.changeType === "ADDED",
        )
        .map((f) => f.path)
        .sort(),
    ]),
  );
  console.log(JSON.stringify({ capturedAt, paths }, null, 2));
}

function main() {
  const offline = process.argv.includes("--offline");
  const freeze = process.argv.includes("--snapshot-paths");
  if (freeze && offline) throw Error("冻结在途稿件需要读取当前开放列表");
  const capturedAt = new Date().toISOString();
  const dir = offline
    ? "outputs/triage/objects.git"
    : mkdtempSync(join(tmpdir(), "pb-replay-"));
  try {
    const prs = offline
      ? JSON.parse(readFileSync("outputs/triage/open.json"))
      : list(freeze ? "number,headRefOid,files,changedFiles" : fields);
    if (
      prs.length >= 1000 ||
      new Set(prs.map((p) => p.number)).size !== prs.length
    )
      throw Error("列表可能不完整");
    if (!offline) {
      for (const p of prs)
        if (p.files.length !== p.changedFiles)
          p.files = gh(
            "api",
            "--paginate",
            "--slurp",
            "repos/" + repo + "/pulls/" + p.number + "/files?per_page=100",
          )
            .flat()
            .map((f) => ({
              path: f.filename,
              changeType: f.status.toUpperCase(),
            }));
      if (freeze) return printInFlight(prs, capturedAt);
      run("git", ["init", "--bare", "-q", dir]);
      const papers = prs.filter((p) => p.files.some(isPaper));
      if (papers.length)
        run(
          "git",
          [
            "-C",
            dir,
            "fetch",
            "--quiet",
            "--no-tags",
            "--depth=1",
            "https://github.com/" + repo + ".git",
            "--stdin",
          ],
          papers
            .map(
              (p) => "refs/pull/" + p.number + "/head:refs/replay/" + p.number,
            )
            .join("\n") + "\n",
        );
    }
    const rows = replay(prs, dir);
    if (!offline) {
      const end = list("number,headRefOid,updatedAt");
      for (const row of rows) {
        const current = end.find((q) => q.number === row.number);
        const initial = prs.find((p) => p.number === row.number);
        if (
          !current ||
          current.headRefOid !== row.sha ||
          current.updatedAt !== initial.updatedAt
        )
          row.state = "快照变化待重跑";
      }
      if (
        end.length >= 1000 ||
        end.some((q) => !prs.some((p) => p.number === q.number))
      )
        console.error("回放期间有新增 PR，本报告只覆盖开始时的快照");
    }
    if (process.argv.includes("--json"))
      console.log(JSON.stringify(rows, null, 2));
    else markdown(rows);
  } finally {
    if (!offline) rmSync(dir, { recursive: true, force: true });
  }
}
// Older Node releases may lack import.meta.main. Compare physical paths there.
if (
  import.meta.main ??
  (process.argv[1] &&
    existsSync(process.argv[1]) &&
    realpathSync(process.argv[1]) === realpathSync(import.meta.filename))
)
  main();
