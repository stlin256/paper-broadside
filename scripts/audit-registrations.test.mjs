import test from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import {
  copyFileSync,
  mkdirSync,
  mkdtempSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import {
  reconcile,
  registryPaths,
  readerPolicy,
} from "./audit-registrations.mjs";

import { readMergedHistory } from "./audit-pr-history.mjs";

const repo = "https://github.com/stlin256/paper-broadside";
const path = "submissions/example/README.md";
const second = "submissions/another.md";
const sha = "a".repeat(40);
const ev = (id, p, caseId = "PIR-2026-000001") => ({
  id,
  caseId,
  materials: `${repo}/blob/${sha}/${p}`,
  contributor: "@alice",
});
const event = (caseId = "PIR-2026-000001", n = 10) => ({
  id: "EVT-" + String(n * 100 + Number(caseId.slice(-2))).padStart(6, "0"),
  caseId,
  source: `${repo}/pull/${n}`,
});
const pr = (paths = [path], n = 10) => ({
  number: n,
  url: `${repo}/pull/${n}`,
  mergedAt: "2026-12-30T00:00:00Z",
  author: { login: "Alice", databaseId: 42 },
  files: paths.map((path) => ({ path })),
  changedFiles: paths.length,
});
const credit = (login = "alice", id = 42) =>
  `<a href="https://github.com/${login}"><img src="https://avatars.githubusercontent.com/u/${id}?s=144" /></a>`;
const wall = (rows = credit()) =>
  `<!-- contributors:start -->${rows}<!-- contributors:end -->`;
const snapshot = () => ({
  readme: wall(),
  cases: [{ id: "PIR-2026-000001" }, { id: "PIR-2026-000002" }],
  evidence: [ev("EVID-000001", path)],
  events: [event()],
  readers: { "EVID-000001": path },
  legacy: { files: [], evidence: [] },
  files: [path, second],
});
const observe = (
  added = [path],
  matches = ["EVID-000001"],
  included = true,
) => ({
  included,
  added: new Set(added),
  matches: new Set(matches),
});
function audit(p = pr(), s = snapshot(), o = observe()) {
  return reconcile([p], s, new Map([[p.number, o]]))[0];
}
const codes = (r) => r.findings.map((f) => f.code);

test("matches original PR, pinned document, case, reader and contributor", () => {
  const r = audit();
  assert.equal(r.status, "ok");
  assert.deepEqual(r.documents[0].evidence, ["EVID-000001"]);
  assert.deepEqual(r.documents[0].cases, ["PIR-2026-000001"]);
});

test("engineering and net-zero PRs do not require research receipts", () => {
  for (const files of [["src/library.mjs"], ["submissions/TEMPLATE.md"], []]) {
    assert.equal(audit(pr(files)).status, "ok");
  }
});

test("contribution wall is confined to its markers; identity is case insensitive", () => {
  const s = snapshot();
  s.readme = credit() + wall(credit("other", 99));
  assert.deepEqual(codes(audit(pr([]), s)), ["credit-not-found"]);
  s.readme = wall(credit("ALICE"));
  assert.equal(audit(pr([]), s).status, "ok");
  s.readme = wall(credit("renamed", 42));
  assert.equal(audit(pr([]), s).status, "ok");
  s.readme = wall(credit() + credit("renamed", 42));
  assert.deepEqual(codes(audit(pr([]), s)), ["duplicate-credit"]);
});

test("missing contributor is actionable; absent/deleted account is uncertain", () => {
  const p = pr([]);
  p.author = null;
  assert.deepEqual(codes(audit(p)), ["unknown-author"]);
  p.author = { login: "helper[bot]", is_bot: true };
  assert.equal(audit(p).status, "ok");
});

function fromHistory(p, author) {
  const { prs } = readMergedHistory(
    "stlin256/paper-broadside",
    undefined,
    (query) => {
      assert.match(query, /author \{ login __typename/);
      return {
        pullRequests: {
          totalCount: 1,
          pageInfo: { hasNextPage: false, endCursor: null },
          nodes: [
            {
              ...p,
              author,
              files: {
                nodes: p.files,
                totalCount: p.files.length,
                pageInfo: { hasNextPage: false, endCursor: null },
              },
            },
          ],
        },
      };
    },
  );
  return prs[0];
}

test("known Actor types take precedence over legacy login and bot heuristics", () => {
  const cases = [
    [{ login: "alice", __typename: "User", databaseId: 42 }, []],
    [
      { login: "alice", __typename: "User", databaseId: 99 },
      ["credit-identity-conflict"],
    ],
    [
      { login: "helper[bot]", __typename: "User", databaseId: 99 },
      ["credit-not-found"],
    ],
    [{ login: "helper", __typename: "Bot" }, []],
    [{ login: "alice", __typename: "Mannequin" }, ["unknown-author"]],
    [{ login: "helper[bot]", __typename: "Mannequin" }, ["unknown-author"]],
    [{ login: "alice", __typename: "Organization" }, ["unknown-author"]],
    [
      { login: "alice", __typename: "EnterpriseUserAccount" },
      ["unknown-author"],
    ],
    [{ login: "alice" }, ["unknown-author"]],
    [null, ["unknown-author"]],
  ];
  for (const [author, expected] of cases) {
    const p = fromHistory(pr([]), author);
    assert.deepEqual(codes(audit(p)), expected);
  }

  // Older gh pr list --json inputs have no Actor type. Preserve their
  // numeric-ID, login-only and bot compatibility paths.
  for (const author of [
    { login: "renamed", databaseId: 42 },
    { login: "alice" },
    { login: "helper[bot]" },
    { login: "helper", isBot: true },
    { login: "helper", is_bot: true },
  ]) {
    assert.equal(audit({ ...pr([]), author }).status, "ok");
  }

  // Unknown credit attribution must not short-circuit research findings.
  const p = fromHistory(pr(), { login: "alice", __typename: "Mannequin" });
  const s = snapshot();
  s.evidence = [];
  s.events = [];
  s.readers = {};
  const row = audit(p, s);
  assert.deepEqual(codes(row), ["unknown-author", "registration-not-found"]);
  assert.equal(row.status, "attention");
});

test("repository snapshot must actually contain merged commit", () => {
  const s = snapshot();
  s.readme = wall(credit("other", 99));
  assert.deepEqual(codes(audit(pr(), s, observe([], [], false))), [
    "snapshot-mismatch",
  ]);
});

test("new manuscript without receipt is actionable; old manuscript without link is uncertain", () => {
  const s = snapshot();
  s.evidence = [];
  s.events = [];
  s.readers = {};
  assert.deepEqual(codes(audit(pr(), s)), ["registration-not-found"]);
  assert.deepEqual(codes(audit(pr(), s, observe([], []))), [
    "registration-unconfirmed",
  ]);
});

test("incomplete file list never implies non-research or missing registration", () => {
  const p = pr([]);
  p.changedFiles = 5;
  assert.deepEqual(codes(audit(p)), ["incomplete-files"]);
});

test("missing or wrong reader mapping is actionable for otherwise matched receipt", () => {
  const s = snapshot();
  s.readers["EVID-000001"] = second;
  assert.deepEqual(codes(audit(pr(), s)), ["reader-link-missing"]);
  s.legacy = { files: [path], evidence: ["EVID-000001"] };
  // An explicit wrong mapping is not a valid legacy exemption.
  assert.deepEqual(codes(audit(pr(), s)), ["reader-link-missing"]);
  delete s.readers["EVID-000001"];
  assert.equal(audit(pr(), s).status, "ok");
});

test("legacy exemption requires both manuscript and evidence to be listed", () => {
  const s = snapshot();
  s.readers = {};
  s.legacy = { files: [path], evidence: [] };
  assert.deepEqual(codes(audit(pr(), s)), ["reader-link-missing"]);
});

test("a different case, another PR or a different material revision cannot complete receipt", () => {
  const s = snapshot();
  s.events = [event("PIR-2026-000002")];
  assert.deepEqual(codes(audit(pr(), s)), ["registration-unconfirmed"]);
  s.events = [event("PIR-2026-000001", 100)];
  assert.deepEqual(codes(audit(pr(), s)), ["registration-unconfirmed"]);
  s.events = [event()];
  assert.deepEqual(codes(audit(pr(), s, observe([path], []))), [
    "material-version-unconfirmed",
  ]);
});

test("same-case prior evidence at another revision does not mask a current receipt", () => {
  const s = snapshot();
  s.evidence.push(ev("EVID-000002", path));
  assert.equal(audit(pr(), s).status, "ok");
});

test("all new manuscripts are checked, not merely one PR-level event", () => {
  const p = pr([path, second]);
  const s = snapshot();
  const o = observe([path, second]);
  // A PR-level event alone does not prove the other submission is registered.
  assert.deepEqual(codes(audit(p, s, o)), ["registration-unconfirmed"]);
  s.evidence.push(ev("EVID-000002", second, "PIR-2026-000002"));
  s.events.push(event("PIR-2026-000002"));
  s.readers["EVID-000002"] = second;
  o.matches.add("EVID-000002");
  assert.equal(audit(p, s, o).status, "ok");
});

test("maintenance batch verifies receipt against original PR's own files and blob", () => {
  const p = pr([path, "data/evidence/batch.json", "data/events/batch.json"]);
  const origin = pr([path], 9);
  const s = snapshot();
  s.events = [event("PIR-2026-000001", 9)];
  const observations = new Map([
    [9, observe()],
    [10, observe()],
  ]);
  const result = () =>
    reconcile([origin, p], s, observations).find((r) => r.number === 10);
  assert.equal(result().status, "ok");
  assert.equal(result().documents[0].viaOtherPR, true);
  assert.equal(audit(p, s).status, "uncertain");
  origin.files = [{ path: second }];
  assert.equal(result().status, "uncertain");
  origin.files = [{ path }];
  observations.set(9, observe([path], []));
  assert.equal(result().status, "uncertain");
  observations.set(9, observe());
  s.evidence[0].materials = `${repo}/blob/${sha}/${second}`;
  assert.notEqual(result().status, "ok");
});

test("unrelated source URLs and moving branch paths do not satisfy receipt", () => {
  const s = snapshot();
  for (const m of [
    `https://github.com.evil.invalid/stlin256/paper-broadside/blob/${sha}/${path}`,
    `https://github.com/other/repo/blob/${sha}/${path}`,
    `${repo}/blob/main/${path}`,
  ]) {
    s.evidence[0].materials = m;
    assert.deepEqual(codes(audit(pr(), s)), ["registration-unconfirmed"]);
  }
});

test("source credit mismatch, removed docs and attachment-only PRs are uncertain", () => {
  const s = snapshot();
  s.evidence[0].contributor = "@bob";
  assert.deepEqual(codes(audit(pr(), s)), ["evidence-credit-unconfirmed"]);
  s.files = [];
  assert.deepEqual(codes(audit(pr(), s)), ["document-not-in-snapshot"]);
  assert.deepEqual(
    codes(audit(pr(["submissions/example/evidence/result.csv"]))),
    ["submission-without-document"],
  );
});

test("rejects duplicate/malformed/non-merged snapshots; no silent successes", () => {
  const p = pr();
  assert.throws(() => reconcile([p, p], snapshot(), new Map()), /无效/);
  assert.throws(() => audit({ ...p, mergedAt: null }), /无效/);
  assert.throws(() => audit({ ...p, url: repo + "/pull/11" }), /无效/);
  const s = snapshot();
  s.readme = "no walls";
  assert.throws(() => audit(p, s), /贡献墙/);
});

test("historical snapshots before reader mapping do not retroactively require it", () => {
  const s = snapshot();
  s.readers = {};
  s.readerMappingRequired = false;
  const r = audit(pr(), s);
  assert.equal(r.status, "ok");
  assert.equal(r.documents[0].readerMappingRequired, false);
});

test("crossed card mapping affects only its own PR, even when both paths exist", () => {
  const s = snapshot();
  const otherCase = "PIR-2026-000002";
  s.evidence.push(ev("EVID-000002", second, otherCase));
  s.events.push(event(otherCase, 11));
  const ps = [pr(), pr([second], 11)];
  const observations = new Map([
    [10, observe()],
    [11, observe([second], ["EVID-000002"])],
  ]);
  s.readers["EVID-000002"] = second;
  assert.deepEqual(
    reconcile(ps, s, observations).map((r) => r.status),
    ["ok", "ok"],
  );
  s.readers["EVID-000002"] = path;
  const result = reconcile(ps, s, observations);
  assert.equal(result[0].status, "ok");
  assert.deepEqual(codes(result[1]), ["reader-link-missing"]);
  delete s.readers["EVID-000002"];
  s.readers["EVID-000002"] = second;
  s.events = [event(otherCase, 11)];
  assert.deepEqual(
    reconcile(ps, s, observations).map((r) => r.status),
    ["uncertain", "ok"],
  );
});

test("numeric account ID conflict is not papered over by login", () => {
  const s = snapshot();
  s.readme = wall(credit("alice", 99));
  assert.deepEqual(codes(audit(pr([]), s)), ["credit-identity-conflict"]);
  s.readme = wall(credit("alice", 99) + credit("renamed", 42));
  assert.deepEqual(codes(audit(pr([]), s)), ["credit-identity-conflict"]);
  const p = pr([]);
  delete p.author.databaseId;
  assert.equal(audit(p, snapshot()).status, "ok");
});

test("one manuscript and two cases require both event and evidence coverage", () => {
  const s = snapshot();
  const secondCase = "PIR-2026-000002";
  s.evidence.push(ev("EVID-000002", path, secondCase));
  s.events.push(event(secondCase));
  s.readers["EVID-000002"] = path;
  const o = observe([path], ["EVID-000001", "EVID-000002"]);
  assert.equal(audit(pr(), s, o).status, "ok");
  assert.equal(audit(pr(), s, o).documents[0].evidence.length, 2);
  s.events.pop();
  assert.deepEqual(codes(audit(pr(), s, o)), ["partial-registration"]);
  s.events.push(event(secondCase));
  s.evidence.pop();
  assert.deepEqual(codes(audit(pr(), s, o)), ["event-without-receipt"]);
});

test("missing case never looks registered; duplicate registry IDs fail explicitly", () => {
  const s = snapshot();
  s.cases = [];
  const r = audit(pr(), s);
  assert.equal(r.status, "attention");
  assert(codes(r).includes("case-not-found"));
  assert.equal(r.documents[0].evidence.length, 0);
  const dup = snapshot();
  dup.evidence.push(dup.evidence[0]);
  assert.throws(() => audit(pr(), dup), /编号.*重复/);
});

test("mixed submission roots do not hide attachment-only changes", () => {
  const p = pr([
    path,
    "submissions/example/evidence/a.csv",
    "submissions/other/evidence/b.csv",
  ]);
  const r = audit(p);
  assert.deepEqual(codes(r), ["submission-without-document"]);
  assert.match(r.findings[0].detail, /submissions\/other\/README.md/);
  assert.equal(
    audit(pr([path, "submissions/example/evidence/a.csv"])).status,
    "ok",
  );
});

test("registry input matches production top-level JSON files and modern reader policy", () => {
  const paths = [
    "data/evidence/current.json",
    "data/evidence/nested/ignored.json",
    "data/evidence/readme.md",
    "data/events/current.json",
  ];
  assert.deepEqual(registryPaths(paths, "evidence"), [
    "data/evidence/current.json",
  ]);
  assert.equal(readerPolicy([]), false);
  assert.throws(() => readerPolicy(["scripts/readers.mjs"]), /缺少/);
  assert.throws(() => readerPolicy(["data/reader-sources.json"]), /缺少/);
  assert.equal(
    readerPolicy([
      "scripts/readers.mjs",
      "data/reader-sources.json",
      "scripts/legacy-readers.json",
    ]),
    true,
  );
});

test("malformed file list remains uncertain instead of crashing", () => {
  const p = pr();
  p.files = [null];
  assert.deepEqual(codes(audit(p)), ["incomplete-files"]);
});

test("CLI integration: committed Git snapshots, original blobs and production loader", () => {
  const dir = mkdtempSync(join(tmpdir(), "registration-audit-"));
  const git = (...args) =>
    execFileSync(
      "git",
      [
        "-C",
        dir,
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=fixture@example.invalid",
        "-c",
        "commit.gpgSign=false",
        ...args,
      ],
      { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] },
    ).trim();
  const put = (name, value) => {
    const target = join(dir, name);
    mkdirSync(dirname(target), { recursive: true });
    writeFileSync(
      target,
      typeof value === "string" ? value : JSON.stringify(value),
    );
  };
  const commit = (msg) => {
    git("add", ".");
    git("commit", "-qm", msg);
    return git("rev-parse", "HEAD");
  };
  try {
    git("init", "-q", "-b", "main");
    put("README.md", wall());
    put("data/cases/example.json", [{ id: "PIR-2026-000001" }]);
    put("data/evidence/example.json", []);
    put("data/events/example.json", []);
    put("data/reader-sources.json", {});
    put("scripts/legacy-readers.json", { files: [], evidence: [] });
    copyFileSync(
      new URL("./audit-registrations.mjs", import.meta.url),
      join(dir, "scripts/audit-registrations.mjs"),
    );
    copyFileSync(
      new URL("./audit-pr-history.mjs", import.meta.url),
      join(dir, "scripts/audit-pr-history.mjs"),
    );
    const before = commit("empty registry");
    put(path, "manuscript");
    const merge = commit("merged contribution");
    const record = { ...pr(), headRefOid: merge, mergeCommit: { oid: merge } };
    const input = join(dir, "prs.json");
    // Keep the fixture input outside the committed registry.
    writeFileSync(input, JSON.stringify([record]));
    const run = (ref = "HEAD") =>
      JSON.parse(
        execFileSync(
          process.execPath,
          [
            join(dir, "scripts/audit-registrations.mjs"),
            "--input",
            input,
            "--ref",
            ref,
            "--json",
          ],
          { encoding: "utf8" },
        ),
      ).rows[0];
    assert.deepEqual(codes(run(before)), ["snapshot-mismatch"]);
    assert.deepEqual(codes(run(merge)), ["registration-not-found"]);
    const data = {
      ...ev("EVID-000001", path),
      materials: `${repo}/blob/${merge}/${path}`,
    };
    put("data/evidence/example.json", [data]);
    put("data/events/example.json", [event()]);
    put("data/reader-sources.json", { "EVID-000001": path });
    const registered = commit("registered");
    assert.equal(run(registered).status, "ok");
    // Carry a typed GraphQL Actor through the same JSON transport used by
    // --input and the actual CLI/snapshot reconciliation path.
    const typed = fromHistory(record, {
      login: "alice",
      __typename: "Mannequin",
    });
    writeFileSync(input, JSON.stringify([typed]));
    assert.deepEqual(codes(run(registered)), ["unknown-author"]);
    assert.deepEqual(codes(run(merge)), [
      "unknown-author",
      "registration-not-found",
    ]);
    writeFileSync(input, JSON.stringify([record]));
    // A nested JSON file is invisible to the real registry's immediate-child loader.
    put("data/evidence/example.json", []);
    put("data/events/example.json", []);
    put("data/evidence/nested/ignored.json", [data]);
    put("data/events/nested/ignored.json", [event()]);
    assert.deepEqual(codes(run(commit("nested records ignored"))), [
      "registration-not-found",
    ]);
    put("data/evidence/example.json", [data]);
    put("data/events/example.json", [event()]);
    put(path, "different published manuscript");
    const wrong = commit("amended document");
    put("data/evidence/example.json", [
      { ...data, materials: `${repo}/blob/${wrong}/${path}` },
    ]);
    assert.deepEqual(codes(run(commit("wrong pinned revision"))), [
      "material-version-unconfirmed",
    ]);
    assert.equal(run(registered).status, "ok");
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test("maintenance editing a registered manuscript is distinct from missing original registration", () => {
  const p = pr([path, "data/evidence/batch.json", "data/events/batch.json"]);
  const s = snapshot();
  s.events = [event("PIR-2026-000001", 9)];
  assert.deepEqual(codes(audit(p, s, observe([], []))), [
    "maintenance-version-unconfirmed",
  ]);
});

test("CLI integration: requires commit OIDs, regular file blobs, and ignores git replace", (t) => {
  const dir = mkdtempSync(join(tmpdir(), "registration-audit-oid-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const git = (args, opts = {}) =>
    execFileSync(
      "git",
      [
        "-C",
        dir,
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=fixture@example.invalid",
        "-c",
        "commit.gpgSign=false",
        ...args,
      ],
      { encoding: "utf8", stdio: ["pipe", "pipe", "pipe"], ...opts },
    ).trim();
  const put = (name, value) => {
    const target = join(dir, name);
    mkdirSync(dirname(target), { recursive: true });
    writeFileSync(
      target,
      typeof value === "string" ? value : JSON.stringify(value),
    );
  };
  const commit = (msg) => {
    git(["add", "."]);
    git(["commit", "-qm", msg]);
    return git(["rev-parse", "HEAD"]);
  };

  git(["init", "-q", "-b", "main"]);
  put("README.md", wall());
  put("data/cases/example.json", [{ id: "PIR-2026-000001" }]);
  put("data/evidence/example.json", []);
  put("data/events/example.json", []);
  put("data/reader-sources.json", { "EVID-000001": path });
  put("scripts/legacy-readers.json", { files: [], evidence: [] });
  copyFileSync(
    new URL("./audit-registrations.mjs", import.meta.url),
    join(dir, "scripts/audit-registrations.mjs"),
  );
  copyFileSync(
    new URL("./audit-pr-history.mjs", import.meta.url),
    join(dir, "scripts/audit-pr-history.mjs"),
  );
  commit("empty registry");

  put(path, "manuscript");
  const merge = commit("merged contribution");
  const input = join(dir, "prs.json");
  const setRecord = (mergeOid = merge, files = [path]) => {
    const record = {
      ...pr(files),
      headRefOid: mergeOid,
      mergeCommit: { oid: mergeOid },
    };
    writeFileSync(input, JSON.stringify([record]));
  };
  const run = (ref = "HEAD") =>
    JSON.parse(
      execFileSync(
        process.execPath,
        [
          join(dir, "scripts/audit-registrations.mjs"),
          "--input",
          input,
          "--ref",
          ref,
          "--json",
        ],
        { encoding: "utf8" },
      ),
    ).rows[0];
  const pin = (oid, msg, target = path) => {
    put("data/evidence/example.json", [
      {
        ...ev("EVID-000001", target),
        materials: `${repo}/blob/${oid}/${target}`,
      },
    ]);
    put("data/events/example.json", [event()]);
    return commit(msg);
  };

  setRecord(merge);
  // Valid commit OID (both lowercase and uppercase hex) + regular 100644 file blob -> ok.
  const validLower = pin(merge, "valid commit oid");
  assert.equal(run(validLower).status, "ok");
  assert.deepEqual(run(validLower).documents[0].evidence, ["EVID-000001"]);
  const validUpper = pin(merge.toUpperCase(), "valid uppercase commit oid");
  assert.equal(run(validUpper).status, "ok");

  // Tree OID pinned in materials must be rejected (even though <tree>:<path> resolves to the same blob).
  const treeOid = git(["rev-parse", merge + "^{tree}"]);
  const withTree = pin(treeOid, "tree oid in materials");
  assert.equal(run(withTree).status, "uncertain");
  assert.deepEqual(codes(run(withTree)), ["material-version-unconfirmed"]);
  assert.deepEqual(run(withTree).documents[0].evidence, []);

  // Blob OID pinned in materials must be rejected.
  const blobOid = git(["rev-parse", merge + ":" + path]);
  const withBlob = pin(blobOid, "blob oid in materials");
  assert.equal(run(withBlob).status, "uncertain");
  assert.deepEqual(codes(run(withBlob)), ["material-version-unconfirmed"]);
  assert.deepEqual(run(withBlob).documents[0].evidence, []);

  // Annotated tag OID pointing to the merge commit must be rejected in both materials and mergeCommit.
  git(["tag", "-a", "v-merge", "-m", "annotated tag", merge]);
  const tagOid = git(["rev-parse", "v-merge"]);
  const withTag = pin(tagOid, "annotated tag oid in materials");
  assert.deepEqual(codes(run(withTag)), ["material-version-unconfirmed"]);
  setRecord(tagOid);
  assert.deepEqual(codes(run(validLower)), ["snapshot-mismatch"]);
  setRecord(treeOid);
  assert.deepEqual(codes(run(validLower)), ["snapshot-mismatch"]);
  setRecord(merge);

  // Missing 40-hex OID and a 40-hex ref name pointing to another commit must be rejected.
  const fakeRefOid = "f".repeat(40);
  git(["branch", fakeRefOid, merge]);
  const withFakeRef = pin(fakeRefOid, "40-hex branch ref in materials");
  assert.deepEqual(codes(run(withFakeRef)), ["material-version-unconfirmed"]);
  const withMissing = pin("0".repeat(40), "missing oid in materials");
  assert.deepEqual(codes(run(withMissing)), ["material-version-unconfirmed"]);

  // Executable regular file (100755) at a valid commit OID is accepted.
  const execBlob = git(["hash-object", "-w", "--stdin"], {
    input: "executable manuscript",
  });
  git(["update-index", "--cacheinfo", `100755,${execBlob},${path}`]);
  git(["commit", "-qm", "executable regular file"]);
  const execMerge = git(["rev-parse", "HEAD"]);
  setRecord(execMerge);
  const withExec = pin(execMerge, "pin executable regular file");
  assert.equal(run(withExec).status, "ok");

  // Directory/tree at a valid commit OID (both when only pinned commit has a tree
  // and when both mergeCommit and pinned commit share the same directory tree) must be rejected.
  git(["rm", "-qf", path]);
  put(path + "/nested.txt", "not a regular file");
  const dirMerge = commit("directory at document path");
  put("data/evidence/example.json", [
    {
      ...ev("EVID-000001", path),
      materials: `${repo}/blob/${dirMerge}/${path}`,
    },
  ]);
  put("data/events/example.json", [event()]);
  const dirInHead = commit("pin directory while head still has directory");
  setRecord(dirMerge);
  assert.deepEqual(codes(run(dirInHead)), ["document-not-in-snapshot"]);
  assert.deepEqual(run(dirInHead).documents[0].evidence, []);
  // Replace directory back with a regular file in HEAD so currentFiles has `path`.
  git(["rm", "-qrf", path]);
  put(path, "manuscript");
  const dirRestored = commit("restore regular file after directory merge");
  assert.deepEqual(codes(run(dirRestored)), ["material-version-unconfirmed"]);
  assert.deepEqual(run(dirRestored).documents[0].evidence, []);
  // Valid merge with regular file, but pinned commit has a directory at `path`.
  setRecord(merge);
  assert.deepEqual(codes(run(dirRestored)), ["material-version-unconfirmed"]);

  // Symlink (120000) at a valid commit OID must be rejected both in observe() and HEAD snapshot.
  const linkBlob = git(["hash-object", "-w", "--stdin"], {
    input: "../other.md",
  });
  git(["rm", "-qf", "--cached", path]);
  rmSync(join(dir, path));
  git(["update-index", "--add", "--cacheinfo", `120000,${linkBlob},${path}`]);
  git(["commit", "-qm", "symlink at document path"]);
  const linkMerge = git(["rev-parse", "HEAD"]);
  put("data/evidence/example.json", [
    {
      ...ev("EVID-000001", path),
      materials: `${repo}/blob/${linkMerge}/${path}`,
    },
  ]);
  git(["add", "data/evidence/example.json"]);
  git(["commit", "-qm", "pin symlink while head has symlink"]);
  const linkInHead = git(["rev-parse", "HEAD"]);
  setRecord(linkMerge);
  assert.deepEqual(codes(run(linkInHead)), ["document-not-in-snapshot"]);
  assert.deepEqual(run(linkInHead).documents[0].evidence, []);
  // Even if HEAD previously had a regular file at merge/m.oid, replacing HEAD with a symlink fails.
  setRecord(merge);
  put("data/evidence/example.json", [
    { ...ev("EVID-000001", path), materials: `${repo}/blob/${merge}/${path}` },
  ]);
  git(["add", "data/evidence/example.json"]);
  git(["commit", "-qm", "valid pin but head is symlink"]);
  const validPinLinkHead = git(["rev-parse", "HEAD"]);
  assert.deepEqual(codes(run(validPinLinkHead)), ["document-not-in-snapshot"]);
  // Restore regular file in HEAD while merge & pin point to the symlink commit.
  git(["rm", "-qf", "--cached", path]);
  put(path, "manuscript");
  git(["add", path]);
  put("data/evidence/example.json", [
    {
      ...ev("EVID-000001", path),
      materials: `${repo}/blob/${linkMerge}/${path}`,
    },
  ]);
  git(["add", "data/evidence/example.json"]);
  git(["commit", "-qm", "regular file in head with symlink merge"]);
  const linkRestored = git(["rev-parse", "HEAD"]);
  setRecord(linkMerge);
  assert.deepEqual(codes(run(linkRestored)), ["material-version-unconfirmed"]);
  assert.deepEqual(run(linkRestored).documents[0].evidence, []);

  // Submodule/gitlink (160000) at a valid commit OID must also be rejected.
  git(["rm", "-qf", "--cached", path]);
  rmSync(join(dir, path));
  git(["update-index", "--add", "--cacheinfo", `160000,${merge},${path}`]);
  git(["commit", "-qm", "gitlink at document path"]);
  const subMerge = git(["rev-parse", "HEAD"]);
  git(["rm", "-qf", "--cached", path]);
  put(path, "manuscript");
  git(["add", path]);
  put("data/evidence/example.json", [
    {
      ...ev("EVID-000001", path),
      materials: `${repo}/blob/${subMerge}/${path}`,
    },
  ]);
  git(["add", "data/evidence/example.json"]);
  git(["commit", "-qm", "regular file in head with gitlink merge"]);
  const subRestored = git(["rev-parse", "HEAD"]);
  setRecord(subMerge);
  assert.deepEqual(codes(run(subRestored)), ["material-version-unconfirmed"]);
  assert.deepEqual(run(subRestored).documents[0].evidence, []);

  // Local git replace refs must be ignored (GIT_NO_REPLACE_OBJECTS=1).
  put(path, "different manuscript");
  const wrong = commit("different manuscript revision");
  const pinnedWrong = pin(wrong, "pin wrong revision");
  setRecord(merge);
  assert.deepEqual(codes(run(pinnedWrong)), ["material-version-unconfirmed"]);
  git(["replace", wrong, merge]);
  const envWithReplace = { ...process.env };
  delete envWithReplace.GIT_NO_REPLACE_OBJECTS;
  // Without GIT_NO_REPLACE_OBJECTS=1, Git resolves wrong:path to merge's blob.
  assert.equal(
    git(["rev-parse", "--verify", wrong + ":" + path], { env: envWithReplace }),
    blobOid,
  );
  assert.deepEqual(codes(run(pinnedWrong)), ["material-version-unconfirmed"]);
  git(["replace", "-d", wrong]);

  // Missing blob object in local ODB (ls-tree still lists it, but cat-file -t fails).
  put(path, "unique missing-blob manuscript");
  const missingBlobMerge = commit("commit with blob to be removed");
  const missingBlobOid = git(["rev-parse", missingBlobMerge + ":" + path]);
  const pinnedMissingBlob = pin(
    missingBlobMerge,
    "pin commit before blob loss",
  );
  setRecord(missingBlobMerge);
  assert.equal(run(pinnedMissingBlob).status, "ok");
  rmSync(
    join(
      dir,
      ".git/objects",
      missingBlobOid.slice(0, 2),
      missingBlobOid.slice(2),
    ),
  );
  assert.deepEqual(codes(run(pinnedMissingBlob)), [
    "material-version-unconfirmed",
  ]);
});
