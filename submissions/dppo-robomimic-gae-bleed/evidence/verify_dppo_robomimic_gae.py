#!/usr/bin/env python3
"""Independent pure-Python verification of DPPO's Robomimic GAE cross-episode leakage.

Paper:
  Allen Z. Ren et al., "Diffusion Policy Policy Optimization" (ICLR 2025;
  arXiv:2409.00588v3, 2024-12-09), Appendix B Algorithm 1 & Eq. (A2)/(A4),
  Table A2, Appendix E.6.

Reference repository:
  https://github.com/irom-princeton/dppo @ cc7234ad7ff39a8f32de3af903606723a16f0648
  - env/gym_utils/wrapper/robomimic_lowdim.py:134 (hardcodes done=False)
  - env/gym_utils/wrapper/robomimic_image.py:163 (hardcodes done=False)
  - env/gym_utils/wrapper/multi_step.py:156-192 (sets terminated=False, truncated=True,
    saves info["final_obs"], and immediately resets when reset_within_step=True)
  - agent/finetune/train_ppo_diffusion_agent.py:133-145,243-279 (and identically in the
    other 4 PPO trainers: train_ppo_diffusion_img_agent.py, train_ppo_gaussian_agent.py,
    train_ppo_gaussian_img_agent.py, train_ppo_exact_diffusion_agent.py)

This script uses only the Python 3 standard library. It reproduces the exact GAE
recursion from DPPO's PPO trainers and compares it against:
  1. Episodic GAE (paper Eq. A2/A4; Furniture-Bench wrapper convention), where
     episode boundaries set nonterminal = 0 for both bootstrapping and GAE carry.
  2. Time-limit Bootstrap GAE (Pardo et al., ICML 2018), where truncation bootstraps
     from info["final_obs"] (the current episode's actual final state) while cutting
     the GAE recursion carry across the artificial environment reset.

Run standalone (zero arguments):
  python3 verify_dppo_robomimic_gae.py

Optionally audit a local clone of irom-princeton/dppo:
  python3 verify_dppo_robomimic_gae.py --repo-path /path/to/dppo
"""

from __future__ import annotations

import argparse
import csv
import math
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple


def gae_dppo_code(
    rewards: Sequence[float],
    values: Sequence[float],
    next_value_after_rollout: float,
    terminated: Sequence[int],
    gamma: float,
    gae_lambda: float,
    reward_scale_const: float = 1.0,
) -> Tuple[List[float], List[float]]:
    """Exact transcription of DPPO's GAE loop (train_ppo_diffusion_agent.py:255-279).

    Notice that truncated flags and info['final_obs'] are completely ignored:
      nonterminal = 1.0 - terminated_trajs[t]
      delta = reward_trajs[t] * reward_scale_const + gamma * nextvalues * nonterminal - values_trajs[t]
      advantages_trajs[t] = lastgaelam = delta + gamma * gae_lambda * nonterminal * lastgaelam
      returns_trajs = advantages_trajs + values_trajs
    """
    n_steps = len(rewards)
    advantages = [0.0] * n_steps
    lastgaelam = 0.0
    for t in reversed(range(n_steps)):
        nextvalues = next_value_after_rollout if t == n_steps - 1 else values[t + 1]
        nonterminal = 1.0 - float(terminated[t])
        delta = (
            rewards[t] * reward_scale_const
            + gamma * nextvalues * nonterminal
            - values[t]
        )
        lastgaelam = delta + gamma * gae_lambda * nonterminal * lastgaelam
        advantages[t] = lastgaelam
    returns = [a + v for a, v in zip(advantages, values)]
    return advantages, returns


def gae_episodic(
    rewards: Sequence[float],
    values: Sequence[float],
    next_value_after_rollout: float,
    done: Sequence[int],
    gamma: float,
    gae_lambda: float,
    reward_scale_const: float = 1.0,
) -> Tuple[List[float], List[float]]:
    """Episodic GAE (paper Eq. A2/A4 & Furniture wrapper): cuts both bootstrap and carry at done."""
    return gae_dppo_code(
        rewards=rewards,
        values=values,
        next_value_after_rollout=next_value_after_rollout,
        terminated=done,
        gamma=gamma,
        gae_lambda=gae_lambda,
        reward_scale_const=reward_scale_const,
    )


