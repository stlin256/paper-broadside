/**
 * Read-only reconciliation of merged PRs against one local registry snapshot.
 * No inference from PR titles, free-text claims, checkboxes or model output.
 */
import { execFileSync, spawnSync } from "node:child_process";
import { existsSync, readFileSync, realpathSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { readMergedHistory } from "./audit-pr-history.mjs";

const repo = "stlin256/paper-broadside";
const maxBuffer = 32 * 1024 * 1024;
const oidPattern = /^[a-f0-9]{40}$/i;
const documentPattern = /^submissions\/(?:[^/]+\.md|[^/]+\/README\.md)$/;
const isDocument = (path) =>
  documentPattern.test(path) && path !== "submissions/TEMPLATE.md";

function githubPath(value) {
  try {
    const url = new URL(value);
    if (url.origin !== "https://github.com" || url.username || url.password)
      return null;
    const parts = url.pathname.split("/").slice(1).map(decodeURIComponent);
    if (
      parts.some((part) => /[\/\\]/.test(part) || part === ".." || part === ".")
    )
      return null;
    return parts;
  } catch {
    return null;
  }
}

function upstreamPath(value) {
  const parts = githubPath(value);
  return parts && parts.slice(0, 2).join("/").toLowerCase() === repo
    ? parts.slice(2)
    : null;
}

function pullNumber(value) {
  const parts = upstreamPath(value);
  return parts?.length === 2 &&
    parts[0] === "pull" &&
    /^[1-9]\d*$/.test(parts[1])
    ? Number(parts[1])
    : null;
}

export function material(value) {
  const parts = upstreamPath(value);
  if (parts?.[0] !== "blob" || !oidPattern.test(parts[1] ?? "")) return null;
  const path = parts.slice(2).join("/");
  return isDocument(path) ? { path, oid: parts[1] } : null;
}

function indexBy(records, keyOf) {
  const index = new Map();
  for (const record of records) {
    const key = keyOf(record);
    if (key === null || key === undefined) continue;
    if (!index.has(key)) index.set(key, []);
    index.get(key).push(record);
  }
  return index;
}

const indexMaterials = (evidence) =>
  indexBy(evidence, (e) => material(e.materials)?.path);

function recordIds(records, pattern, label) {
  const ids = new Set();
  for (const r of records) {
    if (!r || typeof r.id !== "string" || !pattern.test(r.id) || ids.has(r.id))
      throw Error("登记库 " + label + " 编号缺失、无效或重复");
    ids.add(r.id);
  }
  return ids;
}

function completeFiles(pr) {
  return (
    Array.isArray(pr?.files) &&
    Number.isInteger(pr.changedFiles) &&
    pr.files.length === pr.changedFiles &&
    pr.files.every((f) => typeof f?.path === "string") &&
    new Set(pr.files.map((f) => f.path)).size === pr.files.length
  );
}

function submissionRoot(path) {
  if (!path.startsWith("submissions/") || path === "submissions/TEMPLATE.md")
    return null;
  const parts = path.split("/");
  return parts.length > 2 ? parts.slice(0, 2).join("/") + "/README.md" : path;
}

export function registryPaths(paths, dir) {
  const prefix = "data/" + dir + "/";
  return paths.filter(
    (f) =>
      f.startsWith(prefix) &&
      f.endsWith(".json") &&
      !f.slice(prefix.length).includes("/"),
  );
}

export function readerPolicy(paths) {
  const sources = paths.includes("data/reader-sources.json");
  const legacy = paths.includes("scripts/legacy-readers.json");
  if (!sources && !legacy && !paths.includes("scripts/readers.mjs"))
    return false;
  if (!sources || !legacy) throw Error("当前快照缺少导读映射或历史豁免清单");
  return true;
}

function contributorWall(readme) {
  const section = readme.match(
    /<!-- contributors:start -->([\s\S]*?)<!-- contributors:end -->/,
  );
  if (!section) throw Error("README 缺少贡献墙标记");
  const rows = [
    ...section[1].matchAll(
      /<a\s+href="https:\/\/github\.com\/([\w-]+)"[^>]*>([\s\S]*?)<\/a>/gi,
    ),
  ];
  if (!rows.length) throw Error("无法解析贡献墙");
  return rows.map(([, login, html]) => ({
    login: login.toLowerCase(),
    id: html.match(
      /https:\/\/avatars\.githubusercontent\.com\/u\/(\d+)(?:[?"\/]|$)/,
    )?.[1],
  }));
}

// Input PRs are gh pr list JSON, with the local Git observations supplied separately.
// All relationships are exact, not substring matches in the evidence description.
export function reconcile(prs, snapshot, observations) {
  const wall = contributorWall(snapshot.readme);
  const byPath = indexMaterials(snapshot.evidence);
  const caseIds = recordIds(snapshot.cases, /^PIR-\d{4}-\d{6}$/, "案件");
  recordIds(snapshot.evidence, /^EVID-\d{6}$/, "证据");
  recordIds(snapshot.events, /^EVT-\d{6}$/, "事件");
  const eventsByPR = indexBy(snapshot.events, (e) => pullNumber(e.source));
  const eventsByCase = indexBy(snapshot.events, (e) => e.caseId);
  const legacyFiles = new Set(snapshot.legacy.files);
  const legacyEvidence = new Set(snapshot.legacy.evidence);
  const currentFiles = new Set(snapshot.files);
  const seen = new Set();
  if (!Array.isArray(prs)) throw Error("PR 输入须为 JSON 数组");
  const byPR = new Map(prs.map((p) => [p?.number, p]));
  return prs
    .map((pr) => {
      if (
        !pr ||
        !Number.isSafeInteger(pr.number) ||
        pr.number < 1 ||
        seen.has(pr.number) ||
        pullNumber(pr.url) !== pr.number ||
        typeof pr.mergedAt !== "string" ||
        !Number.isFinite(Date.parse(pr.mergedAt))
      ) {
        throw Error("无效、重复或非合并 PR 记录");
      }
      seen.add(pr.number);
      const findings = [];
      const docs = [];
      const add = (level, code, detail) =>
        findings.push({ level, code, detail });
      const observed = observations.get(pr.number);
      const row = () => ({
        number: pr.number,
        url: "https://github.com/" + repo + "/pull/" + pr.number,
        mergedAt: pr.mergedAt,
        mergeCommit: pr.mergeCommit?.oid ?? null,
        headRefOid: pr.headRefOid ?? null,
        author: typeof pr.author?.login === "string" ? pr.author.login : null,
        documents: docs,
        findings,
        status: findings.some((f) => f.level === "attention")
          ? "attention"
          : findings.length
            ? "uncertain"
            : "ok",
      });
      if (!observed?.included) {
        add(
          "uncertain",
          "snapshot-mismatch",
          "合并提交不在当前快照，先同步 main",
        );
        return row();
      }
      const login =
        typeof pr.author?.login === "string"
          ? pr.author.login.toLowerCase()
          : null;
      const rawId = String(pr.author?.databaseId ?? "");
      const id = /^\d+$/.test(rawId) ? rawId : "";
      // GraphQL Actors can also be migration placeholders or other
      // non-user identities. Only legacy input may use the login/bot heuristic.
      const typed = pr.author && Object.hasOwn(pr.author, "__typename");
      const actorType = pr.author?.__typename;
      const bot = typed
        ? actorType === "Bot"
        : pr.author?.is_bot || pr.author?.isBot || login?.endsWith("[bot]");
      if (!login || (typed && actorType !== "User" && actorType !== "Bot")) {
        add("uncertain", "unknown-author", "投稿人账号不可确认");
      } else if (!bot) {
        const conflict = wall.some(
          (w) => w.login === login && id && w.id && w.id !== id,
        );
        const rows = wall.filter((w) =>
          id && w.id ? w.id === id : w.login === login,
        );
        if (conflict)
          add(
            "uncertain",
            "credit-identity-conflict",
            "贡献墙账号名与数字账号 ID 不一致",
          );
        else if (!rows.length)
          add(
            "attention",
            "credit-not-found",
            "贡献墙未找到该账号（若曾改名需核对）",
          );
        if (rows.length > 1)
          add("attention", "duplicate-credit", "贡献墙发现多条匹配");
      }

      if (!completeFiles(pr)) {
        add(
          "uncertain",
          "incomplete-files",
          "PR 文件列表不完整；未判断研究登记",
        );
        return row();
      }
      const paths = pr.files
        .map((f) => f.path)
        .filter(isDocument)
        .sort();
      const eventCases = new Set(
        (eventsByPR.get(pr.number) ?? []).map((e) => e.caseId),
      );
      const registrationBatch = ["data/evidence/", "data/events/"].every(
        (prefix) => pr.files.some((f) => f.path.startsWith(prefix)),
      );
      const coveredCases = new Set();
      const missingCases = new Set(
        [...eventCases].filter((id) => !caseIds.has(id)),
      );
      for (const path of paths) {
        const candidates = byPath.get(path) ?? [];
        const related = candidates.filter((e) => eventCases.has(e.caseId));
        const versionMatched = candidates.filter((e) =>
          observed.matches?.has(e.id),
        );
        const matched = versionMatched.filter((e) => eventCases.has(e.caseId));
        for (const e of versionMatched)
          if (!caseIds.has(e.caseId)) missingCases.add(e.caseId);
        for (const e of matched)
          if (caseIds.has(e.caseId)) coveredCases.add(e.caseId);
        const hasReader = (e) =>
          snapshot.readerMappingRequired === false ||
          (snapshot.readers[e.id] === path && !legacyFiles.has(path)) ||
          (!Object.hasOwn(snapshot.readers, e.id) &&
            legacyEvidence.has(e.id) &&
            legacyFiles.has(path));
        const confirmed = matched.filter(
          (e) => hasReader(e) && caseIds.has(e.caseId),
        );
        // A maintenance batch can import manuscripts already associated with their original
        // contribution PRs. Require both a pinned matching document and an explicit event.
        const viaOther =
          registrationBatch && !related.length
            ? versionMatched.filter(
                (e) =>
                  caseIds.has(e.caseId) &&
                  hasReader(e) &&
                  (eventsByCase.get(e.caseId) ?? []).some((v) => {
                    const n = pullNumber(v.source);
                    const origin = byPR.get(n);
                    const original = observations.get(n);
                    return (
                      n !== pr.number &&
                      completeFiles(origin) &&
                      origin.files.some((f) => f.path === path) &&
                      original?.included &&
                      original.matches?.has(e.id)
                    );
                  }),
              )
            : [];
        const receipts = confirmed.length ? confirmed : viaOther;
        docs.push({
          path,
          evidence: receipts.map((e) => e.id).sort(),
          cases: [...new Set(receipts.map((e) => e.caseId))].sort(),
          viaOtherPR: viaOther.length > 0,
          readerMappingRequired: snapshot.readerMappingRequired !== false,
        });
        if (
          (matched.length &&
            versionMatched.some((e) => !eventCases.has(e.caseId))) ||
          (viaOther.length && versionMatched.some((e) => !viaOther.includes(e)))
        ) {
          add(
            "uncertain",
            "partial-registration",
            path + "：同版正文另有证据未确认本 PR 的登记关系",
          );
        }
        if (!currentFiles.has(path)) {
          add(
            "uncertain",
            "document-not-in-snapshot",
            path + "：正文不在当前快照，可能已经移除或改名",
          );
        } else if (related.length && !matched.length) {
          add(
            "uncertain",
            "material-version-unconfirmed",
            path + "：存在关联事件，但无法确认全部挂接证据的正文版本",
          );
        } else if (matched.some((e) => !hasReader(e))) {
          add(
            "attention",
            "reader-link-missing",
            path + "：本案部分证据缺少对应导读映射",
          );
        } else if (confirmed.length) {
          if (
            login &&
            !bot &&
            confirmed.some((e) => e.contributor?.toLowerCase() !== "@" + login)
          ) {
            add(
              "uncertain",
              "evidence-credit-unconfirmed",
              path + "：登记署名与 PR 作者不完全一致，需检查贡献归属",
            );
          }
        } else if (viaOther.length) {
          // The original contributor PR, not this maintenance PR, owns the receipt.
        } else if (
          registrationBatch &&
          candidates.length &&
          !versionMatched.length
        ) {
          add(
            "uncertain",
            "maintenance-version-unconfirmed",
            path + "：已有登记材料，但维护修改后的正文版本与固定链接不完全相同",
          );
        } else if (
          candidates.length ||
          eventCases.size ||
          !observed.added?.has(path)
        ) {
          add(
            "uncertain",
            "registration-unconfirmed",
            path +
              (registrationBatch && versionMatched.length
                ? "：未在本次范围内确认原投稿 PR 的登记关系"
                : "：有历史关联或非新增正文，需核对原 PR 的登记关系"),
          );
        } else {
          add(
            "attention",
            "registration-not-found",
            path + "：新增正文未找到登记事件或证据",
          );
        }
      }
      // A PR can change one manuscript and another submission's attachments.
      const roots = new Set(
        pr.files.map((f) => submissionRoot(f.path)).filter(Boolean),
      );
      for (const path of paths) roots.delete(path);
      for (const path of [...roots].sort())
        add(
          "uncertain",
          "submission-without-document",
          path + "：只改附件或其他投稿文件，需核对登记",
        );
      for (const id of [...missingCases].sort())
        add(
          "attention",
          "case-not-found",
          id + "：登记库缺少证据或事件关联的案件",
        );
      for (const id of [...eventCases].sort()) {
        if (coveredCases.size && caseIds.has(id) && !coveredCases.has(id))
          add(
            "uncertain",
            "event-without-receipt",
            id + "：已有本 PR 事件，未确认对应新增或变更正文的证据",
          );
      }
      return row();
    })
    .sort((a, b) => a.number - b.number);
}

const root = fileURLToPath(new URL("../", import.meta.url));
const gitEnv = {
  ...process.env,
  GIT_NO_LAZY_FETCH: "1",
  GIT_NO_REPLACE_OBJECTS: "1",
};
const git = (...args) =>
  execFileSync("git", ["-C", root, ...args], {
    encoding: "utf8",
    maxBuffer,
    env: gitEnv,
  });

function quietGit(...args) {
  const r = spawnSync("git", ["-C", root, ...args], {
    encoding: "utf8",
    maxBuffer,
    env: gitEnv,
  });
  if (r.error) throw r.error;
  return r.status === 0 ? r.stdout : null;
}

function createInspector() {
  const commits = new Map();
  const blobs = new Map();
  const verifiedBlobs = new Set();

  const isCommit = (oid) => {
    if (!oidPattern.test(oid ?? "")) return false;
    const key = oid.toLowerCase();
    if (commits.has(key)) return commits.get(key);
    // Reject trees, blobs, annotated tags, missing objects, and 40-hex ref names
    // pointing to a different commit.
    const ok =
      quietGit("cat-file", "-t", oid)?.trim() === "commit" &&
      quietGit(
        "rev-parse",
        "--verify",
        "--end-of-options",
        oid + "^{commit}",
      )?.trim() === key;
    commits.set(key, ok);
    return ok;
  };

  const regularBlob = (commit, path) => {
    if (!isCommit(commit)) return null;
    const key = commit.toLowerCase();
    const cacheKey = key + "\0" + path;
    if (blobs.has(cacheKey)) return blobs.get(cacheKey);
    const out = quietGit(
      "--literal-pathspecs",
      "ls-tree",
      "-z",
      key,
      "--",
      path,
    );
    const match = out
      ? /^100(?:644|755) blob ([a-f0-9]{40})\t([^\0]+)\0$/.exec(out)
      : null;
    let blob = match && match[2] === path ? match[1] : null;
    if (blob && !verifiedBlobs.has(blob)) {
      // ls-tree can report a blob OID even when the blob object itself is absent.
      if (quietGit("cat-file", "-t", blob)?.trim() === "blob")
        verifiedBlobs.add(blob);
      else blob = null;
    }
    blobs.set(cacheKey, blob);
    return blob;
  };

  return { isCommit, regularBlob };
}

function observe(pr, head, byPath, inspector = createInspector()) {
  const oid = pr.mergeCommit?.oid;
  if (!inspector.isCommit(oid)) return { included: false };
  const commit = oid.toLowerCase();
  const included =
    quietGit("merge-base", "--is-ancestor", commit, head) !== null;
  if (!included) return { included };
  const diff = quietGit(
    "diff",
    "--name-only",
    "--no-ext-diff",
    "--no-textconv",
    "--diff-filter=A",
    "--find-renames",
    "-z",
    commit + "^",
    commit,
    "--",
    "submissions/",
  );
  const added = new Set(diff?.split("\0").filter(Boolean) ?? []);
  const matches = new Set();
  const docs = new Set(
    (Array.isArray(pr.files) ? pr.files : [])
      .map((f) => f?.path)
      .filter((p) => typeof p === "string" && isDocument(p)),
  );
  for (const path of docs) {
    const candidates = byPath.get(path);
    if (!candidates?.length) continue;
    const mergedBlob = inspector.regularBlob(commit, path);
    if (!mergedBlob) continue;
    for (const e of candidates) {
      const m = material(e.materials);
      if (!m) continue;
      const sourceBlob = inspector.regularBlob(m.oid, path);
      if (sourceBlob && sourceBlob === mergedBlob) matches.add(e.id);
    }
  }
  return { included, added, matches };
}

function main() {
  const { values: args } = parseArgs({
    options: {
      input: { type: "string" },
      ref: { type: "string", default: "HEAD" },
      limit: { type: "string" },
      json: { type: "boolean" },
      all: { type: "boolean" },
      help: { type: "boolean" },
    },
  });
  if (args.help) {
    console.log(
      "npm run audit:registrations -- [--limit N | --input prs.json] [--ref HEAD] [--all] [--json]（默认扫描完整历史）",
    );
    return;
  }
  if (args.input !== undefined && args.limit !== undefined)
    throw Error("--input 与 --limit 不能同时使用");
  const limit = args.limit === undefined ? undefined : Number(args.limit);
  if (
    limit !== undefined &&
    (!/^[1-9]\d*$/.test(args.limit) || !Number.isSafeInteger(limit))
  )
    throw Error("--limit 须为正整数");
  const head = git(
    "rev-parse",
    "--verify",
    "--end-of-options",
    args.ref + "^{commit}",
  ).trim();
  const headFiles = new Map();
  for (const entry of git("ls-tree", "-r", "-z", head).split("\0")) {
    const match = /^100(?:644|755) blob ([a-f0-9]{40})\t([^\0]+)$/.exec(entry);
    if (match) headFiles.set(match[2], match[1]);
  }
  const paths = [...headFiles.keys()];
  const readBlob = (path) => git("cat-file", "blob", headFiles.get(path));
  const readAt = (path) => JSON.parse(readBlob(path));
  const loadRecords = (dir) => registryPaths(paths, dir).flatMap(readAt);
  if (!headFiles.has("README.md")) throw Error("当前快照缺少 README.md");
  const { prs, scope } =
    args.input !== undefined
      ? {
          prs: JSON.parse(readFileSync(args.input, "utf8")),
          scope: { source: "input" },
        }
      : readMergedHistory(repo, limit);
  if (!Array.isArray(prs)) throw Error("PR 输入须为 JSON 数组");
  const snapshot = {
    readme: readBlob("README.md"),
    cases: loadRecords("cases"),
    evidence: loadRecords("evidence"),
    events: loadRecords("events"),
    readerMappingRequired: readerPolicy(paths),
    readers: headFiles.has("data/reader-sources.json")
      ? readAt("data/reader-sources.json")
      : {},
    legacy: headFiles.has("scripts/legacy-readers.json")
      ? readAt("scripts/legacy-readers.json")
      : { files: [], evidence: [] },
    files: paths,
  };
  const byPath = indexMaterials(snapshot.evidence);
  const inspector = createInspector();
  const observations = new Map(
    prs.map((p) => [p.number, observe(p, head, byPath, inspector)]),
  );
  const rows = reconcile(prs, snapshot, observations);
  const counts = { ok: 0, attention: 0, uncertain: 0 };
  for (const { status } of rows) counts[status]++;
  const incompleteFiles = prs.filter((p) => !completeFiles(p)).length;
  const result = {
    snapshot: head,
    scope,
    scanned: rows.length,
    incompleteFiles,
    counts,
    rows,
  };
  if (args.json) console.log(JSON.stringify(result, null, 2));
  else {
    console.log(
      `快照 ${head.slice(0, 12)} · 扫描 ${rows.length} · 正常 ${counts.ok} · 待处理 ${counts.attention} · 待确认 ${counts.uncertain}`,
    );
    if (scope.source === "input") console.log("范围：输入样本，不能推断全仓库");
    else if (scope.complete)
      console.log(
        `范围：完整枚举本次查询的 ${scope.total} 个已合并 PR（main）`,
      );
    else
      console.log(
        `范围：仅扫描 ${rows.length}/${scope.total} 个已合并 PR（按创建时间倒序）；${scope.omitted} 个未检查，去掉 --limit 可全量扫描`,
      );
    if (incompleteFiles)
      console.log(
        `文件列表不完整：${incompleteFiles} 个 PR（需人工核对，不影响 PR 枚举范围）`,
      );
    for (const r of rows) {
      if (!args.all && r.status === "ok") continue;
      console.log(
        `#${r.number} ${r.status} ${(r.author ?? "?").replace(/[^\w[\]-]/g, "?")} ${r.url}`,
      );
      for (const f of r.findings)
        console.log("  " + f.detail.replace(/[\u0000-\u001f\u007f]/g, "?"));
      for (const d of r.documents)
        if (d.evidence.length)
          console.log(
            "  " +
              d.path.replace(/[\u0000-\u001f\u007f]/g, "?") +
              " → " +
              d.evidence.join(", ") +
              (d.viaOtherPR ? "（原投稿 PR 登记）" : ""),
          );
    }
  }
}

// Older Node releases may lack import.meta.main. Compare physical paths there.
if (
  import.meta.main ??
  (process.argv[1] &&
    existsSync(process.argv[1]) &&
    realpathSync(process.argv[1]) === realpathSync(import.meta.filename))
) {
  try {
    main();
  } catch (error) {
    console.error("对账失败：" + error.message);
    process.exitCode = 1;
  }
}
