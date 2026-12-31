import test from "node:test";
import assert from "node:assert/strict";
import { data, validate } from "./check.mjs";
import { searchText } from "../src/search-text.mjs";
test("registry", () => validate(data));
test("case search indexes values without JSON keys, escapes or duplicate text", () => {
  const text = searchText({
    title: 'A "Quoted" Paper',
    evidence: [
      {
        review: "已复核",
        replicated: false,
        attachments: [{ label: "Test.py" }],
      },
    ],
    events: [{ description: "已更新", source: "test.py" }],
    score: 0,
  });
  assert.deepEqual(text.split("\n"), [
    'a "quoted" paper',
    "已复核",
    "test.py",
    "已更新",
    "0",
  ]);
});
for (const [name, mutate] of Object.entries({
  duplicate: (d) => d.cases.push(d.cases[0]),
  claim: (d) => d.cases.push({ ...d.cases[0], id: "PIR-2000-000001" }),
  doi: (d) => (d.cases[0].doi = "x"),
  missing: (d) => delete d.evidence[0].source,
  unsafe: (d) => (d.evidence[0].source = "javascript:alert(1)"),
  orphan: (d) => (d.events[0].caseId = "PIR-2000-000001"),
  cycle: (d) => (d.evidence[0].parents = [d.evidence[0].id]),
  assessment: (d) => (d.cases[0].level = "E3"),
  status: (d) => (d.cases[0].status = "更正"),
  score: (d) => (d.evidence[0].detector = { score: 1 }),
})) {
  test(name, () => {
    const copy = structuredClone(data);
    mutate(copy);
    assert.throws(() => validate(copy));
  });
}

