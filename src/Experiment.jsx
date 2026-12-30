import React, { useEffect } from "react";
import {
  defineRegistry,
  JSONUIProvider,
  Renderer,
  useBoundProp,
} from "@json-render/react";
import { catalog } from "./catalog.mjs";
import { formulas, readValue } from "./demo.mjs";
import "./experiment.css";

function Distance({ value }) {
  return (
    <svg viewBox="0 0 320 238" width="100%" height="100%">
      <path
        d="M100 18V219H220V18"
        fill="none"
        stroke="currentColor"
        strokeDasharray="3 5"
        opacity=".4"
      />
      <line
        x1="100"
        y1={219 - value}
        x2="220"
        y2="219"
        stroke="var(--accent)"
        strokeWidth="3"
      />
      <text x="220" y="229" fontSize="30" textAnchor="middle">
        ☕
      </text>
      <text x="100" y={229 - value} fontSize="30" textAnchor="middle">
        🍎
      </text>
    </svg>
  );
}
function Checklist({ value }) {
  return (
    <div className="rounds">
      {[1, 4].map((count, i) => (
        <div key={i}>
          第{i ? "二" : "一"}轮{" "}
          {Array.from({ length: count }, (_, j) => (
            <b key={j}>{!i || j < value ? "✓" : "·"}</b>
          ))}
        </div>
      ))}
    </div>
  );
}
function Pair({ value }) {
  return (
    <div className="rounds">
      <div>
        固定猜法 <b>A</b>
        <b>B</b>
      </div>
      <div>
        答案顺序 <b>{value ? "B" : "A"}</b>
        <b>{value ? "A" : "B"}</b>
      </div>
      <small>{value ? "举例看交换过的一对" : "举例看原来的一对"}</small>
    </div>
  );
}
function Bars({ left, right, max, reference, value, offset, divisor }) {
  return (
    <div className="rounds w-4/5">
      <span>{left}</span>
      <meter className="w-full" max={max} value={reference} />
      <span>{right}</span>
      <meter className="w-full" max={max} value={(value + offset) / divisor} />
    </div>
  );
}
const figures = { Distance, Checklist, Pair, Bars };
function Diagram({ type, props }) {
  const View = figures[type];
  return (
    <div className="diagram" aria-hidden="true">
      <View {...props} />
    </div>
  );
}
export function Preview({ spec }) {
  const { type, props } = spec.elements.figure;
  return <Diagram type={type} props={{ ...props, value: spec.state.value }} />;
}
function Range({ props, bindings }) {
  const [value, setValue] = useBoundProp(props.value, bindings.value);
  const format = (n) => (props.scale === 10 ? (n / 10).toFixed(1) : String(n));
  useEffect(() => {
    const raw = new URL(location.href).searchParams.get("v");
    if (raw !== null)
      setValue(readValue({ max: props.max, start: value }, raw));
  }, []);
  return (
    <div>
      <label htmlFor="control">
        {props.label} <strong id="value">{format(value)}</strong>
      </label>
      <input
        id="control"
        type="range"
        min="0"
        max={props.max}
        value={value}
        aria-valuetext={format(value)}
        onChange={(e) => setValue(e.target.valueAsNumber)}
      />
      <div className="flex gap-2 flex-wrap">
        {props.presets.map((n) => (
          <button
            type="button"
            key={n}
            data-preset={n}
            aria-pressed={value === n}
            onClick={() => setValue(n)}
          >
            {format(n)}
          </button>
        ))}
      </div>
      <small data-note="">{props.note}</small>
    </div>
  );
}
const { registry } = defineRegistry(catalog, {
  components: {
    Experiment: ({ children }) => <div className="lab">{children}</div>,
    ...Object.fromEntries(
      Object.keys(figures).map((type) => [
        type,
        ({ props }) => <Diagram type={type} props={props} />,
      ]),
    ),
    Range,
    Compare: ({ props }) => (
      <output htmlFor="control">
        {formulas[props.formula](props.value).map((line, i) =>
          i === 2 ? <small key={i}>{line}</small> : <b key={i}>{line}</b>,
        )}
      </output>
    ),
  },
});
export default function Experiment({ spec }) {
  return (
    <JSONUIProvider registry={registry} initialState={spec.state}>
      <Renderer spec={spec} registry={registry} />
    </JSONUIProvider>
  );
}
