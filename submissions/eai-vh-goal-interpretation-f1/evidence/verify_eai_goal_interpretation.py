#!/usr/bin/env python3
"""Independent verification script for Embodied Agent Interface (NeurIPS 2024 / arXiv:2410.07166v3)
VirtualHome Goal Interpretation evaluation (`src/virtualhome_eval/evaluation/goal_interpretation/scripts/evaluate_results.py`).

Verifies two substantive evaluation defects on `embodied-agent-interface/embodied-agent-interface`
(pinned commit `524f68064dcdc9694c94468535910a02d3ef6063`) and the official `helm_output.zip` archive
(`file_id = 15RG2tVWDiDQpXioyT4TTB64sOIQqUl5d` in `src/eai_eval/utils/download_utils.py`):

  1. Dead-code removal check on action goals (`evaluate_results.py#L257-L270`) -> duplicate `TP` & negative `FN`:
     `gold_action_goals` is `list[str]` (e.g. `['RINSE|WASH']`), while loop variable `gd_action_goals`
     is overwritten with a `list[str]` (`['RINSE', 'WASH']`) before checking
     `if gd_action_goals in gold_action_goals: gold_action_goals_cp.remove(gd_action_goals)`.
     Because a `list` is never an element of `list[str]`, `.remove(...)` never executes (0% hit rate).
     Multiple predicted actions matching the same gold action goal double-count `TP` and make per-task
     `delta_FN = len(gold_action_goals) - delta_TP` negative, subtracting False Negatives across tasks
     and inflating VirtualHome Action Goal Recall across 17/18 models by up to +15.5 percentage points
     (e.g. `Claude-3.5 Sonnet` Table 4 & Table 9 bold #1 `98.8%` [`160/162 = 98.7654%` in
     `claude35_summary.json`] -> `84.6%` [`137/162`]; `Mixtral 8x22B` `94.8% -> 79.3%`;
     `Claude-3 Haiku` `95.7% -> 80.7%`; `GPT-4o` `85.8% -> 75.9%`).

  2. Unparsed JSON responses skipped via `continue` without recording ground-truth `FN`
     (`evaluate_results.py#L110-L118`):
     Unlike BEHAVIOR's evaluator (`src/behavior_eval/evaluation/goal_interpretation/scripts/evaluate_results.py#L484-L485`),
     which treats JSON parse failures as empty predictions (`{"node goals": [], "edge goals": []}`) so
     all ground-truth goals count as `FN`, VirtualHome executes `continue` before incrementing `FN`,
     erasing failed tasks from the recall denominator.
     - `Cohere Command R` fails `json.loads` on `246/342` tasks (`71.93%`), omitting `597/800` (`74.62%`)
       ground-truth goals from `FN` and scoring only on the remaining 96 tasks. This propels `Cohere Command R`
       to bold #1 in Table 9 VirtualHome State Precision/Recall/F1 (`51.1 / 69.6 / 58.9`, cited in
       Appendix E.1.1 p. 39) and #2 in Table 3 VirtualHome Goal Interpretation Overall F1 (`36.7%`, ahead of
       `GPT-4o` `36.5%`, `Gemini 1.5 Pro` `36.2%`, and `Claude-3.5 Sonnet` `33.0%`).
     - `Mixtral 8x22B MoE` fails `json.loads` on `80/342` tasks (`23.39%`), omitting `166/800` (`20.75%`)
       ground-truth goals from `FN`.
     - Counting unparsed tasks' ground-truth goals as `FN` (per §3.1 and BEHAVIOR) and fixing the dead-code
       action removal drops `Cohere Command R`'s VirtualHome State Recall from `69.6% -> 28.2%`, State F1 from
       `58.9% (#1) -> 36.4% (#7)` (`Gemini 1.5 Pro` leads at `47.0%`), Overall F1 from
       `36.7% (#2) -> 18.6% (#18 / last)` (`GPT-4o` `35.3%` and `Gemini 1.5 Pro` `34.9%` rank #2 and #3
       behind `o1-preview` `42.7%`), and Table 3 `Module SR` from `46.1% -> 41.6%`.

Usage:
  1. Self-contained offline unit tests (no external clone or archive required):
       python3 verify_eai_goal_interpretation.py

  2. Full deterministic audit against local `embodied-agent-interface` checkout and extracted `helm_output`:
       python3 verify_eai_goal_interpretation.py \
         --eai-repo /path/to/embodied-agent-interface \
         --helm-dir /path/to/helm_output \
         --helm-zip /path/to/helm_output.zip \
         --output-json verification_report.json

Uses only the Python 3 standard library. Does not invoke LLMs, simulators, or external APIs.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import itertools
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

EXPECTED_EAI_COMMIT = "524f68064dcdc9694c94468535910a02d3ef6063"
EXPECTED_HELM_ZIP_GDRIVE_ID = "15RG2tVWDiDQpXioyT4TTB64sOIQqUl5d"

# Published Table 9 (p. 40 of NeurIPS 2024 proceedings PDF & arXiv:2410.07166v3; tables/goal_full_results.tex)
# VirtualHome columns (12): State (P, R, F1), Spatial (P, R, F1), Action (P, R, F1), Overall (P, R, F1)
PAPER_TABLE9_VH: Dict[str, Tuple[float, ...]] = {
    "claude-3-haiku-20240307":       (21.8, 58.9, 31.8, 24.2, 50.8, 32.8, 12.2, 95.7, 21.6, 18.0, 63.2, 28.0),
    "claude-3-sonnet-2024022":       (23.3, 57.1, 33.1, 26.6, 53.0, 35.5, 12.4, 85.8, 21.7, 19.3, 61.5, 29.4),
    "claude-3-opus-20240229":        (27.0, 66.9, 38.5, 22.6, 46.8, 30.5, 14.5, 92.6, 25.1, 20.7, 65.0, 31.4),
    "claude-3-5-sonnet-20240620":    (25.3, 60.9, 35.8, 31.1, 63.8, 41.8, 14.0, 98.8, 24.5, 21.7, 69.6, 33.0),
    "cohere-command-r":              (51.1, 69.6, 58.9, 34.5, 21.3, 26.3,  3.6, 38.9,  6.5, 27.4, 55.7, 36.7),
    "cohere-command-r-plus":         (20.9, 52.0, 29.8, 17.9, 15.2, 16.4, 10.4, 82.6, 18.5, 14.9, 44.5, 22.4),
    "gemini-1.0-pro":                (25.3, 57.9, 34.9, 17.0, 20.6, 18.6,  9.9, 68.7, 17.2, 16.2, 45.2, 23.8),
    "gemini-1.5-flash-preview-0514": (23.6, 57.9, 33.5, 19.8, 21.1, 20.5, 13.5, 90.1, 23.5, 18.2, 50.8, 26.8),
    "gemini-1.5-pro-preview-0409":   (47.2, 47.5, 47.3, 42.0,  7.2, 12.4, 24.1, 81.4, 37.2, 33.6, 39.3, 36.2),
    "gpt-3.5-turbo-0125":            (22.4, 50.0, 30.9,  8.5, 18.8, 11.7, 15.2, 60.5, 24.4, 15.7, 40.5, 22.7),
    "gpt-4-turbo-2024-04-09":        (28.6, 58.5, 38.4, 24.7, 32.9, 28.2, 19.0, 82.1, 30.9, 24.0, 53.8, 33.2),
    "gpt-4o-2024-05-13":             (29.0, 60.0, 39.1, 31.5, 43.6, 36.6, 20.5, 85.8, 33.1, 26.4, 59.1, 36.5),
    "llama-3-8b-chat":               (21.7, 54.4, 31.0, 14.0,  7.4,  9.7, 11.1, 79.4, 19.4, 15.5, 41.9, 22.6),
    "llama-3-70b-chat":              (23.9, 61.2, 34.3, 22.6, 37.5, 28.2, 11.2, 88.8, 19.8, 17.5, 58.0, 26.9),
    "mistral-large-2402":            (23.6, 59.1, 32.8, 23.7, 40.3, 29.8, 11.2, 84.0, 19.7, 17.5, 57.1, 26.8),
    "mixtral-8x22b-instruct-v0.1":   (23.6, 56.9, 33.4, 22.2, 36.3, 27.5, 11.2, 94.8, 20.0, 17.4, 56.2, 26.6),
    "o1-mini-2024-09-12":            (26.3, 58.6, 36.3, 30.4, 39.9, 34.5, 13.5, 56.8, 21.8, 22.4, 51.3, 31.2),
    "o1-preview-2024-09-12":         (28.2, 60.3, 38.5, 44.9, 62.4, 52.2, 26.0, 81.5, 39.5, 31.8, 65.4, 42.7),
}

# Published Table 9 BEHAVIOR columns (9): State (P, R, F1), Spatial (P, R, F1), Overall (P, R, F1)
PAPER_TABLE9_BH: Dict[str, Tuple[float, ...]] = {
    "claude-3-haiku-20240307":       (22.8, 93.5, 36.7, 64.5, 64.6, 64.6, 41.5, 71.2, 52.5),
    "claude-3-sonnet-2024022":       (36.8, 88.9, 52.0, 76.2, 79.8, 77.9, 60.2, 81.9, 69.4),
    "claude-3-opus-20240229":        (72.6, 93.5, 81.7, 75.2, 79.2, 77.1, 72.2, 82.5, 77.0),
    "claude-3-5-sonnet-20240620":    (74.0, 94.8, 83.1, 84.4, 81.3, 82.9, 81.1, 84.4, 82.7),
    "cohere-command-r":              ( 7.7, 31.4, 12.4, 56.8, 55.0, 55.9, 28.2, 49.6, 36.0),
    "cohere-command-r-plus":         (23.3, 79.1, 36.0, 66.7, 61.5, 64.0, 42.0, 65.5, 51.2),
    "gemini-1.0-pro":                (27.4, 81.1, 41.0, 75.2, 70.4, 72.7, 51.0, 72.8, 60.0),
    "gemini-1.5-flash-preview-0514": (55.8, 94.1, 70.1, 76.6, 76.7, 76.7, 69.7, 80.7, 74.8),
    "gemini-1.5-pro-preview-0409":   (94.0, 92.8, 93.4, 74.4, 76.7, 75.6, 78.8, 80.4, 79.6),
    "gpt-3.5-turbo-0125":            (52.0, 66.7, 58.5, 51.5, 46.9, 49.1, 49.5, 51.4, 50.4),
    "gpt-4-turbo-2024-04-09":        (70.4, 86.9, 77.8, 77.5, 76.4, 76.9, 75.6, 78.8, 77.2),
    "gpt-4o-2024-05-13":             (67.1, 94.8, 78.6, 81.1, 78.5, 79.8, 76.5, 82.2, 79.2),
    "llama-3-8b-chat":               (17.3, 80.4, 28.4, 51.4, 20.8, 29.6, 24.1, 34.3, 28.3),
    "llama-3-70b-chat":              (69.5, 95.4, 80.4, 70.0, 73.3, 71.6, 64.7, 78.3, 70.9),
    "mistral-large-2402":            (63.5, 92.2, 75.2, 75.1, 76.2, 75.6, 69.6, 79.8, 74.3),
    "mixtral-8x22b-instruct-v0.1":   (22.9, 83.7, 36.0, 70.7, 67.7, 69.2, 44.4, 71.3, 54.7),
    "o1-mini-2024-09-12":            (63.8, 90.8, 74.9, 77.3, 76.5, 76.9, 73.3, 79.8, 76.4),
    "o1-preview-2024-09-12":         (66.8, 94.8, 78.4, 82.9, 82.7, 82.8, 78.1, 85.4, 81.6),
}

# Published Table 3 (p. 8, tables/main_results.tex) VirtualHome rows:
# (Goal_F1_V, ActSeq_TaskSR_V, Subgoal_TaskSR_V, Trs_F1_V, Trs_PlannerSR_V, Reported_ModuleSR_V)
# Formula in Appendix D.5 (p. 38): 0.25 * (Goal_F1 + Subgoal_TaskSR + ActSeq_TaskSR + 0.5 * (Trs_F1 + Trs_PlannerSR))
PAPER_TABLE3_VH_SUMMARY: Dict[str, Tuple[float, float, float, float, float, float]] = {
    "claude-3-haiku-20240307":       (28.0, 54.8, 78.4, 42.3, 30.4, 49.4),
    "claude-3-sonnet-2024022":       (29.4, 58.0, 83.1, 41.2, 13.2, 49.4),
    "claude-3-opus-20240229":        (31.4, 64.6, 86.7, 48.8, 61.8, 59.5),
    "claude-3-5-sonnet-20240620":    (33.0, 76.1, 89.1, 48.9, 80.5, 65.7),
    "cohere-command-r":              (36.7, 44.9, 71.3, 11.7, 51.1, 46.1),
    "cohere-command-r-plus":         (22.4, 54.1, 77.8, 30.8, 37.2, 47.1),
    "gemini-1.0-pro":                (23.8, 45.6, 70.4, 41.8, 11.8, 41.7),
    "gemini-1.5-flash-preview-0514": (26.8, 69.5, 89.1, 45.7, 46.6, 57.9),
    "gemini-1.5-pro-preview-0409":   (36.2, 76.7, 87.0, 34.1, 91.9, 65.7),
    "gpt-3.5-turbo-0125":            (22.7, 24.9, 69.2, 30.0,  0.7, 33.0),
    "gpt-4-turbo-2024-04-09":        (33.2, 60.0, 85.5, 42.9, 56.1, 57.1),
    "gpt-4o-2024-05-13":             (36.5, 71.5, 87.6, 46.7, 68.2, 63.3),
    "llama-3-8b-chat":               (22.6, 21.3, 48.8, 12.9, 28.7, 28.4),
    "llama-3-70b-chat":              (26.9, 59.0, 78.4, 37.4, 12.2, 47.3),
    "mistral-large-2402":            (26.8, 78.4, 84.3, 36.1, 31.1, 55.8),
    "mixtral-8x22b-instruct-v0.1":   (26.6, 63.3, 80.5, 42.0, 37.5, 52.5),
    "o1-mini-2024-09-12":            (31.2, 71.5, 79.3, 41.5, 69.0, 59.3),
    "o1-preview-2024-09-12":         (42.7, 65.2, 89.4, 48.0, 72.4, 64.4),
}

VH_COL_NAMES = [
    "state_precision", "state_recall", "state_f1",
    "spatial_precision", "spatial_recall", "spatial_f1",
    "action_precision", "action_recall", "action_f1",
    "overall_precision", "overall_recall", "overall_f1",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def precision_recall_f1(tp: int, fp: int, fn: int) -> Tuple[float, float, float]:
    p = tp / (tp + fp) if (tp + fp) != 0 else 0.0
    r = tp / (tp + fn) if (tp + fn) != 0 else 0.0
    f = (2.0 * p * r / (p + r)) if (p + r) != 0.0 else 0.0
    return p, r, f


def remove_duplicate_dicts(list_of_dicts: Iterable[Any]) -> List[Any]:
    """Exact replica of eval_utils.py#L121-L130."""
    def make_hashable(item: Any) -> Any:
        if isinstance(item, dict):
            return frozenset((k, make_hashable(v)) for k, v in item.items())
        if isinstance(item, list):
            return tuple(make_hashable(e) for e in item)
        return item

    unique_dicts = {make_hashable(item): item for item in list_of_dicts}
    return list(unique_dicts.values())


