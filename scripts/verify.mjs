import { inspectControls } from "./control-labels.mjs";
import { readFileSync, readdirSync, existsSync } from "node:fs";
import assert from "node:assert/strict";
import { verifyFeed } from "./verify-feed.mjs";
import { parse } from "parse5";
import { normalize } from "../src/find.mjs";
import { data } from "./check.mjs";
import { filesFor } from "../src/attachments.mjs";
const read = (p) => readFileSync("dist/" + p, "utf8");
const pages = readdirSync("dist", { recursive: true }).filter((p) =>
  p.endsWith(".html"),
);
assert.equal(pages.length, data.cases.length + 9);
// 首页只保留可直接浏览的记录，全文索引和随机候选池按需使用。
assert.doesNotMatch(read("index.html"), / data-(search|fields|pool)=/);
assert.equal(
  read("cases/index.html").match(/ data-search=/g)?.length,
  data.cases.length,
);
assert(Array.isArray(JSON.parse(read("sample.json"))));
const base = "/paper-broadside/";
const progress = read("progress/index.html");
for (const c of data.cases)
  assert(progress.includes('id="' + c.id + '"'), c.id);
const site = new URL(base, "https://stlin256.github.io");
for (const link of verifyFeed(read("progress.xml"), data, site)) {
  const url = new URL(link);
  const target = read(url.pathname.slice(base.length) + "index.html");
  assert(target.includes('id="' + url.hash.slice(1) + '"'), link);
}
for (const p of pages) {
  const url = new URL(
    base + (p.endsWith("/index.html") ? p.slice(0, -"index.html".length) : p),
    "https://example.invalid",
  );
  for (const [, raw] of read(p).matchAll(/(?:href|src|action)="([^"]*)"/g)) {
    if (
      !raw ||
      raw.startsWith("#") ||
      /^(?:[a-z][a-z0-9+.-]*:|\/\/)/i.test(raw)
    )
      continue;
    const path = new URL(raw, url).pathname;
    assert(path.startsWith(base), p + ": " + raw);
    const target = decodeURIComponent(path.slice(base.length));
    assert(
      existsSync(
        "dist/" +
          target +
          (target.endsWith("/") || !target ? "index.html" : ""),
      ),
      p + ": " + raw,
    );
  }
}
// 无障碍回归：标题层级、可访问名、唯一 id 与 lang。
for (const p of pages) {
  const html = read(p);
  assert.match(html, /<html[^>]+lang="[^"]+"/, p + ": 缺少 lang");
  for (const [tag] of html.matchAll(/<img\b[^>]*>/gi))
    assert.match(tag, /\balt\s*=/i, p + ": 图片缺少 alt");
  const { unnamed, duplicateIds } = inspectControls(html);
  assert.deepEqual(duplicateIds, [], p + ": 重复 id");
  const levels = [...html.matchAll(/<h([1-6])\b/gi)].map((m) => Number(m[1]));
  assert(levels.length, p + ": 缺少标题");
  assert.equal(levels[0], 1, p + ": 首个标题不是 h1");
  for (let i = 1; i < levels.length; i++)
    assert(
      levels[i] <= levels[i - 1] + 1,
      p + ": 标题层级从 h" + levels[i - 1] + " 跳到 h" + levels[i],
    );
  assert.deepEqual(unnamed, [], p + ": 表单控件缺少可访问名");
}

const db = JSON.parse(read("registry.json"));
for (const c of data.cases) {
  const html = read("cases/" + c.id + "/index.html");
  const entries = data.evidence.filter((e) => e.caseId === c.id);
  for (const e of entries) {
    const card = html.match(
      new RegExp(`<article [^>]*id="${e.id}"[^>]*>(.*?)</article>`, "s"),
    );
    assert(card, e.id);
    const links = [
      ...card[1].matchAll(
        /href="(\/paper-broadside\/cases\/[^"]+\/#EVID-\d+)"/g,
      ),
    ];
    const expected = data.evidence
      .filter((other) => other.group === e.group && other.id !== e.id)
      .map((other) => `/paper-broadside/cases/${other.caseId}/#${other.id}`);
    assert.deepEqual(links.map((m) => m[1]).sort(), expected.sort(), e.id);
  }
  const files = entries.flatMap(filesFor);
  assert.equal(html.includes('id="attachments"'), files.length > 0, c.id);
  const paths = [
    ...html.matchAll(/\/paper-broadside\/attachments\/([\w-]+\.json)/g),
  ];
  for (const [, path] of paths)
    assert.equal(typeof JSON.parse(read("attachments/" + path)), "string");
  if (files.length) assert(html.includes('href="#attachments"'), c.id);
}
for (const k in data) assert.deepEqual(db[k], data[k]);
const tasks = JSON.parse(read("tasks.json"));
// Check each card's actual search fields after HTML entity decoding.
function* elementsWith(node, attr) {
  if (node.attrs?.some((a) => a.name === attr)) yield node;
  for (const child of node.childNodes ?? []) yield* elementsWith(child, attr);
}
const textContent = (node) =>
  node.value ?? (node.childNodes ?? []).map(textContent).join("");
