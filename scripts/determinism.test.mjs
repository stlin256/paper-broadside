import assert from "node:assert/strict";
import {
  mkdtempSync,
  readdirSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import {
  buildCases,
  compareCases,
  compareEvents,
  compareLatest,
  selectHomeUpdates,
} from "../src/cases.mjs";
import { data, loadDir, validate } from "./check.mjs";

function permutations(items) {
  if (items.length <= 1) return [items];
  const out = [];
  for (let i = 0; i < items.length; i++) {
    const rest = [...items.slice(0, i), ...items.slice(i + 1)];
    for (const tail of permutations(rest)) out.push([items[i], ...tail]);
  }
  return out;
}

test("loadDir sorts JSON filenames deterministically regardless of directory traversal order", () => {
  const dir = mkdtempSync(join(tmpdir(), "pb-load-dir-"));
  try {
    const files = [
      ["b.json", [{ id: "b" }]],
      ["a.json", [{ id: "a" }]],
      ["a-2.json", [{ id: "a-2" }]],
      ["a-10.json", [{ id: "a-10" }]],
      ["Z.json", [{ id: "Z" }]],
    ];
    for (const [name, rows] of files)
      writeFileSync(join(dir, name), JSON.stringify(rows), "utf8");
    writeFileSync(join(dir, "README.txt"), "ignored", "utf8");

    const expected = ["Z", "a-10", "a-2", "a", "b"];
    const names = [
      "b.json",
      "README.txt",
      "a.json",
      "a-2.json",
      "a-10.json",
      "Z.json",
    ];
    const orders = [
      names,
      [...names].reverse(),
      ["a-2.json", "Z.json", "b.json", "README.txt", "a-10.json", "a.json"],
    ];

    for (const order of orders) {
      const frozen = Object.freeze([...order]);
      const loaded = loadDir(dir, () => frozen);
      assert.deepEqual(
        loaded.map((row) => row.id),
        expected,
      );
    }

    assert.deepEqual(
      loadDir(dir).map((row) => row.id),
      expected,
    );
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }

  for (const key of ["cases", "evidence", "events"]) {
    const expected = readdirSync(join("data", key))
      .filter((name) => name.endsWith(".json"))
      .sort()
      .flatMap((name) =>
        JSON.parse(readFileSync(join("data", key, name), "utf8")),
      );
    assert.deepEqual(data[key], expected);
  }
});

test("validate picks the highest-id status event on same-day ties in every event order", () => {
  const baseCase = {
    ...structuredClone(data.cases[0]),
    id: "PIR-2026-990001",
    level: "E1",
    status: "撤稿",
  };
  const baseEvidence = {
    ...structuredClone(data.evidence[0]),
    id: "EVID-990001",
    caseId: baseCase.id,
    parents: [],
  };
  const baseEvent = {
    ...structuredClone(data.events[0]),
    caseId: baseCase.id,
    date: "2026-06-15",
  };
  const sameDayEvents = [
    { ...baseEvent, id: "EVT-990001", status: "作者回应" },
    { ...baseEvent, id: "EVT-990002", status: "关注声明" },
    { ...baseEvent, id: "EVT-990003", status: "撤稿" },
  ];
  const nonStatusLater = {
    ...baseEvent,
    id: "EVT-990004",
    date: "2026-06-16",
  };
  delete nonStatusLater.status;

  for (const order of permutations(sameDayEvents)) {
    const events = [nonStatusLater, ...order];
    validate({
      cases: [baseCase],
      evidence: [baseEvidence],
      events,
    });
    for (const wrongStatus of ["作者回应", "关注声明", "未发现公开处理"]) {
      assert.throws(() =>
        validate({
          cases: [{ ...baseCase, status: wrongStatus }],
          evidence: [baseEvidence],
          events,
        }),
      );
    }
  }
});

test("validate succeeds on real repository data even when input arrays are reversed", () => {
  validate({
    cases: [...data.cases].reverse(),
    evidence: [...data.evidence].reverse(),
    events: [...data.events].reverse(),
  });
});

test("buildCases sorts same-day events deterministically by ascending date then id", () => {
  const c = {
    id: "PIR-2026-990002",
    updated: "2026-12-31",
    questions: [],
  };
  const sameDay = [
    { id: "EVT-000084", caseId: c.id, date: "2026-12-30" },
    { id: "EVT-000061", caseId: c.id, date: "2026-12-30" },
    { id: "EVT-000070", caseId: c.id, date: "2026-12-30" },
  ];
  const earlier = { id: "EVT-000099", caseId: c.id, date: "2026-12-29" };
  const later = { id: "EVT-000001", caseId: c.id, date: "2026-12-31" };
  const expectedIds = [
    "EVT-000099",
    "EVT-000061",
    "EVT-000070",
    "EVT-000084",
    "EVT-000001",
  ];

  for (const order of permutations(sameDay)) {
    const events = [later, ...order, earlier];
    const snapshot = events.map((e) => e.id);
    const [built] = buildCases({ cases: [c], evidence: [], events });
    assert.deepEqual(
      built.events.map((e) => e.id),
      expectedIds,
    );
    assert.deepEqual(
      events.map((e) => e.id),
      snapshot,
    );
  }

  const forward = buildCases(data);
  const reversed = buildCases({
    cases: [...data.cases].reverse(),
    evidence: data.evidence,
    events: [...data.events].reverse(),
  });
  assert.deepEqual(
    forward.map((row) => [row.id, row.events.map((e) => e.id)]),
    reversed.map((row) => [row.id, row.events.map((e) => e.id)]),
  );
  const sample = forward.find((row) => row.id === "PIR-2026-000061");
  assert.deepEqual(
    sample.events.map((e) => e.id),
    ["EVT-000061", "EVT-000084"],
  );
});

test("selectHomeUpdates sorts same-day updates deterministically by descending date then id", () => {
  const cases = [
    {
      id: "PIR-2026-990010",
      evidence: [
        {
          id: "EVID-000010",
          date: "2026-05-01",
          response: true,
          position: "背景",
        },
        {
          id: "EVID-000014",
          date: "2026-05-01",
          response: false,
          position: "反证",
        },
        {
          id: "EVID-000099",
          date: "2026-05-02",
          response: false,
          position: "支持",
        },
      ],
    },
    {
      id: "PIR-2026-990011",
      evidence: [
        {
          id: "EVID-000012",
          date: "2026-05-01",
          response: true,
          position: "反证",
        },
      ],
    },
    {
      id: "PIR-2026-990012",
      evidence: [
        {
          id: "EVID-000011",
          date: "2026-05-01",
          response: false,
          position: "反证",
        },
        {
          id: "EVID-000009",
          date: "2026-05-02",
          response: true,
          position: "背景",
        },
      ],
    },
  ];
  const expectedTop3 = ["EVID-000009", "EVID-000014", "EVID-000012"];
  const expectedAll = [
    "EVID-000009",
    "EVID-000014",
    "EVID-000012",
    "EVID-000011",
    "EVID-000010",
  ];

  for (const order of permutations(cases)) {
    const flipped = order.map((c) => ({
      ...c,
      evidence: [...c.evidence].reverse(),
    }));
    assert.deepEqual(
      selectHomeUpdates(order).map(({ e }) => e.id),
      expectedTop3,
    );
    assert.deepEqual(
      selectHomeUpdates(flipped, 3).map(({ e }) => e.id),
      expectedTop3,
    );
    assert.deepEqual(
      selectHomeUpdates(flipped, 10).map(({ e }) => e.id),
      expectedAll,
    );
  }
  assert.deepEqual(selectHomeUpdates(cases, 0), []);

  const built = buildCases(data);
  const flippedBuilt = [...built].reverse().map((c) => ({
    ...c,
    evidence: [...c.evidence].reverse(),
  }));
  assert.deepEqual(
    selectHomeUpdates(built).map(({ c, e }) => [c.id, e.id]),
    selectHomeUpdates(flippedBuilt).map(({ c, e }) => [c.id, e.id]),
  );
});

test("comparators and helpers handle missing or empty dates and ids deterministically", () => {
  const sparseEvents = [
    { id: "EVT-000002", date: "2026-01-01" },
    { id: "", date: "2026-01-01" },
    { date: "2026-01-01" },
    { id: "EVT-000001", date: "" },
    { id: "EVT-000003" },
  ];
  assert.deepEqual(
    [...sparseEvents]
      .sort(compareEvents)
      .map((e) => [e.date ?? "", e.id ?? ""]),
    [...sparseEvents]
      .reverse()
      .sort(compareEvents)
      .map((e) => [e.date ?? "", e.id ?? ""]),
  );
  assert.deepEqual(
    [...sparseEvents]
      .sort(compareLatest)
      .map((e) => [e.date ?? "", e.id ?? ""]),
    [...sparseEvents]
      .reverse()
      .sort(compareLatest)
      .map((e) => [e.date ?? "", e.id ?? ""]),
  );
  assert.equal([...sparseEvents].sort(compareLatest)[0].id, "EVT-000002");

  const sparseCases = [
    { id: "PIR-2026-000002", updated: "2026-01-01" },
    { id: "PIR-2026-000001", updated: "" },
    { updated: "2026-01-01" },
  ];
  assert.deepEqual(
    [...sparseCases]
      .sort(compareCases)
      .map((c) => [c.updated ?? "", c.id ?? ""]),
    [...sparseCases]
      .reverse()
      .sort(compareCases)
      .map((c) => [c.updated ?? "", c.id ?? ""]),
  );

  const sparseUpdates = [
    {
      id: "PIR-2026-000001",
      evidence: [{ date: "2026-01-01", response: true }],
    },
    {
      id: "PIR-2026-000002",
      evidence: [{ date: "2026-01-01", response: true }],
    },
    { id: "PIR-2026-000003" },
  ];
  assert.deepEqual(
    selectHomeUpdates(sparseUpdates, 3).map(({ c }) => c.id),
    ["PIR-2026-000002", "PIR-2026-000001"],
  );
  assert.deepEqual(
    selectHomeUpdates([...sparseUpdates].reverse(), 3).map(({ c }) => c.id),
    ["PIR-2026-000002", "PIR-2026-000001"],
  );
});
