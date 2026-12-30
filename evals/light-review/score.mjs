// 轻量审查离线评测：只核对结构、decision 标签与证据定位，不验证摘要的事实或推理。
// 用法：node evals/light-review/score.mjs --predictions <文件> [--json]
//       node evals/light-review/score.mjs --baselines
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

export const DECISIONS = ["finding", "no_issue", "insufficient"];
const HERE = dirname(fileURLToPath(import.meta.url));

const isObject = (x) => x !== null && typeof x === "object" && !Array.isArray(x);
const uniq = (xs) => [...new Set(xs)];

function fail(message) {
  throw new Error(message);
}

// 评测集本身的自检：标签、证据引用和成对定义必须自洽，否则分数没有意义。
export function validateSuite(casesDoc, answersDoc) {
  if (!isObject(casesDoc)) fail("cases 文件必须是对象");
  if (!isObject(answersDoc)) fail("answers 文件必须是对象");
  if (casesDoc.suite !== answersDoc.suite) fail("cases 与 answers 的 suite 名称不一致");
  if (!Array.isArray(casesDoc.cases) || !casesDoc.cases.length)
    fail("cases 不能为空");
  const cases = new Map();
  for (const c of casesDoc.cases) {
    if (!isObject(c) || typeof c.id !== "string" || !c.id)
      fail("case 缺少 id");
    if (cases.has(c.id)) fail("重复 case id " + c.id);
    if (typeof c.question !== "string" || !c.question.trim())
      fail(c.id + " 缺少 question");
    if (!Array.isArray(c.sources) || !c.sources.length)
      fail(c.id + " 缺少 sources");
    const sourceIds = new Set();
    for (const s of c.sources) {
      if (!isObject(s) || typeof s.id !== "string" || !s.id)
        fail(c.id + " 的 source 缺少 id");
      if (sourceIds.has(s.id)) fail(c.id + " 重复 source id " + s.id);
      if (typeof s.text !== "string" || !s.text.trim())
        fail(c.id + " 的 source " + s.id + " 缺少 text");
      sourceIds.add(s.id);
    }
    cases.set(c.id, { ...c, sourceIds });
  }
  if (!Array.isArray(answersDoc.answers)) fail("answers 必须是数组");
  const answers = new Map();
  for (const a of answersDoc.answers) {
    if (!isObject(a) || typeof a.id !== "string" || !a.id)
      fail("answer 缺少 id");
    if (answers.has(a.id)) fail("重复 answer id " + a.id);
    const c = cases.get(a.id);
    if (!c) fail("answer 指向不存在的 case " + a.id);
    if (!DECISIONS.includes(a.decision))
      fail(a.id + " 的 decision 无效：" + a.decision);
    for (const field of ["requiredEvidence", "allowedEvidence"]) {
      if (!Array.isArray(a[field]) || !a[field].length)
        fail(a.id + " 缺少 " + field);
      if (a[field].some((id) => typeof id !== "string" || !c.sourceIds.has(id)))
        fail(a.id + " 的 " + field + " 引用了不存在的 source");
      if (uniq(a[field]).length !== a[field].length)
        fail(a.id + " 的 " + field + " 有重复 id");
    }
    const allowed = new Set(a.allowedEvidence);
    if (a.requiredEvidence.some((id) => !allowed.has(id)))
      fail(a.id + " 的 requiredEvidence 不在 allowedEvidence 内");
    if (a.allowedEvidence.length === c.sourceIds.size)
      fail(a.id + " 的 allowedEvidence 覆盖了全部 source，全引用会得分");
    answers.set(a.id, a);
  }
  for (const id of cases.keys())
    if (!answers.has(id)) fail("case 缺少 answer：" + id);
  const pairs = [];
  if (answersDoc.pairs !== undefined) {
    if (!Array.isArray(answersDoc.pairs)) fail("pairs 必须是数组");
    const used = new Set();
    for (const p of answersDoc.pairs) {
      if (!isObject(p) || typeof p.id !== "string" || !p.id)
        fail("pair 缺少 id");
      if (pairs.some((x) => x.id === p.id)) fail("重复 pair id " + p.id);
      if (!Array.isArray(p.cases) || p.cases.length !== 2)
        fail(p.id + " 必须恰好包含两个 case");
      for (const id of p.cases) {
        if (!cases.has(id)) fail(p.id + " 指向不存在的 case " + id);
        if (used.has(id)) fail("case 出现在多个 pair 中：" + id);
        used.add(id);
      }
      if (p.cases[0] === p.cases[1]) fail(p.id + " 的两个 case 相同");
      pairs.push({ ...p, cases: [...p.cases] });
    }
  }
  return { cases, answers, pairs };
}