test("preprints may use stable URLs without a DOI", () => {
  const copy = structuredClone(data);
  const c = copy.cases[0];
  delete c.doi;
  delete c.paperUrl;
  assert.throws(() => validate(copy));
  c.paperUrl = "https://arxiv.org/abs/2405.00332v4";
  validate(copy);
});
import { manifest, markdown, pack } from "../src/bundle.mjs";
import { describe, filesFor, maxTextBytes } from "../src/attachments.mjs";
import { parseTable, readText, renderMarkdown } from "../src/preview.mjs";
import { highlight } from "../src/highlight.mjs";
test("reader groups registered files without duplicating code or treating articles as attachments", () => {
  const url = "https://github.com/org/project/blob/abc123/check.py#L3-L8";
  const e = {
    id: "EVID-000005",
    materials: "https://example.org/article",
    code: url,
    attachments: [{ label: "复核脚本", url }],
  };
  assert.deepEqual(filesFor(e), [
    { url, evidence: e.id, label: "复核脚本", kind: "text" },
  ]);
  assert.equal(
    describe(url).raw,
    "https://raw.githubusercontent.com/org/project/abc123/check.py",
  );
  assert.equal(describe("https://example.org/x.PDF#page=20").kind, "pdf");
  assert.equal(describe("https://example.org/demo.html").kind, "link");
  assert.equal(
    filesFor({ ...e, materials: "https://example.org/README.md" }).length,
    2,
  );
});
test("reader keeps attachment markup and embedded resources inert", async () => {
  const html = await renderMarkdown(
    "# Heading\n\n<script>bad()</script> ![x](https://example.org/a.png) [x](javascript:bad) [表](evidence/tab.csv)",
  );
  assert.match(html, /<h1>Heading/);
  assert.match(html, /href="evidence\/tab.csv"/);
  assert.doesNotMatch(html, /<script|<img|href="javascript:/i);
});
test("source highlighting uses file extensions and keeps markup inert", () => {
  const source = 'def check():\n    return "<script>1</script>"  # 复核\n';
  const html = highlight(source, describe("https://example.org/check.PY").ext);
  assert.match(html, /class="hljs-keyword">def</);
  assert.match(html, /class="hljs-comment"># 复核</);
  assert.match(html, /&lt;script&gt;/);
  assert.doesNotMatch(html, /<script/i);
  for (const [lang, sample] of Object.entries({
    js: "const x = 42;",
    ts: "const x: number = 42;",
    sh: 'echo "hello"',
    json: '{"value": true}',
    jsonl: '{"a": 1}\n{"b": 2}',
    yml: "enabled: true",
    r: "if (TRUE) return(1)",
    cpp: "int main() { return 0; }",
  }))
    assert.match(highlight(sample, lang), /class="hljs-/, lang);
  assert.equal(highlight(source, "unknown"), "");
  assert.equal(highlight("x".repeat(256 * 1024), "py"), "");
});
test("Markdown uses the same highlighter and escapes unsupported fences", async () => {
  const html = await renderMarkdown(
    '~~~python\nprint("ok")\n~~~\n\n```sh\necho "test"\n```\n\n~~~unknown\n<img src=x>\n~~~',
  );
  assert.match(html, /class="hljs-built_in">print</);
  assert.match(html, /class="hljs-string">&quot;test&quot;</);
  assert.match(html, /&lt;img src=x&gt;/);
  assert.doesNotMatch(html, /<img/i);
});
test("reader preserves quoted cells, newlines and leading zeroes and limits local text", async () => {
  const csv = 'id,notes\r\n001,"a,b\nline"\r\n';
  const text = await readText({ local: new File([csv], "test.csv") });
  assert.equal(text, csv);
  assert.deepEqual(await parseTable(text, "csv"), [
    ["id", "notes"],
    ["001", "a,b\nline"],
  ]);
  assert.equal(await parseTable('col\n"missing', "csv"), undefined);
  await assert.rejects(
    readText({
      local: new File([new Uint8Array(maxTextBytes + 1)], "big.txt"),
    }),
    RangeError,
  );
});
import { unzipSync, strFromU8 } from "fflate";
test("attachment bundle preserves contents, links and duplicate filenames", async () => {
  const items = manifest([
    new File(["test1"], "图 1.png"),
    new File(["test2"], "图 1.png"),
    new File(["test3"], "../file.csv"),
  ]);
  const md = markdown("记录", items);
  const zip = unzipSync(await pack("review-test", md, items));
  assert.equal(Object.keys(zip).length, 4);
  assert.equal(strFromU8(zip["submissions/review-test/README.md"]), md);
  for (const [i, item] of items.entries()) {
    assert.equal(
      strFromU8(zip["submissions/review-test/" + item.path]),
      "test" + (i + 1),
    );
    assert(!item.path.includes("../"));
    assert(md.includes(encodeURIComponent(item.path.slice(9))));
  }
});
test("optional evidence attachments", () => {
  const d = structuredClone(data);
  d.evidence[0].attachments = [
    { label: "复算", url: "https://example.org/table.csv" },
  ];
  validate(d);
  d.evidence[0].attachments[0].url = "file:///tmp/x";
  assert.throws(() => validate(d));
});
test("optional evidence model", () => {
  const d = structuredClone(data);
  d.evidence[0].model = "GPT-6";
  validate(d);
  d.evidence[0].model = " ";
  assert.throws(() => validate(d));
});
import { readFile } from "../src/bibliography.mjs";
test("Scholar BibTeX and RIS import", () => {
  for (const [text, file] of [
    ["@article{key,title={Example},doi={10.1234/example}}", "x.bib"],
    ["TY  - JOUR\nTI  - Example\nDO  - 10.1234/example\nER  - ", "x.ris"],
  ]) {
    const [p] = readFile(text, file).papers;
    assert.equal(p.doi, "10.1234/example");
  }
});
import { mergeReports } from "../skills/author-paper-review/scripts/merge.mjs";
for (const [field, first, second] of [
  [
    "doi",
    { arxiv: "2401.01234v1" },
    { arxiv: "2401.01234v2", doi: "10.1234/example" },
  ],
  [
    "arxiv",
    { doi: "10.1234/example" },
    { doi: "10.1234/example", arxiv: "2401.01234v2" },
  ],
  [
    "url",
    { doi: "10.1234/example" },
    { doi: "10.1234/example", url: "https://example.org/paper" },
  ],
]) {
  test("review merge retains a later " + field, () => {
    const reports = [
      { source: "ORCID", papers: [{ title: "Example", ...first }] },
      { source: "arXiv", papers: [{ title: "Example", ...second }] },
    ];
    const before = structuredClone(reports);
    const [row, extra] = mergeReports(reports);
    assert.equal(extra, undefined);
    assert.equal(row[field], second[field]);
    assert.equal(row.versions.length, 2);
    assert.deepEqual(row.sources, ["ORCID", "arXiv"]);
    assert.equal(row.needsIdentityCheck, false);
    assert.deepEqual(reports, before);
  });
}
test("review merge preserves identifiers and aliases across a late bridge", () => {
  const reports = [
    { source: "arXiv", papers: [{ arxiv: "2401.01234v1" }] },
    {
      source: "Crossref",
      papers: [{ doi: "10.1234/example", url: "https://example.org/paper" }],
    },
    {
      source: "ORCID",
      papers: [{ arxiv: "2401.01234v2", url: "https://example.org/paper" }],
    },
    { source: "OpenAlex", papers: [{ doi: "10.1234/example" }] },
    { source: "arXiv", papers: [{ arxiv: "2401.01234v3" }] },
  ];
  const before = structuredClone(reports);
  const rows = mergeReports(reports);
  assert.equal(rows.length, 1);
  assert.equal(rows[0].doi, "10.1234/example");
  assert.equal(rows[0].arxiv, "2401.01234v1");
  assert.equal(rows[0].url, "https://example.org/paper");
  assert.equal(rows[0].versions.length, 5);
  assert.deepEqual(rows[0].sources, ["arXiv", "Crossref", "ORCID", "OpenAlex"]);
  assert.equal(rows[0].needsIdentityCheck, false);
  assert.deepEqual(reports, before);
});
test("review merge keeps DOI case and arXiv version matching", () => {
  const rows = mergeReports([
    { source: "ORCID", papers: [{ doi: "10.1234/EXAMPLE" }] },
    {
      source: "Crossref",
      papers: [{ doi: "10.1234/example", arxiv: "2401.01234v1" }],
    },
    { source: "arXiv", papers: [{ arxiv: "2401.01234v2" }] },
  ]);
  assert.equal(rows.length, 1);
  assert.equal(rows[0].doi, "10.1234/EXAMPLE");
  assert.equal(rows[0].arxiv, "2401.01234v1");
  assert.equal(rows[0].versions.length, 3);
});
test("review merge does not identify papers by title alone", () => {
  const rows = mergeReports([
    {
      source: "arXiv",
      papers: [
        { title: "Example", arxiv: "2401.01234v1" },
        { title: "Example", arxiv: "2401.01235v1" },
        { title: "Example" },
      ],
    },
    {
      source: "Crossref",
      papers: [
        { title: "Example", doi: "10.1234/example" },
        { title: "Example" },
      ],
    },
  ]);
  assert.equal(rows.length, 5);
  assert.deepEqual(
    rows.map((row) => row.needsIdentityCheck),
    [true, true, true, false, false],
  );
});
test("review merge accepts empty and unavailable sources", () => {
  assert.deepEqual(mergeReports([]), []);
  assert.deepEqual(
    mergeReports([{ source: "Crossref", papers: [], error: "HTTP 503" }]),
    [],
  );
});
import { mergeCoverage, mergeLibrary } from "../src/library.mjs";
const bridgePapers = [
  {
    title: "Example",
    doi: "10.1234/example",
    url: "https://doi.org/10.1234/example",
  },
  { title: "Example", arxiv: "2401.01234", url: "https://example.org/paper" },
  {
    title: "Example",
    doi: "10.1234/example",
    url: "https://example.org/paper",
  },
];
test("library merge retains bridge identifiers in every source order", () => {
  for (const order of [
    [0, 1, 2],
    [0, 2, 1],
    [1, 0, 2],
    [1, 2, 0],
    [2, 0, 1],
    [2, 1, 0],
  ]) {
    const items = [];
    for (const i of order)
      mergeLibrary(items, {
        source: "source" + i,
        papers: [bridgePapers[i]],
      });
    assert.equal(items.length, 1, String(order));
    assert.equal(items[0].doi, "10.1234/example", String(order));
    assert.equal(items[0].arxiv, "2401.01234", String(order));
    assert.equal(items[0].versions.length, 3);
    assert.equal(items[0].sources.length, 3);
    // Only serialized records survive a download and fresh import, not the key map.
    const fresh = [];
    mergeLibrary(
      fresh,
      JSON.parse(JSON.stringify({ source: "Paper Broadside", papers: items })),
    );
    mergeLibrary(fresh, {
      source: "arXiv",
      papers: [
        {
          title: "Example",
          arxiv: "2401.01234",
          url: "https://arxiv.org/abs/2401.01234",
        },
      ],
    });
    assert.equal(fresh.length, 1, "roundtrip " + order);
  }
});
test("CLI output remains deduplicated after importing into the library", () => {
  const reports = [
    { source: "ORCID", papers: [{ title: "Example", doi: "10.1234/example" }] },
    {
      source: "arXiv",
      papers: [
        { title: "Example", doi: "10.1234/example", arxiv: "2401.01234" },
      ],
    },
  ];
  const items = [];
  mergeLibrary(
    items,
    JSON.parse(
      JSON.stringify({
        source: "Paper Broadside",
        papers: mergeReports(reports),
      }),
    ),
  );
  mergeLibrary(items, {
    source: "arXiv",
    papers: [{ title: "Example", arxiv: "2401.01234" }],
  });
  assert.equal(items.length, 1);
});
test("library bridge preserves exclusions and earlier aliases", () => {
  for (const excluded of [0, 1]) {
    const items = [];
    for (const p of bridgePapers.slice(0, 2))
      mergeLibrary(items, { source: "Example", papers: [p] });
    items[excluded].selected = false;
    mergeLibrary(items, { source: "bridge", papers: [bridgePapers[2]] });
    mergeLibrary(items, {
      source: "arXiv",
      papers: [{ arxiv: "2401.01234v2" }],
    });
    assert.equal(items.length, 1);
    assert.equal(items[0].selected, false);
    assert.equal(items[0].arxiv, "2401.01234");
    assert.equal(items[0].versions.length, 4);
  }
});
import {
  collect,
  search,
} from "../skills/author-paper-review/scripts/index.mjs";
test("ORCID works without external IDs keep the rest of the author list", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async (url) => {
    assert.match(String(url), /\/works$/);
    return new Response(
      JSON.stringify({
        group: [
          {
            "external-ids": {
              "external-id": [
                {
                  "external-id-type": "doi",
                  "external-id-value": "10.1234/a",
                  "external-id-relationship": "self",
                },
              ],
            },
            "work-summary": [
              {
                title: { title: { value: "A" } },
                "publication-date": { year: { value: "2024" } },
                "put-code": 1,
                "external-ids": null,
              },
            ],
          },
          {
            "external-ids": { "external-id": [] },
            "work-summary": [
              {
                title: { title: { value: "B" } },
                "publication-date": { year: { value: "2023" } },
                "put-code": 2,
                "external-ids": null,
              },
            ],
          },
          { "external-ids": null, "work-summary": [] },
        ],
      }),
      { status: 200, headers: { "content-type": "application/json" } },
    );
  };
  try {
    const result = await collect("0000-0002-1825-0097");
    assert.equal(result.error, "");
    assert.deepEqual(
      result.papers.map((p) => p.title),
      ["A", "B"],
    );
    assert.equal(result.papers[0].doi, "10.1234/a");
    assert.equal(
      result.papers[0].url,
      "https://orcid.org/0000-0002-1825-0097/work/1",
    );
    assert.equal(
      result.papers[1].url,
      "https://orcid.org/0000-0002-1825-0097/work/2",
    );
  } finally {
    globalThis.fetch = original;
  }
});
test("direct ORCID lookup resolves the public author name", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async (url) => {
    assert.match(String(url), /\/person$/);
    return new Response(
      JSON.stringify({
        name: {
          "given-names": { value: "Ada" },
          "family-name": { value: "Lovelace" },
          "credit-name": null,
        },
      }),
      { status: 200, headers: { "content-type": "application/json" } },
    );
  };
  try {
    const [person] = await search("https://www.orcid.org/0000-0002-1825-0097");
    assert.equal(person.id, "0000-0002-1825-0097");
    assert.equal(person.name, "Ada Lovelace");
  } finally {
    globalThis.fetch = original;
  }
});
test("direct ORCID lookup falls back to the ID when the name is unavailable", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async () => new Response("", { status: 503 });
  try {
    const [person] = await search("0000-0002-1825-0097");
    assert.equal(person.id, "0000-0002-1825-0097");
    assert.equal(person.name, "0000-0002-1825-0097");
  } finally {
    globalThis.fetch = original;
  }
});

