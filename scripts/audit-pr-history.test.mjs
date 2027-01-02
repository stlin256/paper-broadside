import test from "node:test";
import assert from "node:assert/strict";
import { readMergedHistory } from "./audit-pr-history.mjs";

const repo = "stlin256/paper-broadside";
const path = (n) => ({ path: `submissions/p${n}.md` });
const connection = (nodes, totalCount, endCursor = null) => ({
  totalCount,
  nodes,
  pageInfo: { hasNextPage: endCursor !== null, endCursor },
});
const pr = (number, files = connection([path(number)], 1)) => ({
  number,
  url: `https://github.com/${repo}/pull/${number}`,
  mergedAt: "2026-12-31T00:00:00Z",
  headRefOid: "a".repeat(40),
  mergeCommit: { oid: "b".repeat(40) },
  changedFiles: files?.totalCount ?? 1,
  author: { login: "alice", databaseId: 42, __typename: "User" },
  files,
});
function historyFixture(count, modify = (page) => page) {
  const nodes = Array.from({ length: count }, (_, i) => pr(count - i));
  const calls = [];
  const request = (query, variables) => {
    assert.match(query, /states: MERGED, baseRefName: "main"/);
    assert.match(query, /orderBy: \{field: CREATED_AT, direction: DESC\}/);
    assert.equal(variables.owner, "stlin256");
    assert.equal(variables.name, "paper-broadside");
    calls.push(variables);
    const start = Number(variables.cursor ?? 0);
    const end = Math.min(count, start + variables.first);
    return {
      pullRequests: modify(
        connection(
          nodes.slice(start, end),
          count,
          end < count ? String(end) : null,
        ),
        calls.length,
      ),
    };
  };
  return { request, calls };
}

test("default reads all 301 merged PRs across seven pages, retaining metadata", () => {
  const { request, calls } = historyFixture(301);
  const { prs, scope } = readMergedHistory(repo, undefined, request);
  assert.equal(calls.length, 7);
  assert.equal(prs.length, 301);
  assert.equal(prs[0].number, 301);
  assert.equal(prs.at(-1).number, 1);
  assert.deepEqual(prs[0].files, [path(301)]);
  assert.deepEqual(prs[0].author, {
    login: "alice",
    databaseId: 42,
    __typename: "User",
    is_bot: false,
  });
  assert.deepEqual(scope, {
    source: "gh",
    limit: null,
    limitReached: false,
    total: 301,
    omitted: 0,
    complete: true,
  });
});

test("no arbitrary 1,000-item ceiling", () => {
  const { request } = historyFixture(1203);
  assert.equal(readMergedHistory(repo, undefined, request).prs.length, 1203);
});

test("explicit limit reports exact omission, including a non-page boundary", () => {
  const { request, calls } = historyFixture(301);
  const { prs, scope } = readMergedHistory(repo, 201, request);
  assert.equal(calls.length, 5);
  assert.equal(calls.at(-1).first, 1);
  assert.equal(prs.at(-1).number, 101);
  assert.deepEqual(scope, {
    source: "gh",
    limit: 201,
    limitReached: true,
    total: 301,
    omitted: 100,
    complete: false,
  });
});

test("empty history, exact limit, and larger limit have complete coverage", () => {
  for (const [n, limit] of [
    [0, undefined],
    [100, 100],
    [100, 200],
  ]) {
    const { request } = historyFixture(n);
    const { prs, scope } = readMergedHistory(repo, limit, request);
    assert.equal(scope.complete, true);
    assert.equal(scope.omitted, 0);
    assert.equal(prs.length, n);
  }
});

test("detects total drift, repeated/missing cursors, duplicates and incomplete pages", () => {
  const defects = [
    (page, i) => (i === 2 ? { ...page, totalCount: 302 } : page),
    (page, i) =>
      i === 2
        ? { ...page, pageInfo: { hasNextPage: true, endCursor: "50" } }
        : page,
    (page) => ({ ...page, pageInfo: { hasNextPage: true, endCursor: null } }),
    (page, i) =>
      i === 2 ? { ...page, nodes: [pr(301), ...page.nodes.slice(1)] } : page,
    (page) => ({ ...page, pageInfo: { hasNextPage: false, endCursor: null } }),
    (page) => ({ ...page, nodes: [] }),
    (page) => ({ ...page, nodes: [null, ...page.nodes.slice(1)] }),
  ];
  for (const defect of defects) {
    const { request } = historyFixture(301, defect);
    assert.throws(() => readMergedHistory(repo, undefined, request), /合并 PR/);
  }
});

test("fetches remaining file pages with the correct number and checks head", () => {
  const paths = Array.from({ length: 203 }, (_, i) => path(i));
  const node = pr(12, connection(paths.slice(0, 100), paths.length, "100"));
  const seen = [];
  const request = (query, variables) => {
    if (variables.number === undefined)
      return { pullRequests: connection([node], 1) };
    assert.match(query, /files\(first: 100, after: \$cursor\)/);
    assert.equal(variables.number, 12);
    seen.push(variables.cursor);
    const start = +variables.cursor,
      end = Math.min(start + 100, paths.length);
    return {
      pullRequest: {
        ...node,
        files: connection(
          paths.slice(start, end),
          paths.length,
          end < paths.length ? String(end) : null,
        ),
      },
    };
  };
  const { prs, scope } = readMergedHistory(repo, undefined, request);
  assert.deepEqual(seen, ["100", "200"]);
  assert.deepEqual(prs[0].files, paths);
  assert.equal(scope.complete, true);
  assert.throws(
    () =>
      readMergedHistory(repo, undefined, (q, v) => {
        const result = request(q, v);
        if (v.number !== undefined)
          result.pullRequest.headRefOid = "c".repeat(40);
        return result;
      }),
    /版本变化/,
  );
});

test("unavailable files and author do not discard the merged PR", () => {
  const n = { ...pr(1, null), author: null };
  const { prs, scope } = readMergedHistory(repo, undefined, () => ({
    pullRequests: connection([n], 1),
  }));
  assert.equal(scope.complete, true);
  assert.equal(prs[0].files, null);
  assert.equal(prs[0].author, null);
});

test("bot identity and changedFiles mismatch are retained for reconciliation", () => {
  const n = {
    ...pr(1),
    changedFiles: 2,
    author: { login: "bot", __typename: "Bot" },
  };
  const { prs } = readMergedHistory(repo, undefined, () => ({
    pullRequests: connection([n], 1),
  }));
  assert.equal(prs[0].author.is_bot, true);
  assert.equal(prs[0].changedFiles, 2);
  assert.equal(prs[0].files.length, 1);
});

test("file pagination failure never yields a misleading full report", () => {
  const n = pr(1, connection([path(1)], 2, "x"));
  assert.throws(
    () =>
      readMergedHistory(repo, undefined, (_, v) => {
        if (v.number === undefined) return { pullRequests: connection([n], 1) };
        return { pullRequest: { ...n, files: connection([path(1)], 2) } };
      }),
    /PR #1 文件.*重复/,
  );
});

test("request failures and invalid explicit limits are errors", () => {
  assert.throws(
    () =>
      readMergedHistory(repo, undefined, () => {
        throw Error("network");
      }),
    /network/,
  );
  for (const limit of [0, -1, 1.5, Infinity, "200"])
    assert.throws(
      () => readMergedHistory(repo, limit, () => assert.fail()),
      /--limit/,
    );
});
