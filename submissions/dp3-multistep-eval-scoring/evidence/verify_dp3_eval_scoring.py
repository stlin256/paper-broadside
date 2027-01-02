#!/usr/bin/env python3
"""Deterministic verification of evaluation-scoring defects in 3D Diffusion Policy (DP3).

License: MIT

Targets YanjieZe/3D-Diffusion-Policy @ 47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97:
  - 3D-Diffusion-Policy/diffusion_policy_3d/config/dp3.yaml
  - 3D-Diffusion-Policy/diffusion_policy_3d/config/simple_dp3.yaml
  - 3D-Diffusion-Policy/diffusion_policy_3d/gym_util/multistep_wrapper.py
  - 3D-Diffusion-Policy/diffusion_policy_3d/env_runner/metaworld_runner.py
  - 3D-Diffusion-Policy/diffusion_policy_3d/env_runner/adroit_runner.py
  - 3D-Diffusion-Policy/diffusion_policy_3d/env/adroit/adroit.py
  - 3D-Diffusion-Policy/diffusion_policy_3d/env/adroit/rrl_local/rrl_multicam.py
  - 3D-Diffusion-Policy/diffusion_policy_3d/env/metaworld/metaworld_wrapper.py

Covers both the paper's main setting (Appendix A, p. 14: H=4, N_obs=2, N_act=3),
the initial repo commit (e65e2ae8: n_action_steps=4), the paper's Table XV long-horizon
ablation & current repo default (d0508b9d / 47385d9d: H=16, n_obs_steps=2, n_action_steps=8),
and README-recommended longer action horizons (16, 32).

No MuJoCo, gym, or GPU dependencies are required; the script reproduces the exact
deque/truncation and runner aggregation logic using Python stdlib + NumPy.
"""

from __future__ import annotations

import argparse
from collections import defaultdict, deque
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple
import urllib.request

import numpy as np

UPSTREAM_REPO = "YanjieZe/3D-Diffusion-Policy"
UPSTREAM_COMMIT = "47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97"

EXPECTED_SHA256: Dict[str, str] = {
    "3D-Diffusion-Policy/diffusion_policy_3d/config/dp3.yaml": (
        "e2ce0baf1044d243281a891e438fc37b6717256d2fab13242d35386b0385fb2a"
    ),
    "3D-Diffusion-Policy/diffusion_policy_3d/config/simple_dp3.yaml": (
        "b0b244e9e4c058ef1abb1e4263eb503a807e56f01e8480a39cce1c0bc5d2babd"
    ),
    "3D-Diffusion-Policy/diffusion_policy_3d/gym_util/multistep_wrapper.py": (
        "b3497298b4e8a2e03b9aa35b982f3156d06f9aeb484d7f55f2d02cfc84b62285"
    ),
    "3D-Diffusion-Policy/diffusion_policy_3d/env_runner/adroit_runner.py": (
        "e49f0a2bdd8f9ec7c256474bc55d08aed932a41379396d60c573f89c3825b3b1"
    ),
    "3D-Diffusion-Policy/diffusion_policy_3d/env_runner/metaworld_runner.py": (
        "0e7c49433c3a3dd424cc18c416bc85f7730f8cdf06fb9a244bf4bbd7ca5bd01c"
    ),
    "3D-Diffusion-Policy/diffusion_policy_3d/env/adroit/adroit.py": (
        "c4045e79ba6a6dfed3884b864ec89e7a04202d1caba7b2433e2e4f6ab64d89a0"
    ),
    "3D-Diffusion-Policy/diffusion_policy_3d/env/adroit/rrl_local/rrl_multicam.py": (
        "0f825eefada9b65e85ea192e7f2265597c4167e497c0d72005d4d26744e2a01e"
    ),
    "3D-Diffusion-Policy/diffusion_policy_3d/env/metaworld/metaworld_wrapper.py": (
        "68ab7cf108b0e26259eb56599e62a6c60cb90794cd58d45a32b2938f7eb45db2"
    ),
    "third_party/Metaworld/gen_demonstration_expert.py": (
        "2f65f480de5d38419bb7de843dba46c2c2ef89cf8ed70a1be9f0153401edc2a8"
    ),
    "third_party/VRL3/src/train_adroit.py": (
        "d419f000aec8c24c56252484af3b5cecaeb2300842ff6a04e64f5a3ded3105a0"
    ),
    "third_party/rrl-dependencies/mj_envs/mj_envs/hand_manipulation_suite/door_v0.py": (
        "f7a7a130b6ad8dca212d2c025633fcac328e8b0e6cc82de23c74c2a1e87d92b3"
    ),
    "third_party/rrl-dependencies/mj_envs/mj_envs/hand_manipulation_suite/hammer_v0.py": (
        "7e8c94de28bdf164e56576a5b4b19c92b4be17f004dfc29fceac2522473f83a4"
    ),
    "third_party/rrl-dependencies/mj_envs/mj_envs/hand_manipulation_suite/pen_v0.py": (
        "f28aa236182d610a268422f62105fe18714db41ba3b2095cc939037de085c336"
    ),
}


