#!/usr/bin/env python3
"""
Independent verification script for the ASVspoof 5 Track 2 min t-DCF index bug.

License: MIT
Target repository: https://github.com/asvspoof-challenge/asvspoof5
Expected commit:   fe23d3053a0889b305d98c9e4cadf418c213d972

What this script verifies:
  1. Static source check of evaluation-package/calculate_metrics.py,
     calculate_modules.py, and calculate_metrics_full.py.
  2. Verbatim execution of evaluation-package on the shipped
     Tool-score-fusion/dev_scores_label.csv (29,548 trials), comparing:
       - buggy verbatim path (asv_scores_org passed -> L119 uses tmp[2] = Pmiss_spoof_asv)
       - corrected path (tmp[3] = Pfa_spoof_asv)
       - default fallback path (asv_scores_org=None -> hardcoded dev-set constants)
  3. Distribution-free mathematical upper bounds on published Track 2 evaluation
     min t-DCF values (arXiv:2408.08739v1 Table 5 & arXiv:2601.03944v3 Fig. 3),
     anchored to published REF min a-DCF = 0.6869 and organizers' ASV EER = 5.22%
     (arXiv:2502.08857v4 Table 5).
  4. Optional vector extraction of all 13 plotted min t-DCF markers in
     arXiv:2601.03944v3 Fig. 3 (fig_results_t2_closed.pdf / fig_results_t2_open.pdf)
     when --fig-dir is provided (requires pymupdf).

Dependencies: Python 3 + numpy (optional: pymupdf for --fig-dir).
"""

import argparse
import csv
import json
import subprocess
import sys
import types
from pathlib import Path

import numpy as np


# ASVspoof 5 Track 2 cost model (calculate_metrics.py:71-86; arXiv:2408.08739v1 Sec. 3.2)
P_SPOOF = 0.05
P_TAR = (1.0 - P_SPOOF) * 0.99   # 0.9405
P_NON = (1.0 - P_SPOOF) * 0.01   # 0.0095
C_MISS = 1.0
C_FA_NON = 10.0
C_FA_SPF = 10.0

TDCF_COST_MODEL = {
    "Pspoof": P_SPOOF,
    "Ptar": P_TAR,
    "Pnon": P_NON,
    "Cmiss": C_MISS,
    "Cfa": C_FA_NON,
    "Cfa_spoof": C_FA_SPF,
    "Cmiss_asv": 1.0,
    "Cfa_asv": 10.0,
    "Cmiss_cm": 1.0,
    "Cfa_cm": 10.0,
}

# Published Track 1 & Track 2 statistics (arXiv:2408.08739v1 Tables 4-5;
# arXiv:2601.03944v3 Table II, Table III, Fig. 3; arXiv:2502.08857v4 Table 5)
EVAL_TRACK1_BONA = 138688
EVAL_TRACK1_SPOOF = 542086
EVAL_TRACK2_BONA = 100708
EVAL_TRACK2_SPOOF = 395924

PUBLISHED_REF_MIN_ADCF = 0.6869
PUBLISHED_ASV_EVAL_EER = 0.0522  # 5.22% (arXiv:2502.08857v4 Table 5, p. 23)

PUBLISHED_SYSTEMS_BOTH_TRACKS = [
    # (id, condition, t1_minDCF, t1_eer_pct, t2_min_aDCF, t2_pub_min_tDCF, t2_teer_pct)
    ("T36", "Open",   0.0936,  3.41, 0.1203, 0.4291,  4.54),
    ("T23", "Open",   0.1124,  4.16, 0.1492, 0.4075,  4.63),
    ("T06", "Open",   0.1348,  5.02, 0.1295, 0.4372,  5.43),
    ("T29", "Open",   0.1549,  5.37, 0.1410, 0.4690,  5.48),
    ("T47", "Closed", 0.2660,  9.18, 0.3173, 0.5261,  7.49),
    ("T24", "Closed", 0.2975, 10.43, 0.2954, 0.6175,  9.58),
    ("T23", "Closed", 0.5312, 20.13, 0.4513, 0.8279, 49.34),
    ("B03", "Closed", 0.7106, 29.12, 0.6806, 0.9295, 28.78),
]

