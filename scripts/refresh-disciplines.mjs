// Manual maintenance only. Review this snapshot before replacing the checked-in copy.
// node scripts/refresh-disciplines.mjs > outputs/openalex-topics.json
// A saved JSON array of OpenAlex Works can be supplied as the first argument.
import { readFileSync } from "node:fs";
import { data } from "./check.mjs";
import { identifiers } from "../src/swarm-data.mjs";

const source = "https://api.openalex.org/works";
const keys = new Set(data.cases.flatMap((c) => identifiers(c).keys));

async function download() {
  const ids = [...keys].sort();
  const records = [];
  for (let i = 0; i < ids.length; i += 35) {
    const batch = ids.slice(i, i + 35);
    const params = new URLSearchParams({
      filter: "doi:" + batch.join("|"),
      select: "id,doi,ids,title,primary_topic",
      per_page: "100",
    });
    const response = await fetch(source + "?" + params, { signal: AbortSignal.timeout(20000) });
    if (!response.ok) throw new Error("OpenAlex " + response.status);
    const { meta, results } = await response.json();
    if (meta.count > results.length) throw new Error("OpenAlex 返回不完整，请缩小批次");
    records.push(...results);
  }
  return records;
}

const records = process.argv[2] ? JSON.parse(readFileSync(process.argv[2], "utf8")) : await download();
const topics = {},
  works = {};
for (const record of records) {
  const t = record.primary_topic;
  if (!t || !record.title) continue;
  const doi = record.doi?.split("doi.org/").at(-1).toLowerCase();
  const arxiv = record.ids?.arxiv?.split("/").at(-1);
  const ids = [doi, arxiv && "10.48550/arxiv." + arxiv].filter((id) => keys.has(id));
  if (!ids.length) continue;
  const subfield = t.subfield.id.split("/").at(-1);
  if (!t.field.id.endsWith("/" + subfield.slice(0, 2))) throw new Error(t.id);
  const topic = t.id.split("/").at(-1);
  const id = record.id.split("/").at(-1);
  topics[topic] = { name: t.display_name, subfield };
  // Keep ambiguous pairs separate. Build-time matching checks both IDs and title.
  works[id] = { ids: [...new Set(ids)].sort(), title: record.title, topic };
}

if (!Object.keys(works).length) throw new Error("未返回可用分类");
function ordered(map) {
  return Object.fromEntries(
    Object.keys(map)
      .sort()
      .map((key) => [key, map[key]]),
  );
}
const retrieved = new Date().toLocaleDateString("sv-SE", { timeZone: "Asia/Shanghai" });
console.log(JSON.stringify({ source, retrieved, topics: ordered(topics), works: ordered(works) }, null, 2));
