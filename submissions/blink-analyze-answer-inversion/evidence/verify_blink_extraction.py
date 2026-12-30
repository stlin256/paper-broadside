#!/usr/bin/env python3
"""Independent verification script for BLINK (ECCV 2024 / arXiv:2404.12390v4) answer extraction.

Verifies two distinct levels of observations on `zeyofu/BLINK_Benchmark`
(pinned commit `529b0ba055416dea5df79d594e7f62a910d8a308`):

  1. Assumption-free rule check (Markdown bold removal only):
     Stripping `**` before applying the exact rule-based logic of `analyze_answer`
     (`eval/test_benchmark.py#L25-L41`) changes exactly 19/150 Jigsaw val and
     21/150 Jigsaw test predictions from `(B)` to `(A)` (and 0 items on all other
     13 GPT-4o tasks), moving Jigsaw val accuracy from 83/150 (55.33%) to
     98/150 (65.33%) and 14-task val macro-average from 60.04% to 60.76%.

  2. Hypothesis-conditioned re-parsing (`image_index_priority_reparse_hypothesis`):
     Additionally counting prose-only answers where text selects "the second image"
     with parenthetical `(B)` or "the third image" with `(C)` under the explicit
     hypothesis that `(A)/(B)/(C)` index the three input images rather than option
     letters. Results under this hypothesis are clearly labeled as hypothesis-dependent
     recalculations, not proven model intent.

  3. Cross-model strict-equality check on verbose option strings:
     Directly verifies 33 validation strings (15 matching gold on prefix) under
     `eval/evaluate.py#L51` (`split = 'val'`), and counts 29 analogous strings in
     `eval/saved_outputs` / `eval/saved_test_predictions` (whose scoring impact on
     EvalAI depends on whether EvalAI uses the same strict equality rule).

Usage:
  1. Offline minimal unit-test check (no repo clone needed):
       python3 verify_blink_extraction.py

  2. Full deterministic audit against a local clone of `zeyofu/BLINK_Benchmark`:
       git clone https://github.com/zeyofu/BLINK_Benchmark.git
       git -C BLINK_Benchmark checkout --detach 529b0ba055416dea5df79d594e7f62a910d8a308
       python3 verify_blink_extraction.py \
         --blink-repo /path/to/BLINK_Benchmark \
         --output-json verification_report.json

Uses only the Python 3 standard library. Does not call external APIs or models.
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

EXPECTED_COMMIT = "529b0ba055416dea5df79d594e7f62a910d8a308"

SUBTASKS = [
    "Visual_Similarity",
    "Counting",
    "Relative_Depth",
    "Jigsaw",
    "Art_Style",
    "Functional_Correspondence",
    "Semantic_Correspondence",
    "Spatial_Relation",
    "Object_Localization",
    "Visual_Correspondence",
    "Multi-view_Reasoning",
    "Relative_Reflectance",
    "Forensic_Detection",
    "IQ_Test",
]

# Official Table 4 (arXiv:2404.12390v4, p. 24; Tables/val_results.tex)
# Format: model_dir_name -> (val_avg, [14 subtask accuracies in SUBTASKS order])
PAPER_TABLE4_VAL: Dict[str, Tuple[float, List[float]]] = {
    "MiniGPT-4-v2": (34.23, [44.44, 13.33, 50.81, 34.67, 43.59, 20.77, 28.78, 44.76, 47.54, 26.16, 48.87, 30.60, 24.24, 20.67]),
    "flamingov2": (39.18, [62.22, 30.00, 54.03, 47.33, 52.99, 24.62, 30.22, 43.36, 56.56, 25.58, 44.36, 36.57, 21.97, 18.67]),
    "instructblip_7b": (39.72, [47.41, 32.50, 51.61, 52.67, 47.01, 23.85, 30.94, 56.64, 48.36, 30.81, 55.64, 33.58, 25.00, 20.00]),
    "instructblip_13b": (42.24, [49.63, 30.83, 51.61, 52.67, 51.28, 29.23, 32.37, 65.73, 55.74, 29.65, 57.14, 38.81, 21.97, 24.67]),
    "llava-internlm2-7b": (37.71, [48.89, 55.00, 57.26, 28.67, 29.06, 23.85, 27.34, 76.22, 50.00, 27.91, 44.36, 32.09, 5.30, 22.00]),
    "Yi_VL_6B": (38.72, [46.67, 55.00, 57.26, 48.00, 39.32, 17.69, 18.71, 68.53, 45.08, 26.74, 42.86, 27.61, 27.27, 21.33]),
    "Yi_VL_34B": (41.68, [51.11, 52.50, 50.00, 52.67, 45.30, 31.54, 19.42, 71.33, 51.64, 26.74, 44.36, 38.81, 23.48, 24.67]),
    "llava-v1.5-7b-xtuner": (39.36, [47.41, 45.83, 51.61, 52.67, 47.01, 20.00, 28.78, 68.53, 36.89, 29.07, 38.35, 29.85, 36.36, 18.67]),
    "llava-v1.5-13b-xtuner": (42.00, [47.41, 48.33, 54.03, 52.00, 47.01, 30.00, 30.94, 69.93, 45.08, 29.65, 44.36, 38.81, 25.76, 24.67]),
    "cogvlm-chat": (41.54, [47.41, 38.33, 52.42, 52.67, 47.86, 23.08, 33.09, 63.64, 52.46, 29.65, 54.14, 29.85, 30.30, 26.67]),
    "llava_v1.5_7b": (37.13, [47.41, 40.00, 52.42, 11.33, 47.01, 20.00, 23.02, 61.54, 56.56, 25.58, 51.88, 39.55, 23.48, 20.00]),
    "llava_v1.5_13b": (42.66, [47.41, 45.00, 53.23, 58.00, 47.01, 26.15, 32.37, 67.83, 52.46, 29.07, 44.36, 36.57, 31.82, 26.00]),
    "llava-v1.6-34b": (46.80, [48.89, 66.67, 67.74, 54.67, 43.59, 20.77, 23.74, 74.83, 59.02, 30.81, 62.41, 31.34, 44.70, 26.00]),
    "QwenVLMax": (40.28, [51.11, 56.67, 58.06, 4.67, 38.46, 28.46, 23.02, 69.93, 48.36, 31.40, 51.88, 36.57, 43.94, 21.33]),
    "GeminiProVision": (45.16, [52.59, 52.50, 40.32, 57.33, 50.43, 24.62, 26.62, 74.83, 53.28, 42.44, 44.36, 38.81, 50.76, 23.33]),
    "OPUS": (44.05, [72.59, 50.83, 47.58, 32.67, 65.81, 21.54, 25.18, 58.04, 51.64, 36.63, 56.39, 26.87, 46.21, 24.67]),
    "GPT4V": (51.14, [78.52, 60.83, 59.68, 70.00, 79.49, 26.15, 28.78, 72.73, 54.92, 33.72, 55.64, 38.81, 34.09, 22.67]),
    "GPT4Turbo": (54.61, [80.74, 57.50, 66.13, 69.33, 79.49, 24.62, 30.94, 69.23, 52.46, 52.33, 52.63, 32.84, 63.64, 32.67]),
    "GPT4o": (60.04, [72.59, 49.17, 74.19, 55.33, 82.91, 40.77, 53.96, 69.23, 59.84, 75.00, 59.40, 37.31, 79.55, 31.33]),
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def analyze_answer_rule_branch(gpt_answer: str, all_choices: List[str]) -> Tuple[str, Optional[str]]:
    """Exact replica of the rule-based logic in eval/test_benchmark.py#L25-L41.

    Returns (branch_name, extracted_prediction_or_None_if_gpt35_fallback).
    """
    intersect = list(set(all_choices).intersection(set(gpt_answer.split())))
    intersect_last = list(set(all_choices).intersection(set(gpt_answer.split("\n\n")[-1].split())))
    if gpt_answer in ["A", "B", "C", "D", "E"]:
        return ("exact_letter", "(" + gpt_answer + ")")
    if gpt_answer in ["(A)", "(B)", "(C)", "(D)", "(E)"]:
        return ("exact_paren", gpt_answer)
    if (len(intersect) != 1 and len(intersect_last) != 1) or len(intersect) < 1:
        return ("gpt35_fallback", None)
    if len(intersect_last) == 1:
        return ("split_last", intersect_last[0])
    return ("split_full", intersect[0])


def binom_two_sided_p(k: int, n: int) -> float:
    """Exact two-sided binomial test p-value under H0: p = 0.5."""
    tail = max(k, n - k)
    p_one = sum(math.comb(n, i) for i in range(tail, n + 1)) / (2**n)
    return min(1.0, 2.0 * p_one)


def run_offline_unit_tests() -> Dict[str, Any]:
    """Minimal self-contained synthetic tests demonstrating the analyze_answer behavior."""
    choices_2 = ["(A)", "(B)"]
    choices_4 = ["(A)", "(B)", "(C)", "(D)"]

    # 1. Markdown-bold override of explicit final option **(A) the second image**
    bold_case = (
        "Based on the edges, the second image (B) fits the missing spot.\n\n"
        "So, the answer is:\n**(A) the second image**"
    )
    b1, p1 = analyze_answer_rule_branch(bold_case, choices_2)
    assert b1 == "split_full" and p1 == "(B)", (b1, p1)

    # Control: stripping Markdown bold (`**`) restores exact last-paragraph match to (A)
    b2, p2 = analyze_answer_rule_branch(bold_case.replace("**", ""), choices_2)
    assert b2 == "split_last" and p2 == "(A)", (b2, p2)

    # 2. Prose-only 'the second image (B)' captured as (B) without calling GPT-3.5
    prose_case = (
        "The second image (B) is most similar to the first image, "
        "whereas the third image (C) differs."
    )
    b3, p3 = analyze_answer_rule_branch(prose_case, choices_2)
    assert b3 == "split_last" and p3 == "(B)", (b3, p3)

    # 3. False-positive Markdown-bold + punctuation override on 4-choice IQ_Test style output
    iq_case = (
        "Shape D is similar to options (A) and (B).\n\n"
        "Thus, the correct answer is **(C) picture C**."
    )
    b4, p4 = analyze_answer_rule_branch(iq_case, choices_4)
    assert b4 == "split_full" and p4 == "(A)", (b4, p4)

    # 4. Strict equality in eval/evaluate.py rejects verbose string "(C) About the same"
    assert ("(C) About the same" == "(C)") is False

    return {
        "passed": True,
        "cases": {
            "markdown_bold_override": {"branch": b1, "extracted": p1, "explicit_final": "(A)"},
            "strip_bold_control": {"branch": b2, "extracted": p2, "explicit_final": "(A)"},
            "prose_second_image_B_capture": {
                "branch": b3,
                "extracted": p3,
                "under_image_index_hypothesis": "(A)",
            },
            "four_choice_bold_punct_override": {"branch": b4, "extracted": p4, "explicit_final": "(C)"},
            "verbose_string_strict_eq": {"prediction": "(C) About the same", "gold": "(C)", "strict_equal": False},
        },
    }


def classify_jigsaw_under_image_index_hypothesis(item: Dict[str, Any]) -> Tuple[str, Optional[str]]:
    """Classify a GPT4o Jigsaw response under explicit-option + image-index-priority re-parsing."""
    fp = item["full_prediction"]
    lp = fp.strip().split("\n\n")[-1]
    exp_a = bool(re.search(r"\(A\)\s*the second image", lp, re.I))
    exp_b = bool(re.search(r"\(B\)\s*the third image", lp, re.I))
    if exp_a and not exp_b:
        return ("explicit_option_line", "(A)")
    if exp_b and not exp_a:
        return ("explicit_option_line", "(B)")

    lp_c = lp.replace("**", "")
    prose_sec = bool(
        re.search(
            r"(?:^|therefore|conclusion|based on|given these|thus|so)[^\n]*?\bthe second image(?:\s*\((?:Choice\s*)?[AB]\))?\s+(?:is|appears|seems|fits)",
            lp_c,
            re.I,
        )
    )
    prose_thi = bool(
        re.search(
            r"(?:^|therefore|conclusion|based on|given these|thus|so)[^\n]*?\bthe third image(?:\s*\((?:Choice\s*)?[BC]\))?\s+(?:is|appears|seems|fits)",
            lp_c,
            re.I,
        )
    )
    if prose_sec and not prose_thi:
        return ("prose_image_index_reparse", "(A)")
    if prose_thi and not prose_sec:
        return ("prose_image_index_reparse", "(B)")
    if re.search(r"in the third image would fit appropriately", lp_c, re.I):
        return ("prose_image_index_reparse", "(B)")
    return ("unclassified", None)


def classify_visual_similarity_under_image_index_hypothesis(item: Dict[str, Any]) -> Tuple[str, Optional[str]]:
    """Classify a GPT4o Visual_Similarity response under explicit-option + image-index-priority re-parsing."""
    fp = item["full_prediction"]
    lp = fp.strip().split("\n\n")[-1]
    exp_a = bool(re.search(r"\(A\)\s*the second image", lp, re.I))
    exp_b = bool(re.search(r"\(B\)\s*the third image", lp, re.I))
    if exp_a and not exp_b:
        return ("explicit_option_line", "(A)")
    if exp_b and not exp_a:
        return ("explicit_option_line", "(B)")

    lp_c = lp.replace("**", "")
    prose_sec = bool(
        re.search(
            r"\bthe second image(?:\s*\((?:Choice\s*)?[AB]\))?(?:\s*\([^)]*\))?\s+is\s+(?:the\s+)?(?:most|more)\s+similar",
            lp_c,
            re.I,
        )
    )
    prose_thi = bool(
        re.search(
            r"\bthe third image(?:\s*\((?:Choice\s*)?[BC]\))?(?:\s*\([^)]*\))?\s+is\s+(?:the\s+)?(?:most|more)\s+similar",
            lp_c,
            re.I,
        )
    )
    if prose_sec and not prose_thi:
        return ("prose_image_index_reparse", "(A)")
    if prose_thi and not prose_sec:
        return ("prose_image_index_reparse", "(B)")
    if re.search(r"the third image\s*\(Choice B\)\s+has a more similar", lp_c, re.I):
        return ("prose_image_index_reparse", "(B)")
    return ("unclassified", None)


def audit_blink_repo(repo_dir: Path) -> Dict[str, Any]:
    eval_dir = repo_dir / "eval"
    val_ans_path = eval_dir / "val_answers.json"
    if not val_ans_path.exists():
        raise FileNotFoundError(f"Expected {val_ans_path} in BLINK_Benchmark checkout")

    val_ans: Dict[str, str] = json.loads(val_ans_path.read_text(encoding="utf-8"))
    task_valid: Dict[str, List[str]] = {}
    task_val_counts: Dict[str, int] = {}
    for k, v in val_ans.items():
        t = "_".join(k.split("_")[1:-1])
        task_valid.setdefault(t, [])
        if v not in task_valid[t]:
            task_valid[t].append(v)
        task_val_counts[t] = task_val_counts.get(t, 0) + 1
    for t in task_valid:
        task_valid[t].sort()

    # 1. Verify SHA-256 hashes of primary inspected files
    key_files = {
        "eval/test_benchmark.py": eval_dir / "test_benchmark.py",
        "eval/evaluate.py": eval_dir / "evaluate.py",
        "eval/multiple_choice.py": eval_dir / "multiple_choice.py",
        "eval/val_answers.json": val_ans_path,
        "eval/saved_outputs/GPT4o/Jigsaw.json": eval_dir / "saved_outputs/GPT4o/Jigsaw.json",
        "eval/saved_outputs/GPT4o/Visual_Similarity.json": eval_dir / "saved_outputs/GPT4o/Visual_Similarity.json",
        "eval/saved_outputs/GPT4o/Art_Style.json": eval_dir / "saved_outputs/GPT4o/Art_Style.json",
        "eval/saved_outputs/GPT4Turbo/IQ_Test.json": eval_dir / "saved_outputs/GPT4Turbo/IQ_Test.json",
    }
    file_hashes = {rel: sha256_file(p) for rel, p in key_files.items() if p.exists()}

    # 2. Verify all 285 cells of Table 4 (arXiv:2404.12390v4) against eval/saved_outputs & eval/saved_val_predictions
    table4_saved_outputs_diffs = []
    table4_svp_diffs = []
    gpt4v_svp_diff_items = []
    for mdir_name, (paper_avg, paper_tasks) in PAPER_TABLE4_VAL.items():
        so_preds: Dict[str, Any] = {}
        for fpath in sorted(glob.glob(str(eval_dir / "saved_outputs" / mdir_name / "*.json"))):
            for x in json.loads(Path(fpath).read_text(encoding="utf-8"))["val"]:
                so_preds[x["idx"]] = x["prediction"]
        svp_path = eval_dir / "saved_val_predictions" / f"{mdir_name}.json"
        svp_preds = json.loads(svp_path.read_text(encoding="utf-8"))

        for preds, dlist in [
            (so_preds, table4_saved_outputs_diffs),
            (svp_preds, table4_svp_diffs),
        ]:
            accs = []
            for t, pa in zip(SUBTASKS, paper_tasks):
                ids = [k for k in val_ans if k.startswith(f"val_{t}_")]
                c = sum(1 for k in ids if preds.get(k) == val_ans[k])
                acc = c / len(ids) * 100.0
                accs.append(acc)
                if abs(round(acc, 2) - pa) > 1e-6:
                    dlist.append({"model": mdir_name, "task": t, "paper": pa, "computed": round(acc, 2)})
            avg = sum(accs) / len(SUBTASKS)
            if abs(round(avg, 2) - paper_avg) > 1e-6:
                dlist.append({"model": mdir_name, "task": "ValAvg", "paper": paper_avg, "computed": round(avg, 2)})

        if mdir_name == "GPT4V":
            for k in sorted(val_ans):
                if so_preds.get(k) != svp_preds.get(k):
                    gpt4v_svp_diff_items.append(
                        {"idx": k, "gold": val_ans[k], "saved_outputs": so_preds.get(k), "saved_val_predictions": svp_preds.get(k)}
                    )

    # 3. Direct assumption-free check across all 14 GPT-4o tasks: strip '**' only and re-run analyze_answer rule branch
    strip_bold_only_recheck: Dict[str, Any] = {
        "rule": "Apply analyze_answer_rule_branch(fp.replace('**', ''), all_choices) with no other changes",
        "changed_tasks": {},
        "total_changed_val": 0,
        "total_changed_test": 0,
    }
    for t in SUBTASKS:
        fpath = eval_dir / "saved_outputs/GPT4o" / f"{t}.json"
        d = json.loads(fpath.read_text(encoding="utf-8"))
        choices = task_valid[t]
        for split in ["val", "test"]:
            changed = []
            for x in d[split]:
                fp = x["full_prediction"] or ""
                b_strip, p_strip = analyze_answer_rule_branch(fp.replace("**", ""), choices)
                if p_strip is not None and p_strip != x["prediction"]:
                    changed.append(
                        {
                            "idx": x["idx"],
                            "saved_pred": x["prediction"],
                            "strip_bold_pred": p_strip,
                            "strip_bold_branch": b_strip,
                            "gold": x["answer"],
                        }
                    )
            if changed:
                strip_bold_only_recheck["changed_tasks"].setdefault(t, {})[split] = {
                    "count": len(changed),
                    "ids": [c["idx"] for c in changed],
                    "all_match_split_last_A": all(c["strip_bold_branch"] == "split_last" and c["strip_bold_pred"] == "(A)" for c in changed),
                }
                if split == "val":
                    strip_bold_only_recheck["total_changed_val"] += len(changed)
                else:
                    strip_bold_only_recheck["total_changed_test"] += len(changed)

    # 4. Stratified audit of GPT4o Jigsaw and Visual_Similarity (val + test)
    gpt4o_audit: Dict[str, Any] = {}
    for task_key, filename, classifier in [
        ("Jigsaw", "Jigsaw.json", classify_jigsaw_under_image_index_hypothesis),
        ("Visual_Similarity", "Visual_Similarity.json", classify_visual_similarity_under_image_index_hypothesis),
    ]:
        data = json.loads((eval_dir / "saved_outputs/GPT4o" / filename).read_text(encoding="utf-8"))
        task_res: Dict[str, Any] = {}
        for split in ["val", "test"]:
            items = data[split]
            sim_mismatches = 0
            unclassified = []
            records = []
            pred_dist_orig = Counter()
            pred_dist_hypothesis = Counter()
            for x in items:
                fp = x["full_prediction"]
                saved_p = x["prediction"]
                gold = x["answer"]
                branch, rule_pick = analyze_answer_rule_branch(fp, ["(A)", "(B)"])
                if branch != "gpt35_fallback" and rule_pick != saved_p:
                    sim_mismatches += 1
                kind, reparsed = classifier(x)
                if reparsed is None:
                    unclassified.append(x["idx"])
                pred_dist_orig[saved_p] += 1
                pred_dist_hypothesis[reparsed if reparsed is not None else saved_p] += 1
                if reparsed is not None and reparsed != saved_p:
                    records.append(
                        {
                            "idx": x["idx"],
                            "kind": kind,
                            "analyze_branch": branch,
                            "saved_pred": saved_p,
                            "reparsed_choice_under_hypothesis": reparsed,
                            "gold": gold,
                        }
                    )

            breakdown: Dict[str, Any] = {}
            for key_tuple in sorted({(r["kind"], r["analyze_branch"], r["saved_pred"], r["reparsed_choice_under_hypothesis"]) for r in records}):
                sub = [
                    r
                    for r in records
                    if (r["kind"], r["analyze_branch"], r["saved_pred"], r["reparsed_choice_under_hypothesis"]) == key_tuple
                ]
                bkey = f"{key_tuple[0]}|{key_tuple[1]}|{key_tuple[2]}->{key_tuple[3]}"
                entry: Dict[str, Any] = {"count": len(sub), "ids": [r["idx"] for r in sub]}
                if split == "val":
                    gA = sum(1 for r in sub if r["gold"] == "(A)")
                    gB = sum(1 for r in sub if r["gold"] == "(B)")
                    w2r = sum(1 for r in sub if r["reparsed_choice_under_hypothesis"] == r["gold"] and r["saved_pred"] != r["gold"])
                    r2w = sum(1 for r in sub if r["saved_pred"] == r["gold"] and r["reparsed_choice_under_hypothesis"] != r["gold"])
                    w2w = sum(1 for r in sub if r["saved_pred"] != r["gold"] and r["reparsed_choice_under_hypothesis"] != r["gold"])
                    entry.update({"gold_A": gA, "gold_B": gB, "wrong_to_right": w2r, "right_to_wrong": r2w, "wrong_to_wrong": w2w, "net_delta": w2r - r2w})
                breakdown[bkey] = entry

            tier1_recs = [r for r in records if r["kind"] == "explicit_option_line" and r["analyze_branch"] == "split_full"]
            split_summary: Dict[str, Any] = {
                "n": len(items),
                "rule_simulation_mismatches": sim_mismatches,
                "unclassified_count": len(unclassified),
                "pred_dist_orig": dict(sorted(pred_dist_orig.items())),
                "pred_dist_under_image_index_reparse": dict(sorted(pred_dist_hypothesis.items())),
                "tier1_explicit_bold_override_count": len(tier1_recs),
                "total_diff_under_image_index_reparse": len(records),
                "diff_under_image_index_reparse_pct": round(len(records) / len(items) * 100.0, 2),
                "assumption_note": (
                    "tier1_explicit_bold_override_count requires only stripping '**' on explicit final option lines; "
                    "total_diff_under_image_index_reparse additionally assumes prose 'the second image (B)' -> (A) "
                    "and 'the third image (C)' -> (B) under image-index-priority re-parsing."
                ),
                "breakdown": breakdown,
            }
            if split == "val":
                orig_corr = sum(1 for x in items if x["prediction"] == x["answer"])
                tier1_net = sum(
                    (1 if r["reparsed_choice_under_hypothesis"] == r["gold"] and r["saved_pred"] != r["gold"] else 0)
                    - (1 if r["saved_pred"] == r["gold"] and r["reparsed_choice_under_hypothesis"] != r["gold"] else 0)
                    for r in tier1_recs
                )
                split_recs = [r for r in records if r["analyze_branch"] in ("split_full", "split_last")]
                split_net = sum(
                    (1 if r["reparsed_choice_under_hypothesis"] == r["gold"] and r["saved_pred"] != r["gold"] else 0)
                    - (1 if r["saved_pred"] == r["gold"] and r["reparsed_choice_under_hypothesis"] != r["gold"] else 0)
                    for r in split_recs
                )
                all_net = sum(
                    (1 if r["reparsed_choice_under_hypothesis"] == r["gold"] and r["saved_pred"] != r["gold"] else 0)
                    - (1 if r["saved_pred"] == r["gold"] and r["reparsed_choice_under_hypothesis"] != r["gold"] else 0)
                    for r in records
                )
                split_summary.update(
                    {
                        "gold_dist": dict(sorted(Counter(x["answer"] for x in items).items())),
                        "orig_correct": orig_corr,
                        "orig_acc_pct": round(orig_corr / len(items) * 100.0, 2),
                        "tier1_strip_bold_only_correct": orig_corr + tier1_net,
                        "tier1_strip_bold_only_acc_pct": round((orig_corr + tier1_net) / len(items) * 100.0, 2),
                        "recomputed_split_under_image_index_hypothesis_correct": orig_corr + split_net,
                        "recomputed_split_under_image_index_hypothesis_acc_pct": round((orig_corr + split_net) / len(items) * 100.0, 2),
                        "recomputed_all_under_image_index_hypothesis_correct": orig_corr + all_net,
                        "recomputed_all_under_image_index_hypothesis_acc_pct": round((orig_corr + all_net) / len(items) * 100.0, 2),
                    }
                )
            task_res[split] = split_summary
        gpt4o_audit[task_key] = task_res

    # 5. Macro-average recalculation for GPT-4o on val (14 tasks)
    gpt4o_so_corrs: Dict[str, int] = {}
    for t in SUBTASKS:
        fpath = eval_dir / "saved_outputs/GPT4o" / f"{t}.json"
        items = json.loads(fpath.read_text(encoding="utf-8"))["val"]
        gpt4o_so_corrs[t] = sum(1 for x in items if x["prediction"] == x["answer"])

    def macro_avg(cdict: Dict[str, int]) -> float:
        return sum(cdict[t] / task_val_counts[t] for t in SUBTASKS) / len(SUBTASKS) * 100.0

    orig_macro = macro_avg(gpt4o_so_corrs)
    c_t1 = dict(gpt4o_so_corrs)
    c_t1["Jigsaw"] = gpt4o_audit["Jigsaw"]["val"]["tier1_strip_bold_only_correct"]
    c_split = dict(gpt4o_so_corrs)
    c_split["Jigsaw"] = gpt4o_audit["Jigsaw"]["val"]["recomputed_split_under_image_index_hypothesis_correct"]
    c_split["Visual_Similarity"] = gpt4o_audit["Visual_Similarity"]["val"]["recomputed_split_under_image_index_hypothesis_correct"]
    c_all = dict(gpt4o_so_corrs)
    c_all["Jigsaw"] = gpt4o_audit["Jigsaw"]["val"]["recomputed_all_under_image_index_hypothesis_correct"]
    c_all["Visual_Similarity"] = gpt4o_audit["Visual_Similarity"]["val"]["recomputed_all_under_image_index_hypothesis_correct"]

    # Descriptive ground-truth distribution checks (strictly separating explicit 19 vs ambiguous 32 prose B->A!)
    jig_t1 = gpt4o_audit["Jigsaw"]["val"]["breakdown"]["explicit_option_line|split_full|(B)->(A)"]
    jig_pr = gpt4o_audit["Jigsaw"]["val"]["breakdown"]["prose_image_index_reparse|split_last|(B)->(A)"]
    vs_pr = gpt4o_audit["Visual_Similarity"]["val"]["breakdown"]["prose_image_index_reparse|split_last|(B)->(A)"]
    ambig_gA = jig_pr["gold_A"] + vs_pr["gold_A"]
    ambig_n = jig_pr["count"] + vs_pr["count"]

    ground_truth_descriptive_checks = {
        "descriptive_only_note": (
            "Ground-truth label skew is reported purely as a descriptive check on val; "
            "it cannot independently establish model intent or prove the exact runtime execution path."
        ),
        "jigsaw_19_explicit_bold_override": {
            "gold_A": jig_t1["gold_A"],
            "n": jig_t1["count"],
            "rate_pct": round(jig_t1["gold_A"] / jig_t1["count"] * 100.0, 2),
            "two_sided_p": binom_two_sided_p(jig_t1["gold_A"], jig_t1["count"]),
        },
        "jigsaw_10_ambiguous_prose_B_to_A": {
            "gold_A": jig_pr["gold_A"],
            "n": jig_pr["count"],
            "rate_pct": round(jig_pr["gold_A"] / jig_pr["count"] * 100.0, 2),
            "two_sided_p": binom_two_sided_p(jig_pr["gold_A"], jig_pr["count"]),
        },
        "visual_similarity_22_ambiguous_prose_B_to_A": {
            "gold_A": vs_pr["gold_A"],
            "n": vs_pr["count"],
            "rate_pct": round(vs_pr["gold_A"] / vs_pr["count"] * 100.0, 2),
            "two_sided_p": binom_two_sided_p(vs_pr["gold_A"], vs_pr["count"]),
        },
        "ambiguous_32_prose_B_to_A_only": {
            "gold_A": ambig_gA,
            "n": ambig_n,
            "rate_pct": round(ambig_gA / ambig_n * 100.0, 2),
            "two_sided_p": binom_two_sided_p(ambig_gA, ambig_n),
        },
    }

    # 6. Control check on other 12 GPT-4o tasks
    gpt4o_other_12_checks: Dict[str, Any] = {
        "rule_simulation_mismatches": 0,
        "bold_overrides": [],
        "art_style_test_prose_sec_B": [],
    }
    for t in SUBTASKS:
        if t in ("Jigsaw", "Visual_Similarity"):
            continue
        data = json.loads((eval_dir / "saved_outputs/GPT4o" / f"{t}.json").read_text(encoding="utf-8"))
        valid = task_valid[t]
        for split in ["val", "test"]:
            for x in data[split]:
                fp = x["full_prediction"] or ""
                p = x["prediction"]
                branch, rule_pick = analyze_answer_rule_branch(fp, valid)
                if branch != "gpt35_fallback" and rule_pick != p:
                    gpt4o_other_12_checks["rule_simulation_mismatches"] += 1
                if branch in ("split_full", "split_last"):
                    lp = fp.strip().split("\n\n")[-1]
                    lp_re = [f"({c})" for c in re.findall(r"\(([A-E])\)", lp) if f"({c})" in valid]
                    if len(set(lp_re)) == 1 and lp_re[0] != p:
                        gpt4o_other_12_checks["bold_overrides"].append({"task": t, "split": split, "idx": x["idx"], "saved": p, "lp_re": lp_re[0]})
                if t == "Art_Style" and split == "test" and p == "(B)" and re.search(r"second image\s*\(B\)\s+shares", fp, re.I):
                    gpt4o_other_12_checks["art_style_test_prose_sec_B"].append(x["idx"])

    # 7. Cross-model checks: (a) GPT-4 Turbo IQ_Test bold+punct override
    gpt4turbo_iq = json.loads((eval_dir / "saved_outputs/GPT4Turbo/IQ_Test.json").read_text(encoding="utf-8"))["val"]
    gpt4turbo_bold_overrides = []
    for x in gpt4turbo_iq:
        fp = x["full_prediction"]
        branch, _ = analyze_answer_rule_branch(fp, ["(A)", "(B)", "(C)", "(D)"])
        lp = fp.strip().split("\n\n")[-1]
        lp_re = [f"({c})" for c in re.findall(r"\(([A-E])\)", lp)]
        if branch in ("split_full", "split_last") and len(set(lp_re)) == 1 and lp_re[0] != x["prediction"]:
            gpt4turbo_bold_overrides.append(
                {
                    "idx": x["idx"],
                    "gold": x["answer"],
                    "saved_pred": x["prediction"],
                    "explicit_final": lp_re[0],
                    "analyze_branch": branch,
                    "is_false_positive": x["prediction"] == x["answer"] and lp_re[0] != x["answer"],
                }
            )

    # (b) Verbose option strings across all 19 models (verifying val against evaluate.py & checking test archive parity)
    verbose_by_model: Dict[str, Any] = {}
    total_verbose_val = 0
    total_verbose_val_gold = 0
    total_verbose_test = 0
    total_verbose_test_in_stp = 0
    for mdir_name in PAPER_TABLE4_VAL:
        val_hits = []
        test_hits = []
        stp_path = eval_dir / "saved_test_predictions" / f"{mdir_name}.json"
        stp = json.loads(stp_path.read_text(encoding="utf-8")) if stp_path.exists() else {}
        for fpath in sorted(glob.glob(str(eval_dir / "saved_outputs" / mdir_name / "*.json"))):
            t = Path(fpath).stem.replace(" ", "_")
            valid = set(task_valid[t])
            d = json.loads(Path(fpath).read_text(encoding="utf-8"))
            for split in ["val", "test"]:
                for x in d[split]:
                    p = x.get("prediction") or ""
                    if p not in valid and p != "(Z)":
                        m = re.match(r"^(\([A-E]\))\s+.+", p)
                        if m and m.group(1) in valid:
                            rec = {"task": t, "idx": x["idx"], "saved_pred": p, "prefix_option": m.group(1), "gold": x["answer"]}
                            if split == "val":
                                val_hits.append(rec)
                            else:
                                test_hits.append(rec)
                                if stp.get(x["idx"]) == p:
                                    total_verbose_test_in_stp += 1
        if val_hits or test_hits:
            vg = sum(1 for r in val_hits if r["prefix_option"] == r["gold"])
            total_verbose_val += len(val_hits)
            total_verbose_val_gold += vg
            total_verbose_test += len(test_hits)
            verbose_by_model[mdir_name] = {
                "val_count": len(val_hits),
                "val_gold_matches": vg,
                "test_count": len(test_hits),
                "val_items": val_hits,
            }

    return {
        "pinned_commit": EXPECTED_COMMIT,
        "methodology_assumptions": {
            "tier1_strip_bold_only": (
                "No semantic interpretation needed: removing '**' from full_prediction before running "
                "analyze_answer's exact whitespace-split logic changes only 19 Jigsaw val and 21 Jigsaw test items "
                "from (B) to (A) via split_last, lifting Jigsaw val from 83/150 (55.33%) to 98/150 (65.33%)."
            ),
            "image_index_priority_reparse_hypothesis": (
                "All fields named `total_diff_under_image_index_reparse` and `recomputed_*_under_image_index_hypothesis_*` "
                "adopt the explicit hypothesis that prose mentions 'the second image (B)' and 'the third image (C)' "
                "use (A)/(B)/(C) as image indices rather than option letters. These counts represent differences from the "
                "saved archive under that re-parsing hypothesis, not proven model intent."
            ),
            "verbose_strings_test_scope": (
                "eval/evaluate.py runs with split='val' against eval/val_answers.json; test evaluation is hosted on EvalAI "
                "whose server-side matching script is not published. Thus the 29 test-set verbose strings (present in both "
                "saved_outputs and saved_test_predictions) would fail to match only if EvalAI uses the same strict equality rule."
            ),
        },
        "input_sha256": file_hashes,
        "table4_reproduction": {
            "total_cells": len(PAPER_TABLE4_VAL) * (len(SUBTASKS) + 1),
            "saved_outputs_diff_count": len(table4_saved_outputs_diffs),
            "saved_outputs_diffs": table4_saved_outputs_diffs,
            "saved_val_predictions_diff_count": len(table4_svp_diffs),
            "saved_val_predictions_diffs": table4_svp_diffs,
            "gpt4v_svp_vs_saved_outputs_diff": gpt4v_svp_diff_items,
        },
        "strip_markdown_bold_only_recheck": strip_bold_only_recheck,
        "gpt4o_jigsaw_and_visual_similarity": gpt4o_audit,
        "gpt4o_val_macro_avg_recomputations": {
            "orig_pct": round(orig_macro, 4),
            "orig_rounded_2dp": round(orig_macro, 2),
            "tier1_strip_bold_only_pct": round(macro_avg(c_t1), 4),
            "tier1_strip_bold_only_2dp": round(macro_avg(c_t1), 2),
            "tier1_strip_bold_only_delta_pp": round(macro_avg(c_t1) - orig_macro, 2),
            "recomputed_split_under_image_index_hypothesis_pct": round(macro_avg(c_split), 4),
            "recomputed_split_under_image_index_hypothesis_2dp": round(macro_avg(c_split), 2),
            "recomputed_split_delta_pp": round(macro_avg(c_split) - orig_macro, 2),
            "recomputed_all_under_image_index_hypothesis_pct": round(macro_avg(c_all), 4),
            "recomputed_all_under_image_index_hypothesis_2dp": round(macro_avg(c_all), 2),
            "recomputed_all_delta_pp": round(macro_avg(c_all) - orig_macro, 2),
        },
        "ground_truth_descriptive_checks": ground_truth_descriptive_checks,
        "gpt4o_other_12_tasks_control": gpt4o_other_12_checks,
        "cross_model_corroboration": {
            "gpt4turbo_iq_test_bold_overrides": gpt4turbo_bold_overrides,
            "verbose_option_strings_under_strict_eq": {
                "scope_note": (
                    "val (33 items, 15 prefix gold matches) is verified directly under eval/evaluate.py#L51; "
                    "test (29 identical items in saved_outputs and saved_test_predictions) is evaluated on EvalAI "
                    "and fails to match only if EvalAI uses the same strict equality rule."
                ),
                "models_affected": len(verbose_by_model),
                "total_val": total_verbose_val,
                "total_val_prefix_gold_matches": total_verbose_val_gold,
                "total_test_in_saved_outputs": total_verbose_test,
                "total_test_also_in_saved_test_predictions": total_verbose_test_in_stp,
                "by_model": verbose_by_model,
            },
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify BLINK analyze_answer extraction behavior.")
    parser.add_argument("--blink-repo", type=Path, default=None, help="Path to local zeyofu/BLINK_Benchmark checkout")
    parser.add_argument("--output-json", type=Path, default=None, help="Optional path to write full JSON report")
    args = parser.parse_args()

    unit = run_offline_unit_tests()
    print("[OK] Offline unit tests passed (analyze_answer rule-branch & strict equality checks).")

    if args.blink_repo is None:
        print(json.dumps(unit, indent=2, ensure_ascii=False))
        return 0

    report = {"offline_unit_tests": unit, "repo_audit": audit_blink_repo(args.blink_repo)}
    ra = report["repo_audit"]

    print(
        f"[OK] Table 4 reproduction: {ra['table4_reproduction']['total_cells']} cells checked | "
        f"saved_outputs diffs = {ra['table4_reproduction']['saved_outputs_diff_count']} | "
        f"saved_val_predictions diffs = {ra['table4_reproduction']['saved_val_predictions_diff_count']}"
    )
    sb = ra["strip_markdown_bold_only_recheck"]
    print(
        f"[OK] Strip '**' only across all 14 GPT-4o tasks: "
        f"{sb['total_changed_val']} val & {sb['total_changed_test']} test changed "
        f"(tasks: {list(sb['changed_tasks'].keys())})"
    )
    for task in ["Jigsaw", "Visual_Similarity"]:
        v = ra["gpt4o_jigsaw_and_visual_similarity"][task]["val"]
        t = ra["gpt4o_jigsaw_and_visual_similarity"][task]["test"]
        print(
            f"[OK] GPT4o {task}: "
            f"tier1 bold overrides = {v['tier1_explicit_bold_override_count']} val / {t['tier1_explicit_bold_override_count']} test | "
            f"diffs under image-index reparse = {v['total_diff_under_image_index_reparse']}/{v['n']} ({v['diff_under_image_index_reparse_pct']}%) val, "
            f"{t['total_diff_under_image_index_reparse']}/{t['n']} ({t['diff_under_image_index_reparse_pct']}%) test | "
            f"val acc {v['orig_acc_pct']}% -> tier1 {v['tier1_strip_bold_only_acc_pct']}% -> "
            f"hyp_split {v['recomputed_split_under_image_index_hypothesis_acc_pct']}% -> "
            f"hyp_all {v['recomputed_all_under_image_index_hypothesis_acc_pct']}%"
        )
    mi = ra["gpt4o_val_macro_avg_recomputations"]
    print(
        f"[OK] GPT4o 14-task val macro-avg: {mi['orig_rounded_2dp']}% -> "
        f"tier1_strip_bold {mi['tier1_strip_bold_only_2dp']}% ({mi['tier1_strip_bold_only_delta_pp']:+.2f} pp) | "
        f"under image-index hypothesis: split {mi['recomputed_split_under_image_index_hypothesis_2dp']}% ({mi['recomputed_split_delta_pp']:+.2f} pp), "
        f"all {mi['recomputed_all_under_image_index_hypothesis_2dp']}% ({mi['recomputed_all_delta_pp']:+.2f} pp)"
    )
    gd = ra["ground_truth_descriptive_checks"]
    amb = gd["ambiguous_32_prose_B_to_A_only"]
    exp = gd["jigsaw_19_explicit_bold_override"]
    print(
        f"[OK] Descriptive gold=(A) rates on val: "
        f"explicit bold 19 = {exp['gold_A']}/{exp['n']} ({exp['rate_pct']}%, p={exp['two_sided_p']:.3e}) | "
        f"ambiguous prose B->A only = {amb['gold_A']}/{amb['n']} ({amb['rate_pct']}%, p={amb['two_sided_p']:.3e})"
    )
    vb = ra["cross_model_corroboration"]["verbose_option_strings_under_strict_eq"]
    print(
        f"[OK] Cross-model verbose option strings: {vb['models_affected']} models | "
        f"val={vb['total_val']} ({vb['total_val_prefix_gold_matches']} prefix gold matches under evaluate.py) | "
        f"test={vb['total_test_in_saved_outputs']} (also in saved_test_predictions: {vb['total_test_also_in_saved_test_predictions']}; EvalAI rule unverified)"
    )

    if args.output_json is not None:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[OK] Wrote structured report to {args.output_json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
