#!/usr/bin/env python3
"""Recompute OGBench GCBC future-goal probabilities and run the pinned data path.

Original audit MITNC-1.0. Original derived counts CC BY 4.0. Third-party sources
and arrays are fetched into a local cache only. No training or environment step.
"""

import argparse
import ast
import dataclasses
import hashlib
import json
from pathlib import Path
from typing import Any
import urllib.request

from flax.core.frozen_dict import FrozenDict
import jax
import ml_collections
import numpy as np

SOURCES = {
    "datasets.py": {
        "url": "https://raw.githubusercontent.com/seohongpark/ogbench/6eda27402c69681cfe584cc9f3a3fe2a24ec9163/impls/utils/datasets.py",
        "sha256": "52c373922a87e1ba8ad8b3b96c3474d5e6385e2ea2c7206930f7a8a315816609",
        "bytes": 16774,
    },
    "utils.py": {
        "url": "https://raw.githubusercontent.com/seohongpark/ogbench/6eda27402c69681cfe584cc9f3a3fe2a24ec9163/ogbench/utils.py",
        "sha256": "f503a3a0497f91ce02958abae5770f3e08c9d6a3a740687c828c996fedb24e9b",
        "bytes": 9921,
    },
    "gcbc.py": {
        "url": "https://raw.githubusercontent.com/seohongpark/ogbench/6eda27402c69681cfe584cc9f3a3fe2a24ec9163/impls/agents/gcbc.py",
        "sha256": "a130452c9c76d5718a6c1307525e7d5603334b479683654f7decb6b1280ec15c",
        "bytes": 6373,
    },
    "main.py": {
        "url": "https://raw.githubusercontent.com/seohongpark/ogbench/6eda27402c69681cfe584cc9f3a3fe2a24ec9163/impls/main.py",
        "sha256": "375fad6375047ff59f3baea408ab7197784c1ec1457588a78a631025e434faee",
        "bytes": 6742,
    },
    "env_utils.py": {
        "url": "https://raw.githubusercontent.com/seohongpark/ogbench/6eda27402c69681cfe584cc9f3a3fe2a24ec9163/impls/utils/env_utils.py",
        "sha256": "a92d391a3d95e26717b80ea783f487f0639c956f23ef603bfa8b7bb098f763d7",
        "bytes": 3113,
    },
    "hyperparameters.sh": {
        "url": "https://raw.githubusercontent.com/seohongpark/ogbench/6eda27402c69681cfe584cc9f3a3fe2a24ec9163/impls/hyperparameters.sh",
        "sha256": "633f6e1f5311e42d0bfd6524cda7255120a0835678dcaa1227cfbf3f5cb1d9df",
        "bytes": 112589,
    },
    "README.md": {
        "url": "https://raw.githubusercontent.com/seohongpark/ogbench/6eda27402c69681cfe584cc9f3a3fe2a24ec9163/README.md",
        "sha256": "947a1feb671424cd406c6898c66fcb503f1d728f663f1c5359c6a87c19d4e566",
        "bytes": 24082,
    },
    "datasets-old.py": {
        "url": "https://raw.githubusercontent.com/seohongpark/ogbench/ba4e99bab3200a300974735272a07fc86d2959f0/impls/utils/datasets.py",
        "sha256": "5d18ab2b0ccedbc92d2dcaf3170d92b27d9a2da0bfcafa9a9dc0f1ef929f94cc",
        "bytes": 16710,
    },
    "pointmaze-medium-navigate-v0.npz": {
        "url": "https://rail.eecs.berkeley.edu/datasets/ogbench/pointmaze-medium-navigate-v0.npz",
        "sha256": "00bc93b9006b4a97cda425b112382960eea87f5f00166be4c485dc391356a443",
        "bytes": 20235437,
    },
    "pointmaze-medium-navigate-v0-val.npz": {
        "url": "https://rail.eecs.berkeley.edu/datasets/ogbench/pointmaze-medium-navigate-v0-val.npz",
        "sha256": "6bcfe4728293b3566ade704175bd144f6937ac8b54bfb6bd8038e3ead951a78e",
        "bytes": 2028978,
    },
    "cube-single-play-v0-val.npz": {
        "url": "https://rail.eecs.berkeley.edu/datasets/ogbench/cube-single-play-v0-val.npz",
        "sha256": "96d07401bdebdc3f0ea6d56ed1333863e0962f441483adc2c43b83105046eb00",
        "bytes": 25687020,
    },
}
SEED = 20241231
MAZE = "pointmaze-medium-navigate-v0"
CUBE = "cube-single-play-v0"


