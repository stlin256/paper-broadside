#!/usr/bin/env python3
"""Independent zero-dependency offline verification for MMMU-Pro (arXiv:2409.02813v3, ACL 2025).

Checks Appendix 'Approximating Human Expert Performance' (appendix/X_human_performance.tex):
  1. Primary finding: Eq. (2) (\\label{eq:human2}) substitutes Num_{w/o Sol} / Num_{total}
     for the random-guessing probability instead of 1/K (e.g., 1/10 for 10-option MCQs).
  2. Corroborating table replay (tab:human_overall_results, Table 5 in ACL 2025):
     - Medium (raw sum = 577): 30/30 subjects match round_half_up(wo^2 / N); nonlinear
       aggregation yields sub_sum=464, disc_sum=465, reported Overall=466 (pooled Eq. 2).
     - High (raw sum = 577): 30/30 subjects match round_half_up(wo^2 / N), but
       Tech & Eng. High (124 vs 125) and Overall (493 vs 495) contradict pooled Eq. (2).
     - Low (STATIC INFERENCE reconstruction): all 37 rows duplicate w/ Sol.(w) into
       w/o Sol.(c) (Overall 22/95 | 95/413, sum=625 != 577). Reconstructing
       wo_c_true=printed wo_w (22) and wo_w_true=N-wo_c_true-ws_w-ws_c (47) restores
       sum=577, matches Table 1 Std(4)=75.4% (75.39%), matches 30/30 subjects under Eq. (2),
       and matches Overall=156/421.

Pure Python 3.9+ stdlib only; no network requests, no external dependencies.
License: MITNC-1.0 (No Claude).
"""

import math
from typing import Dict, List, Tuple

