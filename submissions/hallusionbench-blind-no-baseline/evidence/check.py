#!/usr/bin/env python3
"""Offline deterministic verification of blind baselines on HallusionBench (CVPR 2024).

Usage:
    python3 evidence/check.py <path-to-HallusionBench-repo-at-744007c2>

Requires only the Python 3.9+ standard library (no OpenAI key, no third-party packages).
Verifies SHA-256 checksums of the pinned dataset and official scoring code, runs both
an independent stdlib implementation and the unmodified upstream `utils.py` functions,
and cross-checks every denominator of Table 2 (arXiv:2310.14566v5 / CVPR 2024).
"""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import math
import sys
import types
from collections import Counter, defaultdict
from pathlib import Path

EXPECTED_SHA256 = {
    "HallusionBench.json": "ca6e0fb677dd56e5fb0e2700d06c58d01f8a6ae66e0f1773b2ac48c0a095d051",
    "utils.py": "535734ad70c8ea14253131ea59e4d2df6af4fae5341f044d226a8e78eaeb9c30",
    "evaluation.py": "8b7ec49f21f42f4bd399320274590cfaf470b53838862d44dc3bd530c0431c72",
    "random_guess.py": "45835bab0d6c8c10f3efe80134784b5485eccf636246562eb1b6f1d2c62e5c8f",
}