# Exact mirror of multistep_wrapper.py lines 31-45 and 103-160
def take_last_n(x: Sequence[Any], n: int) -> np.ndarray:
    x_list = list(x)
    n = min(len(x_list), n)
    return np.array(x_list[-n:])


def dict_take_last_n(x: Dict[str, Any], n: int) -> Dict[str, np.ndarray]:
    return {key: take_last_n(value, n) for key, value in x.items()}


class ExactMultiStepWrapper:
    """Verbatim info/done/step semantics of DP3's MultiStepWrapper."""

    def __init__(
        self,
        env: Any,
        n_obs_steps: int,
        n_action_steps: int,
        max_episode_steps: int | None = None,
    ) -> None:
        self.env = env
        self.n_obs_steps = n_obs_steps
        self.n_action_steps = n_action_steps
        self.max_episode_steps = max_episode_steps
        self.reward: List[float] = []
        self.done: List[bool] = []
        self.info: Dict[str, deque] = defaultdict(lambda: deque(maxlen=n_obs_steps + 1))

    def reset(self) -> Any:
        obs = self.env.reset()
        self.reward = []
        self.done = []
        self.info = defaultdict(lambda: deque(maxlen=self.n_obs_steps + 1))
        return obs

    def _add_info(self, info: Dict[str, Any]) -> None:
        for key, value in info.items():
            self.info[key].append(value)

    def step(self, actions: Sequence[Any]) -> Tuple[Any, float, bool, Dict[str, np.ndarray]]:
        for act in actions:
            if len(self.done) > 0 and self.done[-1]:
                break
            obs, reward, done, info = self.env.step(act)
            self.reward.append(reward)
            if (self.max_episode_steps is not None) and (
                len(self.reward) >= self.max_episode_steps
            ):
                done = True
            self.done.append(done)
            self._add_info(info)
        return (
            None,
            float(np.sum(self.reward)),
            bool(np.max(self.done)),
            dict_take_last_n(self.info, self.n_obs_steps),
        )


class MockMetaWorldEnv:
    """Deterministic environment matching MetaWorldEnv (episode_length=200, done only at 200)."""

    def __init__(self, success_seq: Sequence[float], episode_length: int = 200) -> None:
        self.success_seq = list(success_seq)
        self.episode_length = episode_length
        self.cur_step = 0

    def reset(self) -> None:
        self.cur_step = 0
        return None

    def step(self, _act: Any) -> Tuple[None, float, bool, Dict[str, Any]]:
        step_idx = self.cur_step
        succ = float(self.success_seq[step_idx])
        self.cur_step += 1
        done = self.cur_step >= self.episode_length
        return None, 0.0, done, {"success": succ, "step_idx": step_idx}


class MockBasicAdroitEnv:
    """Deterministic environment matching BasicAdroitEnv(num_repeats=2) + mj_envs."""

    def __init__(
        self,
        goal_seq: Sequence[bool],
        early_done_at_mujoco_step: int | None = None,
        num_repeats: int = 2,
    ) -> None:
        self.goal_seq = [bool(x) for x in goal_seq]
        self.horizon = len(self.goal_seq)
        self.early_done_at_mujoco_step = early_done_at_mujoco_step
        self.num_repeats = num_repeats
        self.mujoco_step = 0

    def reset(self) -> None:
        self.mujoco_step = 0
        return None

    def step(self, _act: Any) -> Tuple[None, float, bool, Dict[str, Any]]:
        # Mirrors rrl_multicam.py#L175-L191 verbatim:
        # env_info is overwritten on each repeat; only the last repeat's goal_achieved survives.
        n_goal_achieved = 0
        done = False
        env_info: Dict[str, Any] = {}
        for _ in range(self.num_repeats):
            t = self.mujoco_step
            g = self.goal_seq[t]
            self.mujoco_step += 1
            done = (self.mujoco_step >= self.horizon) or (
                self.early_done_at_mujoco_step is not None
                and t == self.early_done_at_mujoco_step
            )
            env_info = {"goal_achieved": g, "mujoco_step": t}
            if g:
                n_goal_achieved += 1
            if done:
                break
        env_info["n_goal_achieved"] = n_goal_achieved
        return None, 0.0, done, env_info


