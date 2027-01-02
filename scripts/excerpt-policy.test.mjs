import test from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { tmpdir } from "node:os";
import { unchanged, baselineJson, baseline } from "./excerpt-policy.mjs";
import { parseExcerpts } from "../src/excerpts.mjs";

function fixture(t) {
  const dir = mkdtempSync(join(tmpdir(), "pb-excerpt-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const git = (...args) => execFileSync("git", ["-C", dir, ...args]);
  git("init", "-q");
  git("config", "core.autocrlf", "true");
  git("config", "core.safecrlf", "false");
  const main = "submissions/example/README.md";
  const attachment = "submissions/example/evidence/图 1.bin";
  const single = "submissions/old.md";
  const log = "submissions/example/evidence/result.txt";
  mkdirSync(join(dir, "submissions/example/evidence"), { recursive: true });
  const write = (path, content) => writeFileSync(join(dir, path), content);
  write(main, "正文\n");
  write(single, "旧稿\n");
  write(log, "保存时已有 CRLF\r\n");
  write(attachment, Buffer.from([0, 13, 10]));
  const paths = new Set([main, attachment, single, log]);
  const previous = new Map(
    [...paths].map((path) => [
      path,
      git("hash-object", "--no-filters", path).toString().trim(),
    ]),
  );
  const check = () => unchanged(paths, previous, dir);
  return { main, single, attachment, paths, check, write, git };
}

test("Git 按路径转换文本换行，保留原生 CRLF 文件，不忽略正文或二进制差异", (t) => {
  const { main, single, attachment, write, check, git } = fixture(t);
  const all = new Set([main, single]);
  assert.deepEqual(check(), all);
  write(main, "正文\r\n");
  write(single, "旧稿\r\n");
  assert.deepEqual(check(), all);
  write(main, "改文\r\n");
  assert.deepEqual(check(), new Set([single]));
  write(main, "正文\r\n");
  write(attachment, Buffer.from([0, 10]));
  assert.deepEqual(check(), new Set([single]));
  // With autocrlf off, only paths assigned the text attribute should match.
  write(attachment, Buffer.from([0, 13, 10]));
  git("config", "core.autocrlf", "false");
  write(".gitattributes", "README.md text\nold.md -text\n");
  assert.deepEqual(check(), new Set([main]));
});

test("新增、删除、改名或替换附件只取消所属稿件的历史例外", (t) => {
  const { paths, main, attachment, single, check, write } = fixture(t);
  const old = new Set([single]);
  const extra = "submissions/example/evidence/new.csv";
  write(extra, "1\n");
  paths.add(extra);
  assert.deepEqual(check(), old);
  paths.delete(attachment);
  assert.deepEqual(check(), old);
  paths.delete(extra);
  assert.deepEqual(check(), old);
  paths.add(attachment);
  const fresh = "submissions/new.md";
  write(fresh, "新稿\n");
  paths.add(fresh);
  assert.deepEqual(check(), new Set([main, single]));
  assert.throws(
    () => parseExcerpts("新稿", [], { historical: check().has(fresh) }),
    /摘抄/,
  );
});

test("生效前投稿及同一版的读者卡映射均存在于基线", () => {
  const mapping = baselineJson("data/reader-sources.json");
  const file = "submissions/officebench-excel-substring/README.md";
  assert.equal(mapping["EVID-000280"], file);
  const original = execFileSync(
    "git",
    ["cat-file", "blob", baseline + ":" + file],
    { encoding: "utf8" },
  );
  assert.deepEqual(parseExcerpts(original, [], { historical: true }), []);
  assert.throws(() => parseExcerpts(original, []), /摘抄/);
});
