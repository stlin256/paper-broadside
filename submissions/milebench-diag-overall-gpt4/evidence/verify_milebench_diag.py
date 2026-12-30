#!/usr/bin/env python3
"""
Zero-dependency offline verification script for MileBench (arXiv:2404.18532v2)
Table 2 Overall Diagnostic aggregation inconsistency.

Normal control 1: All 20 non-GPT-4 models in Table 2 match (N-1 + N-2 + I-1) / 3
within <= 0.07 pp.
Normal control 2: All 3 closed-source models in Table 4 (Combined-image Set),
including GPT-4V itself (49.10 vs reported 49.1), match the 3-task mean.
Minimal counterexample: GPT-4V and GPT-4o in Table 2 (Multi-image Set) report
Overall Diag. = 99.4, matching (N-1 + N-2) / 2 and omitting I-1.

Python 3.9+, standard library only. No network calls or external files.
"""

from decimal import Decimal, ROUND_HALF_UP

# Sample counts from arXiv:2404.18532v2 Table 6 (Appendix B.1)
N1_N = 320  # TextNeedleInAHaystack
N2_N = 320  # ImageNeedleInAHaystack
I1_N = 600  # GPR1200 (Image Retrieval)
DIAG_TOTAL_N = N1_N + N2_N + I1_N  # 1240

# Table 2 (Multi-image Set) values from arXiv:2404.18532v2:
# (model, group, N-1, N-2, I-1, reported_Diag)
TABLE2_ROWS = [
    ("Random",        "baseline", 0.0,  0.0,  11.4, 5.5),
    ("GPT-4V",        "closed",   99.7, 99.1, 86.7, 99.4),
    ("GPT-4o",        "closed",   99.7, 99.1, 88.8, 99.4),
    ("Gemini 1.0",    "closed",   73.1, 27.5, 12.5, 37.7),
    ("Gemini 1.5",    "closed",   99.4, 96.3, 88.0, 94.5),
    ("Claude 3 Opus", "closed",   98.1, 72.5, 25.0, 65.2),
    ("ALLaVA-Longer", "open-img", 8.1,  0.0,  9.3,  5.8),
    ("Yi-VL",         "open-img", 12.5, 0.0,  10.7, 7.7),
    ("Cheetor",       "open-img", 17.8, 0.0,  8.5,  8.8),
    ("Qwen-VL-Chat",  "open-img", 35.3, 62.8, 13.5, 37.2),
    ("LLaVA-1.5-7B",  "open-img", 0.0,  0.0,  6.2,  2.1),
    ("MiniGPT-v2",    "open-img", 15.9, 0.0,  1.2,  5.7),
    ("VILA",          "open-img", 25.0, 0.3,  13.0, 12.8),
    ("LLaVA-1.6-7B",  "open-img", 10.6, 0.9,  10.2, 7.2),
    ("Mantis",        "open-img", 27.5, 0.0,  32.2, 19.9),
    ("Open flamingo", "open-img", 13.8, 0.0,  11.7, 8.5),
    ("LLaVA-1.5-13B", "open-img", 24.7, 0.0,  7.7,  10.8),
    ("LLaVA-1.6-13B", "open-img", 6.9,  1.9,  10.0, 6.3),
    ("Video-LLaMA-2", "open-vid", 0.0,  0.0,  4.5,  1.5),
    ("Valley",        "open-vid", 0.0,  7.7,  10.5, 6.1),
    ("VideoChat2",    "open-vid", 3.4,  0.0,  2.7,  2.0),
    ("LLaMA-VID",     "open-vid", 48.4, 0.0,  10.7, 19.7),
    ("LWM*",          "open-vid", 30.6, 0.0,  0.0,  10.2),
]

# Normal control from Table 4 (Combined-image Set), arXiv:2404.18532v2
TABLE4_CLOSED_CONTROL = [
    ("GPT-4V",        100.0, 9.1,  38.2, 49.1),
    ("Gemini 1.0",    71.3,  83.8, 26.5, 60.5),
    ("Claude 3 Opus", 100.0, 13.5, 18.5, 44.0),
]


