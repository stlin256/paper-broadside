#!/usr/bin/env python3
"""Deterministic verifier for WildBench missing-pairwise reward=0 imputation (arXiv:2406.04770v2).

Original script created for Paper Broadside (code/docs license target: MITNC-1.0 (No Claude)).
Verifies code and data in allenai/WildBench at commit d6b8dcaf377d173d031980f97c16e1a82618c03d
(Apache-2.0).

All runtime checks use explicit raise SystemExit(...) instead of assert so every check
still executes under `python3 -O`.

Usage:
    python3 ./evidence/check_wildbench_missing_pairwise.py          # offline CSV consistency checks only
    python3 ./evidence/check_wildbench_missing_pairwise.py --fetch  # live recompute across all 8 K configs
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

PINNED_SHA = "d6b8dcaf377d173d031980f97c16e1a82618c03d"
BASE_RAW = f"https://raw.githubusercontent.com/allenai/WildBench/{PINNED_SHA}"

ALL_K_VALS = [-1, 100, 300, 500, 1000, 1500, 2000, 3000]
PRESENT_K_VALS = [-1, 500, 1000, 1500]
ABSENT_K_VALS = [100, 300, 2000, 3000]

EXPECTED_UNJUDGED_HEADER = [
    "model",
    "pairwise_present_m1",
    "pairwise_present_1k",
    "task_macro_reward_m1",
    "rank_tmr_m1",
    "rank_avg_m1",
    "reward_score_avg_m1",
    "task_macro_reward_1k",
    "rank_tmr_1k",
    "rank_avg_1k",
    "reward_score_avg_1k",
    "wb_score_task_macro",
    "rank_score_macro",
    "wb_elo",
    "commit_sha",
    "license",
]

EXPECTED_K_HEADER = [
    "K",
    "available_pairwise_files",
    "total_models",
    "missing_all_inputs",
    "zero_reward_models",
    "distinct_reward_ranks",
    "zero_rank_range",
    "commit_sha",
    "license",
]

EXPECTED_K_MAP: dict[int, tuple[str, int, int, int, int, str]] = {
    -1: ("3/3", 61, 12, 12, 61, "25-36"),
    100: ("0/3", 61, 61, 61, 61, "1-61"),
    300: ("0/3", 61, 61, 61, 61, "1-61"),
    500: ("3/3", 61, 12, 12, 61, "23-34"),
    1000: ("3/3", 61, 12, 12, 61, "24-35"),
    1500: ("3/3", 61, 12, 12, 61, "25-36"),
    2000: ("0/3", 61, 61, 61, 61, "1-61"),
    3000: ("0/3", 61, 61, 61, 61, "1-61"),
}

EXPECTED_BELOW_COUNTS: dict[int, tuple[int, int, int]] = {
    -1: (25, 23, 2),
    500: (27, 25, 2),
    1000: (26, 24, 2),
    1500: (25, 23, 2),
}

EXPECTED_MISSING_12 = {
    "gemma-2-9b-it",
    "deepseek-v2-chat-0628",
    "deepseek-v2-coder-0628",
    "Athene-70B",
    "gpt-4o-mini-2024-07-18",
    "Mistral-Large-2",
    "gemma-2-9b-it-DPO",
    "gemma-2-9b-it-SimPO",
    "gemma-2-27b-it@together",
    "Mistral-Nemo-Instruct-2407",
    "Llama-3-Instruct-8B-SimPO-v0.2",
    "gemma-2-2b-it",
}

REFERENCE_MODELS = {
    "gpt-4-turbo-2024-04-09",
    "claude-3-haiku-20240307",
    "Llama-2-70b-chat-hf",
}


def require(cond: bool, msg: str) -> None:
    if not cond:
        raise SystemExit(f"CHECK FAILED: {msg}")


def is_float_str(val: str) -> bool:
    try:
        return math.isfinite(float(val))
    except ValueError:
        return False


def is_int_str(val: str) -> bool:
    try:
        int(val)
        return val.lstrip("-").isdigit()
    except ValueError:
        return False


def fetch_text(rel_path: str, retries: int = 3) -> str:
    url = f"{BASE_RAW}/{rel_path}"
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "python-urllib/check-wildbench"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode("utf-8")
        except (urllib.error.URLError, ssl.SSLError, TimeoutError, OSError) as exc:
            last_err = exc
            if attempt + 1 < retries:
                time.sleep(float(attempt + 1))  # 1.0s, 2.0s backoff
    raise SystemExit(f"CHECK FAILED: failed fetching {url} after {retries} attempts: {last_err}")


def url_is_404(rel_path: str, retries: int = 3) -> bool:
    url = f"{BASE_RAW}/{rel_path}"
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "python-urllib/check-wildbench"}, method="HEAD"
            )
            with urllib.request.urlopen(req, timeout=30):
                return False
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return True
            raise SystemExit(f"CHECK FAILED: unexpected HTTP {exc.code} (expected 404) for {url}")
        except (urllib.error.URLError, ssl.SSLError, TimeoutError, OSError) as exc:
            last_err = exc
            if attempt + 1 < retries:
                time.sleep(float(attempt + 1))  # 1.0s, 2.0s backoff
    raise SystemExit(f"CHECK FAILED: failed HEAD check {url} after {retries} attempts: {last_err}")


def verify_unjudged_csv_offline(csv_path: Path) -> list[dict[str, str]]:
    require(csv_path.is_file(), f"missing CSV file: {csv_path}")
    with csv_path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        require(reader.fieldnames == EXPECTED_UNJUDGED_HEADER, f"unexpected unjudged_models.csv header: {reader.fieldnames}")
        rows = list(reader)

    require(len(rows) == 12, f"expected 12 rows in unjudged_models.csv, got {len(rows)}")
    seen_models: set[str] = set()
    ranks_m1: set[int] = set()
    ranks_1k: set[int] = set()

    for idx, row in enumerate(rows, start=2):
        require(None not in row, f"unjudged_models.csv row {idx} has overflow column(s)")
        for col in EXPECTED_UNJUDGED_HEADER:
            val = row.get(col)
            require(val is not None and val != "", f"unjudged_models.csv row {idx} column {col!r} missing/empty")

        mdl = row["model"]
        require(mdl not in seen_models, f"unjudged_models.csv row {idx} duplicate model {mdl!r}")
        seen_models.add(mdl)

        require(row["pairwise_present_m1"] == "0", f"unjudged_models.csv row {idx} pairwise_present_m1 != 0")
        require(row["pairwise_present_1k"] == "0", f"unjudged_models.csv row {idx} pairwise_present_1k != 0")
        require(is_float_str(row["task_macro_reward_m1"]) and float(row["task_macro_reward_m1"]) == 0.0, f"unjudged_models.csv row {idx} task_macro_reward_m1 != 0.0")
        require(is_float_str(row["task_macro_reward_1k"]) and float(row["task_macro_reward_1k"]) == 0.0, f"unjudged_models.csv row {idx} task_macro_reward_1k != 0.0")
        require(row["rank_tmr_m1"].isdigit() and int(row["rank_tmr_m1"]) > 0, f"unjudged_models.csv row {idx} invalid rank_tmr_m1")
        require(row["rank_tmr_1k"].isdigit() and int(row["rank_tmr_1k"]) > 0, f"unjudged_models.csv row {idx} invalid rank_tmr_1k")
        require(row["rank_score_macro"].isdigit() and int(row["rank_score_macro"]) > 0, f"unjudged_models.csv row {idx} invalid rank_score_macro")

        r_m1, r_1k, r_sm = int(row["rank_tmr_m1"]), int(row["rank_tmr_1k"]), int(row["rank_score_macro"])
        ranks_m1.add(r_m1)
        ranks_1k.add(r_1k)

        for num_col in ("wb_score_task_macro", "wb_elo", "rank_avg_m1", "reward_score_avg_m1", "rank_avg_1k", "reward_score_avg_1k"):
            require(is_float_str(row[num_col]), f"unjudged_models.csv row {idx} invalid float in {num_col}")

        ws = float(row["wb_score_task_macro"])
        require(math.isclose(float(row["rank_avg_m1"]), (r_sm + r_m1) / 2.0, abs_tol=1e-9), f"unjudged_models.csv row {idx} Rank_Avg K=-1 formula mismatch")
        require(math.isclose(float(row["rank_avg_1k"]), (r_sm + r_1k) / 2.0, abs_tol=1e-9), f"unjudged_models.csv row {idx} Rank_Avg K=1000 formula mismatch")
        require(math.isclose(float(row["reward_score_avg_m1"]), (ws + 0.0) / 2.0, abs_tol=1e-9), f"unjudged_models.csv row {idx} RewardScore_Avg K=-1 formula mismatch")
        require(math.isclose(float(row["reward_score_avg_1k"]), (ws + 0.0) / 2.0, abs_tol=1e-9), f"unjudged_models.csv row {idx} RewardScore_Avg K=1000 formula mismatch")
        require(row["commit_sha"] == PINNED_SHA, f"unjudged_models.csv row {idx} unexpected commit_sha")
        require(row["license"] == "Apache-2.0", f"unjudged_models.csv row {idx} unexpected license")

    require(seen_models == EXPECTED_MISSING_12, "unjudged_models.csv model set mismatch vs expected 12 models")
    require(ranks_m1 == set(range(25, 37)), f"unexpected K=-1 rank set: {sorted(ranks_m1)}")
    require(ranks_1k == set(range(24, 36)), f"unexpected K=1000 rank set: {sorted(ranks_1k)}")
    print("- unjudged_models.csv check: 12 rows x 16 cols, 0 empty/None fields, pinned 12-model set OK.")
    return rows


def verify_k_coverage_csv_offline(csv_path: Path) -> list[dict[str, str]]:
    require(csv_path.is_file(), f"missing CSV file: {csv_path}")
    with csv_path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        require(reader.fieldnames == EXPECTED_K_HEADER, f"unexpected k_coverage.csv header: {reader.fieldnames}")
        rows = list(reader)

    require(len(rows) == 8, f"expected 8 rows in k_coverage.csv, got {len(rows)}")
    seen_k: set[int] = set()
    for idx, row in enumerate(rows, start=2):
        require(None not in row, f"k_coverage.csv row {idx} has overflow column(s)")
        for col in EXPECTED_K_HEADER:
            val = row.get(col)
            require(val is not None and val != "", f"k_coverage.csv row {idx} column {col!r} missing/empty")

        require(is_int_str(row["K"]), f"k_coverage.csv row {idx} invalid K")
        k_val = int(row["K"])
        require(k_val not in seen_k, f"k_coverage.csv row {idx} duplicate K={k_val}")
        require(k_val in EXPECTED_K_MAP, f"k_coverage.csv row {idx} unexpected K={k_val}")
        seen_k.add(k_val)

        for int_col in ("total_models", "missing_all_inputs", "zero_reward_models", "distinct_reward_ranks"):
            require(row[int_col].isdigit() and int(row[int_col]) > 0, f"k_coverage.csv row {idx} invalid {int_col}")
        require(row["available_pairwise_files"] in {"0/3", "3/3"}, f"k_coverage.csv row {idx} invalid available_pairwise_files")
        require("-" in row["zero_rank_range"], f"k_coverage.csv row {idx} invalid zero_rank_range")
        lo_s, hi_s = row["zero_rank_range"].split("-", 1)
        require(lo_s.isdigit() and hi_s.isdigit() and 1 <= int(lo_s) <= int(hi_s) <= int(row["total_models"]), f"k_coverage.csv row {idx} bad rank bounds")
        require(row["commit_sha"] == PINNED_SHA, f"k_coverage.csv row {idx} unexpected commit_sha")
        require(row["license"] == "Apache-2.0", f"k_coverage.csv row {idx} unexpected license")

        exp = EXPECTED_K_MAP[k_val]
        got = (
            row["available_pairwise_files"],
            int(row["total_models"]),
            int(row["missing_all_inputs"]),
            int(row["zero_reward_models"]),
            int(row["distinct_reward_ranks"]),
            row["zero_rank_range"],
        )
        require(got == exp, f"k_coverage.csv row {idx} K={k_val} mismatch: got {got}, expected {exp}")

    require(seen_k == set(ALL_K_VALS), f"k_coverage.csv K set mismatch: {sorted(seen_k)}")
    print("- k_coverage.csv check: 8 rows x 9 cols, 0 empty/None fields, all 8 K configs OK.")
    return rows


def verify_live(unjudged_rows: list[dict[str, str]], k_rows: list[dict[str, str]]) -> None:
    print()
    print(f"=== LIVE verification against allenai/WildBench@{PINNED_SHA} ===")
    readme_l = fetch_text("README.md").splitlines()
    merge_l = fetch_text("leaderboard/data_dir/_merge_results.py").splitlines()
    show_l = fetch_text("leaderboard/show_table.py").splitlines()

    require("Reward=<b>0</b>" in readme_l[165] and "Tie" in readme_l[165], "README.md:166 mismatch")
    require("slightly better" in readme_l[164] and "slightly worse" in readme_l[166], "README.md:161-169 scale mismatch")
    require("if os.path.exists(haiku_rewards_file):" in merge_l[26], "_merge_results.py:27 mismatch")
    require("if os.path.exists(llama_rewards_file):" in merge_l[29], "_merge_results.py:30 mismatch")
    require("if os.path.exists(gpt4t_rewards_file):" in merge_l[32], "_merge_results.py:33 mismatch")
    require('all_stat.json' in merge_l[41] and 'if model not in all_stat:' in merge_l[54], "_merge_results.py:42/55 mismatch")
    require('haiku_rewards.get(model, {"reward": 0})["reward"]*100' in merge_l[61], "_merge_results.py:62 mismatch")
    require('llama_rewards.get(model, {"reward": 0})["reward"]*100' in merge_l[62], "_merge_results.py:63 mismatch")
    require('gpt4t_rewards.get(model, {"reward": 0})["reward"]*100' in merge_l[63], "_merge_results.py:64 mismatch")
    require('H_TAG = 0' in merge_l[71] and 'L_TAG = 0' in merge_l[75] and 'G_TAG = 0' in merge_l[79], "_merge_results.py:69-80 mismatch")
    require('{"task_macro_reward": 0}' in merge_l[86] and '{"task_macro_reward": 0}' in merge_l[87] and '{"task_macro_reward": 0}' in merge_l[88], "_merge_results.py:87-89 mismatch")
    require("elo_only_models.append(model)" in merge_l[104] and "del all_stat[model]" in merge_l[107], "_merge_results.py:103-108 mismatch")
    require("Rank_TaskMacroReward.K" in merge_l[124], "_merge_results.py:125 mismatch")
    require('all_stat[model]["Rank_Avg"]' in merge_l[127] and 'all_stat[model]["RewardScore_Avg"]' in merge_l[128], "_merge_results.py:128-129 mismatch")
    require("wb_elo_stat" in merge_l[129], "_merge_results.py:130 mismatch")
    require("[-1, 100, 300, 500, 1000, 1500, 2000, 3000]" in merge_l[142], "_merge_results.py:143 mismatch")
    require('rank_column = "WB_Elo"' in show_l[17] and 'rank_column = "WB_Elo"' in show_l[21], "show_table.py main/taskwise_score mismatch")
    require('rank_column = f"task_macro_reward.K={K}"' in show_l[24], "show_table.py taskwise_reward mismatch")
    print("- Source line checks passed (README.md:161-169, _merge_results.py:24-143, show_table.py:16-25).")

    scores: dict[str, Any] = json.loads(fetch_text("leaderboard/data_dir/score.json"))
    init_stat: dict[str, Any] = json.loads(fetch_text("leaderboard/data_dir/all_stat.json"))
    score_order = list(scores.keys())
    merged_dict = dict(init_stat)
    appended = [m for m in score_order if m not in merged_dict]
    for m in appended:
        merged_dict[m] = {}
    kept = [m for m in init_stat if m in scores]
    dropped = [m for m in init_stat if m not in scores]
    for m in dropped:
        del merged_dict[m]
    merged_order = list(merged_dict.keys())
    require(len(scores) == 61 and len(init_stat) == 50, "unexpected score/all_stat counts")
    require(len(kept) == 41 and len(appended) == 20 and len(dropped) == 9 and len(merged_order) == 61, "unexpected merge order counts")
    print(f"- Merge order verified: score.json={len(scores)}, all_stat.json={len(init_stat)} -> kept={len(kept)} + appended={len(appended)} (dropped={len(dropped)} elo-only) = {len(merged_order)}.")

    stats_by_k: dict[int, dict[str, Any]] = {}
    missing_sets_present_k: dict[int, set[str]] = {}
    k_csv_map = {int(r["K"]): r for r in k_rows}
    total_records = 0
    total_missing_records = 0

    for k in ALL_K_VALS:
        pws: dict[str, dict[str, Any]] = {}
        avail = 0
        for j in ("haiku", "llama", "gpt4t"):
            rel = f"leaderboard/data_dir/pairwise-{j}-K={k}.json"
            if k in ABSENT_K_VALS:
                require(url_is_404(rel), f"expected HTTP 404 for absent pairwise file {rel}")
                pws[j] = {}
            else:
                pws[j] = json.loads(fetch_text(rel))
                avail += 1

        stat: dict[str, Any] = json.loads(fetch_text(f"leaderboard/data_dir/all_stat_wildbench.{k}.json"))
        stats_by_k[k] = stat
        require(len(stat) == 61, f"K={k} expected 61 models")

        # Recompute task_macro_reward.K directly from raw pairwise inputs (missing -> 0.0 per _merge_results.py)
        raw_rewards: dict[str, float] = {}
        for m in merged_order:
            expected_reward = (
                sum(pws[j].get(m, {}).get("task_macro_reward", 0.0) * 100.0 for j in ("haiku", "llama", "gpt4t"))
                / 3.0
            )
            raw_rewards[m] = expected_reward
            require(
                math.isclose(expected_reward, stat[m][f"task_macro_reward.K={k}"], rel_tol=1e-9, abs_tol=1e-9),
                f"K={k} raw reward mismatch for {m}",
            )
            require(
                math.isclose(
                    (stat[m]["WB_score.task_macro"] + expected_reward) / 2.0,
                    stat[m]["RewardScore_Avg"],
                    rel_tol=1e-9,
                    abs_tol=1e-9,
                ),
                f"K={k} raw RewardScore_Avg mismatch for {m}",
            )

        missing_all = {m for m in merged_order if all(m not in pws[j] for j in ("haiku", "llama", "gpt4t"))}
        total_records += len(merged_order)
        total_missing_records += len(missing_all)
        zero_models = [m for m in merged_order if stat[m][f"task_macro_reward.K={k}"] == 0.0]
        distinct_ranks = len({stat[m]["Rank_TaskMacroReward.K"] for m in merged_order})
        z_ranks = sorted(stat[m]["Rank_TaskMacroReward.K"] for m in zero_models)
        z_range = f"{z_ranks[0]}-{z_ranks[-1]}"
        rsa_half = sum(1 for m in merged_order if math.isclose(stat[m]["RewardScore_Avg"], stat[m]["WB_score.task_macro"] / 2.0, abs_tol=1e-12))

        sim_merged = sorted([(m, raw_rewards[m]) for m in merged_order], key=lambda x: x[1], reverse=True)
        sim_merged_ranks = {m: i + 1 for i, (m, _) in enumerate(sim_merged)}
        require(all(sim_merged_ranks[m] == stat[m]["Rank_TaskMacroReward.K"] for m in merged_order), f"K={k} ranks do not match merged_order")
        require(
            all(
                math.isclose((stat[m]["Rank_ScoreMacro"] + sim_merged_ranks[m]) / 2.0, stat[m]["Rank_Avg"], rel_tol=1e-9, abs_tol=1e-9)
                for m in merged_order
            ),
            f"K={k} raw Rank_Avg mismatch",
        )

        sim_score = sorted([(m, raw_rewards[m]) for m in score_order], key=lambda x: x[1], reverse=True)
        sim_score_ranks = {m: i + 1 for i, (m, _) in enumerate(sim_score)}
        require(not all(sim_score_ranks[m] == stat[m]["Rank_TaskMacroReward.K"] for m in merged_order), f"K={k} unexpectedly matched score.json-only order")

        kr = k_csv_map[k]
        require(
            (kr["available_pairwise_files"], int(kr["total_models"]), int(kr["missing_all_inputs"]), int(kr["zero_reward_models"]), int(kr["distinct_reward_ranks"]), kr["zero_rank_range"])
            == (f"{avail}/3", len(stat), len(missing_all), len(zero_models), distinct_ranks, z_range),
            f"K={k} live mismatch vs k_coverage.csv",
        )

        if k in ABSENT_K_VALS:
            require(avail == 0 and len(missing_all) == 61 and len(zero_models) == 61 and rsa_half == 61, f"K={k} absent-config invariant failed")
            require(sim_merged[0][1] == 0.0 and sim_merged[0][0] == "gpt-4o-2024-05-13" and sim_merged[-1][0] == "reka-edge", f"K={k} top/bottom order mismatch")
        else:
            missing_sets_present_k[k] = missing_all
            refs_partial = {m for m in merged_order if 0 < sum(m in pws[j] for j in ("haiku", "llama", "gpt4t")) < 3}
            require(refs_partial == REFERENCE_MODELS and all(sum(m in pws[j] for j in ("haiku", "llama", "gpt4t")) == 2 for m in refs_partial), f"K={k} ref-model partial count mismatch")
            require(avail == 3 and len(missing_all) == 12 and len(zero_models) == 12 and rsa_half == 12, f"K={k} present-config invariant failed")
            below = [m for m in merged_order if stat[m]["Rank_TaskMacroReward.K"] > z_ranks[-1]]
            b_nr = sum(m not in REFERENCE_MODELS for m in below)
            b_r = sum(m in REFERENCE_MODELS for m in below)
            require((len(below), b_nr, b_r) == EXPECTED_BELOW_COUNTS[k], f"K={k} below counts mismatch: {(len(below), b_nr, b_r)}")

    for k in PRESENT_K_VALS:
        require(missing_sets_present_k[k] == EXPECTED_MISSING_12, f"K={k} missing 12-model set differs")

    require(total_records == 488 and total_missing_records == 292, f"unexpected total/missing record counts: {total_missing_records}/{total_records}")
    print("- All 8 K configs verified (12 existing pairwise JSONs + 12 HTTP 404 absent pairwise JSONs).")
    print(f"- Raw pairwise recompute (reward, rank, RewardScore_Avg, Rank_Avg): {total_records}/{total_records} exact match ({total_missing_records}/{total_records} = {total_missing_records / total_records * 100:.2f}% missing all 3 inputs).")
    print("- Exact 61-model rank reproduction via merged_order: 8/8 True (vs score.json-only: 8/8 False).")
    print("- RewardScore_Avg == WB_score.task_macro/2: 61/61 on K={100,300,2000,3000}; 12/61 on K={-1,500,1000,1500}.")
    print("- Missing 12-model set identical across K={-1,500,1000,1500}; k_coverage.csv parity: 8/8 exact match.")

    stat_m1, stat_1k = stats_by_k[-1], stats_by_k[1000]
    for row in unjudged_rows:
        mdl = row["model"]
        a, b = stat_m1[mdl], stat_1k[mdl]
        require(a["task_macro_reward.K=-1"] == 0.0 and b["task_macro_reward.K=1000"] == 0.0, f"{mdl} live tmr != 0")
        require(int(row["rank_tmr_m1"]) == a["Rank_TaskMacroReward.K"], f"{mdl} rank_tmr_m1 mismatch")
        require(int(row["rank_tmr_1k"]) == b["Rank_TaskMacroReward.K"], f"{mdl} rank_tmr_1k mismatch")
        require(math.isclose(float(row["rank_avg_m1"]), a["Rank_Avg"], abs_tol=1e-9), f"{mdl} rank_avg_m1 mismatch")
        require(math.isclose(float(row["rank_avg_1k"]), b["Rank_Avg"], abs_tol=1e-9), f"{mdl} rank_avg_1k mismatch")
        require(math.isclose(float(row["reward_score_avg_m1"]), a["RewardScore_Avg"], abs_tol=1e-9), f"{mdl} reward_score_avg_m1 mismatch")
        require(math.isclose(float(row["reward_score_avg_1k"]), b["RewardScore_Avg"], abs_tol=1e-9), f"{mdl} reward_score_avg_1k mismatch")
        require(math.isclose(float(row["wb_score_task_macro"]), a["WB_score.task_macro"], abs_tol=1e-9), f"{mdl} wb_score mismatch")
        require(int(row["rank_score_macro"]) == a["Rank_ScoreMacro"], f"{mdl} rank_score_macro mismatch")
        require(math.isclose(float(row["wb_elo"]), a["WB_Elo"], abs_tol=1e-9), f"{mdl} wb_elo mismatch")
    print("- Row-by-row live JSON parity with unjudged_models.csv: 12/12 exact match.")

    for cm in ("command-r-plus", "mistral-large-2402"):
        print(
            f"- Contrast {cm}: K=-1 #{stat_m1[cm]['Rank_TaskMacroReward.K']} ({stat_m1[cm]['task_macro_reward.K=-1']:.2f}), "
            f"K=1000 #{stat_1k[cm]['Rank_TaskMacroReward.K']} ({stat_1k[cm]['task_macro_reward.K=1000']:.2f})"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify WildBench missing-pairwise reward=0 imputation.")
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="Fetch live WildBench JSONs/source across all 8 K configs and verify exact parity.",
    )
    args = parser.parse_args()

    ev_dir = Path(__file__).parent
    print("=== OFFLINE snapshot consistency check (use --fetch for live GitHub JSON verification) ===")
    unjudged_rows = verify_unjudged_csv_offline(ev_dir / "unjudged_models.csv")
    k_rows = verify_k_coverage_csv_offline(ev_dir / "k_coverage.csv")
    print("- K=-1 zero-reward rank range: #25-#36; K=1000: #24-#35; K={100,300,2000,3000}: #1-#61 (all 61 models = 0.0).")
    if args.fetch:
        verify_live(unjudged_rows, k_rows)

    print("\nALL CHECKS PASSED.")


if __name__ == "__main__":
    main()
