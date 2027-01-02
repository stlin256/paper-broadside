#!/usr/bin/env python3
"""Deterministic verification of 3D Diffuser Actor's CALVIN step-budget mismatch.

Modes:
1. Offline stdlib mode (default, no external repo or third-party packages required):
   Verifies the resampling formula (interpolation_length=20 -> 20 poses -> [:, 1:] = 19
   future actions), the nested rollout budget (EP_LEN=60 x min(19, EXECUTE_LEN=20) = 1,140
   env.step() calls vs official CALVIN EP_LEN=360 and CoRL 2024 Sec. 4.2 claim 60 x 6 = 360),
   normal controls, and minimal counterexamples (task solved at step 360, 361, 500, 1140, 1141).

2. Unmodified-code execution mode (--repo-3da <path> --calvin-eval <path>):
   Verifies SHA-256 digests of the pinned upstream files, parses active script/code constants,
   and directly imports & executes the UNMODIFIED rollout() functions from:
     - nickgkan/3d_diffuser_actor@4faf00bdf89a3b3d07e266a59a28f9fbd02c7844
       (online_evaluation_calvin/evaluate_policy.py)
     - mees/calvin@fa03f01f19c65920e18cf37398a9ce859274af76
       (calvin_models/calvin_agent/evaluation/evaluate_policy.py)
   as well as the UNMODIFIED TrajectoryInterpolator class from datasets/utils.py
   using minimal in-memory stubs only for unavailable simulator/ML dependencies.

License: MITNC-1.0 (for this original verification script).
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import sys
import types
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


EXPECTED_SHA256 = {
    "3da/scripts/test_trajectory_calvin.sh": (
        "5fa8f80a0edc5275f3fac4d190a2518b429c63ebfb7fff1ca520adb375ad4a2d"
    ),
    "3da/scripts/train_trajectory_calvin.sh": (
        "df9353b76025c07e76506f160114c6fe5722d565dc3423932e22ed76840a65ca"
    ),
    "3da/scripts/train_trajectory_calvin_nohistory.sh": (
        "8ac1a270d9dfb20d52db6e15ae7ebcc68e4c885a2272e863af0be1d07d6a5bdb"
    ),
    "3da/online_evaluation_calvin/evaluate_policy.py": (
        "d17816708f7d933e76c54db5ea301ad346bbdde42660292039d7104ff20be8cd"
    ),
    "3da/online_evaluation_calvin/evaluate_model.py": (
        "e3ab4bdb1434bc8b09ae46e63515d7971367cb934aacc0f9195b15a6bcde730e"
    ),
    "3da/datasets/utils.py": (
        "2db299ab71bc34074a09fb7ca6f43bd95b28620d92e1714a7e78c04fa66141c5"
    ),
    "3da/datasets/dataset_calvin.py": (
        "7312ee02ef1e1528f5235719d62151f0e64603b75a217b43cd236ab9a633bcac"
    ),
    "3da/main_trajectory.py": (
        "fa6bf90ddfb3416d7a45934015f30469f4654f55c4f255ba6e2fdabcdc22f27c"
    ),
    "calvin/evaluate_policy.py": (
        "b85dfdbfe5dffc79c75ee744a946eeeb04142bbd8a832ba45842a9fb3ad7aacf"
    ),
}

PINNED_REVISIONS = {
    "3d_diffuser_actor": {
        "repo": "https://github.com/nickgkan/3d_diffuser_actor",
        "commit": "4faf00bdf89a3b3d07e266a59a28f9fbd02c7844",
        "first_push_commit": "3c3a2b3277",
    },
    "calvin": {
        "repo": "https://github.com/mees/calvin",
        "commit": "fa03f01f19c65920e18cf37398a9ce859274af76",
    },
    "calvin_env": {
        "repo": "https://github.com/mees/calvin_env",
        "commit": "797142c588c21e76717268b7b430958dbd13bf48",
    },
    "roboflamingo": {
        "repo": "https://github.com/RoboFlamingo/RoboFlamingo",
        "commit": "1475a07d043a62bb07ab11abfc71115bb72e2a16",
    },
    "hulc": {
        "repo": "https://github.com/lukashermann/hulc",
        "commit": "7fdb09f5f1ff831ec8df29cfc61a41db573e9a06",
    },
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def linspace_stdlib(start: float, stop: float, num: int) -> List[float]:
    if num <= 1:
        return [float(start)]
    step = (stop - start) / (num - 1)
    return [start + i * step for i in range(num)]


def linear_interp_1d(xs: List[float], ys: List[float], new_xs: List[float]) -> List[float]:
    out: List[float] = []
    n = len(xs)
    for x in new_xs:
        if x <= xs[0]:
            out.append(ys[0])
            continue
        if x >= xs[-1]:
            out.append(ys[-1])
            continue
        lo = 0
        for j in range(n - 1):
            if xs[j] <= x <= xs[j + 1]:
                lo = j
                break
        t = (x - xs[lo]) / (xs[lo + 1] - xs[lo])
        out.append(ys[lo] + t * (ys[lo + 1] - ys[lo]))
    return out


def simulate_resampling_stdlib(old_num_steps: int, interpolation_length: int) -> Dict[str, int]:
    """Pure-stdlib mirror of TrajectoryInterpolator + main_trajectory.py[:, 1:]."""
    old_steps = linspace_stdlib(0.0, 1.0, old_num_steps)
    new_steps = linspace_stdlib(0.0, 1.0, interpolation_length)
    raw_y = [float(i) for i in range(old_num_steps)]
    resampled_y = linear_interp_1d(old_steps, raw_y, new_steps)
    future_actions = resampled_y[1:]
    return {
        "raw_segment_frames": old_num_steps,
        "interpolation_length": interpolation_length,
        "resampled_poses": len(resampled_y),
        "future_actions_after_slice_1_onward": len(future_actions),
    }


def simulate_rollout_stdlib(
    ep_len: int,
    actions_per_query: int,
    execute_len: int,
    solve_at_step: Optional[int],
    global_step_cap: Optional[int] = None,
) -> Dict[str, Any]:
    """Pure-stdlib mirror of evaluate_policy.py nested rollout loop."""
    env_steps = 0
    queries = 0
    for _step in range(ep_len):
        queries += 1
        inner_len = min(actions_per_query, execute_len)
        for _act_ind in range(inner_len):
            if global_step_cap is not None and env_steps >= global_step_cap:
                return {
                    "success": False,
                    "env_steps_executed": env_steps,
                    "model_queries": queries,
                }
            env_steps += 1
            if solve_at_step is not None and env_steps >= solve_at_step:
                return {
                    "success": True,
                    "env_steps_executed": env_steps,
                    "model_queries": queries,
                }
    return {
        "success": False,
        "env_steps_executed": env_steps,
        "model_queries": queries,
    }


def run_offline_checks() -> Dict[str, Any]:
    """Run deterministic pure-stdlib formula & control/counterexample checks."""
    resampling_cases = [
        simulate_resampling_stdlib(old_len, 20) for old_len in (3, 6, 12)
    ]
    normal_control_interp7 = simulate_resampling_stdlib(6, 7)

    ep_len_3da = 60
    execute_len_3da = 20
    actions_per_query_3da = 20 - 1
    max_steps_3da = ep_len_3da * min(actions_per_query_3da, execute_len_3da)
    max_steps_calvin = 360
    max_steps_paper_claim = 60 * 6
    max_steps_dp3_appendix = 360 * 3

    probe_thresholds: List[Optional[int]] = [None, 360, 361, 500, 1140, 1141]
    probe_matrix = []
    for k in probe_thresholds:
        label = "never_solves" if k is None else f"solves_at_step_{k}"
        calvin_res = simulate_rollout_stdlib(360, 1, 1, k)
        tda_default_res = simulate_rollout_stdlib(60, 19, 20, k)
        tda_control_len7 = simulate_rollout_stdlib(60, 6, 20, k)
        tda_control_cap360 = simulate_rollout_stdlib(60, 19, 20, k, global_step_cap=360)
        probe_matrix.append(
            {
                "case": label,
                "solve_at_step": k,
                "calvin_official_360": calvin_res,
                "3da_default_interp20_1140": tda_default_res,
                "control_interp7_6actions_360": tda_control_len7,
                "control_interp20_global_cap_360": tda_control_cap360,
                "outcome_diverges_official_vs_3da": (
                    calvin_res["success"] != tda_default_res["success"]
                ),
            }
        )

    assert max_steps_3da == 1140
    assert max_steps_paper_claim == 360
    assert max_steps_calvin == 360
    assert probe_matrix[0]["calvin_official_360"]["env_steps_executed"] == 360
    assert probe_matrix[0]["3da_default_interp20_1140"]["env_steps_executed"] == 1140
    assert probe_matrix[0]["control_interp7_6actions_360"]["env_steps_executed"] == 360
    assert probe_matrix[0]["control_interp20_global_cap_360"]["env_steps_executed"] == 360
    assert probe_matrix[1]["outcome_diverges_official_vs_3da"] is False  # k=360
    assert probe_matrix[2]["outcome_diverges_official_vs_3da"] is True   # k=361
    assert probe_matrix[3]["outcome_diverges_official_vs_3da"] is True   # k=500
    assert probe_matrix[4]["outcome_diverges_official_vs_3da"] is True   # k=1140
    assert probe_matrix[5]["outcome_diverges_official_vs_3da"] is False  # k=1141

    return {
        "execution_mode": "offline_stdlib_formula_and_loop_mirror",
        "budget_summary": {
            "calvin_official_max_env_steps": max_steps_calvin,
            "corl2024_sec42_claimed_max_actions": max_steps_paper_claim,
            "corl2024_sec42_claimed_queries": 60,
            "corl2024_sec42_claimed_avg_actions_per_query": 6,
            "code_ep_len": ep_len_3da,
            "code_execute_len": execute_len_3da,
            "code_interpolation_length": 20,
            "code_actions_per_query": actions_per_query_3da,
            "code_max_env_steps": max_steps_3da,
            "ratio_code_over_calvin_official": round(max_steps_3da / max_steps_calvin, 6),
            "ratio_exact_fraction": "19/6",
            "appendix_a51_dp3_max_actions": max_steps_dp3_appendix,
            "note_vs_calvin_max_1200": (
                "60 x min(interpolation_length - 1 = 19, EXECUTE_LEN = 20) = 1,140, "
                "not 60 x 20 = 1,200 (k=1141 fails under unmodified 3DA rollout)."
            ),
        },
        "resampling_cases_interp20": resampling_cases,
        "resampling_normal_control_interp7": normal_control_interp7,
        "probe_matrix": probe_matrix,
    }


class _ProbeEnv:
    """Minimal CALVIN-compatible environment counting exact env.step() calls."""

    def __init__(self) -> None:
        self.step_count = 0
        self.actions_received: List[Any] = []

    def get_obs(self) -> Dict[str, Any]:
        return {
            "rgb_obs": {"rgb_static": "frame_0"},
            "proprio": "proprio_0",
        }

    def get_info(self) -> Dict[str, int]:
        return {"step": self.step_count}

    def step(self, action: Any) -> Tuple[Dict[str, Any], int, bool, Dict[str, int]]:
        self.step_count += 1
        self.actions_received.append(action)
        obs = {"rgb_obs": {"rgb_static": f"frame_{self.step_count}"}}
        # Matches mees/calvin_env play_table_env.py#L243: return obs, 0, False, info
        return obs, 0, False, {"step": self.step_count}


class _ProbeTaskOracle:
    """Resolves the subtask when env step reaches solve_at_step (or never if None)."""

    def __init__(self, solve_at_step: Optional[int]) -> None:
        self.solve_at_step = solve_at_step

    def get_task_info_for_set(
        self, start_info: Dict[str, int], current_info: Dict[str, int], subtasks: set
    ) -> set:
        if self.solve_at_step is not None and current_info["step"] >= self.solve_at_step:
            return set(subtasks)
        return set()


class _MiniTrajectory:
    """Minimal 3D array supporting .shape and [0, act_ind, slice/list] indexing."""

    def __init__(self, traj_len: int, action_dim: int = 7) -> None:
        self.shape = (1, traj_len, action_dim)

    def __getitem__(self, key: Any) -> List[float]:
        batch_idx, act_ind, dim_sel = key
        assert batch_idx == 0
        if isinstance(dim_sel, slice):
            start, stop, step = dim_sel.indices(self.shape[2])
            return [float(act_ind * 10 + d) for d in range(start, stop, step)]
        if isinstance(dim_sel, list):
            return [float(act_ind * 10 + d) for d in dim_sel]
        return [float(act_ind * 10 + int(dim_sel))]


class _Probe3DAModel:
    """Emulates DiffusionModel.step() returning shape [1, interpolation_length - 1, 7]."""

    def __init__(self, interpolation_length: int) -> None:
        self.args = types.SimpleNamespace(
            device="cpu",
            interpolation_length=interpolation_length,
            action_dim=7,
        )
        self.queries = 0

    def reset(self) -> None:
        self.queries = 0

    def encode_instruction(self, text: str, device: str) -> str:
        return f"emb:{text}"

    def step(self, obs: Dict[str, Any], lang_embeddings: Any) -> _MiniTrajectory:
        self.queries += 1
        # Mirrors evaluate_model.py#L149-L154: length = interpolation_length - 1
        return _MiniTrajectory(self.args.interpolation_length - 1, self.args.action_dim)


class _ProbeCalvinModel:
    """Emulates official CALVIN single-step model returning 1 action per model.step()."""

    def __init__(self) -> None:
        self.queries = 0

    def reset(self) -> None:
        self.queries = 0

    def step(self, obs: Dict[str, Any], lang_annotation: str) -> List[float]:
        self.queries += 1
        return [0.0] * 7


@contextlib.contextmanager
def _temporary_stubs(stubs: Dict[str, types.ModuleType]):
    saved: Dict[str, Optional[types.ModuleType]] = {}
    for name, mod in stubs.items():
        saved[name] = sys.modules.get(name)
        sys.modules[name] = mod
    try:
        yield
    finally:
        for name, old in saved.items():
            if old is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old


def _make_torch_stub() -> types.ModuleType:
    torch_mod = types.ModuleType("torch")
    cuda_mod = types.ModuleType("torch.cuda")
    amp_mod = types.ModuleType("torch.cuda.amp")

    @contextlib.contextmanager
    def autocast():
        yield

    class _SimpleTensor:
        def __init__(self, data: Any) -> None:
            self._data = data
            if hasattr(data, "shape"):
                self.shape = tuple(data.shape)
            elif isinstance(data, list) and data and isinstance(data[0], list):
                self.shape = (len(data), len(data[0]))
            else:
                self.shape = (len(data),)

        def numpy(self) -> Any:
            return self._data

        def __len__(self) -> int:
            return self.shape[0]

        def __getitem__(self, item: Any) -> Any:
            return self._data[item]

        def __setitem__(self, key: Any, val: Any) -> None:
            self._data[key] = val

    amp_mod.autocast = autocast
    cuda_mod.amp = amp_mod
    torch_mod.cuda = cuda_mod
    torch_mod.tensor = lambda arr: _SimpleTensor(arr)
    torch_mod.Tensor = _SimpleTensor
    return torch_mod


def _load_module_from_file(module_name: str, file_path: Path) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(module_name, str(file_path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _parse_shell_vars(sh_path: Path) -> Dict[str, str]:
    found: Dict[str, str] = {}
    for line in sh_path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^(dense_interpolation|interpolation_length|num_history|action_dim)=(\S+)", line.strip())
        if m:
            found[m.group(1)] = m.group(2)
    return found


def _parse_top_level_ints(py_path: Path, names: Tuple[str, ...]) -> Dict[str, int]:
    tree = ast.parse(py_path.read_text(encoding="utf-8"))
    found: Dict[str, int] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            key = node.targets[0].id
            if key in names and isinstance(node.value, ast.Constant) and isinstance(node.value.value, int):
                found[key] = node.value.value
    return found


def _verify_unmodified_3da_rollout(repo_3da: Path) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    eval_path = repo_3da / "online_evaluation_calvin" / "evaluate_policy.py"
    torch_mod = _make_torch_stub()

    tap_mod = types.ModuleType("tap")
    tap_mod.Tap = type("Tap", (), {})

    tqdm_mod = types.ModuleType("tqdm")

    class _QuietTqdm:
        def __init__(self, iterable: Any) -> None:
            self._it = iterable

        def __iter__(self):
            return iter(self._it)

        def set_description(self, _desc: str) -> None:
            pass

    tqdm_mod.tqdm = _QuietTqdm

    hydra_mod = types.ModuleType("hydra")
    omegaconf_mod = types.ModuleType("omegaconf")
    omegaconf_mod.OmegaConf = object
    yaml_mod = types.ModuleType("yaml")
    termcolor_mod = types.ModuleType("termcolor")
    termcolor_mod.colored = lambda s, *_a, **_k: s

    utils_pkg = types.ModuleType("utils")
    utils_cu = types.ModuleType("utils.common_utils")
    utils_cu.get_gripper_loc_bounds = lambda *_a, **_k: None

    oec_pkg = types.ModuleType("online_evaluation_calvin")
    oec_em = types.ModuleType("online_evaluation_calvin.evaluate_model")
    oec_em.create_model = lambda *_a, **_k: None
    oec_eu = types.ModuleType("online_evaluation_calvin.evaluate_utils")
    oec_eu.prepare_visual_states = lambda obs, _env: obs
    oec_eu.prepare_proprio_states = lambda obs, _env: obs
    oec_eu.count_success = lambda *_a, **_k: []
    oec_eu.get_env_state_for_initial_condition = lambda *_a, **_k: None
    oec_eu.collect_results = lambda *_a, **_k: ([], [])
    oec_eu.write_results = lambda *_a, **_k: None
    oec_eu.get_log_dir = lambda *_a, **_k: None
    oec_eu.get_env = lambda *_a, **_k: None
    oec_ms = types.ModuleType("online_evaluation_calvin.multistep_sequences")
    oec_ms.get_sequences = lambda *_a, **_k: []

    stubs = {
        "torch": torch_mod,
        "torch.cuda": torch_mod.cuda,
        "torch.cuda.amp": torch_mod.cuda.amp,
        "tap": tap_mod,
        "tqdm": tqdm_mod,
        "hydra": hydra_mod,
        "omegaconf": omegaconf_mod,
        "yaml": yaml_mod,
        "termcolor": termcolor_mod,
        "utils": utils_pkg,
        "utils.common_utils": utils_cu,
        "online_evaluation_calvin": oec_pkg,
        "online_evaluation_calvin.evaluate_model": oec_em,
        "online_evaluation_calvin.evaluate_utils": oec_eu,
        "online_evaluation_calvin.multistep_sequences": oec_ms,
    }

    results = []
    with _temporary_stubs(stubs):
        mod = _load_module_from_file("_upstream_3da_evaluate_policy", eval_path)
        constants = {
            "EP_LEN": mod.EP_LEN,
            "NUM_SEQUENCES": mod.NUM_SEQUENCES,
            "EXECUTE_LEN": mod.EXECUTE_LEN,
        }
        buf = io.StringIO()
        for interp_len, label_prefix in [(20, "default_interp20"), (7, "control_interp7")]:
            for k in (None, 360, 361, 500, 1140, 1141):
                env = _ProbeEnv()
                model = _Probe3DAModel(interpolation_length=interp_len)
                oracle = _ProbeTaskOracle(solve_at_step=k)
                with contextlib.redirect_stdout(buf):
                    success, video = mod.rollout(env, model, oracle, "probe_task", "probe instruction")
                results.append(
                    {
                        "config": label_prefix,
                        "interpolation_length": interp_len,
                        "actions_per_query": interp_len - 1,
                        "solve_at_step": k,
                        "success": bool(success),
                        "env_steps_executed": env.step_count,
                        "model_queries": model.queries,
                        "video_frames_recorded": len(video),
                    }
                )
    return constants, results


def _verify_unmodified_calvin_rollout(calvin_eval: Path) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    torch_mod = _make_torch_stub()
    hydra_mod = types.ModuleType("hydra")
    omegaconf_mod = types.ModuleType("omegaconf")
    omegaconf_mod.OmegaConf = object
    pl_mod = types.ModuleType("pytorch_lightning")
    pl_mod.seed_everything = lambda *_a, **_k: None
    termcolor_mod = types.ModuleType("termcolor")
    termcolor_mod.colored = lambda s, *_a, **_k: s
    tqdm_mod = types.ModuleType("tqdm")
    tqdm_auto = types.ModuleType("tqdm.auto")
    tqdm_auto.tqdm = lambda it, *_a, **_k: it
    tqdm_mod.auto = tqdm_auto

    ca_pkg = types.ModuleType("calvin_agent")
    ca_eval = types.ModuleType("calvin_agent.evaluation")
    ca_ms = types.ModuleType("calvin_agent.evaluation.multistep_sequences")
    ca_ms.get_sequences = lambda *_a, **_k: []
    ca_eu = types.ModuleType("calvin_agent.evaluation.utils")
    for fn_name in (
        "collect_plan",
        "count_success",
        "create_tsne",
        "get_default_model_and_env",
        "get_env_state_for_initial_condition",
        "get_log_dir",
        "join_vis_lang",
        "print_and_save",
    ):
        setattr(ca_eu, fn_name, lambda *_a, **_k: None)
    ca_models = types.ModuleType("calvin_agent.models")
    ca_base = types.ModuleType("calvin_agent.models.calvin_base_model")
    ca_base.CalvinBaseModel = object
    ca_utils = types.ModuleType("calvin_agent.utils")
    ca_u = types.ModuleType("calvin_agent.utils.utils")
    ca_u.get_all_checkpoints = lambda *_a, **_k: []
    ca_u.get_checkpoints_for_epochs = lambda *_a, **_k: []
    ca_u.get_last_checkpoint = lambda *_a, **_k: None

    ce_pkg = types.ModuleType("calvin_env")
    ce_envs = types.ModuleType("calvin_env.envs")
    ce_pte = types.ModuleType("calvin_env.envs.play_table_env")
    ce_pte.get_env = lambda *_a, **_k: None

    stubs = {
        "torch": torch_mod,
        "hydra": hydra_mod,
        "omegaconf": omegaconf_mod,
        "pytorch_lightning": pl_mod,
        "termcolor": termcolor_mod,
        "tqdm": tqdm_mod,
        "tqdm.auto": tqdm_auto,
        "calvin_agent": ca_pkg,
        "calvin_agent.evaluation": ca_eval,
        "calvin_agent.evaluation.multistep_sequences": ca_ms,
        "calvin_agent.evaluation.utils": ca_eu,
        "calvin_agent.models": ca_models,
        "calvin_agent.models.calvin_base_model": ca_base,
        "calvin_agent.utils": ca_utils,
        "calvin_agent.utils.utils": ca_u,
        "calvin_env": ce_pkg,
        "calvin_env.envs": ce_envs,
        "calvin_env.envs.play_table_env": ce_pte,
    }

    results = []
    with _temporary_stubs(stubs):
        mod = _load_module_from_file("_upstream_calvin_evaluate_policy", calvin_eval)
        constants = {
            "EP_LEN": mod.EP_LEN,
            "NUM_SEQUENCES": mod.NUM_SEQUENCES,
        }
        for k in (None, 360, 361, 500, 1140, 1141):
            env = _ProbeEnv()
            model = _ProbeCalvinModel()
            oracle = _ProbeTaskOracle(solve_at_step=k)
            success = mod.rollout(
                env,
                model,
                oracle,
                "probe_task",
                {"probe_task": ["probe instruction"]},
                {},
                False,
            )
            results.append(
                {
                    "solve_at_step": k,
                    "success": bool(success),
                    "env_steps_executed": env.step_count,
                    "model_queries": model.queries,
                }
            )
    return constants, results


def _verify_unmodified_trajectory_interpolator(repo_3da: Path) -> List[Dict[str, Any]]:
    """Directly import and execute unmodified datasets/utils.py TrajectoryInterpolator."""
    import numpy as np  # Available in full environment

    utils_path = repo_3da / "datasets" / "utils.py"
    torch_mod = _make_torch_stub()

    def _interp1d(x: Any, y: Any):
        xs = [float(v) for v in x]
        ys = [float(v) for v in y]
        return lambda new_x: np.array(linear_interp_1d(xs, ys, [float(v) for v in new_x]))

    blosc_mod = types.ModuleType("blosc")
    einops_mod = types.ModuleType("einops")
    einops_mod.rearrange = lambda x, *_a, **_k: x

    tv_mod = types.ModuleType("torchvision")
    tv_t = types.ModuleType("torchvision.transforms")
    tv_tf = types.ModuleType("torchvision.transforms.functional")
    tv_mod.transforms = tv_t
    tv_t.functional = tv_tf

    da_pkg = types.ModuleType("diffuser_actor")
    da_u_pkg = types.ModuleType("diffuser_actor.utils")
    da_u_mod = types.ModuleType("diffuser_actor.utils.utils")
    da_u_mod.normalise_quat = lambda q: q

    stubs: Dict[str, types.ModuleType] = {
        "blosc": blosc_mod,
        "torch": torch_mod,
        "torchvision": tv_mod,
        "torchvision.transforms": tv_t,
        "torchvision.transforms.functional": tv_tf,
        "diffuser_actor": da_pkg,
        "diffuser_actor.utils": da_u_pkg,
        "diffuser_actor.utils.utils": da_u_mod,
        "einops": einops_mod,
    }
    try:
        import scipy.interpolate as _native_scipy_interp  # noqa: F401
    except ImportError:
        scipy_mod = types.ModuleType("scipy")
        scipy_interp = types.ModuleType("scipy.interpolate")
        scipy_interp.interp1d = _interp1d
        scipy_interp.CubicSpline = _interp1d
        scipy_mod.interpolate = scipy_interp
        stubs["scipy"] = scipy_mod
        stubs["scipy.interpolate"] = scipy_interp
    cases = []
    with _temporary_stubs(stubs):
        mod = _load_module_from_file("_upstream_3da_datasets_utils", utils_path)
        interp20 = mod.TrajectoryInterpolator(use=True, interpolation_length=20)
        for raw_len in (3, 6, 12):
            raw_arr = np.zeros((raw_len, 8), dtype=float)
            raw_arr[:, 0] = np.linspace(0.0, 1.0, raw_len)
            raw_arr[:, 3] = 1.0
            out = interp20(torch_mod.tensor(raw_arr))
            sliced = out[1:]  # mirrors main_trajectory.py#L177: sample["trajectory"][:, 1:]
            cases.append(
                {
                    "raw_input_shape": [raw_len, 8],
                    "interpolator_output_shape": list(out.shape),
                    "after_main_trajectory_slice_1_onward_len": int(len(sliced)),
                }
            )
    return cases


def run_unmodified_repo_verification(
    repo_3da: Path, calvin_eval: Path, roboflamingo_eval: Optional[Path] = None
) -> Dict[str, Any]:
    file_map = {
        "3da/scripts/test_trajectory_calvin.sh": repo_3da / "scripts" / "test_trajectory_calvin.sh",
        "3da/scripts/train_trajectory_calvin.sh": repo_3da / "scripts" / "train_trajectory_calvin.sh",
        "3da/scripts/train_trajectory_calvin_nohistory.sh": (
            repo_3da / "scripts" / "train_trajectory_calvin_nohistory.sh"
        ),
        "3da/online_evaluation_calvin/evaluate_policy.py": (
            repo_3da / "online_evaluation_calvin" / "evaluate_policy.py"
        ),
        "3da/online_evaluation_calvin/evaluate_model.py": (
            repo_3da / "online_evaluation_calvin" / "evaluate_model.py"
        ),
        "3da/datasets/utils.py": repo_3da / "datasets" / "utils.py",
        "3da/datasets/dataset_calvin.py": repo_3da / "datasets" / "dataset_calvin.py",
        "3da/main_trajectory.py": repo_3da / "main_trajectory.py",
        "calvin/evaluate_policy.py": calvin_eval,
    }

    digests: Dict[str, Dict[str, Any]] = {}
    for key, path in file_map.items():
        actual = sha256_file(path)
        expected = EXPECTED_SHA256[key]
        assert actual == expected, f"SHA-256 mismatch for {key}: {actual} != {expected}"
        digests[key] = {"sha256": actual, "matches_pinned": True}

    script_vars = {
        "scripts/test_trajectory_calvin.sh": _parse_shell_vars(
            repo_3da / "scripts" / "test_trajectory_calvin.sh"
        ),
        "scripts/train_trajectory_calvin.sh": _parse_shell_vars(
            repo_3da / "scripts" / "train_trajectory_calvin.sh"
        ),
        "scripts/train_trajectory_calvin_nohistory.sh": _parse_shell_vars(
            repo_3da / "scripts" / "train_trajectory_calvin_nohistory.sh"
        ),
    }

    eval_model_src = (repo_3da / "online_evaluation_calvin" / "evaluate_model.py").read_text(
        encoding="utf-8"
    )
    has_interp_minus_1_mask = "[1, self.args.interpolation_length - 1]" in eval_model_src
    assert has_interp_minus_1_mask

    tda_consts, tda_runs = _verify_unmodified_3da_rollout(repo_3da)
    calvin_consts, calvin_runs = _verify_unmodified_calvin_rollout(calvin_eval)
    interp_runs = _verify_unmodified_trajectory_interpolator(repo_3da)

    # Cross-check key assertions on unmodified execution
    assert tda_consts == {"EP_LEN": 60, "NUM_SEQUENCES": 1000, "EXECUTE_LEN": 20}
    assert calvin_consts == {"EP_LEN": 360, "NUM_SEQUENCES": 1000}
    assert tda_runs[0]["env_steps_executed"] == 1140  # default_interp20, never_solves
    assert tda_runs[0]["model_queries"] == 60
    assert tda_runs[6]["env_steps_executed"] == 360   # control_interp7, never_solves
    assert calvin_runs[0]["env_steps_executed"] == 360
    assert all(c["interpolator_output_shape"] == [20, 8] for c in interp_runs)
    assert all(c["after_main_trajectory_slice_1_onward_len"] == 19 for c in interp_runs)

    baseline_checks: Dict[str, Any] = {
        "mees_calvin_constants": calvin_consts,
    }
    if roboflamingo_eval is not None and roboflamingo_eval.exists():
        rf_consts = _parse_top_level_ints(roboflamingo_eval, ("EP_LEN",))
        baseline_checks["roboflamingo_eval_utils"] = {
            "sha256": sha256_file(roboflamingo_eval),
            "constants": rf_consts,
        }

    return {
        "execution_mode": "unmodified_upstream_rollout_and_interpolator_execution",
        "pinned_revisions": PINNED_REVISIONS,
        "verified_sha256": digests,
        "parsed_script_parameters": script_vars,
        "evaluate_model_uses_interpolation_length_minus_1_mask": has_interp_minus_1_mask,
        "unmodified_3da_constants": tda_consts,
        "unmodified_3da_rollout_runs": tda_runs,
        "unmodified_calvin_rollout_runs": calvin_runs,
        "unmodified_trajectory_interpolator_runs": interp_runs,
        "baseline_cross_checks": baseline_checks,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify 3D Diffuser Actor CALVIN max simulator step budget (1,140 vs 360)."
    )
    parser.add_argument(
        "--repo-3da",
        type=Path,
        default=None,
        help="Path to local clone of nickgkan/3d_diffuser_actor at pinned commit 4faf00bd.",
    )
    parser.add_argument(
        "--calvin-eval",
        type=Path,
        default=None,
        help="Path to mees/calvin evaluate_policy.py at pinned commit fa03f01f.",
    )
    parser.add_argument(
        "--roboflamingo-eval",
        type=Path,
        default=None,
        help="Optional path to RoboFlamingo robot_flamingo/eval/eval_utils.py for baseline cross-check.",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        default=None,
        help="Optional output path for deterministic verification JSON report.",
    )
    args = parser.parse_args()

    report: Dict[str, Any] = {
        "schema_version": "1.0",
        "subject": {
            "paper": "3D Diffuser Actor: Policy Diffusion with 3D Scene Representations",
            "venue": "CoRL 2024 (PMLR 270:1949-1974, 2025) / arXiv:2402.10885v3",
            "pinned_repo": "https://github.com/nickgkan/3d_diffuser_actor",
            "pinned_commit": "4faf00bdf89a3b3d07e266a59a28f9fbd02c7844",
        },
        "offline_verification": run_offline_checks(),
    }

    if args.repo_3da is not None and args.calvin_eval is not None:
        report["unmodified_code_verification"] = run_unmodified_repo_verification(
            args.repo_3da, args.calvin_eval, args.roboflamingo_eval
        )

    serialized = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output_json is not None:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(serialized, encoding="utf-8")
    else:
        sys.stdout.write(serialized)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
