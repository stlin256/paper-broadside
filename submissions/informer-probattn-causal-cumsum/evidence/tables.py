"""Turn private upstream runs into numerical error tables. Never export series or weights."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from train import DATA


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(folder, name, header, rows):
    with (folder / name).open("x", encoding="ascii", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header.split())
        for row in rows:
            assert len(row) == len(header.split())
            assert all(np.isfinite(v) for v in row)
            writer.writerow([format(float(v), ".12g") for v in row])


def reference(root, station, horizon):
    path = root / f"ETTh{station}.csv"
    assert digest(path) == DATA[station]
    series = pd.read_csv(path).iloc[:, 1:].to_numpy()
    assert series.shape == (17420, 7)
    train = series[:8640]
    test = ((series[11520:14400] - train.mean(0)) / train.std(0)).astype(np.float32)
    view = np.lib.stride_tricks.sliding_window_view(test, (horizon, 7))
    return view[:len(view) // 32 * 32, 0]


def errors(path, expected):
    files = {k: path / (k + ".npy") for k in ("pred", "true", "metrics")}
    digests = {key: digest(f) for key, f in files.items()}
    y, yhat, values = [np.load(files[k], allow_pickle=False) for k in ("true", "pred", "metrics")]
    assert yhat.shape == y.shape == expected.shape and y.dtype == yhat.dtype == np.float32
    assert np.array_equal(y, expected) and np.isfinite(yhat).all()
    mae, mse = map(float, values[:2])
    assert mse == np.square(yhat-y).mean() and mae == np.abs(yhat-y).mean()
    da = np.abs(yhat.astype(np.float64) - y)
    ds = np.square(da)
    vec = np.stack((ds.mean((1, 2)), da.mean((1, 2))), axis=1)
    np.testing.assert_allclose(vec.mean(0), [mse, mae], rtol=0, atol=3e-6)
    var = np.stack((ds.mean((0, 1)), da.mean((0, 1))), axis=1)
    lead = np.stack((ds.mean((0, 2)), da.mean((0, 2))), axis=1)
    return (mse, mae), vec, var, lead, digests


def history(log, key, steps, raw_len, test_len):
    text = log.read_text()
    assert f"train {raw_len}\nval {test_len}\ntest {test_len}" in text
    terms = re.findall(r"^Epoch: (\d+), Steps: (\d+) \| Train Loss: ([\d.]+) "
                       r"Vali Loss: ([\d.]+) Test Loss: ([\d.]+)$", text, re.M)
    assert 1 <= len(terms) <= 6
    assert [int(x[0]) for x in terms] == list(range(1, len(terms) + 1))
    assert {int(x[1]) for x in terms} == {steps}
    val = [float(x[-2]) for x in terms]
    best = max(i + 1 for i, v in enumerate(val) if v == min(val))
    assert len(terms) == 6 or len(terms) - best == 3
    assert val.count(min(val)) == 1
    return best, [[*key, *map(float, t)] for t in terms]


def rms(x):
    return np.sqrt(np.mean(np.square(x.astype(np.float64))))


def layers(paths, key):
    pairs = [np.load(p / "layers.npz", allow_pickle=False) for p in paths]
    for obj in pairs:
        np.testing.assert_allclose(obj["skip"] + obj["projected"], obj["residual"], atol=1e-6)
    names = ("skip", "raw", "projected", "residual", "norm", "forecast")
    for c, name in enumerate(names):
        a, b = [obj[name].astype(np.float64) for obj in pairs]
        assert a.shape == b.shape
        if c == 0:
            np.testing.assert_array_equal(a, b)
        if name == "forecast":
            for x, p in zip((a, b), paths):
                np.testing.assert_array_equal(x, np.load(p / "pred.npy", allow_pickle=False)[:32])
        yield [*key, c, a.size, rms(a), rms(b), rms(a-b), np.max(np.abs(a-b))]
    for obj in pairs:
        obj.close()


def export(args):
    folder = args.out
    folder.mkdir(parents=True, exist_ok=False)
    seeds, curves, repeats, activations, variables = [], [], [], [], []
    manifest, main_agree, same_draw = {}, {}, {}
    for series in args.series:
        station = 2 if series == 2 else 1
        length, horizon = (336, 720) if series == 3 else (48, 24)
        train_len, test_len = 8640 - length - horizon + 1, 2880 - horizon + 1
        steps = train_len // 32
        expected = reference(args.data, station, horizon)
        assert len(expected) == test_len // 32 * 32
        lead_rows = []
        for seed in args.seeds:
            windows = []
            lead_pair = []
            for arm in (0, 1):
                key = (series, seed, arm)
                prefix = "-".join(map(str, key))
                root = args.runs / prefix
                r = json.loads((root / "run.json").read_bytes())
                assert (r["dataset"], r["seed"], r["arm"]) == (station, seed, arm)
                assert r.get("horizon", 24) == horizon
                best, epochs = history(args.logs / f"train-{prefix}.txt", key, steps, train_len, test_len)
                curves.extend(epochs)
                output, = (root / "results").glob("*")
                checkpoint, = (root / "checkpoints").glob("*/checkpoint.pth")
                metrics, vec, var, lead, hashes = errors(output, expected)
                assert all(r[k] == v for k, v in hashes.items())
                checks = ("initial", "first_batch", "true")
                check = [r[k] for k in checks]
                assert check == main_agree.setdefault(key[:2], check)
                for k in ("initial", "first_batch", "attn", "cpu_rng_final",
                          "gpu_rng_final", "pred", "true", "metrics"):
                    if k in r:
                        manifest[prefix + "/" + k] = r[k]
                manifest[prefix + "/checkpoint"] = digest(checkpoint)
                seeds.append([*key, len(epochs), best, len(epochs)*steps, len(vec), *metrics])
                variables.extend([*key, c + 1, *v] for c, v in enumerate(var))
                lead_pair.append(lead)
                windows.append(vec)
                aligned = []
                watch = {}
                for rule in (0, 1):
                    if series == 3 and rule != arm:
                        continue
                    stop = 106 if arm == rule and series != 3 else 102
                    for draw in range(101, stop):
                        rid = f"{prefix}-{rule}-{draw}"
                        result = args.retest / "results" / rid
                        values, each, _, _, dh = errors(result, expected)
                        rng = (result / "rng.sha256").read_text().strip()
                        assert rng == same_draw.setdefault((series, seed, draw), rng)
                        assert dh["true"] == r["true"]
                        for k, v in {**dh, "cpu_rng_final": rng}.items():
                            manifest[rid + "/" + k] = v
                        repeats.append([*key, rule, draw, len(each), *values])
                        if rule == arm:
                            aligned.append(each)
                        if draw == 101 and series != 3:
                            watch[rule] = result
                            manifest[rid + "/layers"] = digest(result / "layers.npz")
                if series != 3:
                    activations.extend(layers([watch[0], watch[1]], key))
                windows.append(np.mean(aligned, axis=0))
            scores = np.column_stack(windows)
            save(folder, f"windows-{series}-{seed}.csv",
                 "window mse0 mae0 aligned_mse0 aligned_mae0 mse1 mae1 aligned_mse1 aligned_mae1",
                 ([j, *values] for j, values in enumerate(scores)))
            for j, v in enumerate(np.column_stack(lead_pair), 1):
                lead_rows.append([seed, j, *v])
            print(series, seed, "count", len(scores), "steps", steps,
                  "main and common draws", np.round(scores.mean(0), 7), flush=True)
        save(folder, f"lead-{series}.csv", "seed hour mse0 mae0 mse1 mae1", lead_rows)
    save(folder, "seeds.csv", "series seed arm epochs selected steps windows mse mae", seeds)
    save(folder, "history.csv", "series seed arm epoch batches train val test", curves)
    save(folder, "resample.csv", "series seed trained evaluated draw windows mse mae", repeats)
    save(folder, "layers.csv", "series seed trained layer count rms0 rms1 rms_difference max_difference",
         activations)
    save(folder, "variables.csv", "series seed arm variable mse mae", variables)
    with (folder / "run-sha256.txt").open("x", encoding="ascii") as f:
        for k, v in sorted(manifest.items()):
            assert re.fullmatch("[a-f0-9]{64}", v)
            f.write(f"{v}  {k}\n")


if __name__ == "__main__":
    assert __debug__
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "runs", "logs", "retest", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("--series", nargs="+", type=int, default=[1, 2, 3], choices=(1, 2, 3))
    p.add_argument("--seeds", nargs="+", type=int, default=list(range(5)))
    export(p.parse_args())
