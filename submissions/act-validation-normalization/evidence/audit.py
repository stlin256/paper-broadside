#!/usr/bin/env python3
"""Trace validation data into ACT numerical preprocessing, using four complete public releases.

Original audit MITNC-1.0. Original aggregate results CC BY 4.0.
No video decoding, policy inference, training, evaluation rollouts, or archive extraction.
"""

import argparse
import ast
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
import time
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
import urllib.request

import h5py
import numpy as np
import pyarrow.parquet as pq
import torch
from torch.utils.data import DataLoader

SOURCES = {
    "utils.py": {
        "url": "https://raw.githubusercontent.com/tonyzhaozh/act/742c753c0d4a5d87076c8f69e5628c79a8cc5488/utils.py",
        "sha256": "71315de9e613024e781f089c2f46baa6a94be79daa97a45c8601829fc1badcec",
        "bytes": 6969,
    },
    "imitate_episodes.py": {
        "url": "https://raw.githubusercontent.com/tonyzhaozh/act/742c753c0d4a5d87076c8f69e5628c79a8cc5488/imitate_episodes.py",
        "sha256": "f2b057cd497f3fef20bdc4197879d1c02e1c751f83154cce0183fcc10f7e2540",
        "bytes": 17242,
    },
    "constants.py": {
        "url": "https://raw.githubusercontent.com/tonyzhaozh/act/742c753c0d4a5d87076c8f69e5628c79a8cc5488/constants.py",
        "sha256": "2e27d4412e2b7e1f2e4148105fdf514d8c52ec6c8f1c86ef0549c475e8b91d86",
        "bytes": 4021,
    },
    "policy.py": {
        "url": "https://raw.githubusercontent.com/tonyzhaozh/act/742c753c0d4a5d87076c8f69e5628c79a8cc5488/policy.py",
        "sha256": "352efca415ee0e31073a27ca91560195702d1e9b545e573a3a668a53f06dd127",
        "bytes": 3277,
    },
    "README.md": {
        "url": "https://raw.githubusercontent.com/tonyzhaozh/act/742c753c0d4a5d87076c8f69e5628c79a8cc5488/README.md",
        "sha256": "5059f601c1f0409556fd467150b99e93208de5d5594e9049f87ca92b24a5e7a2",
        "bytes": 3500,
    },
    "aloha_sim_transfer_cube_human/file-000.parquet": {
        "url": "https://huggingface.co/datasets/lerobot/aloha_sim_transfer_cube_human/resolve/6a43d500f101255823a9d2b9dc244eeb01a2cd31/data/chunk-000/file-000.parquet",
        "sha256": "8d02ba269356ed960741c3169e8106383b960583e9cd1e5960a0495580a9d6c2",
        "bytes": 1043784,
    },
    "aloha_sim_transfer_cube_human/file-001.parquet": {
        "url": "https://huggingface.co/datasets/lerobot/aloha_sim_transfer_cube_human/resolve/6a43d500f101255823a9d2b9dc244eeb01a2cd31/data/chunk-000/file-001.parquet",
        "sha256": "511f9e17bdf1599772ea9cf81ad8da847363e7183924945f07f58f14b23dea3a",
        "bytes": 1031127,
    },
    "aloha_sim_transfer_cube_human/file-002.parquet": {
        "url": "https://huggingface.co/datasets/lerobot/aloha_sim_transfer_cube_human/resolve/6a43d500f101255823a9d2b9dc244eeb01a2cd31/data/chunk-000/file-002.parquet",
        "sha256": "b1c03ed840cd018748b51dc5c9a2d0cdf20cee051214725cfbef2742ca274b96",
        "bytes": 186569,
    },
    "aloha_sim_insertion_human/file-000.parquet": {
        "url": "https://huggingface.co/datasets/lerobot/aloha_sim_insertion_human/resolve/cc571a3c661df81b566dbfde3d5c1e85fcdf7884/data/chunk-000/file-000.parquet",
        "sha256": "b56ca5d5cc69070b753b10578a8a0da6a4ec883e34bf9666b0c51c7c42b5c2b9",
        "bytes": 855778,
    },
    "aloha_sim_insertion_human/file-001.parquet": {
        "url": "https://huggingface.co/datasets/lerobot/aloha_sim_insertion_human/resolve/cc571a3c661df81b566dbfde3d5c1e85fcdf7884/data/chunk-000/file-001.parquet",
        "sha256": "08a89503fe1dab024a0816d39a808edcce266696b8891210675b1b6ba8caa28e",
        "bytes": 847617,
    },
    "aloha_sim_insertion_human/file-002.parquet": {
        "url": "https://huggingface.co/datasets/lerobot/aloha_sim_insertion_human/resolve/cc571a3c661df81b566dbfde3d5c1e85fcdf7884/data/chunk-000/file-002.parquet",
        "sha256": "1d65593f389d9446ddc84e6cfe8c18f38d1112652f7568b5a308234b58dfa750",
        "bytes": 855579,
    },
    "aloha_sim_insertion_human/file-003.parquet": {
        "url": "https://huggingface.co/datasets/lerobot/aloha_sim_insertion_human/resolve/cc571a3c661df81b566dbfde3d5c1e85fcdf7884/data/chunk-000/file-003.parquet",
        "sha256": "54984c0d8b6e0b120ad31943c88bfda70c4a7c24b8fe00f7d1d7415e0c4993cd",
        "bytes": 293268,
    },
    "aloha_sim_transfer_cube_scripted/file-000.parquet": {
        "url": "https://huggingface.co/datasets/lerobot/aloha_sim_transfer_cube_scripted/resolve/c5467ba9059e4c65f27775ced212076980a173fb/data/chunk-000/file-000.parquet",
        "sha256": "4c74dc47dd06f33105116031d9024abaa1080847dbff99629be01a2d6367e441",
        "bytes": 2622109,
    },
    "aloha_sim_insertion_scripted/file-000.parquet": {
        "url": "https://huggingface.co/datasets/lerobot/aloha_sim_insertion_scripted/resolve/8ab660912970111cbb26738b11458e6fc4a4aed1/data/chunk-000/file-000.parquet",
        "sha256": "ca1ac794a57aedc45665c7406938790af55371f128dac91a5e2f117b082cc56e",
        "bytes": 1223433,
    },
    "aloha_sim_insertion_scripted/file-001.parquet": {
        "url": "https://huggingface.co/datasets/lerobot/aloha_sim_insertion_scripted/resolve/8ab660912970111cbb26738b11458e6fc4a4aed1/data/chunk-000/file-001.parquet",
        "sha256": "0515a20b6eb63ab586be69db89e049b3650a987872baa654f59ef72545fa2d6c",
        "bytes": 1223295,
    },
    "aloha_sim_insertion_scripted/file-002.parquet": {
        "url": "https://huggingface.co/datasets/lerobot/aloha_sim_insertion_scripted/resolve/8ab660912970111cbb26738b11458e6fc4a4aed1/data/chunk-000/file-002.parquet",
        "sha256": "351c78b99a4829ce3718aaf6ee91988f59c901071ed785ab0920cb597deb899f",
        "bytes": 954168,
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


NUMERIC_SHA256 = {
    "aloha_sim_insertion_human": "9046264ca6961974e3be06ee3b7c5368bc980dc1aa12a28106162a8c27bcf4fe",
    "aloha_sim_insertion_scripted": "3757c325d3cdb897529c6d715b303554b21ea062b8bd4c0aa0ceead6c1bbef62",
    "aloha_sim_transfer_cube_human": "b6e8c41927e8c0123c9270b0e5d6ed433c91d63d15bc83d107d625e8298bf0ab",
    "aloha_sim_transfer_cube_scripted": "fdeb36f5ddbd2546a4b8f602d078864aec2b97cd9460113026266fdd96619a56",
}
RAW = {
    "aloha_sim_transfer_cube_human": "https://huggingface.co/datasets/lerobot-raw/aloha_sim_transfer_cube_human_raw/resolve/bd7d4b46c3b72deb44a26c776d76f6281b51bb77/episode_",
    "aloha_sim_transfer_cube_scripted": "https://huggingface.co/datasets/lerobot-raw/aloha_sim_transfer_cube_scripted_raw/resolve/6d6d1f4868d80ae9130189a968b43ab00487e549/episode_",
    "aloha_sim_insertion_human": "https://huggingface.co/datasets/lerobot-raw/aloha_sim_insertion_human_raw/resolve/28d8b88ad3ae6bca8c1fb5b435170d61a66a93d4/episode_",
    "aloha_sim_insertion_scripted": "https://huggingface.co/datasets/lerobot-raw/aloha_sim_insertion_scripted_raw/resolve/43c4887317bfd75800a71c33d33952e176c83cca/episode_",
}


class Window(io.BytesIO):
    """Expose the advertised file extent to h5py. Reads are limited to the fetched prefix."""

    def __init__(self, raw, size):
        super().__init__(raw)
        self.length = len(raw)
        self.original = size

    def seek(self, n, whence=0):
        if whence == 2:
            return super().seek(self.original + n, 0)
        return super().seek(n, whence)

    def readinto(self, b):
        if self.tell() + len(b) > self.length:
            raise IOError("Out of range in HDF5 prefix")
        return super().readinto(b)


def raw_episode(entry):
    task, i = entry
    n = 500 if task.endswith("insertion_human") else 400
    end = 4384 + 3 * 14 * 4 * n - 1
    url = RAW[task] + str(i) + ".hdf5"
    for trial in range(4):
        try:
            req = urllib.request.Request(
                url, headers={"Range": "bytes=0-" + str(end), "Accept-Encoding": "identity"}
            )
            with urllib.request.urlopen(req, timeout=75) as r:
                match = re.fullmatch(r"bytes 0-(\d+)/(\d+)", r.headers.get("Content-Range", ""))
                if r.status != 206 or not match or int(match.group(1)) != end:
                    raise IOError("Check partial response for " + task + str(i))
                extent = int(match.group(2))
                buf = r.read(end + 2)
            if len(buf) != end + 1:
                raise IOError("Incomplete HDF5 prefix")
            with h5py.File(Window(buf, extent), "r") as src:
                assert src.attrs["sim"]
                values = []
                for key in ("observations/qpos", "observations/qvel", "action"):
                    field = src[key]
                    assert field.shape == (n, 14) and field.dtype == np.float32
                    assert field.id.get_offset() + field.nbytes <= len(buf)
                    values.append(field[:])
                return np.stack(values)
        except (OSError, TimeoutError) as exc:
            if trial == 3:
                raise
            time.sleep(2 ** (trial + 1))


def load_numerical(root, task):
    dest = root / (task + "-hdf5-columns.npz")
    if not dest.exists():
        with ThreadPoolExecutor(max_workers=3) as pool:
            items = list(pool.map(raw_episode, [(task, i) for i in range(50)]))
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as f:
            np.savez_compressed(f, columns=np.stack(items))
    with np.load(dest, allow_pickle=False) as f:
        a = f["columns"]
    if sha(a.astype("<f4", copy=False).tobytes()) != NUMERIC_SHA256[task]:
        raise ValueError("Raw columns changed: " + task)
    return a


class Projection:
    """Serve the published HDF5 keys from immutable in-memory projections.

    Position, velocity and action use the actual raw float32 values. Only the
    unused video interface gets a one-pixel placeholder.
    """

    def __init__(self, state, action, velocity):
        self.rows = {}
        for i, (s, a) in enumerate(zip(state, action)):
            out = io.BytesIO()
            with h5py.File(out, "w") as h:
                h.attrs["sim"] = True
                h.create_dataset("observations/qpos", data=s)
                h.create_dataset("action", data=a)
                h.create_dataset("observations/qvel", data=velocity[i])
                h.create_dataset(
                    "observations/images/top", shape=(len(s), 1, 1, 3), dtype="u1", fillvalue=0
                )
            self.rows[i] = out.getvalue()
        self.lookup = {"all": list(range(len(state)))}

    def File(self, path, mode):
        directory, base = os.path.split(path)
        assert mode == "r" and base.startswith("episode_") and base.endswith(".hdf5")
        requested = int(base.split("_")[1].split(".")[0])
        idx = self.lookup[directory][requested]
        return h5py.File(io.BytesIO(self.rows[idx]), "r")


def real_arrays(name, paths):
    parts = [paths[k] for k in sorted(paths) if k.startswith(name + "/")]
    fields = ["episode_index", "frame_index", "observation.state", "action"]
    chunks = [pq.read_table(p, columns=fields) for p in parts]

    def stack(key):
        return np.concatenate([np.array(t[key].to_pylist()) for t in chunks])

    ids = stack("episode_index")
    steps = stack("frame_index")
    n = 500 if name.endswith("insertion_human") else 400
    assert len(ids) == 50 * n and np.array_equal(ids, np.repeat(np.arange(50), n))
    assert np.array_equal(steps, np.tile(np.arange(n), 50))
    out = [stack(field).astype(np.float32).reshape(50, n, 14) for field in fields[2:]]
    assert all(np.isfinite(x).all() for x in out)
    return out


def original(paths, projection):
    ns = {"np": np, "torch": torch, "h5py": projection, "os": os, "DataLoader": DataLoader}
    nodes = ast.parse(paths["utils.py"].read_bytes()).body
    run_nodes(
        [
            pick(nodes, key)
            for key in ("set_seed", "EpisodicDataset", "get_norm_stats", "load_data")
        ],
        ns,
        "utils.py",
    )
    return ns


def val(v):
    return round(float(v), 9)


def stats(data, full, training, kind, train_ids, val_ids):
    full_mu = full[kind + "_mean"]
    full_std = full[kind + "_std"]
    subset_mu = training[kind + "_mean"]
    subset_std = training[kind + "_std"]
    numeric = data.astype(np.float64)
    for part, m, s in [(numeric, full_mu, full_std), (numeric[train_ids], subset_mu, subset_std)]:
        check_mean = part.mean(axis=(0, 1))
        check_std = part.std(axis=(0, 1), ddof=1).clip(0.01, None)
        np.testing.assert_allclose(m, check_mean, rtol=2e-5, atol=1e-6)
        np.testing.assert_allclose(s, check_std, rtol=2e-5, atol=1e-6)
    val_mu = numeric[val_ids].mean(axis=(0, 1))
    train_mu = numeric[train_ids].mean(axis=(0, 1))
    np.testing.assert_allclose(full_mu, 0.8 * train_mu + 0.2 * val_mu, rtol=2e-5, atol=1e-6)
    # Evaluate all training rows rather than just random chunks.
    src = data[train_ids]
    observed = (src - full_mu) / full_std
    reference = (src - subset_mu) / subset_std
    change = np.abs(observed - reference)
    shifted_mean = np.abs((full_mu - subset_mu) / full_std)
    k = int(shifted_mean.argmax())
    # A holdout-only intervention with fixed sample count: duplicate the
    # first ten sorted training demos into the ten holdout slots.
    control = data.copy()
    control[val_ids] = data[sorted(train_ids)[: len(val_ids)]]
    assert np.array_equal(control[train_ids], src)
    metric = {
        "dimensions": 14,
        "means_different_over_1e-6": int(np.count_nonzero(abs(full_mu - subset_mu) > 1e-6)),
        "stds_different_over_1e-6": int(np.count_nonzero(abs(full_std - subset_std) > 1e-6)),
        "train_frames": int(np.prod(src.shape[:2])),
        "frames_changed_on_any_coordinate_over_1e-5": int((change.max(axis=2) > 1e-5).sum()),
        "mean_absolute_shift_all_coordinates": val(change.mean(dtype=np.float64)),
        "largest_absolute_shift": val(change.max()),
        "largest_mean_shift_in_full_std_units": {
            "coordinate_0based": k,
            "train_mean": val(train_mu[k]),
            "heldout_mean": val(val_mu[k]),
            "all_mean": val(full_mu[k]),
            "all_std": val(full_std[k]),
            "train_std": val(subset_std[k]),
            "absolute_standardized_train_mean": val(shifted_mean[k]),
        },
        "per_dimension": [
            {
                "coordinate_0based": j,
                "train_mean": val(subset_mu[j]),
                "all_mean": val(full_mu[j]),
                "train_std": val(subset_std[j]),
                "all_std": val(full_std[j]),
            }
            for j in range(14)
        ],
    }
    return metric, control


def inspect(name, paths, config):
    state_pq, action_pq = real_arrays(name, paths)
    raw = load_numerical(paths["utils.py"].parent, name)
    obs, velocity, action = raw[:, 0], raw[:, 1], raw[:, 2]
    # The public Parquet conversion uses lexicographic filenames. Compare
    # bytes per trajectory and retain numeric HDF5 order for the main audit.
    order = sorted(range(50), key=lambda i: f"episode_{i}.hdf5")
    for source, converted in [(obs, state_pq), (action, action_pq)]:
        assert source[order].tobytes() == converted.tobytes()
        assert len({sha(episode.tobytes()) for episode in source}) == 50
    task = config[name.removeprefix("aloha_")]
    assert (task["num_episodes"], task["episode_len"], task["camera_names"]) == (
        50,
        len(obs[0]),
        ["top"],
    )
    source = Projection(obs, action, velocity)
    ns = original(paths, source)
    ns["set_seed"](1)
    train, valid, full, is_sim = ns["load_data"]("all", 50, ["top"], 8, 8)
    tr = train.dataset.episode_ids.tolist()
    va = valid.dataset.episode_ids.tolist()
    split = np.random.RandomState(1).permutation(50)
    assert tr == split[:40].tolist() and va == split[40:].tolist() and is_sim
    assert set(tr).isdisjoint(va) and sorted(tr + va) == list(range(50))
    assert train.dataset.norm_stats is valid.dataset.norm_stats is full
    source.lookup["train"] = sorted(tr)
    training = ns["get_norm_stats"]("train", len(tr))
    renumbered = [order[i] for i in va]
    assert sorted(set(renumbered) & set(va)) == [0, 16]
    metrics = {}
    changed = []
    for kind, d in (("qpos", obs), ("action", action)):
        result, control = stats(d, full, training, kind, tr, va)
        metrics[kind] = result
        changed.append(control)
    other = Projection(*changed, velocity)
    other.lookup["train"] = sorted(tr)
    alt = original(paths, other)
    alt["set_seed"](1)
    alt_train, alt_val, alt_full, _ = alt["load_data"]("all", 50, ["top"], 8, 8)
    assert (
        alt_train.dataset.episode_ids.tolist() == tr and alt_val.dataset.episode_ids.tolist() == va
    )
    alt_subset = alt["get_norm_stats"]("train", len(tr))
    for key in ("qpos_mean", "action_mean", "qpos_std", "action_std"):
        assert np.array_equal(training[key], alt_subset[key])
        assert not np.allclose(full[key], alt_full[key], atol=1e-6, rtol=0)
    # Matched random crop through the original loader, for each of the 40
    # training episodes. The pixel placeholder has no role in these two outputs.
    matched = 0
    for j, idx in enumerate(tr):
        np.random.seed(200 + j)
        _, q, x, pad = train.dataset[j]
        np.random.seed(200 + j)
        _, q2, x2, pad2 = alt_train.dataset[j]
        t = int(pad.sum().item())
        count = len(pad) - t
        assert torch.equal(pad, pad2)
        assert np.allclose(q.numpy(), (obs[idx, t] - full["qpos_mean"]) / full["qpos_std"])
        assert np.allclose(
            x[:count].numpy(), (action[idx, t:] - full["action_mean"]) / full["action_std"]
        )
        assert np.allclose(
            x2[:count].numpy(),
            (action[idx, t:] - alt_full["action_mean"]) / alt_full["action_std"],
        )
        matched += int(
            bool(torch.max(abs(q - q2)) > 1e-5 and torch.max(abs(x[:count] - x2[:count])) > 1e-5)
        )
    return {
        "episodes": 50,
        "train": len(tr),
        "validation": len(va),
        "frames": int(np.prod(obs.shape[:2])),
        "validation_episode_indices": sorted(va),
        "parquet_validation_mapped_to_source_indices": sorted(renumbered),
        "overlap_after_renumbering": 2,
        "all_state_action_bytes_match_after_reordering": True,
        "inputs_disjoint": True,
        "original_normalizer_is_shared": True,
        "holdout_only_replacement": {
            "same_training_inputs_and_indices": True,
            "same_train_only_stats_bit_for_bit": True,
            "matched_source_crops": len(tr),
            "changed_state_and_unpadded_actions": matched,
        },
        **metrics,
    }


def main():
    paths, out = prepare()
    torch.set_num_threads(1)
    body = ast.parse(paths["constants.py"].read_bytes()).body
    select = [
        s
        for s in body
        if isinstance(s, ast.Assign)
        and isinstance(s.targets[0], ast.Name)
        and s.targets[0].id in ("DATA_DIR", "SIM_TASK_CONFIGS")
    ]
    configs = {}
    run_nodes(select, configs, "constants.py")
    train_entry = paths["imitate_episodes.py"].read_text()
    assert (
        train_entry.index("set_seed(1)")
        < train_entry.index("= load_data(")
        < train_entry.index("set_seed(seed)")
    )
    assert "if epoch_val_loss < min_val_loss:" in train_entry
    dirs = sorted({k.split("/")[0] for k in paths if k.endswith(".parquet")})
    assert len(dirs) == 4
    with redirect_stdout(io.StringIO()):
        reports = {name: inspect(name, paths, configs["SIM_TASK_CONFIGS"]) for name in dirs}
    total = sum(r["frames"] for r in reports.values())
    assert total == 85000
    result = {
        "paper": "https://arxiv.org/abs/2304.13705v1",
        "source_commit": "742c753c0d4a5d87076c8f69e5628c79a8cc5488",
        "sources": SOURCES,
        "raw_hdf5_url_stems": RAW,
        "episode_file_suffix": "{0..49}.hdf5",
        "sha256_raw_little_endian_float32_episode_field_time_joint": NUMERIC_SHA256,
        "scope": "Four public HDF5 releases in numeric file order, cross-checked against LeRobot Parquet. Not evidence that these bytes were used in the 2023 experiments.",
        "method": "Original split seed 1, load_data, get_norm_stats and EpisodicDataset.__getitem__. Statistics independently checked in float64 with the original standard-deviation floor. Full row comparisons use float32. The projection uses real velocities and fills the unused 1-pixel camera placeholders with zero.",
        "intervention": "Replace only ten held-out episodes with copies of the first ten sorted training episodes. Reuse seed 1. One matched crop per training episode uses NumPy seeds 200 through 239. This is a diagnostic, not an observed replacement in the source data.",
        "total_frames": total,
        "total_train_frames": sum(r["action"]["train_frames"] for r in reports.values()),
        "datasets": reports,
        "all_assertions_passed": True,
        "limits": "No validation image enters the numerical calculation. No model training, rollout, validation ranking change, or test leakage is inferred.",
        "rights": "Original aggregate measurements CC BY 4.0. No raw demonstrations, images, or upstream code distributed.",
    }
    save(out, result)
    print(
        json.dumps(
            {
                k: [
                    r["frames"],
                    r["action"]["frames_changed_on_any_coordinate_over_1e-5"],
                    r["holdout_only_replacement"]["changed_state_and_unpadded_actions"],
                ]
                for k, r in reports.items()
            }
        )
    )


if __name__ == "__main__":
    main()
