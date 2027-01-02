// The web form and repository check use the same reader-facing contract.
export const fields = [
  ["一句话标题", 50, "具体哪里对不上？用一句话说清楚。"],
  [
    "一分钟读懂",
    240,
    "给没读过论文的人举个例子。研究想做什么？差异为什么重要？",
  ],
  ["原说法", 180, "原文声称什么？保留成立条件，尽量用自己的话。"],
  ["动手核对", 200, "请读者看哪里、改什么或算哪一步？写出具体输入和操作。"],
  ["核对结果", 180, "点击揭晓后看到的具体观察。说明是实测、复算还是模拟。"],
  ["证据边界", 180, "有哪些合理解释？还不能得出什么结论？"],
  ["来源定位", 400, "公开 HTTPS 链接，加上版本和页码、表号或代码行号。"],
  [
    "调查记录",
    0,
    "技术方法、原始材料、复核步骤、反例、AI 参与和利益关系。可分小节。",
  ],
];
function openFence(line) {
  const match = line.match(/^ {0,3}(`{3,}|~{3,})(.*)$/);
  if (!match) return null;
  if (match[1][0] === "`" && match[2].includes("`")) return null;
  return { char: match[1][0], len: match[1].length };
}

function isClosingFence(line, fence) {
  const match = line.match(/^ {0,3}(`{3,}|~{3,})[ \t]*$/);
  return Boolean(
    match && match[1][0] === fence.char && match[1].length >= fence.len,
  );
}

function stripCommentsOutsideFences(md) {
  const lines = md.replace(/\r/g, "").split("\n");
  const parts = [];
  let fence = null;
  let inComment = false;
  let plain = [];
  const flushPlain = () => {
    if (!plain.length) return;
    parts.push(plain.join("\n").replace(/<!--[\s\S]*?-->/g, ""));
    plain = [];
  };
  for (const line of lines) {
    if (!fence) {
      if (!inComment) {
        const opened = openFence(line);
        if (opened) {
          flushPlain();
          fence = opened;
          parts.push(line);
          continue;
        }
      }
      plain.push(line);
      let cursor = 0;
      while (cursor < line.length) {
        if (!inComment) {
          const start = line.indexOf("<!--", cursor);
          if (start < 0) break;
          inComment = true;
          cursor = start + 4;
        } else {
          const end = line.indexOf("-->", cursor);
          if (end < 0) break;
          inComment = false;
          cursor = end + 3;
        }
      }
    } else {
      parts.push(line);
      if (isClosingFence(line, fence)) fence = null;
    }
  }
  flushPlain();
  return parts.join("\n");
}

export function findLevel2Headings(text) {
  const headings = [];
  let fence = null;
  let offset = 0;
  for (const line of text.split("\n")) {
    if (!fence) {
      const opened = openFence(line);
      if (opened) {
        fence = opened;
      } else {
        const match = line.match(/^## +(.+?)[ \t]*$/);
        if (match)
          headings.push({
            title: match[1],
            index: offset,
            length: line.length,
          });
      }
    } else if (isClosingFence(line, fence)) {
      fence = null;
    }
    offset += line.length + 1;
  }
  return headings;
}

export function parseSections(md) {
  const text = stripCommentsOutsideFences(md);
  return { text, headings: findLevel2Headings(text) };
}

export function parseSubmission(md) {
  const { text: clean, headings: sections } = parseSections(md);
  const result = {};
  let last = -1;
  for (const [key, max] of fields) {
    const index = sections.findIndex((m) => m.title === key);
    if (index <= last || sections.filter((m) => m.title === key).length !== 1)
      throw Error("请按模板顺序填写唯一的二级标题「" + key + "」");
    // The record may contain author-defined subsections. Only the
    // structured blocks following it delimit its Markdown.
    const next =
      key === "调查记录"
        ? sections
            .slice(index + 1)
            .find(({ title }) =>
              ["证据摘抄", "互动配图", "证据附件"].includes(title),
            )
        : sections[index + 1];
    const value = clean
      .slice(sections[index].index + sections[index].length, next?.index)
      .trim();
    if (
      !value ||
      /^(示例|暂无|略|同上|待填.*|TODO.*|N\/A|无|见附件|占位.*)$/i.test(value)
    )
      throw Error("请补充「" + key + "」的实际内容");
    if (max && ([...value].length > max || /^#|^(?:`{3,}|~{3,})/m.test(value)))
      throw Error(key + "应为 " + max + " 字以内的普通文字");
    result[key] = value;
    last = index;
  }
  if (result.原说法 === result.核对结果 || result.动手核对 === result.核对结果)
    throw Error("请分开描述原说法、操作和核对结果");
  const urls = [
    ...result.来源定位.matchAll(/https:\/\/[^\s<>，。；、）)\]]+/gu),
  ]
    .map((m) => m[0])
    .filter((u) => URL.canParse(u));
  const rest = urls
    .reduce((acc, u) => acc.replace(u, ""), result.来源定位)
    .replace(/[\s()[\]（）<>，。；、]+/g, "")
    .trim();
  if (!urls.length || !rest)
    throw Error("来源定位需含 HTTPS 链接和原文位置，请用空格分隔");
  return result;
}
export function evidenceSpec(entry, attribution = "") {
  const { 调查记录, editorial, images = [], ...copy } = entry;
  return {
    root: "evidence",
    state: { step: 0 },
    elements: {
      evidence: {
        type: "Evidence",
        props: { ...copy, images, attribution, step: { $bindState: "/step" } },
        children: [],
      },
    },
  };
}
