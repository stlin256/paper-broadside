#!/usr/bin/env python3
"""Minimal zero-dependency verification of Octo's chunk_act_obs goal-masking bug.

License: MITNC-1.0 (No Claude)
Target:
  Paper: Octo: An Open-Source Generalist Robot Policy (arXiv:2405.12213v2)
  Repo:  https://github.com/octo-models/octo
  SHA:   241fb3514b7c40957a86d869fecb7c7fc353f540 (2024-07-30)
  File:  octo/data/traj_transforms.py:34-97 (chunk_act_obs)

This standalone offline script (Python 3.9+ stdlib only; no TensorFlow/JAX
required and no network calls) mirrors the integer index arithmetic of
`chunk_act_obs` and compares:
  - Expected: t_act = t - (window_size - 1) + w + h  (matches lines 34-36)
  - Actual:   t_act = t - (window_size + 1) + w + h  (code at line 85)

Outputs:
  1. Normal control (window_size=2, action_horizon=4, traj_len=10, t=5, goal=9)
  2. Minimal counterexample (only change t: 5 -> 9, goal=9) + masked_mean example
  3. Mid-trajectory hindsight goal counterexample (t=5, goal=5)
  4. Single-step boundary check (window_size=1, action_horizon=1, t=5, goal=5)
  5. Exact fraction of valid (obs_valid=True, i.e., non-timestep-padded) action
     slots falsely left unmasked for L in {10, 20, 30, 50, 100} under
     language-only (goal=L-1) and uniform hindsight goal relabeling
     (goal ~ Uniform{t, ..., L-1}).
"""


def chunk_act_obs_masks(
    traj_len: int,
    window_size: int,
    action_horizon: int,
    goal_timesteps: list[int],
) -> list[list[list[dict]]]:
    """Replicate chunk_act_obs index and task_completed mask logic."""
    results = []
    for t in range(traj_len):
        goal = goal_timesteps[t]
        row = []
        for w in range(window_size):
            # Matches history_indices = tf.range(traj_len)[:, None] + tf.range(-window_size + 1, 1)
            raw_obs = t - (window_size - 1) + w
            obs_valid = raw_obs >= 0
            obs_clamped = max(0, raw_obs)
            acts = []
            for h in range(action_horizon):
                # Matches action_chunk_indices = tf.minimum(obs + h, traj_len - 1)
                act_clamped = min(obs_clamped + h, traj_len - 1)
                rel_expected = goal - (t - (window_size - 1) + w + h)
                rel_actual = goal - (t - (window_size + 1) + w + h)
                completed_expected = rel_expected <= 0
                completed_actual = rel_actual <= 0
                acts.append(
                    {
                        "h": h,
                        "act_idx": act_clamped,
                        "obs_valid": obs_valid,
                        "rel_expected": rel_expected,
                        "rel_actual": rel_actual,
                        "mask_expected": obs_valid and (not completed_expected),
                        "mask_actual": obs_valid and (not completed_actual),
                    }
                )
            row.append(acts)
        results.append(row)
    return results


def masked_mean(vals: list[float], masks: list[bool]) -> float:
    """Mirror octo/model/components/action_heads.py:58-59 masked_mean."""
    num = sum(v for v, m in zip(vals, masks) if m)
    den = sum(1 for m in masks if m)
    return num / max(den, 1e-5)


def print_row(label: str, acts: list[dict]) -> None:
    print(f"  {label}:")
    print(f"    clamped action indices : {[a['act_idx'] for a in acts]}")
    print(f"    rel_goal expected      : {[a['rel_expected'] for a in acts]}")
    print(f"    rel_goal actual (code) : {[a['rel_actual'] for a in acts]}")
    print(f"    action_mask expected   : {[a['mask_expected'] for a in acts]}")
    print(f"    action_mask actual     : {[a['mask_actual'] for a in acts]}")