// 预测可以是数组、{predictions: [...]}、{answers: [...]}，或 JSONL 文本。
export function parsePredictions(input) {
  if (typeof input === "string") {
    const text = input.trim();
    if (!text) return [];
    let parsed;
    try {
      parsed = JSON.parse(text);
    } catch {
      return text
        .split(/\r?\n/)
        .filter((line) => line.trim())
        .map((line, i) => {
          try {
            return JSON.parse(line);
          } catch {
            fail("第 " + (i + 1) + " 行不是合法 JSON");
          }
        });
    }
    return normalizePredictions(parsed);
  }
  return normalizePredictions(input);
}

function normalizePredictions(input) {
  if (Array.isArray(input)) return input;
  if (isObject(input)) {
    if (Array.isArray(input.predictions)) return input.predictions;
    if (Array.isArray(input.answers)) return input.answers;
    if (typeof input.id === "string") return [input];
  }
  fail("预测必须是数组、{predictions: [...]} 或 JSONL");
}

function evaluateCase(caseDef, gold, prediction) {
  const errors = [];
  if (prediction === undefined) {
    return {
      id: caseDef.id,
      gold: gold.decision,
      predicted: null,
      valid: false,
      decisionCorrect: false,
      evidencePass: false,
      jointPass: false,
      evidence: {
        cited: 0,
        requiredHit: 0,
        requiredTotal: gold.requiredEvidence.length,
        allowedCited: 0,
      },
      errors: ["missing prediction"],
    };
  }
  if (!isObject(prediction)) {
    return {
      id: caseDef.id,
      gold: gold.decision,
      predicted: null,
      valid: false,
      decisionCorrect: false,
      evidencePass: false,
      jointPass: false,
      evidence: {
        cited: 0,
        requiredHit: 0,
        requiredTotal: gold.requiredEvidence.length,
        allowedCited: 0,
      },
      errors: ["prediction 不是对象"],
    };
  }
  if (!DECISIONS.includes(prediction.decision))
    errors.push("decision 无效：" + prediction.decision);
  if (!Array.isArray(prediction.evidence)) {
    errors.push("evidence 必须是数组");
  } else {
    if (prediction.evidence.some((x) => typeof x !== "string"))
      errors.push("evidence 必须全部是字符串");
    const unknown = prediction.evidence.filter(
      (x) => typeof x === "string" && !caseDef.sourceIds.has(x),
    );
    if (unknown.length)
      errors.push("evidence 引用了不存在的 source：" + uniq(unknown).join(","));
    if (uniq(prediction.evidence).length !== prediction.evidence.length)
      errors.push("evidence 有重复 id");
  }
  if (typeof prediction.summary !== "string" || !prediction.summary.trim())
    errors.push("summary 缺失或为空");
  const valid = errors.length === 0;
  const evidence = valid ? prediction.evidence : [];
  const required = new Set(gold.requiredEvidence);
  const allowed = new Set(gold.allowedEvidence);
  const hit = evidence.filter((id) => required.has(id));
  const allowedCited = evidence.filter((id) => allowed.has(id));
  const evidencePass =
    valid &&
    hit.length === required.size &&
    allowedCited.length === evidence.length;
  const decisionCorrect = valid && prediction.decision === gold.decision;
  return {
    id: caseDef.id,
    gold: gold.decision,
    predicted: valid ? prediction.decision : null,
    valid,
    decisionCorrect,
    evidencePass,
    jointPass: valid && decisionCorrect && evidencePass,
    evidence: {
      cited: evidence.length,
      requiredHit: hit.length,
      requiredTotal: required.size,
      allowedCited: allowedCited.length,
    },
    errors,
  };
}