def fetch(root, name):
    spec = SOURCES[name]
    path = root / name
    if path.exists():
        raw = path.read_bytes()
    else:
        with urllib.request.urlopen(spec["url"], timeout=300) as response:
            raw = response.read(spec["bytes"] + 1)
    if len(raw) != spec["bytes"] or hashlib.sha256(raw).hexdigest() != spec["sha256"]:
        raise ValueError("Input changed: " + name)
    if not path.exists():
        with path.open("xb") as out:
            out.write(raw)
    return path


def pick(nodes, name):
    matches = [n for n in nodes if getattr(n, "name", None) == name]
    if len(matches) != 1:
        raise ValueError(name)
    return matches[0]


def run_nodes(nodes, namespace, filename):
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(ast.fix_missing_locations(module), filename, "exec"), namespace)


def arguments():
    if not __debug__:
        raise RuntimeError("Run without -O to keep verification enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    opts = parser.parse_args()
    opts.cache.mkdir(parents=True, exist_ok=True)
    paths = {key: fetch(opts.cache, key) for key in SOURCES}
    return opts.out, paths


def load_methods(files):
    def body(file):
        return ast.parse(files[file].read_bytes()).body

    ns = {
        "np": np,
        "dataclasses": dataclasses,
        "Any": Any,
        "FrozenDict": FrozenDict,
        "jax": jax,
        "ml_collections": ml_collections,
    }
    # Execute only inspected definitions from the hash-pinned original files.
    # No simulator, rendering, network construction or image augmentation is needed.
    run_nodes([pick(body("utils.py"), "load_dataset")], ns, "ogbench/utils.py")
    run_nodes([pick(body("gcbc.py"), "get_config")], ns, "impls/agents/gcbc.py")
    module = body("datasets.py")
    run_nodes(
        [pick(module, name) for name in ("get_size", "Dataset", "GCDataset")],
        ns,
        "impls/utils/datasets.py",
    )
    config = ns["get_config"]()
    assert config["dataset_class"] == "GCDataset" and config["frame_stack"] is None
    assert config["p_aug"] == 0.0 and config["batch_size"] == 1024
    assert [
        config["actor_" + k] for k in ("p_curgoal", "p_trajgoal", "p_randomgoal", "geom_sample")
    ] == [0, 1, 0, False]
    # Verify the reproducibility commands and call chain without running training.
    lines = files["hyperparameters.sh"].read_text().splitlines()
    for env, number in [(MAZE, 2), (CUBE, 600)]:
        assert (
            lines[number - 1]
            == f"python main.py --env_name={env} --eval_episodes=50 --agent=agents/gcbc.py"
        )
    assert "actor goals are uniformly sampled" in files["README.md"].read_text()
    assert "compact_dataset=True" in files["env_utils.py"].read_text()
    assert "batch = train_dataset.sample(config['batch_size'])" in files["main.py"].read_text()
    assert "batch['actor_goals']" in files["gcbc.py"].read_text()

    # Check only the rounding subexpression. The old branch mixture differs.
    def round_call(tree):
        sample = pick(pick(tree, "GCDataset").body, "sample_goals")
        hits = [
            n
            for n in ast.walk(sample)
            if isinstance(n, ast.Call) and getattr(n.func, "attr", None) == "round"
        ]
        assert len(hits) == 1
        return ast.dump(hits[0])

    assert round_call(module) == round_call(body("datasets-old.py"))
    return ns, config


def rounded(v):
    return round(float(v), 12)


def exact(states):
    # Each sequence is x[0:1001]. Valid sources are 0..999. The candidate
    # interval for t ends at 999. At t=999 it consists of the current row only.
    n = len(states)
    m = np.arange(999, 0, -1, dtype=np.int64)
    p_uniform = 1 / m
    p_round = np.ones(len(m), dtype=np.float64)
    p_round[:-1] = 0.5 / (m[:-1] - 1)
    assert int((m >= 3).sum()) == 997
    repeated = 0
    self_equal = 0
    next_hits = np.zeros((n, 999), dtype=np.int64)
    final_hits = np.zeros((n, 999), dtype=np.int64)
    distinct_triplets = 0
    for episode, x in enumerate(states):
        # Exact equality of all float32 observation components, no tolerance.
        _, codes = np.unique(x[:1000], axis=0, return_inverse=True)
        codes = codes.reshape(-1)
        repeated += 1000 - len(set(codes))
        distinct_triplets += int(len(set(codes[997:1000])) == 3)
        self_equal += int(np.array_equal(x[999], x[1000]))
        # Count matches to x[t+1] in the whole candidate set, including later visits.
        counts = np.zeros(1000, dtype=np.int64)
        for j in range(999, 0, -1):
            counts[codes[j]] += 1
            next_hits[episode, j - 1] = counts[codes[j]]
        final_hits[episode] = codes[1:] == codes[999]
    u = next_hits / m
    r = np.ones_like(u)
    r[:, :-1] = (next_hits[:, :-1] - 0.5 * (1 + final_hits[:, :-1])) / (m[:-1] - 1)
    assert np.all(r >= 0) and np.all(r <= 1)
    # Integer comparison avoids mistaking floating point noise for a difference.
    changed = (2 * next_hits != m * (1 + final_hits)) & (m >= 3)
    assert np.allclose(r[~changed], u[~changed], rtol=0, atol=1e-15)
    assert distinct_triplets == n
    # Conservative restriction for footnote 8. Keep only source observations
    # that occur exactly once among the full split's valid source rows.
    sources = states[:, :1000, :].reshape(-1, states.shape[2])
    _, which, counts = np.unique(sources, axis=0, return_inverse=True, return_counts=True)
    unique = (counts[which] == 1).reshape(n, 1000)
    rows = unique[:, :999]
    final = (states[:, 999] == states[:, 1000]).all(1)
    extra = int((unique[:, 999] & final).sum())
    restricted = {
        "valid_sources_with_unique_observation": int(unique.sum()),
        "unique_sources_with_changed_probability": int((changed & rows).sum()),
        "paper_probability_of_next_observation": rounded((u[rows].sum() + extra) / unique.sum()),
        "rounded_probability_of_next_observation": rounded((r[rows].sum() + extra) / unique.sum()),
    }
    assert (changed & rows).sum() == unique[:, :997].sum()
    # Only m=1,2 are exempt here. Check the arithmetic against explicit
    # summation of all candidate weights at early, middle and end positions.
    for idx in (0, n // 2, n - 1):
        episode = states[idx]
        for t in (0, 1, 412, 941, 996, 997, 998):
            same = (episode[t + 1 : 1000] == episode[t + 1]).all(1)
            w = np.ones(len(same))
            if len(w) > 1:
                w[[0, -1]] = 0.5
            assert np.isclose(same.mean(), u[idx, t], rtol=0, atol=1e-15)
            assert np.isclose(w[same].sum() / w.sum(), r[idx, t], rtol=0, atol=1e-15)
    # The index t+1 is absent at t=999. Equality of goal and x[t+1] can
    # nevertheless happen if x[999] and x[1000] match, under both schemes.
    return {
        "valid_rows": 1000 * n,
        "episodes": n,
        "unique_source_control": restricted,
        "at_least_three_indices": n * 997,
        "two_indices": n,
        "one_next_index": n,
        "last_action_self_only": n,
        "all_three_observations_distinct_at_t996": distinct_triplets,
        "within_episode_repeated_rows_0_through_999": repeated,
        "sources_with_extra_equal_next_observation_in_candidates": int((next_hits > 1).sum()),
        "last_observation_equals_last_valid_observation": self_equal,
        "sources_where_probability_of_matching_next_observation_changes": int(changed.sum()),
        "probability_picking_index_t_plus_1": {
            "paper": rounded(p_uniform.sum() / 1000),
            "rounded_continuous": rounded(p_round.sum() / 1000),
        },
        "probability_goal_observation_equals_next_observation": {
            "paper": rounded((u.sum() + self_equal) / (1000 * n)),
            "rounded_continuous": rounded((r.sum() + self_equal) / (1000 * n)),
        },
    }


def probe(gc, labels):
    # A single real trajectory and real source row, repeated as a conditional test.
    # Compare the actual sampled actor observations to the candidate vectors.
    candidates = labels[997:1000]
    total = 240000
    np.random.seed(SEED)
    q = gc.sample(total, idxs=np.full(total, 996, dtype=int))["actor_goals"]
    hits = [int(np.all(q == row, axis=1).sum()) for row in candidates]
    assert sum(hits) == total and np.allclose(
        np.array(hits) / total, [0.25, 0.50, 0.25], atol=0.005, rtol=0
    )
    # A separate implementation of inclusive integer-uniform sampling for comparison.
    control = np.random.default_rng(SEED).integers(997, 1000, size=total)
    simple = np.bincount(control - 997, minlength=3)
    assert np.allclose(simple / total, 1 / 3, atol=0.005, rtol=0)
    boundary = {}
    for t in [997, 998, 999]:
        b = gc.sample(20000, idxs=np.full(20000, t, dtype=int))["actor_goals"]
        indexes = list(range(min(t + 1, 999), 1000))
        per = [int((b == labels[i]).all(1).sum()) for i in indexes]
        assert sum(per) == 20000 and all(abs(c / 20000 - 1 / len(per)) < 0.02 for c in per)
        boundary[str(t)] = {"expected_indices": indexes, "observed_counts": per}
    return {
        "source_index": 996,
        "candidate_indices": [997, 998, 999],
        "repetitions": total,
        "original_actor_goal_counts": hits,
        "integer_uniform_control_counts": simple.tolist(),
        "controls": boundary,
    }


def check_split(ns, config, filename, train):
    kwargs = ns["load_dataset"](filename, compact_dataset=True)
    env_data = ns["Dataset"].create(**kwargs)
    # Both wrappers correspond to the calls in env_utils.py and main.py.
    dataset = ns["Dataset"].create(**env_data)
    gc = ns["GCDataset"](dataset, config)
    labels = dataset["observations"]
    episodes = 1000 if train else 100
    assert labels.shape[0] == 1001 * episodes and np.isfinite(labels).all()
    starts = 1001 * np.arange(episodes)
    valid = (starts[:, None] + np.arange(1000)).ravel()
    ends = starts + 999
    assert np.array_equal(dataset.valid_idxs, valid)
    assert np.array_equal(gc.terminal_locs, (ends[:, None] + np.array([0, 1])).ravel())
    assert np.array_equal(
        gc.terminal_locs[np.searchsorted(gc.terminal_locs, valid)], np.repeat(ends, 1000)
    )
    result = exact(labels.reshape(episodes, 1001, -1))
    result["observation_components"] = int(labels.shape[1])
    result["trial"] = probe(gc, labels)
    if train:
        # Rule out mixing across repeated source states (Appendix F, footnote 8).
        frequencies = [int((labels == labels[t]).all(1).sum()) for t in range(996, 1000)]
        assert frequencies == [1] * 4
        result["trial"]["full_file_multiplicities_at_t996_to_999"] = frequencies
        result["trial"]["t996_to_999_first_two_components_rounded"] = (
            labels[996:1000, :2].astype(float).round(6).tolist()
        )

    # One independent pass covering EVERY valid source with original data,
    # original config and an explicit source index. This is not a training loop.
    np.random.seed(SEED + 1)
    batch_size = config["batch_size"]
    hits = 0
    for start in range(0, len(valid), batch_size):
        src = valid[start : start + batch_size]
        b = gc.sample(len(src), idxs=src)
        assert np.array_equal(b["observations"], labels[src])
        assert np.array_equal(b["next_observations"], labels[src + 1])
        hits += int((b["actor_goals"] == b["next_observations"]).all(1).sum())
    result["one_draw_per_valid_row_observed_matches"] = hits
    # Ordinary sampling with no source override. The original code selects both
    # the source row and its goal. No PRNG is replaced or injected.
    np.random.seed(SEED + 2)
    random_hits = 0
    batches = 1024
    for _ in range(batches):
        b = gc.sample(batch_size)
        random_hits += int((b["actor_goals"] == b["next_observations"]).all(1).sum())
    ratio = random_hits / (batch_size * batches)
    expectation = result["probability_goal_observation_equals_next_observation"]
    assert abs(ratio - expectation["rounded_continuous"]) < 0.0005
    assert abs(ratio - expectation["paper"]) > 0.0015
    result["ordinary_sampling"] = {
        "batches": batches,
        "batch_size": batch_size,
        "draws": batches * batch_size,
        "next_observation_matches": random_hits,
        "observed_frequency": rounded(ratio),
    }
    return result


def main():
    out, files = arguments()
    ns, config = load_methods(files)
    splits = {}
    for name in (MAZE, MAZE + "-val", CUBE + "-val"):
        splits[name] = check_split(ns, config, files[name + ".npz"], name == MAZE)
    results = {
        "formal_paper": "https://proceedings.iclr.cc/paper_files/paper/2025/file/ecd92623ac899357312aaa8915853699-Paper-Conference.pdf#page=20",
        "formal_pdf_sha256": "67fc1b22c36bc5b403a87c4caa4431be006289247d0f087f9fc702fdd7127e57",
        "scope": "Appendix F pp.20-21, GCBC Eq. (1). Current data sampler with the published default state-based recipe, no hyperparameter overrides.",
        "source_commit": "6eda27402c69681cfe584cc9f3a3fe2a24ec9163",
        "historical_commit_for_static_comparison": "ba4e99bab3200a300974735272a07fc86d2959f0",
        "round_subexpression_equal_in_initial_commit": True,
        "sources": SOURCES,
        "seeds": {
            "conditional_and_boundary": SEED,
            "one_per_valid": SEED + 1,
            "ordinary_sampling": SEED + 2,
        },
        "definitions": {
            "candidate_indices": "min(t+1,999) through 999, inclusive. Indices in an episode start at 0.",
            "paper": "Uniform probability over m integer indices.",
            "rounded_continuous": "For m>1 the two endpoints get 1/(2*(m-1)) each and each interior index gets 1/(m-1), ignoring float ties. For m=1 the only index gets probability 1.",
            "next_observation": "Exact componentwise equality of actor_goals with next_observations. Includes any equal vector in the candidate set.",
            "units": "Fractions, not percent. Analytic probabilities average over all valid rows including the final self-only row.",
        },
        "configured_actor_sampling": {
            "current": config["actor_p_curgoal"],
            "trajectory": config["actor_p_trajgoal"],
            "random": config["actor_p_randomgoal"],
            "geometric": config["actor_geom_sample"],
        },
        "splits": splits,
        "all_assertions_passed": True,
        "limits": [
            "No environment rollout, model training, paper-score adjustment, or ranking claim.",
            "Conditional probes and ordinary batches are audit draws, not logged training data.",
            "The initial mixture probability used an epsilon. Only the rounding expression is compared across commits.",
        ],
        "rights": "Original measurements CC BY 4.0. No upstream datasets or third-party code bundled.",
    }
    out.write_text(json.dumps(results, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                s: {
                    "rows": v["valid_rows"],
                    "trial": v["trial"]["original_actor_goal_counts"],
                    "ordinary": v["ordinary_sampling"]["next_observation_matches"],
                    "changed": v["sources_where_probability_of_matching_next_observation_changes"],
                }
                for s, v in splits.items()
            }
        )
    )


if __name__ == "__main__":
    main()