def run_metaworld_episode(
    success_seq: Sequence[float],
    n_obs_steps: int = 2,
    n_action_steps: int = 8,
    max_steps: int = 1000,
) -> Dict[str, Any]:
    env = ExactMultiStepWrapper(
        MockMetaWorldEnv(success_seq, episode_length=len(success_seq)),
        n_obs_steps=n_obs_steps,
        n_action_steps=n_action_steps,
        max_episode_steps=max_steps,
    )
    env.reset()
    done = False
    is_success = False
    inspected_steps: List[int] = []
    chunks = 0
    while not done:
        _, _, done, info = env.step([0] * n_action_steps)
        chunks += 1
        inspected_steps.extend(int(x) for x in info["step_idx"].tolist())
        # Mirrors metaworld_runner.py#L101
        is_success = bool(is_success or max(info["success"]))
    unique_inspected = sorted(set(inspected_steps))
    total = len(success_seq)
    return {
        "n_obs_steps": n_obs_steps,
        "n_action_steps": n_action_steps,
        "episode_length": total,
        "chunks": chunks,
        "inspected_step_count": len(unique_inspected),
        "dropped_step_count": total - len(unique_inspected),
        "inspected_ratio": len(unique_inspected) / total,
        "dropped_ratio": (total - len(unique_inspected)) / total,
        "dp3_is_success": is_success,
        "ground_truth_any_success": any(x > 0 for x in success_seq),
        "ground_truth_success_steps": int(sum(1 for x in success_seq if x > 0)),
        "first_chunk_inspected_steps": unique_inspected[:6],
    }


def run_adroit_episodes(
    episode_specs: Sequence[Tuple[Sequence[bool], int | None]],
    n_obs_steps: int = 2,
    n_action_steps: int = 8,
    max_steps: int = 300,
    mj_envs_threshold: int = 25,
) -> Dict[str, Any]:
    all_success_rates: List[np.ndarray] = []
    all_goal_achieved: List[int] = []
    per_episode_details: List[Dict[str, Any]] = []

    for goal_seq, early_done_step in episode_specs:
        env = ExactMultiStepWrapper(
            MockBasicAdroitEnv(
                goal_seq=goal_seq,
                early_done_at_mujoco_step=early_done_step,
                num_repeats=2,
            ),
            n_obs_steps=n_obs_steps,
            n_action_steps=n_action_steps,
            max_episode_steps=max_steps,
        )
        env.reset()
        done = False
        num_goal_achieved = 0
        inspected_mujoco_steps_loop: List[int] = []
        info: Dict[str, np.ndarray] = {}
        while not done:
            _, _, done, info = env.step([0] * n_action_steps)
            # Mirrors adroit_runner.py#L104
            num_goal_achieved += int(np.sum(info["goal_achieved"]))
            inspected_mujoco_steps_loop.extend(
                int(x) for x in info["mujoco_step"].tolist()
            )
        # Mirrors adroit_runner.py#L108-L109
        all_success_rates.append(info["goal_achieved"])
        all_goal_achieved.append(num_goal_achieved)

        executed_len = (
            min(len(goal_seq), early_done_step + 1)
            if early_done_step is not None
            else len(goal_seq)
        )
        gt_goal_steps = int(sum(1 for g in goal_seq[:executed_len] if g))
        terminal_steps = [int(x) for x in info["mujoco_step"].tolist()]
        per_episode_details.append(
            {
                "executed_mujoco_steps": executed_len,
                "gt_goal_achieved_steps": gt_goal_steps,
                "mj_envs_success": gt_goal_steps > mj_envs_threshold,
                "dp3_terminal_info_shape": list(info["goal_achieved"].shape),
                "dp3_terminal_info_values": [
                    bool(x) for x in info["goal_achieved"].tolist()
                ],
                "dp3_terminal_mujoco_steps": terminal_steps,
                "dp3_loop_inspected_mujoco_step_count": len(
                    set(inspected_mujoco_steps_loop)
                ),
                "dp3_num_goal_achieved": num_goal_achieved,
            }
        )

    dp3_mean_success: float | None = None
    dp3_error: str | None = None
    try:
        # Mirrors adroit_runner.py#L117,L119
        dp3_mean_success = float(np.mean(all_success_rates))
    except Exception as exc:  # noqa: BLE001
        dp3_error = f"{type(exc).__name__}: {exc}"

    mj_envs_sr = float(
        np.mean([1.0 if d["mj_envs_success"] else 0.0 for d in per_episode_details])
    )
    return {
        "n_episodes": len(episode_specs),
        "n_obs_steps": n_obs_steps,
        "n_action_steps": n_action_steps,
        "mj_envs_threshold": mj_envs_threshold,
        "mj_envs_success_rate": mj_envs_sr,
        "dp3_mean_success_rates": dp3_mean_success,
        "dp3_error": dp3_error,
        "dp3_mean_n_goal_achieved": float(np.mean(all_goal_achieved)),
        "sample_episode": per_episode_details[0],
        "distinct_terminal_shapes": sorted(
            {tuple(d["dp3_terminal_info_shape"]) for d in per_episode_details}
        ),
    }