def gae_timelimit_bootstrap(
    rewards: Sequence[float],
    values: Sequence[float],
    next_value_after_rollout: float,
    terminated: Sequence[int],
    truncated: Sequence[int],
    final_obs_values: Dict[int, float],
    gamma: float,
    gae_lambda: float,
    reward_scale_const: float = 1.0,
) -> Tuple[List[float], List[float]]:
    """Infinite-horizon time-limit bootstrap GAE (Pardo et al., ICML 2018).

    At a truncation step (truncated[t] == 1 and terminated[t] == 0):
      - TD residual bootstraps from V(info['final_obs']) of the ending episode
        (NOT from V(s_0^{next}) of the newly reset episode).
      - GAE recursion carry is cut (nonterminal_gae = 1 - done[t] = 0) so advantages
        from the next independent episode cannot propagate backward across the reset.
    """
    n_steps = len(rewards)
    advantages = [0.0] * n_steps
    lastgaelam = 0.0
    for t in reversed(range(n_steps)):
        is_term = int(terminated[t])
        is_trunc = int(truncated[t])
        is_done = 1 if (is_term or is_trunc) else 0
        if is_trunc and not is_term:
            if t not in final_obs_values:
                raise KeyError(f"Missing final_obs value for truncated step t={t}")
            nextvalues = final_obs_values[t]
        elif t == n_steps - 1:
            nextvalues = next_value_after_rollout
        else:
            nextvalues = values[t + 1]
        nonterminal_boot = 1.0 - float(is_term)
        nonterminal_gae = 1.0 - float(is_done)
        delta = (
            rewards[t] * reward_scale_const
            + gamma * nextvalues * nonterminal_boot
            - values[t]
        )
        lastgaelam = delta + gamma * gae_lambda * nonterminal_gae * lastgaelam
        advantages[t] = lastgaelam
    returns = [a + v for a, v in zip(advantages, values)]
    return advantages, returns


def standardize_advantages(advantages: Sequence[float], eps: float = 1e-8) -> List[float]:
    """Batch advantage standardization matching PPODiffusion.loss (diffusion_ppo.py:127)."""
    n = len(advantages)
    mean = sum(advantages) / n
    # PyTorch torch.Tensor.std() defaults to unbiased=True (ddof=1)
    var = sum((a - mean) ** 2 for a in advantages) / (n - 1) if n > 1 else 0.0
    std = math.sqrt(var)
    return [(a - mean) / (std + eps) for a in advantages]