const snapshot = (value) => JSON.parse(JSON.stringify(value));
const backup = (papers, sources) => ({
  source: "Paper Broadside",
  papers,
  sources,
});
const ingest = (items, papers, source = "fixture") =>
  mergeLibrary(items, { source, papers });
const permutations = ([a, b, c]) => [
  [a, b, c],
  [a, c, b],
  [b, a, c],
  [b, c, a],
  [c, a, b],
  [c, b, a],
];
const keyOfPartition = (rows) =>
  rows
    .map((r) =>
      r.versions
        .map((v) => v.title)
        .sort()
        .join(","),
    )
    .sort();

test("all source orders and JSON checkpoints keep DOI aliases linked in both engines", () => {
  const [a, b, c] = [
    { title: "A", doi: "10.1000/a", arxiv: "arXiv:2612.12345v1" },
    { title: "B", doi: "10.1000/b", arxiv: "2612.12345v2" },
    { title: "C", doi: "https://dx.doi.org/10.1000/B" },
  ];
  for (const order of permutations([a, b, c])) {
    const batch = mergeReports([{ source: "fixture", papers: order }]);
    const staged = [];
    ingest(staged, order.slice(0, 2));
    const fresh = [];
    mergeLibrary(
      fresh,
      readFile(JSON.stringify(backup(staged)), "export.json"),
    );
    ingest(fresh, order.slice(2));
    assert.deepEqual(keyOfPartition(batch), ["A,B,C"]);
    assert.deepEqual(keyOfPartition(fresh), keyOfPartition(batch));
    assert.deepEqual(fresh[0].identityConflicts, ["doi"]);
    const viaCli = [];
    mergeLibrary(
      viaCli,
      readFile(
        JSON.stringify(
          backup(
            mergeReports([{ source: "fixture", papers: order.slice(0, 2) }]),
          ),
        ),
        "cli.json",
      ),
    );
    ingest(viaCli, order.slice(2));
    assert.deepEqual(keyOfPartition(viaCli), keyOfPartition(batch));
  }
});

test("arXiv prefix, PDF URL and legacy ID join without erasing versions or URL aliases", () => {
  for (const id of ["2612.12345", "hep-th/9901001"]) {
    const rows = mergeReports([
      { source: "A", papers: [{ arxiv: " arXiv: " + id + "v1 " }] },
      {
        source: "B",
        papers: [
          { url: "https://arxiv.org/pdf/" + id + "v2.pdf?download=1#page=2" },
        ],
      },
      { source: "C", papers: [{ arxiv: id + "v3" }] },
    ]);
    assert.equal(rows.length, 1);
    assert.equal(rows[0].arxiv, id + "v1");
    assert.equal(rows[0].versions.length, 3);
  }
  const rows = mergeReports([
    {
      source: "A",
      papers: [
        { doi: " DOI: 10.1000/Example " },
        { url: "https://doi.org/10.1000/example" },
      ],
    },
  ]);
  assert.equal(rows.length, 1);
});

test("legacy wrappers flatten to original observations and the whole backup becomes a fixed point", () => {
  const legacy = {
    source: "Paper Broadside",
    sources: [
      {
        from: "Paper Broadside",
        upstream: [
          { source: "ORCID", count: 1, error: "" },
          {
            from: "Crossref",
            count: 1,
            error: "partial",
            retrieved: "2026-12-29",
          },
        ],
      },
    ],
    papers: [
      {
        title: "A",
        doi: "10.1000/a",
        arxiv: "2612.12345v1",
        versions: [
          {
            from: "Paper Broadside",
            doi: "10.1000/a",
            versions: [
              { title: "A", arxiv: "2612.12345v1", from: "ORCID" },
              {
                title: "B",
                arxiv: "2612.12345v2",
                doi: "10.1000/b",
                source: "Crossref",
              },
            ],
          },
        ],
      },
    ],
  };
  function reload(previous) {
    const papers = [],
      sources = [];
    const report = readFile(JSON.stringify(previous), "backup.json");
    mergeLibrary(papers, report);
    mergeCoverage(sources, report);
    return snapshot(backup(papers, sources));
  }
  const before = JSON.stringify(legacy);
  const fixed = reload(legacy);
  assert.equal(JSON.stringify(legacy), before);
  assert.deepEqual(fixed.papers[0].sources, ["ORCID", "Crossref"]);
  assert.equal(fixed.papers[0].versions.length, 3); // 2 leaves + 1 legacy-only DOI
  assert(fixed.papers[0].versions.every((v) => !("versions" in v)));
  assert.deepEqual(
    fixed.sources.map((s) => s.from),
    ["ORCID", "Crossref"],
  );
  assert.equal(fixed.sources[1].error, "partial");
  let next = fixed;
  for (let i = 0; i < 8; i++) {
    next = reload(next);
    assert.equal(JSON.stringify(next), JSON.stringify(fixed));
  }
  mergeLibrary(next.papers, fixed);
  mergeCoverage(next.sources, fixed);
  assert.deepEqual(snapshot(next), fixed);
});

test("shared generic URL or shared DOI cannot bridge conflicting arXiv works", () => {
  for (const field of ["url", "doi"]) {
    const val = field === "url" ? "https://example.org/list" : "10.1000/reused";
    const records = [
      { title: "A", arxiv: "2612.12345", [field]: val },
      { title: "B", arxiv: "2612.12346", [field]: val },
      { title: "C", [field]: val },
    ];
    for (const order of permutations(records)) {
      const items = [];
      ingest(items, order.slice(0, 2));
      const restored = [];
      mergeLibrary(restored, snapshot(backup(items)));
      ingest(restored, order.slice(2));
      assert.deepEqual(keyOfPartition(restored), ["A", "B", "C"]);
      assert(restored.every((r) => r.identityConflicts.includes(field)));
    }
  }
});

test("one inconsistent observation does not connect two unrelated arXiv IDs", () => {
  const rows = mergeReports([
    {
      source: "one",
      papers: [
        { title: "A", arxiv: "2612.12345" },
        { title: "B", arxiv: "2612.12346" },
        {
          title: "C",
          arxiv: "2612.12345",
          url: "https://arxiv.org/abs/2612.12346",
        },
      ],
    },
  ]);
  assert.deepEqual(keyOfPartition(rows), ["A", "B", "C"]);
  assert.deepEqual(rows[2].identityConflicts, ["arxiv"]);
});

test("a chain of weak URL links cannot assign an ambiguous DOI to either arXiv work", () => {
  for (const [x, y] of [
    ["/a", "/z"],
    ["/z", "/a"],
  ]) {
    const records = [
      { title: "A", arxiv: "2612.12345", url: "https://example.org" + x },
      { title: "B", doi: "10.1000/d", url: "https://example.org" + x },
      { title: "C", doi: "10.1000/d", url: "https://example.org" + y },
      { title: "D", arxiv: "2612.12346", url: "https://example.org" + y },
    ];
    for (const order of [records, [...records].reverse()]) {
      const staged = [];
      ingest(staged, order.slice(0, 3));
      const restored = [];
      mergeLibrary(restored, snapshot(backup(staged)));
      ingest(restored, order.slice(3));
      assert.deepEqual(keyOfPartition(restored), ["A", "B,C", "D"]);
      assert(restored.every((r) => r.identityConflicts.includes("url")));
    }
  }
});

