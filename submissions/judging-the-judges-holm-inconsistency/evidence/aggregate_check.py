#!/usr/bin/env python3
"""Negative control: check whether the published aggregate tables agree with
results/aggregated/*.json at commit 6ff578c of sksoumik/judging-the-judges.

Usage: python3 aggregate_check.py /path/to/cloned/repo
"""

import csv
import glob
import json
import os
import sys

STRAT = {
    "B0_naive": "Baseline",
    "S1_position_swap": "Pos. Swap",
    "S4_calibrated_rubric": "Rubric",
    "S5_cot_forcing": "CoT",
    "S8_combined_budget": "Combined Budget",
}
MODEL = {
    "Gemini 2.5 Pro": "gemini-2.5-pro",
    "Claude Sonnet 4": "claude-sonnet-4",
    "GPT-4o": "gpt-4o",
    "Llama 3.3-70B": "llama-3.3-70b",
    "Gemini 2.5 Flash": "gemini-2.5-flash",
}


def main(repo):
    agg = {}
    for f in glob.glob(os.path.join(repo, "results/aggregated/*_metrics.json")):
        d = json.load(open(f))
        agg[(d["model"], d["strategy"], d["benchmark"])] = d
    for csv_name, bench in [
        ("analysis/figures/table1_main_results.csv", "mt_bench"),
        ("analysis/figures/table_llmbar_results.csv", "llmbar"),
    ]:
        mismatches = []
        for row in csv.DictReader(open(os.path.join(repo, csv_name))):
            for s, col in STRAT.items():
                pub = float(row[col].split(" ")[0])
                d = agg.get((MODEL[row["Model"]], s, bench))
                actual = d["agreement_rate"] if d else None
                if actual is None or abs(pub - actual) > 0.0011:
                    mismatches.append((row["Model"], col, pub, actual))
        print(f"{csv_name}: cells checked=25, mismatches={len(mismatches)}")

    print("Effective n where Table 1/3 caption claims n=400:")
    for (m, s, b), d in sorted(agg.items()):
        if b == "mt_bench" and s in STRAT and d["n_instances"] != 400:
            print(f"  {m} / {s}: n={d['n_instances']}, verdict sum={sum(d['verdict_distribution'].values())}")

    print("Per-eval cost from total_cost_usd / n_instances on MT-Bench S8:")
    for m in ["gemini-2.5-flash", "claude-sonnet-4"]:
        d = agg[(m, "S8_combined_budget", "mt_bench")]
        print(f"  {m}: ${d['total_cost_usd'] / d['n_instances']:.6f} (total ${d['total_cost_usd']:.4f} / {d['n_instances']})")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: aggregate_check.py /path/to/cloned/repo")
    main(sys.argv[1])
