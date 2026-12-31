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
// The inline reader already has a headline, introduction and evidence boundary.
// Keep all three in copied text and standalone previews.
const Reader = React.createContext({});

function Location({ value }) {
  return value.split(/(https:\/\/[^\s<>，。；]+)/u).map((part, index) => {
    if (index % 2 === 0 || !URL.canParse(part)) return part;
    const url = new URL(part);
    return (
      <a key={index} href={part} title={part}>
        {url.hostname} ↗
      </a>
    );
  });
}

function Evidence({ props, bindings }) {
  const { integrated, evidenceId } = React.useContext(Reader);
  const [step, choose] = useBoundProp(props.step, bindings.step);
  const labels = stages.slice(1);
  const [copy, setCopy] = useState("");
  const [ok, setOk] = useState(false);
  return (
    <section className="proofCard">
      {!integrated && (
        <>
          {props.attribution && <small>{props.attribution}</small>}
          <h3>{props.一句话标题}</h3>
          <p>{props.一分钟读懂}</p>
        </>
      )}
      <div className="proofTabs" role="group" aria-label="核对步骤">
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
        <strong className="sr-only">{labels[step]}　</strong>
        {props[labels[step]]}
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
      {!integrated && (
        <p>
          <b>证据边界</b>　{props.证据边界}
        </p>
      )}
      <div className="proofActions">
        <details>
          <summary>查看来源位置</summary>
          <p>
            <Location value={props.来源定位} />
          </p>
        </details>
        {evidenceId && <a href={"#" + evidenceId}>{evidenceId} ↓</a>}
        <button
          className="copyProof"
          aria-live="polite"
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
              setCopy("");
            } catch {
              setOk(false);
              setCopy(text);
            }
          }}
        >
          {ok ? "已复制完整证据" : "复制证据卡"}
        </button>
      </div>
      {copy && (
        <label className="proofManual" role="status">
          请选中并复制完整证据
          <textarea
            readOnly
            aria-label="手动复制完整证据"
            value={copy}
            onFocus={(e) => e.target.select()}
          />
        </label>
      )}
    </section>
  );
}
const { registry } = defineRegistry(catalog, { components: { Evidence } });
export default function EvidenceCard({
  entry,
  attribution = "",
  integrated = false,
  evidenceId,
}) {
  const spec = evidenceSpec(entry, attribution);
  return (
    <Reader.Provider value={{ integrated, evidenceId }}>
      <JSONUIProvider registry={registry} initialState={spec.state}>
        <Renderer registry={registry} spec={spec} />
      </JSONUIProvider>
    </Reader.Provider>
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
