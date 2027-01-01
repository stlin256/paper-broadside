#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit_table10.py — Recompute arXiv:2510.23215v2 Table 10 (and other tables)
against the hypothesis: values equal round(10**x, 2) with x having <=2 decimals.

Data transcribed from the PDF (appendix E.2 Table 10, page 22; verified against
rendered page image). Stdlib only. Usage: python3 audit_table10.py
"""
import json
import math

# ---- Table 10 (page 22, generalized Poisson, 400 eigenvalues, precision 1e-12)
# columns: Eigsh, LOBPCG, KS, JD, ChFSI, SCSF(ours); '-' = not recorded
TABLE10 = {
    2500:  [36.86, 265.30, 72.32, 2691.00, 57.41, 33.91],
    3600:  [66.41, 387.20, 116.50, 2990.00, 102.4, 65.41],
    4225:  [89.13, 467.74, 151.36, 3548.13, 126.2, 70.79],
    4900:  [121.90, 546.20, 187.80, 3886.00, 153.5, 74.23],
    5625:  [186.21, 691.83, 251.19, None, 216.8, 85.11],
    6400:  [282.80, 860.00, 337.70, None, 282.2, 93.86],
    8100:  [707.95, 1412.54, 707.95, None, 435.1, 114.82],
    10000: [3162.28, 2511.89, 1995.26, None, 590.3, 158.49],
}
COLS10 = ["Eigsh", "LOBPCG", "KS", "JD", "ChFSI", "SCSF(ours)"]

# ---- Other numeric tables (for boundary analysis), values as printed
TABLE2_L400 = {"Eigsh": 253.5, "Eigsh*": 249.1, "LOBPCG": 460.4, "LOBPCG*": 362.1,
               "KS": 283.0, "KS*": 292.2, "JD": 3829, "JD*": 6374, "SCSF": 40.52}
TABLE9 = {200: [397.9, 333.7, 272.0, 1230, 300.8, 85.70],
          300: [516.8, 750.0, 520.0, 3600, 305.0, 96.50],
          400: [635.6, 1170, 768.8, None, 310.5, 107.2],
          500: [820.0, 1950, 810.0, None, 350.0, 120.0],
          600: [1037, 2716, 857.8, None, 382.3, 131.4]}


def grid_exponent(v):
    """If v == round(10**x, 2) for some x with <=2 decimals, return x; else None.
    Also returns the best (nearest) 2-decimal exponent and its rounded value."""
    if v is None or v <= 0:
        return None, None, None
    x = math.log10(v)
    x2 = round(x, 2)
    recon = round(10 ** x2, 2)
    hit = abs(recon - v) < 1e-9
    return (x2 if hit else None), x2, recon


def audit_table(name, rows, cols, skip_cols=()):
    print(f"==== {name} ====")
    hits, total = 0, 0
    detail = []
    for dim, vals in rows.items():
        for c, v in zip(cols, vals):
            if v is None or c in skip_cols:
                continue
            total += 1
            x, x2, recon = grid_exponent(v)
            is_hit = x is not None
            hits += is_hit
            detail.append({"row": dim, "col": c, "value": v,
                           "log10": round(math.log10(v), 6),
                           "nearest_2dp_exp": x2,
                           "round(10^x,2)": recon,
                           "exact_hit": is_hit})
            mark = "HIT " if is_hit else "    "
            print(f"  {mark} dim={dim:<6} {c:<11} {v:<10} log10={math.log10(v):.6f} "
                  f"x2={x2:+.2f} -> {recon}")
    print(f"  --> {hits}/{total} exact hits (skipping cols: {skip_cols or 'none'})")
    return hits, total, detail


def main():
    out = {}
    # Full Table 10, all columns
    h_all, t_all, det_all = audit_table("Table 10 (all columns)", TABLE10, COLS10)
    # Table 10 excluding ChFSI (issue's claim scope)
    h_nc, t_nc, det_nc = audit_table("Table 10 (excluding ChFSI)", TABLE10, COLS10,
                                     skip_cols=("ChFSI",))
    # Split by row groups
    sus_rows = [4225, 5625, 8100, 10000]
    nonsus_rows = [2500, 3600, 4900, 6400]
    sus = [d for d in det_nc if d["row"] in sus_rows]
    non = [d for d in det_nc if d["row"] in nonsus_rows]
    print(f"\n  suspicious rows {sus_rows}: {sum(d['exact_hit'] for d in sus)}/{len(sus)}")
    print(f"  other rows      {nonsus_rows}: {sum(d['exact_hit'] for d in non)}/{len(non)}")

    # Exponent analysis of hits: spacing pattern
    exps = sorted(d["nearest_2dp_exp"] for d in sus if d["exact_hit"])
    print(f"\n  hit exponents: {exps}")
    multiples_010 = sum(1 for e in exps if abs(e * 10 - round(e * 10)) < 1e-9)
    print(f"  exponents that are multiples of 0.10: {multiples_010}/{len(exps)}")

    # Duplicate values across algorithms within a row
    print("\n  duplicate values in Table 10 (same row, different algorithms):")
    for dim, vals in TABLE10.items():
        seen = {}
        for c, v in zip(COLS10, vals):
            if v is not None:
                seen.setdefault(v, []).append(c)
        for v, cs in seen.items():
            if len(cs) > 1:
                print(f"    dim={dim}: value {v} shared by {cs}")

    # Boundary: other tables
    print()
    t2 = [{"row": "L=400", "col": c, "value": v} for c, v in TABLE2_L400.items()]
    h2 = 0
    for d in t2:
        x, x2, recon = grid_exponent(d["value"])
        d.update(log10=round(math.log10(d["value"]), 6), nearest_2dp_exp=x2,
                 **{"round(10^x,2)": recon, "exact_hit": x is not None})
        h2 += d["exact_hit"]
    print(f"  Table 2 (L=400 row): {h2}/{len(t2)} exact hits")
    h9, t9, det9 = audit_table("Table 9 (all columns)", TABLE9,
                               ["Eigsh", "LOBPCG", "KS", "JD", "ChFSI", "SCSF(ours)"])

    # ---- Null model (log-uniform) + binomial tail probability ----
    all_vals = [v for vals in TABLE10.values() for v in vals if v is not None]
    lo, hi = min(all_vals), max(all_vals)
    # grid points: exponents x with exactly 2 decimals inside [log10(lo), log10(hi)]
    n_grid = (math.floor(math.log10(hi) * 100)
              - math.ceil(math.log10(lo) * 100) + 1)
    # candidate values: all 2-decimal numbers inside [lo, hi]
    n_cand = int(round((hi - lo) * 100)) + 1
    p_cell = n_grid / n_cand
    n_hits = sum(d["exact_hit"] for d in sus)
    p_all = p_cell ** n_hits
    # binomial tail: P(X >= k | n, p=0.1) for "hit exponents that are multiples of 0.10"
    k_mult = multiples_010
    n_exp = len(exps)
    p_binom = sum(math.comb(n_exp, i) * (0.1 ** i) * (0.9 ** (n_exp - i))
                  for i in range(k_mult, n_exp + 1))
    print("\n==== NULL MODEL (log-uniform) & BINOMIAL TAIL ====")
    print(f"  value range [{lo}, {hi}]")
    print(f"  grid points (2-decimal exponents): {n_grid}")
    print(f"  candidate 2-decimal values: {n_cand}")
    print(f"  single-cell hit probability p = {p_cell:.6f}")
    print(f"  {n_hits} consecutive hits: p^{n_hits} = {p_all:.3e}")
    print(f"  exponents multiple of 0.10: {k_mult}/{n_exp}")
    print(f"  binomial tail P(X>={k_mult} | n={n_exp}, p=0.1) = {p_binom:.4f}")

    out.update({
        "table10_all": {"hits": h_all, "total": t_all},
        "table10_excl_chfsi": {"hits": h_nc, "total": t_nc},
        "suspicious_rows": {"rows": sus_rows,
                            "hits": sum(d["exact_hit"] for d in sus),
                            "total": len(sus)},
        "other_rows": {"rows": nonsus_rows,
                       "hits": sum(d["exact_hit"] for d in non),
                       "total": len(non)},
        "hit_exponents": exps,
        "exponents_multiple_of_0.10": [multiples_010, len(exps)],
        "table2_L400_hits": [h2, len(t2)],
        "table9_hits": [h9, t9],
        "null_model_log_uniform": {
            "range": [lo, hi],
            "grid_points": n_grid,
            "candidate_values": n_cand,
            "single_cell_hit_probability": p_cell,
            "consecutive_hits": n_hits,
            "probability_all_hits": p_all,
        },
        "binomial_tail_exponents_multiple_of_0.10": {
            "k": k_mult, "n": n_exp, "p": 0.1, "tail_probability": p_binom,
        },
        "detail_table10_excl_chfsi": det_nc,
    })
    with open("stats_table10.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("\nwritten: stats_table10.json")


if __name__ == "__main__":
    main()
