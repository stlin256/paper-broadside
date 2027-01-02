#!/usr/bin/env python3
"""Audit D4RL FrankaKitchen v0 with the released HDF5 files and original reward methods.

MITNC-1.0 for original code. CC BY 4.0 for original aggregate measurements.
Third-party sources and trajectories stay in a private, hash-checked cache.
Python 3.12, numpy 1.26.4, h5py 3.14.0. Does not load a simulator or a pickle.
"""

import argparse
import ast
import collections
import hashlib
import json
from pathlib import Path
import urllib.request

import h5py
import numpy as np

SOURCES = {
    "__init__.py": {
        "url": "https://raw.githubusercontent.com/Farama-Foundation/D4RL/89141a689b0353b0dac3da5cba60da4b1b16254d/d4rl/kitchen/__init__.py",
        "sha256": "6b009beadb28620c440331506a1e425ffae3d0cabd99c7aa2d1b6889f1095bba",
        "bytes": 1520,
    },
    "kitchen_envs.py": {
        "url": "https://raw.githubusercontent.com/Farama-Foundation/D4RL/89141a689b0353b0dac3da5cba60da4b1b16254d/d4rl/kitchen/kitchen_envs.py",
        "sha256": "28e838d6ddf7218e8bed9090e83c4b2cab0b8af4b87e61bec7314e41cdb2b21f",
        "bytes": 3674,
    },
    "generate_kitchen_datasets.py": {
        "url": "https://raw.githubusercontent.com/Farama-Foundation/D4RL/89141a689b0353b0dac3da5cba60da4b1b16254d/scripts/generation/generate_kitchen_datasets.py",
        "sha256": "ccae0b4f1da6f43ecf7f26836cf283e7bfeebfaa4406f13fa151b98cf7537d8c",
        "bytes": 5546,
    },
    "sequence.py": {
        "url": "https://raw.githubusercontent.com/Farama-Foundation/D4RL/89141a689b0353b0dac3da5cba60da4b1b16254d/d4rl/__init__.py",
        "sha256": "e9ecb8876c592bd94af05ba206be960b8bf51652215acb47ee5859ef30ceb01a",
        "bytes": 6898,
    },
    "kitchen_parent.py": {
        "url": "https://raw.githubusercontent.com/Farama-Foundation/D4RL/89141a689b0353b0dac3da5cba60da4b1b16254d/d4rl/kitchen/adept_envs/franka/kitchen_multitask_v0.py",
        "sha256": "c47acb4f6031eb1c7db3943d9153526d515da0c06bf13d0366e8bf55e279c0f9",
        "bytes": 7063,
    },
    "kitchen-complete-v0.hdf5": {
        "url": "https://rail.eecs.berkeley.edu/datasets/offline_rl/kitchen/mini_kitchen_microwave_kettle_light_slider-v0.hdf5",
        "sha256": "cd797c38cd52dfbe3f960cef73935cc724847abd189e47a703a7a2315ed60a81",
        "bytes": 556544,
    },
    "pinned-partial.hdf5": {
        "url": "https://rail.eecs.berkeley.edu/datasets/offline_rl/kitchen/kitchen_microwave_kettle_light_slider-v0.hdf5",
        "sha256": "57bfd9c5fe88a7cf702bbaf8b7cd800d30cd869e7f73416007238d26cd859800",
        "bytes": 19558459,
    },
    "pinned-mixed.hdf5": {
        "url": "https://rail.eecs.berkeley.edu/datasets/offline_rl/kitchen/kitchen_microwave_kettle_bottomburner_light-v0.hdf5",
        "sha256": "a30382a50278fdaea2e2d88e5f2836a95bcf9b581d252617872fd6537302721b",
        "bytes": 19560760,
    },
}
FILES = {
    "complete": "kitchen-complete-v0.hdf5",
    "partial": "pinned-partial.hdf5",
    "mixed": "pinned-mixed.hdf5",
}
SLIDE = "KitchenMicrowaveKettleLightSliderV0"
BURNER = "KitchenMicrowaveKettleBottomBurnerLightV0"
# The guide is a fixed reading of the linked 2021 revision, not a live dependency.
GUIDE = {
    "url": "https://github.com/Farama-Foundation/D4RL/wiki/Tasks/7ac5f44a63a7acb5d57580c3f04b6a75cadef514",
    "raw_Tasks_md_sha256": "2c246d864280e64c3613d3dff6988af2cb6fcbc4158917b864269de92a8f3867",
    "section": "FrankaKitchen, lines 135-147",
    "goal_in_guide": "microwave, kettle, light switch, slide cabinet",
}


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