def run_experiments(csv_path: Optional[Path] = None) -> List[Dict[str, object]]:
    gamma = 0.999
    gae_lambda = 0.95
    gl = gamma * gae_lambda  # 0.94905
    rows: List[Dict[str, object]] = []

    print("=" * 78)
    print("DPPO (ICLR 2025, arXiv:2409.00588v3) Robomimic GAE Verification")
    print("Method: Static code tracing + pure-Python independent recomputation")
    print("=" * 78)

    # ------------------------------------------------------------------
    # Experiment 1: Minimal hand-verifiable counterexample (V == 0)
    # ------------------------------------------------------------------
    rewards_1 = [0.0, 0.0, 0.0, 1.0]
    values_1 = [0.0, 0.0, 0.0, 0.0]
    terminated_1 = [0, 0, 0, 0]
    truncated_1 = [0, 1, 0, 1]
    done_1 = [0, 1, 0, 1]
    final_v_1 = {1: 0.0, 3: 0.0}

    a_dppo_1, r_dppo_1 = gae_dppo_code(
        rewards_1, values_1, 0.0, terminated_1, gamma, gae_lambda
    )
    a_epi_1, r_epi_1 = gae_episodic(
        rewards_1, values_1, 0.0, done_1, gamma, gae_lambda
    )
    a_tl_1, r_tl_1 = gae_timelimit_bootstrap(
        rewards_1, values_1, 0.0, terminated_1, truncated_1, final_v_1, gamma, gae_lambda
    )

    assert abs(a_epi_1[0]) < 1e-12 and abs(a_epi_1[1]) < 1e-12
    assert abs(a_tl_1[0]) < 1e-12 and abs(a_tl_1[1]) < 1e-12
    assert abs(a_dppo_1[3] - 1.0) < 1e-12
    assert abs(a_dppo_1[2] - gl) < 1e-12
    assert abs(a_dppo_1[1] - gl**2) < 1e-12
    assert abs(a_dppo_1[0] - gl**3) < 1e-12

    print("\n[Experiment 1] Minimal hand-verifiable counterexample (2 eps x 2 steps, V=0)")
    print(f"  gamma={gamma}, gae_lambda={gae_lambda}, gamma*lambda={gl:.5f}")
    print("  Ep1 (FAILED): t=0,1 r=[0, 0]; Ep2 (SUCCEEDED): t=2,3 r=[0, 1]")
    print("  t | ep  | r   | A_episodic | A_timelimit | A_DPPO_code | R_DPPO_code | err_vs_epi")
    for t in range(4):
        ep = 1 if t < 2 else 2
        print(
            f"  {t} | Ep{ep} | {rewards_1[t]:.1f} | {a_epi_1[t]:10.6f} | {a_tl_1[t]:11.6f} | "
            f"{a_dppo_1[t]:11.6f} | {r_dppo_1[t]:11.6f} | {a_dppo_1[t] - a_epi_1[t]:+10.6f}"
        )
        rows.append(
            {
                "experiment": "exp1_minimal_zero_v",
                "step": t,
                "episode": ep,
                "reward": rewards_1[t],
                "value": values_1[t],
                "a_episodic": round(a_epi_1[t], 6),
                "a_timelimit": round(a_tl_1[t], 6),
                "a_dppo_code": round(a_dppo_1[t], 6),
                "r_episodic": round(r_epi_1[t], 6),
                "r_timelimit": round(r_tl_1[t], 6),
                "r_dppo_code": round(r_dppo_1[t], 6),
                "a_diff_dppo_minus_epi": round(a_dppo_1[t] - a_epi_1[t], 6),
                "a_diff_dppo_minus_tl": round(a_dppo_1[t] - a_tl_1[t], 6),
            }
        )

    # ------------------------------------------------------------------
    # Experiment 2: Non-zero critic separating bootstrap vs carry leak
    # ------------------------------------------------------------------
    # Ep1 fails: V(s0_ep1)=5, V(s1_ep1)=0, V(final_obs_ep1)=0
    # Ep2 resets to V(s0_ep2)=5, V(s1_ep2)=5, V(final_obs_ep2)=0, next reset V(s0_ep3)=5
    rewards_2 = [0.0, 0.0, 0.0, 1.0]
    values_2 = [5.0, 0.0, 5.0, 5.0]
    next_v_after_2 = 5.0  # auto-reset to Episode 3 initial state s0_ep3
    final_v_2 = {1: 0.0, 3: 0.0}

    a_dppo_2, r_dppo_2 = gae_dppo_code(
        rewards_2, values_2, next_v_after_2, terminated_1, gamma, gae_lambda
    )
    a_epi_2, r_epi_2 = gae_episodic(
        rewards_2, values_2, next_v_after_2, done_1, gamma, gae_lambda
    )
    a_tl_2, r_tl_2 = gae_timelimit_bootstrap(
        rewards_2, values_2, next_v_after_2, terminated_1, truncated_1, final_v_2, gamma, gae_lambda
    )
    boot_err_t1 = gamma * values_2[2] - gamma * final_v_2[1]
    carry_err_t1 = gl * a_dppo_2[2]
    assert abs((a_dppo_2[1] - a_tl_2[1]) - (boot_err_t1 + carry_err_t1)) < 1e-12
    assert abs(a_epi_2[1] - 0.0) < 1e-12 and abs(a_tl_2[1] - 0.0) < 1e-12
    assert abs(a_dppo_2[3] - (1.0 + gamma * next_v_after_2 - 5.0)) < 1e-12

    print("\n[Experiment 2] Non-zero critic (V(s0_reset)=5.0, V(final_obs)=0.0)")
    print(f"  At failed Ep1 end (t=1): A_epi={a_epi_2[1]:.6f}, A_timelimit={a_tl_2[1]:.6f}, A_DPPO={a_dppo_2[1]:.6f}")
    print(f"    -> Wrong-state bootstrap error (gamma*V(s0_ep2) - gamma*V(final_obs_ep1)) = {boot_err_t1:+.6f}")
    print(f"    -> Cross-episode GAE carry leak (gamma*lambda*A_DPPO[t=2])                = {carry_err_t1:+.6f}")
    print(f"  At rollout end (t=3):    A_epi={a_epi_2[3]:.6f}, A_timelimit={a_tl_2[3]:.6f}, A_DPPO={a_dppo_2[3]:.6f}")
    print("    -> Even at the last rollout step, obs_venv was auto-reset to s0_ep3 (V=5.0)!")
    for t in range(4):
        ep = 1 if t < 2 else 2
        rows.append(
            {
                "experiment": "exp2_nonzero_v_decomp",
                "step": t,
                "episode": ep,
                "reward": rewards_2[t],
                "value": values_2[t],
                "a_episodic": round(a_epi_2[t], 6),
                "a_timelimit": round(a_tl_2[t], 6),
                "a_dppo_code": round(a_dppo_2[t], 6),
                "r_episodic": round(r_epi_2[t], 6),
                "r_timelimit": round(r_tl_2[t], 6),
                "r_dppo_code": round(r_dppo_2[t], 6),
                "a_diff_dppo_minus_epi": round(a_dppo_2[t] - a_epi_2[t], 6),
                "a_diff_dppo_minus_tl": round(a_dppo_2[t] - a_tl_2[t], 6),
            }
        )

    # ------------------------------------------------------------------
    # Experiment 3: Normal controls (Furniture terminated=truncated; D3IL 1-ep no reset)
    # ------------------------------------------------------------------
    # Control 3A: Furniture-Bench returns (truncated, truncated), so terminated == done
    a_ctrl_furn, r_ctrl_furn = gae_dppo_code(
        rewards_2, values_2, next_v_after_2, done_1, gamma, gae_lambda
    )
    max_diff_furn = max(abs(x - y) for x, y in zip(a_ctrl_furn, a_epi_2))
    assert max_diff_furn == 0.0

    # Control 3B: D3IL single episode (n_steps=25, reset_within_step=False, gamma=0.99)
    n_d3il = 25
    rew_d3il = [0.0] * (n_d3il - 1) + [2.0]
    val_d3il = [0.5] * n_d3il
    v_final_d3il = 0.25  # true final state, NOT auto-reset
    term_d3il = [0] * n_d3il
    trunc_d3il = [0] * (n_d3il - 1) + [1]
    a_ctrl_d3il, _ = gae_dppo_code(rew_d3il, val_d3il, v_final_d3il, term_d3il, 0.99, 0.95)
    a_tl_d3il, _ = gae_timelimit_bootstrap(
        rew_d3il, val_d3il, v_final_d3il, term_d3il, trunc_d3il, {n_d3il - 1: v_final_d3il}, 0.99, 0.95
    )
    max_diff_d3il = max(abs(x - y) for x, y in zip(a_ctrl_d3il, a_tl_d3il))
    assert max_diff_d3il == 0.0

    print("\n[Experiment 3] Normal controls")
    print(f"  Control 3A (Furniture-Bench, terminated=truncated): max|A_DPPO - A_epi|       = {max_diff_furn:.6e}")
    print(f"  Control 3B (D3IL 1-ep, reset_within_step=False):    max|A_DPPO - A_timelimit| = {max_diff_d3il:.6e}")

    # ------------------------------------------------------------------
    # Experiment 4: Robomimic Can/Lift 4-episode rollout (n_steps=300, 4x75)
    # ------------------------------------------------------------------
    # Config: cfg/robomimic/finetune/can/ft_ppo_diffusion_mlp.yaml
    # max_episode_steps=300, act_steps=4 => 75 macro-steps/ep, n_steps=300 => 4 episodes
    ep_len = 75
    n_eps = 4
    n_steps = ep_len * n_eps  # 300
    # Alternating Fail / Succeed / Fail / Succeed; success starts at macro-step 25 (r=4/macro-step)
    rewards_4: List[float] = []
    terminated_4: List[int] = [0] * n_steps
    truncated_4: List[int] = [0] * n_steps
    done_4: List[int] = [0] * n_steps
    for ep in range(n_eps):
        for s in range(ep_len):
            is_succ_ep = ep in (1, 3)
            r = 4.0 if (is_succ_ep and s >= 25) else 0.0
            rewards_4.append(r)
        boundary = (ep + 1) * ep_len - 1
        truncated_4[boundary] = 1
        done_4[boundary] = 1

    # Case 4A: Constant critic V == 0 (initial critic)
    values_4a = [0.0] * n_steps
    final_v_4a = {(ep + 1) * ep_len - 1: 0.0 for ep in range(n_eps)}
    a_dppo_4a, r_dppo_4a = gae_dppo_code(
        rewards_4, values_4a, 0.0, terminated_4, gamma, gae_lambda
    )
    a_epi_4a, r_epi_4a = gae_episodic(
        rewards_4, values_4a, 0.0, done_4, gamma, gae_lambda
    )
    a_tl_4a, r_tl_4a = gae_timelimit_bootstrap(
        rewards_4, values_4a, 0.0, terminated_4, truncated_4, final_v_4a, gamma, gae_lambda
    )
    std_dppo_4a = standardize_advantages(a_dppo_4a)
    std_epi_4a = standardize_advantages(a_epi_4a)

    failed_indices = list(range(0, 75)) + list(range(150, 225))
    flips_4a = [t for t in failed_indices if std_epi_4a[t] < 0.0 and std_dppo_4a[t] > 0.0]

    # Case 4B: Realistic learned critic (V(s0)=100 at reset, V(fail_end)=0, V(succ)=exact remaining)
    # Precompute exact episodic discounted return of a successful episode (length 75)
    succ_ep_returns = [0.0] * ep_len
    acc = 0.0
    for s in reversed(range(ep_len)):
        r = 4.0 if s >= 25 else 0.0
        acc = r + gamma * acc
        succ_ep_returns[s] = acc
    v_init = 0.5 * succ_ep_returns[0]  # 50% success rate expected initial value (~95.1)
    values_4b: List[float] = []
    final_v_4b: Dict[int, float] = {}
    for ep in range(n_eps):
        is_succ_ep = ep in (1, 3)
        for s in range(ep_len):
            if is_succ_ep:
                # Smoothly transitions from v_init at s=0 to exact return after s>=25
                frac = min(1.0, s / 25.0)
                v = (1.0 - frac) * v_init + frac * succ_ep_returns[s]
            else:
                # Failed trajectory value decays from v_init at s=0 down to 0 at end
                v = v_init * max(0.0, 1.0 - s / (ep_len - 1))
            values_4b.append(v)
        final_v_4b[(ep + 1) * ep_len - 1] = 0.0
    next_v_after_4b = v_init  # Episode 5 auto-reset initial state

    a_dppo_4b, r_dppo_4b = gae_dppo_code(
        rewards_4, values_4b, next_v_after_4b, terminated_4, gamma, gae_lambda
    )
    a_epi_4b, r_epi_4b = gae_episodic(
        rewards_4, values_4b, next_v_after_4b, done_4, gamma, gae_lambda
    )
    a_tl_4b, r_tl_4b = gae_timelimit_bootstrap(
        rewards_4, values_4b, next_v_after_4b, terminated_4, truncated_4, final_v_4b, gamma, gae_lambda
    )
    std_dppo_4b = standardize_advantages(a_dppo_4b)
    std_epi_4b = standardize_advantages(a_epi_4b)
    flips_4b = [t for t in failed_indices if std_epi_4b[t] < 0.0 and std_dppo_4b[t] > 0.0]

    print("\n[Experiment 4] Robomimic Can/Lift 4-episode rollout (n_steps=300, 4x75, gamma=0.999, lam=0.95)")
    print("  Pattern: Ep1=Fail(0), Ep2=Succeed(r=4 for s=25..74), Ep3=Fail(0), Ep4=Succeed")
    print(f"  4A (V=0 initial critic):")
    for t_probe, label in [(74, "Ep1 end (failed)"), (54, "Ep1 end-20 (failed)"), (0, "Ep1 start (failed)"), (75, "Ep2 start (succ)")]:
        print(
            f"    t={t_probe:3d} ({label:20s}): A_epi={a_epi_4a[t_probe]:8.4f}, "
            f"A_DPPO={a_dppo_4a[t_probe]:8.4f}, R_DPPO={r_dppo_4a[t_probe]:8.4f}, "
            f"std_epi={std_epi_4a[t_probe]:+7.4f}, std_DPPO={std_dppo_4a[t_probe]:+7.4f}"
        )
        rows.append(
            {
                "experiment": "exp4a_can_4ep_zero_v",
                "step": t_probe,
                "episode": t_probe // ep_len + 1,
                "reward": rewards_4[t_probe],
                "value": values_4a[t_probe],
                "a_episodic": round(a_epi_4a[t_probe], 6),
                "a_timelimit": round(a_tl_4a[t_probe], 6),
                "a_dppo_code": round(a_dppo_4a[t_probe], 6),
                "r_episodic": round(r_epi_4a[t_probe], 6),
                "r_timelimit": round(r_tl_4a[t_probe], 6),
                "r_dppo_code": round(r_dppo_4a[t_probe], 6),
                "a_diff_dppo_minus_epi": round(a_dppo_4a[t_probe] - a_epi_4a[t_probe], 6),
                "a_diff_dppo_minus_tl": round(a_dppo_4a[t_probe] - a_tl_4a[t_probe], 6),
            }
        )
    print(f"    Failed steps flipping standardized advantage (- -> +): {len(flips_4a)}/{len(failed_indices)} ({100.0 * len(flips_4a) / len(failed_indices):.1f}%)")

    print(f"  4B (Learned critic, V(s0_reset)={v_init:.2f}, V(final_obs)=0.00):")
    for t_probe, label in [(74, "Ep1 end (failed)"), (54, "Ep1 end-20 (failed)"), (149, "Ep2 end (succ)"), (299, "Ep4 end (rollout end)")]:
        print(
            f"    t={t_probe:3d} ({label:21s}): A_epi={a_epi_4b[t_probe]:+9.4f}, "
            f"A_tl={a_tl_4b[t_probe]:+9.4f}, A_DPPO={a_dppo_4b[t_probe]:+9.4f}, "
            f"R_epi={r_epi_4b[t_probe]:8.4f}, R_DPPO={r_dppo_4b[t_probe]:8.4f}"
        )
        rows.append(
            {
                "experiment": "exp4b_can_4ep_learned_v",
                "step": t_probe,
                "episode": t_probe // ep_len + 1,
                "reward": rewards_4[t_probe],
                "value": round(values_4b[t_probe], 6),
                "a_episodic": round(a_epi_4b[t_probe], 6),
                "a_timelimit": round(a_tl_4b[t_probe], 6),
                "a_dppo_code": round(a_dppo_4b[t_probe], 6),
                "r_episodic": round(r_epi_4b[t_probe], 6),
                "r_timelimit": round(r_tl_4b[t_probe], 6),
                "r_dppo_code": round(r_dppo_4b[t_probe], 6),
                "a_diff_dppo_minus_epi": round(a_dppo_4b[t_probe] - a_epi_4b[t_probe], 6),
                "a_diff_dppo_minus_tl": round(a_dppo_4b[t_probe] - a_tl_4b[t_probe], 6),
            }
        )
    print(f"    Failed steps flipping standardized advantage (- -> +): {len(flips_4b)}/{len(failed_indices)} ({100.0 * len(flips_4b) / len(failed_indices):.1f}%)")

    # ------------------------------------------------------------------
    # Experiment 5: Sensitivity sweep over gae_lambda (including lambda=0)
    # ------------------------------------------------------------------
    print("\n[Experiment 5] Sensitivity over gae_lambda (Exp 2 non-zero critic, failed Ep1 end t=1)")
    for lam in (0.0, 0.5, 0.9, 0.95, 1.0):
        ad, rd = gae_dppo_code(rewards_2, values_2, next_v_after_2, terminated_1, gamma, lam)
        ae, re_ = gae_episodic(rewards_2, values_2, next_v_after_2, done_1, gamma, lam)
        at, rt = gae_timelimit_bootstrap(
            rewards_2, values_2, next_v_after_2, terminated_1, truncated_1, final_v_2, gamma, lam
        )
        print(
            f"  lambda={lam:.2f} | A_epi={ae[1]:+8.4f} | A_tl={at[1]:+8.4f} | "
            f"A_DPPO={ad[1]:+8.4f} | R_DPPO={rd[1]:+8.4f} | diff_vs_tl={ad[1]-at[1]:+8.4f}"
        )
        # Even at lambda=0, wrong-state bootstrap error gamma*V(s0_ep2) = +4.995 remains!
        if lam == 0.0:
            assert abs((ad[1] - at[1]) - gamma * 5.0) < 1e-12

    if csv_path is not None:
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        fieldnames = list(rows[0].keys())
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nWrote summary table ({len(rows)} rows) to {csv_path.name}")

    return rows


