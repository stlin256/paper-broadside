"""CLIPort two-block test. See ../README.md for the checkout and environment."""
import argparse
import csv
import hashlib
from pathlib import Path
import random
import sys
from types import ModuleType

import gymnasium
import numpy as np
import pybullet as p


def load_sim(root):
    # Only import the simulator. Bypass package initializers that import agents.
    files = ("environments/environment", "tasks/cameras", "tasks/grippers",
             "tasks/primitives", "tasks/put_block_in_bowl", "tasks/task",
             "utils/pybullet_utils", "utils/utils")
    digest = hashlib.sha256()
    for name in files:
        digest.update((root / (name + ".py")).read_text(encoding="utf8").encode())
    if digest.hexdigest() != "7ef14621f6168dfa9badaf0e3b20aaef40d5e282093311242aced09e48f8bcb0":
        raise ValueError("Use the unmodified CLIPort checkout specified in README.md")
    for name in ("cliport", "cliport.tasks", "cliport.utils", "cliport.environments"):
        package = sys.modules[name] = ModuleType(name)
        package.__path__ = [str(root.parent.joinpath(*name.split(".")))]
    sys.modules["gym"] = gymnasium
    # These optional imports are unused by the tested path. No simulator stubs.
    for name in ("imageio", "matplotlib", "matplotlib.pyplot", "meshcat",
                 "meshcat.geometry", "meshcat.transformations", "PIL", "yaml",
                 "kornia", "torch", "omegaconf"):
        sys.modules.setdefault(name, ModuleType(name))
    sys.modules["omegaconf"].OmegaConf = None
    from cliport.environments.environment import Environment
    from cliport.tasks.put_block_in_bowl import PutBlockInBowlSeenColors
    return Environment, PutBlockInBowlSeenColors


def selected_seeds():
    # Use every two-bowl, two-block case in this range, before running actions.
    for seed in range(31):
        rng = np.random.RandomState(seed)
        bowls = rng.randint(1, 4)
        blocks = rng.randint(1, bowls + 1)
        if bowls == blocks == 2:
            yield seed


def snapshot(env, ids, bowls, targets):
    a, b = bowls
    lower, upper = ids
    def contacts(obj):
        return {c[2] for c in p.getContactPoints(bodyA=obj)}
    def distances(obj):
        xy = np.array(p.getBasePositionAndOrientation(obj)[0][:2])
        return [float(np.linalg.norm(xy - t[0][:2])) for t in targets]

    d1a, d1b = distances(lower)
    d2a, d2b = distances(upper)
    top_a = p.getAABB(a)[1][2]
    bottom_2 = p.getAABB(upper)[0][2]
    c1, c2 = contacts(lower), contacts(upper)
    return dict(static=int(env.is_static), d1A=d1a, d1B=d1b, d2A=d2a, d2B=d2b,
                A_max_z=top_a, block2_min_z=bottom_2, gap=bottom_2 - top_a,
                block1_on_A=int(a in c1), block2_only_touches_1=int(c2 == {lower}),
                block2_on_B=int(b in c2), B_touches_target=int(b in c1 | c2))


def experiment(root, classes, seed, case):
    Environment, Task = classes
    random.seed(seed)
    np.random.seed(seed)
    task = Task()
    task.mode = "test"
    env = Environment(str(root / "environments/assets"), task=task, hz=480)
    env.seed(seed)
    env.reset()
    objects, _, targets, replace, _, metric, _, _ = task.goals[0]
    ids = [obj[0] for obj in objects]
    bowls = env.obj_ids["fixed"][:2]
    if (len(ids), len(targets), replace, metric, task.pos_eps) != (2, 2, False, "pose", 0.05):
        raise ValueError("Unexpected goal")
    if not np.isclose(p.getPhysicsEngineParameters()["fixedTimeStep"], 1 / 480):
        raise ValueError("Unexpected timestep")

    def row(stage, reward="", total="", done=""):
        return dict(seed=seed, case=case, stage=stage, reward=reward,
                    total=total, done=done, **snapshot(env, ids, bowls, targets))

    rows, total = [], 0.0
    for i, obj in enumerate(ids):
        target = targets[i if case == "split" else 0]
        dest = p.multiplyTransforms(*target, (-0.020, 0.010, 0), (0, 0, 0, 1))[0]
        if case == "table" and i == 1:
            dest = (0.48, 0, 0)
        source = p.getBasePositionAndOrientation(obj)[0]
        action = {"pose0": (source[:2] + (0.04,), (0, 0, 0, 1)),
                  "pose1": (dest[:2] + (0.0,), (0, 0, 0, 1))}
        _, reward, done, _ = env.step(action)
        total += reward
        rows.append(row("step" + str(i + 1), reward, total, int(done)))
        if done:
            break
    # No further robot command or reward call during the stability check.
    for _ in range(960):
        p.stepSimulation()
    rows.append(row("plus2s"))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="Root of the cliport/cliport repository")
    parser.add_argument("output", type=Path, help="A new output CSV path")
    parser.add_argument("--all", action="store_true", help="Also test the other seven layouts")
    args = parser.parse_args()
    root = args.checkout.resolve() / "cliport"
    classes = load_sim(root)
    cases = [(1, "split"), (1, "table"), (1, "stack")]
    if args.all:
        cases += [(seed, "stack") for seed in selected_seeds() if seed != 1]
    with args.output.open("x", encoding="utf8", newline="") as stream:
        writer = None
        for seed, case in cases:
            try:
                rows = experiment(root, classes, seed, case)
            finally:
                if p.isConnected():
                    p.disconnect()
            if writer is None:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
                writer.writeheader()
            for row in rows:
                writer.writerow({k: f"{v:.8f}" if isinstance(v, float) else v
                                 for k, v in row.items()})
            stream.flush()
            print(seed, case, rows[-2]["total"], rows[-2]["done"], flush=True)


if __name__ == "__main__":
    main()
