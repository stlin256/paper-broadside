"""Build the final false-positive tally for the ToRA grader from the audit outputs.

Inputs (per tag): audit_<tag>_records.jsonl, audit_<tag>_flips.json, listaudit2_<tag>.json
Manual exclusions (equivalent representations, not false positives) and the one legitimate
percent-vs-fraction case are declared explicitly below so the tally is reproducible.

Usage: python -I tora_final_tally.py <audit_dir> <out_dir>
"""
import csv
import json
import os
import sys

audit_dir, out_dir = sys.argv[1:3]
os.makedirs(out_dir, exist_ok=True)

TAGS = {
    "34b_math": ("tora-code-34b-v1.0 / MATH test (5000)", 5000),
    "70b_math": ("tora-70b-v1.0 / MATH test (5000)", 5000),
    "34b_gsm8k": ("tora-code-34b-v1.0 / GSM8K test (1319)", 1319),
    "70b_gsm8k": ("tora-70b-v1.0 / GSM8K test (1319)", 1319),
}
# element sets differ as strings but every element is mathematically equivalent -> NOT false positives
EQUIVALENT_FORM = {"34b_math": {67, 2283, 2428, 2850, 4835}, "70b_math": {67, 2363, 4835}, "34b_gsm8k": set(), "70b_gsm8k": set()}
# the x100 rule doing what it was designed for (0.7 for a 70% pass rate)
LEGIT_PERCENT = {"34b_gsm8k": {806}}

summary = {}
all_rows = []
for tag, (label, n) in TAGS.items():
    recs = {x["idx"]: x for x in (json.loads(l) for l in open(os.path.join(audit_dir, f"audit_{tag}_records.jsonl"), encoding="utf-8") if l.strip())}
    flips = json.load(open(os.path.join(audit_dir, f"audit_{tag}_flips.json"), encoding="utf-8"))
    lists = json.load(open(os.path.join(audit_dir, f"listaudit2_{tag}.json"), encoding="utf-8"))
    v0 = sum(1 for x in recs.values() if x["v0_original"])
    cats = {"numeric_x100_or_div100": [], "numeric_reltol_offbyone": [], "list_missing_or_extra": [], "interval_open_closed": []}
    for x in flips["percentage_rule_only"]:
        if x["idx"] in LEGIT_PERCENT.get(tag, set()):
            continue
        cats["numeric_x100_or_div100"].append(x)
    cats["numeric_reltol_offbyone"].extend(flips["rel_tol_only"])
    for x in lists["set_mismatch"]:
        if x["idx"] not in EQUIVALENT_FORM.get(tag, set()):
            cats["list_missing_or_extra"].append(x)
    for x in lists["interval_bracket"]:
        if x["pred"] != x["gt"]:
            cats["interval_open_closed"].append(x)
    fp_total = sum(len(v) for v in cats.values())
    corrected = v0 - fp_total
    summary[tag] = {
        "file": label, "n": n, "v0_correct": v0, "v0_percent": round(100.0 * v0 / n, 1),
        "false_positives": {k: len(v) for k, v in cats.items()}, "false_positives_total": fp_total,
        "corrected_correct": corrected, "corrected_percent_exact": round(100.0 * corrected / n, 4),
        "corrected_percent_1dp": round(100.0 * corrected / n, 1),
        "duplicates_only_not_counted": [x["idx"] for x in lists["dup_only"]],
        "equivalent_forms_not_counted": sorted(EQUIVALENT_FORM[tag]),
        "legit_percent_not_counted": sorted(LEGIT_PERCENT.get(tag, set())),
        "rule_counts_v0": json.load(open(os.path.join(audit_dir, f"audit_{tag}_summary.json"), encoding="utf-8"))["rule_counts"],
    }
    for cat, items in cats.items():
        for x in items:
            q = (x.get("question") or "").replace("\n", " ").replace("\r", " ")
            all_rows.append({"file": tag, "line_in_jsonl": x["idx"] + 1, "idx": x["idx"], "category": cat,
                             "type": x.get("type") or "", "level": x.get("level") or "", "pred": x["pred"], "gt": x["gt"],
                             "question_first_160_chars": q[:160]})

with open(os.path.join(out_dir, "final_summary.json"), "w", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=1)
with open(os.path.join(out_dir, "false_positives.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
    w.writeheader()
    w.writerows(all_rows)
for tag, s in summary.items():
    print(f"{tag:11s} v0={s['v0_correct']} ({s['v0_percent']}%)  FP={s['false_positives']}  total={s['false_positives_total']}"
          f"  corrected={s['corrected_correct']} ({s['corrected_percent_exact']}% -> {s['corrected_percent_1dp']})")
print("total false positives:", len(all_rows))