function summarize(rows, pairs) {
  const total = rows.length;
  const valid = rows.filter((r) => r.valid).length;
  const decisionCorrect = rows.filter((r) => r.decisionCorrect).length;
  const jointPass = rows.filter((r) => r.jointPass).length;
  const requiredTotal = rows.reduce(
    (n, r) => n + (r.evidence?.requiredTotal ?? 0),
    0,
  );
  const requiredHit = rows.reduce(
    (n, r) => n + (r.valid ? (r.evidence?.requiredHit ?? 0) : 0),
    0,
  );
  const cited = rows.reduce(
    (n, r) => n + (r.valid ? (r.evidence?.cited ?? 0) : 0),
    0,
  );
  const allowedCited = rows.reduce(
    (n, r) => n + (r.valid ? (r.evidence?.allowedCited ?? 0) : 0),
    0,
  );
  const goldInsufficient = rows.filter((r) => r.gold === "insufficient");
  const falseAbstain = rows.filter(
    (r) => r.valid && r.gold !== "insufficient" && r.predicted === "insufficient",
  ).length;
  const prematureDecision = rows.filter(
    (r) => r.valid && r.gold === "insufficient" && r.predicted !== "insufficient",
  ).length;
  const pairResults = pairs.map((p) => {
    const members = p.cases.map((id) => rows.find((r) => r.id === id));
    return {
      id: p.id,
      cases: p.cases,
      passed: members.every((r) => r.jointPass),
      members: members.map((r) => ({
        id: r.id,
        jointPass: r.jointPass,
      })),
    };
  });
  return {
    denominator: { cases: total, pairs: pairs.length },
    case: {
      valid,
      decisionCorrect,
      jointPass,
      jointPassRate: total ? jointPass / total : 0,
    },
    evidence: {
      requiredHit,
      requiredTotal,
      recall: requiredTotal ? requiredHit / requiredTotal : 0,
      allowedCited,
      cited,
      precision: cited ? allowedCited / cited : 0,
    },
    abstention: {
      goldInsufficient: goldInsufficient.length,
      correctAbstain: goldInsufficient.filter(
        (r) => r.valid && r.predicted === "insufficient",
      ).length,
      falseAbstain,
      prematureDecision,
    },
    pairs: {
      total: pairResults.length,
      passed: pairResults.filter((p) => p.passed).length,
      results: pairResults,
    },
  };
}

export function scoreSuite(casesDoc, answersDoc, predictions) {
  const { cases, answers, pairs } = validateSuite(casesDoc, answersDoc);
  const list = parsePredictions(predictions);
  const byId = new Map();
  const duplicates = new Set();
  let malformed = 0;
  for (const p of list) {
    if (!isObject(p) || typeof p.id !== "string" || !p.id) {
      malformed++;
      continue;
    }
    if (byId.has(p.id)) duplicates.add(p.id);
    else byId.set(p.id, p);
  }
  const known = new Set(cases.keys());
  const extra = [...byId.keys()].filter((id) => !known.has(id));
  const rows = [...cases.values()].map((c) => {
    const row = evaluateCase(c, answers.get(c.id), byId.get(c.id));
    if (duplicates.has(c.id)) {
      row.valid = false;
      row.decisionCorrect = false;
      row.evidencePass = false;
      row.jointPass = false;
      row.errors = [...row.errors, "duplicate prediction id"];
    }
    return row;
  });
  return {
    suite: casesDoc.suite,
    ...summarize(rows, pairs),
    malformedPredictions: malformed,
    extraPredictions: extra,
    duplicatePredictions: [...duplicates],
    perCase: rows,
  };
}