def original_methods(paths):
    def nodes(filename):
        return ast.parse(paths[filename].read_bytes()).body

    # The registration file is inspected as a syntax tree, without Gym imports.
    registry = {}
    for statement in nodes("__init__.py"):
        if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call):
            if getattr(statement.value.func, "id", None) == "register":
                values = {kw.arg: ast.literal_eval(kw.value) for kw in statement.value.keywords}
                name = values["id"].split("-")[1]
                cls = values["entry_point"].split(":")[1]
                source = values["kwargs"]["dataset_url"].replace("http://", "https://")
                assert source == SOURCES[FILES[name]]["url"]
                registry[name] = cls
    assert registry == {"complete": SLIDE, "partial": SLIDE, "mixed": BURNER}
    ns = {"np": np, "collections": collections}
    # Isolate only the inspected original methods, excluding imports, simulator
    # initialization and the class decorator. The super method also comes from source.
    parent = pick(nodes("kitchen_parent.py"), "KitchenTaskRelaxV1")
    parent.bases = []
    parent.decorator_list = []
    parent.body = [pick(parent.body, "_get_reward_n_score")]
    run_nodes([parent], ns, "kitchen_parent.py")
    block = nodes("kitchen_envs.py")
    constants = [
        n
        for n in block
        if isinstance(n, ast.Assign)
        and n.targets[0].id in {"OBS_ELEMENT_INDICES", "OBS_ELEMENT_GOALS", "BONUS_THRESH"}
    ]
    base = pick(block, "KitchenBase")
    base.bases = base.bases[:1]
    assert base.bases[0].id == "KitchenTaskRelaxV1"
    base.decorator_list = []
    base.body = [pick(base.body, n) for n in ("_get_task_goal", "_get_reward_n_score")]
    run_nodes(constants + [base, pick(block, SLIDE), pick(block, BURNER)], ns, "kitchen_envs.py")
    gen = nodes("generate_kitchen_datasets.py")
    run_nodes(
        [pick(gen, n) for n in ("_relabel_obs_with_goal", "_obs_array_to_obs_dict")],
        ns,
        "generate_kitchen_datasets.py",
    )
    run_nodes([pick(nodes("sequence.py"), "sequence_dataset")], ns, "sequence.py")
    assert ns["BONUS_THRESH"] == 0.3
    assert ns[SLIDE].TASK_ELEMENTS == GUIDE["goal_in_guide"].split(", ")
    assert set(ns[BURNER].TASK_ELEMENTS) ^ set(ns[SLIDE].TASK_ELEMENTS) == {
        "bottom burner",
        "slide cabinet",
    }
    return ns, registry


def slices(end):
    marks = np.flatnonzero(end) + 1
    assert marks[-1] == len(end)
    return [(int(start), int(stop)) for start, stop in zip([0] + marks[:-1].tolist(), marks)]


def rollup(ok, segments):
    ever, joint, final, ordered = [], [], [], []
    for i, (start, end) in enumerate(segments):
        mask = ok[start:end]
        if mask.any(axis=0).all():
            ever.append(i)
            loc = mask.argmax(axis=0)
            if (np.diff(loc) > 0).all():
                ordered.append(i)
        if mask.all(axis=1).any():
            joint.append(i)
        if mask[-1].all():
            final.append(i)
    return {
        "segments": len(segments),
        "all_ever": len(ever),
        "any_simultaneous": len(joint),
        "all_at_last_observation": len(final),
        "strict_first_hit_order": len(ordered),
        "simultaneous_segment_ids_0based": joint,
    }