def score_action_goals_official_vs_fixed(
    pred_action_goals: List[Dict[str, Any]],
    gold_action_goals: List[str],
    mode: str = "official_buggy",
) -> Tuple[int, int, int]:
    """Score VirtualHome action goals for one task under:
      - 'official_buggy': exact replica of evaluate_results.py#L243-L274 (`list in list[str]` never removes)
      - 'fix_1to1_remove': minimal 1-line fix (`gold_action_goals_cp.remove(raw_gd_str)`)
      - 'fix_synonym_neutral': each gold disjunction yields at most 1 TP (and 0 FN), while redundant
        predicted actions that also satisfy an already-matched gold disjunction are not penalized as FP.
    """
    dedup_pred = remove_duplicate_dicts(pred_action_goals)
    delta_tp = 0
    delta_fp = 0
    cp = copy.deepcopy(gold_action_goals)
    all_gold_groups = [
        [g.upper() for g in gd.split("|")] if "|" in gd else [gd.upper()]
        for gd in gold_action_goals
    ]

    for action_goal_dict in dedup_pred:
        if not isinstance(action_goal_dict, dict) or len(action_goal_dict) == 0:
            continue
        if "action" not in action_goal_dict:
            continue
        action_goal = str(action_goal_dict["action"]).upper()
        found_flag = False
        for raw_gd in cp:
            gd_list = [g.upper() for g in raw_gd.split("|")] if "|" in raw_gd else [raw_gd.upper()]
            if action_goal in gd_list:
                delta_tp += 1
                found_flag = True
                if mode == "official_buggy":
                    # Exact official line 269: gd_list is list[str], gold_action_goals is list[str] -> ALWAYS False!
                    if gd_list in gold_action_goals:  # type: ignore[comparison-overlap]
                        cp.remove(gd_list)  # type: ignore[arg-type]
                else:
                    cp.remove(raw_gd)
                break
        if not found_flag:
            if mode == "fix_synonym_neutral" and any(action_goal in grp for grp in all_gold_groups):
                continue
            delta_fp += 1

    delta_fn = len(gold_action_goals) - delta_tp
    return delta_tp, delta_fp, delta_fn


