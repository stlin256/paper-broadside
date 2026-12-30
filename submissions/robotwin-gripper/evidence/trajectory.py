"""Retimed trials using take_action from the initial scene, with no state import."""

from __future__ import annotations

import argparse
import contextlib
import csv
import io
import multiprocessing as mp
import sys

import numpy as np
from audit import init, load, state


def run(inputs):
    task, ep, mode, prefix, renew = inputs
    seed, arms, plans, ref = load(task, ep)
    env = init(task, seed, arms, plans, True)
    env.block = env.last + 1
    env.arm = arms[env.last]
    env.stage = "h5"
    for a in ref[:prefix, :14]:
        with contextlib.redirect_stdout(io.StringIO()):
            env.take_action(a)
        if env.eval_success:
            raise ValueError("success within prefix")
    pre = state(env)
    env.stage = mode
    cmd = env.robot.get_left_arm_jointState() + env.robot.get_right_arm_jointState()
    cmd[6 if env.arm == "left" else 13] = 1.0
    if mode == "round":
        cmd = np.round(cmd, 4).tolist()
    with contextlib.redirect_stdout(io.StringIO()):
        env.take_action(cmd)
    entry = state(env)
    env.stage = "renew" if renew else "settle"
    for _ in range(250):
        if renew:
            # Post-success counterfactual: send another fully open request every step.
            env.robot.set_gripper(1.0, env.arm)
        env.scene.step()
    end = state(env)
    if env.take_action_cnt != prefix + 1:
        raise ValueError("incorrect action count")
    return [
        task,
        ep,
        seed,
        mode,
        env.arm,
        len(ref),
        prefix,
        int(env.eval_success),
        *pre,
        *entry,
        *end,
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--modes", choices=["all", "open", "round"], default="all")
    parser.add_argument("--renew", action="store_true", help="Reissue opening at each post-score step")
    args = parser.parse_args()
    # The last frame before the scripted descent, recorded in paired.csv.
    jobs = [
        (task, 0, mode, k, args.renew)
        for mode in ["round", "open"]
        if args.modes in ("all", mode)
        for task, k in [("rgb", 430), ("size", 424)]
    ]
    fields = [
        "step",
        "block",
        "phase",
        "score",
        "grip_target",
        "drive",
        "grip_actual",
        "low_mm",
        "table",
        "contacts",
        *[a + str(i) for i in (1, 2, 3) for a in "xyz"],
    ]
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(
        [
            "task",
            "ep",
            "seed",
            "mode",
            "arm",
            "frames",
            "prefix",
            "eval_success",
            *[k + "_" + f for k in ["pre", "action", "end"] for f in fields],
        ]
    )
    with mp.get_context("spawn").Pool(args.workers) as pool:
        for row in pool.imap(run, jobs):
            out.writerow(row)
            sys.stdout.flush()
