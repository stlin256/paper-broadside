import React, { useState } from "react";
import { colors, kinds, parts, roles } from "./excerpts.mjs";
import { z } from "zod";

export const excerptSchema = z.strictObject({
  role: z.enum(roles),
  kind: z.enum(kinds),
  source: z.string(),
  location: z.string(),
  note: z.string(),
  text: z.string().optional(),
  image: z.int().nonnegative().optional(),
  box: z.tuple([z.number(), z.number(), z.number(), z.number()]).optional(),
});

export default function Excerpt({ item, card, index, locked }) {
  const [marked, mark] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, warn] = useState("");
  const pic = card.images[item.image];
  const [x,y,w,h] = item.box ?? [];
  const [before, focus, after] = pic ? [] : parts(item.text);
  async function save(e) {
    const button = e.currentTarget;
    const anchor = button.closest("[data-evidence-card]")?.id;
    setBusy(true);
    warn("");
    try {
      const { excerptPoster } = await import("./excerpt-poster.mjs");
      const blob = await excerptPoster(item, card, anchor ? location.origin + location.pathname + "#" + anchor : "");
      if (!button.isConnected || button.closest("[hidden], [data-locked]")) return;
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = (anchor || "draft") + "-excerpt-" + (index + 1) + ".png";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    } catch {
      warn("图片生成失败，请确认原图能打开，或复制完整证据卡。");
    } finally {
      setBusy(false);
    }
  }
  return (
    <figure className="clip" style={{ "--clip-color": colors[item.role] }}>
      <div className="clipBar">
        <b>{String(index + 1).padStart(2,"0")}　{item.role}　·　{item.kind}</b>
        <button type="button" aria-pressed={marked} onClick={()=>mark(!marked)}>
          {marked ? "隐藏高亮" : "显示高亮"}
        </button>
      </div>
      {pic ? <>
        <div className="clipPic">
          <img src={pic.src} alt={pic.caption} />
          {marked && <span aria-hidden="true" style={{left:x+"%", top:y+"%", width:w+"%", height:h+"%"}} />}
        </div>
        <div className="clipCaption">{pic.caption}　<a href={pic.src} target="_blank" rel="noopener noreferrer">查看原图 ↗</a></div>
      </> : <div className={item.kind === "文本" ? "clipQuote" : "clipCode"}>
        {before}{marked ? <mark>{focus}</mark> : focus}{after}
      </div>}
      <figcaption>
        <div className="clipNote"><b>批注</b>　{item.note}</div>
        <div className="clipBar">
          <a href={item.source} target="_blank" rel="noopener noreferrer">{item.location} ↗</a>
          <button type="button" disabled={locked || busy} onClick={save}>
            {busy ? "生成中…" : "保存高亮图 ↓"}
          </button>
        </div>
        {error && <div role="status">{error}</div>}
      </figcaption>
    </figure>
  );
}
