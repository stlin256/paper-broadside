/** Read merged PR history without relying on a search-result window. */
import { execFileSync } from "node:child_process";

const pageSize = 50;
const maxBuffer = 32 * 1024 * 1024;
const fileFields = `totalCount pageInfo { hasNextPage endCursor } nodes { path }`;
const historyQuery = `query($owner: String!, $name: String!, $first: Int!, $cursor: String) {
  repository(owner: $owner, name: $name) {
    pullRequests(first: $first, after: $cursor, states: MERGED, baseRefName: "main",
      orderBy: {field: CREATED_AT, direction: DESC}) {
      totalCount pageInfo { hasNextPage endCursor }
      nodes { number url mergedAt headRefOid mergeCommit { oid }
        author { login __typename ... on User { databaseId } }
        changedFiles files(first: 100) { ${fileFields} }
      }
    }
  }
}`;
const filesQuery = `query($owner: String!, $name: String!, $number: Int!, $cursor: String!) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $number) { number headRefOid changedFiles
      files(first: 100, after: $cursor) { ${fileFields} }
    }
  }
}`;

function graphql(query, variables) {
  const args = [
    "api",
    "graphql",
    "--hostname",
    "github.com",
    "-f",
    `query=${query}`,
  ];
  for (const [key, value] of Object.entries(variables)) {
    if (value !== undefined)
      args.push(typeof value === "number" ? "-F" : "-f", `${key}=${value}`);
  }
  const response = JSON.parse(
    execFileSync("gh", args, { encoding: "utf8", maxBuffer }),
  );
  if (response.errors?.length || !response.data?.repository)
    throw Error("GitHub GraphQL 未返回完整仓库数据");
  return response.data.repository;
}

// Verify both the advertised count and the cursor chain. In particular, a
// repeated/missing cursor or a moving total is an error, not a successful scan.
function collect(firstPage, nextPage, keyOf, label, limit) {
  const nodes = [],
    seen = new Set(),
    cursors = new Set();
  const total = firstPage?.totalCount;
  let page = firstPage;
  for (;;) {
    if (
      !Number.isSafeInteger(total) ||
      total < 0 ||
      page?.totalCount !== total ||
      !Array.isArray(page.nodes) ||
      typeof page.pageInfo?.hasNextPage !== "boolean"
    )
      throw Error(`${label} 分页数据不完整或总数变化，请重新扫描`);
    for (const node of page.nodes) {
      const key = keyOf(node);
      if (key === undefined || seen.has(key))
        throw Error(`${label} 包含无效或重复记录，请重新扫描`);
      seen.add(key);
      nodes.push(node);
    }
    const more = page.pageInfo.hasNextPage;
    const expectedMore = nodes.length < total;
    if (
      nodes.length > total ||
      more !== expectedMore ||
      (more && !page.nodes.length)
    )
      throw Error(`${label} 分页数量与总数不符，请重新扫描`);
    if (!more || (limit !== undefined && nodes.length >= limit)) break;
    const cursor = page.pageInfo.endCursor;
    if (typeof cursor !== "string" || !cursor || cursors.has(cursor))
      throw Error(`${label} 分页游标缺失或重复，请重新扫描`);
    cursors.add(cursor);
    page = nextPage(cursor, nodes.length);
  }
  return { nodes: limit === undefined ? nodes : nodes.slice(0, limit), total };
}

const numberOf = (p) =>
  Number.isSafeInteger(p?.number) && p.number > 0 ? p.number : undefined;
const pathOf = (f) =>
  typeof f?.path === "string" && f.path ? f.path : undefined;

/** The returned records retain the gh pr list JSON shape used by reconcile. */
export function readMergedHistory(repo, limit, request = graphql) {
  if (limit !== undefined && (!Number.isSafeInteger(limit) || limit < 1))
    throw Error("--limit 须为正整数");
  const [owner, name] = repo.split("/");
  const historyPage = (cursor, count = 0) =>
    request(historyQuery, {
      owner,
      name,
      cursor,
      first: limit === undefined ? pageSize : Math.min(pageSize, limit - count),
    })?.pullRequests;
  const { nodes, total } = collect(
    historyPage(),
    historyPage,
    numberOf,
    "合并 PR",
    limit,
  );
  const prs = nodes.map(({ files, author, ...pr }) => {
    // A null file connection is retained as unknown, so reconcile marks the
    // row uncertain. Otherwise enumerate all pages, even beyond 100 files.
    const paths =
      files === null
        ? null
        : collect(
            files,
            (cursor) => {
              const current = request(filesQuery, {
                owner,
                name,
                number: pr.number,
                cursor,
              })?.pullRequest;
              if (
                current?.number !== pr.number ||
                current.headRefOid !== pr.headRefOid ||
                current.changedFiles !== pr.changedFiles
              )
                throw Error(
                  `PR #${pr.number} 文件分页期间版本变化，请重新扫描`,
                );
              return current.files;
            },
            pathOf,
            `PR #${pr.number} 文件`,
          ).nodes;
    return {
      ...pr,
      author: author
        ? {
            login: author.login,
            databaseId: author.databaseId,
            __typename: author.__typename ?? null,
            is_bot: author.__typename === "Bot",
          }
        : null,
      files: paths,
    };
  });
  return {
    prs,
    scope: {
      source: "gh",
      limit: limit ?? null,
      limitReached: limit !== undefined && prs.length >= limit,
      total,
      omitted: total - prs.length,
      complete: prs.length === total,
    },
  };
}
