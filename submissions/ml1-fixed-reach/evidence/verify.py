"""Offline audit of the attached summaries with no simulator or external packages."""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent


def rows(name):
    with (HERE / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


episodes = rows("episodes.csv")
assert len(episodes) == 1000
lookup = {}
for r in episodes:
    key = (r["task"], r["seed"], r["test_index"], r["controller"])
    assert key not in lookup
    lookup[key] = r
    assert (int(r["first_hit"]) > 0) == (float(r["closest_m"]) <= .05)
    assert int(r["final_hit"]) == int(float(r["last_m"]) <= .05)
    assert 0 < int(r["longest_run"]) <= int(r["hit_steps"]) <= 500
for (name, seed, idx, control), row in lookup.items():
    pair = lookup[name, seed, idx, "given"]
    assert all(row[k] == pair[k] for k in ("gx_m", "gy_m", "gz_m"))

for filename, subset in [("summary.csv", episodes),
                         ("early.csv", [r for r in episodes if r["seed"] == "42"])]:
    groups = rows(filename)
    assert len(groups) == 4
    for g in groups:
        part = [r for r in subset if (r["task"], r["controller"]) ==
                (g["task"], g["controller"])]
        assert len(part) == int(g["trials"])
        first = [int(r["first_hit"]) for r in part]
        for h in (50, 100, 200, 300, 400, 500):
            assert sum(0 < k <= h for k in first) == int(g[f"by{h}"])
        assert sum(int(r["final_hit"]) for r in part) == int(g["at500"])
        assert sum(int(r["longest_run"]) >= 20 for r in part) == int(g["any20consecutive"])
        assert min(first) == int(g["min_first"]) and max(first) == int(g["max_first"])
        assert max(float(r["closest_m"]) for r in part) == float(g["worst_closest_m"])

repeated = rows("repeat.csv")
assert len(set((r["task"], r["test_index"]) for r in repeated)) == len(repeated) == 100
for r in repeated:
    base = lookup[r["task"], "42", r["test_index"], "fixed"]
    assert r["first_1"] == r["first_2"] == r["first_3"] == base["first_hit"]
print("Checked 500 pairs of records, both summaries and 300 first-stop times.")

# Independent grid check using integer nanometres on rounded CSV coordinates,
# with no KD-tree. Rounding a point to 1 nm per coordinate shifts it by <1 nm.
from itertools import product
from math import sqrt

traces = rows("trace.csv")
for g in rows("geometry.csv"):
    name = g["task"]
    path = [tuple(round(float(r[k]) * 1e9) for k in ("x_m", "y_m", "z_m"))
            for r in traces if r["task"] == name]
    assert len(path) == 500
    dx, low_y = (100, 800) if name == "reach-v3" else (50, 850)
    grid = product(range(-dx, dx + 1, 5), range(low_y, 901, 5), range(50, 301, 5))
    worst_squared = 0
    for count, node in enumerate(grid, 1):
        x, y, z = (k * 1_000_000 for k in node)
        nearest = min((x-a)**2 + (y-b)**2 + (z-c)**2 for a, b, c in path)
        worst_squared = max(worst_squared, nearest)
    assert count == int(g["nodes"])
    assert abs(sqrt(worst_squared) * 1e-9 - float(g["max_node_distance_m"])) < 2e-9
    # 4,330,128 nm > half a 5 mm grid cell's diagonal. Allow 1 nm trace rounding.
    assert worst_squared < (50_000_000 - 4_330_128 - 1)**2
    print(name, count, "grid nodes covered by the logged reference path")
