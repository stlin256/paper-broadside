// Read committed objects only. Never check out or execute submission files.
import { execFileSync } from "node:child_process";
import { parseArgs } from "node:util";
import { posix } from "node:path";
import { existsSync, realpathSync } from "node:fs";
import { material, registryPaths } from "./audit-registrations.mjs";
import { parseFigures } from "../src/figures.mjs";
import { baselineJson } from "./excerpt-policy.mjs";
import { parseExcerpts } from "../src/excerpts.mjs";
import { parseSubmission } from "../src/submission.mjs";

export function auditReaders(root, ref = "HEAD") {
  const env = {
    ...process.env,
    GIT_NO_LAZY_FETCH: "1",
    GIT_NO_REPLACE_OBJECTS: "1",
  };
  const bytes = (...args) =>
    execFileSync("git", ["-C", root, ...args], {
      maxBuffer: 32 * 1024 * 1024,
      stdio: ["ignore", "pipe", "pipe"],
      env,
    });
  // Keep the BOM and reject malformed input instead of inserting U+FFFD.
  const utf8 = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
  const git = (...args) => utf8.decode(bytes(...args));
  const head = git(
    "rev-parse",
    "--verify",
    "--end-of-options",
    ref + "^{commit}",
  ).trim();
  const read = (path) => JSON.parse(git("cat-file", "blob", head + ":" + path));
  const paths = git(
    "ls-tree",
    "-r",
    "--name-only",
    "-z",
    head,
    "--",
    "data/evidence",
  ).split("\0");
  const files = registryPaths(paths, "evidence");
  if (!files.length) throw Error("缺少 data/evidence 登记表");
  const evidence = new Map();
  for (const e of files.flatMap(read)) {
    if (evidence.has(e.id)) throw Error("重复证据编号 " + e.id);
    evidence.set(e.id, e);
  }
  const mapping = read("data/reader-sources.json");
  if (!mapping || typeof mapping !== "object" || Array.isArray(mapping))
    throw Error("无效的读者卡映射");
  let previous = {};
  try { previous = baselineJson("data/reader-sources.json",root); }
  catch { /* No verifiable baseline means no historical exception. */ }
  const verifiedImages = new Set();
  const rows = Object.entries(mapping).map(([id, path]) => {
    const e = evidence.get(id);
    const pinned = material(e?.materials);
    const row = {
      id,
      caseId: e?.caseId,
      path,
      pinned: pinned?.oid,
      changes: [],
    };
    const unknown = (reason) => ({ ...row, status: "uncertain", reason });
    if (!pinned) return unknown("缺少可定位的固定提交");
    if (pinned.path !== path) return unknown("映射与材料路径不一致");
    const doc = (revision) => bytes("cat-file", "blob", revision + ":" + path);
    let before, after, identical;
    let version = "固定版本";
    try {
      // A tree or annotated tag also permits <oid>:<path> lookups.
      if (git("cat-file", "-t", pinned.oid).trim() !== "commit")
        return unknown("材料固定对象不是 commit");
      const original = doc(pinned.oid);
      before = utf8.decode(original);
      version = "当前";
      const current = doc(head);
      identical = original.equals(current);
      after = identical ? before : utf8.decode(current);
    } catch (error) {
      return unknown(
        error.code === "ERR_ENCODING_INVALID_ENCODED_DATA"
          ? version + "正文不是有效的 UTF-8"
          : "无法读取" + version + "正文",
      );
    }
    let oldImages, newImages;
    try {
      // Identical snapshots may both predate the current reader contract.
      const a = parseSubmission(before);
      oldImages = parseFigures(before);
      const oldExcerpts = parseExcerpts(before, oldImages, {historical: previous[id] === path});
      row.excerpts = oldExcerpts.length;
      newImages = identical ? oldImages : parseFigures(after);
      if (!identical) {
        const b = parseSubmission(after);
        if (JSON.stringify(oldExcerpts) !== JSON.stringify(parseExcerpts(after, newImages, {historical: previous[id] === path})))
          row.changes.push("证据摘抄");
        for (const k of Object.keys(a)) if (a[k] !== b[k]) row.changes.push(k);
        if (JSON.stringify(oldImages) !== JSON.stringify(newImages))
          row.changes.push("配图说明、步骤或路径");
        if (!row.changes.length) row.changes.push("其他 Markdown 差异");
      }
    } catch {
      return unknown("无法按当前规约解析正文、配图或必填摘抄");
    }
    // A figure can be replaced without a single byte changing in Markdown.
    const oldPaths = new Set(oldImages.map((f) => f.path));
    const newPaths = new Set(newImages.map((f) => f.path));
    for (const picture of new Set([...oldPaths, ...newPaths])) {
      const file = posix.join(posix.dirname(path), picture);
      const imageId = (revision) => {
        const line = git(
          "--literal-pathspecs",
          "ls-tree",
          "-z",
          revision,
          "--",
          file,
        );
        const oid = /^100(?:644|755) blob ([a-f0-9]+)\t/.exec(line)?.[1];
        if (!oid || verifiedImages.has(oid)) return oid;
        // A truncated loose object may still have a readable type header.
        // Stream the entire blob once per audit without buffering image data.
        if (git("cat-file", "-t", oid).trim() !== "blob") return;
        execFileSync("git", ["-C", root, "cat-file", "blob", oid], {
          stdio: ["ignore", "ignore", "pipe"],
          env,
        });
        verifiedImages.add(oid);
        return oid;
      };
      let a, b;
      try {
        a = oldPaths.has(picture) && imageId(pinned.oid);
        b = newPaths.has(picture) && imageId(head);
      } catch {
        return unknown("无法读取配图对象 " + picture);
      }
      if (a === undefined || b === undefined)
        return unknown("配图缺失或不是普通文件 " + picture);
      if (a && b && a !== b) row.changes.push("配图内容 " + picture);
    }
    return { ...row, status: row.changes.length ? "changed" : "same" };
  });
  const counts = { same: 0, changed: 0, uncertain: 0 };
  for (const r of rows) counts[r.status]++;
  return { snapshot: head, counts, rows };
}

function plain(value) {
  return String(value).replace(/[\p{Cc}\p{Bidi_Control}\u2028\u2029]/gu, "?");
}

if (
  import.meta.main ??
  (process.argv[1] &&
    existsSync(process.argv[1]) &&
    realpathSync(process.argv[1]) === realpathSync(import.meta.filename))
) {
  try {
    const { values } = parseArgs({
      options: { ref: { type: "string" }, json: { type: "boolean" } },
    });
    const report = auditReaders(
      realpathSync(import.meta.dirname + "/.."),
      values.ref,
    );
    if (values.json) console.log(JSON.stringify(report, null, 2));
    else {
      const { same, changed, uncertain } = report.counts;
      console.log(
        "快照",
        report.snapshot,
        "· 一致",
        same,
        "· 有变化",
        changed,
        "· 待确认",
        uncertain,
      );
      for (const r of report.rows)
        if (r.status !== "same")
          console.log(
            "%s",
            [
              plain(r.id),
              plain(r.caseId ?? "—"),
              plain(r.path),
              r.pinned ?? "—",
              plain([r.reason, ...r.changes].filter(Boolean).join("、")),
            ].join(" "),
          );
    }
  } catch (error) {
    console.error("读者卡对账失败 %s", plain(error.message));
    process.exitCode = 1;
  }
}
