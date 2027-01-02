import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { gather } from "../skills/author-paper-review/scripts/all.mjs";
import {
  arxivVersion,
  identities,
} from "../skills/author-paper-review/scripts/identity.mjs";
import {
  collect,
  crossref,
  search,
} from "../skills/author-paper-review/scripts/index.mjs";
import { mergeReports } from "../skills/author-paper-review/scripts/merge.mjs";
import {
  normalizeReviewId,
  pythonCandidates,
  runArxivScript,
} from "../skills/author-paper-review/scripts/review.mjs";
import { otherCasesForPaper, revisionComparison } from "../src/cases.mjs";
import { mergeLibrary } from "../src/library.mjs";

test("作者审查 Skill 跨平台 Python 调用、多摘要 ORCID、S2 节流与异常字段容错", async () => {
  // 1) review.mjs ID parsing accepts full ORCID & S2 URLs and cross-platform Python candidates.
  assert.equal(
    normalizeReviewId("https://orcid.org/0000-0002-1825-009x/?lang=en"),
    "0000-0002-1825-009X",
  );
  assert.equal(
    normalizeReviewId("https://www.semanticscholar.org/author/Ada/1741101"),
    "1741101",
  );
  assert.throws(() => normalizeReviewId("not-an-id"), /编号格式错误/);
  assert.deepEqual(
    pythonCandidates("win32").map(([cmd]) => cmd),
    ["py", "python", "python3"],
  );
  assert.deepEqual(
    pythonCandidates("linux").map(([cmd]) => cmd),
    ["python3", "python"],
  );

  const tried = [];
  const arxivRes = await runArxivScript("Ada", {
    platform: "win32",
    runner: async (cmd, args) => {
      tried.push(cmd);
      if (cmd === "py") {
        const err = new Error("spawn py ENOENT");
        err.code = "ENOENT";
        throw err;
      }
      assert.equal(args.at(-1), "Ada");
      return {
        stdout: JSON.stringify({
          source: "arXiv",
          query: "Ada",
          papers: [{ title: "T", arxiv: "2401.00001v1" }],
          error: "",
        }),
      };
    },
  });
  assert.deepEqual(tried, ["py", "python"]);
  assert.equal(arxivRes.error, "");
  assert.equal(arxivRes.papers.length, 1);

  // 2) ORCID collect reads across all work-summaries and skips malformed leading external IDs.
  const originalFetch = globalThis.fetch;
  try {
    globalThis.fetch = async (url) => {
      const u = String(url);
      if (u.includes("pub.orcid.org")) {
        return new Response(
          JSON.stringify({
            group: [
              {
                "external-ids": {
                  "external-id": [
                    {
                      "external-id-type": "DOI",
                      "external-id-value": "invalid-doi",
                      "external-id-relationship": "self",
                    },
                  ],
                },
                "work-summary": [
                  {
                    title: null,
                    "publication-date": null,
                    "put-code": 10,
                    "external-ids": { "external-id": [] },
                  },
                  {
                    title: { title: { value: "Recovered Title" } },
                    "publication-date": { year: { value: "2025" } },
                    "put-code": 11,
                    "external-ids": {
                      "external-id": [
                        {
                          "external-id-type": "doi",
                          "external-id-value": "10.1234/recovered",
                          "external-id-relationship": "self",
                        },
                        {
                          "external-id-type": "ARXIV",
                          "external-id-value": "2501.01234v2",
                          "external-id-relationship": "self",
                        },
                      ],
                    },
                  },
                ],
              },
            ],
          }),
          { status: 200 },
        );
      }
      throw new Error("unexpected " + u);
    };
    const orcidRes = await collect("0000-0002-1825-0097");
    assert.equal(orcidRes.papers.length, 1);
    assert.equal(orcidRes.papers[0].title, "Recovered Title");
    assert.equal(orcidRes.papers[0].year, "2025");
    assert.equal(orcidRes.papers[0].doi, "10.1234/recovered");
    assert.equal(orcidRes.papers[0].arxiv, "2501.01234v2");

    // 3) S2 collect uses w.url and avoids undefined paperId URL; gather paces S2 metadata before papers and guards missing Europe PMC fields.
    const s2Order = [];
    globalThis.fetch = async (url) => {
      const u = String(url);
      if (u.includes("/author/1741101?")) {
        s2Order.push("meta");
        return new Response(
          JSON.stringify({
            externalIds: { ORCID: "0000-0002-1825-0097" },
          }),
          { status: 200 },
        );
      }
      if (u.includes("/author/1741101/papers")) {
        s2Order.push("papers");
        return new Response(
          JSON.stringify({
            data: [
              {
                paperId: null,
                title: "Has URL Only",
                year: 2024,
                url: "https://example.org/p1",
                externalIds: {},
              },
              {
                paperId: null,
                title: "No ID No URL",
                year: 2023,
                externalIds: {},
              },
            ],
          }),
          { status: 200 },
        );
      }
      if (u.includes("api.crossref.org")) {
        return new Response(
          JSON.stringify({ message: { "total-results": 0, items: [] } }),
          { status: 200 },
        );
      }
      if (u.includes("api.openalex.org")) {
        return new Response(
          JSON.stringify({ results: [], meta: { next_cursor: null } }),
          { status: 200 },
        );
      }
      if (u.includes("europepmc")) {
        return new Response(
          JSON.stringify({
            hitCount: 1,
            resultList: {
              result: [{ title: "Missing Source ID", pubYear: "2024" }],
            },
          }),
          { status: 200 },
        );
      }
      throw new Error("unexpected " + u);
    };
    const gathered = await gather({ id: "1741101", name: "1741101" });
    assert.deepEqual(s2Order, ["meta", "papers"]);
    const s2Report = gathered.find((r) => r.source === "Semantic Scholar");
    assert.equal(s2Report.papers[0].url, "https://example.org/p1");
    assert.equal(s2Report.papers[1].url, undefined);
    const epmcReport = gathered.find((r) => r.source === "Europe PMC");
    assert.equal(epmcReport.papers[0].url, undefined);
  } finally {
    globalThis.fetch = originalFetch;
  }

  // 4) Python helper scripts parse arXiv error feeds, missing args, and S2 dedup safely.
  const py = pythonCandidates().find(
    ([cmd, prefix]) =>
      spawnSync(cmd, [...prefix, "-c", "import sys"], {
        stdio: "ignore",
      }).status === 0,
  );
  if (py) {
    const [cmd, prefix] = py;
    const pyCheck = spawnSync(
      cmd,
      [
        ...prefix,
        "-c",
        `
import io, importlib.util, types
def load(p):
    spec = importlib.util.spec_from_file_location("m", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m
arxiv = load("skills/author-paper-review/scripts/arxiv.py")
err_xml = io.StringIO('''<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/">
  <opensearch:totalResults>1</opensearch:totalResults>
  <entry>
    <id>https://arxiv.org/api/errors#incorrect_id_format</id>
    <title>Error</title>
    <summary>bad query</summary>
  </entry>
</feed>''')
try:
    arxiv.parse_feed(err_xml)
    raise AssertionError("expected ValueError")
except ValueError as e:
    assert "bad query" in str(e)
ok_xml = io.StringIO('''<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/">
  <opensearch:totalResults>1</opensearch:totalResults>
  <entry>
    <id>http://arxiv.org/abs/2401.01234v2</id>
    <title>Schrödinger α–β Test</title>
    <published>2024-01-02T00:00:00Z</published>
    <author><name>Łukasz</name></author>
  </entry>
</feed>''')
total, count, papers = arxiv.parse_feed(ok_xml)
assert total == 1 and count == 1 and papers[0]["arxiv"] == "2401.01234v2"
sem = load("skills/author-paper-review/scripts/semantic.py")
rows = sem.collect_records([
    types.SimpleNamespace(paperId="p1", title="A", year=2024, externalIds={"DOI": "10.1000/dup"}, url=None),
    types.SimpleNamespace(paperId="p2", title="B", year=2024, externalIds={"DOI": "10.1000/dup"}, url=None),
    types.SimpleNamespace(paperId=None, title="C", year=2023, externalIds=None, url=None),
])
assert len(rows) == 3
def flaky():
    yield types.SimpleNamespace(paperId="p1", title="Partial", year=2024, externalIds={}, url=None)
    raise RuntimeError("429")
partial = []
try:
    sem.collect_records(flaky(), partial)
except RuntimeError:
    pass
assert len(partial) == 1 and partial[0]["title"] == "Partial"
`,
      ],
      { encoding: "utf8" },
    );
    assert.equal(pyCheck.status, 0, pyCheck.stderr);
  }
});

