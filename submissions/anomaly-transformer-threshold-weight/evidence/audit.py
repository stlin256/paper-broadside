#!/usr/bin/env python3
"""Audit the anomaly-threshold pool of Anomaly Transformer on released MSL and SMAP.

The counts are model-independent. The MSL sensitivity check is a small CPU
diagnostic using one pass through all training windows, not a paper reproduction.
Original code MITNC-1.0, original aggregate measurements CC BY 4.0.
"""

import argparse
import ast
import contextlib
import hashlib
import io
import json
import math
import os
from pathlib import Path
import time
from types import SimpleNamespace
import urllib.request
import zipfile

import numpy as np
from sklearn.preprocessing import StandardScaler
import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader

SOURCES = {
    "solver.py": {
        "url": "https://raw.githubusercontent.com/thuml/Anomaly-Transformer/b0ee470c8012bff857fb600462aec6209c4a18d9/solver.py",
        "sha256": "a0a98395ed144908dcb9d5f28db7e7de3240f9f640e3135d6b24c0ea563c1d99",
        "bytes": 17998,
    },
    "data_factory/data_loader.py": {
        "url": "https://raw.githubusercontent.com/thuml/Anomaly-Transformer/b0ee470c8012bff857fb600462aec6209c4a18d9/data_factory/data_loader.py",
        "sha256": "4d301d24e8b999a6b6cb4ea0c88f5b613dba4792071582142fa32da7a442f090",
        "bytes": 9099,
    },
    "scripts/MSL.sh": {
        "url": "https://raw.githubusercontent.com/thuml/Anomaly-Transformer/b0ee470c8012bff857fb600462aec6209c4a18d9/scripts/MSL.sh",
        "sha256": "b67019a2e86038de15aedeeff321e7c0242b25186264edc45ee0c8d7ef5c8268",
        "bytes": 370,
    },
    "scripts/SMAP.sh": {
        "url": "https://raw.githubusercontent.com/thuml/Anomaly-Transformer/b0ee470c8012bff857fb600462aec6209c4a18d9/scripts/SMAP.sh",
        "sha256": "b905ec30e12a6dfc1e23f4f49345a5168855949fec89ac1f75aba500d1b61c5f",
        "bytes": 376,
    },
    "main.py": {
        "url": "https://raw.githubusercontent.com/thuml/Anomaly-Transformer/b0ee470c8012bff857fb600462aec6209c4a18d9/main.py",
        "sha256": "b4ccc8d4efed57482525240ef5816d0c071a6da51e96f3751ceeb3983c8cc44e",
        "bytes": 1662,
    },
    "model/AnomalyTransformer.py": {
        "url": "https://raw.githubusercontent.com/thuml/Anomaly-Transformer/b0ee470c8012bff857fb600462aec6209c4a18d9/model/AnomalyTransformer.py",
        "sha256": "d494f05348e5edc38c60d82ce48f34d28b35fa0c24f39aa2a26173c743097f5f",
        "bytes": 3185,
    },
    "model/attn.py": {
        "url": "https://raw.githubusercontent.com/thuml/Anomaly-Transformer/b0ee470c8012bff857fb600462aec6209c4a18d9/model/attn.py",
        "sha256": "4caef08919b29c0b930458da67e570ffacfee921cb41f3009d50dabc6cc9aaf6",
        "bytes": 3799,
    },
    "model/embed.py": {
        "url": "https://raw.githubusercontent.com/thuml/Anomaly-Transformer/b0ee470c8012bff857fb600462aec6209c4a18d9/model/embed.py",
        "sha256": "5c77a56aa84f175cd4b3a25aac71d19ed06276f4ee17e75970b08efc5731578b",
        "bytes": 1884,
    },
    "SMAP.zip": {
        "url": "https://drive.usercontent.google.com/download?id=1DRj6A4wFGx7SNEalGkEPzRi8Td8RdEK1&export=download&confirm=t",
        "sha256": "a8a0424c981f163edc9a2468d22126f5657c150ae9143705f1395993ecc70fbb",
        "bytes": 1658090,
    },
    "MSL.zip": {
        "url": "https://drive.usercontent.google.com/download?id=1BGeu0yiV4T_nsI1G2ayuGfLjIKw9ArZ_&export=download&confirm=t",
        "sha256": "521f7b575d67791933c16a97f3b99b99db6bcffb94a541bbf41213dcd93b129c",
        "bytes": 767059,
    },
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fetch(root, name):
    meta = SOURCES[name]
    p = root / name
    if p.exists():
        raw = p.read_bytes()
    else:
        with urllib.request.urlopen(meta["url"], timeout=360) as r:
            raw = r.read(meta["bytes"] + 1)
    if len(raw) != meta["bytes"] or sha(raw) != meta["sha256"]:
        raise ValueError("Unexpected source bytes: " + name)
    if not p.exists():
        p.parent.mkdir(exist_ok=True, parents=True)
        with p.open("xb") as w:
            w.write(raw)
    return p


def prepare():
    if not __debug__:
        raise RuntimeError("Run without -O to keep all checks enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument(
        "--counts-only", action="store_true", help="Skip the training-based sensitivity probe."
    )
    opts = parser.parse_args()
    opts.cache.mkdir(exist_ok=True, parents=True)
    return {name: fetch(opts.cache, name) for name in SOURCES}, opts.out, opts.counts_only


def pick(nodes, name):
    matches = [n for n in nodes if getattr(n, "name", None) == name]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous definition: " + name)
    return matches[0]


def run_nodes(nodes, ns, filename):
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(ast.fix_missing_locations(module), filename, "exec"), ns)