const queue = [...elementsWith(parse(read("queue/index.html")), "data-ids")];
const byId = new Map(data.cases.map((c) => [c.id, c]));
assert.equal(queue.length, tasks.length, "调查任务卡片数量");
for (const [i, task] of tasks.entries()) {
  const c = byId.get(task.caseId);
  const fields = [...elementsWith(queue[i], "data-task-field")];
  assert.deepEqual(
    fields.map((n) => normalize(textContent(n))).sort(),
    [c.title, c.claim, task.task].map(normalize).sort(),
    task.caseId + " 应能按论文标题、主张和问题检索",
  );
}
assert.equal(
  tasks.length,
  data.cases.flatMap((c) => c.questions.filter((q) => !q.resolved)).length,
);
const claims = new Map(
  tasks.map((t) => [new URL(t.claim).searchParams.get("title"), t]),
);
assert.equal(claims.size, tasks.length, "重复认领标题");
for (const c of data.cases) {
  c.questions.forEach((q, i) => {
    if (q.resolved) return;
    const title = "[认领] " + c.id + " / " + (i + 1);
    const task = claims.get(title);
    assert.equal(task?.caseId, c.id, title);
    assert.equal(task.task, q.text, title);
    assert.equal(
      new URL(task.claim).searchParams.get("body"),
      q.text + "\n计划与预计完成时间：",
      title,
    );
  });
}
console.log("Verified pages and exports:", pages.length);
const prompt = readFileSync("src/prompt.txt", "utf8").trim();
assert(readFileSync("README.md", "utf8").includes(prompt));
for (const page of ["index.html", "contribute/index.html"])
  assert(read(page).includes(prompt));
const guide = read("methodology/index.html");
for (const marker of ["TS-Guessing", "深度学习论文核查 SOP", "哪些结果会推翻质疑"])
  assert(guide.includes(marker), marker);
const sitemap = read("sitemap.xml");
const urls = new Set();
for (const page of pages) {
  const html = read(page);
  const meta = JSON.parse(
    html.match(/<script type="application\/ld\+json"[^>]*>(.*?)<\/script>/s)[1],
  );
  assert(
    meta.description &&
      html.includes('rel="canonical" href="' + meta.url + '"'),
  );
  assert(sitemap.includes("<loc>" + meta.url + "</loc>"));
  urls.add(meta.url);
}
assert.equal(urls.size, pages.length);
const byname = readFileSync("src/author-prompt.txt", "utf8").trim();
assert(readFileSync("README.md", "utf8").includes(byname));
for (const page of [
  "index.html",
  "authors/index.html",
  "contribute/index.html",
])
  assert(read(page).includes(byname));
for (const entry of [
  prompt,
  byname,
  readFileSync("AGENTS.md", "utf8"),
  readFileSync("skills/author-paper-review/SKILL.md", "utf8"),
]) assert(entry.includes("docs/INVESTIGATE.md"), "Missing review SOP link");

import { explain } from "../src/explain.mjs";
for (const c of data.cases) {
  const guide = explain(
    c,
    data.evidence.filter((e) => e.caseId === c.id),
  );
  const html = read("cases/" + c.id + "/index.html");
  const rows = [
    ...html.matchAll(/<li[^>]*data-citation="([^"]+)"[^>]*>([\s\S]*?)<\/li>/g),
  ];
  assert.deepEqual(
    rows.map((r) => r[1]),
    guide.sources.map((s) => s.id),
    c.id,
  );
  for (const [i, source] of guide.sources.entries()) {
    const row = rows[i][2];
    assert(
      row.includes(source.label) &&
        row.includes('href="#' + source.id + '"') &&
        row.includes('href="' + source.url.replaceAll("&", "&amp;") + '"'),
      c.id + " " + source.id,
    );
  }
}

import { publishedFigures } from "./readers.mjs";
for (const [name, path] of publishedFigures) {
  assert.deepEqual(
    readFileSync("dist/figures/" + name),
    readFileSync(path),
    name,
  );
}