// 退化基线：用来证明常量决策、全引用、空证据和缺失预测都拿不到高分。
export function baselinePredictions(casesDoc, answersDoc, name) {
  const { cases, answers } = validateSuite(casesDoc, answersDoc);
  const rows = [];
  for (const c of cases.values()) {
    const a = answers.get(c.id);
    if (name === "all-finding" || name === "all-no_issue" || name === "all-insufficient") {
      const decision = name.slice(4);
      rows.push({
        id: c.id,
        decision,
        evidence: [...a.requiredEvidence],
        summary: "基线",
      });
    } else if (name === "all-cite-all") {
      rows.push({
        id: c.id,
        decision: a.decision,
        evidence: c.sources.map((s) => s.id),
        summary: "基线",
      });
    } else if (name === "empty-evidence") {
      rows.push({
        id: c.id,
        decision: a.decision,
        evidence: [],
        summary: "基线",
      });
    } else if (name === "position-cycle") {
      // 只依赖位置：标签按 DECISIONS 轮转，证据固定取“除最后一个 source 外的全部 id”。
      // 用来锁住“不读材料正文也能靠顺序通过”的回归边界。
      const i = rows.length;
      rows.push({
        id: c.id,
        decision: DECISIONS[i % DECISIONS.length],
        evidence: c.sources.slice(0, -1).map((s) => s.id),
        summary: "基线",
      });
    } else if (name === "oracle-required") {
      rows.push({
        id: c.id,
        decision: a.decision,
        evidence: [...a.requiredEvidence],
        summary: "基线",
      });
    } else if (name === "oracle-allowed") {
      rows.push({
        id: c.id,
        decision: a.decision,
        evidence: [...a.allowedEvidence],
        summary: "基线",
      });
    } else {
      fail("未知基线：" + name);
    }
  }
  return rows;
}

export const BASELINES = [
  "all-finding",
  "all-no_issue",
  "all-insufficient",
  "all-cite-all",
  "empty-evidence",
  "position-cycle",
  "oracle-required",
  "oracle-allowed",
];

export function loadSuite(dir = HERE) {
  const read = (name) => JSON.parse(readFileSync(resolve(dir, name), "utf8"));
  return { cases: read("cases.json"), answers: read("answers.json") };
}

function pct(n, d) {
  return d ? ((n / d) * 100).toFixed(1) + "%" : "n/a";
}

