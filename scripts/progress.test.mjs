import test from "node:test";
import assert from "node:assert/strict";
import { verifyFeed } from "./verify-feed.mjs";
import { progressRows, progressFeed } from "../src/progress.mjs";

const base = "https://example.org/paper-broadside/";
const first = {
  id: "EVT-000001",
  date: "2025-12-12",
  status: "更正",
  description: "A & B < C",
};
const second = { ...first, id: "EVT-000002", status: undefined };
const reply = {
  id: "EVID-000003",
  date: "2026-01-01",
  description: "原始回应",
  position: "反证",
  response: true,
};
const paper = {
  id: "PIR-2026-000001",
  claim: "A < B",
  updated: "2026-12-31",
  events: [first, second],
  evidence: [reply],
  open: [{}],
};
test("按案件更新时间排序，保留早期出版事件和双重标签，不改原数据", () => {
  const old = {
    ...paper,
    id: "PIR-2026-000002",
    updated: "2026-12-30",
    events: [],
    evidence: [],
    open: [],
  };
  const rows = progressRows([old, paper]);
  assert.equal(rows[0].c, paper);
  assert.deepEqual(rows[0].flags, [
    "open",
    "response",
    "counter",
    "publication",
    "followup",
  ]);
  assert.deepEqual(rows[1].flags, []);
  assert.equal(rows[0].events[0], second);
  assert.equal(paper.events[0], first);
  assert.equal(rows[0].replies.length, 1);
});
test("订阅按材料日期排序，每条动态只发一次，保留站点子路径和 XML 转义", () => {
  const feed = progressFeed(progressRows([paper]), base);
  assert.equal(feed.match(/<item>/g).length, 3);
  assert(
    feed.includes(
      "<guid>" + base + "cases/" + paper.id + "/#" + reply.id + "</guid>",
    ),
  );
  assert(feed.indexOf(reply.id) < feed.indexOf(second.id));
  assert(feed.includes("A &amp; B &lt; C"));
  assert(feed.includes("A &lt; B"));
  assert(feed.includes("Thu, 01 Jan 2026 00:00:00 GMT"));
});
test("空订阅和同日超过 50 条记录，按编号稳定截取", () => {
  assert(!progressFeed([], base).includes("<item>"));
  const events = Array.from({ length: 55 }, (_, i) => ({
    ...first,
    id: "EVT-" + String(i).padStart(6, "0"),
  }));
  const feed = progressFeed(
    progressRows([{ ...paper, events, evidence: [] }]),
    base,
  );
  assert.equal(feed.match(/<item>/g).length, 50);
  assert(feed.includes("EVT-000054"));
  assert(!feed.includes("EVT-000004"));
});

test("RSS 仅替换 XML 1.0 非法码点，保留中文、换行、合法边界和代理对", () => {
  const bad = [
    ...Array.from({ length: 32 }, (_, i) => i).filter(
      (n) => ![9, 10, 13].includes(n),
    ),
    0xfffe,
    0xffff,
    0xd800,
    0xdfff,
  ];
  const valid = "中文\t\r\n🚀\ud7ff\ue000\ufffd\u{10000}\u{10ffff}";
  const text = valid + bad.map((n) => "|" + String.fromCodePoint(n)).join("");
  const expected = valid + "|�".repeat(bad.length);
  const rows = progressRows([
    {
      ...paper,
      claim: text,
      events: [{ ...first, description: text + "]]>&" }],
      evidence: [],
    },
  ]);
  const feed = progressFeed(rows, base);
  assert(feed.includes(expected + "</title>"));
  assert(
    feed.includes("<description>" + expected + "]]&gt;&amp;</description>"),
  );
  assert.equal(rows[0].c.claim, text);
  verifyFeed(
    feed,
    { events: [{ ...first, caseId: paper.id }], evidence: [] },
    base,
  );
});

test("回应兼反证的材料只发布一项，标题保留两种标签", () => {
  const feed = progressFeed(progressRows([{ ...paper, events: [] }]), base);
  assert.equal(feed.match(/<item>/g).length, 1);
  assert(feed.includes("<title>作者回应 · 反证 · " + paper.id));
});

test("对照登记库校验完整 RSS，拒绝错误的 XML、站点、GUID 和日期", () => {
  const feed = progressFeed(progressRows([paper]), base);
  const withCase = (row) => ({ ...row, caseId: paper.id });
  const data = {
    events: paper.events.map(withCase),
    evidence: paper.evidence.map(withCase),
  };
  assert.equal(verifyFeed(feed, data, base).length, 3);
  assert.equal(verifyFeed(Buffer.from(feed, "utf8"), data, base).length, 3);
  assert.equal(
    verifyFeed(Buffer.from("\ufeff" + feed, "utf8"), data, base).length,
    3,
  );
  assert.equal(
    verifyFeed(
      "\ufeff" + feed.replace('encoding="UTF-8"', 'encoding="utf-8"'),
      data,
      base,
    ).length,
    3,
  );
  const badUtf8 = Buffer.from(feed, "utf8");
  badUtf8[badUtf8.indexOf("<title>") + 7] = 0xff;
  for (const invalid of [
    null,
    123,
    badUtf8,
    "\ufeff\ufeff" + feed,
    Buffer.from("\ufeff\ufeff" + feed, "utf8"),
    feed.replace("原始回应", "原始\u000b回应"),
    feed.replace("&lt;", "&unknown;"),
    feed.replace("</rss>", ""),
    feed.replace("<guid>", "<guid>bad"),
    feed.replace("<guid>", "<guid>duplicate</guid><guid>"),
    feed.replaceAll(
      base + "cases/",
      "https://other.org/paper-broadside/cases/",
    ),
    feed.replace("01 Jan", "08 Jan"),
    feed.replaceAll(reply.id, first.id),
    feed.replace("<title>", "<title>\ud800X"),
    feed.replace("<title>", "<title>\udfffX"),
    feed.replace("</guid>", "<![CDATA[extra]]></guid>"),
    feed.replace("<channel>", "<channel><?pi x?>"),
    feed.replace('<?xml version="1.0" encoding="UTF-8"?>', ""),
    feed.replace('encoding="UTF-8"', 'encoding="ISO-8859-1"'),
    feed.replace('encoding="UTF-8"', 'encoding="UTF-8" standalone="x"'),
    feed.replace("<guid>", '<guid isPermaLink="invalid">'),
    feed.replace(
      '<rss version="2.0">',
      '<rss version="2.0" xmlns="https://x.test">',
    ),
    feed.replace("<channel>", '<channel extra="1">'),
    feed.replace("<item>", '<item extra="1">'),
    feed.replace("<channel>", "\u00a0<channel>"),
  ])
    assert.throws(() => verifyFeed(invalid, data, base));
});