def save(output, report):
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


class ArrayView:
    """Archive adapter and transparent tap on the original percentile input."""

    Inf = np.inf

    def __init__(self, paths, name):
        self.rows = {}
        self.captured = None
        self.test_copies = []
        with zipfile.ZipFile(paths[name + ".zip"]) as z:
            for suffix in ("train", "test", "test_label"):
                path = name + "/" + name + "_" + suffix + ".npy"
                x = np.load(io.BytesIO(z.read(path)), allow_pickle=False)
                assert np.isfinite(x).all()
                self.rows[path] = x
        self.n_test = len(self.rows[name + "/" + name + "_test.npy"]) // 100 * 100

    def load(self, key):
        return self.rows[key].copy()

    def __getattr__(self, name):
        return getattr(np, name)

    def percentile(self, a, q):
        assert self.captured is None and q == 99
        self.captured = a.copy()
        return np.percentile(a, q)

    def concatenate(self, values, *args, **kwargs):
        result = np.concatenate(values, *args, **kwargs)
        if result.size == self.n_test and result.dtype == np.float32 and result.ndim == 2:
            self.test_copies.append(result.reshape(-1).copy())
        return result


class LocalWeights:
    # No model file is unpickled. The one locally trained state is kept in memory.
    cuda = SimpleNamespace(is_available=lambda: False)

    def __getattr__(self, name):
        return getattr(torch, name)

    def save(self, weights, filename):
        self.weights = {k: v.detach().cpu().clone() for k, v in weights.items()}

    def load(self, filename):
        return self.weights


def loader_scope(paths, view):
    ns = {"np": view, "StandardScaler": StandardScaler, "DataLoader": DataLoader}
    name = "data_factory/data_loader.py"
    body = ast.parse(paths[name].read_bytes()).body
    run_nodes(
        [pick(body, n) for n in ("MSLSegLoader", "SMAPSegLoader", "get_loader_segment")], ns, name
    )
    return ns


def inventory(paths, name):
    view = ArrayView(paths, name)
    ns = loader_scope(paths, view)
    get = ns["get_loader_segment"]
    cmd = paths["scripts/" + name + ".sh"].read_text()
    assert "--anormly_ratio 1 " in cmd and "--batch_size 256" in cmd
    assert "default=100)" in paths["main.py"].read_text()
    source = paths["solver.py"].read_text()
    assert "np.concatenate([train_energy, test_energy], axis=0)" in source
    assert "np.percentile(combined_energy, 100 - self.anormly_ratio)" in source
    assert source.count("in enumerate(self.thre_loader)") == 2
    tr = get(name, 256, win_size=100, mode="train", dataset=name)
    te = get(name, 256, win_size=100, mode="thre", dataset=name)
    val = get(name, 256, win_size=100, mode="val", dataset=name)
    assert np.array_equal(val.dataset.val, te.dataset.test)
    assert np.array_equal(tr.dataset.train, te.dataset.train)
    n, m = len(tr.dataset.train), len(te.dataset.test)
    assert len(val.dataset) == m - 99
    # Verify every generated window directly against the corresponding normalized source.
    for ds, arr, stride in [(tr.dataset, tr.dataset.train, 1), (te.dataset, te.dataset.test, 100)]:
        for j in range(len(ds)):
            x, y = ds[j]
            pos = j * stride
            assert x.shape[0] == 100 and np.array_equal(x, arr[pos : pos + 100].astype(np.float32))
            if stride == 100:
                assert np.array_equal(y, ds.test_labels[pos : pos + 100].astype(np.float32))
    left = 100 * len(tr.dataset)
    right = 100 * len(te.dataset)
    assert left == 100 * (n - 99) and right == m - m % 100
    # Re-evaluate overlap using a distinct interval-count calculation.
    j = np.arange(n)
    weights = np.minimum(j, n - 100) - np.maximum(0, j - 99) + 1
    assert int(weights.sum()) == left and weights[0] == weights[-1] == 1 and weights[99] == 100
    return {
        "raw_train": n,
        "raw_test": m,
        "training_windows": len(tr.dataset),
        "test_windows_for_threshold_and_evaluation": len(te.dataset),
        "full_test_not_used_in_final_partial_window": m - right,
        "train_entries": left,
        "test_entries": right,
        "pooled_entries": left + right,
        "interior_training_points_with_multiplicity_100": int((weights == 100).sum()),
        "train_fraction_percent": round(100 * left / (left + right), 8),
        "train_fraction_if_each_included_timestamp_counted_once_percent": round(
            100 * n / (n + right), 8
        ),
        "validation_loader_values_equal_test_values": True,
        "all_loader_windows_match": True,
    }