# (name, discipline, low_wo_w, low_wo_c, low_ws_w, low_ws_c, low_est_w, low_est_c, low_acc,
#                    med_wo_w, med_wo_c, med_ws_w, med_ws_c, med_est_w, med_est_c, med_acc,
#                    hi_wo_w,  hi_wo_c,  hi_ws_w,  hi_ws_c,  hi_est_w,  hi_est_c,  hi_acc)
# Verbatim values from arXiv:2409.02813v3 appendix/X_human_performance.tex (tab:human_overall_results).
SUBJECTS: List[Tuple] = [
    ("Art",             "Art & Design",   2, 2,  2, 14,  4, 14, 77.8,  1, 0,  1, 16,  2, 16, 88.9,  0, 1,  0, 17,  1, 17, 94.4),
    ("Art Theory",      "Art & Design",   1, 2,  2, 18,  5, 18, 78.3,  1, 1,  2, 19,  4, 19, 82.6,  1, 1,  3, 18,  5, 18, 78.3),
    ("Design",          "Art & Design",   1, 4,  4, 10,  5, 10, 66.7,  1, 0,  2, 12,  3, 12, 80.0,  1, 0,  1, 13,  2, 13, 86.7),
    ("Music",           "Art & Design",   0, 3,  3, 22,  6, 22, 78.6,  2, 0,  3, 23,  5, 23, 82.1,  2, 0,  2, 24,  4, 24, 85.7),
    ("Accounting",      "Business",       0, 3,  3, 19,  6, 19, 76.0,  2, 0,  1, 22,  3, 22, 88.0,  0, 2,  1, 22,  3, 22, 88.0),
    ("Economics",       "Business",       0, 4,  4, 13,  5, 13, 72.2,  1, 0,  1, 16,  2, 16, 88.9,  1, 0,  0, 17,  1, 17, 94.4),
    ("Finance",         "Business",       1, 2,  2, 15,  4, 15, 78.9,  0, 0,  1, 18,  1, 18, 94.7,  0, 0,  2, 17,  2, 17, 89.5),
    ("Manage",          "Business",       2, 2,  2,  8,  4,  9, 69.2,  1, 1,  2,  9,  4,  9, 69.2,  1, 1,  2,  9,  4,  9, 69.2),
    ("Marketing",       "Business",       1, 0,  0, 18,  2, 18, 90.0,  0, 0,  1, 19,  1, 19, 95.0,  0, 0,  0, 20,  0, 20, 100.0),
    ("Biology",         "Science",        0, 5,  5, 13,  7, 13, 65.0,  2, 0,  5, 13,  7, 13, 65.0,  1, 1,  5, 13,  7, 13, 65.0),
    ("Chemistry",       "Science",        0, 3,  3, 14,  4, 14, 77.8,  0, 1,  2, 15,  3, 15, 83.3,  1, 0,  2, 15,  3, 15, 83.3),
    ("Geography",       "Science",        2, 0,  0,  8,  2,  8, 80.0,  0, 0,  1,  9,  1,  9, 90.0,  0, 0,  1,  9,  1,  9, 90.0),
    ("Math",            "Science",        1, 4,  4, 14,  7, 14, 66.7,  1, 0,  1, 19,  2, 19, 90.5,  1, 0,  1, 19,  2, 19, 90.5),
    ("Physics",         "Science",        0, 0,  0, 23,  1, 23, 95.8,  0, 0,  1, 23,  1, 23, 95.8,  0, 0,  0, 24,  0, 24, 100.0),
    ("Basic Med.",      "Health & Med.",  2, 2,  2,  9,  4, 10, 71.4,  1, 0,  2, 11,  3, 11, 78.6,  1, 0,  1, 12,  2, 12, 85.7),
    ("Clinical Med.",   "Health & Med.",  1, 6,  6,  8,  9,  9, 50.0,  3, 0,  5, 10,  7, 11, 61.1,  2, 1,  1, 14,  3, 15, 83.3),
    ("Diagnostics",     "Health & Med.",  0, 6,  6, 14,  9, 14, 60.9,  3, 0,  4, 16,  7, 16, 69.6,  2, 1,  2, 18,  5, 18, 78.3),
    ("Pharmacy",        "Health & Med.",  0, 3,  3, 13,  4, 13, 76.5,  1, 0,  3, 13,  4, 13, 76.5,  0, 1,  1, 15,  2, 15, 88.2),
    ("Public Health",   "Health & Med.",  0, 5,  5, 14,  6, 14, 70.0,  1, 0,  3, 16,  4, 16, 80.0,  0, 1,  1, 18,  2, 18, 90.0),
    ("History",         "Humani. & Soc.", 1, 4,  4,  4,  6,  4, 40.0,  1, 0,  1,  8,  2,  8, 80.0,  0, 1,  1,  8,  2,  8, 80.0),
    ("Literature",      "Humani. & Soc.", 2, 2,  2, 15,  5, 16, 76.2,  1, 2,  2, 16,  5, 16, 76.2,  2, 1,  0, 18,  3, 18, 85.7),
    ("Sociology",       "Humani. & Soc.", 0, 5,  5,  8,  7,  9, 56.3,  1, 2,  4,  9,  6, 10, 62.5,  2, 1,  2, 11,  4, 12, 75.0),
    ("Psychology",      "Humani. & Soc.", 2, 3,  3, 13,  6, 13, 68.4,  0, 1,  2, 16,  3, 16, 84.2,  1, 0,  2, 16,  3, 16, 84.2),
    ("Agriculture",     "Tech & Eng.",    0, 6,  6, 10,  9, 10, 52.6,  1, 2,  5, 11,  8, 11, 57.9,  2, 1,  2, 14,  5, 14, 73.7),
    ("Archi. Eng.",     "Tech & Eng.",    2, 2,  2, 17,  5, 17, 77.3,  1, 1,  2, 18,  4, 18, 81.8,  1, 1,  0, 20,  2, 20, 90.9),
    ("Computer Sci.",   "Tech & Eng.",    0, 0,  0, 17,  2, 17, 89.5,  1, 0,  1, 17,  2, 17, 89.5,  0, 1,  2, 16,  3, 16, 84.2),
    ("Electronics",     "Tech & Eng.",    0, 0,  0,  8,  1,  8, 88.9,  0, 0,  0,  9,  0,  9, 100.0, 0, 0,  0,  9,  0,  9, 100.0),
    ("Energy Power",    "Tech & Eng.",    0, 4,  4, 20,  6, 20, 76.9,  2, 0,  4, 20,  6, 20, 76.9,  1, 1,  1, 23,  3, 23, 88.5),
    ("Materials",       "Tech & Eng.",    0, 3,  3, 22,  5, 22, 81.5,  1, 1,  3, 22,  5, 22, 81.5,  1, 1,  2, 23,  4, 23, 85.2),
    ("Mechanical Eng.", "Tech & Eng.",    1, 10, 10, 12, 13, 12, 48.0, 3, 0,  5, 17,  8, 17, 68.0,  1, 2,  3, 19,  6, 19, 76.0),
]

DISCIPLINES: Dict[str, Tuple] = {
    "Art & Design":   ((15, 11, 64, 19, 65, 77.4), (6,  8, 70, 14, 70, 83.3), (6,  6, 72, 12, 72, 85.7)),
    "Business":       ((15, 11, 73, 21, 74, 77.9), (5,  6, 84, 11, 84, 88.4), (5,  5, 85, 10, 85, 89.5)),
    "Science":        ((15, 12, 72, 20, 73, 78.5), (4, 10, 79, 14, 79, 84.9), (4,  9, 80, 13, 80, 86.0)),
    "Health & Med.":  ((25, 22, 58, 32, 60, 65.2), (9, 17, 66, 25, 67, 72.8), (9,  6, 77, 14, 78, 84.8)),
    "Humani. & Soc.": ((19, 14, 40, 24, 42, 63.6), (8,  9, 49, 16, 50, 75.8), (8,  5, 53, 12, 54, 81.8)),
    "Tech & Eng.":    ((28, 25, 106, 39, 108, 73.5), (13, 20, 114, 32, 115, 78.2), (13, 10, 124, 23, 124, 84.4)),
}

