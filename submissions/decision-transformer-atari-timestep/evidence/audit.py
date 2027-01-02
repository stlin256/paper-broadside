#!/usr/bin/env python3
"""Check the released Decision Transformer Atari timestep path on 40 Minari trajectories.

This is a numerical input audit, not a replication of the original DQN replay.
MITNC-1.0 for the audit code and CC BY 4.0 for original statistics.
The program reads no stored observations and never loads model weights.
"""

import argparse
import ast
import contextlib
import hashlib
import io
import json
from pathlib import Path
import re
import urllib.request
import numpy as np
import h5py
import torch
from torch.utils.data import Dataset

SOURCES = {
    "atari/create_dataset.py": {
        "url": "https://raw.githubusercontent.com/kzl/decision-transformer/e2d82e68f330c00f763507b3b01d774740bee53f/atari/create_dataset.py",
        "sha256": "5b96823d963c7aae119f28c9cc6eb93ae06cb6923a11d5f8bad35d3af99be712",
        "bytes": 3877,
    },
    "atari/fixed_replay_buffer.py": {
        "url": "https://raw.githubusercontent.com/kzl/decision-transformer/e2d82e68f330c00f763507b3b01d774740bee53f/atari/fixed_replay_buffer.py",
        "sha256": "014122fce36f6b9895c5d9c32aac1b1be22feba299eb44635f0cca9a6b54feeb",
        "bytes": 4371,
    },
    "atari/run_dt_atari.py": {
        "url": "https://raw.githubusercontent.com/kzl/decision-transformer/e2d82e68f330c00f763507b3b01d774740bee53f/atari/run_dt_atari.py",
        "sha256": "dd2b722ecfa94b15a2cfeffcbee02e31b13c738ec097dd46ce1d2495044e2be2",
        "bytes": 3656,
    },
    "atari/run.sh": {
        "url": "https://raw.githubusercontent.com/kzl/decision-transformer/e2d82e68f330c00f763507b3b01d774740bee53f/atari/run.sh",
        "sha256": "35c6cb1383fded2bfbcb863b7b677b0e3c9174039d60fac649f25eb2dd273ae3",
        "bytes": 1656,
    },
    "atari/readme-atari.md": {
        "url": "https://raw.githubusercontent.com/kzl/decision-transformer/e2d82e68f330c00f763507b3b01d774740bee53f/atari/readme-atari.md",
        "sha256": "8ad7cab362cac1e7315455f238af9ff47390e8ac9f70240aaab7516f2a50ec74",
        "bytes": 1031,
    },
    "atari/mingpt/model_atari.py": {
        "url": "https://raw.githubusercontent.com/kzl/decision-transformer/e2d82e68f330c00f763507b3b01d774740bee53f/atari/mingpt/model_atari.py",
        "sha256": "5218506db5cefa15239e9e890372cb923037c1fde8e46aef4d0e65b8a75f5910",
        "bytes": 13938,
    },
    "atari/mingpt/trainer_atari.py": {
        "url": "https://raw.githubusercontent.com/kzl/decision-transformer/e2d82e68f330c00f763507b3b01d774740bee53f/atari/mingpt/trainer_atari.py",
        "sha256": "03cf6bc2b1b2a258d6e6d7894d1c811ebb29cb2ba37fe2e8a51ca1ac586dac0f",
        "bytes": 13660,
    },
    "atari/mingpt/utils.py": {
        "url": "https://raw.githubusercontent.com/kzl/decision-transformer/e2d82e68f330c00f763507b3b01d774740bee53f/atari/mingpt/utils.py",
        "sha256": "fc3709afae43ee51740d40c037bd7cbc1da347afde3c394ac3366aa555e3410e",
        "bytes": 3296,
    },
    "atari/conda_env.yml": {
        "url": "https://raw.githubusercontent.com/kzl/decision-transformer/e2d82e68f330c00f763507b3b01d774740bee53f/atari/conda_env.yml",
        "sha256": "fb179d3e52157fdd225439628f942c8401f021957eaf7d1a2701d3d0e0ab02ed",
        "bytes": 317,
    },
    "pong.hdf5": {
        "url": "https://huggingface.co/datasets/farama-minari/atari/resolve/9bb759a7fcc0c720f944307ba4e5c3e0acac59bf/pong/expert-v0/data/main_data.hdf5",
        "sha256": "1f8e1d261193c5dfe231d40f79ee93730860737f4ffa36d7a9d24b442ced1f85",
        "bytes": 39524528,
    },
    "breakout.hdf5": {
        "url": "https://huggingface.co/datasets/farama-minari/atari/resolve/9bb759a7fcc0c720f944307ba4e5c3e0acac59bf/breakout/expert-v0/data/main_data.hdf5",
        "sha256": "d5c11e828652f9b24a57239a49cbb65f2bf9482c39f05d4a4891089487458861",
        "bytes": 70286492,
    },
    "seaquest.hdf5": {
        "url": "https://huggingface.co/datasets/farama-minari/atari/resolve/9bb759a7fcc0c720f944307ba4e5c3e0acac59bf/seaquest/expert-v0/data/main_data.hdf5",
        "sha256": "9331340cb60d54a0e6f23b03e36eae6978685392d8ede99876757e57918a0993",
        "bytes": 99413852,
    },
    "qbert.hdf5": {
        "url": "https://huggingface.co/datasets/farama-minari/atari/resolve/9bb759a7fcc0c720f944307ba4e5c3e0acac59bf/qbert/expert-v0/data/main_data.hdf5",
        "sha256": "a8214a17d677d6d6eabf3053615f6d9a747f3b645ab41bf3f206ef6064d6c580",
        "bytes": 145677776,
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


def episodes(path):
    rows = []
    with h5py.File(path, "r") as archive:
        assert set(archive) == {f"episode_{i}" for i in range(10)}
        for i in range(10):
            group = archive[f"episode_{i}"]
            a, r, term, trunc = [
                group[k][:] for k in ("actions", "rewards", "terminations", "truncations")
            ]
            assert a.shape == r.shape == term.shape == trunc.shape
            assert int(term.sum()) == 1 and term[-1] and not trunc.any()
            assert np.isfinite(r).all() and (r == np.rint(r)).all()
            rows.append((a, r, term))
    return rows


def source_methods(files, rows):
    # The source's FixedReplayBuffer API is adapted to this public corpus.
    # Only the three fields relevant to boundaries/targets come from disk.
    actions, rewards, flags = [np.concatenate(x) for x in zip(*rows)]

    class Reader:
        def __init__(self, **kw):
            self._loaded_buffers = True
            assert kw["replay_capacity"] == 100000

        def sample_transition_batch(self, batch_size, indices):
            assert batch_size == 1 and len(indices) == 1
            i = indices[0]
            # A row ID stands in for pixels. Only used to recover window starts.
            diagnostic = np.full((1, 1, 1, 1), i, dtype=np.float32)
            return (
                diagnostic,
                actions[i : i + 1],
                rewards[i : i + 1],
                None,
                None,
                None,
                flags[i : i + 1],
                indices,
            )

    ns = {"torch": torch, "np": np, "Dataset": Dataset, "FixedReplayBuffer": Reader}
    for file, name in [
        ("atari/create_dataset.py", "create_dataset"),
        ("atari/run_dt_atari.py", "StateActionReturnDataset"),
    ]:
        code = ast.parse(files[file].read_bytes()).body
        run_nodes([pick(code, name)], ns, file)
    # Only a single buffer, traversed in episode order. The original loader
    # stops when its budget is zero before decrementing, hence n-1 here.
    np.random.seed(123)
    assert len(flags) < 100000
    with contextlib.redirect_stdout(io.StringIO()):
        data, act, _, bounds, rtg, time = ns["create_dataset"](
            1, len(actions), "audit", "", len(rows) - 1
        )
    assert np.array_equal(bounds, np.flatnonzero(flags) + 1)
    assert np.array_equal(act, actions)
    assert np.array_equal(rtg, np.concatenate([r[::-1].cumsum()[::-1] for _, r, _ in rows]))
    assert time.shape == (len(act) + 1,)
    return ns["StateActionReturnDataset"], data, act, bounds, rtg, time


def config(files, game):
    commands = files["atari/run.sh"].read_text().splitlines()
    line = next(
        l for l in commands if f"--game '{game.capitalize()}'" in l and "reward_conditioned" in l
    )
    ctx = int(re.search(r"--context_length +(\d+)", line).group(1))
    assert ctx == (50 if game == "pong" else 30)
    assert "args.context_length*3" in files["atari/run_dt_atari.py"].read_text()
    assert "torch.gather(all_global_pos_emb" in files["atari/mingpt/model_atari.py"].read_text()
    assert "timesteps=torch.zeros" in files["atari/mingpt/trainer_atari.py"].read_text()
    return ctx


def check(game, files):
    rows = episodes(files[game + ".hdf5"])
    ctx = config(files, game)
    lengths = np.array([len(r) for a, r, t in rows])
    assert lengths.min() > 3 * ctx
    cls, data, actions, ends, rtg, times = source_methods(files, rows)
    start = np.r_[0, ends[:-1]]
    expected = np.concatenate([np.arange(length) for length in lengths])
    # Shift one boundary convention at a time. Neither the original return
    # targets nor actions are modified when replacing the timestep vector.
    assert len(data) == len(expected)
    assert np.array_equal(times[: ends[0]], expected[: ends[0]])
    assert np.all(times[ends[0] : -1] != expected[ends[0] :])
    assert (times[start[1:]] > 0).all() and (times[start[1:] + 1] == 0).all()
    ds = cls(data, ctx * 3, actions, ends, rtg, times)
    corrected = cls(data, ctx * 3, actions, ends, rtg, expected)
    assert len(ds) == len(data) - 3 * ctx
    wrong = 0
    first_windows = 0
    affected_episodes = set()
    anchor_set = set()
    bad_set = set()
    for i in range(len(ds)):
        states, acts, returns, stamp = ds[i]
        anchor = int(round(states[0, 0].item() * 255))
        which = int(np.searchsorted(ends, i, side="right"))
        assert anchor == min(i, int(ends[which]) - ctx)
        assert anchor >= start[which] and anchor + ctx <= ends[which]
        assert np.array_equal(acts.numpy().ravel(), actions[anchor : anchor + ctx])
        assert np.array_equal(returns.numpy().ravel(), rtg[anchor : anchor + ctx])
        stamp = int(stamp.item())
        assert stamp == int(times[anchor])
        assert int(corrected[i][-1].item()) == anchor - start[which]
        anchor_set.add(anchor)
        if stamp != anchor - start[which]:
            wrong += 1
            affected_episodes.add(which)
            bad_set.add(anchor)
            if anchor == start[which]:
                first_windows += 1
    assert first_windows == 9 and len(affected_episodes) == 9
    assert wrong == len(ds) - lengths[0]
    result = {
        "episode_lengths": lengths.tolist(),
        "steps": len(data),
        "context_length": ctx,
        "first_timestamp_by_episode": times[start].tolist(),
        "second_timestamp_by_episode": times[start + 1].tolist(),
        "reset_mismatches": int((times[start] != 0).sum()),
        "raw_action_rows_with_different_timestamp": int((times[:-1] != expected).sum()),
        "dataset_indices": len(ds),
        "indices_with_nonlocal_time": wrong,
        "distinct_window_starts": len(anchor_set),
        "distinct_starts_with_nonlocal_time": len(bad_set),
        "mismatches_in_first_episode": 0,
        "mismatches_after_replacing_only_time": 0,
        "all_windows_stay_within_episode": True,
        "all_returns_match_episode_sums": True,
    }
    if game == "breakout":
        order = [2, 1, 0] + list(range(3, 10))
        cls2, data2, a2, b2, r2, t2 = source_methods(files, [rows[j] for j in order])
        reordered = cls2(data2, ctx * 3, a2, b2, r2, t2)
        # The same second episode is preceded by a different first episode.
        old = ds[int(ends[0])]
        new = reordered[int(b2[0])]
        assert torch.equal(old[1], new[1]) and torch.equal(old[2], new[2])
        assert old[-1].item() != new[-1].item()
        result["swap_episode_0_and_2"] = {
            "same_second_episode": True,
            "same_action_and_return_window": True,
            "before": int(old[-1].item()),
            "after": int(new[-1].item()),
            "episode_local_expected": 0,
        }
    return result


def main():
    files, out = prepare()
    torch.set_num_threads(1)
    results = {g: check(g, files) for g in ("breakout", "pong", "qbert", "seaquest")}
    summary = {
        k: sum(r[k] for r in results.values())
        for k in (
            "steps",
            "reset_mismatches",
            "raw_action_rows_with_different_timestamp",
            "dataset_indices",
            "indices_with_nonlocal_time",
            "distinct_window_starts",
            "distinct_starts_with_nonlocal_time",
        )
    }
    report = {
        "paper": "https://proceedings.neurips.cc/paper/2021/file/7f489f642a0ddb10272b5c31057f0663-Paper.pdf",
        "paper_sha256": "075d32eba700062cef24a6f6138432e2584cc1770518092add54e407ce0a5b31",
        "source_revision": "e2d82e68f330c00f763507b3b01d774740bee53f",
        "inputs": SOURCES,
        "scope": "Original create_dataset and StateActionReturnDataset code. Later Minari expert-v0 data via a one-buffer numeric adapter. Row numbers stand in for observation tensors. No DQN replay, RGB inputs, game, policy, or model weights used.",
        "reference": "Zero-based time of the actual first transition of each window within its own episode. Counts of dataset indices include repeated anchors, distinct anchors reported separately. The unused extra array element is excluded.",
        "control": "Independent return-to-go sums, first episode, replacing the timestamp array only, and reordering Breakout episodes. No performance or benchmark score claim.",
        "results": results,
        "summary": summary,
        "all_assertions_passed": True,
        "rights": "Only original code, statistics and provenance. No observations, actions, weights or third-party code included.",
    }
    save(out, report)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