def model_scope(paths, view):
    ns = loader_scope(paths, view)
    ns.update(
        {
            "nn": nn,
            "F": F,
            "torch": torch,
            "math": math,
            "sqrt": math.sqrt,
            "os": os,
            "time": time,
            "weight_norm": torch.nn.utils.weight_norm,
        }
    )
    for filename in ("model/embed.py", "model/attn.py", "model/AnomalyTransformer.py"):
        code = paths[filename].read_text()
        if filename.endswith("attn.py"):
            assert code.count(".cuda()") == 2
            code = code.replace(".cuda()", ".cpu()")
        run_nodes([n for n in ast.parse(code).body if isinstance(n, ast.ClassDef)], ns, filename)
    model = ns["AnomalyTransformer"]

    # The reduced width/head/depth are deliberate diagnostic choices.
    def factory(win_size, enc_in, c_out, e_layers):
        assert e_layers == 3
        return model(win_size, enc_in, c_out, d_model=16, n_heads=1, e_layers=1, d_ff=32)

    scope = {
        "time": time,
        "os": os,
        "np": view,
        "torch": LocalWeights(),
        "nn": nn,
        "get_loader_segment": ns["get_loader_segment"],
        "AnomalyTransformer": factory,
    }
    module = ast.parse(paths["solver.py"].read_bytes()).body
    run_nodes(
        [
            pick(module, n)
            for n in ("my_kl_loss", "adjust_learning_rate", "EarlyStopping", "Solver")
        ],
        scope,
        "solver.py",
    )
    return scope


def equal_mass(pooled, order, totals):
    """Use the very same scores. Give each included timestamp unit total mass."""
    starts = np.asarray(order, dtype=np.int32)
    n = totals["raw_train"]
    assert np.array_equal(np.sort(starts), np.arange(n - 99))
    t = (starts[:, None] + np.arange(100, dtype=np.int32)).reshape(-1)
    multiplicity = np.bincount(t, minlength=n)
    split = totals["train_entries"]
    assert len(t) == split
    assert multiplicity.max() == 100 and multiplicity.min() == 1
    assert (
        int((multiplicity == 100).sum())
        == totals["interior_training_points_with_multiplicity_100"]
    )
    weights = np.ones(pooled.size, dtype=np.float64)
    weights[:split] = 1.0 / multiplicity[t]
    assert np.allclose(np.bincount(t, weights=weights[:split]), 1, rtol=0, atol=1e-12)
    assert abs(weights.sum() - (n + totals["test_entries"])) < 1e-6
    # Inverse empirical CDF on BOTH sides isolates weighting from interpolation.
    # Compute once by explicit order statistics, then verify with NumPy.
    sorted_indices = np.argsort(pooled)
    cumulative = np.cumsum(weights[sorted_indices])
    idx = int(np.searchsorted(cumulative, 0.99 * cumulative[-1]))
    eq = pooled[sorted_indices[idx]]
    ordinary = pooled[sorted_indices[math.ceil(0.99 * len(pooled)) - 1]]
    assert ordinary == np.quantile(pooled, 0.99, method="inverted_cdf")
    assert eq == np.quantile(pooled, 0.99, method="inverted_cdf", weights=weights)
    test = pooled[split:]
    a = test > ordinary
    b = test > eq
    return {
        "quantile_rule_both_sides": "0.99 inverse empirical CDF, strict greater-than for alarms",
        "training_weight_before": split,
        "training_weight_after": n,
        "test_weight_unchanged": len(test),
        "ordinary_cdf_threshold": float(ordinary),
        "equal_timestamp_mass_threshold": float(eq),
        "ordinary_cdf_flags": int(a.sum()),
        "equal_mass_flags": int(b.sum()),
        "different_flags": int((a != b).sum()),
        "new_flags": int((b & ~a).sum()),
        "removed_flags": int((a & ~b).sum()),
        "unit_mass_per_retained_time_verified": True,
        "limits": "Artificial weighting control on identical scores, not the paper's validation protocol.",
    }


