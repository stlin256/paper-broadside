import { readFileSync, readdirSync, existsSync } from "node:fs";
import assert from "node:assert/strict";
import { data } from "./check.mjs";
import { filesFor } from "../src/attachments.mjs";
const read = (p) => readFileSync("dist/" + p, "utf8");
const pages = readdirSync("dist", { recursive: true }).filter((p) =>
  p.endsWith(".html"),
);
assert.equal(pages.length, data.cases.length + 7);
for (const p of pages) {
  for (const [, url] of read(p).matchAll(/(?:href|src|action)="(\/[^"]*)"/g)) {
    assert(url.startsWith("/paper-broadside/"), url);
    const path = url.split(/[?#]/)[0].slice("/paper-broadside/".length);
    assert(
      existsSync(
        "dist/" + path + (path.endsWith("/") || !path ? "index.html" : ""),
      ),
      url,
    );
  }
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
assert.equal(
  JSON.parse(read("tasks.json")).length,
  data.cases.flatMap((c) => c.questions.filter((q) => !q.resolved)).length,
);
console.log("Verified pages and exports:", pages.length);
const prompt = readFileSync("src/prompt.txt", "utf8").trim();
assert(readFileSync("README.md", "utf8").includes(prompt));
for (const page of ["index.html", "contribute/index.html"])
  assert(read(page).includes(prompt));
assert(read("methodology/index.html").includes("TS-Guessing"));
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