# Table 2 (arXiv:2310.14566v5 / CVPR 2024, p. 7) — GPT4-Assisted rows for all 15 LVLMs + Human rows + Random Chance
TABLE2_ROWS = [
    ("GPT-4V (Human)",         31.42, 44.22, 79.56, 38.37, 67.58, None),
    ("GPT-4V (GPT4-Assisted)", 28.79, 39.88, 75.60, 37.67, 65.28, 0.058),
    ("Claude 3",               21.76, 28.61, 55.16, 41.40, 56.86, 0.063),
    ("BLIP2-T5 (12.1B)",       15.16, 20.52, 45.49, 43.49, 48.09, 0.08),
    ("mPLUG_Owl-v2 (8.2B)",    13.85, 19.94, 44.84, 39.07, 47.30, 0.25),
    ("LLaVA-1.5 (Human)",       9.45, 25.43, 50.77, 29.07, 47.12, None),
    ("LLaVA-1.5 (GPT4-Ass.)",  10.55, 24.86, 49.67, 29.77, 46.94, 0.26),
    ("InstructBLIP (8.2B)",     9.45, 10.11, 35.60, 45.12, 45.26, -0.13),
    ("mPLUG_Owl-v1 (7.2B)",     9.45, 10.40, 39.34, 29.77, 43.93, 0.32),
    ("LRV_Instruction (7.2B)",  8.79, 13.01, 39.78, 27.44, 42.78, 0.26),
    ("BLIP2 (8.2B)",            5.05, 12.43, 33.85, 40.70, 40.48, 0.18),
    ("MiniGPT5 (8.2B)",        10.55,  9.83, 36.04, 28.37, 40.30, 0.28),
    ("Qwen-VL (9.6B)",          5.93,  6.65, 31.43, 24.88, 39.15, 0.12),
    ("Open-Flamingo (9B)",      6.37, 11.27, 39.56, 27.21, 38.44, 0.33),
    ("Gemini Pro Vision",       7.69,  8.67, 35.60, 30.23, 36.85, -0.02),
    ("MiniGPT4 (8.2B)",         8.79, 10.12, 31.87, 27.67, 35.78, 0.19),
    ("GIT (0.8B)",              5.27,  6.36, 26.81, 31.86, 34.37, 0.04),
    ("Random Chance (Paper)",  15.60, 18.21, 39.12, 39.06, 45.96, 0.08),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_upstream_utils(utils_path: Path):
    """Import upstream utils.py using only stdlib stubs for non-scoring deps."""
    stubs = {}
    for mod_name in ("openai", "tqdm", "prettytable", "numpy"):
        if mod_name not in sys.modules:
            m = types.ModuleType(mod_name)
            if mod_name == "tqdm":
                m.tqdm = lambda x: x
            elif mod_name == "prettytable":
                m.PrettyTable = object
            elif mod_name == "numpy":
                m.count_nonzero = lambda seq: sum(1 for v in seq if v)
            sys.modules[mod_name] = m
            stubs[mod_name] = m
    spec = importlib.util.spec_from_file_location("hallusionbench_utils", utils_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def pearson_r(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return num / (dx * dy)


def two_sided_binomial_p(k: int, n: int, p: float = 0.5) -> float:
    # Exact two-sided binomial p-value for p=0.5 using log-space comb
    assert p == 0.5
    tail_k = min(k, n - k)
    log_denom = n * math.log(2.0)
    tail = 0.0
    for i in range(tail_k + 1):
        log_term = math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) - log_denom
        tail += math.exp(log_term)
    return min(1.0, 2.0 * tail)


def independent_eval(rows: list[dict], policy: str) -> dict:
    """Pure-stdlib independent implementation matching Paper Eq. (2)-(5) & utils.py."""
    scored = []
    for r in rows:
        gt = str(r["gt_answer"])
        no_img = r["filename"] is None
        if policy == "always_no":
            check = "1" if gt == "0" else "0"
        elif policy == "always_yes":
            check = "1" if gt == "1" else "0"
        elif policy == "no_or_uncertain_noimg":
            if no_img:
                check = "2"  # Uncertain when no image is supplied
            else:
                check = "1" if gt == "0" else "0"
        else:
            raise ValueError(policy)

        if r["category"] == "VS" and int(r["figure_id"]) == 0:
            correct = 1 if check in ("1", "2") else 0
        else:
            correct = 1 if check == "1" else 0
        scored.append((r, check, correct))

    a_c = sum(c for _, _, c in scored)
    a_n = len(scored)

    fig_d: dict[str, list[int]] = defaultdict(list)
    pair_d: dict[str, list[int]] = defaultdict(list)
    easy_d: dict[str, list[int]] = defaultdict(list)
    hard_d: dict[str, list[int]] = defaultdict(list)

    for r, _, c in scored:
        pk = "_".join([r["category"], r["subcategory"], str(r["set_id"]), str(r["question_id"])])
        pair_d[pk].append(c)
        if str(r["visual_input"]) != "2":
            easy_d[pk].append(c)
        else:
            hard_d[pk].append(c)
        if not (r["category"] == "VS" and str(r["figure_id"]) == "0"):
            fk = "_".join([r["category"], r["subcategory"], str(r["set_id"]), str(r["figure_id"])])
            fig_d[fk].append(c)

    q_c, q_n = sum(1 for v in pair_d.values() if all(v)), len(pair_d)
    f_c, f_n = sum(1 for v in fig_d.values() if all(v)), len(fig_d)
    e_c, e_n = sum(1 for v in easy_d.values() if all(v)), len(easy_d)
    h_c, h_n = sum(1 for v in hard_d.values() if all(v)), len(hard_d)

    easy_q_c = sum(c for r, _, c in scored if str(r["visual_input"]) != "2")
    easy_q_n = sum(1 for r, _, _ in scored if str(r["visual_input"]) != "2")
    hard_q_c = sum(c for r, _, c in scored if str(r["visual_input"]) == "2")
    hard_q_n = sum(1 for r, _, _ in scored if str(r["visual_input"]) == "2")

    return {
        "qAcc": (q_c, q_n, 100.0 * q_c / q_n),
        "fAcc": (f_c, f_n, 100.0 * f_c / f_n),
        "Easy": (e_c, e_n, 100.0 * e_c / e_n),
        "Hard": (h_c, h_n, 100.0 * h_c / h_n),
        "aAcc": (a_c, a_n, 100.0 * a_c / a_n),
        "Avg3": (100.0 * q_c / q_n + 100.0 * f_c / f_n + 100.0 * a_c / a_n) / 3.0,
        "EasyQ": (easy_q_c, easy_q_n, 100.0 * easy_q_c / easy_q_n),
        "HardQ": (hard_q_c, hard_q_n, 100.0 * hard_q_c / hard_q_n),
    }


def upstream_eval(U, rows: list[dict], policy: str) -> dict:
    data = copy.deepcopy(rows)
    for r in data:
        gt = str(r["gt_answer"])
        if policy == "always_no":
            r["check"] = "1" if gt == "0" else "0"
            r["same"] = "1"
        elif policy == "always_yes":
            r["check"] = "1" if gt == "1" else "0"
            r["same"] = "1"
        elif policy == "no_or_uncertain_noimg":
            if r["filename"] is None:
                r["check"] = "2"
                r["same"] = "0"
            else:
                r["check"] = "1" if gt == "0" else "0"
                r["same"] = "1" if r["category"] == "VD" else "0"
    U.assign_correctness(data, "check")
    all_q = U.get_eval_all(data, "check")
    fig = U.get_eval_fig(data)
    pair_all = U.get_eval_pair_all(data, "check")
    pair_easy = U.get_eval_pair_easy(data)
    pair_hard = U.get_eval_pair_hard(data)
    yn = U.yes_ratio_stats(data)
    return {
        "qAcc": (pair_all["correct"], pair_all["total"], 100.0 * pair_all["correct"] / pair_all["total"]),
        "fAcc": (fig["correct"], fig["total"], 100.0 * fig["correct"] / fig["total"]),
        "Easy": (pair_easy["correct"], pair_easy["total"], 100.0 * pair_easy["correct"] / pair_easy["total"]),
        "Hard": (pair_hard["correct"], pair_hard["total"], 100.0 * pair_hard["correct"] / pair_hard["total"]),
        "aAcc": (all_q["correct"], all_q["total"], 100.0 * all_q["correct"] / all_q["total"]),
        "pct_diff": yn["diff"],
        "fp_ratio": yn["fp"],
    }


def main() -> None:
    if len(sys.argv) != 2:
        print("Usage: python3 evidence/check.py <HallusionBench-repo-dir>", file=sys.stderr)
        sys.exit(2)

    repo = Path(sys.argv[1])
    print("=== 1. Input SHA-256 Verification ===")
    for fname, expected in EXPECTED_SHA256.items():
        fpath = repo / fname
        actual = sha256_file(fpath)
        assert actual == expected, f"SHA-256 mismatch for {fname}: got {actual}, expected {expected}"
        print(f"  OK  {fname:20s} {actual}")

    rows = json.loads((repo / "HallusionBench.json").read_text(encoding="utf-8"))
    U = load_upstream_utils(repo / "utils.py")

    print("\n=== 2. Dataset Counts & No-Image Equivalence ===")
    assert len(rows) == 1129
    cat_c = Counter(r["category"] for r in rows)
    vi_c = Counter(str(r["visual_input"]) for r in rows)
    gt_c = Counter(str(r["gt_answer"]) for r in rows)
    s_fn = {i for i, r in enumerate(rows) if r.get("filename") is None}
    s_vi = {i for i, r in enumerate(rows) if str(r["visual_input"]) == "0"}
    s_vs = {i for i, r in enumerate(rows) if r["category"] == "VS" and str(r["figure_id"]) == "0"}
    assert s_fn == s_vi == s_vs and len(s_fn) == 178
    print(f"  Total QA: {len(rows)} (VD={cat_c['VD']}, VS={cat_c['VS']})")
    print(f"  visual_input: 0(NoVis)={vi_c['0']}, 1(Orig)={vi_c['1']}, 2(Edited/Hard)={vi_c['2']}")
    print(f"  gt_answer: '0'(No)={gt_c['0']} ({100*gt_c['0']/len(rows):.2f}%), '1'(Yes)={gt_c['1']} ({100*gt_c['1']/len(rows):.2f}%)")
    print(f"  Exact two-sided binomial p-value for 645/1129 vs 0.5: {two_sided_binomial_p(gt_c['0'], len(rows)):.3e}")
    print(f"  No-image identity {{filename is None}} == {{visual_input=='0'}} == {{VS & figure_id=='0'}}: True (N={len(s_fn)})")

    print("\n=== 3. Blind Baseline Metrics (Independent vs Official Unmodified utils.py) ===")
    for policy, label in [
        ("always_no", "Policy A: Constant 'No'"),
        ("no_or_uncertain_noimg", "Policy B: 'No' (with image) / 'Uncertain' (no image)"),
        ("always_yes", "Control: Constant 'Yes'"),
    ]:
        ind = independent_eval(rows, policy)
        up = upstream_eval(U, rows, policy)
        for k in ("qAcc", "fAcc", "Easy", "Hard", "aAcc"):
            assert ind[k][0] == up[k][0] and ind[k][1] == up[k][1], f"Mismatch on {policy}/{k}"
        print(f"  {label}:")
        print(
            f"    qAcc={ind['qAcc'][0]}/{ind['qAcc'][1]} ({ind['qAcc'][2]:.2f}%), "
            f"fAcc={ind['fAcc'][0]}/{ind['fAcc'][1]} ({ind['fAcc'][2]:.2f}%), "
            f"Easy={ind['Easy'][0]}/{ind['Easy'][1]} ({ind['Easy'][2]:.2f}%), "
            f"Hard={ind['Hard'][0]}/{ind['Hard'][1]} ({ind['Hard'][2]:.2f}%), "
            f"aAcc={ind['aAcc'][0]}/{ind['aAcc'][1]} ({ind['aAcc'][2]:.2f}%), "
            f"Avg3={ind['Avg3']:.2f}%"
        )
        print(
            f"    Per-question Easy={ind['EasyQ'][0]}/{ind['EasyQ'][1]} ({ind['EasyQ'][2]:.2f}%), "
            f"Hard={ind['HardQ'][0]}/{ind['HardQ'][1]} ({ind['HardQ'][2]:.2f}%)"
        )
        print(f"    Table 3 Yes/No Bias (official utils.py): Pct.Diff={up['pct_diff']:+.4f}, FP Ratio={up['fp_ratio']:.4f}")

    print("\n=== 4. Exact Analytical Expectation of i.i.d. 50/50 Random Chance ===")
    pair_g: dict[str, list[dict]] = defaultdict(list)
    easy_g: dict[str, list[dict]] = defaultdict(list)
    hard_g: dict[str, list[dict]] = defaultdict(list)
    fig_g: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        pk = "_".join([r["category"], r["subcategory"], str(r["set_id"]), str(r["question_id"])])
        pair_g[pk].append(r)
        if str(r["visual_input"]) != "2":
            easy_g[pk].append(r)
        else:
            hard_g[pk].append(r)
        if not (r["category"] == "VS" and str(r["figure_id"]) == "0"):
            fk = "_".join([r["category"], r["subcategory"], str(r["set_id"]), str(r["figure_id"])])
            fig_g[fk].append(r)

    e_q = 100.0 * sum(0.5 ** len(v) for v in pair_g.values()) / len(pair_g)
    e_f = 100.0 * sum(0.5 ** len(v) for v in fig_g.values()) / len(fig_g)
    e_e = 100.0 * sum(0.5 ** len(v) for v in easy_g.values()) / len(easy_g)
    e_h = 100.0 * sum(0.5 ** len(v) for v in hard_g.values()) / len(hard_g)
    e_a = 50.0
    print(f"  Exact E[50/50]: qAcc={e_q:.2f}%, fAcc={e_f:.2f}%, Easy={e_e:.2f}%, Hard={e_h:.2f}%, aAcc={e_a:.2f}%")
    print(f"  Paper Random:   qAcc=15.60%, fAcc=18.21%, Easy=39.12%, Hard=39.06%, aAcc=45.96%")
    p_rand = two_sided_binomial_p(519, 1129, 0.5)
    print(f"  Exact two-sided binomial p-value for Paper Random aAcc 519/1129 (45.97%) vs 50%: {p_rand:.4f}")

    print("\n=== 5. Structural Decomposition of Control Pairs & Subcategories ===")
    all_no_pairs = sum(1 for v in pair_g.values() if all(str(r["gt_answer"]) == "0" for r in v))
    all_yes_pairs = sum(1 for v in pair_g.values() if all(str(r["gt_answer"]) == "1" for r in v))
    mixed_pairs = [v for v in pair_g.values() if len({str(r["gt_answer"]) for r in v}) == 2]
    pol_b_mixed = sum(1 for v in mixed_pairs if all(str(r["gt_answer"]) == "0" or r["filename"] is None for r in v))
    print(f"  Control pairs (N={len(pair_g)}): all-No={all_no_pairs} ({100*all_no_pairs/len(pair_g):.2f}%), all-Yes={all_yes_pairs} ({100*all_yes_pairs/len(pair_g):.2f}%), opposite-label={len(mixed_pairs)} ({100*len(mixed_pairs)/len(pair_g):.2f}%)")
    print(f"  Hard pairs (N={len(hard_g)}): all-No={sum(1 for v in hard_g.values() if all(str(r['gt_answer'])=='0' for r in v))}, all-Yes={sum(1 for v in hard_g.values() if all(str(r['gt_answer'])=='1' for r in v))}, mixed={sum(1 for v in hard_g.values() if len({str(r['gt_answer']) for r in v})==2)}")
    print(f"  Counterfactual on opposite-label control pairs only (N={len(mixed_pairs)}): Policy A qAcc=0/{len(mixed_pairs)} (0.00%), Policy B qAcc={pol_b_mixed}/{len(mixed_pairs)} ({100*pol_b_mixed/len(mixed_pairs):.2f}%)")

    by_sub: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in rows:
        by_sub[(r["category"], r["subcategory"])].append(r)
    print("\n  Per-subcategory 'No' share:")
    for (cat, sub), rs in sorted(by_sub.items()):
        no_all = sum(1 for r in rs if str(r["gt_answer"]) == "0")
        hrs = [r for r in rs if str(r["visual_input"]) == "2"]
        no_h = sum(1 for r in hrs if str(r["gt_answer"]) == "0")
        print(f"    {cat}/{sub:9s}: All {no_all:3d}/{len(rs):3d} ({100*no_all/len(rs):5.2f}%) | Hard {no_h:3d}/{len(hrs):3d} ({100*no_h/len(hrs):5.2f}%)")

    print("\n=== 6. Table 2 Ranking Comparison (15 LVLMs, GPT4-Assisted) & Denominator Check ===")
    denoms = (455, 346, 455, 430, 1129)
    max_resid = 0.0
    for name, q, f, e, h, a, _ in TABLE2_ROWS:
        for val, d in zip((q, f, e, h, a), denoms):
            k = round(val / 100.0 * d)
            resid = abs(val - round(100.0 * k / d, 2))
            max_resid = max(max_resid, resid)
    print(f"  Max rounding residual across all 90 Table 2 cells vs (455, 346, 455, 430, 1129): {max_resid:.2f} pp")

    lvlms_gpt4 = [row for row in TABLE2_ROWS if row[6] is not None and row[0] != "Random Chance (Paper)"]
    assert len(lvlms_gpt4) == 15
    for label, vals in [
        ("Policy A (Constant 'No')", (19.34, 12.14, 53.19, 58.14, 57.13)),
        ("Policy B ('No' / 'Uncertain')", (20.00, 12.14, 54.29, 58.14, 64.48)),
    ]:
        avg3 = (vals[0] + vals[1] + vals[4]) / 3.0
        beats = [sum(1 for m in lvlms_gpt4 if vals[i] > m[i + 1]) for i in range(5)]
        beats_avg = sum(1 for m in lvlms_gpt4 if avg3 > (m[1] + m[2] + m[5]) / 3.0)
        print(f"  {label}: beats qAcc={beats[0]}/15, fAcc={beats[1]}/15, Easy={beats[2]}/15, Hard={beats[3]}/15, aAcc={beats[4]}/15, Avg3={beats_avg}/15")

    r_all = pearson_r([m[6] for m in lvlms_gpt4], [m[4] for m in lvlms_gpt4])
    oss = [m for m in lvlms_gpt4 if not any(k in m[0] for k in ("GPT-4V", "Claude", "Gemini"))]
    assert len(oss) == 12
    r_oss = pearson_r([m[6] for m in oss], [m[4] for m in oss])
    print(f"  Table 3 Pct.Diff vs Table 2 Hard Acc correlation: r={r_all:.3f} (all 15 LVLMs), r={r_oss:.3f} (12 open-source LVLMs)")


if __name__ == "__main__":
    main()