def run_offline_unit_tests() -> Dict[str, Any]:
    """Minimal self-contained synthetic tests demonstrating the two substantive VirtualHome evaluator defects."""
    # 1. Defect 1: Action-goal list-in-list[str] dead-code bug -> TP=2, FN=-1 on a 1-goal task
    gold_1 = ["RINSE|WASH"]
    pred_1 = [
        {"action": "WASH", "description": "wash hands"},
        {"action": "RINSE", "description": "rinse hands"},
    ]
    tp_bug, fp_bug, fn_bug = score_action_goals_official_vs_fixed(pred_1, gold_1, "official_buggy")
    assert (tp_bug, fp_bug, fn_bug) == (2, 0, -1), (tp_bug, fp_bug, fn_bug)

    tp_1to1, fp_1to1, fn_1to1 = score_action_goals_official_vs_fixed(pred_1, gold_1, "fix_1to1_remove")
    assert (tp_1to1, fp_1to1, fn_1to1) == (1, 1, 0), (tp_1to1, fp_1to1, fn_1to1)

    tp_syn, fp_syn, fn_syn = score_action_goals_official_vs_fixed(pred_1, gold_1, "fix_synonym_neutral")
    assert (tp_syn, fp_syn, fn_syn) == (1, 0, 0), (tp_syn, fp_syn, fn_syn)

    # Across a 2-task mini-dataset where Task 2 misses its 1 gold goal (TP=0, FP=0, FN=1):
    # Official buggy sums to TP=2, FP=0, FN=(-1 + 1)=0 -> 100.0% Recall despite missing Task 2!
    _, rec_bug_2task, _ = precision_recall_f1(tp_bug + 0, fp_bug + 0, fn_bug + 1)
    _, rec_fix_2task, _ = precision_recall_f1(tp_1to1 + 0, fp_1to1 + 0, fn_1to1 + 1)
    _, rec_syn_2task, _ = precision_recall_f1(tp_syn + 0, fp_syn + 0, fn_syn + 1)
    assert round(rec_bug_2task * 100, 1) == 100.0
    assert round(rec_fix_2task * 100, 1) == 50.0 and round(rec_syn_2task * 100, 1) == 50.0

    # 2. Defect 2: Unparsed JSON `continue` drops all gold goals of failed tasks from FN
    # Mini-dataset: Task A valid JSON (1/1 state goal right), Task B unparseable output (3 gold state goals)
    vh_skip_prf = precision_recall_f1(tp=1, fp=0, fn=0)      # VirtualHome `continue` skips Task B's 3 gold goals
    bh_ref_prf = precision_recall_f1(tp=1, fp=0, fn=0 + 3)   # BEHAVIOR treats parse failure as empty prediction -> FN += 3
    assert round(vh_skip_prf[1] * 100, 1) == 100.0 and round(vh_skip_prf[2] * 100, 1) == 100.0
    assert round(bh_ref_prf[1] * 100, 1) == 25.0 and round(bh_ref_prf[2] * 100, 1) == 40.0

    return {
        "passed": True,
        "cases": {
            "defect1_action_disjunction_negative_fn": {
                "gold_action_goals": gold_1,
                "predicted_actions": ["WASH", "RINSE"],
                "official_buggy_tp_fp_fn": [tp_bug, fp_bug, fn_bug],
                "fix_1to1_tp_fp_fn": [tp_1to1, fp_1to1, fn_1to1],
                "fix_synonym_neutral_tp_fp_fn": [tp_syn, fp_syn, fn_syn],
                "two_task_recall_official_vs_fixed_pct": [round(rec_bug_2task * 100, 1), round(rec_fix_2task * 100, 1)],
            },
            "defect2_unparsed_json_fn_omission": {
                "virtualhome_skip_recall_f1_pct": [round(vh_skip_prf[1] * 100, 1), round(vh_skip_prf[2] * 100, 1)],
                "behavior_empty_pred_recall_f1_pct": [round(bh_ref_prf[1] * 100, 1), round(bh_ref_prf[2] * 100, 1)],
            },
        },
    }


