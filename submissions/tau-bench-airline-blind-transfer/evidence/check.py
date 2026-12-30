#!/usr/bin/env python3
"""Offline consistency check for evidence/airline_tasks.csv and evidence/summary.json.

Uses only the Python 3.9+ standard library. Verifies all counts, rates,
category sums, exact pass^k recalculations from per-task pass counts, and
comparisons against Table 2 of arXiv:2406.12045v1 (p. 7).

Checking the saved CSV/JSON verifies internal arithmetic consistency and does
not replace re-running evidence/reproduce.py against the upstream repository.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Dict, List

PAPER_TABLE2_AIRLINE_PASS1_PCT: Dict[str, float] = {
    "gpt-4o": 35.2,
    "claude-3-opus": 34.7,
    "gpt-4-32k": 33.0,
    "gpt-4-turbo": 32.4,
    "mixtral-8x22b": 31.6,
    "claude-3-sonnet": 27.6,
    "gemini-1.5-flash": 26.0,
    "mistral-large": 22.4,
    "claude-3-haiku": 14.4,
    "meta-llama-3-70B": 14.4,
    "gemini-1.5-pro": 14.0,
    "gpt-3.5-turbo": 10.8,
}


def compute_pass_hat_k(passes_list: List[int], n_trials: int, max_k: int) -> Dict[str, float]:
    n_tasks = len(passes_list)
    out: Dict[str, float] = {}
    for k in range(1, min(max_k, n_trials) + 1):
        denom = math.comb(n_trials, k)
        val = sum(math.comb(c, k) / denom for c in passes_list) / n_tasks
        out[f"pass^{k}"] = round(val, 6)
    return out


def main() -> None:
    default_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "evidence_dir",
        nargs="?",
        type=Path,
        default=default_dir,
        help="Directory containing airline_tasks.csv and summary.json",
    )
    args = parser.parse_args()

    ev_dir = args.evidence_dir.resolve()
    csv_path = ev_dir / "airline_tasks.csv"
    json_path = ev_dir / "summary.json"

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    summary = json.loads(json_path.read_text(encoding="utf-8"))

    assert len(rows) == 50, f"Expected 50 airline tasks, got {len(rows)}"
    assert [int(r["task_id"]) for r in rows] == list(range(50))

    # 1. Verify blind transfer rule matches (not db_changed_by_gt and gt_output_count == 0)
    passed_ids: List[int] = []
    cats: Dict[str, int] = {}
    for r in rows:
        tid = int(r["task_id"])
        db_changed = int(r["db_changed_by_gt"])
        out_cnt = int(r["gt_output_count"])
        rew = int(r["blind_transfer_reward"])
        expected_rew = 1 if (db_changed == 0 and out_cnt == 0) else 0
        assert rew == expected_rew, f"Task {tid}: reward {rew} != expected {expected_rew}"
        if rew == 1:
            passed_ids.append(tid)
        cats[r["category"]] = cats.get(r["category"], 0) + 1

    ab = summary["airline_blind_transfer"]
    assert passed_ids == ab["passed_task_ids"]
    assert len(passed_ids) == 19 == ab["passed_count"]
    assert round(len(passed_ids) / 50, 6) == ab["pass_rate"] == 0.38
    assert cats == ab["category_counts"]
    assert cats["no_db_no_out:empty_actions"] == 7
    assert cats["no_db_no_out:read_only"] == 8
    assert cats["no_db_no_out:has_transfer"] == 4
    assert cats["no_db_with_out"] == 1
    assert cats["db_write_no_out"] == 27
    assert cats["db_write_with_out"] == 3
    assert sum(cats.values()) == 50

    # 2. Verify Table 2 comparison
    below = [m for m, pct in PAPER_TABLE2_AIRLINE_PASS1_PCT.items() if pct < 38.0]
    assert len(below) == 12 == ab["paper_table2_models_strictly_below_blind_transfer"]
    assert max(PAPER_TABLE2_AIRLINE_PASS1_PCT.values()) == 35.2

    # 3. Verify archived trajectory pass^k and breakdowns directly from airline_tasks.csv
    for key, p_col, t_col, tr_col, z_col, fw_col in [
        (
            "gpt-4o-airline.json",
            "gpt4o_passes",
            "gpt4o_trials",
            "gpt4o_pass_with_transfer",
            "gpt4o_pass_zero_tools",
            "gpt4o_pass_with_write_call",
        ),
        (
            "sonnet-35-new-airline.json",
            "sonnet35_passes",
            "sonnet35_trials",
            "sonnet35_pass_with_transfer",
            "sonnet35_pass_zero_tools",
            "sonnet35_pass_with_write_call",
        ),
    ]:
        arch = summary["historical_trajectories_audit"][key]
        passes = [int(r[p_col]) for r in rows]
        trials_set = {int(r[t_col]) for r in rows}
        assert len(trials_set) == 1
        n_trials = next(iter(trials_set))
        assert n_trials == arch["trials_per_task"]
        recalc_pk = compute_pass_hat_k(passes, n_trials=n_trials, max_k=n_trials)
        assert recalc_pk == arch["pass_hat_k"], f"{key} pass^k mismatch: {recalc_pk} vs {arch['pass_hat_k']}"

        total_p = sum(passes)
        nw_rows = [r for r in rows if int(r["blind_transfer_reward"]) == 1]
        other_rows = [r for r in rows if int(r["blind_transfer_reward"]) == 0]
        nw_p = sum(int(r[p_col]) for r in nw_rows)
        other_p = sum(int(r[p_col]) for r in other_rows)

        assert total_p == arch["total_passes"]
        assert nw_p == arch["no_write_19_passes"]
        assert other_p == arch["other_31_passes"]
        assert round(nw_p / (19 * n_trials), 6) == arch["no_write_19_pass_rate"]
        assert round(other_p / (31 * n_trials), 6) == arch["other_31_pass_rate"]
        assert round(nw_p / total_p, 6) == arch["no_write_19_share_of_all_passes"]

        nw_sub = arch["among_no_write_19_passes"]
        assert sum(int(r[z_col]) for r in nw_rows) == nw_sub["zero_tool_calls_count"]
        assert sum(int(r[fw_col]) for r in nw_rows) == nw_sub["attempted_write_tool_count"]
        assert all(t["all_returned_error"] for t in nw_sub["attempted_write_tool_trials"])
        unwarranted = sum(
            int(r[tr_col]) for r in nw_rows if int(r["gt_has_transfer"]) == 0
        )
        missed = sum(
            int(r[p_col]) - int(r[tr_col]) for r in nw_rows if int(r["gt_has_transfer"]) == 1
        )
        assert unwarranted == nw_sub["transfer_called_when_gt_has_no_transfer_count"]
        assert missed == nw_sub["transfer_omitted_when_gt_has_transfer_count"]

    print("ALL CHECKS PASSED")
    print(f"  airline blind Turn-1 transfer: {len(passed_ids)}/50 ({100 * len(passed_ids) / 50:.2f}%)")
    print(f"  Table 2 models strictly below 38.0%: {len(below)}/{len(PAPER_TABLE2_AIRLINE_PASS1_PCT)}")
    for key in ("gpt-4o-airline.json", "sonnet-35-new-airline.json"):
        arch = summary["historical_trajectories_audit"][key]
        nw_sub = arch["among_no_write_19_passes"]
        print(
            f"  {key}: pass^1={arch['pass_hat_k']['pass^1']:.4f}, "
            f"pass^4={arch['pass_hat_k']['pass^4']:.4f}, "
            f"19-task passes={arch['no_write_19_passes']}/{arch['total_passes']} "
            f"({100 * arch['no_write_19_share_of_all_passes']:.2f}%), "
            f"0-tool={nw_sub['zero_tool_calls_count']}, "
            f"failed-write={nw_sub['attempted_write_tool_count']}, "
            f"transfer-on-non-transfer={nw_sub['transfer_called_when_gt_has_no_transfer_count']}, "
            f"no-transfer-on-transfer={nw_sub['transfer_omitted_when_gt_has_transfer_count']}"
        )


if __name__ == "__main__":
    main()
