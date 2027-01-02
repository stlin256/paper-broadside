import test from "node:test";
import assert from "node:assert/strict";
import { gateState, mask, scanFiles, scanText } from "../src/sensitive.mjs";

test("投稿预检避免含 @ 凭据与密钥文件名明文泄露，覆盖认证头与 UTF-16 附件", async () => {
  // 1) Credentials containing @ must not leak everything after @, even if shaped like an email.
  const credFindings = scanText('password = "admin@SuperSecret.Pass"', "正文");
  const credHit = credFindings.find((f) => f.id === "credential");
  assert(credHit);
  assert.equal(credHit.preview, "ad***ss");
  assert(
    credFindings.every((f) => !f.preview.includes("SuperSecret")),
    "邮箱规则不得从凭据赋值中回显 @ 后的明文",
  );
  assert.equal(mask("user@SuperSecretPass12345"), "us***45");
  assert.equal(mask("alice@example.org"), "a***@example.org");

  // 2) Secret filenames must stay masked in content findings, oversized notes, non-text notes and read-error notes.
  const secret = "sk-abcdefghijklmnopqrstuvwxyz012345";
  const secretTxt = new File(["contact alice@example.org"], secret + ".txt");
  const secretPdf = new File(["pdf"], secret + ".pdf");
  const secretBig = new File(
    [new Uint8Array(1024 * 1024 + 1)],
    secret + ".log",
  );
  const report = await scanFiles([
    { file: secretTxt },
    { file: secretPdf },
    { file: secretBig },
    {
      file: {
        name: secret + ".md",
        size: 10,
        text: async () => {
          throw new Error("boom");
        },
      },
    },
  ]);
  for (const f of report.findings) {
    assert(!f.where.includes(secret), "finding.where 不应泄露密钥文件名");
  }
  assert.equal(report.notes.length, 3);
  for (const note of report.notes) {
    assert(!note.includes(secret), "notes 不应泄露密钥文件名");
    assert(note.includes("sk***45"), "notes 应保留脱敏后的文件名");
  }

  // 3) Authorization Bearer / Basic headers are caught; git@github.com SSH URL is not flagged as email.
  const bearer = scanText(
    "Authorization: Bearer AbCdEfGhIjKlMnOpQrStUvWxYz",
    "正文",
  );
  assert(bearer.some((f) => f.id === "auth-header" && f.level === "block"));
  const basic = scanText(
    '{"Authorization": "Basic dXNlcjpwYXNzMTIzNDU2Nzg5"}',
    "正文",
  );
  assert(basic.some((f) => f.id === "auth-header" && f.level === "block"));
  assert.deepEqual(
    scanText("git clone git@github.com:stlin256/paper-broadside.git", "正文"),
    [],
  );

  // 4) UTF-16LE BOM text attachments (e.g. Windows PowerShell logs) are decoded before scanning.
  const line = "token = " + secret;
  const utf16 = new Uint8Array(2 + line.length * 2);
  utf16[0] = 0xff;
  utf16[1] = 0xfe;
  for (let i = 0; i < line.length; i++) {
    utf16[2 + i * 2] = line.charCodeAt(i);
    utf16[2 + i * 2 + 1] = 0;
  }
  const utf16Report = await scanFiles([
    { file: new File([utf16], "powershell.log") },
  ]);
  assert(utf16Report.findings.some((f) => f.id === "api-key"));
});

