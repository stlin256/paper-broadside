"""
Zero-dependency pure-Python 3.9+ verification of HumanoidBench Cabinet
(arXiv:2403.10506v1 & v2, Appendix B-E 14, Tables V & VI;
carlosferrazza/humanoid-bench @ cb1189039151c8aadaaa987b442da54383c87fab).

Reproduces the exact state-machine logic of:
  - humanoid_bench/envs/cabinet.py:53,94-120,244-247
  - humanoid_bench/tasks.py:12,60-69
  - humanoid_bench/__init__.py:19

Clearly separates:
  - Static inference (code trace; MuJoCo not executed)
  - Pure-Python recomputation (exact state-machine + oracle upper bound)
"""

MAX_EPISODE_STEPS = 1000   # tasks.py:12, __init__.py:19
SUCCESS_BAR = 2500.0       # cabinet.py:53, paper Tables V & VI

# Joint limits (paper Appendix B-E 14 & cabinet.xml at cb1189039151c8aadaaa987b442da54383c87fab):
#   drawer_slide:      range="0 0.45"   -> |q / 0.45| in [0, 1]
#   left_door_hinge:   range="-1.57 0"  -> min(1, |q|) in [0, 1]
#   right_door_hinge:  range="0 1.57"   -> min(1, |q|) in [0, 1]
#   pull_door_slide:   range="-0.4 0"   -> |q / 0.4| in [0, 1]
#   pullup_door_hinge: range="0 1.57"   -> min(1, |q|) in [0, 1]
# Stabilization reward = stand_reward * small_control in [0, 1].
# Therefore on any step with current_subtask < 5:
#   R_i = 0.2 * stabilization_reward + 0.8 * r_i <= 1.0 (at joint limits).


def simulate_cabinet(
    complete_steps,
    add_terminal_bonus_on_complete=False,
    ignore_terminated=False,
    max_steps=MAX_EPISODE_STEPS,
    dense_on_wait=1.0,
    dense_on_complete=1.0,
):
    """Simulate exact Cabinet.get_reward() + get_terminated() inside Task.step().

    complete_steps: dict mapping subtask id {1,2,3,4} -> step index (1-based)
                    on which that subtask completes.
    """
    current_subtask = 1
    total_reward = 0.0
    lambda_calls = 0
    terminated = False
    completed_at = None

    def s1(step):
        done = step >= complete_steps[1]
        r = dense_on_complete if done else min(dense_on_wait, 0.95)
        return r, done

    def s2(step):
        done = step >= complete_steps[2]
        r = dense_on_complete if done else min(dense_on_wait, 0.95)
        return r, done

    def s3(step):
        done = step >= complete_steps[3]
        r = dense_on_complete if done else dense_on_wait
        return r, done

    def s4(step):
        done = step >= complete_steps[4]
        r = dense_on_complete if done else dense_on_wait
        return r, done

    def s5(_step):
        nonlocal lambda_calls
        lambda_calls += 1
        return 1000.0, False

    subtask_fns = [s1, s2, s3, s4, s5]

    steps_run = 0
    for step in range(1, max_steps + 1):
        steps_run = step
        # --- Cabinet.get_reward() (cabinet.py:94-120) ---
        raw_r, subtask_complete = subtask_fns[current_subtask - 1](step)
        if current_subtask < 5:
            # stabilization_reward <= 1.0 -> upper bound uses 1.0
            reward = 0.2 * 1.0 + 0.8 * raw_r
        else:
            reward = raw_r

        if subtask_complete:
            reward += 100.0 * current_subtask
            if add_terminal_bonus_on_complete and current_subtask == 4:
                # Paper Appendix B-E 14 specification:
                # "At the timestep where all subtasks are completed,
                #  a sparse reward of 1000 is added to the total reward."
                reward += 1000.0
            current_subtask += 1

        total_reward += reward

        # --- Cabinet.get_terminated() (cabinet.py:244-247) ---
        terminated = (current_subtask == 5)
        if terminated and completed_at is None:
            completed_at = step
        if terminated and not ignore_terminated:
            break

    return {
        "steps_run": steps_run,
        "completed_at": completed_at,
        "final_subtask": current_subtask,
        "terminated": terminated,
        "lambda_calls": lambda_calls,
        "total_reward": total_reward,
        "reaches_success_bar": total_reward >= SUCCESS_BAR,
        "gap_to_bar": total_reward - SUCCESS_BAR,
    }