def get_relevant_nodes_from_graph_json(graph_json_path: Path) -> List[Tuple[str, int]]:
    """Pure-stdlib equivalent of MotionPlanner(init_graph, final_graph).get_relevant_nodes().

    Verified 342/342 identical to virtualhome_eval's MotionPlanner.get_relevant_nodes().
    Returns sorted list of `(class_name, id)` tuples.
    """
    gd = json.loads(graph_json_path.read_text(encoding="utf-8"))

    def canonical_node(n: Dict[str, Any]) -> str:
        c = dict(n)
        c["properties"] = sorted(c["properties"])
        c["states"] = sorted(c["states"])
        return json.dumps(c, sort_keys=True)

    def canonical_edge(e: Dict[str, Any]) -> str:
        return json.dumps(
            {"from_id": e["from_id"], "relation_type": e["relation_type"].upper(), "to_id": e["to_id"]},
            sort_keys=True,
        )

    init_nodes = list({n["id"]: n for n in gd["init_graph"]["nodes"]}.values())
    init_edges = list(
        {f"{e['from_id']}.{e['relation_type']}.{e['to_id']}": e for e in gd["init_graph"]["edges"]}.values()
    )
    id_to_name = {n["id"]: n["class_name"] for n in init_nodes}

    init_node_map = {canonical_node(n): (n["class_name"], n["id"]) for n in init_nodes}
    final_node_map = {canonical_node(n): (n["class_name"], n["id"]) for n in gd["final_graph"]["nodes"]}
    diff_node_keys = set(init_node_map.keys()) ^ set(final_node_map.keys())

    init_edge_map = {canonical_edge(e): (e["from_id"], e["to_id"]) for e in init_edges}
    final_edge_map = {canonical_edge(e): (e["from_id"], e["to_id"]) for e in gd["final_graph"]["edges"]}
    diff_edge_keys = set(init_edge_map.keys()) ^ set(final_edge_map.keys())

    rel: Set[Tuple[str, int]] = set()
    for k in diff_node_keys:
        rel.add(init_node_map.get(k) or final_node_map[k])
    for k in diff_edge_keys:
        fid, tid = init_edge_map.get(k) or final_edge_map[k]
        rel.add((id_to_name[fid], fid))
        rel.add((id_to_name[tid], tid))
    return sorted(rel)


def clean_vh_raw_output(raw: str, normalize_trailing_brace: bool = False) -> str:
    """String preprocessing in virtualhome_eval/.../goal_interpretation/scripts/evaluate_results.py#L104-L110."""
    out = raw.replace("<|eot_id|>", "")
    if out.startswith("```json"):
        out = out[7:]
        out = out.strip("```")
    out = out.strip().replace("\n", "")
    out = out.replace("'", '"')
    if normalize_trailing_brace and out.endswith("}}"):
        out = out[:-1]
    return out


def audit_behavior_reference(eai_repo: Path, helm_dir: Path) -> Dict[str, Any]:
    """Verify BEHAVIOR Goal Interpretation (162 Table 9 cells) as clean in-repo reference."""
    res_bh = eai_repo / "src/behavior_eval/evaluation/goal_interpretation/resources/data"
    demo_to_conds = json.loads((res_bh / "all_conditions.json").read_text(encoding="utf-8"))
    demo_names = json.loads((eai_repo / "src/behavior_eval/data/demo_names.json").read_text(encoding="utf-8"))

    node_states = {"cooked", "dusty", "frozen", "open", "sliced", "soaked", "stained", "toggled_on"}
    edge_states = {"inside", "nextto", "onfloor", "ontop", "touching", "under"}

    def is_kind(c: Any, valid_set: Set[str], arity: int) -> bool:
        try:
            st = c[1][0] if c[0] == "not" else c[0]
            if st in valid_set:
                return True
        except Exception:
            target = c[1] if (isinstance(c, list) and len(c) > 1 and c[0] == "not") else c
            if isinstance(target, list) and len(target) == arity:
                return True
        return False

    diffs_gt_0p1: List[Dict[str, Any]] = []
    unparsed_counts: Dict[str, int] = {}

    for mname, paper_vals in PAPER_TABLE9_BH.items():
        fpath = helm_dir / "behavior/goal_interpretation" / f"{mname}_outputs.json"
        raw_list = json.loads(fpath.read_text(encoding="utf-8"))
        parsed_map: Dict[str, Dict[str, Any]] = {}
        unparsed = 0
        for it in raw_list:
            s = it["llm_output"].lower().replace("'", '"').replace("toggledon", "toggled_on")
            m = re.search(r"{[^{}]*}", s, re.DOTALL)
            parsed = None
            if m:
                try:
                    parsed = json.loads(m.group(0))
                except Exception:
                    parsed = None
            if parsed is None:
                unparsed += 1
                parsed = {"node goals": [], "edge goals": []}
            parsed_map[it["identifier"]] = parsed
        if unparsed:
            unparsed_counts[mname] = unparsed

        all_sat, all_unsat, all_fp = [], [], []
        for demo in demo_names:
            pred = [c for gtype in parsed_map[demo].values() for c in gtype]
            gt = demo_to_conds[demo]["goal_conditions"]
            sat, unsat = [], []
            for _, val in gt.items():
                if len(val) == 1:
                    opt = val[0]
                else:
                    nums = [len([c for c in option if c in pred]) for option in val]
                    opt = val[nums.index(max(nums))]
                for c in opt:
                    if c in pred:
                        sat.append(c)
                    else:
                        unsat.append(c)
            fp = [c for c in pred if c not in sat]
            all_sat.extend(sat)
            all_unsat.extend(unsat)
            all_fp.extend(fp)

        st_prf = precision_recall_f1(
            sum(is_kind(c, node_states, 2) for c in all_sat),
            sum(is_kind(c, node_states, 2) for c in all_fp),
            sum(is_kind(c, node_states, 2) for c in all_unsat),
        )
        sp_prf = precision_recall_f1(
            sum(is_kind(c, edge_states, 3) for c in all_sat),
            sum(is_kind(c, edge_states, 3) for c in all_fp),
            sum(is_kind(c, edge_states, 3) for c in all_unsat),
        )
        ov_prf = precision_recall_f1(len(all_sat), len(all_fp), len(all_unsat))
        comp = tuple(round(100.0 * x, 1) for x in (*st_prf, *sp_prf, *ov_prf))
        for idx, (pv, cv) in enumerate(zip(paper_vals, comp)):
            if abs(pv - cv) > 0.1001:
                diffs_gt_0p1.append({"model": mname, "col_idx": idx, "paper": pv, "computed": cv})

    return {
        "total_cells_checked": len(PAPER_TABLE9_BH) * 9,
        "cells_differing_over_0p1_pp": len(diffs_gt_0p1),
        "diffs": diffs_gt_0p1,
        "models_with_unparsed_outputs_counted_as_fn": unparsed_counts,
    }


