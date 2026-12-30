"""Minimal zero-dependency offline reproduction of the travelled_distance / SPL
double bug in:
  - allenai/allenact @ d055fc9d4533f086e0340fe0a838ed42c28d932e
      allenact_plugins/robothor_plugin/robothor_tasks.py:24-38,67-72,95-108,191-195
      allenact_plugins/robothor_plugin/robothor_tasks.py:232-237,279-292,397-401
      allenact_plugins/ithor_plugin/ithor_environment.py:733-751
  - allenai/procthor-rl @ ed4feaf4944a01ad1d8b12a3dfc46f2c9cb4c992
      procthor_objectnav/tasks/object_nav.py:6,80-87,223-240,347-352
      procthor_objectnav/utils/__init__.py:22-45

Independent Python 3.9+ stdlib recomputation matching the exact control flow
of the pinned source files. Does not import ai2thor, torch, gym, or allenact,
and performs no network access.
"""
import math
from typing import Dict, List, Optional, Tuple


def position_dist_2d(p0: Dict[str, float], p1: Dict[str, float]) -> float:
    """2D Euclidean distance in the (x, z) plane (ignore_y=True)."""
    return math.sqrt((p0["x"] - p1["x"]) ** 2 + (p0["z"] - p1["z"]) ** 2)


def spl_metric(
    success: bool, optimal_distance: float, travelled_distance: float
) -> Optional[float]:
    """Exact transcription of robothor_tasks.py:24-38."""
    if not success:
        return 0.0
    elif optimal_distance < 0:
        return None
    elif optimal_distance == 0:
        if travelled_distance == 0:
            return 1.0
        else:
            return 0.0
    else:
        travelled_distance = max(travelled_distance, optimal_distance)
        return optimal_distance / travelled_distance


def run_repo_step_logic(
    start_pos: Dict[str, float],
    actions_and_next_pos: List[Tuple[str, Dict[str, float]]],
    optimal_distance: float,
    success: bool = True,
) -> Dict[str, float]:
    """Exact transcription of PointNavTask._step, ObjectNavTask._step, and
    ProcTHORObjectNavTask._step path and travelled_distance updates."""
    path: List[Dict[str, float]] = []  # Bug 1: omits start_pos
    travelled_distance = 0.0
    followed_path: List[Dict[str, float]] = [start_pos]

    for action_str, next_pos in actions_and_next_pos:
        if action_str == "End":
            pass  # Does not append to path or followed_path
        else:
            path.append(next_pos)
            followed_path.append(next_pos)
        # Bug 2: outside `else:` so "End" re-adds the last step distance
        if len(path) > 1:
            travelled_distance += position_dist_2d(path[-1], path[-2])

    true_distance = sum(
        position_dist_2d(followed_path[i], followed_path[i - 1])
        for i in range(1, len(followed_path))
    )
    repo_spl = spl_metric(success, optimal_distance, travelled_distance)
    true_spl = spl_metric(success, optimal_distance, true_distance)
    assert repo_spl is not None and true_spl is not None
    return {
        "true_dist": true_distance,
        "repo_dist": travelled_distance,
        "dist_err": travelled_distance - true_distance,
        "true_spl": true_spl,
        "repo_spl": repo_spl,
        "spl_diff": repo_spl - true_spl,
    }


def p(x: float, z: float = 0.0) -> Dict[str, float]:
    return {"x": x, "y": 0.9, "z": z}