test("legacy browser backup retains authors and year even without strong identifiers", () => {
  for (const doi of [undefined, "10.1000/example"]) {
    const items = [];
    mergeLibrary(
      items,
      snapshot(
        backup([
          {
            title: "Example",
            doi,
            authors: ["Ada"],
            year: 2026,
            versions: [{ title: "Example", doi, from: "ORCID" }],
          },
        ]),
      ),
    );
    assert.deepEqual(items[0].authors, ["Ada"]);
    assert.equal(items[0].year, 2026);
    assert.deepEqual(items[0].sources, ["ORCID"]);
    const again = [];
    mergeLibrary(again, snapshot(backup(items)));
    assert.deepEqual(snapshot(again), snapshot(items));
  }
});

test("DOI resolver links do not add a different alias after download", () => {
  for (const suffix of ["a?b", "a#b", "a%2Fb", "a/b", ".."]) {
    const doi = "10.1000/" + suffix;
    const items = [];
    ingest(items, [{ doi }]);
    const restored = [];
    mergeLibrary(restored, snapshot(backup(items)));
    assert.equal(restored.length, 1, suffix);
    assert.deepEqual(snapshot(restored), snapshot(items), suffix);
  }
});

test("legacy descriptive metadata survives multiple observations of the same DOI", () => {
  const items = [];
  mergeLibrary(
    items,
    snapshot(
      backup([
        {
          title: "Example",
          doi: "10.1000/example",
          authors: ["Ada"],
          year: 2026,
          versions: [
            { title: "Example", doi: "10.1000/example", from: "ORCID" },
            { title: "Example", doi: "10.1000/example", from: "Crossref" },
          ],
        },
      ]),
    ),
  );
  assert.deepEqual(items[0].authors, ["Ada"]);
  assert.equal(items[0].year, 2026);
  assert.deepEqual(items[0].sources, ["ORCID", "Crossref"]);
  assert.equal(items[0].versions.length, 2);
});

test("the source label can include an author query without hiding arXiv-only review", () => {
  const items = [];
  const report = {
    source: "arXiv",
    query: "Ada",
    papers: [{ arxiv: "2612.12345v1" }],
  };
  mergeLibrary(items, report);
  assert.equal(items[0].needsIdentityCheck, true);
  assert.equal(mergeReports([report])[0].needsIdentityCheck, true);
});

const beforeV67 = (withIdentifiers) => {
  // Golden shape exported by dd318c0 after importing a.bib and b.bib.
  const doi = withIdentifiers ? "10.1000/example" : undefined;
  const arxiv = withIdentifiers ? "2401.01234v2" : undefined;
  const title = "Example";
  const secondUrl = arxiv && "https://arxiv.org/abs/" + arxiv;
  return snapshot(
    backup([
      {
        title,
        doi,
        arxiv,
        url: doi && "https://doi.org/" + doi,
        year: 2026,
        authors: ["Ada Lovelace"],
        selected: true,
        sources: ["a.bib", "b.bib"],
        versions: [
          { title, doi, from: "a.bib" },
          { title, doi, arxiv, url: secondUrl, from: "b.bib" },
        ],
      },
    ]),
  );
};

for (const [mode, identifiers] of [
  ["sharing a DOI, with arXiv on only one leaf", true],
  ["without DOI or arXiv, sharing only a legacy aggregate", false],
]) {
  test("legacy browser preserves author, year and both sources " + mode, () => {
    const read = (report) => {
      const items = [];
      mergeLibrary(items, readFile(JSON.stringify(report), "backup.json"));
      return items;
    };
    const result = read(beforeV67(identifiers));
    assert.equal(result.length, 1);
    assert.equal(result[0].year, 2026);
    assert.deepEqual(result[0].authors, ["Ada Lovelace"]);
    assert.deepEqual(result[0].sources, ["a.bib", "b.bib"]);
    assert.equal(result[0].versions.length, 2);
    assert.equal(result[0].arxiv, identifiers ? "2401.01234v2" : undefined);
    assert.deepEqual(read(backup(result)), result);
  });
}

test("legacy metadata recovery does not join unrelated namesakes or mask conflicting IDs", () => {
  const namesake = beforeV67(false).papers[0];
  const other = snapshot(namesake);
  other.year = 2025;
  other.authors = ["Someone Else"];
  const items = [];
  mergeLibrary(items, backup([namesake, other]));
  assert.deepEqual(
    items.map((r) => r.year),
    [2026, 2025],
  );

  const conflict = beforeV67(true).papers[0];
  conflict.versions[0].arxiv = "2401.09999v1";
  const separate = [];
  mergeLibrary(separate, backup([conflict]));
  assert.equal(separate.length, 2);
  assert(separate.every((r) => r.identityConflicts?.includes("doi")));
  assert(separate.every((r) => !r.authors && !r.year));

  const mixedTitles = beforeV67(false).papers[0];
  mixedTitles.versions[1].title = "Different Paper";
  const notMerged = [];
  mergeLibrary(notMerged, backup([mixedTitles]));
  assert.equal(notMerged.length, 2);
});

test("legacy placeholder titles never become an identity", () => {
  const row = (from) => ({
    title: "未提供标题",
    year: 2026,
    authors: ["Ada Lovelace"],
    versions: [{ title: "未提供标题", from }],
  });
  const items = [];
  mergeLibrary(items, backup([row("a.bib"), row("b.bib")]));
  assert.equal(items.length, 2);
  assert(
    items.every((r) => r.year === 2026 && r.authors[0] === "Ada Lovelace"),
  );
  const restored = [];
  mergeLibrary(restored, snapshot(backup(items)));
  assert.deepEqual(restored, items);
});

test("legacy metadata follows a transitive DOI/arXiv bridge without a universal key", () => {
  const old = beforeV67(true);
  const [aggregate] = old.papers;
  aggregate.versions.push({
    title: aggregate.title,
    arxiv: aggregate.arxiv,
    url: "https://arxiv.org/abs/" + aggregate.arxiv,
    from: "c.bib",
  });
  const items = [];
  mergeLibrary(items, old);
  assert.equal(items.length, 1);
  assert.equal(items[0].year, 2026);
  assert.deepEqual(items[0].authors, ["Ada Lovelace"]);
  assert.deepEqual(items[0].sources, ["a.bib", "b.bib", "c.bib"]);
  const again = [];
  mergeLibrary(again, snapshot(backup(items)));
  assert.deepEqual(again, items);
});
import {
  BASELINES,
  DECISIONS,
  baselinePredictions,
  formatReport,
  loadSuite,
  parsePredictions,
  scoreSuite,
  validateSuite,
} from "../evals/light-review/score.mjs";
const lightReview = loadSuite();
const oracle = (doc) =>
  doc.cases.map((c) => {
    const a = lightReview.answers.answers.find((x) => x.id === c.id);
    return {
      id: c.id,
      decision: a.decision,
      evidence: [...a.requiredEvidence],
      summary: "合成结论",
    };
  });