test("投稿预检处理重叠规则文件名、特殊符号凭据、短 Basic 认证头、异常字节阻断与长单行性能", async () => {
  // 1) Overlapping api-key + credential in filename must merge spans and never leak tail secret.
  const overlapPdf = new File(
    ["pdf"],
    "password=sk-abcdefghijklmnop@SuperSecret.Pass.pdf",
  );
  const overlapReport = await scanFiles([{ file: overlapPdf }]);
  assert(overlapReport.findings.length >= 2);
  assert.equal(overlapReport.notes.length, 1);
  for (const f of overlapReport.findings) {
    assert(!f.where.includes("SuperSecret"), "重叠文件名不应在 where 中泄露");
    assert(!f.where.includes("sk-abcdefgh"), "重叠文件名不应泄露密钥前缀");
  }
  assert(!overlapReport.notes[0].includes("SuperSecret"));
  assert(!overlapReport.notes[0].includes("sk-abcdefgh"));

  // 2) Quoted & unquoted credentials with special symbols (!, $, #) must not leak via email rule.
  const quotedSpecial = scanText('password="a!admin@SuperSecret.Pass"', "正文");
  assert(quotedSpecial.some((f) => f.id === "credential"));
  assert(quotedSpecial.every((f) => !f.preview.includes("SuperSecret")));

  const dollarHash = scanText("secret = 'p$#w!user@HiddenDomain.Org'", "正文");
  assert(dollarHash.some((f) => f.id === "credential"));
  assert(dollarHash.every((f) => !f.preview.includes("HiddenDomain")));

  const unquotedFile = new File(
    ["pdf"],
    "password=abcdefghijklmnop!admin@SuperSecret.Pass.pdf",
  );
  const unquotedReport = await scanFiles([{ file: unquotedFile }]);
  assert(unquotedReport.findings.some((f) => f.id === "credential"));
  for (const f of unquotedReport.findings) {
    assert(!f.where.includes("SuperSecret"));
    assert(!f.preview.includes("SuperSecret"));
  }
  assert(!unquotedReport.notes[0].includes("SuperSecret"));

  // Short credential (<16 chars) containing @ still suppresses domain echo in email preview.
  const shortCred = scanText('password="a!x@Sec.Pass"', "正文");
  assert(shortCred.every((f) => !f.preview.includes("Sec.Pass")));

  // 3) Short Basic auth header (e.g. Base64("u:p") = dTpw) is caught; ordinary prose is not.
  const shortBasic = scanText("Authorization: Basic dTpw", "正文");
  assert(shortBasic.some((f) => f.id === "auth-header" && f.level === "block"));
  assert.deepEqual(scanText("Authorization: Basic auth disabled", "正文"), []);

  // 4) UTF-16BE BOM decodes cleanly; BOM-less UTF-16, truncated UTF-16, and invalid UTF-8 lock the gate with notes.
  const secret = "sk-abcdefghijklmnopqrstuvwxyz012345";
  const line = "token = " + secret;
  const utf16be = new Uint8Array(2 + line.length * 2);
  utf16be[0] = 0xfe;
  utf16be[1] = 0xff;
  for (let i = 0; i < line.length; i++) {
    utf16be[2 + i * 2] = 0;
    utf16be[2 + i * 2 + 1] = line.charCodeAt(i);
  }
  const beReport = await scanFiles([
    { file: new File([utf16be], "utf16be.log") },
  ]);
  assert(beReport.findings.some((f) => f.id === "api-key"));
  assert.equal(beReport.notes.length, 0);

  const bomlessUtf16 = utf16be.slice(2);
  const truncatedUtf16 = utf16be.slice(0, utf16be.length - 1);
  const invalidUtf8 = new Uint8Array([0xc3, 0x28, 0x80, 0xff]);
  for (const [label, bytes] of [
    ["bomless.log", bomlessUtf16],
    ["truncated.log", truncatedUtf16],
    ["invalid-utf8.log", invalidUtf8],
  ]) {
    const r = await scanFiles([{ file: new File([bytes], label) }]);
    assert.equal(r.notes.length, 1, label + " 应生成人工确认提示");
    assert.match(r.notes[0], /读取失败/);
    assert.equal(gateState(r.findings, r.notes).locked, true);
  }

  // 5) Long single-line adversarial inputs finish quickly without backtracking.
  const longLine =
    "password" +
    " ".repeat(50000) +
    "Authorization" +
    "=".repeat(50000) +
    "a".repeat(50000) +
    "@" +
    "b.".repeat(25000);
  const started = Date.now();
  const perfFindings = scanText(longLine, "正文");
  assert.equal(perfFindings.length, 0);
  assert(Date.now() - started < 500, "长单行扫描耗时过长");

  // 6) Multi-line filenames redact hits on every line across both findings.where and notes.
  const multiLinePdf = new File(
    ["pdf"],
    [
      "line1/sk-placeholder000000000001",
      "password=sk-placeholder000000000002@example.invalid",
      "owner-placeholder@example.invalid.pdf",
    ].join("\n"),
  );
  const multiLineTxt = new File(
    ["contact second-placeholder@example.invalid"],
    ["part-a", "token=placeholder_secret_value_0003@example.invalid.txt"].join(
      "\r\n",
    ),
  );
  const multiReport = await scanFiles([
    { file: multiLinePdf },
    { file: multiLineTxt },
  ]);
  const forbidden = [
    "sk-placeholder000000000001",
    "sk-placeholder000000000002",
    "placeholder_secret_value_0003",
    "owner-placeholder",
  ];
  assert(multiReport.findings.length >= 4);
  assert.equal(multiReport.notes.length, 1);
  for (const f of multiReport.findings) {
    for (const raw of forbidden) {
      assert(!f.where.includes(raw), "多行文件名 where 不应泄露：" + raw);
    }
  }
  for (const note of multiReport.notes) {
    for (const raw of forbidden) {
      assert(!note.includes(raw), "多行文件名 notes 不应泄露：" + raw);
    }
  }
});
