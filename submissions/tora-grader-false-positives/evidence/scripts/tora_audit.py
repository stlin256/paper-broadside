"""Audit which rule inside the original ToRA grader (eval/grader.py math_equal) makes each
released prediction count as correct, and re-score under stricter variants.

Usage: python -I tora_audit.py <code_src_dir> <data_name> <outputs.jsonl> <out_dir> <tag>

The original math_equal() is called unmodified for every sample and every variant; the rule
attribution mirrors math_equal's control flow and is cross-checked against it (any mismatch
abortswith an assertion).
"""
import hashlib
import json
import os
import sys
from math import isclose

CODE_DIR, DATA_NAME, IN_PATH, OUT_DIR, TAG = sys.argv[1:6]
sys.path.insert(0, CODE_DIR)

from eval.grader import math_equal, is_digit, symbolic_equal  # noqa: E402
from utils.parser import parse_ground_truth, strip_string  # noqa: E402


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def classify(prediction, reference, include_percentage=True, is_close=True):
    """Mirror math_equal's branches; return (is_correct, rule, detail)."""
    try:
        if is_digit(prediction) and is_digit(reference):
            p = float(str(prediction).replace(",", ""))
            r = float(str(reference).replace(",", ""))
            gt_result = ([r / 100, r, r * 100] if include_percentage else [r])
            for name, item in zip(["num_ref_div100", "num_ref", "num_ref_mul100"][-len(gt_result):], gt_result):
                try:
                    if is_close:
                        if isclose(item, p, rel_tol=1e-4):
                            return True, name + ("_exact" if item == p else "_close"), {"pred_num": p, "ref_num": r}
                    elif item == p:
                        return True, name + "_exact", {"pred_num": p, "ref_num": r}
                except Exception:
                    continue
            return False, "num_mismatch", {"pred_num": p, "ref_num": r}
    except Exception:
        pass
    if not prediction and prediction not in [0, False]:
        return False, "empty_pred", {}
    reference = str(reference).strip()
    prediction = str(prediction).strip()
    pred_str, ref_str = prediction, reference
    if (prediction.startswith("[") and prediction.endswith("]") and not reference.startswith("(")) or \
       (prediction.startswith("(") and prediction.endswith(")") and not reference.startswith("[")):
        pred_str = pred_str.strip("[]()")
        ref_str = ref_str.strip("[]()")
    for s in ["{", "}", "(", ")"]:
        ref_str = ref_str.replace(s, "")
        pred_str = pred_str.replace(s, "")
    if pred_str == ref_str:
        return True, "str_equal", {}
    if (prediction.startswith("[") and prediction.endswith("]")) and (reference.startswith("[") and reference.endswith("]")) or \
       (prediction.startswith("(") and prediction.endswith(")")) and (reference.startswith("(") and reference.endswith(")")):
        pred_parts = prediction[1:-1].split(",")
        ref_parts = reference[1:-1].split(",")
        if len(pred_parts) == len(ref_parts):
            if all([math_equal(pred_parts[i], ref_parts[i], include_percentage, is_close) for i in range(len(pred_parts))]):
                return True, "list_elementwise", {}
    # symbolic: the original symbolic_equal tries simplify(a-b)==0 then isclose(N(a),N(b),1e-3)
    from sympy import simplify, N
    from sympy.parsing.sympy_parser import parse_expr
    from sympy.parsing.latex import parse_latex

    def _parse(s):
        for f in [parse_latex, parse_expr]:
            try:
                return f(s)
            except Exception:
                pass
        return s
    a, b = _parse(prediction), _parse(reference)
    try:
        if simplify(a - b) == 0:
            return True, "sym_simplify", {}
    except Exception:
        pass
    try:
        if isclose(N(a), N(b), rel_tol=1e-3):
            return True, "sym_close_1e-3", {"N_a": str(N(a)), "N_b": str(N(b))}
    except Exception:
        pass
    try:
        if symbolic_equal(prediction, reference):
            return True, "sym_other", {}
    except Exception:
        pass
    return False, "incorrect", {}


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    rows = []
    with open(IN_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    # same de-dup / sort as evaluate.py
    rows = sorted({r["idx"]: r for r in rows}.values(), key=lambda x: x["idx"])
    for r in rows:
        r["gt_parsed"] = parse_ground_truth(r, DATA_NAME)[1]

    records = []
    mismatch = 0
    for r in rows:
        pred = r["pred"][-1]
        gt = r["gt_parsed"]
        v0 = bool(math_equal(pred, gt))  # the original call used by evaluate.py
        ok, rule, detail = classify(pred, gt)
        if ok != v0:
            mismatch += 1
        v1 = bool(math_equal(pred, gt, include_percentage=False))
        v2 = bool(math_equal(pred, gt, include_percentage=False, is_close=False))
        v3 = bool(math_equal(pred, gt, include_percentage=True, is_close=False))
        records.append({
            "idx": r["idx"], "type": r.get("type"), "level": r.get("level"),
            "pred": pred, "gt": gt, "question": r.get("question"),
            "v0_original": v0, "rule": rule, "detail": detail,
            "v1_no_percentage": v1, "v2_no_percentage_exact": v2, "v3_exact_only": v3,
        })
    assert mismatch == 0, f"mirror disagrees with original math_equal on {mismatch} samples"

    n = len(records)
    def pct(k):
        return round(100.0 * sum(1 for x in records if x[k]) / n, 1)
    summary = {
        "input": os.path.basename(IN_PATH), "input_sha256": sha256(IN_PATH), "n": n,
        "mirror_vs_original_mismatches": mismatch,
        "overall": {
            "v0_original": pct("v0_original"), "v1_no_percentage": pct("v1_no_percentage"),
            "v2_no_percentage_exact": pct("v2_no_percentage_exact"), "v3_exact_only": pct("v3_exact_only"),
        },
        "counts_correct": {
            "v0_original": sum(1 for x in records if x["v0_original"]),
            "v1_no_percentage": sum(1 for x in records if x["v1_no_percentage"]),
            "v2_no_percentage_exact": sum(1 for x in records if x["v2_no_percentage_exact"]),
            "v3_exact_only": sum(1 for x in records if x["v3_exact_only"]),
        },
        "rule_counts": {}, "per_type_v0": {}, "per_type_v1": {}, "per_type_v2": {},
    }
    for x in records:
        summary["rule_counts"][x["rule"]] = summary["rule_counts"].get(x["rule"], 0) + 1
    for t in sorted({x["type"] for x in records}):
        sub = [x for x in records if x["type"] == t]
        summary["per_type_v0"][t] = round(100.0 * sum(x["v0_original"] for x in sub) / len(sub), 1)
        summary["per_type_v1"][t] = round(100.0 * sum(x["v1_no_percentage"] for x in sub) / len(sub), 1)
        summary["per_type_v2"][t] = round(100.0 * sum(x["v2_no_percentage_exact"] for x in sub) / len(sub), 1)
    flips = [x for x in records if x["v0_original"] and not x["v1_no_percentage"]]
    flips_exact = [x for x in records if x["v1_no_percentage"] and not x["v2_no_percentage_exact"]]
    sym = [x for x in records if x["v0_original"] and x["rule"].startswith("sym_")]
    with open(os.path.join(OUT_DIR, f"audit_{TAG}_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT_DIR, f"audit_{TAG}_records.jsonl"), "w", encoding="utf-8") as f:
        for x in records:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    with open(os.path.join(OUT_DIR, f"audit_{TAG}_flips.json"), "w", encoding="utf-8") as f:
        json.dump({"percentage_rule_only": flips, "rel_tol_only": flips_exact, "symbolic_correct": sym}, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print("percentage-rule-only flips:", len(flips), "| rel_tol-only flips:", len(flips_exact), "| symbolic-rule correct:", len(sym))


if __name__ == "__main__":
    main()
