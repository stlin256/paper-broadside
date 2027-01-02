"""Run two ML1 task families directly, once per generated held-out configuration.
No model weights. The blind action tape is produced before any environment exists.
Python 3.12. See README for versions. Run: python audit.py OUTDIR [NWORKERS]
"""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

import metaworld
import numpy as np
from scipy.spatial import cKDTree

TASKS = ("reach-v3", "reach-wall-v3")
SEEDS = (42, 102, 202, 302, 402)
HORIZON = 500
HEAD = ["task", "seed", "test_index", "controller", "gx_m", "gy_m", "gz_m",
        "first_hit", "hit_steps", "longest_run", "final_hit", "closest_m", "last_m"]


def tape(waypoints):
    """Discretize waypoints of the *commanded* position, not measured fingertips."""
    p = np.array([0., .6, .2])
    actions = []
    for q in waypoints:
        delta = np.array(q) - p
        n = int(np.ceil(100 * np.max(np.abs(delta)) - 1e-7))
        if n:
            actions.extend([np.r_[100 * delta / n, -1.]] * n)
        p = np.array(q)
    active = len(actions)
    assert active <= HORIZON
    actions.extend([[0., 0., 0., -1.]] * (HORIZON - active))
    out = np.array(actions, dtype=np.float32)
    assert out.shape == (HORIZON, 4) and np.abs(out).max() <= 1
    return out, active


def sweep():
    """Same sequence on both tasks, all seeds and all goals. No policy inputs."""
    route = []
    sign = 1
    for level, z in enumerate((.355, .295, .233, .167, .096)):
        depth = (.80, .86, .94)
        for y in (depth if level % 2 == 0 else depth[::-1]):
            route += [(-sign * .118, y, z), (sign * .118, y, z)]
            sign *= -1
    return tape(route)


def given_goal(goal):
    """Privileged diagnostic. Given the hidden coordinates, go above them, then hold."""
    x, y, z = goal
    return tape([(x, y + .017, .35), (x, y + .017, z + .05)])[0]


def replay(env, task, fixed, privileged):
    env.set_task(task)
    obs, _ = env.reset()
    assert np.all(obs[-3:] == 0) and env.max_path_length == HORIZON
    goal = env._target_pos.copy()  # audit log and privileged diagnostic only
    commands = given_goal(goal) if privileged else fixed
    path, hits = [], []
    for i, cmd in enumerate(commands, 1):
        obs, _, done, truncated, info = env.step(cmd.copy())
        assert not done and truncated == (i == HORIZON)
        assert np.all(obs[-3:] == 0) and not env._did_see_sim_exception
        path.append(env.tcp_center.copy())
        hits.append(bool(info["success"]))
    path = np.array(path)
    distances = np.linalg.norm(path - goal, axis=1)
    assert np.array_equal(distances <= .05, hits)
    longest = run = 0
    for hit in hits:
        run = run + 1 if hit else 0
        longest = max(longest, run)
    first = hits.index(True) + 1 if any(hits) else 0
    row = [*goal, first, sum(hits), longest, int(hits[-1]),
           distances.min(), distances[-1]]
    return row, path


def batch(job):
    name, seed = job
    fixed, active = sweep()
    assert active == 478
    bench = metaworld.ML1(name, seed=seed)
    env = bench.test_classes[name]()
    assert len(bench.test_tasks) == 50
    rows, traces = [], []
    for j, task in enumerate(bench.test_tasks):
        for privileged in (False, True):
            row, path = replay(env, task, fixed, privileged)
            if not privileged:
                traces.append(path)
            else:
                assert np.array_equal(row[:3], rows[-1][4:7])
            rows.append([name, seed, j, "given" if privileged else "fixed", *row])
    env.close()
    return rows, np.array(traces)


def save(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(header)
        for row in rows:
            writer.writerow([f"{v:.9f}" if isinstance(v, (np.floating, float)) else v
                             for v in row])


def main(out, workers, seeds=SEEDS):
    out.mkdir(exist_ok=True, parents=True)
    rows, paths = [], []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for part, traces in pool.map(batch, product(TASKS, seeds)):
            print(*part[0][:2], "finished", flush=True)
            rows.extend(part)
            paths.append(traces)
    save(out / "episodes.csv", HEAD, rows)
    summary = []
    for task, control in product(TASKS, ("fixed", "given")):
        group = [r for r in rows if r[0] == task and r[3] == control]
        assert len(set(tuple(r[4:7]) for r in group)) == len(group)
        first = np.array([r[7] for r in group])
        summary.append([task, control, len(first),
                        *[int(((first > 0) & (first <= h)).sum())
                          for h in (50, 100, 200, 300, 400, 500)],
                        sum(r[10] for r in group), sum(r[9] >= 20 for r in group),
                        first.min(), first.max(), max(r[11] for r in group)])
    save(out / "summary.csv",
         ["task", "controller", "trials", "by50", "by100", "by200", "by300", "by400",
          "by500", "at500", "any20consecutive", "min_first", "max_first",
          "worst_closest_m"], summary)

    # Geometric check on logged positions, separate from the simulator scores.
    # Each point of the larger goal box lies within half a grid diagonal of a node.
    radius = .005 * np.sqrt(3) / 2
    geometry, trace = [], []
    for task, blocks in zip(TASKS, np.array_split(np.array(paths), len(TASKS))):
        reference = blocks[0, 0]
        spread = np.linalg.norm(blocks - reference, axis=3).max()
        width, low_y = (.10, .80) if task == TASKS[0] else (.05, .85)
        grid = np.array(list(product(np.linspace(-width, width, round(400 * width) + 1),
                                     np.linspace(low_y, .9, round(200 * (.9 - low_y)) + 1),
                                     np.linspace(.05, .3, 51))))
        worst = cKDTree(reference).query(grid)[0].max()
        geometry.append([task, len(grid), worst, radius, spread, worst + radius + spread])
        trace.extend([task, i, *p] for i, p in enumerate(reference, 1))
    save(out / "geometry.csv",
         ["task", "nodes", "max_node_distance_m", "half_diagonal_m", "max_path_deviation_m",
          "sum_m"], geometry)
    save(out / "trace.csv", ["task", "step", "x_m", "y_m", "z_m"], trace)
    print(summary, geometry)


if __name__ == "__main__":
    # Optional third argument: use only seed 42 for the historical cross-check.
    main(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 1,
         (42,) if sys.argv[3:] == ["42"] else SEEDS)
