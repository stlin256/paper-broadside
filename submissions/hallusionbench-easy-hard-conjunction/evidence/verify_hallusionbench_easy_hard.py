#!/usr/bin/env python3
"""Offline stdlib-only verification of HallusionBench Table 2 Easy/Hard metrics.

Verifies arXiv:2310.14566v5 (25 Mar 2024) Table 2 and README.md extra rows
against tianyi-lab/HallusionBench commit
744007c232c292942c7f80eb61edb2465482da31:
  - evaluation.py:81-82, 113-114, 131-132
  - gpt4v_benchmark.py:120-127, 239
  - random_guess.py:89-90, 121-122, 139-140
  - utils.py:340-402 (get_eval_pair_easy, get_eval_pair_hard)

Runs completely offline with Python 3.9+ stdlib only using embedded factual
summary counts and synthetic control/counterexample inputs (no copyrighted
images and no full HallusionBench.json copy). Pass --data-path to re-derive
all group counts directly from an official HallusionBench.json file.
"""

import argparse
import collections
import json
import math
from pathlib import Path

# Factual group-size summaries derived from HallusionBench.json
# (commit 744007c232c292942c7f80eb61edb2465482da31):
#   Easy (visual_input != "2"): 625 questions in 455 groups
#     VD: 277 x size-1 (vi=('1',))
#     VS:   8 x size-1 (vi=('0',)), 170 x size-2 (vi=('0','1'))
#   Hard (visual_input == "2"): 504 questions in 430 groups
#     VD: 234 x size-1 (vi=('2',)),  40 x size-2 (vi=('2','2'))
#     VS: 122 x size-1 (vi=('2',)),  34 x size-2 (vi=('2','2'))
DEFAULT_EASY_SIZES = {1: 285, 2: 170}
DEFAULT_HARD_SIZES = {1: 356, 2: 74}
DEFAULT_TOTAL_Q = 1129
DEFAULT_TOTAL_FIGS = 346
DEFAULT_EASY_Q = 625
DEFAULT_HARD_Q = 504

# Table 2 values transcribed from arXiv:2310.14566v5 Table 2 (2026-12-30).
# Columns: (name, qAcc, fAcc, Easy_aAcc, Hard_aAcc, aAcc)
TABLE_2 = [
    ("GPT4V (Human)",        31.42, 44.22, 79.56, 38.37, 67.58),
    ("GPT4V (GPT4)",         28.79, 39.88, 75.60, 37.67, 65.28),
    ("LLaVA-1.5 (Human)",     9.45, 25.43, 50.77, 29.07, 47.12),
    ("LLaVA-1.5 (GPT4)",     10.55, 24.86, 49.67, 29.77, 46.94),
    ("Claude 3",             21.76, 28.61, 55.16, 41.40, 56.86),
    ("Gemini Pro Vision",     7.69,  8.67, 35.60, 30.23, 36.85),
    ("BLIP2-T5",             15.16, 20.52, 45.49, 43.49, 48.09),
    ("Qwen-VL",               5.93,  6.65, 31.43, 24.88, 39.15),
    ("Open-Flamingo",         6.37, 11.27, 39.56, 27.21, 38.44),
    ("MiniGPT5",             10.55,  9.83, 36.04, 28.37, 40.30),
    ("MiniGPT4",              8.79, 10.12, 31.87, 27.67, 35.78),
    ("InstructBLIP",          9.45, 10.11, 35.60, 45.12, 45.26),
    ("BLIP2",                 5.05, 12.43, 33.85, 40.70, 40.48),
    ("mPLUG_Owl-v2",         13.85, 19.94, 44.84, 39.07, 47.30),
    ("mPLUG_Owl-v1",          9.45, 10.40, 39.34, 29.77, 43.93),
    ("LRV_Instruction",       8.79, 13.01, 39.78, 27.44, 42.78),
    ("GIT",                   5.27,  6.36, 26.81, 31.86, 34.37),
    ("Random Chance",        15.60, 18.21, 39.12, 39.06, 45.96),
]

# Extra rows present in tianyi-lab/HallusionBench README.md (not in Table 2).
# Columns: (name, qAcc, fAcc, Easy, Hard, aAcc, decimals, line_no)
README_EXTRA = [
    ("GUA_VL", 16.70, 23.12, 53.63, 39.77, 51.82, 2, 122),
    ("ViLT",   8.3516, 11.2717, 37.8022, 45.3488, 44.4641, 4, 133),
]


