"""Paired check with the official first-success termination wrapper.
Three repeats on every seed-42 test goal. Reads no goal coordinates at all.
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import metaworld
from metaworld.wrappers import AutoTerminateOnSuccessWrapper

from audit import TASKS, save, sweep


def run(task_name):
    fixed, _ = sweep()
    bench = metaworld.ML1(task_name, seed=42)
    env = AutoTerminateOnSuccessWrapper(bench.test_classes[task_name]())
    rows = []
    for i, task in enumerate(bench.test_tasks):
        env.unwrapped.set_task(task)
        repeats = []
        for _ in range(3):
            env.reset()
            for step, cmd in enumerate(fixed, 1):
                _, _, done, truncated, _ = env.step(cmd.copy())
                if done or truncated:
                    repeats.append(step if done else 0)
                    break
        assert len(repeats) == 3
        rows.append([task_name, i, *repeats])
    env.close()
    return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=2) as pool:
        data = [r for rows in pool.map(run, TASKS) for r in rows]
    save(Path(sys.argv[1]), ["task", "test_index", "first_1", "first_2", "first_3"], data)
    print("successful episodes", sum(step > 0 for r in data for step in r[2:]))