def replay(ns, cls, obs, recorded, pieces):
    obj = ns[cls]()
    obj.goal = np.zeros(30, dtype=np.float32)
    obj.tasks_to_complete = set(obj.TASK_ELEMENTS)
    obj.REMOVE_TASKS_WHEN_COMPLETE = False
    target = obj._get_task_goal()
    labeled = ns["_relabel_obs_with_goal"](obs.copy(), target)
    convert = ns["_obs_array_to_obs_dict"]
    method = obj._get_reward_n_score

    def reward(row):
        fields, score = method(convert(row))
        assert fields["r_total"] == score
        return score

    # Replay every row under each goal using the original reward path.
    native = np.fromiter((reward(row) for row in labeled), dtype=np.float64, count=len(obs))
    # Separate vectorized check using the threshold on the stored float32 state.
    distances = []
    for task in obj.TASK_ELEMENTS:
        ix = ns["OBS_ELEMENT_INDICES"][task]
        distances.append(np.linalg.norm(obs[:, ix] - target[ix], axis=1))
    ds = np.stack(distances, axis=1)
    mask = ds < ns["BONUS_THRESH"]
    assert np.array_equal(mask.sum(axis=1), native)
    delta = native - recorded
    assert set(np.unique(delta)) <= {-1, 0, 1}
    metrics = {
        "elements": obj.TASK_ELEMENTS,
        "matches_saved_goals_everywhere": bool((obs[:, 30:] == target).all()),
        "matches_vector_count_everywhere": True,
        "different_reward_rows": int(np.count_nonzero(delta)),
        "higher_than_stored": int((delta > 0).sum()),
        "lower_than_stored": int((delta < 0).sum()),
        "minimum_distance_to_cutoff": round(float(np.min(abs(ds - 0.3))), 9),
        "rows_with_reward_four": int((native == 4).sum()),
        **{key: rollup(mask, bounds) for key, bounds in pieces.items()},
    }
    return metrics, mask, native, ds


def inspect(name, path, ns, registry):
    with h5py.File(path, "r") as h:
        d = {k: h[k][:] for k in ("observations", "actions", "terminals", "timeouts", "rewards")}
    obs, act = d["observations"], d["actions"]
    size = 3680 if name == "complete" else 136950
    assert obs.shape == (size, 60) and act.shape == (size, 9)
    assert obs.dtype == act.dtype == np.float32
    assert np.isfinite(obs).all() and np.isfinite(act).all()
    assert d["rewards"].shape == d["terminals"].shape == d["timeouts"].shape == (size,)
    terminal = slices(d["terminals"])
    both = slices(d["terminals"] | d["timeouts"])
    # Use the upstream sequence iterator with the actual arrays. No environment
    # is needed because a dataset and explicit timeouts are supplied.
    emitted = [len(ep["rewards"]) for ep in ns["sequence_dataset"](None, dataset=d)]
    assert emitted == [b - a for a, b in both]
    pieces = {"terminals_only": terminal, "official_sequences": both}
    data = {
        "rows": size,
        "terminal_flags": int(d["terminals"].sum()),
        "timeout_flags": int(d["timeouts"].sum()),
        "official_sequence_lengths_match": True,
        "registered_class": registry[name],
    }
    slide, sm, reassigned, sd = replay(ns, SLIDE, obs, d["rewards"], pieces)
    burner, bm, _, bd = replay(ns, BURNER, obs, d["rewards"], pieces)
    data.update(slide=slide, burner=burner)
    active = slide if name != "mixed" else burner
    assert active["matches_saved_goals_everywhere"] and active["different_reward_rows"] == 0
    assert not (burner if name != "mixed" else slide)["matches_saved_goals_everywhere"]
    for key in pieces:
        for field in (
            "all_ever",
            "any_simultaneous",
            "all_at_last_observation",
            "strict_first_hit_order",
        ):
            assert slide[key][field] == 19 and burner[key][field] == 0
    if name == "mixed":
        assert slide["different_reward_rows"] == 41919 and slide["rows_with_reward_four"] == 255
        i = slide["terminals_only"]["simultaneous_segment_ids_0based"][0]
        a, b = terminal[i]
        data["witness"] = {
            "terminal_segment_0based": i,
            "row_range_0based_half_open": [a, b],
            "first_hits_relative_0based_slide": sm[a:b].argmax(0).tolist(),
            "final_row_0based": b - 1,
            "stored_reward": int(d["rewards"][b - 1]),
            "final_row_slide_reward": int(reassigned[b - 1]),
            "final_row_distances_slide": sd[b - 1].astype(float).round(8).tolist(),
            "final_row_distances_burner": bd[b - 1].astype(float).round(8).tolist(),
            "burner_ever_in_this_segment": bool(bm[a:b, 2].any()),
        }
    # Keep all source arrays private. Match exact native observations and actions
    # only. The goal columns and rewards are deliberately excluded from the key.
    rows = np.hstack([obs[:, :30], act]).astype("<f4", copy=False)
    indexed = {}
    for mode, segments in pieces.items():
        index = {}
        for i, (a, b) in enumerate(segments):
            raw = rows[a:b].tobytes(order="C")
            digest = hashlib.sha256(raw).hexdigest()
            assert digest not in index
            index[digest] = (i, raw, d["rewards"][a:b], reassigned[a:b])
        indexed[mode] = index
    return data, indexed


