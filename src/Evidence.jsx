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
        step: z.int().min(0).max(2),
      }),
      description: "先看原说法，动手核对，再揭晓结果。",
    },
  },
  actions: {},
});
function Evidence({ props, bindings }) {
  const [step, choose] = useBoundProp(props.step, bindings.step);
  const labels = stages.slice(1);
  const [copy, setCopy] = useState("");
  const [ok, setOk] = useState(false);
  return (
    <section className="proofCard">
      <small>{props.attribution || "可分享的证据"} · 自己核对一次</small>
      <h3>{props.一句话标题}</h3>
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
      <div className="proofPictures">
        {props.images
          .filter(
            (img) => img.stage === stages[0] || img.stage === labels[step],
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
      <p>
        <b>能说明什么？</b> {props.证据边界}
      </p>
      <small>{props.来源定位}</small>
      <button
        type="button"
        onClick={async (e) => {
          const anchor = e.currentTarget.closest("[data-evidence-card]")?.id;
          const text = [
            props.attribution,
            props.一句话标题,
            props.一分钟读懂,
            ...[...labels, "证据边界", "来源定位"].map(
              (k) => k + " · " + props[k],
            ),
            ...props.images.map(
              (img) =>
                img.stage +
                " · " +
                img.caption +
                (anchor ? " " + new URL(img.src, location.href).href : ""),
            ),
            anchor ? location.origin + location.pathname + "#" + anchor : "",
          ].join("\n");
          try {
            await navigator.clipboard.writeText(text.trim());
            setOk(true);
          } catch {
            setCopy(text);
          }
        }}
      >
        {ok ? "已复制完整证据" : "复制证据卡"}
      </button>
      {copy && (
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
  useEffect(() => {
    const show = (e) => setDraft(e.detail);
    document.addEventListener("reader-preview", show);
    return () => document.removeEventListener("reader-preview", show);
  }, []);
  return draft ? (
    <EvidenceCard key={JSON.stringify(draft)} entry={draft} />
  ) : null;
}
