import test from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import {
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import {
  decodeTextBytes,
  describe,
  fileType,
  githubBlob,
  resolveAttachmentLink,
} from "../src/attachments.mjs";
import { highlight } from "../src/highlight.mjs";
import { readText } from "../src/preview.mjs";
import { loadSnapshots, snapshotRef, snapshots } from "../src/snapshots.mjs";

test("附件类型识别覆盖无后缀 arXiv PDF、sha256 与 ipynb，并校验 UTF-16 BOM / 无 BOM / 截断边界", async () => {
  const arxivPdf = describe("https://arxiv.org/pdf/2406.01574v6#page=14");
  assert.equal(arxivPdf.kind, "pdf");
  assert.equal(arxivPdf.ext, "pdf");
  assert.equal(
    describe("https://export.arxiv.org/pdf/hep-th/9901001v1").kind,
    "pdf",
  );
  assert.equal(describe("https://arxiv.org/abs/2406.01574v6").kind, "link");
  assert.deepEqual(fileType("manifest.sha256"), {
    ext: "sha256",
    kind: "text",
  });
  assert.deepEqual(fileType("mvbench.ipynb"), { ext: "ipynb", kind: "text" });
  assert.match(highlight('{"cells": []}', "ipynb"), /class="hljs-/);

  const utf16le = new Uint8Array([
    0xff, 0xfe, 0x4f, 0x00, 0x4b, 0x00, 0x2d, 0x4e,
  ]);
  assert.equal(decodeTextBytes(utf16le), "OK中");
  const utf16be = new Uint8Array([
    0xfe, 0xff, 0x00, 0x4f, 0x00, 0x4b, 0x4e, 0x2d,
  ]);
  assert.equal(decodeTextBytes(utf16be), "OK中");
  const utf8Bom = new Uint8Array([0xef, 0xbb, 0xbf, 0x68, 0x69]);
  assert.equal(decodeTextBytes(utf8Bom), "hi");

  // Strict mode rejects invalid UTF-8, BOM-less UTF-16LE/BE, embedded U+0000 in UTF-16LE/BE, and truncated UTF-16LE/BE streams.
  const bomlessUtf16Le = new Uint8Array([0x4f, 0x00, 0x4b, 0x00]);
  const bomlessUtf16Be = new Uint8Array([0x00, 0x4f, 0x00, 0x4b]);
  const nulInUtf16Le = new Uint8Array([
    0xff, 0xfe, 0x4f, 0x00, 0x00, 0x00, 0x4b, 0x00,
  ]);
  const nulInUtf16Be = new Uint8Array([
    0xfe, 0xff, 0x00, 0x4f, 0x00, 0x00, 0x00, 0x4b,
  ]);
  const truncatedLe = utf16le.slice(0, utf16le.length - 1);
  const truncatedBe = utf16be.slice(0, utf16be.length - 1);
  const invalidUtf8 = new Uint8Array([0xc3, 0x28]);
  for (const bad of [
    bomlessUtf16Le,
    bomlessUtf16Be,
    nulInUtf16Le,
    nulInUtf16Be,
    truncatedLe,
    truncatedBe,
    invalidUtf8,
  ]) {
    assert.throws(() => decodeTextBytes(bad, { fatal: true }));
    assert.equal(typeof decodeTextBytes(bad, { fatal: false }), "string");
  }

  // Local and streamed remote UTF-16LE files decode without NUL bytes.
  assert.equal(
    await readText({ local: new File([utf16le], "verify_output.txt") }),
    "OK中",
  );
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () =>
    new Response(utf16le, {
      status: 200,
      headers: { "content-type": "text/plain" },
    });
  try {
    assert.equal(
      await readText({ raw: "https://example.org/verify_output.txt" }),
      "OK中",
    );
  } finally {
    globalThis.fetch = originalFetch;
  }

  const readerSrc = readFileSync("src/reader.ts", "utf8");
  assert(readerSrc.includes('"image/jpeg"'));
});

test("GitHub /blob/ 解析大小写一致，且附件链接仅在唯一且不破坏锚点定位时接管", () => {
  const sha = "A".repeat(40);
  const validUrl =
    "https://github.com/stlin256/Paper-Broadside/blob/" +
    sha +
    "/submissions/demo/check.py#L1-L5";
  assert.equal(
    snapshotRef(validUrl),
    "a".repeat(40) + ":submissions/demo/check.py",
  );
  assert.deepEqual(githubBlob(validUrl), {
    repo: "stlin256/Paper-Broadside",
    rest: sha + "/submissions/demo/check.py",
  });

  // Uppercase /BLOB/ must be rejected consistently across githubBlob, describe, and snapshotRef.
  const upperBlobUrl =
    "https://github.com/stlin256/paper-broadside/BLOB/" +
    sha +
    "/submissions/demo/check.py";
  assert.equal(githubBlob(upperBlobUrl), undefined);
  assert.equal(snapshotRef(upperBlobUrl), undefined);
  assert.equal(describe(upperBlobUrl).raw, upperBlobUrl);

  for (const bad of [
    "https://github.com/other/paper-broadside/blob/" +
      sha +
      "/submissions/a.md",
    "https://user:pass@github.com/stlin256/paper-broadside/blob/" +
      sha +
      "/submissions/a.md",
    "https://github.com/stlin256/paper-broadside/blob/" + sha + "/src/lib.ts",
    "https://github.com/stlin256/paper-broadside/blob/" +
      sha +
      "/submissions/../README.md",
    "https://github.com/stlin256/paper-broadside/blob/" +
      sha +
      "/submissions/a%0Ab.md",
    "https://github.com/stlin256/paper-broadside/blob/" +
      sha +
      "/SUBMISSIONS/a.md",
  ]) {
    assert.equal(snapshotRef(bad), undefined, bad);
  }

  // Local Markdown relative link: unique basename hijacks; duplicate basename does NOT hijack; exact path hijacks.
  const localUnique = [{ name: "check.py" }, { name: "notes.md" }];
  assert.deepEqual(
    resolveAttachmentLink(localUnique, localUnique[1], "evidence/check.py"),
    { kind: "select", index: 0 },
  );
  const localAmbiguous = [
    { name: "a/report.csv" },
    { name: "b/report.csv" },
    { name: "README.md" },
  ];
  assert.deepEqual(
    resolveAttachmentLink(
      localAmbiguous,
      localAmbiguous[2],
      "evidence/report.csv",
    ),
    { kind: "strip" },
  );
  assert.deepEqual(
    resolveAttachmentLink(localAmbiguous, localAmbiguous[2], "b/report.csv"),
    { kind: "select", index: 1 },
  );

  // Remote Markdown links: exact URL (including anchor) hijacks; different #L/#page anchor stays external; bare URL hijacks only when unique.
  const remoteFiles = [
    {
      name: "README.md",
      url:
        "https://github.com/stlin256/paper-broadside/blob/" +
        sha +
        "/submissions/demo/README.md",
    },
    {
      name: "check.py",
      url:
        "https://github.com/stlin256/paper-broadside/blob/" +
        sha +
        "/submissions/demo/check.py#L1-L5",
    },
    {
      name: "2406.01574v6",
      url: "https://arxiv.org/pdf/2406.01574v6",
    },
  ];
  assert.deepEqual(
    resolveAttachmentLink(remoteFiles, remoteFiles[0], "check.py#L1-L5"),
    { kind: "select", index: 1, href: remoteFiles[1].url },
  );
  assert.deepEqual(
    resolveAttachmentLink(remoteFiles, remoteFiles[0], "check.py#L20-L30"),
    {
      kind: "external",
      href:
        "https://github.com/stlin256/paper-broadside/blob/" +
        sha +
        "/submissions/demo/check.py#L20-L30",
    },
  );
  assert.deepEqual(
    resolveAttachmentLink(remoteFiles, remoteFiles[0], "check.py"),
    {
      kind: "select",
      index: 1,
      href:
        "https://github.com/stlin256/paper-broadside/blob/" +
        sha +
        "/submissions/demo/check.py",
    },
  );
  assert.deepEqual(
    resolveAttachmentLink(
      remoteFiles,
      remoteFiles[0],
      "https://arxiv.org/pdf/2406.01574v6#page=14",
    ),
    {
      kind: "external",
      href: "https://arxiv.org/pdf/2406.01574v6#page=14",
    },
  );
  // Exact PDF match with #page=12: describe() preserves #page=12 on GitHub raw PDF so preview retains page;
  // if a PDF attachment's raw URL strips the fragment, resolveAttachmentLink falls back to external link.
  const ghPdfUrl =
    "https://github.com/stlin256/paper-broadside/blob/" +
    sha +
    "/submissions/demo/file.pdf#page=12";
  const ghPdfDesc = describe(ghPdfUrl);
  assert.equal(
    ghPdfDesc.raw,
    "https://raw.githubusercontent.com/stlin256/paper-broadside/" +
      sha +
      "/submissions/demo/file.pdf#page=12",
  );
  const exactPdfFiles = [
    remoteFiles[0],
    { url: ghPdfUrl, ...ghPdfDesc },
    {
      name: "stripped.pdf",
      kind: "pdf",
      url: "https://example.org/stripped.pdf#page=12",
      raw: "https://example.org/stripped.pdf",
    },
    {
      name: "notes.md",
      kind: "text",
      ext: "md",
      url: "https://example.org/notes.md#section-2",
      raw: "https://example.org/notes.md",
    },
  ];
  assert.deepEqual(
    resolveAttachmentLink(exactPdfFiles, exactPdfFiles[0], "file.pdf#page=12"),
    { kind: "select", index: 1, href: ghPdfUrl },
  );
  assert.deepEqual(
    resolveAttachmentLink(
      exactPdfFiles,
      exactPdfFiles[0],
      "https://example.org/stripped.pdf#page=12",
    ),
    { kind: "external", href: "https://example.org/stripped.pdf#page=12" },
  );
  assert.deepEqual(
    resolveAttachmentLink(
      exactPdfFiles,
      exactPdfFiles[0],
      "https://example.org/notes.md#section-2",
    ),
    { kind: "external", href: "https://example.org/notes.md#section-2" },
  );
  assert.deepEqual(
    resolveAttachmentLink(remoteFiles, remoteFiles[0], "javascript:alert(1)"),
    { kind: "strip" },
  );
});

test("附件快照批处理在独立临时 Git 仓库中覆盖分批、UTF-16、超限、缺失对象与异常字节降级", () => {
  const repoDir = mkdtempSync(join(tmpdir(), "pb-snapshots-fixture-"));
  const git = (args) =>
    execFileSync("git", args, {
      cwd: repoDir,
      encoding: "utf8",
      windowsHide: true,
    });
  try {
    git(["init", "-q"]);
    git(["config", "user.name", "Fixture"]);
    git(["config", "user.email", "fixture@example.org"]);

    const sub = join(repoDir, "submissions", "demo", "evidence");
    mkdirSync(sub, { recursive: true });
    writeFileSync(join(sub, "check.py"), "print('ok')\n", "utf8");
    writeFileSync(
      join(sub, "verify_le.txt"),
      new Uint8Array([0xff, 0xfe, 0x4f, 0x00, 0x4b, 0x00, 0x2d, 0x4e]),
    );
    writeFileSync(
      join(sub, "verify_be.txt"),
      new Uint8Array([0xfe, 0xff, 0x00, 0x4f, 0x00, 0x4b, 0x4e, 0x2d]),
    );
    writeFileSync(join(sub, "manifest.sha256"), "deadbeef  file.bin\n", "utf8");
    writeFileSync(join(sub, "nb.ipynb"), '{"cells":[]}\n', "utf8");
    writeFileSync(join(sub, "oversized.csv"), "a".repeat(1024 * 1024 + 32));
    writeFileSync(
      join(sub, "bomless.txt"),
      new Uint8Array([0x4f, 0x00, 0x4b, 0x00]),
    );
    writeFileSync(
      join(sub, "nul_le.txt"),
      new Uint8Array([0xff, 0xfe, 0x4f, 0x00, 0x00, 0x00, 0x4b, 0x00]),
    );
    writeFileSync(
      join(sub, "nul_be.txt"),
      new Uint8Array([0xfe, 0xff, 0x00, 0x4f, 0x00, 0x00, 0x00, 0x4b]),
    );
    writeFileSync(
      join(sub, "truncated.txt"),
      new Uint8Array([0xff, 0xfe, 0x4f, 0x00, 0x4b]),
    );
    writeFileSync(join(sub, "invalid.txt"), new Uint8Array([0xc3, 0x28]));

    git(["add", "submissions"]);
    git(["commit", "-q", "-m", "fixture"]);
    const sha = git(["rev-parse", "HEAD"]).trim();
    const missingSha = "0".repeat(40);
    const urlFor = (file, commit = sha, blobSeg = "blob") =>
      `https://github.com/stlin256/paper-broadside/${blobSeg}/${commit}/submissions/demo/evidence/${file}`;

    const fixtureEvidence = [
      {
        id: "EVID-900001",
        code: urlFor("check.py"),
        attachments: [
          { label: "LE", url: urlFor("verify_le.txt") },
          { label: "BE", url: urlFor("verify_be.txt") },
          { label: "SHA", url: urlFor("manifest.sha256") },
          { label: "IPYNB", url: urlFor("nb.ipynb") },
          { label: "BIG", url: urlFor("oversized.csv") },
          { label: "BOMLESS", url: urlFor("bomless.txt") },
          { label: "NUL_LE", url: urlFor("nul_le.txt") },
          { label: "NUL_BE", url: urlFor("nul_be.txt") },
          { label: "TRUNC", url: urlFor("truncated.txt") },
          { label: "BADUTF8", url: urlFor("invalid.txt") },
          { label: "MISSING", url: urlFor("check.py", missingSha) },
          { label: "UPPERBLOB", url: urlFor("check.py", sha, "BLOB") },
        ],
      },
    ];

    const batched = loadSnapshots(fixtureEvidence, { cwd: repoDir });
    const chunked = loadSnapshots(fixtureEvidence, {
      cwd: repoDir,
      batchByteBudget: 32,
    });
    assert.deepEqual([...chunked.entries()], [...batched.entries()]);
    assert.equal(batched.size, 5);
    assert.equal(batched.get(urlFor("check.py"))?.text, "print('ok')\n");
    assert.equal(batched.get(urlFor("verify_le.txt"))?.text, "OK中");
    assert.equal(batched.get(urlFor("verify_be.txt"))?.text, "OK中");
    assert.equal(
      batched.get(urlFor("manifest.sha256"))?.text,
      "deadbeef  file.bin\n",
    );
    assert.equal(batched.get(urlFor("nb.ipynb"))?.text, '{"cells":[]}\n');
    for (const [url, entry] of batched) {
      assert(!entry.text.includes("\u0000"), url + " 不应包含 NUL 字节");
    }
    for (const skipped of [
      urlFor("oversized.csv"),
      urlFor("bomless.txt"),
      urlFor("nul_le.txt"),
      urlFor("nul_be.txt"),
      urlFor("truncated.txt"),
      urlFor("invalid.txt"),
      urlFor("check.py", missingSha),
      urlFor("check.py", sha, "BLOB"),
    ]) {
      assert.equal(
        batched.has(skipped),
        false,
        skipped + " 应跳过快照回退原链",
      );
    }
    assert(snapshots instanceof Map);
  } finally {
    rmSync(repoDir, { recursive: true, force: true });
  }
});
