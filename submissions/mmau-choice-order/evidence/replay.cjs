// Usage: node replay.cjs mmau-test-mini.json mmau_manifest.jsonl baseline_mmau_test_No_REAS.jsonl
// Supply the exact revisions linked in README.md. Only the nine rows of interest are scored.
const fs = require("node:fs")
const read = path => fs.readFileSync(path, "utf8")
const index = path => new Map(read(path).trim().split(/\r?\n/).map(line => {
  const row = JSON.parse(line)
  return [row.id, row]
}))

// The checked strings are ASCII, so \w here matches Python's word tokens.
const words = s => new Set(s.toLowerCase().match(/\w+/g) || [])
function match(answer, prediction, choices) {
  const a = words(answer), p = words(prediction)
  if (!p.size || [...a].some(w => !p.has(w))) return false
  return !choices.some(c => [...words(c)].some(w => !a.has(w) && p.has(w)))
}

const [dataPath, manifestPath, resultPath] = process.argv.slice(2)
const data = JSON.parse(read(dataPath))
const manifest = index(manifestPath), results = index(resultPath)
const flagged = [55, 218, 224, 230, 917, 938, 942, 946, 947]
let archived = 0, bare = 0, tagged = 0
for (const n of flagged) {
  const row = data[n - 1], m = manifest.get(row.id), out = results.get(row.id)
  const labels = row.choices.map((x, j) => "(" + String.fromCharCode(65 + j) + ") " + x)
  const p = out.raw_model_outputs[0]
  if (row.question !== m.question || labels.join(" ") !== m.choices ||
      m.answer !== "(" + m.true_letter + ") " + row.answer ||
      m.answer !== out.true_answer || m.true_letter !== out.true_letter ||
      out.raw_model_outputs.length !== 1 || !labels.includes(p) ||
      /[^\x00-\x7F]/.test(labels.join(" ")) || out.accuracy !== Number(p === m.answer)) {
    throw Error("Source mismatch at row " + n)
  }
  const b = Number(match(row.answer, p, row.choices))
  const t = Number(match(m.answer, p, labels))
  console.log(n, row.id, out.accuracy, b, t)
  archived += out.accuracy
  bare += b
  tagged += t
}
console.log({ archived, bare, tagged })