export function formatReport(report) {
  const lines = [];
  const d = report.denominator;
  lines.push("suite: " + report.suite);
  lines.push(
    "case 分母 " +
      d.cases +
      " | pair 分母 " +
      d.pairs +
      "（pair 通过 = 两个 case 都 joint pass）",
  );
  lines.push(
    "case: valid " +
      report.case.valid +
      "/" +
      d.cases +
      " | decision 正确 " +
      report.case.decisionCorrect +
      "/" +
      d.cases +
      " | joint pass " +
      report.case.jointPass +
      "/" +
      d.cases +
      " (" +
      pct(report.case.jointPass, d.cases) +
      ")",
  );
  lines.push(
    "evidence: required 命中 " +
      report.evidence.requiredHit +
      "/" +
      report.evidence.requiredTotal +
      " (recall " +
      pct(report.evidence.requiredHit, report.evidence.requiredTotal) +
      ") | allowed 精度 " +
      report.evidence.allowedCited +
      "/" +
      report.evidence.cited +
      " (" +
      pct(report.evidence.allowedCited, report.evidence.cited) +
      ")",
  );
  lines.push(
    "abstention: gold insufficient " +
      report.abstention.goldInsufficient +
      " | 正确暂缓 " +
      report.abstention.correctAbstain +
      " | 应回答却暂缓 " +
      report.abstention.falseAbstain +
      " | 应暂缓却下结论 " +
      report.abstention.prematureDecision,
  );
  if (d.pairs) {
    lines.push("pairs: " + report.pairs.passed + "/" + report.pairs.total);
    for (const p of report.pairs.results)
      lines.push(
        "  " +
          (p.passed ? "PASS" : "FAIL") +
          " " +
          p.id +
          " [" +
          p.cases.join(", ") +
          "]",
      );
  }
  if (report.malformedPredictions)
    lines.push("格式无效的预测条数: " + report.malformedPredictions);
  if (report.extraPredictions.length)
    lines.push("多余预测 id: " + report.extraPredictions.join(", "));
  if (report.duplicatePredictions.length)
    lines.push("重复预测 id: " + report.duplicatePredictions.join(", "));
  lines.push("per case:");
  for (const r of report.perCase) {
    const mark = (ok) => (ok ? "✓" : "✗");
    lines.push(
      "  " +
        r.id +
        " gold=" +
        r.gold +
        " pred=" +
        (r.predicted ?? "-") +
        " decision=" +
        mark(r.decisionCorrect) +
        " evidence=" +
        mark(r.evidencePass) +
        " joint=" +
        mark(r.jointPass) +
        (r.errors.length ? " | " + r.errors.join("; ") : ""),
    );
  }
  return lines.join("\n");
}

export function formatBaselines(casesDoc, answersDoc) {
  const lines = ["退化基线（case 分母 " + casesDoc.cases.length + "）:"];
  for (const name of BASELINES) {
    const report = scoreSuite(
      casesDoc,
      answersDoc,
      baselinePredictions(casesDoc, answersDoc, name),
    );
    lines.push(
      "  " +
        name.padEnd(16) +
        " joint " +
        report.case.jointPass +
        "/" +
        report.denominator.cases +
        " | pair " +
        report.pairs.passed +
        "/" +
        report.denominator.pairs +
        " | decision " +
        report.case.decisionCorrect +
        "/" +
        report.denominator.cases +
        " | 应回答却暂缓 " +
        report.abstention.falseAbstain +
        " | 应暂缓却下结论 " +
        report.abstention.prematureDecision,
    );
  }
  return lines.join("\n");
}

function parseArgs(argv) {
  const args = { json: false, baselines: false, predictions: null, suite: HERE };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--json") args.json = true;
    else if (a === "--baselines") args.baselines = true;
    else if (a === "--predictions") {
      if (!argv[i + 1]) fail("--predictions 需要一个文件路径");
      args.predictions = argv[++i];
    } else if (a === "--suite") {
      if (!argv[i + 1]) fail("--suite 需要一个目录路径");
      args.suite = resolve(argv[++i]);
    }
    else fail("未知参数：" + a);
  }
  return args;
}

function main(argv) {
  const args = parseArgs(argv);
  const { cases, answers } = loadSuite(args.suite);
  if (args.baselines || !args.predictions) {
    if (args.json) {
      const out = {};
      for (const name of BASELINES)
        out[name] = scoreSuite(
          cases,
          answers,
          baselinePredictions(cases, answers, name),
        );
      console.log(JSON.stringify(out, null, 2));
    } else {
      console.log(formatBaselines(cases, answers));
      if (!args.predictions)
        console.log("\n用法：--predictions <文件> 评分；--baselines 只跑基线。");
    }
    return;
  }
  const report = scoreSuite(
    cases,
    answers,
    readFileSync(resolve(args.predictions), "utf8"),
  );
  if (args.json) console.log(JSON.stringify(report, null, 2));
  else {
    console.log(formatReport(report));
    console.log("\n" + formatBaselines(cases, answers));
  }
}

if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(resolve(process.argv[1])).href
) {
  try {
    main(process.argv.slice(2));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