def verify_upstream_hashes() -> Dict[str, Any]:
    results = {}
    for rel_path, expected in EXPECTED_SHA256.items():
        url = f"https://raw.githubusercontent.com/{UPSTREAM_REPO}/{UPSTREAM_COMMIT}/{rel_path}"
        data = urllib.request.urlopen(url, timeout=30).read()
        actual = hashlib.sha256(data).hexdigest()
        results[rel_path] = {
            "expected": expected,
            "actual": actual,
            "match": actual == expected,
        }
    return results


def build_report(verify_upstream: bool = False) -> Dict[str, Any]:
    # 1. MetaWorld step coverage across paper main (3), initial repo commit (4),
    # Table XV long-horizon & current repo default (8), and README tips (16, 32)
    mw_coverage = {}
    for act_steps in (3, 4, 8, 16, 32):
        res = run_metaworld_episode([0.0] * 200, n_obs_steps=2, n_action_steps=act_steps)
        mw_coverage[f"n_action_steps={act_steps}"] = {
            "episode_length": res["episode_length"],
            "chunks": res["chunks"],
            "inspected_steps": res["inspected_step_count"],
            "dropped_steps": res["dropped_step_count"],
            "inspected_pct": round(res["inspected_ratio"] * 100, 2),
            "dropped_pct": round(res["dropped_ratio"] * 100, 2),
        }

    # 2. MetaWorld false negative scenarios
    # M0 (Paper main N_act=3): Succeeds on step 0 of every 3-step chunk (66/200 steps = 33%), 0 elsewhere
    # Note: chunk 66 is steps 198,199 (only 2 steps, both inspected), so set 1.0 only on 3k < 198
    seq_m0 = [1.0 if (t < 198 and (t % 3) == 0) else 0.0 for t in range(200)]
    m0 = run_metaworld_episode(seq_m0, n_obs_steps=2, n_action_steps=3)
    assert m0["ground_truth_success_steps"] == 66 and m0["dp3_is_success"] is False

    # M1 (Repo default & Table XV N_act=8): Succeeds on steps 0..5 of every 8-step chunk (150/200 = 75%)
    seq_m1 = [1.0 if (t % 8) < 6 else 0.0 for t in range(200)]
    m1 = run_metaworld_episode(seq_m1, n_obs_steps=2, n_action_steps=8)
    assert m1["ground_truth_success_steps"] == 150 and m1["dp3_is_success"] is False

    # M2 (Repo default & Table XV N_act=8): 5 consecutive steps (96..100) inside chunk 12's blind window (96..101)
    seq_m2 = [1.0 if 96 <= t <= 100 else 0.0 for t in range(200)]
    m2 = run_metaworld_episode(seq_m2, n_obs_steps=2, n_action_steps=8)
    assert m2["ground_truth_success_steps"] == 5 and m2["dp3_is_success"] is False

    # 3. Adroit step coverage under both N_act=3 (paper main) and N_act=8 (Table XV & repo default)
    adroit_coverage = {}
    for act_steps in (3, 8):
        ad_door = run_adroit_episodes(
            [([False] * 200, None)], n_action_steps=act_steps, mj_envs_threshold=25
        )
        ad_pen = run_adroit_episodes(
            [([False] * 100, None)], n_action_steps=act_steps, mj_envs_threshold=20
        )
        adroit_coverage[f"n_action_steps={act_steps}"] = {
            "door_hammer_200_mujoco_steps": {
                "terminal_score_inspected_mujoco_steps": ad_door["sample_episode"][
                    "dp3_terminal_mujoco_steps"
                ],
                "terminal_score_inspected_pct": 1.0,
                "loop_num_goal_inspected_mujoco_steps": ad_door["sample_episode"][
                    "dp3_loop_inspected_mujoco_step_count"
                ],
                "loop_num_goal_inspected_pct": round(
                    ad_door["sample_episode"]["dp3_loop_inspected_mujoco_step_count"]
                    / 200
                    * 100,
                    2,
                ),
            },
            "pen_100_mujoco_steps": {
                "terminal_score_inspected_mujoco_steps": ad_pen["sample_episode"][
                    "dp3_terminal_mujoco_steps"
                ],
                "terminal_score_inspected_pct": 2.0,
                "loop_num_goal_inspected_mujoco_steps": ad_pen["sample_episode"][
                    "dp3_loop_inspected_mujoco_step_count"
                ],
                "loop_num_goal_inspected_pct": round(
                    ad_pen["sample_episode"]["dp3_loop_inspected_mujoco_step_count"]
                    / 100
                    * 100,
                    2,
                ),
            },
        }

    # 4. Adroit failure modes (identical for both N_act=3 and N_act=8; verify both!)
    seq_a1 = [False] * 199 + [True]
    a1_n3 = run_adroit_episodes([(seq_a1, None)], n_action_steps=3, mj_envs_threshold=25)
    a1_n8 = run_adroit_episodes([(seq_a1, None)], n_action_steps=8, mj_envs_threshold=25)
    assert a1_n3["dp3_mean_success_rates"] == 0.5 and a1_n8["dp3_mean_success_rates"] == 0.5

    seq_a2 = [False] * 196 + [True] * 4
    a2_n3 = run_adroit_episodes([(seq_a2, None)] * 20, n_action_steps=3, mj_envs_threshold=25)
    a2_n8 = run_adroit_episodes([(seq_a2, None)] * 20, n_action_steps=8, mj_envs_threshold=25)
    assert a2_n3["dp3_mean_success_rates"] == 1.0 and a2_n8["dp3_mean_success_rates"] == 1.0

    seq_a3 = [True] * 196 + [False] * 4
    a3_n3 = run_adroit_episodes([(seq_a3, None)] * 20, n_action_steps=3, mj_envs_threshold=25)
    a3_n8 = run_adroit_episodes([(seq_a3, None)] * 20, n_action_steps=8, mj_envs_threshold=25)
    assert a3_n3["dp3_mean_success_rates"] == 0.0 and a3_n8["dp3_mean_success_rates"] == 0.0

    seq_a3_pen = [True] * 96 + [False] * 4
    a3_pen_n3 = run_adroit_episodes(
        [(seq_a3_pen, None)] * 20, n_action_steps=3, mj_envs_threshold=20
    )
    a3_pen_n8 = run_adroit_episodes(
        [(seq_a3_pen, None)] * 20, n_action_steps=8, mj_envs_threshold=20
    )
    assert (
        a3_pen_n3["dp3_mean_success_rates"] == 0.0
        and a3_pen_n8["dp3_mean_success_rates"] == 0.0
    )

    # A4: Code-level boundary defect when an episode terminates on the 1st AdroitEnv.step()
    a4_specs = [([False] * 100, 1)] + [([False] * 100, None)] * 19
    a4 = run_adroit_episodes(a4_specs, n_action_steps=8, mj_envs_threshold=20)
    assert a4["dp3_error"] is not None and "ValueError" in a4["dp3_error"]

    report: Dict[str, Any] = {
        "upstream_repo": UPSTREAM_REPO,
        "upstream_commit": UPSTREAM_COMMIT,
        "numpy_version": np.__version__,
        "metaworld": {
            "step_coverage": mw_coverage,
            "case_M0_paper_Nact3_66_of_200_steps_blind": m0,
            "case_M1_Nact8_150_of_200_steps_blind": m1,
            "case_M2_Nact8_5_consecutive_steps_in_blind_window": m2,
        },
        "adroit": {
            "step_coverage": adroit_coverage,
            "case_A1_fractional_single_episode_0_5": {"Nact3": a1_n3, "Nact8": a1_n8},
            "case_A2_false_positive_last_4_steps": {"Nact3": a2_n3, "Nact8": a2_n8},
            "case_A3_false_negative_first_196_of_200_steps": {
                "Nact3": a3_n3,
                "Nact8": a3_n8,
            },
            "case_A3b_pen_false_negative_first_96_of_100_steps": {
                "Nact3": a3_pen_n3,
                "Nact8": a3_pen_n8,
            },
            "case_A4_step1_early_done_ragged_crash": a4,
        },
    }
    if verify_upstream:
        report["upstream_sha256_verification"] = verify_upstream_hashes()
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=None, help="Write JSON report to path")
    parser.add_argument(
        "--verify-upstream",
        action="store_true",
        help="Fetch cited upstream files from GitHub at fixed commit and verify SHA-256",
    )
    args = parser.parse_args()
    report = build_report(verify_upstream=args.verify_upstream)
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out is not None:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
