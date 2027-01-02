"""Seed sensitivity for the v2 boards. Run after replay.py. Uses no model APIs."""
import argparse
import contextlib
import csv
from hashlib import sha256
import importlib.util
import io
from pathlib import Path
import tempfile

import numpy as np
import pandas as pd
import torch

HERE = Path(__file__).resolve().parent
MATH = "c2e927dc0f45771d9b387c29837c76c2b5008b1f6f81819259c288c01f49ade0"


def load_math(repo):
    source = (repo / "utils/math_utils.py").read_bytes()
    if sha256(source).hexdigest() != MATH:
        raise ValueError("use the pinned release")
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "upstream.py"
        path.write_bytes(source)
        spec = importlib.util.spec_from_file_location("upstream", path)
        obj = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(obj)
    return obj


def inputs(folder, solver):
    pairs = np.vstack([np.loadtxt(folder / f"pairs{i:02d}.csv", delimiter=",", skiprows=1, dtype=int)
                       for i in range(1, 5)])
    expanded = []
    for mid, _, a, b, *data in pairs.tolist():
        if max(a, b) >= 8:
            continue
        for s in (b, -a):
            expanded.extend([[mid, float(s > 0) if s else .5, *data]] * (3 if abs(s) == 2 else 1))
    rows = torch.tensor(expanded, dtype=torch.float32)
    ma, ba = rows[:, 2:6].contiguous(), rows[:, 6:10].contiguous()
    la, lb = ma[:, :1], ba[:, :1]
    da, db = ma[:, 1:] / (la+1), ba[:, 1:] / (lb+1)
    d = torch.cat([(la-lb)/(la+lb), (da-db)/(da+db+1)], dim=1)
    mu, sd = d.mean(0), d.std(0)
    meta = np.loadtxt(folder / "moments.csv", delimiter=",", skiprows=1)
    assert meta[0] == len(rows) and np.array_equal(meta[1:], torch.cat([mu, sd]).numpy())
    o, ids = solver.one_hot_encode(rows[:, 0].int().tolist(), baseline=24)
    assert ids == list(range(1, 29))
    return torch.cat([o, (d-mu)/sd], dim=1), rows[:, 1].contiguous(), ids, mu/sd


def ranks(scores):
    return [1 + sum(b > a for b in scores) for a in scores]


def resample(folder, solver, inp, seed):
    x, y, ids, offset = inp
    np.random.seed(seed)
    torch.manual_seed(seed)
    with contextlib.redirect_stderr(io.StringIO()):
        buf, _ = solver.bootstrap_pairwise_model(x, y, loss_type="bt")
    if seed == 0:
        archived = np.loadtxt(folder / "fits.csv", delimiter=",", skiprows=1)[:, 1:]
        assert np.array_equal(archived, buf.numpy())
    levels = buf[:, :-4]
    corrected = levels.clone()
    corrected[:, ids.index(24)] += buf[:, -4:] @ offset
    summaries = []
    for coeff in (levels, corrected):
        scores = solver.to_winrate_probabilities(coeff, ids, baseline_model=24)
        p = (pd.DataFrame(scores.tolist()).quantile(.5)*100).tolist()
        shown = [round(s, 1) for s in p]
        summaries.extend([p, ranks(p), shown, ranks(shown)])
    for row in zip(ids, *summaries):
        yield (seed, *row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arena", type=Path)
    parser.add_argument("board", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--seeds", type=int, nargs="+", default=list(range(20)))
    a = parser.parse_args()
    torch.set_num_threads(1)
    solver = load_math(a.arena)
    inp = inputs(a.board, solver)
    with a.out.open("x", encoding="ascii", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("seed model before rank printed print_rank after rank2 printed2 print_rank2".split())
        for seed in a.seeds:
            w.writerows(resample(a.board, solver, inp, seed))
            print("seed", seed, "completed", flush=True)


if __name__ == "__main__":
    main()