def quant_stats(traj_len: int, window_size: int = 2, action_horizon: int = 4) -> None:
    """Exact fraction of non-timestep-padded action slots falsely unmasked."""
    # Case A: Language-only (goal_timestep = traj_len - 1 for all t)
    goals_lang = [traj_len - 1] * traj_len
    res = chunk_act_obs_masks(traj_len, window_size, action_horizon, goals_lang)
    valid_slots = 0
    false_unmasked = 0
    cur_valid_slots = 0
    cur_false_unmasked = 0
    for t in range(traj_len):
        for w in range(window_size):
            for a in res[t][w]:
                if a["obs_valid"]:
                    valid_slots += 1
                    if a["mask_actual"] and not a["mask_expected"]:
                        false_unmasked += 1
                    if w == window_size - 1:
                        cur_valid_slots += 1
                        if a["mask_actual"] and not a["mask_expected"]:
                            cur_false_unmasked += 1

    # Case B: Exact expectation under uniform hindsight goal relabeling
    # goal_t ~ Uniform{t, t+1, ..., traj_len - 1}
    exp_valid = 0.0
    exp_false_unmasked = 0.0
    exp_cur_valid = 0.0
    exp_cur_false_unmasked = 0.0
    for t in range(traj_len):
        p = 1.0 / (traj_len - t)
        for g in range(t, traj_len):
            for w in range(window_size):
                raw_obs = t - (window_size - 1) + w
                if raw_obs < 0:
                    continue
                for h in range(action_horizon):
                    rel_exp = g - (raw_obs + h)
                    rel_act = g - (raw_obs + h - 2)
                    m_exp = rel_exp > 0
                    m_act = rel_act > 0
                    exp_valid += p
                    if m_act and not m_exp:
                        exp_false_unmasked += p
                    if w == window_size - 1:
                        exp_cur_valid += p
                        if m_act and not m_exp:
                            exp_cur_false_unmasked += p

    # Fraction of (t, g) pairs with at least one falsely unmasked slot
    affected_pairs = 0
    total_pairs = 0
    for t in range(traj_len):
        for g in range(t, traj_len):
            total_pairs += 1
            hit = False
            for w in range(window_size):
                raw_obs = t - (window_size - 1) + w
                if raw_obs < 0:
                    continue
                for h in range(action_horizon):
                    if (g - (raw_obs + h - 2) > 0) and not (g - (raw_obs + h) > 0):
                        hit = True
            if hit:
                affected_pairs += 1

    print(
        f"  L={traj_len:3d} | lang-only: {false_unmasked}/{valid_slots} "
        f"({100*false_unmasked/valid_slots:.2f}%) all-w, "
        f"{cur_false_unmasked}/{cur_valid_slots} "
        f"({100*cur_false_unmasked/cur_valid_slots:.2f}%) w=1 | "
        f"hindsight-unif: {exp_false_unmasked:.2f}/{exp_valid:.0f} "
        f"({100*exp_false_unmasked/exp_valid:.2f}%) all-w, "
        f"{exp_cur_false_unmasked:.2f}/{exp_cur_valid:.0f} "
        f"({100*exp_cur_false_unmasked/exp_cur_valid:.2f}%) w=1 | "
        f"(t,g) pairs affected: {affected_pairs}/{total_pairs} ({100*affected_pairs/total_pairs:.1f}%)"
    )


def main() -> None:
    print("=== 1. Normal Control (window_size=2, action_horizon=4, traj_len=10, t=5, goal=9) ===")
    res_ctrl = chunk_act_obs_masks(10, 2, 4, [9] * 10)
    print_row("t=5, w=0 (obs=4)", res_ctrl[5][0])
    print_row("t=5, w=1 (obs=5)", res_ctrl[5][1])
    assert [a["mask_expected"] for a in res_ctrl[5][1]] == [a["mask_actual"] for a in res_ctrl[5][1]]
    print("  CHECK: Expected == Actual for t=5, w=1 (all True).")

    print("\n=== 2. Minimal Counterexample (ONLY change t: 5 -> 9, goal=9; terminal step) ===")
    print_row("t=9, w=0 (obs=8)", res_ctrl[9][0])
    print_row("t=9, w=1 (obs=9)", res_ctrl[9][1])
    assert [a["mask_expected"] for a in res_ctrl[9][1]] == [False, False, False, False]
    assert [a["mask_actual"] for a in res_ctrl[9][1]] == [True, True, False, False]

    # Illustrative masked_mean loss at t=9 (combining w=0 and w=1, as in DiffusionActionHead.loss)
    # Hypothetical per-action errors: true step a_8 = 1.0, repeated terminal action a_9 = 9.0
    errs_t9 = [1.0, 9.0, 9.0, 9.0, 9.0, 9.0, 9.0, 9.0]
    m_exp = [a["mask_expected"] for a in res_ctrl[9][0]] + [a["mask_expected"] for a in res_ctrl[9][1]]
    m_act = [a["mask_actual"] for a in res_ctrl[9][0]] + [a["mask_actual"] for a in res_ctrl[9][1]]
    print("  Loss check at t=9 (hypothetical errs: a_8=1.0, repeated terminal a_9=9.0):")
    print(f"    expected valid slots: {sum(m_exp)}/8 -> masked_mean = {masked_mean(errs_t9, m_exp):.4f}")
    print(f"    actual   valid slots: {sum(m_act)}/8 -> masked_mean = {masked_mean(errs_t9, m_act):.4f}")

    print("\n=== 3. Mid-trajectory Hindsight Goal Counterexample (window_size=2, action_horizon=4, traj_len=10, t=5, goal=5) ===")
    res_hind = chunk_act_obs_masks(10, 2, 4, [5] * 10)
    print_row("t=5, w=0 (obs=4, goal=5)", res_hind[5][0])
    print_row("t=5, w=1 (obs=5, goal=5)", res_hind[5][1])

    print("\n=== 4. Single-step Boundary Check (window_size=1, action_horizon=1, traj_len=10, t=5, goal=5) ===")
    res_1 = chunk_act_obs_masks(10, 1, 1, [5] * 10)
    print_row("t=5, w=0 (obs=5, goal=5)", res_1[5][0])
    assert res_1[5][0][0]["rel_expected"] == 0 and res_1[5][0][0]["rel_actual"] == 2

    print("\n=== 5. Exact Fraction of Falsely Unmasked Valid Slots (window_size=2, action_horizon=4) ===")
    for L in (10, 20, 30, 50, 100):
        quant_stats(L, window_size=2, action_horizon=4)


if __name__ == "__main__":
    main()
