import { readdirSync, readFileSync, lstatSync } from "node:fs";
import { parseSubmission } from "../src/submission.mjs";
import legacy from "./legacy-readers.json" with { type: "json" };
import sources from "../data/reader-sources.json" with { type: "json" };
import { data } from "./check.mjs";
import { parseFigures, imageExtension } from "../src/figures.mjs";
import { dirname, join } from "node:path";
export const publishedFigures = new Map();
const entries = new Map();
const root = "submissions/";
for (const name of readdirSync(root, { recursive: true })) {
  const file = root + name;
  const stat = lstatSync(file);
  if (stat.isSymbolicLink()) throw Error("投稿不能使用符号链接 " + file);
  if (
    stat.isDirectory() ||
    name === "TEMPLATE.md" ||
    legacy.files.includes(file)
  )
    continue;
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
  try {
    const md = readFileSync(file, "utf8");
    const images = parseFigures(md).map(({ path, stage, caption }) => {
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
    entries.set(file, { entry: parseSubmission(md), images });
  } catch (e) {
    throw Error(file + " · " + e.message);
  }
}
export const readers = {};
for (const [id, file] of Object.entries(sources)) {
  if (!data.evidence.some((e) => e.id === id) || !entries.has(file))
    throw Error("读者卡未关联有效证据或新稿 " + id);
  const { entry, images } = entries.get(file);
  readers[id] = {
    ...entry,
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