def group_key(r):
    return "_".join(
        [r["category"], r["subcategory"], str(r["set_id"]), str(r["question_id"])]
    )


def eval_per_question(rows):
    return sum(r["correct"] for r in rows), len(rows)


def eval_pair_subset(rows, is_hard):
    """Exact replica of utils.py:get_eval_pair_easy / get_eval_pair_hard."""
    groups = {}
    q_count = 0
    for r in rows:
        vi = str(r["visual_input"])
        if (not is_hard and vi == "2") or (is_hard and vi != "2"):
            continue
        k = group_key(r)
        if k in groups:
            c, t = groups[k]
            groups[k] = (c + r["correct"], t + 1)
        else:
            groups[k] = (r["correct"], 1)
        q_count += 1
    correct_groups = sum(1 for c, t in groups.values() if c == t)
    return correct_groups, len(groups), q_count, groups


def fits_round(val, n, decimals=2):
    scale = 10 ** decimals
    tol = 0.5 / scale + 1e-6
    k = round(val * n / 100.0)
    return abs(100.0 * k / n - val) <= tol, k, 100.0 * k / n


def fits_trunc(val, n, decimals=2):
    scale = 10 ** decimals
    k_est = int(val * n / 100.0) + 1
    for cand in (k_est - 1, k_est):
        if 0 <= cand <= n:
            if math.floor(cand * 100.0 * scale / n + 1e-9) / scale == val:
                return True, cand, 100.0 * cand / n
    return False, round(val * n / 100.0), 100.0 * round(val * n / 100.0) / n


