import test from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import {
  mkdtempSync,
  readdirSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

test("npm test 执行原测试入口及 scripts 下的独立测试", () => {
  const pkg = JSON.parse(readFileSync("package.json", "utf8"));
  assert.equal(
    pkg.scripts?.test,
    'node --test scripts/test.mjs "scripts/*.test.mjs" && node scripts/check.mjs',
  );
  // 与 npm test 的显式入口及 glob 保持一致，避免 helper 被误运行。
  const testPattern = /^(?:test|.*\.test)\.mjs$/;
  const matched = readdirSync("scripts", { withFileTypes: true })
    .filter((entry) => entry.isFile() && testPattern.test(entry.name))
    .map((entry) => entry.name)
    .sort();
  assert(matched.includes("test.mjs"));
  assert(matched.includes("audit-registrations.test.mjs"));
  assert(matched.includes("test-discovery.test.mjs"));
  for (const name of matched) {
    assert(
      name === "test.mjs" || name.endsWith(".test.mjs"),
      "scripts/ 下意外命中测试模式的非 *.test.mjs 文件：" + name,
    );
  }
});

test("显式入口和 glob 自动发现新增 *.test.mjs 并忽略辅助脚本", () => {
  const dir = mkdtempSync(join(tmpdir(), "pb-test-discovery-"));
  try {
    writeFileSync(
      join(dir, "test.mjs"),
      'import test from "node:test";\ntest("base-suite", () => {});\n',
    );
    writeFileSync(
      join(dir, "feature.test.mjs"),
      'import test from "node:test";\ntest("standalone-feature-suite", () => {});\n',
    );
    writeFileSync(
      join(dir, "helper.mjs"),
      'throw new Error("helper module must not be executed as a test");\n',
    );
    writeFileSync(
      join(dir, "test-helper.mjs"),
      'throw new Error("test-prefixed helper must not be executed as a test");\n',
    );
    const env = { ...process.env };
    delete env.NODE_TEST_CONTEXT;
    const out = execFileSync(
      process.execPath,
      ["--test", "--test-reporter=spec", "test.mjs", "*.test.mjs"],
      { cwd: dir, encoding: "utf8", env, windowsHide: true },
    );
    assert.match(out, /base-suite/);
    assert.match(out, /standalone-feature-suite/);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
