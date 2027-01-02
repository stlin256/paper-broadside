#!/usr/bin/env python3
"""Re-run the GR00T DROID negative-history-index check at a pinned commit.

Downloads the exact files of NVIDIA/Isaac-GR00T at commit
83485ee431d67abd90f3d7032e917df368bef05f, verifies their SHA-256 hashes,
loads the unmodified extract_step_data and DROID modality config with stubs for
unrelated imports, and calls the real function on a synthetic 266-frame episode.
No model weights, video decoder, or GPU are used.

Requires Python 3 with numpy and pandas.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import tempfile
import types
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

COMMIT = "83485ee431d67abd90f3d7032e917df368bef05f"
BASE = f"https://raw.githubusercontent.com/NVIDIA/Isaac-GR00T/{COMMIT}/"
FILES = {
    "types": (
        "gr00t/data/types.py",
        "329acd11ca7a92c3894bbe44fe3fed2677b9c9f83bee6adcb4aeab8b1e846a1a",
    ),
    "tags": (
        "gr00t/data/embodiment_tags.py",
        "eadc1a395175209cc0d57afa21541cc64be7d848300602209de81fe42713ca47",
    ),
    "configs": (
        "gr00t/configs/data/embodiment_configs.py",
        "4c7626426cfd184034df772bca9f1ab5c2014c139c388f833012ca98ac6f948a",
    ),
    "data_config": (
        "gr00t/configs/data/data_config.py",
        "c0f0cb7f279fb30f527255acbccbc7d36cb9f7c6f4eaa48ed28351e52445b81f",
    ),
    "dataset": (
        "gr00t/data/dataset/sharded_single_step_dataset.py",
        "8d4cfeb4beee92a0d4b4a042b953ebbd1fb5e1e862a38c77f366ce5e37effb80",
    ),
    "fast": (
        "gr00t/data/dataset/fast_sharded_dataset.py",
        "2f7816c441fae4e725a2a4040ad2c1e2d2eae5f740518ed0ccc5e128a2347122",
    ),
    "factory": (
        "gr00t/data/dataset/factory.py",
        "ed3eb777e6b00e11c281e4337d0be4b86c5f525d0a678ed4b5509814c971d741",
    ),
    "droid_readme": (
        "examples/DROID/README.md",
        "e59c44bfb5a77c117abcf9ff83958589b730222b64796e42b0edce65f23fae16",
    ),
    "demo_episodes": (
        "demo_data/droid_sample/meta/episodes.jsonl",
        "768a3d1bb2ea76ae0b8dd9d967c4ce18d0c05c08a2059d55a1b324b5f169f1b6",
    ),
}


def fetch_pinned(root: Path) -> dict[str, bytes]:
    blobs = {}
    for key, (rel, expected_sha) in FILES.items():
        with urllib.request.urlopen(BASE + rel, timeout=60) as response:
            data = response.read()
        actual_sha = hashlib.sha256(data).hexdigest()
        if actual_sha != expected_sha:
            raise SystemExit(f"SHA-256 mismatch for {rel}: {actual_sha} != {expected_sha}")
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        blobs[key] = data
    return blobs


def load_modules(root: Path):
    for pkg in [
        "gr00t",
        "gr00t.data",
        "gr00t.data.dataset",
        "gr00t.configs",
        "gr00t.configs.data",
    ]:
        module = types.ModuleType(pkg)
        module.__path__ = [str(root / pkg.replace(".", "/"))]
        sys.modules[pkg] = module

    def load(name: str, path: Path):
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module

    load("gr00t.data.embodiment_tags", root / "gr00t/data/embodiment_tags.py")
    load("gr00t.data.types", root / "gr00t/data/types.py")

    interfaces = types.ModuleType("gr00t.data.interfaces")
    interfaces.ShardedDataset = object
    sys.modules["gr00t.data.interfaces"] = interfaces

    loader_module = types.ModuleType("gr00t.data.dataset.lerobot_episode_loader")
    loader_module.LeRobotEpisodeLoader = object
    sys.modules["gr00t.data.dataset.lerobot_episode_loader"] = loader_module

    configs = load(
        "gr00t.configs.data.embodiment_configs",
        root / "gr00t/configs/data/embodiment_configs.py",
    )
    dataset = load(
        "gr00t.data.dataset.sharded_single_step_dataset",
        root / "gr00t/data/dataset/sharded_single_step_dataset.py",
    )
    return sys.modules["gr00t.data.embodiment_tags"], configs, dataset


def make_synthetic_episode(length: int = 266) -> pd.DataFrame:
    columns = {
        "video.exterior_image_1_left": [f"ext_{i}" for i in range(length)],
        "video.wrist_image_left": [f"wrist_{i}" for i in range(length)],
        "language.annotation.language.language_instruction": ["put the blue block in the green bowl"]
        * length,
    }
    for key in ("eef_9d", "gripper_position", "joint_position"):
        columns[f"state.{key}"] = [np.array([float(i)], dtype=np.float32) for i in range(length)]
        columns[f"action.{key}"] = [np.array([float(i)], dtype=np.float32) for i in range(length)]
    return pd.DataFrame(columns)


def frame_index(label: str) -> int:
    return int(label.rsplit("_", 1)[-1])


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="gr00t-audit-") as tmp:
        root = Path(tmp)
        blobs = fetch_pinned(root)
        tags, configs, dataset = load_modules(root)

    tag = tags.EmbodimentTag.OXE_DROID_RELATIVE_EEF_RELATIVE_JOINT
    config = configs.MODALITY_CONFIGS[tag.value]
    length = 266
    episode = make_synthetic_episode(length)

    observed = {}
    sample_steps = [0, 5, 14, 15, 226]
    for step in sample_steps:
        out = dataset.extract_step_data(
            episode, step, config, tag, allow_padding=False
        )
        ext = [frame_index(x) for x in out.images["exterior_image_1_left"]]
        wrist = [frame_index(x) for x in out.images["wrist_image_left"]]
        observed[str(step)] = {
            "exterior_frame_indices": ext,
            "wrist_frame_indices": wrist,
            "state_joint": float(out.states["joint_position"][0, 0]),
            "action_shape": list(out.actions["joint_position"].shape),
        }
        if step in (0, 5, 14):
            if ext[0] != step + 251 or wrist[0] != step + 251 or ext[1] != step:
                raise SystemExit(f"Unexpected wrapped indices at step {step}: {ext}")
        if step in (15, 226):
            if ext[0] != step - 15 or wrist[0] != step - 15 or ext[1] != step:
                raise SystemExit(f"Unexpected normal indices at step {step}: {ext}")
        if out.actions["joint_position"].shape != (40, 1):
            raise SystemExit("Unexpected action chunk shape")

    # Full sweep over all 227 scheduled steps for the 266-frame episode.
    action_horizon = max(config["action"].delta_indices) - min(config["action"].delta_indices) + 1
    effective_steps = length - action_horizon + 1
    wrapped_steps = []
    padded_first_history = []
    for step in range(effective_steps):
        out = dataset.extract_step_data(
            episode, step, config, tag, allow_padding=False
        )
        hist = frame_index(out.images["exterior_image_1_left"][0])
        if hist != max(0, step - 15):
            wrapped_steps.append({"step": step, "observed": hist, "expected": max(0, step - 15)})

        padded = dataset.extract_step_data(
            episode, step, config, tag, allow_padding=True
        )
        padded_hist = frame_index(padded.images["exterior_image_1_left"][0])
        if padded_hist != max(0, step - 15):
            raise SystemExit(f"Unexpected allow_padding=True history at step {step}: {padded_hist}")
        if step < 15:
            padded_first_history.append(padded_hist)

    if [x["step"] for x in wrapped_steps] != list(range(15)):
        raise SystemExit(f"Unexpected wrapped steps: {wrapped_steps[:5]}")

    source_texts = {k: v.decode("utf-8") for k, v in blobs.items()}
    lines = {k: text.splitlines() for k, text in source_texts.items()}
    line_checks = {
        "dataset_default_false": "    allow_padding: bool = False," in lines["dataset"][31],
        "dataset_indices_line": "indices_to_load = [step_index + delta_index for delta_index in config.delta_indices]"
        in lines["dataset"][39],
        "dataset_iloc_line": ".iloc[indices_to_load]" in lines["dataset"][44],
        "config_droid_history": "delta_indices=[-15, 0]," in lines["configs"][29],
        "data_config_default_false": "allow_padding: bool = False" in lines["data_config"][93],
        "factory_passes_allow_padding": "allow_padding=self.config.data.allow_padding,"
        in source_texts["factory"],
        "fast_loader_negative_wrap": "rows = np.where(rows < 0, rows + length, rows)"
        in source_texts["fast"],
        "fast_loader_comment": "Matches pandas .iloc, which reads negative rows from the episode end."
        in source_texts["fast"],
        "droid_readme_uses_tag": "OXE_DROID_RELATIVE_EEF_RELATIVE_JOINT" in source_texts["droid_readme"],
    }
    if not all(line_checks.values()):
        raise SystemExit(f"Pinned line assertions failed: {line_checks}")

    demo_lengths = [
        json.loads(line)["length"] for line in source_texts["demo_episodes"].splitlines()
    ]
    if demo_lengths != [167, 266, 411]:
        raise SystemExit(f"Unexpected demo episode lengths: {demo_lengths}")

    # Recompute the fast loader's rows expression for steps 0-14 (same formula in source).
    deltas = np.asarray(config["video"].delta_indices, dtype=np.int64)
    rows = np.arange(15, dtype=np.int64)[:, None] + deltas[None, :]
    fast_rows = np.where(rows < 0, rows + length, rows)
    fast_history = fast_rows[:, 0].tolist()
    if fast_history != list(range(251, 266)):
        raise SystemExit(f"Unexpected fast-loader history rows: {fast_history}")

    out = {
        "commit": COMMIT,
        "files_sha256": {v[0]: hashlib.sha256(blobs[k]).hexdigest() for k, v in FILES.items()},
        "paper_config": {
            "video_delta_indices": config["video"].delta_indices,
            "action_delta_indices_min_max": [
                min(config["action"].delta_indices),
                max(config["action"].delta_indices),
            ],
            "action_horizon": action_horizon,
            "demo_episode_lengths": demo_lengths,
            "sample_episode_length": length,
            "effective_steps": effective_steps,
        },
        "observed_allow_padding_false": observed,
        "full_sweep": {
            "effective_steps": effective_steps,
            "wrong_history_steps_count": len(wrapped_steps),
            "wrong_history_steps": wrapped_steps,
            "first_wrong_step": 0,
            "last_wrong_step": wrapped_steps[-1]["step"],
            "padded_first_history": padded_first_history,
        },
        "fast_loader_history_rows_steps_0_14": fast_history,
        "line_checks": line_checks,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
