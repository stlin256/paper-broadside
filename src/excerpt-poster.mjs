import { colors, parts } from "./excerpts.mjs";

// Render one annotated source with the finding and its boundary. No requests
// for remote material: a picture must come from this site's figure or a draft.
export async function excerptPoster(item, card, backlink) {
  const canvas = document.createElement("canvas");
  canvas.width = 1080;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw Error("当前浏览器无法绘图");
  const paint = colors[item.role];
  const picture = card.images[item.image];
  let img;
  if (picture) {
    const url = new URL(picture.src, location.href);
    if (url.origin !== location.origin) throw Error("只能使用本地配图");
    img = new Image();
    img.src = url.href;
    await img.decode();
  }
  await document.fonts.ready;
  const x = 64, width = canvas.width - 2 * x;
  const ink = "#252922", muted = "#545d50";
  function layout(draw) {
    let y = 54;
    ctx.textBaseline = "top";
    function block(value, size, color = ink, weight = 400, mono = false, highlight = false) {
      ctx.font = weight + " " + size + "px " + (mono ? "Menlo, monospace" : '"PingFang SC",system-ui,sans-serif');
      const height = Math.ceil(size * 1.5);
      let left = x, active = false;
      for (const char of value) {
        if (highlight && (char === "⟦" || char === "⟧")) {
          active = char === "⟦";
          continue;
        }
        const glyph = char === "\t" ? "    " : char;
        const w = ctx.measureText(glyph).width;
        if (left + w > x + width || char === "\n") {
          y += height;
          left = x;
        }
        if (char === "\n") continue;
        if (draw) {
          if (active) {
            ctx.fillStyle = paint;
            ctx.fillRect(left, y, w + 1, size * 1.18);
          }
          ctx.fillStyle = color;
          ctx.fillText(glyph, left, y);
        }
        left += w;
      }
      y += height + 20;
    }
    if (draw) {
      ctx.fillStyle = "#faf9f5";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.fillStyle = "#364735";
      ctx.fillRect(x, y, 68, 7);
    }
    y += 25;
    block("Paper Broadside    /    " + (card.attribution || "本地草稿"), 26, muted, 600);
    block(card.一句话标题, 49, ink, 700);
    block(card.一分钟读懂, 30, muted);
    y += 14;
    if (draw) {
      ctx.fillStyle = paint;
      ctx.fillRect(x, y - 3, 12, 33);
    }
    block("　" + item.role + "  /  " + item.kind + "    ·    " + item.location, 25, ink, 600);
    if (img) {
      const scale = Math.min(width / img.naturalWidth, 880 / img.naturalHeight);
      const w = img.naturalWidth * scale, h = img.naturalHeight * scale;
      if (draw) {
        const left = x + (width - w) / 2;
        ctx.drawImage(img, left, y, w, h);
        const [l,t,bw,bh] = item.box;
        const args = [left + w*l/100, y + h*t/100, w*bw/100, h*bh/100];
        ctx.strokeStyle = ink;
        ctx.lineWidth = 8;
        ctx.strokeRect(...args);
        ctx.strokeStyle = paint;
        ctx.lineWidth = 5;
        ctx.strokeRect(...args);
      }
      y += h + 16;
      block(picture.caption, 24, muted);
    } else {
      parts(item.text);
      block(item.text, item.kind === "文本" ? 38 : 30, ink, 500, item.kind !== "文本", true);
    }
    block("批注　" + item.note, 29, muted);
    if (draw) {
      ctx.fillStyle = "#d2d7ce";
      ctx.fillRect(x, y, width, 2);
    }
    y += 30;
    block("核对结果　" + card.核对结果, 32, ink, 600);
    block("证据边界　" + card.证据边界, 28, muted);
    block("摘抄来源　" + item.source, 22, muted);
    block("核查依据　" + card.来源定位, 22, muted);
    if (backlink) block("完整证据　" + backlink, 22, muted);
    return Math.ceil(y + 28);
  }
  const height = layout(false);
  if (height > 8192) throw Error("长图超限，请改用复制证据卡");
  canvas.height = height;
  layout(true);
  return new Promise((resolve, reject) => canvas.toBlob(blob => {
    if (blob) resolve(blob);
    else reject(Error("无法导出图片"));
  }, "image/png"));
}
