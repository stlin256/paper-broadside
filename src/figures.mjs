export const stages = ["全程显示", "原说法", "动手核对", "核对结果"];
export function imageExtension(bytes) {
  const prefix = (n, length) =>
    String.fromCharCode(...bytes.subarray(n, n + length));
  if (prefix(0, 8) === "\x89PNG\r\n\x1a\n") return "png";
  if (prefix(0, 3) === "\xff\xd8\xff") return "jpg";
  if (prefix(0, 4) === "RIFF" && prefix(8, 4) === "WEBP") return "webp";
  throw Error("互动配图仅支持 PNG、JPEG、WebP 图片");
}
export function figureSection(items) {
  if (!items.length) return "";
  return (
    "\n\n## 互动配图\n\n" +
    items
      .map(({ stage, caption, path }) => {
        if (
          !stages.includes(stage) ||
          !caption.trim() ||
          /[\[\]\\\r\n]/.test(caption)
        )
          throw Error("请填写配图说明，避免使用方括号、反斜杠或换行");
        return "![" + stage + " · " + caption.trim() + "](" + path + ")";
      })
      .join("\n\n")
  );
}
export function parseFigures(md) {
  const sections = md.replace(/\r/g, "").split(/^## +互动配图 *$/m);
  if (sections.length === 1) return [];
  if (sections.length !== 2) throw Error("只能有一个互动配图区块");
  return sections[1]
    .split(/^## /m)[0]
    .trim()
    .split(/\n+/)
    .map((line) => {
      const match = line
        .trim()
        .match(
          /^!\[([^·]+) · ([^\[\]\\]{1,180})\]\((evidence\/[\p{L}\p{N}_-][\p{L}\p{N}_.-]*\.(?:png|jpe?g|webp))\)$/u,
        );
      if (!match || !stages.includes(match[1]) || !match[2].trim())
        throw Error("请检查互动配图的阶段、说明和 evidence/ 下的图片路径");
      return { stage: match[1], caption: match[2].trim(), path: match[3] };
    });
}
