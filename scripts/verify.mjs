import { posts } from "../src/posts.mjs";
import { readFileSync, readdirSync, existsSync } from "node:fs";
import assert from "node:assert/strict";
import { data } from "./check.mjs";
import { filesFor } from "../src/attachments.mjs";
const read = (p) => readFileSync("dist/" + p, "utf8");
const pages = readdirSync("dist", { recursive: true }).filter((p) =>
  p.endsWith(".html"),
);
const newPages = [
  "workbench/index.html",
  "blog/index.html",
  ...posts.map((post) => "blog/" + post.slug + "/index.html"),
];
for (const page of newPages) assert(pages.includes(page), page);
assert.equal(pages.length, data.cases.length + 7 + newPages.length);
const base = "/paper-broadside/";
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
  const ids = [...html.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1]);
  assert.equal(new Set(ids).size, ids.length, p + ": 重复 id");
  const levels = [...html.matchAll(/<h([1-6])\b/gi)].map((m) => Number(m[1]));
  assert(levels.length, p + ": 缺少标题");
  assert.equal(levels[0], 1, p + ": 首个标题不是 h1");
  for (let i = 1; i < levels.length; i++)
    assert(
      levels[i] <= levels[i - 1] + 1,
      p + ": 标题层级从 h" + levels[i - 1] + " 跳到 h" + levels[i],
    );
  const labels = [...html.matchAll(/<label\b[^>]*>([\s\S]*?)<\/label>/gi)].map(
    (m) => m[1],
  );
  for (const [, tag, attrs] of html.matchAll(
    /<(input|select|textarea)\b([^>]*)>/gi,
  )) {
    if (/\btype="(hidden|submit|button|reset)"/i.test(attrs)) continue;
    const id = attrs.match(/\bid="([^"]+)"/)?.[1];
    assert(
      /\baria-label(?:ledby)?\s*=/i.test(attrs) ||
        /\btitle\s*=/i.test(attrs) ||
        (id && html.includes('for="' + id + '"')) ||
        labels.some((inner) => inner.includes("<" + tag)),
      p + ": 表单控件缺少可访问名",
    );
  }
}

const db = JSON.parse(read("registry.json"));
const queue = read("queue/index.html");
const destinations = new Set(
  Array.from(queue.matchAll(/href="([^"]+workbench\/\?case=[^"]+)"/g), (m) =>
    m[1].replaceAll("&amp;", "&"),
  ),
);
for (const c of data.cases) {
  const html = read("cases/" + c.id + "/index.html");
  for (const [i, q] of c.questions.entries()) {
    if (q.resolved) continue;
    const link = base + "workbench/?case=" + c.id + "&task=" + (i + 1);
    assert(destinations.has(link), "Queue entry missing for " + link);
    assert(
      html.replaceAll("&amp;", "&").includes('href="' + link + '"'),
      "Paper entry missing for " + link,
    );
  }
  const files = data.evidence
    .filter((e) => e.caseId === c.id)
    .flatMap(filesFor);
  assert.equal(html.includes('id="attachments"'), files.length > 0, c.id);
  const paths = [
    ...html.matchAll(/\/paper-broadside\/attachments\/([\w-]+\.json)/g),
  ];
  for (const [, path] of paths)
    assert.equal(typeof JSON.parse(read("attachments/" + path)), "string");
  if (files.length) assert(html.includes('href="#attachments"'), c.id);
}
for (const k in data) assert.deepEqual(db[k], data[k]);
assert.equal(
  JSON.parse(read("tasks.json")).length,
  data.cases.flatMap((c) => c.questions.filter((q) => !q.resolved)).length,
);
console.log("Verified pages and exports:", pages.length);
const prompt = readFileSync("src/prompt.txt", "utf8").trim();
assert(readFileSync("README.md", "utf8").includes(prompt));
for (const page of ["index.html", "contribute/index.html"])
  assert(read(page).includes(prompt));
const guide = read("methodology/index.html");
for (const marker of [
  "TS-Guessing",
  "深度学习论文核查 SOP",
  "哪些结果会推翻质疑",
])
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
])
  assert(entry.includes("docs/INVESTIGATE.md"), "Missing review SOP link");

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
