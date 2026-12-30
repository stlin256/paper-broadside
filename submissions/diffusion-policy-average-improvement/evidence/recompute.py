"""Recompute the reported mean from the per-column maxima. Python 3.9+, offline."""

import argparse
import csv
import sys
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path
from statistics import mean


def read_columns():
    with Path(__file__).with_name("columns.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    keys = [r["key"] for r in rows]
    ph = [s + str(j) for s in ("S", "V") for j in (1, 3, 5, 7, 9, 10)]
    expected = ph + ["B1", "B2", "K1", "K2", "K3", "K4"]
    if sorted(keys) != sorted(expected) or {r["key"] for r in rows if r["metric"] == "ph"} != set(ph):
        raise ValueError("Expected 6 state ph, 6 image ph, 2 Block Push and 4 Kitchen columns")
    return {r["key"]: r for r in rows}, ph


def gains(row, side):
    # Table 4 prints just one score per cell. Use it for both comparisons.
    if row["table"] == "4":
        side = "avg"
    b, d = (F(row[side + suffix]) for suffix in ("_base", "_dp"))
    h = F("0.005")
    if not (h < b <= 1 and 0 <= d <= 1):
        raise ValueError(row["key"])
    observed = 100 * (d / b - 1)
    lower = 100 * (max(0, d - h) / min(1, b + h) - 1)
    upper = 100 * (min(1, d + h) / (b - h) - 1)
    return observed, lower, upper


def nonempty(keys):
    for n in range(1, len(keys) + 1):
        yield from combinations(keys, n)


def fmt(x):
    return f"{float(x):.6f}"


def main(as_csv):
    rows, ph = read_columns()
    avg = {k: gains(r, "avg") for k, r in rows.items()}
    peak = {k: gains(r, "peak") for k, r in rows.items()}
    if as_csv:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(["table4", "N", "avg_pct", "lower_pct", "upper_pct",
                         "rounds_to_46_9", "rounds_to_46_858", "peak_pct"])
    else:
        for k, r in rows.items():
            print(k, r["task"], r["metric"], r["avg_base"], r["avg_dp"], fmt(avg[k][0]))
        for table in ("1", "2", "4"):
            subtotal = sum(avg[k][0] for k in rows if rows[k]["table"] == table)
            print("Table", table, "sum (%)", fmt(subtotal))
        print("18 columns, avg (%) and bounds:", *map(fmt, map(mean, zip(*avg.values()))))
        print("18 columns, peak (%):", fmt(mean(v[0] for v in peak.values())))
        print("18 columns, upper bound for either side per column (%):",
              fmt(mean(max(avg[k][2], peak[k][2]) for k in rows)))

    matches, exact = [], []
    for b, k in product(nonempty(["B1", "B2"]), nonempty(["K1", "K2", "K3", "K4"])):
        extra = " ".join(b + k)
        cols = ph + list(b + k)
        value, lo, hi = map(mean, zip(*(avg[key] for key in cols)))
        peak_value = mean(peak[key][0] for key in cols)
        # Test the two display precisions on the exact rational mean, before formatting.
        abstract_hit = F("46.85") <= value < F("46.95")
        appendix_hit = F("46.8575") <= value < F("46.8585")
        if abstract_hit:
            matches.append(extra)
        if appendix_hit:
            exact.append(extra)
        if as_csv:
            writer.writerow([extra, len(cols), fmt(value), fmt(lo), fmt(hi),
                             int(abstract_hit), int(appendix_hit), fmt(peak_value)])
        elif extra in ("B2 K4", "B2 K3 K4"):
            print(extra, "N =", len(cols), "avg (%) and bounds:", *map(fmt, (value, lo, hi)))
    if not as_csv:
        print("45 subsets, avg matches at 46.9%:", matches)
        print("45 subsets, avg matches at 46.858%:", exact)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", action="store_true", help="print all 45 choices as CSV")
    main(parser.parse_args().csv)
