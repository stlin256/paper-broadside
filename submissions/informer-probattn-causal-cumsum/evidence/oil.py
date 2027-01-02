"""Secondary column-level check against the raw hourly OT series. Run after export."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import fmean, pstdev
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from train import DATA


def values(path, cols):
    with path.open(encoding="ascii", newline="") as f:
        return {tuple(int(row[k]) for k in cols.split()): row for row in csv.DictReader(f)}


def read(root, name):
    path = root / (name + ".npy")
    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    arr = np.load(path, allow_pickle=False, mmap_mode="r")
    assert arr.ndim == 3 and arr.shape[-1] == 7
    return digest, arr[:, :, 6]


def audit(data, runs, tables, extra):
    tag = "factor-" if extra else ""
    cols = "station factor seed arm" if extra else "series seed arm"
    cells = values(tables / (tag+"variables.csv"), cols + " variable")
    total = values(tables / (tag+"seeds.csv"), cols)
    count = 0
    print("series factor seed OT_targets OT_MSE0 OT_MAE0 overall_MSE0 OT_MSE1 OT_MAE1 overall_MSE1")
    for series in ((1, 2) if extra else (1, 2, 3)):
        station = 2 if series == 2 else 1
        factor = 3 if (station == 1 and series == 1 and not extra) or (station == 2 and extra) else 5
        record = data / f"ETTh{station}.csv"
        assert hashlib.sha256(record.read_bytes()).hexdigest() == DATA[station]
        with record.open() as f:
            rows = csv.reader(f)
            assert next(rows) == ["date", "HUFL", "HULL", "MUFL", "MULL", "LUFL", "LULL", "OT"]
            raw = [float(row[7]) for row in rows]
        center, scale = fmean(raw[:8640]), pstdev(raw[:8640])
        expected = np.array([(v-center)/scale for v in raw[11520:14400]], dtype=np.float32)
        pairs = []
        for seed in range(5):
            stats = []
            for arm in (0, 1):
                key = (station, factor, seed, arm) if extra else (series, seed, arm)
                home = runs / f"{series}-{seed}-{arm}"
                log = json.loads((home / "run.json").read_bytes())
                output, = (home / "results").iterdir()
                assert f"_atprob_fc{factor}_" in output.name
                hp, pred = read(output, "pred")
                hy, target = read(output, "true")
                assert (hp, hy) == (log["pred"], log["true"])
                n, h = target.shape
                assert (n, h) == ((2144, 720) if series == 3 else (2848, 24))
                assert all(np.array_equal(target[j], expected[j:j+h]) for j in range(n))
                diff = (pred.astype(np.float64)-target).flatten()
                mse = float(np.dot(diff, diff)/len(diff))
                mae = float(np.abs(diff).sum(dtype=np.float64)/len(diff))
                row = cells[(*key, 7)]
                assert abs(float(row["mse"])-mse) < 1e-10 and abs(float(row["mae"])-mae) < 1e-10
                stats.extend([mse, mae, float(total[key]["mse"])])
                count += 1
            print(series, factor, seed, n*h, *[format(x, ".9f") for x in stats])
            pairs.append(stats)
        print("mean", series, factor, *[format(fmean(a), ".9f") for a in zip(*pairs)])
        if series == 3:
            print("overall MSE down while OT MSE and MAE up",
                  sum(a < d and b < e and c > f for a, b, c, d, e, f in pairs), "/", len(pairs))
    print("checked", count, "runs, OT targets match, MSE and MAE absolute gap below 1e-10")


if __name__ == "__main__":
    assert __debug__
    command = argparse.ArgumentParser(description=__doc__)
    for key in ("data", "runs", "tables", "swap_runs", "swap_tables"):
        command.add_argument(key, type=Path)
    p = command.parse_args()
    audit(p.data, p.runs, p.tables, False)
    audit(p.data, p.swap_runs, p.swap_tables, True)
