"""Compare each post-grasp vertical attempt with its own full expert shaking segment.

Usage: python3 motion_check.py <directory of npz traces from physics.py --traces>
No alternative success rule is applied. Peak drawdown is the largest drop in
bottle height from any earlier height within the indicated phase.
"""
import argparse
import csv
from pathlib import Path
import sys

import numpy as np


def read(path, mode, task, ep):
    with np.load(path / f"{mode}-{task}-{ep}.npz", allow_pickle=False) as f:
        trace = f["trace"]
    if trace.ndim != 2 or trace.shape[1] != 9 or not np.isfinite(trace).all():
        raise ValueError(f"unexpected {mode} trace for {task}, {ep}")
    if not np.array_equal(trace[:, 3] > .8, trace[:, -1]):
        raise ValueError(f"unexpected scorer output for {mode}, {task}, {ep}")
    return trace


def drawdown(z):
    return (np.maximum.accumulate(z) - z).max() * 1000


def rows(path, episodes):
    for ep in range(episodes):
        for tid, task in enumerate(("shake_bottle", "shake_bottle_horizontally")):
            a = read(path, "expert", tid, ep)
            b = read(path, "vertical", tid, ep)
            prefix = a[a[:, 0] <= 2]
            if not np.array_equal(prefix, b[b[:, 0] <= 2]):
                raise ValueError(f"grasp prefixes differ for {task}, {ep}")
            first = np.flatnonzero(a[:, -1])[0]
            shake_start = np.flatnonzero(a[:, 0] == 5)[0]
            z = np.r_[a[shake_start - 1, 3], a[a[:, 0] == 5, 3]]
            vert = b[b[:, 0] == 3]
            if bool(len(vert)) == bool(prefix[:, -1].any()):
                raise ValueError("unexpected vertical trial")
            if len(vert) and np.flatnonzero(vert[:, -1]).tolist() != [len(vert) - 1]:
                raise ValueError("not terminated at first crossing")
            yield (task, ep, first+1, shake_start+1, shake_start-first,
                   f"{drawdown(z):.6f}", len(vert),
                   f"{drawdown(np.r_[prefix[-1, 3], vert[:, 3]]):.6f}" if len(vert) else "",
                   int(prefix[:, -1].sum()), f"{prefix[-1, 3]:.8f}",
                   int(prefix[-1, -1]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("path", type=Path)
    ap.add_argument("--episodes", type=int, default=50)
    args = ap.parse_args()
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(("task", "episode", "expert_first_hit", "expert_shake_start",
                  "steps_before_shake", "expert_shake_drop_mm",
                  "vertical_steps", "vertical_drop_mm", "prefix_hit_steps",
                  "close_end_z", "close_end_hit"))
    out.writerows(rows(args.path, args.episodes))
