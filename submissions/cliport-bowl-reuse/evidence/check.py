"""Audit the supplied CSV with the standard library. Does not run the simulator."""
import csv
from pathlib import Path
import sys


def scores(row):
    # Both objects can match either target. All four edges use the same 5 cm test.
    a, b, c, d = (float(row[key]) < .05 for key in ("d1A", "d1B", "d2A", "d2B"))
    reusable = (int(a or b) + int(c or d)) / 2
    distinct = max(int(a) + int(d), int(b) + int(c)) / 2
    return reusable, distinct


def stacked(row):
    return (row["static"] == row["block1_on_A"] == row["block2_only_touches_1"] == "1"
            and row["B_touches_target"] == "0"
            and float(row["gap"]) > 0
            and float(row["d1A"]) < .05 <= float(row["d1B"])
            and float(row["d2A"]) < .05 <= float(row["d2B"]))


def check(path):
    runs = {}
    with path.open(encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            key = (int(r["seed"]), r["case"])
            run = runs.setdefault(key, {})
            if r["stage"] in run:
                raise ValueError(f"Duplicate stage in {key}")
            run[r["stage"]] = r
            gap = float(r["block2_min_z"]) - float(r["A_max_z"])
            if abs(gap - float(r["gap"])) > 2e-8:
                raise ValueError(f"Inconsistent vertical gap in {key}")

    print("seed case    total done reuse distinct stacked_now stacked_after_2s")
    confirmed = []
    for (seed, case), run in runs.items():
        first, last, later = (run[s] for s in ("step1", "step2", "plus2s"))
        for step in (first, last):
            if scores(step)[0] != float(step["total"]):
                raise ValueError(f"Score mismatch at {seed} {case} {step['stage']}")
        if float(first["reward"]) + float(last["reward"]) != float(last["total"]):
            raise ValueError(f"Inconsistent return at {seed} {case}")
        reuse, distinct = scores(last)
        print(f"{seed:4} {case:6} {float(last['total']):6.2f} {last['done']:>4}"
              f" {reuse:5.2f} {distinct:8.2f} {str(stacked(last)):>11} {str(stacked(later)):>16}")
        if (case == "stack" and last["done"] == "1" and (reuse, distinct) == (1, .5)
                and stacked(last) and stacked(later)):
            confirmed.append(seed)
    print("Full credit with verified stacking at both times:", confirmed)


if __name__ == "__main__":
    check(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("measurements.csv"))