PUBLISHED_TABLE5_TDCF = {
    "closed": [
        ("T24", 0.6175),
        ("T47", 0.5261),
        ("#6",  0.7783),
        ("#8",  0.7007),
        ("T23", 0.8279),
        ("#12", 0.9073),
        ("B03", 0.9295),
    ],
    "open": [
        ("T39", 0.4584),
        ("T36", 0.4291),
        ("T06", 0.4372),
        ("T29", 0.4690),
        ("T23", 0.4075),
        ("#7",  0.5430),
    ],
}


def get_git_head(repo: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return out.strip()
    except Exception:
        return "unknown"


def check_source_lines(repo: Path) -> dict:
    calc_metrics = (repo / "evaluation-package" / "calculate_metrics.py").read_text(encoding="utf-8").splitlines()
    calc_modules = (repo / "evaluation-package" / "calculate_modules.py").read_text(encoding="utf-8").splitlines()
    calc_full = (repo / "evaluation-package" / "calculate_metrics_full.py").read_text(encoding="utf-8").splitlines()

    def line_at(lines, lineno):
        return lines[lineno - 1].strip() if 1 <= lineno <= len(lines) else None

    return {
        "calculate_metrics_py": {
            "L101": line_at(calc_metrics, 101),
            "L102": line_at(calc_metrics, 102),
            "L103": line_at(calc_metrics, 103),
            "L115": line_at(calc_metrics, 115),
            "L117": line_at(calc_metrics, 117),
            "L118": line_at(calc_metrics, 118),
            "L119": line_at(calc_metrics, 119),
            "L185": line_at(calc_metrics, 185),
            "L186": line_at(calc_metrics, 186),
            "bug_confirmed_tmp2_assigned_to_Pfa_spf_ASV_org": (
                line_at(calc_metrics, 119) == "Pfa_spf_ASV_org = tmp[2]"
            ),
        },
        "calculate_modules_py": {
            "L31": line_at(calc_modules, 31),
            "L32": line_at(calc_modules, 32),
            "L34": line_at(calc_modules, 34),
            "L263": line_at(calc_modules, 263),
            "L294": line_at(calc_modules, 294),
            "L373": line_at(calc_modules, 373),
            "L374": line_at(calc_modules, 374),
            "L375": line_at(calc_modules, 375),
            "L386": line_at(calc_modules, 386),
            "L389": line_at(calc_modules, 389),
            "return_tuple_confirmed": (
                line_at(calc_modules, 34)
                == "return Pfa_asv, Pmiss_asv, Pmiss_spoof_asv, Pfa_spoof_asv"
            ),
            "compute_tDCF_uses_Pfa_spoof_asv_directly": (
                "Pfa_spoof_asv" in (line_at(calc_modules, 375) or "")
            ),
        },
        "calculate_metrics_full_py": {
            "L209": line_at(calc_full, 209),
            "L223": line_at(calc_full, 223),
            "L229": line_at(calc_full, 229),
            "L230": line_at(calc_full, 230),
            "passes_asv_scores_org_to_calculate_aDCF_tdcf_tEER": (
                line_at(calc_full, 229) == "asv_scores_org = asv_scores_org,"
            ),
        },
    }


def tdcf_weights(pfa_non: float, pmiss: float, pfa_spf: float) -> dict:
    c0 = P_TAR * C_MISS * pmiss + P_NON * C_FA_NON * pfa_non
    c1 = P_TAR * C_MISS - c0
    c2 = P_SPOOF * C_FA_SPF * pfa_spf
    tdef = c0 + min(c1, c2)
    return {
        "C0": float(c0),
        "C1": float(c1),
        "C2": float(c2),
        "tDCF_default": float(tdef),
        "error_free_cm_floor": float(c0 / tdef),
        "norm_w_miss": float(c1 / tdef),
        "norm_w_fa": float(c2 / tdef),
        "slope_ratio_C1_over_C2": float(c1 / c2) if c2 > 0 else float("inf"),
    }


def verify_on_shipped_dev_csv(repo: Path) -> dict:
    eval_pkg_dir = repo / "evaluation-package"
    dev_csv = repo / "Tool-score-fusion" / "dev_scores_label.csv"

    # Load dev_scores_label.csv with stdlib csv (no pandas needed)
    asv_list, cm_list, lab_list = [], [], []
    with dev_csv.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            asv_list.append(float(row["asv_score"]))
            cm_list.append(float(row["cm_score"]))
            lab_list.append(float(row["sasv_label"]))

    asv_scores = np.asarray(asv_list, dtype=np.float64)
    cm_scores = np.asarray(cm_list, dtype=np.float64)
    labels = np.asarray(lab_list, dtype=np.float64)

    # Import verbatim evaluation-package modules (stubbing pandas only if unavailable)
    pandas_stubbed = False
    if "pandas" not in sys.modules:
        try:
            import pandas  # noqa: F401
        except ImportError:
            sys.modules["pandas"] = types.ModuleType("pandas")
            pandas_stubbed = True

    sys.path.insert(0, str(eval_pkg_dir))
    try:
        import calculate_metrics as cm_pkg
        import calculate_modules as mod
        import util
    finally:
        sys.path.pop(0)
        if pandas_stubbed:
            sys.modules.pop("pandas", None)

    # Label mapping per Tool-score-fusion/score-fusion.py:41-49:
    # 1.0 = target bonafide, 2.0 = nontarget bonafide, 0.0 = spoof
    asv_keys = np.where(
        labels == 1.0,
        util.g_asv_tar,
        np.where(labels == 2.0, util.g_asv_non, util.g_asv_spf),
    )
    cm_keys = np.where(labels == 0.0, util.g_cm_spf, util.g_cm_bon)

    tar_asv = asv_scores[asv_keys == util.g_asv_tar]
    non_asv = asv_scores[asv_keys == util.g_asv_non]
    spf_asv = asv_scores[asv_keys == util.g_asv_spf]
    bona_cm = cm_scores[cm_keys == util.g_cm_bon]
    spoof_cm = cm_scores[cm_keys == util.g_cm_spf]

    eer_asv, _, _, _, asv_thr = mod.compute_eer(tar_asv, non_asv)
    tmp = mod.obtain_asv_error_rates(tar_asv, non_asv, spf_asv, asv_thr)
    pfa_asv, pmiss_asv, pmiss_spf_asv, pfa_spf_asv = [float(x) for x in tmp]

    eer_cm, frr_cm, far_cm, thr_cm, _ = mod.compute_eer(bona_cm, spoof_cm)
    mindcf_cm, _ = mod.compute_mindcf(frr_cm, far_cm, thr_cm, P_SPOOF, C_MISS, C_FA_SPF)

    # 1) Verbatim buggy call (asv_scores_org passed -> L119 assigns tmp[2])
    adcf_bug, tdcf_bug_verbatim, teer_bug = cm_pkg.calculate_aDCF_tdcf_tEER(
        cm_scores=cm_scores,
        asv_scores=asv_scores,
        sasv_scores=asv_scores,
        cm_keys=cm_keys,
        asv_keys=asv_keys,
        output_file="",
        printout=False,
        asv_scores_org=asv_scores,
        asv_keys_org=asv_keys,
    )

    # 2) Verbatim default fallback call (asv_scores_org=None -> hardcoded L101-103)
    adcf_def, tdcf_def_verbatim, teer_def = cm_pkg.calculate_aDCF_tdcf_tEER(
        cm_scores=cm_scores,
        asv_scores=asv_scores,
        sasv_scores=asv_scores,
        cm_keys=cm_keys,
        asv_keys=asv_keys,
        output_file="",
        printout=False,
        asv_scores_org=None,
        asv_keys_org=None,
    )

    # 3) Direct compute_tDCF curves for buggy (tmp[2]) vs fixed (tmp[3])
    curve_bug, cm_thrs_bug = mod.compute_tDCF(
        bona_cm, spoof_cm, pfa_asv, pmiss_asv, pmiss_spf_asv, TDCF_COST_MODEL, False
    )
    curve_fix, cm_thrs_fix = mod.compute_tDCF(
        bona_cm, spoof_cm, pfa_asv, pmiss_asv, pfa_spf_asv, TDCF_COST_MODEL, False
    )

    idx_bug = int(np.argmin(curve_bug))
    idx_fix = int(np.argmin(curve_fix))
    tdcf_bug_curve = float(curve_bug[idx_bug])
    tdcf_fix_curve = float(curve_fix[idx_fix])

    assert abs(float(tdcf_bug_verbatim) - tdcf_bug_curve) < 1e-15
    assert abs((pmiss_spf_asv + pfa_spf_asv) - 1.0) < 1e-15

    return {
        "dataset": "Tool-score-fusion/dev_scores_label.csv",
        "trial_counts": {
            "total": int(labels.size),
            "target_bonafide_label_1": int(tar_asv.size),
            "nontarget_bonafide_label_2": int(non_asv.size),
            "spoof_label_0": int(spf_asv.size),
        },
        "standalone_cm": {
            "minDCF": round(float(mindcf_cm), 6),
            "EER_pct": round(float(eer_cm * 100.0), 4),
        },
        "asv_at_eer_threshold": {
            "EER_pct": round(float(eer_asv * 100.0), 6),
            "threshold": round(float(asv_thr), 10),
            "tmp_0_Pfa_asv": round(pfa_asv, 10),
            "tmp_1_Pmiss_asv": round(pmiss_asv, 10),
            "tmp_2_Pmiss_spoof_asv_BUGGY": round(pmiss_spf_asv, 10),
            "tmp_3_Pfa_spoof_asv_CORRECT": round(pfa_spf_asv, 10),
            "tmp2_plus_tmp3": round(pmiss_spf_asv + pfa_spf_asv, 12),
        },
        "metrics_comparison": {
            "min_tDCF_buggy_tmp2_verbatim": round(float(tdcf_bug_verbatim), 6),
            "min_tDCF_fixed_tmp3": round(tdcf_fix_curve, 6),
            "min_tDCF_hardcoded_fallback": round(float(tdcf_def_verbatim), 6),
            "buggy_minus_fixed": round(float(tdcf_bug_verbatim) - tdcf_fix_curve, 6),
            "buggy_over_fixed_ratio": round(float(tdcf_bug_verbatim) / tdcf_fix_curve, 6),
            "relative_change_pct": round(
                (float(tdcf_bug_verbatim) - tdcf_fix_curve) / tdcf_fix_curve * 100.0, 2
            ),
            "opt_cm_threshold_buggy": round(float(cm_thrs_bug[idx_bug]), 6),
            "opt_cm_threshold_fixed": round(float(cm_thrs_fix[idx_fix]), 6),
            "opt_cm_threshold_changed": bool(idx_bug != idx_fix),
            "adcf_invariant": bool(abs(float(adcf_bug) - float(adcf_def)) < 1e-15),
            "teer_invariant": bool(abs(float(teer_bug) - float(teer_def)) < 1e-15),
            "adcf_value": round(float(adcf_bug), 6),
            "teer_pct_value": round(float(teer_bug), 4),
        },
        "weights_buggy_tmp2": tdcf_weights(pfa_asv, pmiss_asv, pmiss_spf_asv),
        "weights_fixed_tmp3": tdcf_weights(pfa_asv, pmiss_asv, pfa_spf_asv),
        "weights_hardcoded_fallback": tdcf_weights(
            0.01881016557566423, 0.01880141010575793, 0.4607082907604729
        ),
    }


def verify_distribution_free_eval_bounds() -> dict:
    denom_adcf = min(C_FA_NON * P_NON + C_FA_SPF * P_SPOOF, C_MISS * P_TAR)  # 0.595
    c0 = (P_TAR * C_MISS + P_NON * C_FA_NON) * PUBLISHED_ASV_EVAL_EER
    c1 = P_TAR * C_MISS - c0

    # Distribution-free lower bound on Pfa_spf_asv(tau_EER):
    # a-DCF(tau_EER) = (C0 + C_FA_SPF * P_SPOOF * Pfa_spf_asv(tau_EER)) / denom_adcf >= REF min a-DCF
    pfa_spf_lb = (PUBLISHED_REF_MIN_ADCF * denom_adcf - c0) / (C_FA_SPF * P_SPOOF)
    pmiss_spf_ub = 1.0 - pfa_spf_lb

    # Verify global monotonicity of true_ub(d, pfa_spf) over pfa_spf in [pfa_spf_lb, 1.0]
    grid = np.linspace(pfa_spf_lb, 1.0, 20001)
    c2_grid = P_SPOOF * C_FA_SPF * grid
    tdef_grid = c0 + np.minimum(c1, c2_grid)

    def max_true_ub(d: float) -> tuple[float, float]:
        # Normalized min t-DCF is always <= 1.0 (achieved by trivial accept-all / reject-all CM)
        ub_vals = np.minimum(1.0, (c0 + d * np.maximum(c1 / 1.9, c2_grid)) / tdef_grid)
        i_max = int(np.argmax(ub_vals))
        return float(ub_vals[i_max]), float(grid[i_max])

    def buggy_interval_at(d: float, pfa_spf: float) -> tuple[float, float]:
        c2_b = P_SPOOF * C_FA_SPF * (1.0 - pfa_spf)
        tdef_b = c0 + min(c1, c2_b)
        lo = min(1.0, (c0 + d * min(c1 / 1.9, c2_b)) / tdef_b)
        hi = min(1.0, (c0 + d * max(c1 / 1.9, c2_b)) / tdef_b)
        return float(lo), float(hi)

    r_bon = EVAL_TRACK1_BONA / EVAL_TRACK2_BONA
    r_spf = EVAL_TRACK1_SPOOF / EVAL_TRACK2_SPOOF
    r_adv = max(r_bon, r_spf)

    # Hardcoded dev-set fallback upper bound for T36 (rules out evaluation.py fallback)
    w_def = tdcf_weights(0.01881016557566423, 0.01880141010575793, 0.4607082907604729)
    t36_ub_hardcoded = (
        w_def["C0"] + 0.0936 * max(w_def["C1"] / 1.9, w_def["C2"])
    ) / w_def["tDCF_default"]

    per_system = []
    for sid, cond, t1_dcf, t1_eer_pct, t2_adcf, pub_tdcf, t2_teer_pct in PUBLISHED_SYSTEMS_BOTH_TRACKS:
        ub_same, pfa_at_max = max_true_ub(t1_dcf)
        ub_adv, _ = max_true_ub(t1_dcf * r_adv)
        bug_lo, bug_hi = buggy_interval_at(t1_dcf, pfa_spf_lb)
        per_system.append({
            "id": sid,
            "condition": cond,
            "track1_minDCF": t1_dcf,
            "track1_EER_pct": t1_eer_pct,
            "track2_min_aDCF": t2_adcf,
            "track2_published_min_tDCF": pub_tdcf,
            "track2_tEER_pct": t2_teer_pct,
            "true_min_tDCF_upper_bound_same_cm": round(ub_same, 4),
            "argmax_pfa_spf_confirmed_at_lb": bool(abs(pfa_at_max - pfa_spf_lb) < 1e-9),
            "published_over_true_ub_ratio": round(pub_tdcf / ub_same, 3),
            "true_min_tDCF_upper_bound_adversarial_subset": round(ub_adv, 4),
            "published_over_adv_ub_ratio": round(pub_tdcf / ub_adv, 3),
            "violates_true_ub_same_cm": bool(pub_tdcf > ub_same),
            "violates_true_ub_adversarial_subset": bool(pub_tdcf > ub_adv),
            "buggy_tmp2_interval_at_pfa_lb": [round(bug_lo, 4), round(bug_hi, 4)],
            "published_inside_buggy_interval_at_pfa_lb": bool(bug_lo <= pub_tdcf <= bug_hi),
        })

    # Sensitivity sweep over ASV EER in [4.50%, 6.00%] for T36
    eer_sensitivity = []
    for eer in [0.045, 0.050, 0.0522, 0.055, 0.060]:
        c0_e = (P_TAR * C_MISS + P_NON * C_FA_NON) * eer
        c1_e = P_TAR * C_MISS - c0_e
        pfa_lb_e = (PUBLISHED_REF_MIN_ADCF * denom_adcf - c0_e) / (C_FA_SPF * P_SPOOF)
        c2_e = P_SPOOF * C_FA_SPF * pfa_lb_e
        tdef_e = c0_e + min(c1_e, c2_e)
        ub_e = (c0_e + 0.0936 * max(c1_e / 1.9, c2_e)) / tdef_e
        ub_adv_e = (c0_e + 0.0936 * r_adv * max(c1_e / 1.9, c2_e)) / tdef_e
        eer_sensitivity.append({
            "asv_eer_pct": round(eer * 100.0, 2),
            "pfa_spf_lb": round(pfa_lb_e, 4),
            "t36_true_ub": round(ub_e, 4),
            "t36_adv_subset_ub": round(ub_adv_e, 4),
            "t36_pub_over_true_ub": round(0.4291 / ub_e, 3),
        })

    w_true_lb = tdcf_weights(PUBLISHED_ASV_EVAL_EER, PUBLISHED_ASV_EVAL_EER, pfa_spf_lb)
    w_bug_lb = tdcf_weights(PUBLISHED_ASV_EVAL_EER, PUBLISHED_ASV_EVAL_EER, pmiss_spf_ub)

    return {
        "inputs": {
            "published_REF_min_aDCF": PUBLISHED_REF_MIN_ADCF,
            "published_organizers_ASV_eval_EER_pct": round(PUBLISHED_ASV_EVAL_EER * 100.0, 2),
            "aDCF_denominator": round(denom_adcf, 6),
            "aDCF_alpha": round((C_MISS * P_TAR) / denom_adcf, 6),
            "aDCF_gamma": round((C_FA_SPF * P_SPOOF) / denom_adcf, 6),
            "track1_to_track2_bonafide_ratio": round(r_bon, 6),
            "track1_to_track2_spoof_ratio": round(r_spf, 6),
            "adversarial_subset_factor": round(r_adv, 6),
        },
        "eval_asv_bounds": {
            "C0_at_5_22pct_eer": round(c0, 8),
            "C1_at_5_22pct_eer": round(c1, 8),
            "Pfa_spoof_asv_lower_bound": round(pfa_spf_lb, 6),
            "Pmiss_spoof_asv_upper_bound_BUGGY": round(pmiss_spf_ub, 6),
            "true_error_free_floor_upper_bound": round(w_true_lb["error_free_cm_floor"], 4),
            "buggy_error_free_floor_lower_bound": round(w_bug_lb["error_free_cm_floor"], 4),
            "true_slope_C1_over_C2_upper_bound": round(w_true_lb["slope_ratio_C1_over_C2"], 4),
            "buggy_slope_C1_over_C2_lower_bound": round(w_bug_lb["slope_ratio_C1_over_C2"], 4),
            "operating_point_slope_inflation_lower_bound": round(
                w_bug_lb["slope_ratio_C1_over_C2"] / w_true_lb["slope_ratio_C1_over_C2"], 4
            ),
            "t36_hardcoded_dev_fallback_upper_bound": round(t36_ub_hardcoded, 4),
        },
        "per_system_bounds": per_system,
        "t36_asv_eer_sensitivity": eer_sensitivity,
    }


def verify_taslp_fig3_vectors(fig_dir: Path) -> dict:
    try:
        import pymupdf
    except ImportError as exc:
        return {"skipped": True, "reason": f"pymupdf unavailable: {exc}"}

    out = {"skipped": False, "panels": {}, "all_13_match_table5_within_1e4": True}
    panel_files = {
        "closed": fig_dir / "fig_results_t2_closed.pdf",
        "open": fig_dir / "fig_results_t2_open.pdf",
    }
    max_diff = 0.0
    for key, pdf_path in panel_files.items():
        if not pdf_path.exists():
            return {"skipped": True, "reason": f"missing file: {pdf_path.name}"}
        doc = pymupdf.open(str(pdf_path))
        page = doc[0]
        drawings = page.get_drawings()

        # Left y-axis tick marks (ticks 0.0, 0.2, 0.4, 0.6, 0.8, 1.0)
        tick_ys = sorted({
            round((d["rect"].y0 + d["rect"].y1) / 2.0, 4)
            for d in drawings
            if abs(d["rect"].y1 - d["rect"].y0) < 0.5
            and 2.0 <= (d["rect"].x1 - d["rect"].x0) <= 6.0
            and 30.0 < d["rect"].x0 < 45.0
        })
        y_top, y_bot = min(tick_ys), max(tick_ys)

        # Red circular markers for min t-DCF (exclude legend marker at x < 65)
        red_pts = []
        for d in drawings:
            c = d.get("color") or d.get("fill")
            if c and len(c) == 3 and c[0] > 0.7 and c[1] < 0.3 and c[2] < 0.3:
                r = d["rect"]
                cx = (r.x0 + r.x1) / 2.0
                cy = (r.y0 + r.y1) / 2.0
                if 1.0 < (r.x1 - r.x0) < 10.0 and 1.0 < (r.y1 - r.y0) < 10.0 and cx > 65.0:
                    val = (y_bot - cy) / (y_bot - y_top)
                    red_pts.append((cx, val))
        red_pts.sort(key=lambda item: item[0])

        expected = PUBLISHED_TABLE5_TDCF[key]
        assert len(red_pts) == len(expected), f"Expected {len(expected)} markers, got {len(red_pts)}"

        rows = []
        for (sid, tab5_val), (_, vec_val) in zip(expected, red_pts):
            diff = abs(vec_val - tab5_val)
            max_diff = max(max_diff, diff)
            if diff > 1e-4:
                out["all_13_match_table5_within_1e4"] = False
            rows.append({
                "id": sid,
                "table5_2408_08739v1": tab5_val,
                "fig3_2601_03944v3_extracted": round(vec_val, 4),
                "abs_diff": round(diff, 6),
            })
        out["panels"][key] = rows

    out["max_abs_diff"] = round(max_diff, 6)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Verify ASVspoof 5 Track 2 min t-DCF tmp[2] vs tmp[3] index bug."
    )
    parser.add_argument(
        "--repo",
        type=Path,
        required=True,
        help="Path to cloned https://github.com/asvspoof-challenge/asvspoof5 repository.",
    )
    parser.add_argument(
        "--fig-dir",
        type=Path,
        default=None,
        help="Optional path to extracted arXiv:2601.03944v3 LaTeX source dir with fig_results_t2_*.pdf.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional output path for sanitized JSON report.",
    )
    args = parser.parse_args()

    report = {
        "target_repo": "https://github.com/asvspoof-challenge/asvspoof5",
        "repo_commit": get_git_head(args.repo),
        "source_check": check_source_lines(args.repo),
        "shipped_dev_csv_verification": verify_on_shipped_dev_csv(args.repo),
        "distribution_free_eval_bounds": verify_distribution_free_eval_bounds(),
    }
    if args.fig_dir is not None:
        report["taslp_2601_03944v3_fig3_verification"] = verify_taslp_fig3_vectors(args.fig_dir)

    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()
