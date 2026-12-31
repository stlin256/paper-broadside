import React, { createContext, useContext, useEffect } from "react";
import {
  defineRegistry,
  JSONUIProvider,
  Renderer,
  useBoundProp,
} from "@json-render/react";
import { catalog } from "./catalog.mjs";
import { formulas, readValue } from "./demo.mjs";
import "./experiment.css";

const base = import.meta.env.BASE_URL.replace(/\/?$/, "/");
const ControlId = createContext("control");

function Distance({ value }) {
  // Work in the scorer's coordinate space: each bounding box is 100 units wide.
  const y = 260 - value;
  return (
    <svg viewBox="0 0 346 362" width="100%" height="100%" fill="none">
      <g stroke="var(--muted)" strokeWidth="1.25">
        <path d={`M73 ${y}H147V260H267`} strokeDasharray="4 5" />
        <path d={`M77 ${y}V260m-5 0h10M72 ${y}h10M147 317v10m0-5h120m0-5v10`} />
      </g>
      <g stroke="var(--sea)" strokeWidth="1.6" strokeDasharray="5 4">
        <rect x="97" y={y - 50} width="100" height="100" />
        <rect x="217" y="210" width="100" height="100" />
      </g>
      <path d={`M147 ${y}L267 260`} stroke="var(--accent)" strokeWidth="3" />
      <image
        href={base + "apple.svg"}
        x="97"
        y={y - 50}
        width="100"
        height="100"
      />
      <image href={base + "cup.svg"} x="217" y="210" width="100" height="100" />
      <g fill="currentColor" fontFamily="var(--mono,system-ui)" fontSize="21">
        <text x="70" y={266 - value / 2} textAnchor="end">
          {value}px
        </text>
        <text x="207" y="348" textAnchor="middle">
          120px
        </text>
      </g>
    </svg>
  );
}
function Checklist({ value }) {
  return (
    <div className="rounds">
      {[1, 4].map((count, i) => (
        <div className="round-line" key={i}>
          <span>第{i ? "二" : "一"}轮</span>
          {Array.from({ length: count }, (_, j) => (
            <b key={j} data-marked={!i || j < value}>
              {!i || j < value ? "✓" : ""}
            </b>
          ))}
        </div>
      ))}
    </div>
  );
}
function Pair({ value }) {
  return (
    <div className="rounds">
      <div className="round-line">
        <span>固定猜法</span>
        <b>A</b>
        <b>B</b>
      </div>
      <div className="round-line">
        <span>答案顺序</span>
        <b data-changed={value > 0}>{value ? "B" : "A"}</b>
        <b data-changed={value > 0}>{value ? "A" : "B"}</b>
      </div>
      <small>{value ? "其中一对已交换的题" : "其中一对未交换的题"}</small>
    </div>
  );
}
function Bars({ left, right, max, reference, value, offset, divisor }) {
  const calculated = (value + offset) / divisor;
  const [name, printed] = left.split(" · ");
  return (
    <div className="measurements">
      {[
        [name, printed ?? reference, reference],
        [
          right,
          divisor === 1 ? calculated + " 票" : calculated.toFixed(4),
          calculated,
        ],
      ].map(([label, display, n]) => (
        <div key={label}>
          <span>
            {label}
            <b>{display}</b>
          </span>
          <div className="measure-track">
            <div style={{ width: (n / max) * 100 + "%" }}></div>
          </div>
        </div>
      ))}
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
  const id = useContext(ControlId);
  const [value, setValue] = useBoundProp(props.value, bindings.value);
  const format = (n) => (props.scale === 10 ? (n / 10).toFixed(1) : String(n));
  useEffect(() => {
    const raw = new URL(location.href).searchParams.get("v");
    if (raw !== null && id === "control")
      setValue(readValue({ max: props.max, start: value }, raw));
  }, []);
  return (
    <div className="experiment-control">
      <label htmlFor={id}>
        {props.label}{" "}
        <strong
          id={id === "control" ? "value" : id + "-value"}
          aria-hidden="true"
        >
          {format(value)}
        </strong>
      </label>
      <input
        id={id}
        type="range"
        min="0"
        max={props.max}
        step="1"
        value={value}
        aria-describedby={id + "-note"}
        aria-valuetext={format(value)}
        onChange={(e) => setValue(e.target.valueAsNumber)}
      />
      <div className="experiment-presets" role="group" aria-label="常用取值">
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
      <small data-note="" id={id + "-note"}>
        {props.note}
      </small>
    </div>
  );
}
function Compare({ props }) {
  const id = useContext(ControlId);
  return (
    <output htmlFor={id} aria-atomic="true">
      {formulas[props.formula](props.value).map((line, i) =>
        i === 2 ? (
          <small key={i}>{line}</small>
        ) : (
          <b
            key={i}
            className={
              props.formula === "position" && i === 1 && props.value >= 160
                ? "diverged"
                : ""
            }
          >
            {line}
          </b>
        ),
      )}
    </output>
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
    Compare,
  },
});
export default function Experiment({ spec, controlId = "control" }) {
  return (
    <ControlId.Provider value={controlId}>
      <JSONUIProvider registry={registry} initialState={spec.state}>
        <Renderer spec={spec} registry={registry} />
      </JSONUIProvider>
    </ControlId.Provider>
  );
}
