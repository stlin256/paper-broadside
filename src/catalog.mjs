import { defineCatalog } from "@json-render/core";
import { schema } from "@json-render/react/schema";
import { z } from "zod";
import { formulas } from "./demo.mjs";

const value = z.int().min(0).max(1000);
const label = z.string().trim().min(1).max(150);
const input = { value };
const components = {
  Experiment: {
    props: z.strictObject({}),
    slots: ["default"],
    description: "一个实验，依次放图示、控件和结果。",
  },
  Range: {
    props: z.strictObject({
      value,
      label,
      note: label,
      max: value.positive(),
      presets: z.array(value).min(2).max(6),
      scale: z.union([z.literal(1), z.literal(10)]),
    }),
    description: "用整数滑杆和预设按钮改变 /value。",
  },
  Distance: {
    props: z.strictObject(input),
    description: "横向相距 120，纵向距离随输入改变。",
  },
  Checklist: {
    props: z.strictObject(input),
    description: "两轮任务，第一轮完成一项，第二轮最多四项。",
  },
  Pair: {
    props: z.strictObject(input),
    description: "展示交换前后的答案次序。",
  },
  Bars: {
    props: z.strictObject({
      ...input,
      left: label,
      right: label,
      max: z.number().positive(),
      reference: z.number().nonnegative(),
      offset: z.number(),
      divisor: z.number().positive(),
    }),
    description: "对照固定值与 (输入 + offset) / divisor。",
  },
  Compare: {
    props: z.strictObject({ ...input, formula: z.enum(Object.keys(formulas)) }),
    description: "执行已审核的复算函数并解释差别。",
  },
};
export const catalog = defineCatalog(schema, { components, actions: {} });

// Narrow the general json-render spec to the exact capabilities allowed in submissions.
const read = z.strictObject({ $state: z.literal("/value") });
const write = z.strictObject({ $bindState: z.literal("/value") });
function leaf(type, binding = read) {
  return z.strictObject({
    type: z.literal(type),
    props: components[type].props.extend({ value: binding }),
    children: z.tuple([]),
  });
}
const shape = z.strictObject({
  version: z.literal(1),
  evidence: z.string().regex(/^EVID-\d+$/),
  spec: z.strictObject({
    root: z.literal("lab"),
    state: z.strictObject({ value }),
    elements: z.strictObject({
      lab: z.strictObject({
        type: z.literal("Experiment"),
        props: components.Experiment.props,
        children: z.tuple([
          z.literal("figure"),
          z.literal("control"),
          z.literal("result"),
        ]),
      }),
      figure: z.discriminatedUnion(
        "type",
        ["Distance", "Checklist", "Pair", "Bars"].map((type) => leaf(type)),
      ),
      control: leaf("Range", write),
      result: leaf("Compare"),
    }),
  }),
});
const constraints = {
  position: ["Distance", 200, 1],
  average: ["Checklist", 4, 1],
  order: ["Pair", 150, 1],
  mean: ["Bars", 1000, 10, 34, 2358, 80, 50],
  vote: ["Bars", 10, 1, 6, 0, 1, 10],
};
export function validateCard(input, evidence) {
  const card = shape.parse(input);
  if (!evidence.some((e) => e.id === card.evidence))
    throw Error("演示证据不属于本案");
  const { spec } = card;
  const { figure, control, result } = spec.elements;
  const { max, scale, presets } = control.props;
  const actual = [figure.type, max, scale];
  if (figure.type === "Bars") {
    const { reference, offset, divisor, max } = figure.props;
    actual.push(reference, offset, divisor, max);
  }
  if (
    JSON.stringify(actual) !== JSON.stringify(constraints[result.props.formula])
  )
    throw Error("图示或量程与公式不匹配");
  if (
    new Set(presets).size !== presets.length ||
    [spec.state.value, ...presets].some((n) => n > max)
  )
    throw Error("预设重复或数值越界");
  const check = catalog.validate(spec);
  if (!check.success) throw check.error;
  return card;
}
