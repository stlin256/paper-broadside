"""Independently check TOPP lengths at the final archived target in each pair."""

from __future__ import annotations

import contextlib
import csv
import io
import sys
from pathlib import Path

import numpy as np
from audit import init, load


def steps(planner, q, target):
    # Same fixed fallback cases as _base_task.take_action.
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            _, position, *_ = planner.TOPP(
                np.vstack([q, target]), 1 / 250, verbose=True
            )
    except Exception as exc:
        return type(exc).__name__, 50
    n = len(position)
    return ("ok", n) if n else ("empty", 50)


def main():
    pairs = Path(sys.argv[1] if len(sys.argv) > 1 else "paired.csv")
    w = csv.writer(sys.stdout, lineterminator="\n")
    w.writerow(
        [
            "task",
            "ep",
            "arm",
            "mode",
            "max_delta_rad",
            "left_result",
            "left_steps",
            "right_result",
            "right_steps",
            "observed_ticks",
        ]
    )
    with pairs.open() as f:
        rows = list(csv.DictReader(f))
    env = None
    for row in rows:
        if row["mode"] != "round":
            continue
        task, ep = row["task"], int(row["ep"])
        seed, arms, plans, ref = load(task, ep)
        if env is None:
            # Timing depends on joint limits and endpoints, not on the scene.
            env = init(task, seed, arms, plans, True)
        q = ref[int(row["frames"]) - 1, :14]
        for r in rows:
            if (r["task"], int(r["ep"])) != (task, ep):
                continue
            target = q.round(4) if r["mode"] == "round" else q.copy()
            max_delta = np.abs(q - target).max()
            l = steps(env.robot.left_mplib_planner, q[:6], target[:6])
            b = steps(env.robot.right_mplib_planner, q[7:13], target[7:13])
            w.writerow(
                [
                    task,
                    ep,
                    r["arm"],
                    r["mode"],
                    f"{max_delta:.10f}",
                    *l,
                    *b,
                    int(r["action_step"]) - int(r["pre_step"]),
                ]
            )


if __name__ == "__main__":
    main()