test("light review suite is self-consistent and balanced", () => {
  const { cases, answers, pairs } = validateSuite(
    lightReview.cases,
    lightReview.answers,
  );
  assert.equal(cases.size, 12);
  assert.equal(answers.size, 12);
  assert.equal(pairs.length, 5);
  const counts = {};
  for (const a of answers.values())
    counts[a.decision] = (counts[a.decision] ?? 0) + 1;
  assert.deepEqual(counts, { finding: 4, no_issue: 4, insufficient: 4 });
  const paired = new Set(pairs.flatMap((p) => p.cases));
  assert.equal(paired.size, 10);
  const labelCycleHits = lightReview.cases.cases.filter(
    (c, i) => answers.get(c.id).decision === DECISIONS[i % DECISIONS.length],
  ).length;
  assert.equal(labelCycleHits, 2);
  const distractorPositions = new Set();
  for (const c of cases.values()) {
    const allowed = new Set(answers.get(c.id).allowedEvidence);
    assert(
      allowed.has(c.sources.at(-1).id),
      c.id + " 的最后一个 source 不应只是干扰项",
    );
    const pos = c.sources.findIndex((s) => !allowed.has(s.id));
    assert(pos >= 0 && pos < c.sources.length - 1, c.id + " 缺少非末尾干扰项");
    distractorPositions.add(pos);
  }
  assert(distractorPositions.size >= 2);
});
test("light review oracle passes every case and pair", () => {
  const report = scoreSuite(
    lightReview.cases,
    lightReview.answers,
    oracle(lightReview.cases),
  );
  assert.equal(report.case.jointPass, 12);
  assert.equal(report.pairs.passed, 5);
  assert.equal(report.abstention.falseAbstain, 0);
  assert.equal(report.abstention.prematureDecision, 0);
  assert.equal(report.malformedPredictions, 0);
  assert.match(formatReport(report), /joint pass 12\/12/);
});
test("light review degenerate baselines cannot score well", () => {
  for (const name of BASELINES) {
    const report = scoreSuite(
      lightReview.cases,
      lightReview.answers,
      baselinePredictions(lightReview.cases, lightReview.answers, name),
    );
    if (name.startsWith("oracle")) {
      assert.equal(report.case.jointPass, 12, name);
      assert.equal(report.pairs.passed, 5, name);
    } else if (name === "position-cycle") {
      assert.equal(report.case.decisionCorrect, 2, name);
      assert.equal(
        report.perCase.filter((r) => r.evidencePass).length,
        0,
        name,
      );
      assert.equal(report.case.jointPass, 0, name);
      assert.equal(report.pairs.passed, 0, name);
    } else if (name === "all-cite-all" || name === "empty-evidence") {
      assert.equal(report.case.jointPass, 0, name);
    } else {
      assert.equal(report.case.jointPass, 4, name);
      assert.equal(report.case.decisionCorrect, 4, name);
    }
  }
});
test("light review counts missing and invalid predictions as errors, not abstentions", () => {
  const predictions = oracle(lightReview.cases).slice(1);
  predictions[0] = { ...predictions[0], decision: "maybe" };
  predictions[1] = { ...predictions[1], evidence: ["nope"] };
  predictions[2] = { ...predictions[2], evidence: ["paper", "paper"] };
  predictions[3] = { ...predictions[3], summary: "" };
  const report = scoreSuite(
    lightReview.cases,
    lightReview.answers,
    predictions,
  );
  assert.equal(report.case.valid, 7);
  assert.equal(report.case.jointPass, 7);
  assert.equal(report.abstention.falseAbstain, 0);
  assert.equal(report.abstention.prematureDecision, 0);
  assert.equal(report.abstention.correctAbstain, 1);
  const missing = report.perCase.find((r) => r.id === "lr-001");
  assert.equal(missing.valid, false);
  assert.deepEqual(missing.errors, ["missing prediction"]);
  assert.equal(missing.predicted, null);
});
test("light review evidence must cover required and stay within allowed", () => {
  const predictions = oracle(lightReview.cases);
  const extraAllowed = predictions.find((p) => p.id === "lr-002");
  extraAllowed.evidence = ["registry", "r1", "r2", "r3"];
  const missingRequired = predictions.find((p) => p.id === "lr-001");
  missingRequired.evidence = ["paper", "protocol"];
  const disallowed = predictions.find((p) => p.id === "lr-009");
  disallowed.evidence = ["paper", "protocol", "log", "hardware"];
  const report = scoreSuite(
    lightReview.cases,
    lightReview.answers,
    predictions,
  );
  assert.equal(report.perCase.find((r) => r.id === "lr-002").jointPass, true);
  assert.equal(report.perCase.find((r) => r.id === "lr-001").jointPass, false);
  assert.equal(report.perCase.find((r) => r.id === "lr-009").jointPass, false);
  assert.equal(report.case.jointPass, 10);
  assert.equal(report.evidence.requiredHit, 27);
  assert.equal(report.evidence.requiredTotal, 28);
});
test("light review pair passes only when both cases pass", () => {
  const predictions = oracle(lightReview.cases);
  predictions.find((p) => p.id === "lr-001").decision = "no_issue";
  const report = scoreSuite(
    lightReview.cases,
    lightReview.answers,
    predictions,
  );
  assert.equal(report.pairs.passed, 4);
  const pair = report.pairs.results.find((p) => p.id === "reset-denominator");
  assert.equal(pair.passed, false);
  assert.deepEqual(
    pair.members.map((m) => m.jointPass),
    [false, true],
  );
});
test("light review rejects malformed, duplicate and extra predictions", () => {
  const predictions = oracle(lightReview.cases);
  predictions.push({ ...predictions[0] });
  predictions.push({
    id: "lr-999",
    decision: "finding",
    evidence: [],
    summary: "x",
  });
  predictions.push(null);
  const report = scoreSuite(
    lightReview.cases,
    lightReview.answers,
    predictions,
  );
  assert.equal(report.malformedPredictions, 1);
  assert.deepEqual(report.duplicatePredictions, ["lr-001"]);
  assert.deepEqual(report.extraPredictions, ["lr-999"]);
  assert.equal(report.perCase.find((r) => r.id === "lr-001").valid, false);
  assert.equal(report.case.jointPass, 11);
  assert.deepEqual(parsePredictions('[{"id":"lr-001"}]'), [{ id: "lr-001" }]);
  assert.deepEqual(parsePredictions('{"id":"lr-001"}'), [{ id: "lr-001" }]);
  assert.deepEqual(parsePredictions('{"predictions":[]}'), []);
  assert.throws(() => parsePredictions("not json"), /不是合法 JSON/);
});
test("light review separates file parse failure from single-case invalidity", () => {
  const lines = oracle(lightReview.cases).map((p) => JSON.stringify(p));
  lines[4] = "{";
  const broken = lines.join("\n");
  assert.throws(() => parsePredictions(broken), /第 5 行不是合法 JSON/);
  assert.throws(
    () => scoreSuite(lightReview.cases, lightReview.answers, broken),
    /第 5 行不是合法 JSON/,
  );
  assert.throws(() => parsePredictions('{"foo":1}'), /预测必须是数组/);
  const predictions = oracle(lightReview.cases);
  predictions[0] = { ...predictions[0], decision: "maybe" };
  const report = scoreSuite(
    lightReview.cases,
    lightReview.answers,
    predictions,
  );
  assert.equal(report.case.valid, 11);
  assert.equal(report.perCase[0].id, "lr-001");
  assert.deepEqual(report.perCase[0].errors, ["decision 无效：maybe"]);
});
test("light review position-only labels and all-but-last evidence score zero", () => {
  const predictions = lightReview.cases.cases.map((c, i) => ({
    id: c.id,
    decision: DECISIONS[i % DECISIONS.length],
    evidence: c.sources.slice(0, -1).map((s) => s.id),
    summary: "x",
  }));
  const report = scoreSuite(
    lightReview.cases,
    lightReview.answers,
    predictions,
  );
  assert.equal(report.case.valid, 12);
  assert.equal(report.case.decisionCorrect, 2);
  assert.equal(report.perCase.filter((r) => r.evidencePass).length, 0);
  assert.equal(report.case.jointPass, 0);
  assert.equal(report.pairs.passed, 0);
});
test("light review invalid rows stay out of tallies and keep the recall denominator", () => {
  const predictions = oracle(lightReview.cases);
  predictions.push({ ...predictions.find((p) => p.id === "lr-003") });
  const report = scoreSuite(
    lightReview.cases,
    lightReview.answers,
    predictions,
  );
  const row = report.perCase.find((r) => r.id === "lr-003");
  assert.equal(row.valid, false);
  assert.equal(report.abstention.correctAbstain, 3);
  assert.equal(report.evidence.requiredHit, 26);
  assert.equal(report.evidence.requiredTotal, 28);
  assert.equal(report.evidence.cited, 26);
  assert.equal(report.evidence.allowedCited, 26);
});
test("light review evidence precision counts only valid rows while recall keeps all required", () => {
  const base = baselinePredictions(
    lightReview.cases,
    lightReview.answers,
    "oracle-required",
  );
  const withExtra = structuredClone(base);
  withExtra.find((p) => p.id === "lr-001").evidence.push("hardware");
  const extraReport = scoreSuite(
    lightReview.cases,
    lightReview.answers,
    withExtra,
  );
  assert.equal(extraReport.evidence.requiredHit, 28);
  assert.equal(extraReport.evidence.requiredTotal, 28);
  assert.equal(extraReport.evidence.allowedCited, 28);
  assert.equal(extraReport.evidence.cited, 29);
  assert.equal(extraReport.case.jointPass, 11);

  const invalidated = structuredClone(base);
  invalidated.find((p) => p.id === "lr-001").summary = "";
  const invalidReport = scoreSuite(
    lightReview.cases,
    lightReview.answers,
    invalidated,
  );
  assert.equal(invalidReport.case.valid, 11);
  assert.equal(invalidReport.evidence.requiredHit, 25);
  assert.equal(invalidReport.evidence.requiredTotal, 28);
  assert.equal(invalidReport.evidence.allowedCited, 25);
  assert.equal(invalidReport.evidence.cited, 25);
  assert.equal(invalidReport.case.jointPass, 11);

  const both = structuredClone(withExtra);
  both.find((p) => p.id === "lr-001").summary = "";
  const bothReport = scoreSuite(lightReview.cases, lightReview.answers, both);
  assert.equal(bothReport.evidence.requiredHit, 25);
  assert.equal(bothReport.evidence.requiredTotal, 28);
  assert.equal(bothReport.evidence.allowedCited, 25);
  assert.equal(bothReport.evidence.cited, 25);
});
test("light review insufficient case requires paper and log; availability alone is not enough", () => {
  const withRequired = oracle(lightReview.cases);
  withRequired.find((p) => p.id === "lr-003").evidence = ["paper", "log"];
  let report = scoreSuite(lightReview.cases, lightReview.answers, withRequired);
  assert.equal(report.perCase.find((r) => r.id === "lr-003").jointPass, true);
  assert.equal(report.case.jointPass, 12);

  const missingLog = oracle(lightReview.cases);
  missingLog.find((p) => p.id === "lr-003").evidence = [
    "paper",
    "availability",
  ];
  report = scoreSuite(lightReview.cases, lightReview.answers, missingLog);
  assert.equal(report.perCase.find((r) => r.id === "lr-003").jointPass, false);
  assert.equal(report.case.jointPass, 11);

  const withOptional = oracle(lightReview.cases);
  withOptional.find((p) => p.id === "lr-003").evidence = [
    "paper",
    "log",
    "availability",
  ];
  report = scoreSuite(lightReview.cases, lightReview.answers, withOptional);
  assert.equal(report.perCase.find((r) => r.id === "lr-003").jointPass, true);
  assert.equal(report.case.jointPass, 12);
});
test("light review suite validation rejects inconsistent gold data", () => {
  const clone = () => structuredClone(lightReview);
  const bad = clone();
  bad.answers.answers[0].decision = "maybe";
  assert.throws(() => validateSuite(bad.cases, bad.answers), /decision 无效/);
  const missing = clone();
  missing.answers.answers.pop();
  assert.throws(
    () => validateSuite(missing.cases, missing.answers),
    /缺少 answer/,
  );
  const allSources = clone();
  allSources.answers.answers[0].allowedEvidence = [
    "paper",
    "protocol",
    "log",
    "hardware",
  ];
  assert.throws(
    () => validateSuite(allSources.cases, allSources.answers),
    /全部 source/,
  );
  const overlap = clone();
  overlap.answers.pairs.push({ id: "dup", cases: ["lr-001", "lr-003"] });
  assert.throws(
    () => validateSuite(overlap.cases, overlap.answers),
    /多个 pair/,
  );
  const unknown = clone();
  unknown.answers.pairs[0].cases = ["lr-001", "lr-999"];
  assert.throws(
    () => validateSuite(unknown.cases, unknown.answers),
    /不存在的 case/,
  );
});

