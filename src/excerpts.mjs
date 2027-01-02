import { parseSections } from "./submission.mjs";
import { figureSection, parseFigures } from "./figures.mjs";

export const kinds = ["文本", "代码", "公式", "表格", "数据", "图片"];
export const roles = ["原文", "对照", "差异", "澄清"];
export const colors = {
  原文: "#ffdf80",
  对照: "#add9ff",
  差异: "#ffc197",
  澄清: "#afe5be",
};

function line(text, max, field) {
  if (
    typeof text !== "string" ||
    !text.trim() ||
    /^(?:TODO|待填.*|占位.*|略|同上|见原文|见论文|见附件|暂无)$/i.test(
      text.trim(),
    ) ||
    [...text].length > max ||
    /[\p{Cc}\p{Bidi_Control}\u2028\u2029]|<!--/u.test(text)
  )
    throw Error("请检查摘抄的" + field + "，填写 " + max + " 字以内的单行文字");
  return text.trim();
}

export function markRange(text, start, end) {
  if (
    !Number.isInteger(start) ||
    !Number.isInteger(end) ||
    start < 0 ||
    end > text.length ||
    start >= end ||
    !text.slice(start, end).trim() ||
    /[⟦⟧]/u.test(text)
  )
    throw Error("请在原文中选中一处文字，或先移除已有的 ⟦ ⟧");
  return (
    text.slice(0, start) + "⟦" + text.slice(start, end) + "⟧" + text.slice(end)
  );
}

export function parts(text) {
  const m = /^([^⟦⟧]*)⟦([^⟦⟧]+)⟧([^⟦⟧]*)$/u.exec(text);
  if (
    !m ||
    !m[2].trim() ||
    [...text].length > 602 ||
    /[\p{Bidi_Control}\u0000\u000b\u000c\r]|^ {0,3}~{3,}/mu.test(text)
  )
    throw Error("摘抄限 600 字，用一对 ⟦ ⟧ 标出重点，不要嵌套围栏");
  return m.slice(1);
}

// Percentages refer to the original, uncropped image. Do not clamp bad input.
export function region(values) {
  if (
    values.length !== 4 ||
    values.some((v) => !/^\d{1,3}(?:\.\d{1,3})?$/.test(String(v)))
  )
    throw Error("图片选区需要左、上、宽、高四个百分数");
  const [x, y, w, h] = values.map(Number);
  if (!w || !h || x + w > 100.000001 || y + h > 100.000001)
    throw Error("图片选区不能越界或为空");
  return [x, y, w, h];
}

function header({ role, kind, source, location, note }) {
  if (!kinds.includes(kind) || !roles.includes(role))
    throw Error("请检查摘抄用途与类型");
  const url = line(source, 500, "来源");
  if (
    !/^https:\/\/[^\s<>\\]+$/u.test(url) ||
    !URL.canParse(url) ||
    new URL(url).username ||
    new URL(url).password
  )
    throw Error("摘抄来源需为不含登录信息的公开 HTTPS 链接");
  return [
    "### " + [role, kind].join(" · "),
    "来源 " + url,
    "定位 " + line(location, 140, "定位"),
    "批注 " + line(note, 180, "批注"),
  ];
}

export function excerptBlock(item) {
  const rows = header(item);
  if (item.kind === "图片") {
    rows.push("配图 " + item.path, "选区 " + region(item.box).join(" "));
  } else {
    parts(item.text);
    rows.push("~~~", item.text, "~~~");
  }
  return rows.join("\n");
}

export function parseExcerpts(md, figures, { historical = false } = {}) {
  const { text, headings } = parseSections(md);
  const hits = headings.filter((h) => h.title === "证据摘抄");
  if (!hits.length && historical) return [];
  if (!hits.length)
    throw Error(
      "每份研究投稿至少需要一条证据摘抄，请高亮原文或框选图片并写明来源和批注",
    );
  const h = hits[0];
  if (
    hits.length !== 1 ||
    !headings.slice(0, headings.indexOf(h)).some((x) => x.title === "调查记录")
  )
    throw Error("请在调查记录后保留一个证据摘抄区块");
  const lines = text
    .slice(h.index + h.length, headings[headings.indexOf(h) + 1]?.index)
    .trim()
    .split("\n");
  const items = [];
  let i = 0;
  function field(prefix) {
    const s = lines[i++] ?? "";
    if (!s.startsWith(prefix + " ")) throw Error("摘抄缺少「" + prefix + "」");
    return s.slice(prefix.length + 1).trim();
  }
  while (i < lines.length) {
    const [role, kind, extra] = field("###").split(" · ");
    if (extra !== undefined) throw Error("摘抄标题只填用途与类型");
    const item = {
      role,
      kind,
      source: field("来源"),
      location: field("定位"),
      note: field("批注"),
    };
    header(item);
    if (kind === "图片") {
      const path = field("配图");
      item.box = region(field("选区").split(/ +/));
      figures ??= parseFigures(md);
      const matching = figures.filter((f) => f.path === path);
      if (matching.length !== 1 || matching[0].stage !== "全程显示")
        throw Error("图片摘抄必须唯一对应标为全程显示的配图");
      item.image = figures.indexOf(matching[0]);
    } else {
      if (lines[i++] !== "~~~") throw Error("请用单独一行 ~~~ 开始摘抄");
      const end = lines.indexOf("~~~", i);
      if (end < 0) throw Error("请用单独一行 ~~~ 结束摘抄");
      item.text = lines.slice(i, end).join("\n");
      parts(item.text);
      i = end + 1;
    }
    items.push(item);
    while (i < lines.length && !lines[i].trim()) i++;
  }
  return items;
}

// The form supplies the section headings and the actual files. A pasted
// second heading must not hide later excerpts or create phantom attachments.
export function appendEvidence(body, manual, photos) {
  const reserved = ["证据摘抄", "互动配图", "证据附件"];
  if (parseSections(body).headings.some((h) => reserved.includes(h.title)))
    throw Error(
      "请用下方的摘抄、配图和附件区域填写材料，不要在正文中另加这些标题",
    );
  if (parseSections(manual).headings.length)
    throw Error("已添加的摘抄只填从 ### 开始的条目，不要重复二级标题");
  const blocks = [manual.trim(), ...photos.map((p) => p.excerpt)].filter(
    Boolean,
  );
  const section = blocks.length
    ? "\n\n## 证据摘抄\n\n" + blocks.join("\n\n")
    : "";
  return body + section + figureSection(photos);
}

export function formatExcerpt(item, images) {
  return [
    [item.role, item.kind].join(" · "),
    item.kind === "图片"
      ? images[item.image].caption +
        " · 左/上/宽/高 " +
        item.box.map((v) => v + "%").join(" / ")
      : item.text,
    "批注　" + item.note,
    item.location + "　" + item.source,
  ].join("\n");
}
