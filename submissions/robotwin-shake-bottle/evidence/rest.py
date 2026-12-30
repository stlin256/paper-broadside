"""Probe all 20 bottle models, choosing the first seed on each side of the table.

Only the initial state after 2500 settling steps and the next 250 steps are
examined. No expert, policy or training example is required to pass a filter.
"""
import argparse
import csv
import multiprocessing as mp
from pathlib import Path
import sys

import numpy as np

import physics as sim


def setup(root):
    global stable
    sim.HASH["utils/transforms"] = "b8ec2a27275868dc476ca1e2c2c8264fdc2f8a907278ed531b53d13e82b338ca"
    sim.sources(root)
    sim.configure(root)
    stable = sim.extract(root, "_base_task", "check_stable")["check_stable"]
    stable.__globals__.update(sim.extract(root, "utils/transforms", "cal_quat_dis"))


def cases():
    clean = []
    for i in range(50):
        with np.load(sim.ROOT / sim.TASKS[0] / "plans" / f"episode{i}.npz", allow_pickle=False) as p:
            clean.append(("clean", int(p["bottle_id"]), str(p["arm"]), int(p["seed"])))
    first = {}
    for seed in range(10000):
        pose, model = sim.sample_object(seed)
        side = "left" if pose.p[0] < 0 else "right"
        first.setdefault((model, side), seed)
        if len(first) == 40:
            return clean + [("coverage", m, arm, first[m, arm]) for m, arm in sorted(first)]
    raise ValueError("Could not find a seed for every model and side")


def measure(case):
    group, model, arm, seed = case
    env = sim.start(sim.TASKS[0], dict(arm=arm, seed=seed, bottle_id=model), False, stable)
    other = sim.CT[sim.TASKS[1]]()
    other.bottle = env.bottle
    heights = []
    hits = [0, 0]
    for i in range(251):
        if i:
            env.world.step()
        heights.append(float(env.bottle.get_pose().p[2]))
        hits[0] += int(env.check_success())
        hits[1] += int(other.check_success())
    env.scene = None
    return (group, model, arm, seed, int(env.stable), f"{heights[0]:.8f}",
            f"{(0.8-heights[0])*1000:.6f}",
            f"{(max(heights)-min(heights))*1000:.6f}", *hits)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("data", type=Path)
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    root = args.data.resolve()
    setup(root)
    selected = cases()
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(("group", "model", "side", "seed", "stable", "z_after_2500", "gap_mm",
                  "next_second_range_mm", "ordinary_hits", "horizontal_hits"))
    with mp.get_context("spawn").Pool(args.workers, initializer=setup,
                                     initargs=(root,)) as pool:
        out.writerows(pool.imap(measure, selected))