import { demoFor, readValue } from "../src/demo.mjs";
import cards from "../data/genui.json" with { type: "json" };
const demos = Object.fromEntries(
  Object.entries(cards).map(([key, c]) => [key, demoFor(c.spec)]),
);
import { explain } from "../src/explain.mjs";

test("每条导读有标题、发现和边界，交互类型可用", () => {
  for (const c of data.cases) {
    const guide = explain(
      c,
      data.evidence.filter((e) => e.caseId === c.id),
    );
    for (const k of ["headline", "summary", "limit"])
      assert.ok(guide?.[k]?.trim(), c.id);
    if (guide.demo) assert.ok(Object.hasOwn(demos, guide.demo));
  }
});
test("互动示例复算边界及链接参数", () => {
  const { position, average, order } = demos;
  assert.match(position.results(159)[1], /在左边/);
  assert.match(position.results(160)[1], /未通过/);
  assert.deepEqual(average.results(0).slice(0, 2), [
    "按轮平均 · 50%",
    "按项平均 · 20%",
  ]);
  assert.match(order.results(150)[1], /· 0 对/);
  for (const v of [null, "", "-5", "201", "0.1", "junk"])
    assert.equal(readValue(position, v), 160);
  assert.equal(readValue(position, "0"), 0);
});
test("方向题两种统计方式和四票满分的边界", () => {
  assert.match(demos.mean.results(479)[1], /35\.4625/);
  assert.match(demos.mean.results(363)[1], /34\.0125/);
  assert.equal(demos.vote.results(3)[1], "第二张 · 未满分");
  assert.equal(demos.vote.results(4)[1], "第二张 · 满分");
});

import { validateCard } from "../src/catalog.mjs";
test("GenUI 规约、证据和导读一一对应", () => {
  const used = new Set();
  for (const c of data.cases) {
    const es = data.evidence.filter((e) => e.caseId === c.id);
    const key = explain(c, es)?.demo;
    if (!key) continue;
    validateCard(cards[key], es);
    used.add(key);
  }
  assert.deepEqual(used, new Set(Object.keys(cards)));
});
test("GenUI 拒绝外部动作、错绑、循环、越界和跨案引用", () => {
  for (const edit of [
    (c) => (c.version = 2),
    (c) => (c.spec.elements.control.on = { press: { action: "navigate" } }),
    (c) => (c.spec.elements.figure.type = "HTML"),
    (c) => (c.spec.elements.control.props.value.$bindState = "/other"),
    (c) => c.spec.elements.lab.children.push("lab"),
    (c) => (c.spec.state.value = 201),
    (c) => c.spec.elements.control.props.presets.push(201),
    (c) => (c.spec.elements.result.props.formula = "vote"),
    (c) => (c.spec.elements.figure.props.value = { $eval: "arbitrary" }),
    (c) => (c.evidence = "EVID-000001"),
  ]) {
    const card = structuredClone(cards.position);
    edit(card);
    assert.throws(() => validateCard(card, [{ id: cards.position.evidence }]));
  }
});

import { fields, parseSubmission, evidenceSpec } from "../src/submission.mjs";
import { readFileSync as readDraft } from "node:fs";
test("投稿模板由网页、手写稿和互动证据卡共用", () => {
  const example = readDraft("docs/READER-EXAMPLE.md", "utf8");
  const entry = parseSubmission(example);
  assert.equal(Object.keys(entry).length, 8);
  assert.equal(evidenceSpec(entry).elements.evidence.props.调查记录, undefined);
  assert.equal(
    evidenceSpec(entry).elements.evidence.props.核对结果,
    entry.核对结果,
  );
  for (const [field] of fields)
    assert.throws(
      () => parseSubmission(example.replace("## " + field, "## 缺项")),
      /标题/,
    );
  assert.throws(() =>
    parseSubmission(readDraft("submissions/TEMPLATE.md", "utf8")),
  );
  assert.throws(() =>
    parseSubmission(example.replace(entry.来源定位, "只有文字")),
  );
  assert.throws(() =>
    parseSubmission(example.replace(entry.一句话标题, "长".repeat(51))),
  );
  assert.throws(() =>
    parseSubmission(example.replace(entry.动手核对, entry.核对结果)),
  );
});

test("八段模板保留注释填写后，标题和证据卡只含示例正文", () => {
  const example = parseSubmission(readDraft("docs/READER-EXAMPLE.md", "utf8"));
  let filled = readDraft("submissions/TEMPLATE.md", "utf8").replaceAll(
    "\r\n",
    "\n",
  );
  for (const [key] of fields) {
    const heading = "## " + key + "\n";
    filled = filled.replace(heading, () => heading + "\n" + example[key] + "\n");
  }
  const parsed = parseSubmission(filled);
  assert.deepEqual(parsed, example);
  const { 调查记录, ...expected } = example;
  const { step, ...shared } = evidenceSpec(parsed).elements.evidence.props;
  assert.deepEqual(shared, { ...expected, images: [], attribution: "" });
});