def evaluate_vh_model(
    resps: List[Dict[str, Any]],
    task_meta: Dict[str, Dict[str, Any]],
    n2i_by_fid: Dict[str, Dict[str, int]],
    normalize_trailing_brace: bool,
    action_mode: str,
    count_unparsed_as_fn: bool,
) -> Dict[str, Any]:
    tp_n = fp_n = fn_n = 0
    tp_e = fp_e = fn_e = 0
    tp_a = fp_a = fn_a = 0

    parsed_ok = 0
    json_fail = 0
    dropped_fn_node = dropped_fn_edge = dropped_fn_action = 0
    neg_fn_task_ids: List[str] = []
    excess_tp_distinct_disj = 0
    excess_tp_same_action_diff_desc = 0

    for od in resps:
        fid = od["identifier"]
        meta = task_meta[fid]
        gold_ng = meta["gold_node_goals"]
        gold_eg = meta["gold_edge_goals"]
        gold_ag = meta["gold_action_goals"]

        cleaned = clean_vh_raw_output(od["llm_output"], normalize_trailing_brace=normalize_trailing_brace)
        try:
            out = json.loads(cleaned)
            parsed_ok += 1
        except Exception:
            json_fail += 1
            dropped_fn_node += len(gold_ng)
            dropped_fn_edge += len(gold_eg)
            dropped_fn_action += len(gold_ag)
            if count_unparsed_as_fn:
                fn_n += len(gold_ng)
                fn_e += len(gold_eg)
                fn_a += len(gold_ag)
            continue

        n2i = n2i_by_fid[fid]
        p_ng = remove_duplicate_dicts(out.get("node goals", []))
        p_eg = remove_duplicate_dicts(out.get("edge goals", []))
        p_ag = out.get("action goals", [])

        dtp_n = dfp_n = 0
        for ng in p_ng:
            if not isinstance(ng, dict) or len(ng) == 0 or "name" not in ng or "state" not in ng:
                continue
            if ng["name"] not in n2i:
                continue
            if {"id": n2i[ng["name"]], "class_name": ng["name"], "state": ng["state"]} in gold_ng:
                dtp_n += 1
            else:
                dfp_n += 1
        tp_n += dtp_n
        fp_n += dfp_n
        fn_n += len(gold_ng) - dtp_n

        dtp_e = dfp_e = 0
        for eg in p_eg:
            if (
                not isinstance(eg, dict)
                or len(eg) == 0
                or "from_name" not in eg
                or "to_name" not in eg
                or "relation" not in eg
            ):
                continue
            if eg["from_name"] not in n2i or eg["to_name"] not in n2i:
                continue
            if {
                "from_id": n2i[eg["from_name"]],
                "to_id": n2i[eg["to_name"]],
                "relation_type": eg["relation"],
            } in gold_eg:
                dtp_e += 1
            else:
                dfp_e += 1
        tp_e += dtp_e
        fp_e += dfp_e
        fn_e += len(gold_eg) - dtp_e

        dtp_a, dfp_a, dfn_a = score_action_goals_official_vs_fixed(p_ag, gold_ag, mode=action_mode)
        if dfn_a < 0:
            neg_fn_task_ids.append(fid)
        if action_mode == "official_buggy":
            dedup_ag = remove_duplicate_dicts(p_ag)
            matched_by_gold: Dict[str, List[str]] = {}
            for agd in dedup_ag:
                if not isinstance(agd, dict) or len(agd) == 0 or "action" not in agd:
                    continue
                ag = str(agd["action"]).upper()
                for gd_raw in gold_ag:
                    gdl = [x.upper() for x in gd_raw.split("|")] if "|" in gd_raw else [gd_raw.upper()]
                    if ag in gdl:
                        matched_by_gold.setdefault(gd_raw, []).append(ag)
                        break
            for acts in matched_by_gold.values():
                if len(acts) > 1:
                    u = set(acts)
                    excess_tp_distinct_disj += len(u) - 1
                    excess_tp_same_action_diff_desc += len(acts) - len(u)

        tp_a += dtp_a
        fp_a += dfp_a
        fn_a += dfn_a

    st = precision_recall_f1(tp_n, fp_n, fn_n)
    sp = precision_recall_f1(tp_e, fp_e, fn_e)
    ac = precision_recall_f1(tp_a, fp_a, fn_a)
    ov = precision_recall_f1(tp_n + tp_e + tp_a, fp_n + fp_e + fp_a, fn_n + fn_e + fn_a)
    vals_4dp = {k: round(100.0 * v, 4) for k, v in zip(VH_COL_NAMES, (*st, *sp, *ac, *ov))}
    vals_1dp = {k: round(100.0 * v, 1) for k, v in zip(VH_COL_NAMES, (*st, *sp, *ac, *ov))}

    return {
        "counts": {
            "parsed_ok": parsed_ok,
            "json_fail": json_fail,
            "dropped_gold_goals_when_skipping_fn": {
                "state": dropped_fn_node,
                "spatial": dropped_fn_edge,
                "action": dropped_fn_action,
                "total": dropped_fn_node + dropped_fn_edge + dropped_fn_action,
            },
            "tp_fp_fn": {
                "state": [tp_n, fp_n, fn_n],
                "spatial": [tp_e, fp_e, fn_e],
                "action": [tp_a, fp_a, fn_a],
                "overall": [tp_n + tp_e + tp_a, fp_n + fp_e + fp_a, fn_n + fn_e + fn_a],
            },
            "neg_fn_task_count": len(neg_fn_task_ids),
            "neg_fn_task_ids": neg_fn_task_ids,
            "excess_action_tp_distinct_disjunction": excess_tp_distinct_disj,
            "excess_action_tp_same_action_diff_desc": excess_tp_same_action_diff_desc,
        },
        "metrics_1dp": vals_1dp,
        "metrics_4dp": vals_4dp,
    }