def probe(paths, totals):
    # All training and test windows, original scoring and original percentile route.
    # The official validation pass in train() runs too. Only one checkpoint exists.
    view = ArrayView(paths, "MSL")
    ns = model_scope(paths, view)
    torch.manual_seed(23)
    np.random.seed(23)
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    solver = ns["Solver"](
        {
            "data_path": "MSL",
            "dataset": "MSL",
            "batch_size": 256,
            "win_size": 100,
            "input_c": 55,
            "output_c": 55,
            "lr": 1e-4,
            "k": 3,
            "anormly_ratio": 1,
            "num_epochs": 1,
            "model_save_path": str(paths["solver.py"].parent),
        }
    )
    solver.train()
    # Record which training window each scoring row belongs to after shuffling.
    # num_workers=0 keeps the recorded order identical to the batch order.
    seen = []
    dataset = solver.train_loader.dataset
    assert solver.train_loader.num_workers == 0
    kind = type(dataset)
    original = kind.__getitem__

    def track(self, index):
        if self is dataset:
            seen.append(int(index))
        return original(self, index)

    kind.__getitem__ = track
    try:
        with torch.no_grad():
            solver.test()
    finally:
        kind.__getitem__ = original
    pooled = view.captured
    split = totals["train_entries"]
    assert pooled.shape == (totals["pooled_entries"],) and np.isfinite(pooled).all()
    train, test = pooled[:split], pooled[split:]
    # Exactly the same test scores were computed in both sweeps. Also handle
    # labels being float32 arrays of the same shape.
    repeated = sum(np.array_equal(test, arr) for arr in view.test_copies)
    assert repeated == 2
    base = np.percentile(pooled, 99)
    no_test = np.percentile(train, 99)
    pred = test > base
    control = test > no_test
    return {
        "data": "MSL",
        "diagnostic_only": True,
        "epochs": 1,
        "d_model": 16,
        "d_ff": 32,
        "heads": 1,
        "layers": 1,
        "seed": 23,
        "batch_size": 256,
        "window": 100,
        "score_vector_count": len(pooled),
        "equal_time_control": equal_mass(pooled, seen, totals),
        "two_identical_test_score_vectors": True,
        "published_pool_threshold": float(base),
        "training_scores_only_threshold": float(no_test),
        "flags_before_adjustment_pool": int(pred.sum()),
        "flags_before_adjustment_training_only": int(control.sum()),
        "flags_different_on_same_test_scores": int(np.count_nonzero(pred != control)),
        "scope": "One new small CPU run on real data. No author weights. Only the source of the percentile changes between these two classifications. Label-based interval adjustment is excluded from the alarm counts.",
    }


def main():
    paths, out, counts_only = prepare()
    with contextlib.redirect_stdout(io.StringIO()):
        counts = {name: inventory(paths, name) for name in ("MSL", "SMAP")}
    result = {
        "paper": "https://ise.thss.tsinghua.edu.cn/~mlong/doc/anomaly-transformer-iclr22.pdf",
        "paper_sha256": "b3308d4695dd8f5f8d874ad24076b0ac92e938bf4e5c6b582b2ae585a820029f",
        "source_commit": "b0ee470c8012bff857fb600462aec6209c4a18d9",
        "inputs": SOURCES,
        "inventory": counts,
        "protocol": "Window 100. Training stride 1, threshold and final evaluation stride 100. All window values checked. Model-independent multiplicities.",
        "rights": "Original aggregate statistics CC BY 4.0. No network weights or third-party archives redistributed.",
    }
    print(json.dumps(counts), flush=True)
    if not counts_only:
        with contextlib.redirect_stdout(io.StringIO()):
            result["sensitivity"] = probe(paths, counts["MSL"])
    result["all_assertions_passed"] = True
    save(out, result)
    if not counts_only:
        print(json.dumps(result["sensitivity"]), flush=True)


if __name__ == "__main__":
    main()
