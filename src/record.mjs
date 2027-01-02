// Only text tokens are annotated. Code, link targets and submitted HTML
// never become styling instructions.
export const tones = { 蓝: "blue", 橙: "orange", 绿: "green", 紫: "purple" };

// The table rule splits cells *before* inline formatting. Probe the escaped
// version, then only change lines that Markdown actually recognises as tables.
// In particular, a fenced copy of a table must retain its original source.
function escapeColors(source) {
  return source.replace(/(\[\[[蓝橙绿紫])\|(?=[^\n|\]]+\]\])/gu, "$1\\|");
}
function protectTableColors(state) {
  const escaped = escapeColors(state.src);
  if (escaped === state.src) return;
  const blocks = [];
  state.md.block.parse(escaped, state.md, {}, blocks);
  const original = state.src.split("\n");
  const rows = escaped.split("\n");
  for (const token of blocks) {
    if (token.type !== "table_open") continue;
    for (let i = token.map[0]; i < token.map[1]; i++) original[i] = rows[i];
  }
  state.src = original.join("\n");
}

export function decorate(md) {
  md.core.ruler.before("block", "record-tables", protectTableColors);
  md.core.ruler.after("inline", "record-ink", (state) => {
    for (const block of state.tokens) {
      if (block.type !== "inline") continue;
      block.children = block.children.flatMap((token) => {
        if (token.type !== "text") return [token];
        const chunks = [];
        let pos = 0;
        const plain = (text) => {
          const t = new state.Token("text", "", 0);
          t.content = text;
          chunks.push(t);
        };
        // Do not pair equality operators in expressions like x==1 and y==2.
        const ink =
          /(?<![\w$=])==([^=\s](?:[^=\n]*[^=\s])?)==(?![\w$=])|\[\[([蓝橙绿紫])\|([^\]\n]+)\]\]/gu;
        for (const m of token.content.matchAll(ink)) {
          plain(token.content.slice(pos, m.index));
          const tag = m[1] ? "mark" : "span";
          const start = new state.Token("ink_open", tag, 1);
          start.attrSet("class", "ink-" + (tones[m[2]] ?? "yellow"));
          chunks.push(start);
          plain(m[1] ?? m[3]);
          chunks.push(new state.Token("ink_close", tag, -1));
          pos = m.index + m[0].length;
        }
        if (!pos) return [token];
        plain(token.content.slice(pos));
        return chunks;
      });
    }
  });
  return md;
}

export function formatSelection(text, style, inTable = false) {
  if (!text.trim() || /[\r\n]/.test(text)) throw Error("请先选中一行中的文字");
  const clean = text
    .trim()
    .replace(
      /^(?:==([^=]+)==|\[\[[蓝橙绿紫]\\?\|([^\]]+)\]\]|\*\*(.+)\*\*)$/u,
      (_, a, b, c) => a || b || c,
    );
  const wrap = (left, right) =>
    text.replace(text.trim(), () => left + clean + right);
  if (style === "清除") return wrap("", "");
  if (style === "加粗") return wrap("**", "**");
  if (style === "高亮" && !clean.includes("=")) return wrap("==", "==");
  if (Object.hasOwn(tones, style) && !clean.includes("]"))
    return wrap("[[" + style + (inTable ? "\\|" : "|"), "]]");
  throw Error("所选内容包含格式分隔符，请缩小选区");
}

// Probe a replacement using Markdown's own grammar. This also covers
// variable-length fences, multiline code spans and reference definitions.
function inspect(md, source, line) {
  const env = {};
  const tokens = md.parse(source, env);
  const protectedParts = [env.references];
  let inTable = false;
  for (const block of tokens) {
    if (
      block.type === "table_open" &&
      block.map[0] <= line &&
      line < block.map[1]
    )
      inTable = true;
    if (block.type === "fence" || block.type === "code_block")
      protectedParts.push([block.type, block.info, block.content]);
    for (const token of block.children ?? []) {
      if (token.type === "code_inline") protectedParts.push(token.content);
      if (token.type === "link_open" || token.type === "image")
        protectedParts.push(token.attrs);
    }
  }
  return { signature: JSON.stringify(protectedParts), inTable };
}

export async function formatRecordRange(source, start, end, style) {
  const { default: MarkdownIt } = await import("markdown-it");
  const md = new MarkdownIt();
  // Recognise even destinations rejected by the renderer. This parser
  // only compares tokens and is never used to render links.
  md.validateLink = () => true;
  md.core.ruler.before("block", "record-tables", protectTableColors);
  const before = source.slice(0, start);
  const after = source.slice(end);
  const line = before.split("\n").length - 1;
  const { signature, inTable } = inspect(md, source, line);
  const selection = source.slice(start, end);
  const replacement = formatSelection(selection, style, inTable);
  // Use a longer plain placeholder so even selecting a run of x cannot be a no-op.
  const probe = "x".repeat(selection.length + 1);
  if (signature !== inspect(md, before + probe + after, line).signature)
    throw Error("请避开代码和链接地址，缩小选区后重试");
  if (inTable && /(?<!\\)\|/.test(escapeColors(selection)))
    throw Error("请在一个表格单元格内选取文字");
  if (
    style === "高亮" &&
    ((replacement.startsWith("==") && /[\w$=]$/.test(before)) ||
      (replacement.endsWith("==") && /^[\w$=]/.test(after)))
  )
    throw Error("高亮请选中完整的单词或数值");
  return replacement;
}