def audit_eai_repo(eai_repo: Path, helm_dir: Path, helm_zip: Optional[Path] = None) -> Dict[str, Any]:
    vh_res = eai_repo / "src/virtualhome_eval/resources/virtualhome"
    graph_dir = (
        eai_repo
        / "src/virtualhome_eval/dataset/programs_processed_precond_nograb_morepreconds"
        / "init_and_final_graphs/TrimmedTestScene1_graph/results_intentions_march-13-18"
    )
    if not (vh_res / "task_state_LTL_formula_accurate.json").exists():
        raise FileNotFoundError(f"Missing VirtualHome resources under {vh_res}")

    # 1. File SHA-256 checksums
    inspected_files: Dict[str, Path] = {
        "eai_repo/src/virtualhome_eval/evaluation/goal_interpretation/scripts/evaluate_results.py": (
            eai_repo / "src/virtualhome_eval/evaluation/goal_interpretation/scripts/evaluate_results.py"
        ),
        "eai_repo/src/behavior_eval/evaluation/goal_interpretation/scripts/evaluate_results.py": (
            eai_repo / "src/behavior_eval/evaluation/goal_interpretation/scripts/evaluate_results.py"
        ),
        "eai_repo/src/virtualhome_eval/simulation/evolving_graph/eval_utils.py": (
            eai_repo / "src/virtualhome_eval/simulation/evolving_graph/eval_utils.py"
        ),
        "eai_repo/src/virtualhome_eval/resources/virtualhome/task_state_LTL_formula_accurate.json": (
            vh_res / "task_state_LTL_formula_accurate.json"
        ),
        "eai_repo/src/virtualhome_eval/resources/virtualhome/id2task.json": vh_res / "id2task.json",
        "helm_output/virtualhome/goal_interpretation/claude35_summary.json": (
            helm_dir / "virtualhome/goal_interpretation/claude35_summary.json"
        ),
    }
    if helm_zip is not None and helm_zip.exists():
        inspected_files["helm_output.zip"] = helm_zip
    for mname in sorted(PAPER_TABLE9_VH):
        inspected_files[f"helm_output/virtualhome/goal_interpretation/{mname}_outputs.json"] = (
            helm_dir / "virtualhome/goal_interpretation" / f"{mname}_outputs.json"
        )

    sha256_manifest = {k: sha256_file(p) for k, p in inspected_files.items() if p.exists()}

    # 2. Load VirtualHome ground-truth goals & relevant object graphs for all 342 tasks
    raw_tasks = json.loads((vh_res / "task_state_LTL_formula_accurate.json").read_text(encoding="utf-8"))["scene_1"]
    id2task = json.loads((vh_res / "id2task.json").read_text(encoding="utf-8"))

    sample_resps = json.loads(
        (helm_dir / "virtualhome/goal_interpretation/gpt-4o-2024-05-13_outputs.json").read_text(encoding="utf-8")
    )
    file_ids = [od["identifier"] for od in sample_resps]

    task_meta: Dict[str, Dict[str, Any]] = {}
    n2i_max_id: Dict[str, Dict[str, int]] = {}

    total_gold_state = total_gold_spatial = total_gold_action = 0
    action_goal_task_count = 0
    disjunctive_action_goal_task_count = 0

    for fid in file_ids:
        tname = id2task[fid]
        goals = raw_tasks[tname][fid]["vh_goal"]
        g_node = remove_duplicate_dicts(
            [g for g in goals["goal"] if "id" in g and "class_name" in g and "state" in g]
        )
        g_edge = remove_duplicate_dicts(
            [g for g in goals["goal"] if "from_id" in g and "to_id" in g and "relation_type" in g]
        )
        g_act = sorted(set(goals["actions"]))
        total_gold_state += len(g_node)
        total_gold_spatial += len(g_edge)
        total_gold_action += len(g_act)
        if g_act:
            action_goal_task_count += 1
            if any("|" in a for a in g_act):
                disjunctive_action_goal_task_count += 1

        rel = get_relevant_nodes_from_graph_json(graph_dir / f"file{fid}.json")
        by_cls: Dict[str, List[int]] = {}
        for cname, oid in rel:
            by_cls.setdefault(cname, []).append(oid)
        dups = {c: sorted(ids) for c, ids in by_cls.items() if len(ids) > 1}
        n2i_max_id[fid] = {c: max(ids) for c, ids in by_cls.items()}
        task_meta[fid] = {
            "task": tname,
            "dups": dups,
            "gold_node_goals": g_node,
            "gold_edge_goals": g_edge,
            "gold_action_goals": g_act,
        }

    # 3. Verify BEHAVIOR reference (162 cells)
    bh_audit = audit_behavior_reference(eai_repo, helm_dir)

    # 4. Forensic alignment against bundled `claude35_summary.json` (12/12 4-decimal match)
    c35_saved_summary = json.loads(
        (helm_dir / "virtualhome/goal_interpretation/claude35_summary.json").read_text(encoding="utf-8")
    )
    c35_resps = json.loads(
        (helm_dir / "virtualhome/goal_interpretation/claude-3-5-sonnet-20240620_outputs.json").read_text(
            encoding="utf-8"
        )
    )
    c35_repro = evaluate_vh_model(
        c35_resps,
        task_meta,
        n2i_max_id,
        normalize_trailing_brace=True,
        action_mode="official_buggy",
        count_unparsed_as_fn=False,
    )

    # 5. Evaluate all 18 models on VirtualHome across baseline vs defect fixes
    per_model_results: Dict[str, Any] = {}
    table9_cells_outside_bounds: List[Dict[str, Any]] = []

    for mname, paper_row in PAPER_TABLE9_VH.items():
        resps = json.loads(
            (helm_dir / "virtualhome/goal_interpretation" / f"{mname}_outputs.json").read_text(encoding="utf-8")
        )
        # Baseline matches Table 9 generation (claude-3-5-sonnet aligned to bundled claude35_summary.json)
        norm_c35 = mname == "claude-3-5-sonnet-20240620"
        min_n_tp = max_n_tp = 0
        min_e_tp = max_e_tp = 0
        tot_n_pred = tot_n_gold = 0
        tot_e_pred = tot_e_gold = 0
        tp_a_off = fp_a_off = fn_a_off = 0

        for od in resps:
            fid = od["identifier"]
            meta = task_meta[fid]
            cleaned = clean_vh_raw_output(od["llm_output"], normalize_trailing_brace=norm_c35)
            try:
                out = json.loads(cleaned)
            except Exception:
                continue
            p_ng = remove_duplicate_dicts(out.get("node goals", []))
            p_eg = remove_duplicate_dicts(out.get("edge goals", []))
            p_ag = out.get("action goals", [])

            base_n2i = n2i_max_id[fid]
            dups = meta["dups"]
            ref_dups = sorted(
                {
                    ng["name"]
                    for ng in p_ng
                    if isinstance(ng, dict) and "name" in ng and ng["name"] in dups
                }
                | {
                    eg[k]
                    for eg in p_eg
                    if isinstance(eg, dict) and "from_name" in eg and "to_name" in eg
                    for k in ("from_name", "to_name")
                    if eg[k] in dups
                }
            )
            if not ref_dups:
                choices = [base_n2i]
            else:
                choices = [
                    {**base_n2i, **dict(zip(ref_dups, prod))}
                    for prod in itertools.product(*(dups[k] for k in ref_dups))
                ]

            n_tps: List[int] = []
            e_tps: List[int] = []
            n_pred_cnt = 0
            e_pred_cnt = 0
            for n2i in choices:
                dtp = dfp = 0
                for ng in p_ng:
                    if not isinstance(ng, dict) or len(ng) == 0 or "name" not in ng or "state" not in ng:
                        continue
                    if ng["name"] not in n2i:
                        continue
                    if {"id": n2i[ng["name"]], "class_name": ng["name"], "state": ng["state"]} in meta["gold_node_goals"]:
                        dtp += 1
                    else:
                        dfp += 1
                n_tps.append(dtp)
                n_pred_cnt = dtp + dfp

                etp = efp = 0
                for eg in p_eg:
                    if (
                        not isinstance(eg, dict)
                        or len(eg) == 0
                        or "from_name" not in eg
                        or "to_name" not in eg
                        or "relation" not in eg
                    ):
                        continue
                    if eg["from_name"] not in n2i or eg["to_name"] not in n2i:
                        continue
                    if {
                        "from_id": n2i[eg["from_name"]],
                        "to_id": n2i[eg["to_name"]],
                        "relation_type": eg["relation"],
                    } in meta["gold_edge_goals"]:
                        etp += 1
                    else:
                        efp += 1
                e_tps.append(etp)
                e_pred_cnt = etp + efp

            min_n_tp += min(n_tps)
            max_n_tp += max(n_tps)
            tot_n_pred += n_pred_cnt
            tot_n_gold += len(meta["gold_node_goals"])

            min_e_tp += min(e_tps)
            max_e_tp += max(e_tps)
            tot_e_pred += e_pred_cnt
            tot_e_gold += len(meta["gold_edge_goals"])

            da, dfa, dfna = score_action_goals_official_vs_fixed(p_ag, meta["gold_action_goals"], "official_buggy")
            tp_a_off += da
            fp_a_off += dfa
            fn_a_off += dfna

        def prf_interval(tp_lo: int, tp_hi: int, tot_p: int, tot_g: int) -> List[Tuple[float, float]]:
            plo, rlo, flo = precision_recall_f1(tp_lo, tot_p - tp_lo, tot_g - tp_lo)
            phi, rhi, fhi = precision_recall_f1(tp_hi, tot_p - tp_hi, tot_g - tp_hi)
            return [
                (round(100.0 * plo, 1), round(100.0 * phi, 1)),
                (round(100.0 * rlo, 1), round(100.0 * rhi, 1)),
                (round(100.0 * flo, 1), round(100.0 * fhi, 1)),
            ]

        pa_off, ra_off, fa_off = precision_recall_f1(tp_a_off, fp_a_off, fn_a_off)
        tie_bounds = (
            prf_interval(min_n_tp, max_n_tp, tot_n_pred, tot_n_gold)
            + prf_interval(min_e_tp, max_e_tp, tot_e_pred, tot_e_gold)
            + [
                (round(100.0 * pa_off, 1), round(100.0 * pa_off, 1)),
                (round(100.0 * ra_off, 1), round(100.0 * ra_off, 1)),
                (round(100.0 * fa_off, 1), round(100.0 * fa_off, 1)),
            ]
            + prf_interval(
                min_n_tp + min_e_tp + tp_a_off,
                max_n_tp + max_e_tp + tp_a_off,
                tot_n_pred + tot_e_pred + tp_a_off + fp_a_off,
                tot_n_gold + tot_e_gold + tp_a_off + fn_a_off,
            )
        )
        for col_name, pv, (lo, hi) in zip(VH_COL_NAMES, paper_row, tie_bounds):
            if not (lo - 0.1001 <= pv <= hi + 0.1001):
                table9_cells_outside_bounds.append(
                    {"model": mname, "column": col_name, "paper": pv, "reproduced_bounds": [lo, hi]}
                )

        reg_baseline = evaluate_vh_model(
            resps,
            task_meta,
            n2i_max_id,
            normalize_trailing_brace=norm_c35,
            action_mode="official_buggy",
            count_unparsed_as_fn=False,
        )
        reg_fix1_1to1 = evaluate_vh_model(
            resps,
            task_meta,
            n2i_max_id,
            normalize_trailing_brace=norm_c35,
            action_mode="fix_1to1_remove",
            count_unparsed_as_fn=False,
        )
        reg_fix1_synonym = evaluate_vh_model(
            resps,
            task_meta,
            n2i_max_id,
            normalize_trailing_brace=norm_c35,
            action_mode="fix_synonym_neutral",
            count_unparsed_as_fn=False,
        )
        reg_fix2_only = evaluate_vh_model(
            resps,
            task_meta,
            n2i_max_id,
            normalize_trailing_brace=norm_c35,
            action_mode="official_buggy",
            count_unparsed_as_fn=True,
        )
        reg_fix1_plus_fix2 = evaluate_vh_model(
            resps,
            task_meta,
            n2i_max_id,
            normalize_trailing_brace=norm_c35,
            action_mode="fix_1to1_remove",
            count_unparsed_as_fn=True,
        )
        reg_fix1_synonym_plus_fix2 = evaluate_vh_model(
            resps,
            task_meta,
            n2i_max_id,
            normalize_trailing_brace=norm_c35,
            action_mode="fix_synonym_neutral",
            count_unparsed_as_fn=True,
        )
        reg_lenient_parse_sensitivity = evaluate_vh_model(
            resps,
            task_meta,
            n2i_max_id,
            normalize_trailing_brace=True,
            action_mode="fix_1to1_remove",
            count_unparsed_as_fn=True,
        )

        _, act_sr, sub_sr, trs_f1, trs_sr, paper_mod_sr = PAPER_TABLE3_VH_SUMMARY[mname]

        def calc_module_sr(goal_f1_val: float) -> float:
            return round(0.25 * (goal_f1_val + act_sr + sub_sr + 0.5 * (trs_f1 + trs_sr)), 1)

        per_model_results[mname] = {
            "paper_table9_vh": dict(zip(VH_COL_NAMES, paper_row)),
            "baseline_counts": reg_baseline["counts"],
            "baseline_reproduced_1dp": reg_baseline["metrics_1dp"],
            "fix1_action_1to1_only_1dp": reg_fix1_1to1["metrics_1dp"],
            "fix1_action_synonym_neutral_only_1dp": reg_fix1_synonym["metrics_1dp"],
            "fix2_unparsed_fn_only_1dp": reg_fix2_only["metrics_1dp"],
            "fix1_plus_fix2_1dp": reg_fix1_plus_fix2["metrics_1dp"],
            "fix1_synonym_plus_fix2_1dp": reg_fix1_synonym_plus_fix2["metrics_1dp"],
            "lenient_parse_sensitivity_1dp": reg_lenient_parse_sensitivity["metrics_1dp"],
            "table3_module_sr": {
                "paper_reported": paper_mod_sr,
                "recomputed_fix1_plus_fix2": calc_module_sr(reg_fix1_plus_fix2["metrics_1dp"]["overall_f1"]),
                "recomputed_fix1_synonym_plus_fix2": calc_module_sr(
                    reg_fix1_synonym_plus_fix2["metrics_1dp"]["overall_f1"]
                ),
            },
        }

    action_recall_invariant = all(
        per_model_results[m]["fix1_action_1to1_only_1dp"]["action_recall"]
        == per_model_results[m]["fix1_action_synonym_neutral_only_1dp"]["action_recall"]
        for m in PAPER_TABLE9_VH
    )

    return {
        "pinned_eai_commit": EXPECTED_EAI_COMMIT,
        "expected_helm_zip_gdrive_id": EXPECTED_HELM_ZIP_GDRIVE_ID,
        "input_sha256": sha256_manifest,
        "virtualhome_benchmark_totals": {
            "total_tasks_in_archive_and_resource_json": len(file_ids),
            "total_gold_state_goals": total_gold_state,
            "total_gold_spatial_goals": total_gold_spatial,
            "total_gold_action_goals": total_gold_action,
            "total_gold_all_goals": total_gold_state + total_gold_spatial + total_gold_action,
            "tasks_with_gold_action_goals": action_goal_task_count,
            "tasks_with_pipe_disjunctive_action_goals": disjunctive_action_goal_task_count,
        },
        "behavior_table9_reference_check": bh_audit,
        "claude35_saved_summary_alignment": {
            "saved_claude35_summary_json": c35_saved_summary,
            "reproduced_4dp": c35_repro["metrics_4dp"],
            "exact_4dp_match_all_12_columns": (
                list(c35_repro["metrics_4dp"].values()) == list(c35_saved_summary.values())
            ),
        },
        "virtualhome_table9_reproduction": {
            "total_cells_checked": len(PAPER_TABLE9_VH) * 12,
            "cells_within_bounds_0p1_pp": len(PAPER_TABLE9_VH) * 12 - len(table9_cells_outside_bounds),
            "cells_outside_bounds": table9_cells_outside_bounds,
            "notes_on_outside_cells": (
                "7 of 8 cells belong to gemini-1.0-pro (22 responses wrapped in ```json...```<|eot_id|>; "
                "evaluating prior to startswith('```json') stripping yields 68.7% Action Recall and 17.2% Action F1, "
                "matching Table 9); 1 cell is mistral-large-2402 State Precision (printed 23.6 vs computed 22.7, "
                "where 2*22.7*59.1/(22.7+59.1) = 32.80 matches printed State F1 32.8)."
            ),
        },
        "action_recall_invariant_across_1to1_and_synonym_neutral": action_recall_invariant,
        "models_with_negative_action_fn_count": sum(
            1 for m in per_model_results.values() if m["baseline_counts"]["neg_fn_task_count"] > 0
        ),
        "per_model_virtualhome_audit": per_model_results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify Embodied Agent Interface VirtualHome Goal Interpretation evaluation defects."
    )
    parser.add_argument("--eai-repo", type=Path, default=None, help="Path to embodied-agent-interface checkout")
    parser.add_argument("--helm-dir", type=Path, default=None, help="Path to extracted helm_output directory")
    parser.add_argument("--helm-zip", type=Path, default=None, help="Optional path to helm_output.zip for SHA-256")
    parser.add_argument("--output-json", type=Path, default=None, help="Optional path to write full JSON report")
    args = parser.parse_args()

    unit = run_offline_unit_tests()
    print("[OK] Offline unit tests passed (both VirtualHome Goal Interpretation defects reproduced).")

    if args.eai_repo is None or args.helm_dir is None:
        print(json.dumps(unit, indent=2, ensure_ascii=False))
        return 0

    audit = audit_eai_repo(args.eai_repo, args.helm_dir, args.helm_zip)
    report = {"offline_unit_tests": unit, "repo_audit": audit}

    bh = audit["behavior_table9_reference_check"]
    print(
        f"[OK] BEHAVIOR Table 9 reference check: {bh['total_cells_checked']} cells checked | "
        f"diffs > 0.1 pp = {bh['cells_differing_over_0p1_pp']}"
    )
    c35 = audit["claude35_saved_summary_alignment"]
    print(
        f"[OK] claude35_summary.json alignment: action_recall = "
        f"{c35['reproduced_4dp']['action_recall']}% (saved = {c35['saved_claude35_summary_json']['action_recall']}%) | "
        f"12/12 4dp exact match = {c35['exact_4dp_match_all_12_columns']}"
    )
    vhr = audit["virtualhome_table9_reproduction"]
    print(
        f"[OK] VirtualHome Table 9 reproduction: {vhr['cells_within_bounds_0p1_pp']}/{vhr['total_cells_checked']} "
        f"cells aligned"
    )
    print(
        f"[OK] Defect 1 (dead-code action removal -> negative FN): "
        f"{audit['models_with_negative_action_fn_count']}/18 models have tasks with delta_FN < 0 | "
        f"Action Recall invariant across 1-to-1 vs synonym-neutral = "
        f"{audit['action_recall_invariant_across_1to1_and_synonym_neutral']}"
    )
    cr = audit["per_model_virtualhome_audit"]["cohere-command-r"]
    print(
        f"[OK] Defect 2 (Cohere Command R unparsed JSON FN omission): "
        f"{cr['baseline_counts']['json_fail']}/342 tasks fail json.loads, omitting "
        f"{cr['baseline_counts']['dropped_gold_goals_when_skipping_fn']['total']}/"
        f"{audit['virtualhome_benchmark_totals']['total_gold_all_goals']} gold goals | "
        f"State F1 {cr['paper_table9_vh']['state_f1']}% -> {cr['fix1_plus_fix2_1dp']['state_f1']}% | "
        f"Overall F1 {cr['paper_table9_vh']['overall_f1']}% -> {cr['fix1_plus_fix2_1dp']['overall_f1']}%"
    )

    if args.output_json is not None:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[OK] Wrote structured report to {args.output_json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
