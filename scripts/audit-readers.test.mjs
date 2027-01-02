import test from "node:test";
import assert from "node:assert/strict";
import { randomBytes } from "node:crypto";
import { execFileSync, spawnSync } from "node:child_process";
import {
  chmodSync,
  copyFileSync,
  mkdtempSync,
  mkdirSync,
  writeFileSync,
  rmSync,
  symlinkSync,
  truncateSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { auditReaders } from "./audit-readers.mjs";
import { fields } from "../src/submission.mjs";

function fixture(t) {
  const tmp = mkdtempSync(join(tmpdir(), "reader-audit-"));
  t.after(() => rmSync(tmp, { recursive: true, force: true }));
  const dir = join(tmp, "repo");
  mkdirSync(dir);
  const git = (...args) =>
    execFileSync("git", ["-C", dir, ...args], { encoding: "utf8" }).trim();
  git("init", "-q");
  const commit = () => {
    git("add", ".");
    git(
      "-c",
      "user.name=Test",
      "-c",
      "user.email=test@example.org",
      "-c",
      "commit.gpgsign=false",
      "commit",
      "-qm",
      "snapshot",
    );
    return git("rev-parse", "HEAD");
  };
  const doc = "submissions/example/README.md",
    image = "submissions/example/evidence/a.png";
  mkdirSync(join(dir, "submissions/example/evidence"), { recursive: true });
  mkdirSync(join(dir, "data/evidence"), { recursive: true });
  const write = (file, value) => writeFileSync(join(dir, file), value);
  const md =
    fields
      .map(
        ([k]) =>
          "## " +
          k +
          "\n\n" +
          (k === "来源定位" ? "https://example.org/ 表一" : k + "内容"),
      )
      .join("\n\n") + "\n\n## 证据摘抄\n\n### 原文 · 文本\n来源 https://example.org/paper\n定位 v1 表 1\n批注 核对两轮的分母\n~~~\n两轮⟦平均⟧\n~~~\n\n" + "\n\n## 互动配图\n\n![原说法 · 图一](evidence/a.png)";
  write(doc, md);
  write(image, "one");
  const pinned = commit();
  const register = (sha, path = doc) => {
    const materials =
      "https://github.com/stlin256/paper-broadside/blob/" + sha + "/" + doc;
    write(
      "data/evidence/example.json",
      JSON.stringify({
        id: "EVID-000001",
        caseId: "PIR-2026-000001",
        materials,
      }),
    );
    write("data/reader-sources.json", JSON.stringify({ "EVID-000001": path }));
    return commit();
  };
  const initial = register(pinned);
  return { dir, doc, md, image, initial, pinned, write, commit, register, git };
}
test("只读取提交，正文未改也发现同路径图片被替换，旧 ref 可重查", (t) => {
  const { dir, image, initial, write, commit } = fixture(t);
  write(image, "two");
  assert.equal(auditReaders(dir).counts.same, 1);
  commit();
  assert.deepEqual(auditReaders(dir).rows[0].changes, [
    "配图内容 evidence/a.png",
  ]);
  assert.equal(auditReaders(dir, initial).counts.same, 1);
});
test("拆分正文、来源和配图说明的改动，缺图转为待确认", (t) => {
  const { dir, doc, md, write, commit } = fixture(t);
  write(
    doc,
    md
      .replace("原说法内容", "修订说明")
      .replace("表一", "表二")
      .replace("图一", "图二"),
  );
  commit();
  assert.deepEqual(auditReaders(dir).rows[0].changes, [
    "原说法",
    "来源定位",
    "配图说明、步骤或路径",
  ]);
  write(doc, md.replace("a.png", "b.png"));
  commit();
  assert.match(auditReaders(dir).rows[0].reason, /配图缺失/);
});
test("缺少固定历史和映射错位不标成一致，错误 ref 直接失败", (t) => {
  const { dir, pinned, register } = fixture(t);
  register("a".repeat(40));
  assert.equal(auditReaders(dir).counts.uncertain, 1);
  register(pinned, "submissions/another.md");
  assert.match(auditReaders(dir).rows[0].reason, /路径/);
  assert.throws(() => auditReaders(dir, "unknown-ref"));
});
test("固定版与当前版正文相同但缺少必填区块时仍待确认", (t) => {
  const { dir, doc, md, write, commit, register } = fixture(t);
  write(doc, md.replace("## 动手核对", "## 旧版操作说明"));
  register(commit());
  const [row] = auditReaders(dir).rows;
  assert.equal(row.status, "uncertain");
  assert.match(row.reason, /无法按当前规约解析/);
});

test("非法 UTF-8 只使对应版本待确认，不把替换字符当成原始内容", (t) => {
  const { dir, doc, md, write, commit, register } = fixture(t);
  const [prefix, suffix] = md.split("原说法内容");
  const bad = (byte) =>
    Buffer.concat([
      Buffer.from(prefix),
      Buffer.from([byte]),
      Buffer.from(suffix),
    ]);
  write(doc, bad(0xff));
  const first = commit();
  const currentBad = auditReaders(dir);
  register(first);
  const sameBad = auditReaders(dir);
  write(doc, bad(0xfe));
  commit();
  const [row] = auditReaders(dir).rows;
  assert.equal(row.status, "uncertain");
  assert.match(row.reason, /固定.*UTF-8/);
  assert.match(currentBad.rows[0].reason, /当前.*UTF-8/);
  assert.equal(sameBad.rows[0].status, "uncertain");
  write(doc, prefix + "\uFFFD" + suffix);
  register(commit());
  assert.equal(auditReaders(dir).rows[0].status, "same");
});

test("材料链接只接受 commit 对象，不能用同一棵 tree 充当固定提交", (t) => {
  const { dir, git, pinned, register } = fixture(t);
  register(git("rev-parse", pinned + "^{tree}"));
  const [row] = auditReaders(dir).rows;
  assert.equal(row.status, "uncertain");
  assert.match(row.reason, /commit/);
});

test("多条证据共用正文时分别看固定版本，历史配图子树损坏不影响其他行", (t) => {
  const { dir, git, doc, image, pinned, write, commit } = fixture(t);
  write(image, "two");
  const current = commit();
  const base = "https://github.com/stlin256/paper-broadside/blob/";
  write(
    "data/evidence/other.json",
    JSON.stringify({
      id: "EVID-000002",
      caseId: "PIR-2026-000002",
      materials: base + current + "/" + doc,
    }),
  );
  write(
    "data/reader-sources.json",
    JSON.stringify({
      "EVID-000001": doc,
      "EVID-000002": doc,
    }),
  );
  commit();
  const before = auditReaders(dir);
  assert.deepEqual(
    before.rows.map((r) => [r.pinned, r.status]),
    [
      [pinned, "changed"],
      [current, "same"],
    ],
  );
  // Remove the old blob first (ls-tree still returns its ID), then its subtree.
  for (const path of [image, "submissions/example/evidence"]) {
    const oid = git("rev-parse", pinned + ":" + path);
    rmSync(join(dir, ".git/objects", oid.slice(0, 2), oid.slice(2)));
    const after = auditReaders(dir);
    assert.deepEqual(after.counts, { same: 1, changed: 0, uncertain: 1 });
    assert.match(after.rows[0].reason, /配图/);
    assert.deepEqual(after.rows[1], before.rows[1]);
  }
});

test("配图对象头可读但内容截断时，不能凭相同的 OID 判为一致", (t) => {
  const { dir, git, image, write, commit, register } = fixture(t);
  write(image, randomBytes(64 * 1024));
  const pinned = commit();
  register(pinned);
  assert.equal(auditReaders(dir).counts.same, 1);
  const oid = git("rev-parse", pinned + ":" + image);
  const blob = join(dir, ".git/objects", oid.slice(0, 2), oid.slice(2));
  chmodSync(blob, 0o600);
  truncateSync(blob, 200);
  assert.equal(git("cat-file", "-t", oid), "blob");
  const [row] = auditReaders(dir).rows;
  assert.equal(row.status, "uncertain");
  assert.match(row.reason, /无法读取配图对象/);
});

test("忽略本地 git replace 替换对象，避免伪造固定快照一致", (t) => {
  const { dir, git, doc, md, image, pinned, write, commit } = fixture(t);
  const envWithReplace = { ...process.env };
  delete envWithReplace.GIT_NO_REPLACE_OBJECTS;
  const gitWithReplace = (...args) =>
    execFileSync("git", ["-C", dir, ...args], {
      encoding: "utf8",
      env: envWithReplace,
    }).trim();
  const oldDocBlob = git("rev-parse", pinned + ":" + doc);
  write(doc, md.replace("原说法内容", "已修改内容"));
  write(image, "two");
  const current = commit();
  const newDocBlob = git("rev-parse", current + ":" + doc);
  git("replace", oldDocBlob, newDocBlob);
  assert.match(gitWithReplace("cat-file", "blob", oldDocBlob), /已修改内容/);
  assert.deepEqual(auditReaders(dir).rows[0].changes, [
    "原说法",
    "配图内容 evidence/a.png",
  ]);
  git("replace", "-d", oldDocBlob);
  git("replace", pinned, current);
  // Without GIT_NO_REPLACE_OBJECTS=1, Git reads the replaced commit instead.
  assert.equal(gitWithReplace("cat-file", "blob", pinned + ":" + image), "two");
  assert.deepEqual(auditReaders(dir).rows[0].changes, [
    "原说法",
    "配图内容 evidence/a.png",
  ]);
});

test("符号链接 CLI 与 JSON 使用同一快照，缺登记表、错误 ref 和无效参数返回 1", (t) => {
  const { dir, doc, md, initial, register, git, commit, write, pinned } =
    fixture(t);
  write(doc, md.replace("原说法内容", "新说法").replace("a.png", "b.png"));
  write(
    "data/reader-sources.json",
    JSON.stringify({
      "EVID-000001": doc,
      "%s %c": "one\ntwo\u202Ethree",
    }),
  );
  const partial = commit();
  const uncertain = register("a".repeat(40));
  write("data/evidence/duplicate.json", JSON.stringify({ id: "EVID-000001" }));
  const duplicate = commit();
  git("rm", "-qr", "data/evidence");
  const missing = commit();
  // Install only the CLI and its local modules. The caller's cwd is a different repo.
  for (const folder of ["scripts", "src"]) mkdirSync(join(dir, folder));
  for (const file of [
    "scripts/audit-readers.mjs",
    "scripts/audit-registrations.mjs",
    "scripts/audit-pr-history.mjs",
    "src/submission.mjs",
    "src/figures.mjs",
    "src/excerpts.mjs",
    "scripts/excerpt-policy.mjs",
  ])
    copyFileSync(join(import.meta.dirname, "..", file), join(dir, file));
  const link = join(dir, "..", "linked checkout");
  symlinkSync(dir, link, "junction");
  const run = (...args) =>
    spawnSync(
      process.execPath,
      [join(link, "scripts/audit-readers.mjs"), ...args],
      { encoding: "utf8" },
    );
  const plain = run("--ref", initial);
  assert.equal(plain.status, 0, plain.stderr);
  assert.match(plain.stdout, /一致 1/);
  const mixed = run("--ref", partial);
  assert.equal(mixed.status, 0, mixed.stderr);
  const lines = mixed.stdout.trim().split(/\r?\n/);
  assert.equal(lines.length, 3);
  assert.match(lines[1], /配图缺失/);
  assert.match(lines[1], /原说法/);
  assert.match(lines[2], /^%s %c — one\?two\?three /);
  const report = run("--ref", uncertain, "--json");
  assert.equal(report.status, 0, report.stderr);
  assert.equal(report.stderr, "");
  const parsed = JSON.parse(report.stdout);
  assert.equal(parsed.snapshot, uncertain);
  assert.equal(parsed.rows[0].status, "uncertain");
  for (const args of [
    ["--invalid"],
    ["--ref", "unknown-ref"],
    ["--ref", missing],
    ["--ref", duplicate],
    ["--ref", pinned],
  ]) {
    const bad = run("--json", ...args);
    assert.equal(bad.status, 1, args.join(" "));
    assert.equal(bad.stdout, "");
    assert.match(bad.stderr, /读者卡对账失败/);
  }
});
