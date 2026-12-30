"""Recompute both geometric tests from the reported snapshots. Standard library only."""
import argparse
import csv
from pathlib import Path


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def recompute(r):
    xyz = [[float(r[axis + i]) * 1000 for axis in "xyz"] for i in "123"]
    diffs = [[b - a for a, b in zip(p, q)] for p, q in zip(xyz, xyz[1:])]
    opened = r["left_open"] == r["right_open"] == "1"
    rgb = opened and all(0 < x < 130 and abs(y) < 30 for x, y, z in diffs)
    stack = opened and all(abs(x) < 25 and abs(y) < 25 and abs(z-50) < 12
                           for x, y, z in diffs)
    require([int(rgb), int(stack)] == [int(r["rgb"]), int(r["stack"])],
            f"Geometry mismatch at {r['offset_rad']} / {r['phase']}")
    return diffs


def read(path):
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    require([r["phase"] for r in rows] == ["initial", "intermediate", "intermediate",
                                          "stop", "plus_1s"], "Missing snapshots")
    for r in rows:
        diffs = recompute(r)
        if r["phase"] in ("stop", "plus_1s"):
            print(r["offset_rad"], r["phase"], "rgb", r["rgb"], "stack", r["stack"],
                  "adjacent (dx,dy,dz) in mm",
                  [[round(v, 4) for v in d] for d in diffs])
    require(rows[0]["contacts"] == "1+T|2+T|3+T", "Unexpected initial contacts")
    require(int(rows[-1]["physics_step"]) - int(rows[-2]["physics_step"]) == 250,
            "Unexpected duration")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=Path(__file__).parent)
    root = parser.parse_args().directory
    zero, plus = (read(root / f) for f in ("zero.csv", "plus.csv"))
    for key in zero[0]:
        if key != "offset_rad":
            require(zero[0][key] == plus[0][key], "Unequal initial states")
    for r in plus[-2:]:
        require(r["latched"] == r["rgb"] == r["stack"] == "1", "Expected both tests")
        require(r["contacts"] == "1+2|1+T|2+3", "Unexpected support contacts")
    require(zero[-2]["latched"] == "0", "Control reached the RGB goal")
