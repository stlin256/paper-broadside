import test from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import cards from "../data/genui.json" with { type: "json" };
import { visualAssets } from "../src/checkMotion.mjs";
import { readValue } from "../src/demo.mjs";
import { trials } from "../src/revisions.mjs";
import { queryFor, identifiers, matches, evidenceTarget } from "../src/find.mjs";
import { lessons, outcome, explanation } from "../src/labStories.mjs";

const record = {
  id: "PIR-2026-000137",
  paperUrl: "https://arxiv.org/abs/2604.05014v2",
  evidence: [{ id: "EVID-000164" }],
};
test("paper identifiers and evidence anchors use whole keys", () => {
  const ids = identifiers(record);
  for (const q of ["https://arxiv.org/pdf/2604.05014v1.pdf", "arXiv:2604.05014", "10.48550/arXiv.2604.05014", record.id, "evid-000164"])
    assert(matches(queryFor(q), ids, ""));
  assert(!matches(queryFor("EVID-00016"), ids, ""));
  assert.equal(evidenceTarget(queryFor(record.id + "/#reader-EVID-000164"), ids), "EVID-000164");
  const doi = identifiers({...record, doi: "10.1234/aB"});
  assert(matches(queryFor("https://doi.org/10.1234/AB"), doi, ""));
});
test("paper URLs respect case and ignore tracking parameters", () => {
  const paperUrl = "https://openreview.net/forum?id=AbC";
  const ids = identifiers({...record, paperUrl});
  assert(matches(queryFor(paperUrl + "&utm_source=test"), ids, ""));
  assert(!matches(queryFor(paperUrl.toLowerCase()), ids, paperUrl.toLowerCase()));
});
test("each interactive choice includes results and a calculation", () => {
  assert.equal(lessons.length, 6);
  for (const lesson of lessons) for (const [n] of lesson.choices) {
    assert(outcome(lesson.id,n).every(([label,value]) => label && value));
    assert(explanation(lesson.id,n));
  }
  assert.equal(outcome("starvla",1)[1][1],"32.1%");
  assert.equal(outcome("position",159)[1][1],"在左边");
  assert.equal(outcome("position",160)[1][1],"不算在左边");
});

test("home questions have their drawings and round-trip every preset to the case slider", () => {
  const assets = new Set(["pencil", ...trials.map(([image]) => image)]);
  for (const { id, initial, choices } of lessons) {
    assert(choices.some(([n]) => n === (initial ?? choices[0][0])), id);
    if (id !== "order") {
      assets.add(id + "-cover");
      for (const image of visualAssets[id]) assets.add(image);
    }
    if (id === "starvla") continue;
    const { spec } = cards[id];
    const { max } = spec.elements.control.props;
    for (const [n] of choices)
      assert.equal(readValue({ max, start: -1 }, String(n)), n, id);
  }
  for (const image of assets)
    assert(existsSync(new URL("../public/checks/" + image + ".webp", import.meta.url)), image);
});