def load_stats_from_json(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    dummy = [dict(r, correct=1) for r in data]
    _, eg, eq, ed = eval_pair_subset(dummy, is_hard=False)
    _, hg, hq, hd = eval_pair_subset(dummy, is_hard=True)
    e_sizes = dict(sorted(collections.Counter(t for _, t in ed.values()).items()))
    h_sizes = dict(sorted(collections.Counter(t for _, t in hd.values()).items()))
    figs = {
        "_".join([r["category"], r["subcategory"], str(r["set_id"]), str(r["figure_id"])])
        for r in data
        if not (r["category"] == "VS" and str(r["figure_id"]) == "0")
    }
    e_pat = collections.Counter()
    h_pat = collections.Counter()
    for is_hard, out in [(False, e_pat), (True, h_pat)]:
        by_g = collections.defaultdict(list)
        for r in data:
            vi = str(r["visual_input"])
            if (not is_hard and vi == "2") or (is_hard and vi != "2"):
                continue
            by_g[group_key(r)].append((r["category"], vi))
        for vals in by_g.values():
            out[(vals[0][0], tuple(sorted(v[1] for v in vals)))] += 1
    return {
        "total_q": len(data),
        "total_figs": len(figs),
        "easy_q": eq,
        "hard_q": hq,
        "easy_sizes": e_sizes,
        "hard_sizes": h_sizes,
        "easy_patterns": dict(sorted(e_pat.items())),
        "hard_patterns": dict(sorted(h_pat.items())),
        "gt_all": dict(sorted(collections.Counter(str(r["gt_answer"]) for r in data).items())),
        "gt_hard": dict(sorted(collections.Counter(str(r["gt_answer"]) for r in data if str(r["visual_input"]) == "2").items())),
        "source": f"HallusionBench.json ({path})",
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--data-path",
        type=str,
        default=None,
        help="Optional path to official HallusionBench.json to verify group counts directly.",
    )
    args = ap.parse_args()

    if args.data_path:
        st = load_stats_from_json(args.data_path)
    else:
        st = {
            "total_q": DEFAULT_TOTAL_Q,
            "total_figs": DEFAULT_TOTAL_FIGS,
            "easy_q": DEFAULT_EASY_Q,
            "hard_q": DEFAULT_HARD_Q,
            "easy_sizes": DEFAULT_EASY_SIZES,
            "hard_sizes": DEFAULT_HARD_SIZES,
            "easy_patterns": {("VD", ("1",)): 277, ("VS", ("0",)): 8, ("VS", ("0", "1")): 170},
            "hard_patterns": {("VD", ("2",)): 234, ("VD", ("2", "2")): 40, ("VS", ("2",)): 122, ("VS", ("2", "2")): 34},
            "gt_all": {"0": 645, "1": 484},
            "gt_hard": {"0": 311, "1": 193},
            "source": "embedded factual summary counts (pass --data-path to re-read HallusionBench.json)",
        }

    eg = sum(st["easy_sizes"].values())
    hg = sum(st["hard_sizes"].values())
    eq = st["easy_q"]
    hq = st["hard_q"]
    total_q = st["total_q"]
    total_figs = st["total_figs"]

    print("=== 1. Dataset Structure ===")
    print(f"Source: {st['source']}")
    print(f"Total questions: {total_q} (= easy {eq} + hard {hq}), figures: {total_figs}")
    print(f"Easy groups (visual_input != '2'): {eg} groups covering {eq} Q, sizes = {st['easy_sizes']}")
    print(f"  breakdown: {st['easy_patterns']}")
    print(f"Hard groups (visual_input == '2'): {hg} groups covering {hq} Q, sizes = {st['hard_sizes']}")
    print(f"  breakdown: {st['hard_patterns']}")
    print(f"GT balance: all={st['gt_all']}, hard={st['gt_hard']}")
    assert sum(k * v for k, v in st["easy_sizes"].items()) == eq
    assert sum(k * v for k, v in st["hard_sizes"].items()) == hq
    assert eq + hq == total_q

    # 2. Synthetic normal control vs minimal counterexample matching VS size-2 group structure
    print("\n=== 2. Normal Control vs Minimal Counterexample (synthetic VS size-2 easy group) ===")
    pair_template = [
        {"category": "VS", "subcategory": "chart", "set_id": "0", "question_id": "0", "visual_input": "0"},
        {"category": "VS", "subcategory": "chart", "set_id": "0", "question_id": "0", "visual_input": "1"},
    ]
    for label, preds in [
        ("Normal control (both right)", [1, 1]),
        ("Normal control (both wrong)", [0, 0]),
        ("Minimal counterexample (1 right, 1 wrong)", [1, 0]),
    ]:
        rows = [dict(r, correct=p) for r, p in zip(pair_template, preds)]
        pq_c, pq_n = eval_per_question(rows)
        gp_c, gp_n, _, _ = eval_pair_subset(rows, is_hard=False)
        print(
            f"  {label}: per-question = {pq_c}/{pq_n} ({100*pq_c/pq_n:.1f}%), "
            f"get_eval_pair_easy = {gp_c}/{gp_n} ({100*gp_c/gp_n:.1f}%)"
        )

    # 3. Analytical independent 50/50 random-chance expectation
    e_rand_pair = sum(v * (0.5 ** k) for k, v in st["easy_sizes"].items()) / eg
    h_rand_pair = sum(v * (0.5 ** k) for k, v in st["hard_sizes"].items()) / hg
    print("\n=== 3. Exact Independent 50/50 Random-Chance Expectation ===")
    print(f"  Per-question (Eq. 3): Easy = 50.00% (n={eq}), Hard = 50.00% (n={hq}), All = 50.00% (n={total_q})")
    print(f"  Group-conjunction:    Easy = {100*e_rand_pair:.2f}% (n={eg}), Hard = {100*h_rand_pair:.2f}% (n={hg})")
    print(f"  Gap vs per-question:  Easy = {100*(e_rand_pair-0.5):+.2f} pp, Hard = {100*(h_rand_pair-0.5):+.2f} pp")
    print("  Paper Table 2 Random: Easy = 39.12%, Hard = 39.06%, All = 45.96% (GPT-4-assisted run)")

    # 4. Published Table 2 range check: aAcc outside [min(Easy, Hard), max(Easy, Hard)]
    outside = [row for row in TABLE_2 if row[5] > max(row[3], row[4]) or row[5] < min(row[3], row[4])]
    print(f"\n=== 4. Table 2 Partition-Impossibility Check: {len(outside)}/{len(TABLE_2)} rows ===")
    for name, q, f, e, h, a in outside:
        print(f"  {name:20s}: Easy={e:5.2f}%, Hard={h:5.2f}%, aAcc={a:5.2f}% (exceeds max by {a-max(e,h):+.2f} pp)")

    # 5. GRIM integer-count test across all 18 Table 2 rows
    e_r = e_q_r = h_r = h_q_r = 0
    e_rt = e_q_rt = h_rt = h_q_rt = 0
    print("\n=== 5. GRIM Integer-Count Test Across All 18 Table 2 Rows ===")
    for name, q, f, e, h, a in TABLE_2:
        re_g, ke_g, ve_g = fits_round(e, eg, 2)
        te_g, _, _ = fits_trunc(e, eg, 2)
        re_q = fits_round(e, eq, 2)[0]
        te_q = fits_trunc(e, eq, 2)[0]

        rh_g, kh_g, vh_g = fits_round(h, hg, 2)
        th_g, kth_g, vth_g = fits_trunc(h, hg, 2)
        rh_q = fits_round(h, hq, 2)[0]
        th_q = fits_trunc(h, hq, 2)[0]

        e_r += re_g; e_q_r += re_q; h_r += rh_g; h_q_r += rh_q
        e_rt += (re_g or te_g); e_q_rt += (re_q or te_q)
        h_rt += (rh_g or th_g); h_q_rt += (rh_q or th_q)
        if not (re_g and rh_g):
            print(
                f"  [note] {name}: Easy/{eg}={ke_g}/{eg}={ve_g:.4f} (round={re_g}, trunc={te_g}); "
                f"Hard/{hg}={kth_g}/{hg}={vth_g:.4f} (round={rh_g}, trunc={th_g})"
            )
    print(f"  Strict round (2dp):     Easy/{eg}={e_r}/18 vs Easy/{eq}={e_q_r}/18 | Hard/{hg}={h_r}/18 vs Hard/{hq}={h_q_r}/18")
    print(f"  Round OR 2dp trunc:     Easy/{eg}={e_rt}/18 vs Easy/{eq}={e_q_rt}/18 | Hard/{hg}={h_rt}/18 vs Hard/{hq}={h_q_rt}/18")

    # Control columns
    qf = sum(1 for row in TABLE_2 if fits_round(row[1], eg, 2)[0] or fits_trunc(row[1], eg, 2)[0])
    ff = sum(1 for row in TABLE_2 if fits_round(row[2], total_figs, 2)[0] or fits_trunc(row[2], total_figs, 2)[0])
    af = sum(1 for row in TABLE_2 if fits_round(row[5], total_q, 2)[0] or fits_trunc(row[5], total_q, 2)[0])
    print(f"  Control cols (r/t):     qAcc/{eg}={qf}/18, fAcc/{total_figs}={ff}/18, aAcc/{total_q}={af}/18")

    # InstructBLIP fAcc truncation confirmation (Table 2: 10.11 vs Table 3: 10.12)
    ib_k = 35
    print(f"  Mixed trunc/round note: InstructBLIP fAcc = {ib_k}/{total_figs} = {100*ib_k/total_figs:.4f}% (Table 2: 10.11, Table 3: 10.12)")

    # Approximate independent random-hit probability for 18/18 rows matching under round-or-trunc
    # Each integer k/N maps to 1 value (round) and possibly 1 adjacent value (trunc), so hit prob <= 2*(N/10000)
    # Using exact count of distinct 2dp strings achievable by round or floor over [0..N]:
    for label, n in [(f"Easy/{eg}", eg), (f"Hard/{hg}", hg)]:
        achievable = set()
        for k in range(n + 1):
            achievable.add(round(100.0 * k / n, 2))
            achievable.add(math.floor(10000.0 * k / n + 1e-9) / 100.0)
        p_single = len(achievable) / 10001.0
        print(f"  Random 2dp hit prob {label}: single={p_single:.4f} ({len(achievable)}/10001), 18/18={p_single**18:.2e}")

    # 6. Out-of-sample README.md rows (GUA_VL and 4dp ViLT)
    print("\n=== 6. Out-of-Sample README.md Rows (not in Table 2) ===")
    for name, q, f, e, h, a, dec, line_no in README_EXTRA:
        eq_ok, ke, ve = fits_round(e, eg, dec)
        hq_ok, kh, vh = fits_round(h, hg, dec)
        e_alt_ok, ke_alt, ve_alt = fits_round(e, eq, dec)
        h_alt_ok, kh_alt, vh_alt = fits_round(h, hq, dec)
        print(
            f"  {name} (README.md:{line_no}, {dec}dp): "
            f"Easy={e} -> {ke}/{eg}={ve:.4f} ({eq_ok}) vs {ke_alt}/{eq}={ve_alt:.4f} ({e_alt_ok}); "
            f"Hard={h} -> {kh}/{hg}={vh:.4f} ({hq_ok}) vs {kh_alt}/{hq}={vh_alt:.4f} ({h_alt_ok})"
        )


if __name__ == "__main__":
    main()