def overlap(left, right):
    common = sorted(set(left) & set(right))
    changed = rows = 0
    positions = []
    for key in common:
        i, a, ar, sa = left[key]
        j, b, br, sb = right[key]
        assert a == b and np.array_equal(sa, sb)
        changed += int(np.count_nonzero(ar != br))
        rows += len(ar)
        positions.append((i, j))
    return {
        "distinct_left": len(left),
        "distinct_right": len(right),
        "matched_exact_state_action_segments": len(common),
        "matched_rows": rows,
        "same_ordinal_index": sum(i == j for i, j in positions),
        "different_stored_reward_rows_after_pairing": changed,
        "different_slide_rewards_after_pairing": 0,
        "complete_to_other_segment_ids_0based": sorted(positions) if len(left) == 19 else None,
    }


def main():
    out, paths = arguments()
    ns, registry = original_methods(paths)
    runs, indexes = {}, {}
    for name, filename in FILES.items():
        runs[name], indexes[name] = inspect(name, paths[filename], ns, registry)
    pairs = {}
    for mode in ("terminals_only", "official_sequences"):
        result = {}
        for a, b in [("complete", "mixed"), ("complete", "partial"), ("partial", "mixed")]:
            result[a + "_vs_" + b] = overlap(indexes[a][mode], indexes[b][mode])
        assert result["complete_vs_mixed"]["matched_rows"] == 3680
        assert result["complete_vs_partial"]["matched_rows"] == 3680
        pm = result["partial_vs_mixed"]
        assert (
            pm["matched_rows"] == 136950
            and pm["different_stored_reward_rows_after_pairing"] == 41919
        )
        pairs[mode] = result
    report = {
        "paper": "https://arxiv.org/abs/2004.07219v4",
        "guide": GUIDE,
        "d4rl_revision": "89141a689b0353b0dac3da5cba60da4b1b16254d",
        "inputs": SOURCES,
        "units": "Stored observations, not simulator transitions. Zero-based row and segment IDs.",
        "methods": "Original registered goals, parent and child reward methods, generation array adapters and sequence_dataset. Replayed with completed-task removal disabled, checked with a vector count. No simulator step.",
        "datasets": runs,
        "matched_segments": pairs,
        "all_assertions_passed": True,
        "limits": [
            "This is a goal-definition discrepancy in the v0 guide, not evidence against the registered mixed objective.",
            "No training, return reconstruction, leaderboard claim, or inference about later Minari releases.",
        ],
        "rights": "Original code and writing MITNC-1.0. Original derived measurements CC BY 4.0. No upstream files included.",
    }
    out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "mixed": runs["mixed"]["witness"],
                "paired": pairs["official_sequences"]["partial_vs_mixed"],
                "ok": True,
            }
        )
    )


if __name__ == "__main__":
    main()
