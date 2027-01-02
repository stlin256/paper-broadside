import { readdirSync, readFileSync, lstatSync } from "node:fs";
import { parseSubmission } from "../src/submission.mjs";
import legacy from "./legacy-readers.json" with { type: "json" };
import sources from "../data/reader-sources.json" with { type: "json" };
import { data } from "./check.mjs";
import { parseFigures, imageExtension } from "../src/figures.mjs";
import { parseExcerpts } from "../src/excerpts.mjs";
import { historicalFiles, baselineJson } from "./excerpt-policy.mjs";
import { dirname, join, sep } from "node:path";
export const publishedFigures = new Map();
const entries = new Map();
const root = "submissions/";
const paths = new Set();
for (const raw of readdirSync(root, { recursive: true })) {
  const name = raw.split(sep).join("/");
  const file = root + name;
  const stat = lstatSync(file);
  if (stat.isSymbolicLink()) throw Error("投稿不能使用符号链接 " + file);
  if (!stat.isDirectory() && name !== "TEMPLATE.md") {
    if (!stat.isFile()) throw Error("投稿必须是普通文件 " + file);
    paths.add(file);
  }
}
const historical = historicalFiles(paths);
const previous = baselineJson("data/reader-sources.json");
const oldLegacy = baselineJson("scripts/legacy-readers.json");
if (JSON.stringify(oldLegacy) !== JSON.stringify(legacy)) throw Error("不得变更历史投稿豁免清单");
export const excerptStats = { historical: 0, submissions: 0, excerpts: 0 };
for (const file of paths) {
  const name = file.slice(root.length);
  const main = name.includes("/") ? name.split("/")[0] + "/README.md" : name;
  if (
    !/^(?:[^/]+\.md|[^/]+\/README\.md)$/.test(main) ||
    !lstatSync(root + main, { throwIfNoEntry: false })?.isFile()
  )
    throw Error(
      "请使用 submissions/短名.md 或 submissions/短名/README.md 并附证据 " +
        file,
    );
  if (name !== main) continue;
  const old = historical.has(file);
  if (old) excerptStats.historical++;
  if (old && legacy.files.includes(file)) continue;
  const entry = readEntry(file, old);
  entries.set(file, entry);
  if (!old) {
    excerptStats.submissions++;
    excerptStats.excerpts += entry.entry.excerpts.length;
  }
}
function readEntry(file, historical = false) {
  try {
    const md = readFileSync(file, "utf8");
    const figures = parseFigures(md);
    const excerpts = parseExcerpts(md, figures, { historical });
    const images = figures.map(({ path, stage, caption }) => {
      if (!file.endsWith("/README.md"))
        throw Error("含配图的投稿请使用独立目录");
      const local = join(dirname(file), path);
      if (
        !lstatSync(dirname(local)).isDirectory() ||
        !lstatSync(local).isFile()
      )
        throw Error("配图必须是稿件内的普通文件");
      const ext = imageExtension(readFileSync(local));
      if (!path.replace(/\.jpeg$/, ".jpg").endsWith("." + ext))
        throw Error("配图内容与扩展名不符 " + path);
      return { local, stage, caption, ext };
    });
    return { entry: { ...parseSubmission(md), excerpts }, images };
  } catch (e) {
    throw Error(file + " · " + e.message);
  }
}
export const readers = {};
// Editorial demonstration for a pre-reader submission. Keep it separate from
// the contributor's immutable submission and evidence registration.
const example = "docs/ifeval-excerpts/README.md";
const sampleId = "EVID-000036";
const sample = data.evidence.find(e => e.id === sampleId);
if (sample?.caseId !== "PIR-2026-000032" || !sample.materials?.endsWith("/submissions/ifeval-keyword-frequency.md") || sources[sampleId])
  throw Error("请复查 IFEval 摘抄示例的来源绑定");
entries.set(example, readEntry(example));
for (const [id, file] of Object.entries({...sources, [sampleId]: example})) {
  if (!data.evidence.some((e) => e.id === id) || !entries.has(file))
    throw Error("读者卡未关联有效证据或新稿 " + id);
  const { entry, images } = entries.get(file);
  if (!entry.excerpts.length && previous[id] !== file)
    throw Error(id + " 新登记不得借用无摘抄的历史稿件");
  readers[id] = {
    ...entry,
    ...(file === example && { editorial: true }),
    images: images.map(({ local, stage, caption, ext }, i) => {
      const name = id + "-" + (i + 1) + "." + ext;
      publishedFigures.set(name, local);
      return { stage, caption, name };
    }),
  };
}
for (const e of data.evidence) {
  if (!legacy.evidence.includes(e.id) && !readers[e.id])
    throw Error(e.id + " 缺少 data/reader-sources.json 的投稿正文映射");
}