test("ORCID collect 按摘要保留冲突标识、兼容时跨摘要补全并跳过空项", async () => {
  const originalFetch = globalThis.fetch;
  try {
    globalThis.fetch = async (url) => {
      assert.match(String(url), /pub\.orcid\.org/);
      return new Response(
        JSON.stringify({
          group: [
            // 1) A !== B: summary 0 has DOI A, summary 1 has DOI B + arXiv X; must NOT produce A + X or drop B.
            {
              "external-ids": {
                "external-id": [
                  {
                    "external-id-type": "doi",
                    "external-id-value": "10.1000/a",
                    "external-id-relationship": "self",
                  },
                  {
                    "external-id-type": "doi",
                    "external-id-value": "10.1000/b",
                    "external-id-relationship": "self",
                  },
                  {
                    "external-id-type": "arxiv",
                    "external-id-value": "2401.00001v1",
                    "external-id-relationship": "self",
                  },
                ],
              },
              "work-summary": [
                {
                  title: { title: { value: "Paper A" } },
                  "publication-date": { year: { value: "2024" } },
                  "put-code": 101,
                  "external-ids": {
                    "external-id": [
                      {
                        "external-id-type": "doi",
                        "external-id-value": "10.1000/a",
                        "external-id-relationship": "self",
                      },
                    ],
                  },
                },
                {
                  title: { title: { value: "Paper B" } },
                  "publication-date": { year: { value: "2024" } },
                  "put-code": 102,
                  "external-ids": {
                    "external-id": [
                      {
                        "external-id-type": "doi",
                        "external-id-value": "10.1000/b",
                        "external-id-relationship": "self",
                      },
                      {
                        "external-id-type": "arxiv",
                        "external-id-value": "2401.00001v1",
                        "external-id-relationship": "self",
                      },
                    ],
                  },
                },
              ],
            },
            // 2) A === B (case-insensitive) + trailing null summary: cross-fills arXiv X and skips null.
            {
              "external-ids": { "external-id": [] },
              "work-summary": [
                {
                  title: { title: { value: "Same DOI Paper" } },
                  "publication-date": { year: { value: "2025" } },
                  "put-code": 201,
                  "external-ids": {
                    "external-id": [
                      null,
                      {
                        "external-id-type": "doi",
                        "external-id-value": "10.1000/same",
                        "external-id-relationship": "self",
                      },
                    ],
                  },
                },
                {
                  title: null,
                  "publication-date": null,
                  "put-code": 202,
                  "external-ids": {
                    "external-id": [
                      {
                        "external-id-type": "DOI",
                        "external-id-value": "10.1000/SAME",
                        "external-id-relationship": "self",
                      },
                      {
                        "external-id-type": "arxiv",
                        "external-id-value": "2502.00002v1",
                        "external-id-relationship": "self",
                      },
                    ],
                  },
                },
                null,
              ],
            },
            // 3) Null group and null-only work-summary are skipped cleanly.
            null,
            { "external-ids": null, "work-summary": [null] },
            // 4) Ambiguous 3-way group (arXiv X, DOI C, DOI D) does not arbitrarily pair X with C or D.
            {
              "external-ids": { "external-id": [] },
              "work-summary": [
                {
                  title: { title: { value: "Ambiguous ArXiv" } },
                  "publication-date": { year: { value: "2023" } },
                  "put-code": 301,
                  "external-ids": {
                    "external-id": [
                      {
                        "external-id-type": "arxiv",
                        "external-id-value": "2303.00003v1",
                        "external-id-relationship": "self",
                      },
                    ],
                  },
                },
                {
                  title: { title: { value: "Ambiguous C" } },
                  "publication-date": { year: { value: "2023" } },
                  "put-code": 302,
                  "external-ids": {
                    "external-id": [
                      {
                        "external-id-type": "doi",
                        "external-id-value": "10.1000/c",
                        "external-id-relationship": "self",
                      },
                    ],
                  },
                },
                {
                  title: { title: { value: "Ambiguous D" } },
                  "publication-date": { year: { value: "2023" } },
                  "put-code": 303,
                  "external-ids": {
                    "external-id": [
                      {
                        "external-id-type": "doi",
                        "external-id-value": "10.1000/d",
                        "external-id-relationship": "self",
                      },
                    ],
                  },
                },
              ],
            },
          ],
        }),
        { status: 200 },
      );
    };

    const orcidRes = await collect("0000-0002-1825-0097");
    const byTitle = new Map(orcidRes.papers.map((p) => [p.title, p]));

    // A !== B kept separate with exact put-code provenance; never A + X.
    assert.equal(byTitle.get("Paper A")?.doi, "10.1000/a");
    assert.equal(byTitle.get("Paper A")?.arxiv, undefined);
    assert.equal(
      byTitle.get("Paper A")?.url,
      "https://orcid.org/0000-0002-1825-0097/work/101",
    );
    assert.equal(byTitle.get("Paper B")?.doi, "10.1000/b");
    assert.equal(byTitle.get("Paper B")?.arxiv, "2401.00001v1");
    assert.equal(
      byTitle.get("Paper B")?.url,
      "https://orcid.org/0000-0002-1825-0097/work/102",
    );

    // Feeding ORCID + external (B + X) into mergeReports keeps A and B cleanly separated without conflict.
    const merged = mergeReports([
      {
        source: "ORCID",
        papers: [byTitle.get("Paper A"), byTitle.get("Paper B")],
      },
      {
        source: "Crossref",
        papers: [
          {
            title: "Paper B External",
            year: "2024",
            doi: "10.1000/b",
            arxiv: "2401.00001v1",
          },
        ],
      },
    ]);
    assert.equal(merged.length, 2);
    assert.ok(merged.every((m) => !m.identityConflicts));
    const mergedA = merged.find((m) => m.doi === "10.1000/a");
    const mergedB = merged.find((m) => m.doi === "10.1000/b");
    assert.equal(mergedA?.arxiv, undefined);
    assert.equal(mergedB?.arxiv, "2401.00001v1");
    assert.deepEqual(mergedB?.sources.sort(), ["Crossref", "ORCID"]);

    // A === B still cross-fills arXiv and survives trailing null summary.
    assert.equal(byTitle.get("Same DOI Paper")?.doi, "10.1000/same");
    assert.equal(byTitle.get("Same DOI Paper")?.arxiv, "2502.00002v1");

    // 3-way ambiguous group keeps all three unmixed.
    assert.equal(byTitle.get("Ambiguous ArXiv")?.doi, undefined);
    assert.equal(byTitle.get("Ambiguous ArXiv")?.arxiv, "2303.00003v1");
    assert.equal(byTitle.get("Ambiguous C")?.arxiv, undefined);
    assert.equal(byTitle.get("Ambiguous D")?.arxiv, undefined);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("arxivVersion 解码百分号编码的 arXiv URL，拒绝畸形编码并打通合并与案件关联", () => {
  assert.equal(
    arxivVersion("https://arxiv.org/abs/hep-th%2F9901001v1"),
    "hep-th/9901001v1",
  );
  assert.equal(
    arxivVersion("https://arxiv.org/pdf/hep-th%2F9901001v2.pdf"),
    "hep-th/9901001v2",
  );
  assert.equal(
    arxivVersion("https://arxiv.org/html/hep-th%2F9901001v1/"),
    "hep-th/9901001v1",
  );
  assert.equal(
    arxivVersion("https://export.arxiv.org/abs/quant-ph%2f0301001"),
    "quant-ph/0301001",
  );
  for (const bad of [
    "https://arxiv.org/abs/hep-th%ZZ9901001v1",
    "https://arxiv.org/abs/%E0%A4%A",
    "https://arxiv.org/abs%2F2401.01234v1",
    "https://arxiv.org/abs/hep-th%2F9901001v1%2F",
    "https://arxiv.org/abs/hep-th%252F9901001v1",
  ]) {
    assert.equal(arxivVersion(bad), undefined, bad);
  }

  assert.deepEqual(
    identities({ url: "https://arxiv.org/abs/hep-th%2F9901001v1" }),
    { doi: [], arxiv: ["hep-th/9901001"], url: [] },
  );
  assert.deepEqual(
    identities({ url: "https://arxiv.org/abs/hep-th%ZZ9901001v1" }),
    {
      doi: [],
      arxiv: [],
      url: ["https://arxiv.org/abs/hep-th%ZZ9901001v1"],
    },
  );

  // mergeReports merges encoded and decoded arXiv URLs as one work.
  const merged = mergeReports([
    {
      source: "arXiv",
      papers: [
        { title: "Old Physics", url: "https://arxiv.org/abs/hep-th/9901001v1" },
      ],
    },
    {
      source: "ORCID",
      papers: [
        {
          title: "Old Physics",
          url: "https://arxiv.org/abs/hep-th%2F9901001v2",
        },
      ],
    },
  ]);
  assert.equal(merged.length, 1);
  assert.equal(merged[0].arxiv, "hep-th/9901001v1");
  assert.deepEqual(merged[0].sources, ["arXiv", "ORCID"]);

  // src/cases.mjs links encoded/decoded arXiv URLs and compares revisions.
  const c1 = {
    id: "PIR-2026-910001",
    paperUrl: "https://arxiv.org/abs/hep-th%2F9901001v1",
    evidence: [
      { id: "EVID-910001", source: "https://arxiv.org/abs/hep-th/9901001v2" },
    ],
  };
  const c2 = {
    id: "PIR-2026-910002",
    paperUrl: "https://arxiv.org/abs/hep-th/9901001v2",
    evidence: [],
  };
  assert.deepEqual(
    otherCasesForPaper([c1, c2], c1).map((c) => c.id),
    ["PIR-2026-910002"],
  );
  const diff = revisionComparison(c1);
  assert.equal(diff?.registered.version, "v1");
  assert.equal(diff?.cited.length, 1);
  assert.equal(diff?.cited[0].version, "v2");
});

test("OpenAlex 与 Europe PMC 分页容忍空项、校验响应格式、检测缺失游标并暴露提前结束与停滞", async () => {
  const originalFetch = globalThis.fetch;
  const orcidId = "0000-0002-1825-0097";
  async function runPagedScenario({ openAlex, epmc }) {
    globalThis.fetch = async (url) => {
      const u = String(url);
      if (u.includes("pub.orcid.org")) {
        if (u.endsWith("/person")) return Response.json({});
        return Response.json({ group: [] });
      }
      if (u.includes("api.crossref.org")) {
        return Response.json({ message: { "total-results": 0, items: [] } });
      }
      if (u.includes("api.openalex.org")) {
        return Response.json(openAlex(new URL(u).searchParams.get("cursor")));
      }
      if (u.includes("europepmc")) {
        return Response.json(epmc(new URL(u).searchParams.get("cursorMark")));
      }
      throw new Error("unexpected " + u);
    };
    const reports = await gather({ id: orcidId, name: orcidId });
    return Object.fromEntries(reports.map((r) => [r.source, r]));
  }

  try {
    // 1) Null/non-object items are skipped cleanly without false missing-cursor errors when count matches page length.
    const nullSafe = await runPagedScenario({
      openAlex: () => ({
        meta: { count: 3, next_cursor: null },
        results: [
          null,
          "bad-entry",
          {
            id: "https://openalex.org/W1",
            title: "OA Valid",
            publication_year: 2024,
            doi: "https://doi.org/10.1000/oa1",
          },
        ],
      }),
      epmc: () => ({
        hitCount: 3,
        resultList: {
          result: [
            null,
            42,
            {
              title: "EPMC Valid",
              pubYear: "2024",
              doi: "10.1000/epmc1",
              source: "MED",
              id: "123",
            },
          ],
        },
      }),
    });
    assert.equal(nullSafe.OpenAlex.error, "");
    assert.equal(nullSafe.OpenAlex.papers.length, 1);
    assert.equal(nullSafe.OpenAlex.papers[0].title, "OA Valid");
    assert.equal(nullSafe["Europe PMC"].error, "");
    assert.equal(nullSafe["Europe PMC"].papers.length, 1);
    assert.equal(nullSafe["Europe PMC"].papers[0].title, "EPMC Valid");

    // 2) Missing next cursor when more results are advertised reports 缺少下一页游标 instead of silent truncation.
    const truncated = await runPagedScenario({
      openAlex: () => ({
        meta: { count: 250, next_cursor: null },
        results: [
          null,
          {
            id: "https://openalex.org/W2",
            title: "OA Partial",
            publication_year: 2024,
          },
        ],
      }),
      epmc: () => ({
        hitCount: 250,
        resultList: {
          result: [{ title: "EPMC Partial", pubYear: "2024" }],
        },
      }),
    });
    assert.equal(truncated.OpenAlex.error, "缺少下一页游标");
    assert.equal(truncated.OpenAlex.papers.length, 1);
    assert.equal(truncated["Europe PMC"].error, "缺少下一页游标");
    assert.equal(truncated["Europe PMC"].papers.length, 1);

    // 3) Complete multi-page fetches finish with error === "" (including Europe PMC final-page echo when fetched >= hitCount).
    const completeMultiPage = await runPagedScenario({
      openAlex: (c) =>
        c === "*"
          ? {
              meta: { count: 2, next_cursor: "oa-2" },
              results: [{ title: "OA Page 1", publication_year: 2024 }],
            }
          : c === "oa-2"
            ? {
                meta: { count: 2, next_cursor: "oa-3" },
                results: [{ title: "OA Page 2", publication_year: 2023 }],
              }
            : { meta: { count: 2, next_cursor: null }, results: [] },
      epmc: (c) =>
        c === "*"
          ? {
              hitCount: 150,
              nextCursorMark: "epmc-2",
              resultList: {
                result: Array.from({ length: 100 }, (_, i) => ({
                  title: "EPMC Full 1-" + i,
                  pubYear: "2024",
                })),
              },
            }
          : {
              hitCount: 150,
              nextCursorMark: "epmc-2",
              resultList: {
                result: Array.from({ length: 50 }, (_, i) => ({
                  title: "EPMC Full 2-" + i,
                  pubYear: "2023",
                })),
              },
            },
    });
    assert.equal(completeMultiPage.OpenAlex.error, "");
    assert.equal(completeMultiPage.OpenAlex.papers.length, 2);
    assert.equal(completeMultiPage["Europe PMC"].error, "");
    assert.equal(completeMultiPage["Europe PMC"].papers.length, 150);

    // 4) Partial final page with count skew (Europe PMC cursor echo on cursor !== "*", or OpenAlex early empty page) preserves papers AND reports a visible incomplete warning.
    const partialSkew = await runPagedScenario({
      openAlex: (c) =>
        c === "*"
          ? {
              meta: { count: 2, next_cursor: "oa-2" },
              results: [{ title: "OA Skew 1", publication_year: 2024 }],
            }
          : { meta: { count: 2, next_cursor: null }, results: [] },
      epmc: (c) =>
        c === "*"
          ? {
              hitCount: 150,
              nextCursorMark: "epmc-2",
              resultList: {
                result: Array.from({ length: 100 }, (_, i) => ({
                  title: "EPMC 1-" + i,
                  pubYear: "2024",
                })),
              },
            }
          : {
              hitCount: 150,
              nextCursorMark: "epmc-2",
              resultList: {
                result: Array.from({ length: 48 }, (_, i) => ({
                  title: "EPMC 2-" + i,
                  pubYear: "2023",
                })),
              },
            },
    });
    assert.equal(partialSkew.OpenAlex.papers.length, 1);
    assert.equal(partialSkew.OpenAlex.error, "分页提前结束，仅获取 1/2 条");
    assert.equal(partialSkew["Europe PMC"].papers.length, 148);
    assert.equal(
      partialSkew["Europe PMC"].error,
      "分页提前结束，仅获取 148/150 条",
    );

    // 5) Europe PMC first-request echo of "*" with hitCount: 250 and 1 item reports 分页停滞 instead of silent success.
    const firstPageEcho = await runPagedScenario({
      openAlex: () => ({ results: [], meta: { count: 0, next_cursor: null } }),
      epmc: () => ({
        hitCount: 250,
        nextCursorMark: "*",
        resultList: {
          result: [{ title: "EPMC First Echo", pubYear: "2024" }],
        },
      }),
    });
    assert.equal(firstPageEcho["Europe PMC"].error, "分页停滞");
    assert.equal(firstPageEcho["Europe PMC"].papers.length, 1);
    assert.equal(
      firstPageEcho["Europe PMC"].papers[0].title,
      "EPMC First Echo",
    );

    // 6) Full-page cursor echo on Europe PMC and cursor echo on OpenAlex report 分页停滞.
    const fullPageStagnation = await runPagedScenario({
      openAlex: () => ({
        meta: { count: 10, next_cursor: "*" },
        results: [{ title: "OA Stuck", publication_year: 2024 }],
      }),
      epmc: () => ({
        hitCount: 250,
        nextCursorMark: "*",
        resultList: {
          result: Array.from({ length: 100 }, (_, i) => ({
            title: "EPMC Stuck " + i,
            pubYear: "2024",
          })),
        },
      }),
    });
    assert.equal(fullPageStagnation.OpenAlex.error, "分页停滞");
    assert.equal(fullPageStagnation["Europe PMC"].error, "分页停滞");
    assert.equal(fullPageStagnation["Europe PMC"].papers.length, 100);

    // 7) Europe PMC multi-step cursor cycle (* -> c2 -> *) on partial pages reports 分页停滞.
    const cycle = await runPagedScenario({
      openAlex: () => ({ results: [], meta: { count: 0, next_cursor: null } }),
      epmc: (c) =>
        c === "*"
          ? {
              hitCount: 250,
              nextCursorMark: "c2",
              resultList: { result: [{ title: "Cycle 1", pubYear: "2024" }] },
            }
          : {
              hitCount: 250,
              nextCursorMark: "*",
              resultList: { result: [{ title: "Cycle 2", pubYear: "2024" }] },
            },
    });
    assert.equal(cycle["Europe PMC"].error, "分页停滞");
    assert.equal(cycle["Europe PMC"].papers.length, 2);

    // 8) Malformed non-array results / resultList.result on page 2 preserve page 1 papers and report 响应格式错误.
    for (const [badOa, badEpmc] of [
      [
        { meta: { count: 2 }, results: { title: "B" } },
        { hitCount: 2, resultList: { result: { title: "B" } } },
      ],
      [
        { meta: { count: 2 }, results: null },
        { hitCount: 2, resultList: { result: null } },
      ],
      [null, { hitCount: 2, resultList: "bad" }],
      [[], null],
    ]) {
      const malformed = await runPagedScenario({
        openAlex: (c) =>
          c === "*"
            ? {
                meta: { count: 2, next_cursor: "2" },
                results: [
                  {
                    id: "https://openalex.org/W1",
                    title: "OA Page 1",
                    publication_year: 2024,
                  },
                ],
              }
            : badOa,
        epmc: (c) =>
          c === "*"
            ? {
                hitCount: 2,
                nextCursorMark: "2",
                resultList: {
                  result: [{ title: "EPMC Page 1", pubYear: "2024" }],
                },
              }
            : badEpmc,
      });
      assert.equal(malformed.OpenAlex.papers.length, 1);
      assert.equal(malformed.OpenAlex.papers[0].title, "OA Page 1");
      assert.equal(malformed.OpenAlex.error, "响应格式错误");
      assert.equal(malformed["Europe PMC"].papers.length, 1);
      assert.equal(malformed["Europe PMC"].papers[0].title, "EPMC Page 1");
      assert.equal(malformed["Europe PMC"].error, "响应格式错误");
    }

    // 9) Empty page 2 with declared total=2 (1/2) preserves page 1 paper and reports 分页提前结束，仅获取 1/2 条 for both OpenAlex and Europe PMC (with or without echoed cursor).
    for (const page2Cursor of [undefined, null, "2"]) {
      const emptyPageTwo = await runPagedScenario({
        openAlex: (c) =>
          c === "*"
            ? {
                meta: { count: 2, next_cursor: "2" },
                results: [
                  {
                    id: "https://openalex.org/W10",
                    title: "OA Empty P2",
                    publication_year: 2024,
                  },
                ],
              }
            : { meta: { count: 2, next_cursor: page2Cursor }, results: [] },
        epmc: (c) =>
          c === "*"
            ? {
                hitCount: 2,
                nextCursorMark: "2",
                resultList: {
                  result: [{ title: "EPMC Empty P2", pubYear: "2024" }],
                },
              }
            : {
                hitCount: 2,
                ...(page2Cursor !== undefined
                  ? { nextCursorMark: page2Cursor }
                  : {}),
                resultList: { result: [] },
              },
      });
      assert.equal(emptyPageTwo.OpenAlex.papers.length, 1);
      assert.equal(emptyPageTwo.OpenAlex.papers[0].title, "OA Empty P2");
      assert.equal(emptyPageTwo.OpenAlex.error, "分页提前结束，仅获取 1/2 条");
      assert.equal(emptyPageTwo["Europe PMC"].papers.length, 1);
      assert.equal(emptyPageTwo["Europe PMC"].papers[0].title, "EPMC Empty P2");
      assert.equal(
        emptyPageTwo["Europe PMC"].error,
        "分页提前结束，仅获取 1/2 条",
      );
    }

    // 10) Empty first page with declared total=2 (0/2) reports 分页提前结束，仅获取 0/2 条 for both sources.
    const emptyZeroOfTwo = await runPagedScenario({
      openAlex: () => ({ meta: { count: 2, next_cursor: null }, results: [] }),
      epmc: () => ({
        hitCount: 2,
        nextCursorMark: "*",
        resultList: { result: [] },
      }),
    });
    assert.equal(emptyZeroOfTwo.OpenAlex.papers.length, 0);
    assert.equal(emptyZeroOfTwo.OpenAlex.error, "分页提前结束，仅获取 0/2 条");
    assert.equal(emptyZeroOfTwo["Europe PMC"].papers.length, 0);
    assert.equal(
      emptyZeroOfTwo["Europe PMC"].error,
      "分页提前结束，仅获取 0/2 条",
    );

    // 11) Empty first page with declared total=0 (0/0) or missing total finishes cleanly with error === "".
    for (const [oaResp, epmcResp] of [
      [
        { meta: { count: 0, next_cursor: null }, results: [] },
        { hitCount: 0, nextCursorMark: "*", resultList: { result: [] } },
      ],
      [{ results: [] }, { resultList: { result: [] } }],
    ]) {
      const cleanEmpty = await runPagedScenario({
        openAlex: () => oaResp,
        epmc: () => epmcResp,
      });
      assert.equal(cleanEmpty.OpenAlex.papers.length, 0);
      assert.equal(cleanEmpty.OpenAlex.error, "");
      assert.equal(cleanEmpty["Europe PMC"].papers.length, 0);
      assert.equal(cleanEmpty["Europe PMC"].error, "");
    }

    // 12) Single-page completion with declared total=1 (1/1) finishes cleanly with error === "" for both sources.
    const singleOneOfOne = await runPagedScenario({
      openAlex: () => ({
        meta: { count: 1, next_cursor: null },
        results: [
          {
            id: "https://openalex.org/W11",
            title: "OA Single",
            publication_year: 2024,
          },
        ],
      }),
      epmc: () => ({
        hitCount: 1,
        nextCursorMark: "*",
        resultList: {
          result: [{ title: "EPMC Single", pubYear: "2024" }],
        },
      }),
    });
    assert.equal(singleOneOfOne.OpenAlex.papers.length, 1);
    assert.equal(singleOneOfOne.OpenAlex.papers[0].title, "OA Single");
    assert.equal(singleOneOfOne.OpenAlex.error, "");
    assert.equal(singleOneOfOne["Europe PMC"].papers.length, 1);
    assert.equal(singleOneOfOne["Europe PMC"].papers[0].title, "EPMC Single");
    assert.equal(singleOneOfOne["Europe PMC"].error, "");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("library 模式导入含 id/query 的 Paper Broadside 导出时不泄漏信封来源且保留真实来源", () => {
  const broadsideExport = {
    name: "Ada Lovelace",
    id: "0000-0002-1825-0097",
    source: "Paper Broadside",
    papers: [
      {
        title: "ArXiv Preprint",
        arxiv: "2401.01234v1",
        url: "https://example.org/preprint-landing",
        versions: [
          {
            title: "ArXiv Preprint",
            arxiv: "2401.01234v1",
            source: "arXiv",
          },
        ],
      },
    ],
  };

  const direct = mergeReports([broadsideExport], { library: true });
  assert.equal(direct.length, 1);
  assert.deepEqual(direct[0].sources, ["arXiv"]);
  assert.equal(direct[0].needsIdentityCheck, true);

  const items = [];
  mergeLibrary(items, broadsideExport);
  assert.equal(items.length, 1);
  assert.deepEqual(items[0].sources, ["arXiv"]);
  assert.equal(items[0].needsIdentityCheck, true);

  // Re-importing with query as well remains a fixed point with no envelope leak.
  const withQuery = {
    ...broadsideExport,
    query: "Ada",
    papers: structuredClone(items),
  };
  const again = [];
  mergeLibrary(again, withQuery);
  assert.deepEqual(again, items);

  // Non-Broadside sources keep their composite id/query labels and filenames intact.
  const realSources = mergeReports(
    [
      {
        source: "ORCID",
        id: "0000-0002-1825-0097",
        papers: [{ title: "Published", doi: "10.1000/pub" }],
      },
      {
        source: "arXiv",
        query: "Ada",
        papers: [{ title: "Only ArXiv", arxiv: "2402.00001v1" }],
      },
      {
        source: "Paper Broadside Notes.bib",
        papers: [{ title: "Bib Paper", doi: "10.1000/bib" }],
      },
      {
        source: "Paper Broadside",
        id: "0000-0002-1825-0097",
        papers: [
          {
            title: "Explicit Wrapper Source",
            arxiv: "2403.00001v1",
            url: "https://example.org/explicit",
            source: "Crossref",
            versions: [
              {
                title: "Explicit Wrapper Source",
                arxiv: "2403.00001v1",
                source: "arXiv",
              },
            ],
          },
        ],
      },
    ],
    { library: true },
  );
  const byTitle = new Map(realSources.map((p) => [p.title, p]));
  assert.deepEqual(byTitle.get("Published")?.sources, [
    "ORCID 0000-0002-1825-0097",
  ]);
  assert.equal(byTitle.get("Published")?.needsIdentityCheck, false);
  assert.deepEqual(byTitle.get("Only ArXiv")?.sources, ["arXiv Ada"]);
  assert.equal(byTitle.get("Only ArXiv")?.needsIdentityCheck, true);
  assert.deepEqual(byTitle.get("Bib Paper")?.sources, [
    "Paper Broadside Notes.bib",
  ]);
  assert.deepEqual(byTitle.get("Explicit Wrapper Source")?.sources, [
    "arXiv",
    "Crossref",
  ]);
  assert.equal(
    byTitle.get("Explicit Wrapper Source")?.needsIdentityCheck,
    false,
  );
});

test("collect 与 crossref 规范化 ORCID/S2 链接，search 校验来源并安全格式化空 paperCount", async () => {
  const originalFetch = globalThis.fetch;
  const seenUrls = [];
  try {
    globalThis.fetch = async (url) => {
      const u = String(url);
      seenUrls.push(u);
      if (u === "https://pub.orcid.org/v3.0/0000-0002-1825-009X/works") {
        return Response.json({
          group: [
            {
              "work-summary": [
                {
                  title: { title: { value: "ORCID URL Work" } },
                  "publication-date": { year: { value: "2025" } },
                  "put-code": 77,
                  "external-ids": { "external-id": [] },
                },
              ],
            },
          ],
        });
      }
      if (
        u.startsWith(
          "https://api.semanticscholar.org/graph/v1/author/1741101/papers?",
        )
      ) {
        return Response.json({
          data: [
            {
              paperId: "p1",
              title: "S2 URL Work",
              year: 2024,
              externalIds: { DOI: "10.1000/s2" },
            },
          ],
        });
      }
      if (u.startsWith("https://api.crossref.org/works?")) {
        assert.match(u, /filter=orcid%3A0000-0002-1825-009X/);
        return Response.json({
          message: {
            "total-results": 1,
            items: [
              {
                DOI: "10.1000/cr",
                title: ["Crossref URL Work"],
                published: { "date-parts": [[2025]] },
              },
            ],
          },
        });
      }
      if (u.includes("api.semanticscholar.org/graph/v1/author/search")) {
        return Response.json({
          data: [
            {
              authorId: "1",
              name: "Null With Affil",
              affiliations: ["MIT"],
              paperCount: null,
            },
            {
              authorId: "2",
              name: "Null Bare",
              affiliations: [],
              paperCount: null,
            },
            {
              authorId: "3",
              name: "Zero Count",
              affiliations: ["Oxford"],
              paperCount: 0,
            },
            {
              authorId: "4",
              name: "Normal Count",
              affiliations: null,
              paperCount: 12,
            },
          ],
        });
      }
      if (u.includes("pub.orcid.org/v3.0/expanded-search/")) {
        return Response.json({
          "expanded-result": [
            {
              "orcid-id": "0000-0002-1825-0097",
              "credit-name": "Ada Lovelace",
              "institution-name": ["Analytical Engine Lab"],
            },
          ],
        });
      }
      throw new Error("unexpected " + u);
    };

    // 1) collect() accepts ORCID URLs, padded IDs, and S2 author URLs.
    const orcidFromUrl = await collect(
      "  https://orcid.org/0000-0002-1825-009x/?lang=en  ",
    );
    assert.equal(orcidFromUrl.id, "0000-0002-1825-009X");
    assert.equal(orcidFromUrl.source, "ORCID");
    assert.equal(
      orcidFromUrl.papers[0].url,
      "https://orcid.org/0000-0002-1825-009X/work/77",
    );

    const s2FromUrl = await collect(
      "https://www.semanticscholar.org/author/Ada-Lovelace/1741101?sort=pub-date",
    );
    assert.equal(s2FromUrl.id, "1741101");
    assert.equal(s2FromUrl.source, "Semantic Scholar");
    assert.equal(s2FromUrl.papers[0].title, "S2 URL Work");

    const s2Padded = await collect("  1741101  ");
    assert.equal(s2Padded.id, "1741101");
    assert.equal(s2Padded.source, "Semantic Scholar");

    for (const bad of ["not-an-id", "", null, "https://orcid.org/12345"]) {
      await assert.rejects(() => collect(bad), /无效的作者编号/);
    }

    // 2) crossref() accepts ORCID URLs / padded ORCIDs and rejects S2 / invalid IDs.
    const crFromUrl = await crossref(
      "  https://www.orcid.org/0000-0002-1825-009x/?lang=en#top  ",
    );
    assert.equal(crFromUrl.id, "0000-0002-1825-009X");
    assert.equal(crFromUrl.papers.length, 1);
    for (const bad of [
      "1741101",
      "https://www.semanticscholar.org/author/Ada/1741101",
      "not-an-id",
      null,
    ]) {
      await assert.rejects(() => crossref(bad), /请提供 ORCID/);
    }

    // 3) search() normalizes case/whitespace on source, formats paperCount safely, and rejects unknown sources.
    const s2Results = await search("Ada", " S2 ");
    assert.deepEqual(
      s2Results.map((a) => [a.name, a.info]),
      [
        ["Null With Affil", "MIT"],
        ["Null Bare", ""],
        ["Zero Count", "Oxford · 0 篇"],
        ["Normal Count", "12 篇"],
      ],
    );

    const orcidResults = await search("Ada", " ORCID ");
    assert.equal(orcidResults.length, 1);
    assert.equal(orcidResults[0].name, "Ada Lovelace");

    const callsBeforeInvalid = seenUrls.length;
    for (const badSource of ["openalex", "crossref", "", null]) {
      await assert.rejects(() => search("Ada", badSource), /不支持的检索来源/);
      await assert.rejects(
        () => search("0000-0002-1825-0097", badSource),
        /不支持的检索来源/,
      );
    }
    assert.equal(seenUrls.length, callsBeforeInvalid);
  } finally {
    globalThis.fetch = originalFetch;
  }
});