OVERALL: Dict[str, Tuple] = {
    "Low":    (22, 95, 95, 413, 156, 421, 73.0, 75.4),
    "Medium": (33, 12, 70, 462, 111, 466, 80.8, 82.1),
    "High":   (25, 20, 41, 491,  84, 493, 85.4, 88.6),
}


def rhu(x: float) -> int:
    """Round half up for non-negative numbers."""
    return int(math.floor(x + 0.5))


def eq2_estimate(ws_c: int, wo: int, total: int) -> int:
    """Paper Eq. (2): Num_{w/Sol(c)} + round((Num_{w/oSol} / Num_total) * Num_{w/oSol})."""
    return ws_c + rhu((wo / total) * wo)


def uniform_k_estimate(ws_c: int, wo: int, p_guess: float) -> int:
    """Standard uniform guessing correction: Num_{w/Sol(c)} + round(p_guess * Num_{w/oSol})."""
    return ws_c + rhu(p_guess * wo)


def main() -> None:
    print("=== 1. Normal Control & Minimal Counterexample for Eq. (2) ===")
    ws_c, wo, N, K = 80, 10, 100, 10
    c_eq2 = eq2_estimate(ws_c, wo, N)
    c_uni = uniform_k_estimate(ws_c, wo, 1.0 / K)
    print(f"Control (N={N}, ws_c={ws_c}, wo={wo}, K={K}, wo/N={wo/N:.2f}): Eq2={c_eq2}, Uniform(1/K)={c_uni}")
    assert c_eq2 == c_uni == 81

    ws_c2, wo2 = 50, 50
    m_eq2 = eq2_estimate(ws_c2, wo2, N)
    m_uni = uniform_k_estimate(ws_c2, wo2, 1.0 / K)
    print(
        f"Counterexample (N={N}, ws_c={ws_c2}, wo={wo2}, K={K}, wo/N={wo2/N:.2f}): "
        f"Eq2={m_eq2} ({m_eq2/N*100:.1f}%), Uniform(1/K)={m_uni} ({m_uni/N*100:.1f}%), "
        f"gap={m_eq2 - m_uni:+d} pp"
    )
    assert m_eq2 == 75 and m_uni == 55

    e_eq2 = eq2_estimate(0, 100, 100)
    e_uni = uniform_k_estimate(0, 100, 0.1)
    print(f"Extreme (N=100, ws_c=0, wo=100, K=10): Eq2={e_eq2} (100.0%), Uniform(1/K)={e_uni} (10.0%)")
    assert e_eq2 == 100 and e_uni == 10

    print("\n=== 2. Exact Replay of Medium & High (30 subjects each, uncorrupted counts) ===")
    for lvl, off in (("Medium", 9), ("High", 16)):
        hits = 0
        sub_est_sum = 0
        for row in SUBJECTS:
            wo_w, wo_c, ws_w, ws_c, est_w, est_c, acc = row[off:off + 7]
            N_i = est_w + est_c
            assert wo_w + wo_c + ws_w + ws_c == N_i, f"{lvl} {row[0]} raw sum mismatch"
            if eq2_estimate(ws_c, wo_w + wo_c, N_i) == est_c:
                hits += 1
            sub_est_sum += est_c
        wo_w, wo_c, ws_w, ws_c, est_w, est_c, rep_acc, std4 = OVERALL[lvl]
        N_all = est_w + est_c
        assert wo_w + wo_c + ws_w + ws_c == N_all == 577
        pooled_eq2 = eq2_estimate(ws_c, wo_w + wo_c, N_all)
        raw_std4 = 100.0 * (ws_c + wo_c) / N_all
        disc_sum = sum(DISCIPLINES[d][1 if lvl == "Medium" else 2][4] for d in DISCIPLINES)
        print(
            f"{lvl:6s}: subject Eq2 matches={hits}/30 | raw_sum={wo_w+wo_c+ws_w+ws_c} | "
            f"raw_Std4={raw_std4:.2f}% (Tbl1={std4}%)"
        )
        print(
            f"        Est(c): sub_sum={sub_est_sum} ({sub_est_sum/577*100:.2f}%), "
            f"disc_sum={disc_sum} ({disc_sum/577*100:.2f}%), "
            f"reported_Overall={est_c} ({est_c/577*100:.2f}%, Tbl={rep_acc}%), "
            f"pooled_Eq2={pooled_eq2} ({pooled_eq2/577*100:.2f}%)"
        )
        p10 = uniform_k_estimate(ws_c, wo_w + wo_c, 0.1)
        p128 = uniform_k_estimate(ws_c, wo_w + wo_c, 0.128)
        print(
            f"        Sensitivity: p=1/10 -> {p10}/577 ({p10/577*100:.2f}%), "
            f"p=0.128 (Tbl1 Random) -> {p128}/577 ({p128/577*100:.2f}%)"
        )

    te_wo, te_ws_w, te_ws_c, te_est_w, te_est_c, te_acc = DISCIPLINES["Tech & Eng."][2]
    te_tot = te_est_w + te_est_c
    te_eq2 = eq2_estimate(te_ws_c, te_wo, te_tot)
    print(
        f"  Check Tech & Eng. High: wo={te_wo}, ws_c={te_ws_c}, N={te_tot}, "
        f"wo^2/N={te_wo**2/te_tot:.3f} -> Eq2={te_eq2} vs reported={te_est_c} (acc={te_acc}%)"
    )

    print("\n=== 3. Forensic Reconstruction of Low (STATIC INFERENCE: all 37 rows have ws_w == wo_c_tbl) ===")
    all_dup = all(row[3] == row[4] for row in SUBJECTS)
    oww, owc, osw, osc, oew, oec, orep, ostd4 = OVERALL["Low"]
    print(f"All 30 subjects have wo_c_tbl == ws_w_tbl: {all_dup}")
    print(f"Reported Overall Low raw sum: {oww}+{owc}+{osw}+{osc} = {oww+owc+osw+osc} (expected 577, excess={oww+owc+osw+osc-577})")

    hits_rec = 0
    sum_wo_c_true = sum_wo_w_true = sum_ws_w = sum_ws_c = sum_est_c = 0
    for row in SUBJECTS:
        wo_c_true, _wo_c_dup, ws_w_true, ws_c, est_w, est_c, _acc = row[2:9]
        N_i = est_w + est_c
        wo_w_true = N_i - wo_c_true - ws_w_true - ws_c
        assert wo_w_true >= 0, f"Negative reconstructed wo_w for {row[0]}"
        if eq2_estimate(ws_c, wo_c_true + wo_w_true, N_i) == est_c:
            hits_rec += 1
        sum_wo_c_true += wo_c_true
        sum_wo_w_true += wo_w_true
        sum_ws_w += ws_w_true
        sum_ws_c += ws_c
        sum_est_c += est_c

    wo_true_all = sum_wo_c_true + sum_wo_w_true
    pooled_low_eq2 = eq2_estimate(sum_ws_c, wo_true_all, 577)
    raw_low_std4 = 100.0 * (sum_ws_c + sum_wo_c_true) / 577.0
    disc_sum_low = sum(DISCIPLINES[d][0][4] for d in DISCIPLINES)
    print(
        f"Reconstructed Low counts: wo_w={sum_wo_w_true}, wo_c={sum_wo_c_true} (wo={wo_true_all}), "
        f"ws_w={sum_ws_w}, ws_c={sum_ws_c} -> sum={wo_true_all+sum_ws_w+sum_ws_c}"
    )
    print(f"Reconstructed Low raw Std(4): ({sum_ws_c}+{sum_wo_c_true})/577 = {raw_low_std4:.2f}% (Tbl1={ostd4}%)")
    print(f"Reconstructed Low subject Eq2 matches: {hits_rec}/30")
    print(
        f"Est(c): sub_sum={sum_est_c} ({sum_est_c/577*100:.2f}%), "
        f"disc_sum={disc_sum_low} ({disc_sum_low/577*100:.2f}%), "
        f"reported_Overall={oec} ({oec/577*100:.2f}%, Tbl={orep}%), "
        f"pooled_Eq2(wo=69)={pooled_low_eq2} ({pooled_low_eq2/577*100:.2f}%)"
    )
    print(f"Naive Eq2 on printed wo=22+95=117: {eq2_estimate(413, 117, 577)}/577 ({eq2_estimate(413, 117, 577)/577*100:.2f}%)")
    p10_low = uniform_k_estimate(sum_ws_c, wo_true_all, 0.1)
    p128_low = uniform_k_estimate(sum_ws_c, wo_true_all, 0.128)
    print(
        f"Sensitivity (wo=69): p=1/10 -> {p10_low}/577 ({p10_low/577*100:.2f}%), "
        f"p=0.128 -> {p128_low}/577 ({p128_low/577*100:.2f}%)"
    )


if __name__ == "__main__":
    main()
