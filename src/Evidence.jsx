import React, { useEffect, useState } from "react";
import { defineCatalog } from "@json-render/core";
import { schema } from "@json-render/react/schema";
import {
  defineRegistry,
  JSONUIProvider,
  Renderer,
  useBoundProp,
} from "@json-render/react";
import { z } from "zod";
import { fields, evidenceSpec } from "./submission.mjs";
import "./evidence.css";
import { stages } from "./figures.mjs";
import Excerpt, { excerptSchema } from "./Excerpt.jsx";
import { copyWithFallback, formatEvidenceCopy } from "./submit-helpers.mjs";
const catalog = defineCatalog(schema, {
  components: {
    Evidence: {
      props: z.strictObject({
        ...Object.fromEntries(
          fields.slice(0, -1).map(([k, max]) => [k, z.string().max(max)]),
        ),
        images: z.array(
          z.strictObject({
            stage: z.enum(stages),
            caption: z.string().max(180),
            src: z.string(),
          }),
        ),
        attribution: z.string(),
        record: z.string().optional(),
        excerpts: z.array(excerptSchema).optional(),
        step: z.int().min(0).max(2),
      }),
      description: "先看原说法，动手核对，再揭晓结果。",
    },
  },
  actions: {},
});
const Locked = React.createContext(false);
function Evidence({ props, bindings }) {
  const locked = React.useContext(Locked);
  const [step, choose] = useBoundProp(props.step, bindings.step);
  const labels = stages.slice(1);
  const [copy, setCopy] = useState("");
  const [ok, setOk] = useState(false);
  const excerpts = props.excerpts || [];
  const visible = item => item.stage === stages[0] || item.stage === labels[step];
  return (
    <section className="proofCard" data-locked={locked || undefined}>
      <small>{props.attribution || "可分享的证据"} · 自己核对一次</small>
      <h2>{props.一句话标题}</h2>
      <p>{props.一分钟读懂}</p>
      <div className="flex flex-wrap gap-2">
        {labels.map((label, i) => (
          <button
            type="button"
            key={label}
            aria-pressed={step === i}
            onClick={() => choose(i)}
          >
            {i === 2 ? "揭晓结果" : label}
          </button>
        ))}
      </div>
      <div className="reading" aria-live="polite">
        <strong>{labels[step]}</strong> {props[labels[step]]}
      </div>
      {excerpts.map((item, i) =>
        <Excerpt item={item} index={i} key={i} card={props} locked={locked} />
      )}
      <div className="proofPictures">
        {props.images
          .filter(
            (img, i) => visible(img) && !excerpts.some(item => item.image === i),
          )
          .map((img) => (
            <figure key={img.src}>
              <a
                href={img.src}
                target="_blank"
                rel="noopener noreferrer"
                aria-label={"打开原图 · " + img.caption}
              >
                <img src={img.src} alt={img.caption} loading="lazy" />
              </a>
              <figcaption>
                {img.caption} ·{" "}
                <a href={img.src} target="_blank" rel="noopener noreferrer">
                  查看原图 ↗
                </a>
              </figcaption>
            </figure>
          ))}
      </div>
      {props.record && (
        <details className="evidenceRecord">
          <summary>展开调查记录 · 查看公式、代码和颜色标注</summary>
          <div className="recordText" dangerouslySetInnerHTML={{ __html: props.record }} />
        </details>
      )}
      <p>
        <b>能说明什么？</b> {props.证据边界}
      </p>
      <small>{props.来源定位}</small>
      <button
        type="button"
        disabled={locked}
        onClick={async (e) => {
          const anchor = e.currentTarget.closest("[data-evidence-card]")?.id;
          const text = formatEvidenceCopy(props, labels, anchor, location);
          const { ok: copied, copy: fallback } = await copyWithFallback(
            text,
            (value) => navigator.clipboard.writeText(value),
          );
          setCopy(fallback);
          setOk(copied);
        }}
      >
        {ok ? "已复制完整证据" : "复制证据卡"}
      </button>
      {copy && !locked && (
        <textarea
          readOnly
          aria-label="手动复制完整证据"
          value={copy}
          onFocus={(e) => e.target.select()}
        />
      )}
    </section>
  );
}
const { registry } = defineRegistry(catalog, { components: { Evidence } });
export default function EvidenceCard({ entry, attribution = "" }) {
  const spec = evidenceSpec(entry, attribution);
  return (
    <JSONUIProvider registry={registry} initialState={spec.state}>
      <Renderer registry={registry} spec={spec} />
    </JSONUIProvider>
  );
}
export function DraftPreview() {
  const [draft, setDraft] = useState(null);
  const [locked, setLocked] = useState(true);
  useEffect(() => {
    const show = (e) => setDraft(e.detail);
    const gate = (e) => setLocked(e.detail);
    document.addEventListener("reader-lock", gate);
    document.addEventListener("reader-preview", show);
    return () => {
      document.removeEventListener("reader-preview", show);
      document.removeEventListener("reader-lock", gate);
    };
  }, []);
  return draft ? (
    <Locked.Provider value={locked}><EvidenceCard key={JSON.stringify(draft)} entry={draft} /></Locked.Provider>
  ) : null;
}
