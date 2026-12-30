import test from "node:test";
import assert from "node:assert/strict";
import { data, validate } from "./check.mjs";
test("registry", () => validate(data));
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
import { caseMatcher } from "../src/case-search.mjs";
test("arXiv links find the same cases as the abstract, respecting versions", () => {
  const row = { search: "https://arxiv.org/abs/2311.07911v1" };
  for (const q of [
    "https://arxiv.org/pdf/2311.07911",
    "https://arxiv.org/pdf/2311.07911v1.pdf#page=3",
    "https://arxiv.org/html/2311.07911v1?ref=test",
    "https://arxiv.org/abs/2311.07911",
    " arXiv: 2311.07911v1 ",
    "2311.07911",
  ])
    assert.equal(caseMatcher(q)(row), true, q);

  assert(!caseMatcher("https://example.org/pdf/2311.07911")(row));
  assert(!caseMatcher("arXiv:2311.0791")(row));
  assert(!caseMatcher("arXiv:2311.07911v2")(row));
  const later = { search: "arxiv:2311.07911v10" };
  assert(caseMatcher("https://arxiv.org/pdf/2311.07911")(later));
  assert(!caseMatcher("arXiv:2311.07911v1")(later));
});
test("case search keeps exact DOI matching and plain text search", () => {
  const row = {
    doi: "10.1234/example",
    search: "pir-2026-000001 example 10.1234/other",
  };
  assert(caseMatcher("https://dx.doi.org/10.1234/EXAMPLE")(row));
  assert(!caseMatcher("10.1234/other")(row));
  assert(caseMatcher(" PIR-2026-000001 ")(row));
  assert(caseMatcher("Example")(row));
  assert(caseMatcher("")(row));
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
import { search } from "../skills/author-paper-review/scripts/index.mjs";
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