def audit_repo(repo_path: Path) -> None:
    """Static AST/text audit of irom-princeton/dppo wrappers, trainers, and all PPO YAML configs."""
    print("\n" + "=" * 78)
    print("Static Repository Audit (irom-princeton/dppo)")
    print("=" * 78)

    # 1. Verify Robomimic wrappers hardcode done=False
    for rel in (
        "env/gym_utils/wrapper/robomimic_lowdim.py",
        "env/gym_utils/wrapper/robomimic_image.py",
    ):
        txt = (repo_path / rel).read_text(encoding="utf-8")
        assert "return obs, reward, False, info" in txt, f"Expected hardcoded False in {rel}"
        print(f"  [OK] {rel}: hardcodes done=False")

    # 2. Verify Furniture wrapper sets terminated=truncated
    furn_txt = (repo_path / "env/gym_utils/wrapper/furniture.py").read_text(encoding="utf-8")
    assert "return {\"state\": nobs}, reward, truncated, truncated, info" in furn_txt
    print("  [OK] env/gym_utils/wrapper/furniture.py: returns (truncated, truncated)")

    # 3. Verify MultiStep saves info['final_obs'] and resets on reset_within_step
    ms_txt = (repo_path / "env/gym_utils/wrapper/multi_step.py").read_text(encoding="utf-8")
    assert 'info["final_obs"] = observation' in ms_txt
    assert "self.reset()" in ms_txt
    print("  [OK] env/gym_utils/wrapper/multi_step.py: saves info['final_obs'] and auto-resets")

    # 4. Verify all 5 PPO trainers vs 8 off-policy trainers
    ppo_trainers = [
        "train_ppo_diffusion_agent.py",
        "train_ppo_diffusion_img_agent.py",
        "train_ppo_gaussian_agent.py",
        "train_ppo_gaussian_img_agent.py",
        "train_ppo_exact_diffusion_agent.py",
    ]
    for fn in ppo_trainers:
        txt = (repo_path / "agent/finetune" / fn).read_text(encoding="utf-8")
        assert "nonterminal = 1.0 - terminated_trajs[t]" in txt
        assert "final_obs" not in txt
        assert "truncated_trajs" not in txt
    print(f"  [OK] All {len(ppo_trainers)}/5 PPO trainers use `1.0 - terminated_trajs[t]` and ignore `truncated_venv`/`final_obs` in GAE")

    offpolicy_with_final = []
    for p in sorted((repo_path / "agent/finetune").glob("*.py")):
        if "final_obs" in p.read_text(encoding="utf-8"):
            offpolicy_with_final.append(p.name)
    assert len(offpolicy_with_final) == 8
    print(f"  [OK] All {len(offpolicy_with_final)}/8 off-policy trainers in the same repo read `info['final_obs']`")

    # 5. Categorize all 83 PPO YAML configs
    ppo_cfgs = sorted(p for p in (repo_path / "cfg").rglob("*.yaml") if "ppo" in p.name)
    counts = {
        "robomimic_multi_ep_internal_and_final_leak": 0,
        "robomimic_single_ep_final_reset_leak": 0,
        "furniture_terminated_equals_truncated": 0,
        "d3il_single_ep_no_autoreset": 0,
        "gym_or_kitchen_passes_gym_done": 0,
    }
    for cfg in ppo_cfgs:
        rel = cfg.relative_to(repo_path).as_posix()
        txt = cfg.read_text(encoding="utf-8")
        if rel.startswith("cfg/robomimic/"):
            m_max = re.search(r"^\s*max_episode_steps:\s*(\d+)", txt, re.M)
            m_act = re.search(r"^act_steps:\s*(\d+)", txt, re.M)
            m_ns = re.search(r"^\s*n_steps:\s*(\d+)", txt, re.M)
            assert m_max and m_act and m_ns
            ep_macro = int(m_max.group(1)) // int(m_act.group(1))
            n_eps_iter = int(m_ns.group(1)) // ep_macro
            assert "reset_within_step: True" in txt
            if n_eps_iter > 1:
                counts["robomimic_multi_ep_internal_and_final_leak"] += 1
            else:
                counts["robomimic_single_ep_final_reset_leak"] += 1
        elif rel.startswith("cfg/furniture/"):
            counts["furniture_terminated_equals_truncated"] += 1
        elif rel.startswith("cfg/d3il/"):
            counts["d3il_single_ep_no_autoreset"] += 1
        elif rel.startswith("cfg/gym/"):
            counts["gym_or_kitchen_passes_gym_done"] += 1
        else:
            raise AssertionError(f"Unexpected PPO config path: {rel}")

    assert len(ppo_cfgs) == 83
    assert counts["robomimic_multi_ep_internal_and_final_leak"] == 37
    assert counts["robomimic_single_ep_final_reset_leak"] == 4
    assert counts["furniture_terminated_equals_truncated"] == 18
    assert counts["d3il_single_ep_no_autoreset"] == 9
    assert counts["gym_or_kitchen_passes_gym_done"] == 15
    print(f"  [OK] Audited all {len(ppo_cfgs)} PPO YAML configs:")
    for k, v in counts.items():
        print(f"       - {k}: {v}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify DPPO Robomimic GAE cross-episode leakage.")
    parser.add_argument(
        "--csv",
        type=Path,
        default=Path(__file__).resolve().parent / "gae_bleed_summary.csv",
        help="Output CSV path (default: gae_bleed_summary.csv alongside this script).",
    )
    parser.add_argument(
        "--no-csv",
        action="store_true",
        help="Skip writing CSV output.",
    )
    parser.add_argument(
        "--repo-path",
        type=Path,
        default=None,
        help="Optional path to a local clone of irom-princeton/dppo for static code/config audit.",
    )
    args = parser.parse_args()
    run_experiments(csv_path=None if args.no_csv else args.csv)
    if args.repo_path is not None:
        audit_repo(args.repo_path)


if __name__ == "__main__":
    main()