def main() -> None:
    cases = [
        (
            "CONTROL (MoveAhead x3, End -> cancels)",
            p(0.0),
            [("MoveAhead", p(0.25)), ("MoveAhead", p(0.50)), ("MoveAhead", p(0.75)), ("End", p(0.75))],
            0.50,
            True,
        ),
        (
            "CE1 (MoveAhead x4, RotateLeft, End -> INFLATES SPL)",
            p(0.0),
            [
                ("MoveAhead", p(0.25)),
                ("MoveAhead", p(0.50)),
                ("MoveAhead", p(0.75)),
                ("MoveAhead", p(1.00)),
                ("RotateLeft", p(1.00)),
                ("End", p(1.00)),
            ],
            0.50,
            True,
        ),
        (
            "CE2 (RotateLeft, MoveAhead, End -> DEFLATES optimal SPL)",
            p(0.0),
            [("RotateLeft", p(0.0)), ("MoveAhead", p(0.25)), ("End", p(0.25))],
            0.25,
            True,
        ),
        (
            "CE3 (d_opt=0, MoveAhead, End -> SPL 0.0->1.0)",
            p(0.0),
            [("MoveAhead", p(0.25)), ("End", p(0.25))],
            0.00,
            True,
        ),
        (
            "CE4 (RotateLeft, MoveAhead x2, End -> DEFLATES SPL)",
            p(0.0),
            [("RotateLeft", p(0.0)), ("MoveAhead", p(0.25)), ("MoveAhead", p(0.50)), ("End", p(0.50))],
            0.50,
            True,
        ),
        (
            "CE5 (MoveAhead x2, MoveAhead_FAIL, End -> INFLATES SPL)",
            p(0.0),
            [("MoveAhead", p(0.25)), ("MoveAhead", p(0.50)), ("MoveAhead_FAIL", p(0.50)), ("End", p(0.50))],
            0.25,
            True,
        ),
        (
            "CE6 (timeout, no End, MoveAhead x2 -> undercounts d_trav)",
            p(0.0),
            [("MoveAhead", p(0.25)), ("MoveAhead", p(0.50))],
            0.50,
            False,
        ),
    ]

    print(f"{'Case':<58} | {'d_true':>6} | {'d_repo':>6} | {'err':>6} | {'SPL_true':>8} | {'SPL_repo':>8} | {'diff':>7}")
    print("-" * 116)
    for name, start, acts, d_opt, ok in cases:
        r = run_repo_step_logic(start, acts, d_opt, success=ok)
        print(
            f"{name:<58} | {r['true_dist']:6.2f} | {r['repo_dist']:6.2f} | {r['dist_err']:+6.2f} | "
            f"{r['true_spl']:8.4f} | {r['repo_spl']:8.4f} | {r['spl_diff']:+7.4f}"
        )

    # Closed-form assertions
    r_ctrl = run_repo_step_logic(p(0.0), [("MoveAhead", p(0.25)), ("MoveAhead", p(0.50)), ("End", p(0.50))], 0.50)
    assert math.isclose(r_ctrl["dist_err"], 0.0) and math.isclose(r_ctrl["spl_diff"], 0.0)

    r_ce1 = run_repo_step_logic(
        p(0.0),
        [("MoveAhead", p(0.25)), ("MoveAhead", p(0.50)), ("MoveAhead", p(0.75)), ("MoveAhead", p(1.00)), ("RotateLeft", p(1.00)), ("End", p(1.00))],
        0.50,
    )
    assert math.isclose(r_ce1["dist_err"], -0.25) and math.isclose(r_ce1["repo_spl"], 2.0 / 3.0)

    r_ce2 = run_repo_step_logic(p(0.0), [("RotateLeft", p(0.0)), ("MoveAhead", p(0.25)), ("End", p(0.25))], 0.25)
    assert math.isclose(r_ce2["dist_err"], 0.25) and math.isclose(r_ce2["repo_spl"], 0.5)

    r_ce3 = run_repo_step_logic(p(0.0), [("MoveAhead", p(0.25)), ("End", p(0.25))], 0.00)
    assert math.isclose(r_ce3["repo_dist"], 0.0) and r_ce3["repo_spl"] == 1.0 and r_ce3["true_spl"] == 0.0

    r_ce6 = run_repo_step_logic(p(0.0), [("MoveAhead", p(0.25)), ("MoveAhead", p(0.50))], 0.50, success=False)
    assert math.isclose(r_ce6["dist_err"], -0.25) and r_ce6["repo_spl"] == 0.0

    print("\nAll assertions passed.")


if __name__ == "__main__":
    main()