def main():
    print("=== HumanoidBench Cabinet Verification (pure Python, static+recalc) ===")
    print(f"max_episode_steps = {MAX_EPISODE_STEPS}, success_bar = {SUCCESS_BAR}\n")

    # 1. Normal control: paper Appendix B-E 14 spec (+1000 added on subtask 4 completion)
    ctrl_1000 = simulate_cabinet(
        {1: 1, 2: 2, 3: 3, 4: 1000},
        add_terminal_bonus_on_complete=True,
    )
    ctrl_501 = simulate_cabinet(
        {1: 1, 2: 2, 3: 3, 4: 501},
        add_terminal_bonus_on_complete=True,
    )
    print("[Control - Paper spec (+1000 on subtask 4 completion)]")
    print(
        f"  complete@step=501 : return={ctrl_501['total_reward']:.2f}, "
        f"terminated={ctrl_501['terminated']}, reaches_2500={ctrl_501['reaches_success_bar']}"
    )
    print(
        f"  complete@step=1000: return={ctrl_1000['total_reward']:.2f}, "
        f"terminated={ctrl_1000['terminated']}, reaches_2500={ctrl_1000['reaches_success_bar']}"
    )
    assert ctrl_501["reaches_success_bar"] and ctrl_1000["reaches_success_bar"]

    # 2. Minimal counterexample: actual cabinet.py:94-111,244-247 state machine
    print("\n[Actual repo code - cabinet.py:94-111,244-247 (terminated respected)]")
    for label, steps in [
        ("fastest (complete@4)", {1: 1, 2: 2, 3: 3, 4: 4}),
        ("mid (complete@500)", {1: 1, 2: 2, 3: 3, 4: 500}),
        ("theoretical max (complete@1000, wait r_i=1.0)", {1: 1, 2: 2, 3: 3, 4: 1000}),
        ("realistic upper bound (wait s1=s2=0.95, s3=s4=0.99)", {1: 250, 2: 500, 3: 750, 4: 1000}),
    ]:
        dw = 0.99 if "realistic" in label else 1.0
        res = simulate_cabinet(steps, add_terminal_bonus_on_complete=False, dense_on_wait=dw)
        print(
            f"  {label}: return={res['total_reward']:.2f}, "
            f"terminated={res['terminated']}, lambda_calls={res['lambda_calls']}, "
            f"reaches_2500={res['reaches_success_bar']} (gap={res['gap_to_bar']:.2f})"
        )
        assert res["lambda_calls"] == 0
        assert not res["reaches_success_bar"]

    # 3. Exhaustive check over ALL valid completion step t4 in [4, 1000]
    best_possible = max(
        simulate_cabinet({1: 1, 2: 2, 3: 3, 4: t4}, add_terminal_bonus_on_complete=False)["total_reward"]
        for t4 in range(4, MAX_EPISODE_STEPS + 1)
    )
    print("\n[Exhaustive upper bound across t4 in [4..1000]]")
    print(f"  sup return = {best_possible:.2f} (1000 * 1.0 + (100+200+300+400))")
    print(f"  shortfall vs success_bar=2500.0: {best_possible - SUCCESS_BAR:.2f}")
    assert best_possible == 2000.0 and best_possible < SUCCESS_BAR

    # 4. Pathological case: caller ignores terminated=True and keeps stepping
    ign = simulate_cabinet({1: 1, 2: 2, 3: 3, 4: 4}, ignore_terminated=True)
    print("\n[Diagnostic - if caller ignores terminated=True]")
    print(f"  complete@4, step to 1000: lambda_calls={ign['lambda_calls']}, total_reward={ign['total_reward']:.2f}")
    assert ign["lambda_calls"] == 996

    print("\nALL ASSERTIONS PASSED.")


if __name__ == "__main__":
    main()