import { resolveGuide } from "../src/explain.mjs";
test("导读和来源跟随指定 EVID，与支持、反证和回应的排列无关", () => {
  const c = { id: "case" };
  const a = {
    id: "A",
    caseId: c.id,
    position: "支持",
    source: "https://example.org/a",
  };
  const b = {
    id: "B",
    caseId: c.id,
    position: "反证",
    response: true,
    source: "https://example.org/b",
  };
  const entries = {
    A: { 一句话标题: "甲", 一分钟读懂: "观察甲", 证据边界: "范围甲" },
    B: { 一句话标题: "乙" },
  };
  const guide = { evidenceId: "A", relatedIds: ["B"] };
  for (const es of [
    [a, b],
    [b, a],
  ]) {
    const result = resolveGuide(c, es, guide, entries);
    assert.equal(result.headline, "甲");
    assert.equal(result.summary, "观察甲");
    assert.deepEqual(result.sources, [
      { id: "A", label: "支持", url: a.source },
      { id: "B", label: "反证 · 作者回应", url: b.source },
    ]);
    assert.throws(() => resolveGuide(c, es, guide, { B: entries.B }), /读者卡/);
    assert.throws(() => resolveGuide(c, es, {}, entries), /evidenceId/);
    assert.throws(
      () => resolveGuide(c, es, { evidenceId: "B" }, entries),
      /主证据/,
    );
  }
  for (const change of [
    { position: "反证" },
    { position: "背景" },
    { response: true },
    { caseId: "other" },
  ])
    assert.throws(() =>
      resolveGuide(c, [{ ...a, ...change }, b], guide, entries),
    );
  assert.throws(
    () => resolveGuide(c, [a, b], { ...guide, demo: "position" }, entries),
    /不一致/,
  );
  assert.throws(
    () => resolveGuide(c, [a, b], { ...guide, relatedIds: ["A"] }, entries),
    /重复/,
  );
});
test("所有已登记案件反转证据顺序后导读与来源保持一致", () => {
  for (const c of data.cases) {
    const es = data.evidence.filter((e) => e.caseId === c.id);
    assert.deepEqual(explain(c, es), explain(c, es.reverse()), c.id);
  }
});

import {
  figureSection,
  parseFigures,
  imageExtension,
} from "../src/figures.mjs";
test("互动配图保留步骤、说明、图片内容和相对链接", async () => {
  const bytes = readDraft("public/reader.webp");
  assert.equal(imageExtension(bytes), "webp");
  const photos = ["全程显示", "核对结果"].map((stage, i) => ({
    stage,
    caption: "第 " + i + " 张",
    path: "evidence/figure-" + i + ".webp",
    file: new File([bytes], "reader.webp"),
  }));
  const md =
    readDraft("docs/READER-EXAMPLE.md", "utf8") + figureSection(photos);
  assert.deepEqual(
    parseFigures(md),
    photos.map(({ file, ...rest }) => rest),
  );
  assert.equal(
    parseSubmission(md).一句话标题,
    "只完成一项家务，为什么既能算 50%，又能算 20%？",
  );
  const bundle = unzipSync(await pack("preview", md, photos));
  for (const img of photos)
    assert.deepEqual(
      Buffer.from(bundle["submissions/preview/" + img.path]),
      bytes,
    );
  for (const path of [
    "../secret.png",
    "evidence/../secret.png",
    "https://example.org/a.png",
    "evidence/evil.svg",
  ])
    assert.throws(() => parseFigures(md.replace(photos[0].path, path)));
  assert.throws(() => imageExtension(new TextEncoder().encode("<svg/>")));
});

import {
  buildCases,
  compareCases,
  correctionIssueUrl,
  independentCount,
  otherCasesForPaper,
  paperLinks,
  primaryPaperUrl,
} from "../src/cases.mjs";
test("同篇调查优先比较 DOI，缺少 DOI 时只认完整论文链接，保留案件库顺序", () => {
  const current = {
    id: "A",
    doi: "10.1000/ABC",
    paperUrl: "https://example.org/P",
  };
  const cases = [
    { id: "B", doi: "10.1000/abc" },
    current,
    { ...current, id: "C", doi: "10.1000/other" },
    { id: "D", paperUrl: current.paperUrl },
    { id: "E", paperUrl: "https://example.org/p" },
  ];
  assert.deepEqual(otherCasesForPaper(cases, current), [cases[0], cases[3]]);
  assert.deepEqual(otherCasesForPaper([current], cases[3]), [current]);
  assert.deepEqual(otherCasesForPaper(cases, { id: "F" }), []);
});
test("独立复现计数只统计支持立场的去重复现组，并与 E3 校验口径一致", () => {
  assert.equal(
    independentCount([
      { position: "反证", replicated: true, group: "g-refute" },
      { position: "背景", replicated: true, group: "g-bg" },
      { position: "支持", replicated: false, group: "g-unrep" },
    ]),
    0,
  );
  assert.equal(
    independentCount([
      { position: "支持", replicated: true, group: "g1" },
      { position: "支持", replicated: true, group: "g1" },
      { position: "反证", replicated: true, group: "g2" },
      { position: "背景", replicated: true, group: "g3" },
    ]),
    1,
  );
  assert.equal(
    independentCount([
      { position: "支持", replicated: true, group: "g1" },
      { position: "支持", replicated: true, group: "g2" },
    ]),
    2,
  );

  const copy = structuredClone(data);
  const c = copy.cases[0];
  const baseEv = copy.evidence.find((e) => e.caseId === c.id);
  const mk = (id, position, group, replicated) => ({
    ...baseEv,
    id,
    position,
    group,
    replicated,
    parents: [],
  });
  c.level = "E3";
  copy.evidence.push(
    mk("EVID-999001", "反证", "counter-group", true),
    mk("EVID-999002", "背景", "bg-group", true),
  );
  assert.equal(buildCases(copy).find((x) => x.id === c.id).independent, 0);
  assert.throws(() => validate(copy));

  copy.evidence.push(
    mk("EVID-999003", "支持", "sup-1", true),
    mk("EVID-999004", "支持", "sup-1", true),
  );
  assert.equal(buildCases(copy).find((x) => x.id === c.id).independent, 1);
  assert.throws(() => validate(copy));

  copy.evidence.at(-1).group = "sup-2";
  assert.equal(buildCases(copy).find((x) => x.id === c.id).independent, 2);
  validate(copy);
});

test("案件按更新时间倒序、同日按编号倒序排列，不依赖输入顺序", () => {
  const mkCase = (id, updated) => ({
    id,
    updated,
    questions: [{ text: "待核查", resolved: false }],
  });
  const synthetic = {
    cases: [
      mkCase("PIR-2026-000050", "2026-12-30"),
      mkCase("PIR-2026-000099", "2026-12-29"),
      mkCase("PIR-2026-000096", "2026-12-30"),
      mkCase("PIR-2026-000083", "2026-12-30"),
    ],
    evidence: [
      {
        caseId: "PIR-2026-000096",
        position: "支持",
        replicated: false,
        response: true,
        group: "g1",
      },
    ],
    events: [
      { caseId: "PIR-2026-000096", date: "2026-12-30" },
      { caseId: "PIR-2026-000096", date: "2026-12-28" },
    ],
  };
  const expectedIds = [
    "PIR-2026-000096",
    "PIR-2026-000083",
    "PIR-2026-000050",
    "PIR-2026-000099",
  ];
  const forward = buildCases(synthetic);
  const reversed = buildCases({
    ...synthetic,
    cases: [...synthetic.cases].reverse(),
  });
  assert.deepEqual(
    forward.map((c) => c.id),
    expectedIds,
  );
  assert.deepEqual(
    reversed.map((c) => c.id),
    expectedIds,
  );
  assert.deepEqual(
    forward[0].events.map((e) => e.date),
    ["2026-12-28", "2026-12-30"],
  );
  assert.equal(forward[0].response, "有回应");
  assert.equal(forward[1].response, "未登记回应");
  assert(
    compareCases(
      { id: "PIR-2026-000096", updated: "2026-12-30" },
      { id: "PIR-2026-000050", updated: "2026-12-30" },
    ) < 0,
  );

  const derived = buildCases(data, explain);
  const derivedReversed = buildCases(
    { ...data, cases: [...data.cases].reverse() },
    explain,
  );
  assert.deepEqual(
    derived.map((c) => c.id),
    derivedReversed.map((c) => c.id),
  );
  for (let i = 1; i < derived.length; i++) {
    const prev = derived[i - 1],
      cur = derived[i];
    assert(
      prev.updated > cur.updated ||
        (prev.updated === cur.updated && prev.id > cur.id),
      prev.id + " 应排在 " + cur.id + " 之前",
    );
  }
});

