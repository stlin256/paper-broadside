#!/usr/bin/env python3
"""Trace the Push-T split from raw episode boundaries through the public training logs.

CPU only. Reads numerical Zarr arrays and a fixed prefix of each log, never
executes downloaded training entry points or reads weights. The script is
MITNC-1.0 and original derived counts are CC BY 4.0.
"""

import argparse
import ast
from collections import Counter
import copy
import hashlib
import json
import math
from pathlib import Path
from typing import Optional
import urllib.request
import zipfile

import numcodecs
import numpy as np
from torch.utils.data import DataLoader
import yaml

SOURCES = {
    "diffusion_policy/common/sampler.py": {
        "url": "https://raw.githubusercontent.com/real-stanford/diffusion_policy/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/common/sampler.py",
        "sha256": "3dc7afb686a418abf4ceee4648dafb7e1be901bb70b1539530f9f9964cad1688",
        "bytes": 5891,
    },
    "diffusion_policy/dataset/pusht_dataset.py": {
        "url": "https://raw.githubusercontent.com/real-stanford/diffusion_policy/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/dataset/pusht_dataset.py",
        "sha256": "966adacc891377722c9efc261b50aab02325423ec934898192a90904416d7914",
        "bytes": 3217,
    },
    "diffusion_policy/dataset/pusht_image_dataset.py": {
        "url": "https://raw.githubusercontent.com/real-stanford/diffusion_policy/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/dataset/pusht_image_dataset.py",
        "sha256": "1c3cc71f10cdf71d0bfbea411068a62ef876ee7508dfd7c1d1cfbe770650b0f5",
        "bytes": 3584,
    },
    "diffusion_policy/workspace/train_diffusion_unet_lowdim_workspace.py": {
        "url": "https://raw.githubusercontent.com/real-stanford/diffusion_policy/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/workspace/train_diffusion_unet_lowdim_workspace.py",
        "sha256": "aca3bbbd1759148f67f648285c241a488e2ab1469dd5eb6a158fc445c72b6e1c",
        "bytes": 12401,
    },
    "diffusion_policy/workspace/train_diffusion_unet_hybrid_workspace.py": {
        "url": "https://raw.githubusercontent.com/real-stanford/diffusion_policy/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/workspace/train_diffusion_unet_hybrid_workspace.py",
        "sha256": "1d69542bdb37906c899f25465e0c178b0581cbf4760de326a78899d67b0cd029",
        "bytes": 12070,
    },
    "diffusion_policy/workspace/train_diffusion_transformer_lowdim_workspace.py": {
        "url": "https://raw.githubusercontent.com/real-stanford/diffusion_policy/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/workspace/train_diffusion_transformer_lowdim_workspace.py",
        "sha256": "99709af16d4d7cf27fe6007c0f378caebf0b4505833ffc7bf6d3fff84f44bf3a",
        "bytes": 12304,
    },
    "diffusion_policy/common/replay_buffer.py": {
        "url": "https://raw.githubusercontent.com/real-stanford/diffusion_policy/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/common/replay_buffer.py",
        "sha256": "c8d59f208525ed5c2164b67f85faf8642251d408533eec1639282076a79d80b4",
        "bytes": 20511,
    },
    "diffusion_policy/model/common/normalizer.py": {
        "url": "https://raw.githubusercontent.com/real-stanford/diffusion_policy/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/model/common/normalizer.py",
        "sha256": "92322852fc04d956d0dd43a2e41fb461dee246bbf97ddc7940186a9307525ed3",
        "bytes": 11901,
    },
    "README.md": {
        "url": "https://raw.githubusercontent.com/real-stanford/diffusion_policy/5ba07ac6661db573af695b419a7947ecb704690f/README.md",
        "sha256": "51b6717d694a4ea4b476cf07c64651dc58643402beb0a27cda38a87cc58334b0",
        "bytes": 25219,
    },
    "img.yaml": {
        "url": "https://diffusion-policy.cs.columbia.edu/data/experiments/image/pusht/diffusion_policy_cnn/config.yaml",
        "sha256": "a335ac5d4fda88ef53b4c04788b58966e2a72c7540abb5465a22d4edac2e6f9b",
        "bytes": 3743,
    },
    "low.yaml": {
        "url": "https://diffusion-policy.cs.columbia.edu/data/experiments/low_dim/pusht/diffusion_policy_cnn/config.yaml",
        "sha256": "e24a27f20dfb98ceaa7fc0fc57b3a4d4ea5f2d812d81772df1cd3b9ddb0e025d",
        "bytes": 3531,
    },
    "trans.yaml": {
        "url": "https://diffusion-policy.cs.columbia.edu/data/experiments/low_dim/pusht/diffusion_policy_transformer/config.yaml",
        "sha256": "163cee1d7e0df0dc6c9864a67879daca9823b31428df8c8a1a86fa4d93be3006",
        "bytes": 3506,
    },
    "img-0.jsonl": {
        "url": "https://diffusion-policy.cs.columbia.edu/data/experiments/image/pusht/diffusion_policy_cnn/train_0/logs.json.txt",
        "sha256": "5470494eabd609ddbf94ef8515cb5f94e3f1b19f79d71471ee9c97f67e63fdfd",
        "bytes": 131072,
        "range": "bytes=0-131071",
    },
    "img-1.jsonl": {
        "url": "https://diffusion-policy.cs.columbia.edu/data/experiments/image/pusht/diffusion_policy_cnn/train_1/logs.json.txt",
        "sha256": "335c3d84199317b439da8d6530ba45b91fed88bdb77cbfbb3837b35d8082f4a4",
        "bytes": 131072,
        "range": "bytes=0-131071",
    },
    "img-2.jsonl": {
        "url": "https://diffusion-policy.cs.columbia.edu/data/experiments/image/pusht/diffusion_policy_cnn/train_2/logs.json.txt",
        "sha256": "d3b9918ab312868ffeaa3af8250bf3e14465e4d3609423bd5374d3ca23e13394",
        "bytes": 131072,
        "range": "bytes=0-131071",
    },
    "low-0.jsonl": {
        "url": "https://diffusion-policy.cs.columbia.edu/data/experiments/low_dim/pusht/diffusion_policy_cnn/train_0/logs.json.txt",
        "sha256": "5656e97fc21b33b646050867d6874a6d89c5bc8984841144705d78131e71f231",
        "bytes": 131072,
        "range": "bytes=0-131071",
    },
    "low-1.jsonl": {
        "url": "https://diffusion-policy.cs.columbia.edu/data/experiments/low_dim/pusht/diffusion_policy_cnn/train_1/logs.json.txt",
        "sha256": "327f754ac449de6930c3f50e36777fb74d992528e3cf104dff0855fbd1c864ec",
        "bytes": 131072,
        "range": "bytes=0-131071",
    },
    "low-2.jsonl": {
        "url": "https://diffusion-policy.cs.columbia.edu/data/experiments/low_dim/pusht/diffusion_policy_cnn/train_2/logs.json.txt",
        "sha256": "2ecb6ca0d146dc2cdd9037d04527d2a23b9277a5247506334f8a317e8b0d77d2",
        "bytes": 131072,
        "range": "bytes=0-131071",
    },
    "trans-0.jsonl": {
        "url": "https://diffusion-policy.cs.columbia.edu/data/experiments/low_dim/pusht/diffusion_policy_transformer/train_0/logs.json.txt",
        "sha256": "42fb1e274c66fed8abcbc9ee557d5a1ff8a60d0a444d823be43a54854a1b59e8",
        "bytes": 131072,
        "range": "bytes=0-131071",
    },
    "trans-1.jsonl": {
        "url": "https://diffusion-policy.cs.columbia.edu/data/experiments/low_dim/pusht/diffusion_policy_transformer/train_1/logs.json.txt",
        "sha256": "0d8561d5dc2a510ed69b888719c8b67cd6924200a6995658e3821165d5475b56",
        "bytes": 131072,
        "range": "bytes=0-131071",
    },
    "trans-2.jsonl": {
        "url": "https://diffusion-policy.cs.columbia.edu/data/experiments/low_dim/pusht/diffusion_policy_transformer/train_2/logs.json.txt",
        "sha256": "de94fc90852314002c583dce79079f9f24c91e4819a9c818a55d2c7fb12f79bd",
        "bytes": 131072,
        "range": "bytes=0-131071",
    },
    "pusht.zip": {
        "url": "https://diffusion-policy.cs.columbia.edu/data/training/pusht.zip",
        "sha256": "63d52a114a3f010861f0181309d165b7d69133ccae426ece2fc94caed147bdf9",
        "bytes": 30988725,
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
        headers = {"Accept-Encoding": "identity"}
        if "range" in meta:
            headers["Range"] = meta["range"]
        req = urllib.request.Request(meta["url"], headers=headers)
        with urllib.request.urlopen(req, timeout=360) as r:
            if "range" in meta:
                assert r.status == 206 and r.headers["Content-Range"].startswith("bytes 0-131071/")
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
    opts = parser.parse_args()
    opts.cache.mkdir(exist_ok=True, parents=True)
    return {name: fetch(opts.cache, name) for name in SOURCES}, opts.out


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


def array(z, name):
    # These arrays have only one chunk along every axis after the first.
    path = "pusht/pusht_cchi_v7_replay.zarr/" + name + "/"
    meta = json.loads(z.read(path + ".zarray"))
    shape, block = meta["shape"], meta["chunks"]
    assert meta["zarr_format"] == 2 and meta["order"] == "C"
    assert meta["filters"] is None and shape[1:] == block[1:]
    assert meta["compressor"]["id"] == "blosc"
    decoder = numcodecs.get_codec(meta["compressor"])
    data = []
    for i in range(math.ceil(shape[0] / block[0])):
        raw = z.read(path + str(i) + ".0" * (len(shape) - 1))
        data.append(np.frombuffer(decoder.decode(raw), dtype=meta["dtype"]).reshape(block))
    result = np.concatenate(data)[: shape[0]]
    assert list(result.shape) == shape and np.isfinite(result).all()
    return result


def methods(paths):
    with zipfile.ZipFile(paths["pusht.zip"]) as z:
        ends = array(z, "meta/episode_ends")
        columns = {k: array(z, "data/" + k) for k in ("state", "keypoint", "action")}
    assert len(ends) == 206 and all(len(c) == ends[-1] for c in columns.values())

    # Only the storage backend is replaced. Images are irrelevant to the mask,
    # length and interval calculation and are never decoded.
    class Buffer(dict):
        @classmethod
        def copy_from_path(cls, path, keys):
            assert path == "data/pusht/pusht_cchi_v7_replay.zarr"
            buf = cls({k: columns[k] for k in keys if k != "img"})
            buf.episode_ends = ends
            buf.n_episodes = len(ends)
            return buf

    ns = {
        "np": np,
        "Optional": Optional,
        "copy": copy,
        "ReplayBuffer": Buffer,
        "BaseImageDataset": object,
        "BaseLowdimDataset": object,
    }
    name = "diffusion_policy/common/sampler.py"
    tree = ast.parse(paths[name].read_bytes()).body
    chosen = [
        pick(tree, key)
        for key in ("create_indices", "get_val_mask", "downsample_mask", "SequenceSampler")
    ]
    # Pure Python execution of the upstream indexing body, without Numba JIT.
    chosen[0].decorator_list = []
    run_nodes(chosen, ns, name)
    for suffix, cls in (("", "PushTLowdimDataset"), ("_image", "PushTImageDataset")):
        name = "diffusion_policy/dataset/pusht" + suffix + "_dataset.py"
        typ = pick(ast.parse(paths[name].read_bytes()).body, cls)
        typ.body = [pick(typ.body, f) for f in ("__init__", "get_validation_dataset", "__len__")]
        run_nodes([typ], ns, name)
    return ns, ends


def by_episode(dataset, ends):
    indices = dataset.sampler.indices
    lengths = np.diff(np.r_[0, ends])
    # Identify the episode of every generated window and rule out crossings.
    left = np.searchsorted(ends, indices[:, 0], side="right")
    right = np.searchsorted(ends, indices[:, 1] - 1, side="right")
    assert np.array_equal(left, right)
    hist = np.bincount(left, minlength=len(ends))
    mask = dataset.train_mask
    assert np.array_equal(hist > 0, mask)
    expected = np.maximum(
        lengths - dataset.horizon + dataset.pad_before + dataset.pad_after + 1, 0
    )
    assert np.array_equal(hist, mask * expected)
    assert len(dataset) == len(indices) == int(hist.sum())
    # Check the actual action array returned by the original sequence sampler
    # against every window's start/end and its padded region.
    actions = dataset.replay_buffer["action"]
    for i, (a, b, c, d) in enumerate(indices):
        sample = dataset.sampler.sample_sequence(i)["action"]
        assert np.array_equal(sample[c:d], actions[a:b])
        assert np.all(sample[:c] == actions[a]) and np.all(sample[d:] == actions[b - 1])
    return {
        "episodes": int(mask.sum()),
        "raw_steps": int(lengths[mask].sum()),
        "windows": len(dataset),
        "no_window_crosses_boundary": True,
    }


def read_logs(paths, group, predicted):
    results = []
    for idx in range(3):
        path = paths[f"{group}-{idx}.jsonl"]
        # The last line may be a partial JSON object. Count only complete
        # epochs followed by a record from the next epoch.
        raw = path.read_bytes()
        lines = raw.split(b"\n")[:-1]
        rows = [json.loads(r) for r in lines if r.strip()]
        assert [r["global_step"] for r in rows] == list(range(len(rows)))
        assert all("train_loss" in r for r in rows)
        assert all(r["epoch"] <= s["epoch"] for r, s in zip(rows, rows[1:]))
        hist = Counter(r["epoch"] for r in rows)
        complete = range(rows[-1]["epoch"])
        assert len(complete) >= 3 and all(hist[t] == predicted for t in complete)
        results.append(
            {
                "run": idx,
                "complete_epochs_checked": len(complete),
                "steps_per_complete_epoch": predicted,
                "first_three_epoch_last_global_steps": [(t + 1) * predicted - 1 for t in range(3)],
            }
        )
    return results


def inspect(paths, ns, ends, group):
    cfg = yaml.safe_load(paths[group + ".yaml"].read_text())
    params = cfg["task"]["dataset"].copy()
    cls = ns[params.pop("_target_").rsplit(".", 1)[-1]]
    assert (
        params["val_ratio"] == 0.02 and params["seed"] == 42 and params["max_train_episodes"] == 90
    )
    initial = ns["get_val_mask"](len(ends), params["val_ratio"], params["seed"])
    train = cls(**params)
    val = train.get_validation_dataset()
    a, b = train.train_mask, val.train_mask
    assert np.all(~(a & b)) and np.all(a | b) and np.all(b[initial])
    assert int(initial.sum()) == 4 and int((b & ~initial).sum()) == 112
    s = by_episode(train, ends)
    v = by_episode(val, ends)
    bs = cfg["dataloader"]["batch_size"]
    assert not cfg["dataloader"].get("drop_last", False)
    assert cfg["training"]["gradient_accumulate_every"] == 1
    assert cfg["training"]["max_train_steps"] is None
    batches = len(DataLoader(train, batch_size=bs, shuffle=True, drop_last=False))
    assert batches == math.ceil(s["windows"] / bs)
    no_limit = cls(**dict(params, max_train_episodes=None))
    assert np.array_equal(no_limit.train_mask, ~initial)
    assert np.array_equal(no_limit.get_validation_dataset().train_mask, initial)
    full = len(DataLoader(no_limit, batch_size=bs, shuffle=True))
    assert batches != full
    observed = read_logs(paths, group, batches)
    return {
        "dataset_class": cls.__name__,
        "seed": params["seed"],
        "horizon": params["horizon"],
        "pad_before": params["pad_before"],
        "pad_after": params["pad_after"],
        "initial_validation": int(initial.sum()),
        "initial_training": int((~initial).sum()),
        "new_validation_from_downsampling": int((b & ~initial).sum()),
        "training": s,
        "validation": v,
        "batch_size": bs,
        "batches": batches,
        "training_mask_sha256": sha(a.astype("u1").tobytes()),
        "control_without_limit": {
            "train": int(no_limit.train_mask.sum()),
            "val": int(initial.sum()),
            "windows": len(no_limit),
            "batches": full,
        },
        "observed_log_prefixes": observed,
    }


def main():
    paths, out = prepare()
    ns, ends = methods(paths)
    reports = {group: inspect(paths, ns, ends, group) for group in ("low", "img", "trans")}
    assert len({v["training_mask_sha256"] for v in reports.values()}) == 1
    complete = sum(
        run["complete_epochs_checked"]
        for c in reports.values()
        for run in c["observed_log_prefixes"]
    )
    report = {
        "paper": "https://arxiv.org/abs/2303.04137v5",
        "page": 7,
        "table": 3,
        "code_commit": "5ba07ac6661db573af695b419a7947ecb704690f",
        "inputs": SOURCES,
        "file_episodes": len(ends),
        "file_steps": int(ends[-1]),
        "episode_length_range": [int(f(np.diff(np.r_[0, ends]))) for f in (min, max)],
        "results": reports,
        "all_three_training_masks_identical": True,
        "matched_complete_epochs_in_nine_prefixes": complete,
        "all_assertions_passed": True,
        "scope": "Original dataset split methods, sequence-index builder, sequence sampler and PyTorch DataLoader length. Read numerical Zarr data, skipped images and Numba compilation. Matched against complete epochs from the first 131072 bytes of nine released logs.",
        "limits": "Training samples only. Normalization can access the whole replay buffer. Epoch lengths cannot identify which episodes were seen. No full training, rollout, or inference about the effect on scores.",
        "rights": "Original measurements CC BY 4.0. No upstream code, trajectories or log contents bundled.",
    }
    save(out, report)
    print(
        json.dumps(
            {
                "episodes": len(ends),
                "complete_epochs": complete,
                "batches": {
                    g: [r["batches"], r["control_without_limit"]["batches"]]
                    for g, r in reports.items()
                },
            }
        )
    )


if __name__ == "__main__":
    main()