def r1(x: float) -> str:
    return str(Decimal(str(x)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def check_integer_match(pct: float, n: int) -> list:
    """Return integer k such that 100*k/n rounds to pct (1 decimal)."""
    hits = []
    for k in range(n + 1):
        val = 100.0 * k / n
        if abs(round(val, 1) - pct) < 1e-9 or float(r1(val)) == pct:
            hits.append((k, val))
    return hits


def main() -> None:
    print("=== 1. Table 2 (Multi-image Set): all 23 rows ===")
    print(
        f"{'Model':14s} {'Group':8s} {'N-1':>5s} {'N-2':>5s} {'I-1':>5s} "
        f"{'Rep':>5s} {'3-task':>6s} {'2-task':>6s} {'Wtd':>6s} {'Rep-3t':>7s} {'Flag'}"
    )
    n_non_gpt_models = 0
    n_non_gpt_ok = 0
    max_ctrl_err = 0.0
    for model, group, n1, n2, i1, rep in TABLE2_ROWS:
        m3 = (n1 + n2 + i1) / 3.0
        m2 = (n1 + n2) / 2.0
        mw = (N1_N * n1 + N2_N * n2 + I1_N * i1) / DIAG_TOTAL_N
        diff = rep - m3
        if group != "baseline" and model not in ("GPT-4V", "GPT-4o"):
            n_non_gpt_models += 1
            max_ctrl_err = max(max_ctrl_err, abs(diff))
            if abs(diff) <= 0.1:
                n_non_gpt_ok += 1
                flag = "OK (3-task)"
            else:
                flag = "MISMATCH"
        elif model in ("GPT-4V", "GPT-4o"):
            flag = "MATCHES 2-task (omits I-1)" if abs(rep - m2) < 1e-9 else "OTHER"
        else:
            flag = "MATCHES weighted" if abs(rep - mw) <= 0.1 else "OTHER"
        print(
            f"{model:14s} {group:8s} {n1:5.1f} {n2:5.1f} {i1:5.1f} "
            f"{rep:5.1f} {m3:6.2f} {m2:6.2f} {mw:6.2f} {diff:+7.2f} {flag}"
        )
    print(
        f"Non-GPT-4 models matching 3-task mean within 0.1 pp: "
        f"{n_non_gpt_ok}/{n_non_gpt_models} (max |diff| = {max_ctrl_err:.2f} pp)"
    )
    assert n_non_gpt_ok == n_non_gpt_models == 20
    assert max_ctrl_err <= 0.07

    print("\n=== 2. Table 4 (Combined-image Set) closed-source normal control ===")
    for model, n1, n2, i1, rep in TABLE4_CLOSED_CONTROL:
        m3 = (n1 + n2 + i1) / 3.0
        m2 = (n1 + n2) / 2.0
        print(
            f"{model:14s} N-1={n1:5.1f} N-2={n2:5.1f} I-1={i1:5.1f} "
            f"Rep={rep:5.1f} 3-task={m3:6.2f} (diff={rep - m3:+.2f}) 2-task={m2:6.2f}"
        )
        assert abs(rep - m3) <= 0.05

    print("\n=== 3. Exact integer-count plausibility for GPT-4V, GPT-4o, Gemini 1.5 ===")
    exact_results = {}
    for name, n1_p, n2_p, i1_p, rep in [
        ("GPT-4V",     99.7, 99.1, 86.7, 99.4),
        ("GPT-4o",     99.7, 99.1, 88.8, 99.4),
        ("Gemini 1.5", 99.4, 96.3, 88.0, 94.5),
    ]:
        h1 = check_integer_match(n1_p, N1_N)
        h2 = check_integer_match(n2_p, N2_N)
        hi = check_integer_match(i1_p, I1_N)
        assert len(h1) == len(h2) == len(hi) == 1
        k1, v1 = h1[0]
        k2, v2 = h2[0]
        ki, vi = hi[0]
        exact_2t = (v1 + v2) / 2.0
        exact_3t = (v1 + v2 + vi) / 3.0
        exact_wt = (k1 + k2 + ki) / DIAG_TOTAL_N * 100.0
        exact_results[name] = (exact_2t, exact_3t, exact_wt)
        print(f"{name}:")
        print(f"  N-1={n1_p} (n={N1_N}): {k1}/{N1_N} = {v1:.4f}%")
        print(f"  N-2={n2_p} (n={N2_N}): {k2}/{N2_N} = {v2:.4f}%")
        print(f"  I-1={i1_p} (n={I1_N}): {ki}/{I1_N} = {vi:.4f}%")
        print(f"  Exact 2-task mean = {exact_2t:.4f}% (round1={r1(exact_2t)})")
        print(f"  Exact 3-task mean = {exact_3t:.4f}% (round1={r1(exact_3t)}) vs reported {rep}%")
        print(f"  Exact weighted    = {exact_wt:.4f}% (round1={r1(exact_wt)})")
        print(f"  Overstatement (rep - exact_3t)      = {rep - exact_3t:+.4f} pp")
        print(f"  Overstatement (exact_2t - exact_3t) = {exact_2t - exact_3t:+.4f} pp")

    assert r1(exact_results["GPT-4V"][0]) == "99.4"
    assert r1(exact_results["GPT-4o"][0]) == "99.4"
    assert r1(exact_results["Gemini 1.5"][1]) == "94.5"

    print("\n=== 4. Closed-source average (Section 4.2.1 claim) ===")
    v2_rep = [99.4, 99.4, 37.7, 94.5, 65.2]
    v2_3t = [
        (99.7 + 99.1 + 86.7) / 3,
        (99.7 + 99.1 + 88.8) / 3,
        (73.1 + 27.5 + 12.5) / 3,
        (99.4 + 96.3 + 88.0) / 3,
        (98.1 + 72.5 + 25.0) / 3,
    ]
    v1_rep = [99.4, 37.7, 94.5, 65.2]
    v1_3t = [
        (99.7 + 99.1 + 86.7) / 3,
        (73.1 + 27.5 + 12.5) / 3,
        (99.4 + 96.3 + 88.0) / 3,
        (98.1 + 72.5 + 25.0) / 3,
    ]
    print(
        f"v2 (5 closed models): reported mean = {sum(v2_rep) / len(v2_rep):.2f}% (text: 79.2%) "
        f"vs 3-task mean = {sum(v2_3t) / len(v2_3t):.2f}% "
        f"(diff={sum(v2_rep) / len(v2_rep) - sum(v2_3t) / len(v2_3t):+.2f} pp)"
    )
    print(
        f"v1 (4 closed models): reported mean = {sum(v1_rep) / len(v1_rep):.2f}% (text: 74.2%) "
        f"vs 3-task mean = {sum(v1_3t) / len(v1_3t):.2f}% "
        f"(diff={sum(v1_rep) / len(v1_rep) - sum(v1_3t) / len(v1_3t):+.2f} pp)"
    )

    print("\n=== 5. Gap to Gemini 1.5 (Table 2) ===")
    g15_3t = (99.4 + 96.3 + 88.0) / 3.0
    g4v_3t = (99.7 + 99.1 + 86.7) / 3.0
    g4o_3t = (99.7 + 99.1 + 88.8) / 3.0
    print(f"GPT-4V - Gemini 1.5: reported = {99.4 - 94.5:+.2f} pp | 3-task = {g4v_3t - g15_3t:+.2f} pp")
    print(f"GPT-4o - Gemini 1.5: reported = {99.4 - 94.5:+.2f} pp | 3-task = {g4o_3t - g15_3t:+.2f} pp")
    print("ALL CHECKS PASSED.")


if __name__ == "__main__":
    main()