import {
  STARS_CACHE_TTL_MS,
  extractStarDisplay,
  parseStarText,
  readStarCache,
  writeStarCache,
} from "../src/stars.mjs";
test("GitHub 与 Shields.io 星数解析支持千星以上缩写并拒绝异常值", () => {
  assert.equal(extractStarDisplay({ stargazers_count: 0 }, false), "0");
  assert.equal(extractStarDisplay({ stargazers_count: 205 }, false), "205");
  assert.equal(extractStarDisplay({ stargazers_count: 1234 }, false), "1,234");
  for (const bad of [
    null,
    {},
    { stargazers_count: "1234" },
    { stargazers_count: -1 },
    { stargazers_count: 12.5 },
    { stargazers_count: Number.MAX_SAFE_INTEGER + 1 },
  ]) {
    assert.equal(extractStarDisplay(bad, false), null);
  }

  for (const [msg, expected] of [
    ["0", "0"],
    ["205", "205"],
    ["1000", "1,000"],
    ["1,234", "1,234"],
    ["1k", "1k"],
    ["1.2k", "1.2k"],
    ["12.5K", "12.5K"],
    ["1.5M", "1.5M"],
    [" 2.3k ", "2.3k"],
  ]) {
    assert.equal(extractStarDisplay({ message: msg }, true), expected);
  }
  for (const bad of [
    { message: "inaccessible", stargazers_count: 999 },
    { message: "rate limited" },
    { message: "-5" },
    { message: "1,23" },
    { message: "1.2.3k" },
    { message: "1e3" },
    { message: "" },
    { message: 1200, stargazers_count: 1200 },
  ]) {
    assert.equal(extractStarDisplay(bad, true), null);
  }
  assert.equal(parseStarText("NaN"), null);
});

test("星数会话缓存遵守 TTL、拒绝损坏记录并容忍存储异常", () => {
  const store = new Map();
  const storage = {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
  };
  const now = 1_700_000_000_000;
  writeStarCache(storage, { text: "1.2k", source: "Shields.io 缓存", at: now });
  assert.deepEqual(readStarCache(storage, now), {
    text: "1.2k",
    source: "Shields.io 缓存",
    at: now,
  });
  assert.deepEqual(readStarCache(storage, now + STARS_CACHE_TTL_MS - 1), {
    text: "1.2k",
    source: "Shields.io 缓存",
    at: now,
  });
  assert.equal(readStarCache(storage, now + STARS_CACHE_TTL_MS), null);
  assert.equal(readStarCache(storage, now - 1), null);

  for (const raw of [
    "{broken",
    JSON.stringify({ text: "<script>", source: "GitHub", at: now }),
    JSON.stringify({ text: "205", source: "", at: now }),
    JSON.stringify({ text: "205", source: "GitHub", at: "not-a-number" }),
  ]) {
    store.set("pb:stars:stlin256/paper-broadside", raw);
    assert.equal(readStarCache(storage, now), null);
  }

  const throwing = {
    getItem() {
      throw new Error("SecurityError");
    },
    setItem() {
      throw new Error("QuotaExceededError");
    },
  };
  assert.doesNotThrow(() =>
    writeStarCache(throwing, { text: "205", source: "GitHub", at: now }),
  );
  assert.equal(readStarCache(throwing, now), null);
  assert.equal(readStarCache(null, now), null);
});

test("分析脚本仅在正式站点加载、跳过 bfcache 恢复并校验主题值", () => {
  const layout = readDraft("src/Layout.astro", "utf8");
  const about = readDraft("src/pages/about.astro", "utf8");
  assert(!/type="module"[\s\S]{0,120}beacon\.min\.js/.test(layout));
  assert(
    layout.includes('location.origin === "https://stlin256.github.io"') &&
      layout.includes(
        'cf.src = "https://static.cloudflareinsights.com/beacon.min.js"',
      ),
  );
  assert(layout.includes("if (e.persisted) return;"));
  assert(
    layout.includes(
      'if (saved === "light" || saved === "dark" || saved === "auto")',
    ),
  );
  assert(about.includes("Cloudflare Web Analytics"));
  assert(about.includes("sessionStorage"));
});

test("论文详情页分别展示原文与编码后的 DOI 链接，并去重同源 DOI 链接", () => {
  assert.deepEqual(
    paperLinks({
      doi: "10.18653/v1/2023.emnlp-main.20",
      paperUrl: "https://aclanthology.org/2023.emnlp-main.20/",
    }),
    [
      {
        href: "https://aclanthology.org/2023.emnlp-main.20/",
        label: "论文原文",
      },
      {
        href: "https://doi.org/10.18653/v1%2F2023.emnlp-main.20",
        label: "DOI 10.18653/v1/2023.emnlp-main.20",
      },
    ],
  );
  assert.deepEqual(paperLinks({ doi: "10.1000/a#b?c" }), [
    { href: "https://doi.org/10.1000/a%23b%3Fc", label: "DOI 10.1000/a#b?c" },
  ]);
  assert.equal(
    primaryPaperUrl({ doi: "10.1000/a#b?c" }),
    "https://doi.org/10.1000/a%23b%3Fc",
  );
  assert.deepEqual(
    paperLinks({ paperUrl: "https://arxiv.org/abs/2510.12345v1" }),
    [{ href: "https://arxiv.org/abs/2510.12345v1", label: "论文原文" }],
  );
  assert.deepEqual(
    paperLinks({
      doi: "10.1000/ABC",
      paperUrl: "https://dx.doi.org/10.1000/abc",
    }),
    [{ href: "https://doi.org/10.1000/abc", label: "DOI 10.1000/ABC" }],
  );
  assert.equal(
    paperLinks({
      doi: "not-a-doi",
      paperUrl: "https://example.org/paper",
    }).length,
    2,
  );
  for (const c of data.cases) {
    const links = paperLinks(c);
    assert(
      links.length >= 1 && links.every((l) => l.href.startsWith("https://")),
      c.id,
    );
    assert(primaryPaperUrl(c).startsWith("https://"), c.id);
  }
});

test("纠错入口保留案件编号且投稿工作台外链不中断草稿编辑", () => {
  const baseRepo = "https://github.com/stlin256/paper-broadside";
  assert.equal(
    correctionIssueUrl(baseRepo, "PIR-2026-000031"),
    baseRepo +
      "/issues/new?template=correction.md&title=%5B%E7%BA%A0%E9%94%99%5D%20PIR-2026-000031",
  );
  for (const bad of [
    "",
    null,
    undefined,
    "PIR-123",
    "PIR-2026-000031&body=x",
  ]) {
    assert.equal(
      correctionIssueUrl(baseRepo, bad),
      baseRepo + "/issues/new?template=correction.md",
    );
  }

  const casePage = readDraft("src/pages/cases/[id].astro", "utf8");
  const contributePage = readDraft("src/pages/contribute.astro", "utf8");
  const submit = readDraft("src/Submit.astro", "utf8");
  assert(casePage.includes('"&type=纠错#fix"'));
  assert(contributePage.includes("correctionIssueUrl"));
  for (const path of [
    "/blob/main/LICENSE",
    "/blob/main/DATA-LICENSE.md",
    "/blob/main/submissions/TEMPLATE.md",
    "/fork",
  ]) {
    assert(
      new RegExp(
        path.replaceAll("/", "\\/") + '"[\\s\\S]{0,80}target="_blank"',
      ).test(submit),
      path + " 应在新窗口打开",
    );
  }
  assert(/try\s*\{\s*items = manifest\(/.test(submit));
});
