#!/usr/bin/env python3
"""Independent verification of EB-Navigation unusable-output handling.

Tested against EmbodiedBench/EmbodiedBench at commit
9be4e980e9cd6bcb38373cd4aab7c32724bdd401 (2026-05-30).

The script does not run AI2-THOR. It:
  1. extracts the real EBNavigationPlanner.json_to_action and
     EBNavigationEnv.step methods from a local EmbodiedBench checkout
     and invokes them with stub collaborators;
  2. checks the four unusable-reply cases and the environment's
     out-of-range/type fallback;
  3. reads all five shipped EB-Navigation dataset JSON files and
     reports start-to-target distances; and
  4. estimates the success frequency of an all-random eight-action policy
     in a simplified obstacle-free 2-D space (walls/objects ignored). This
     is a simulation under one set of conditions, not an upper bound on
     the real benchmark and not an estimate of occasional model fallbacks.

Requires Python 3 and numpy (only for the extracted methods).
Usage:
    python verify_nav_fallback.py --repo /path/to/EmbodiedBench
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import io
import json
import math
import random
import statistics
import subprocess
import time
from pathlib import Path

import numpy as np

PINNED_COMMIT = "9be4e980e9cd6bcb38373cd4aab7c32724bdd401"


def load_method(path: Path, class_name: str, method_name: str, namespace: dict):
    """Compile one class method from the pinned source, with no imports."""
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    cls = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == class_name
    )
    fn = next(
        node
        for node in cls.body
        if isinstance(node, ast.FunctionDef) and node.name == method_name
    )
    module = ast.Module(body=[fn], type_ignores=[])
    ast.fix_missing_locations(module)
    exec(compile(module, str(path), "exec"), namespace)
    return namespace[method_name], source


class Dummy:
    pass


def verify_planner(repo: Path) -> None:
    path = repo / "embodiedbench/planner/nav_planner.py"
    fn, source = load_method(
        path,
        "EBNavigationPlanner",
        "json_to_action",
        {"json": json, "np": np},
    )
    assert source.count("self.output_json_error += 1") == 1
    assert "except json.JSONDecodeError" in source

    planner = Dummy()
    planner.actions = [f"action_{i}" for i in range(8)]
    planner.action_key = "action_id"

    cases = [
        ("not JSON", "this is not json"),
        ("missing executable_plan", '{"reasoning": "no plan"}'),
        ("wrong type for executable_plan", '{"executable_plan": 3}'),
        ("empty executable_plan", '{"executable_plan": []}'),
        (
            "plan with string action_id",
            '{"executable_plan": [{"action_id": "3"}]}',
        ),
    ]

    original_randint = np.random.randint
    np.random.randint = lambda *args, **kwargs: 7  # sentinel for "random fallback"
    try:
        print("== EBNavigationPlanner.json_to_action ==")
        print("source:", path.relative_to(repo))
        print("reply_kind | returned_action | valid | output_json_error")
        for label, reply in cases:
            planner.output_json_error = 0
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                action, valid = fn(planner, reply)
            print(
                f"{label} | {action!r} | {valid} | {planner.output_json_error}"
            )
    finally:
        np.random.randint = original_randint


def verify_env_step(repo: Path) -> None:
    path = repo / "embodiedbench/envs/eb_navigation/EBNavEnv.py"
    fn, source = load_method(
        path,
        "EBNavigationEnv",
        "step",
        {"np": np, "time": time},
    )
    assert source.count("action = np.random.randint(8)") == 2
    assert "output_json_error" not in source

    class Event:
        frame = np.zeros((2, 2, 3), dtype=np.uint8)
        metadata = {
            "lastActionSuccess": True,
            "errorMessage": None,
            "lastAction": "MoveAhead",
        }

    class Thor:
        last_event = Event()
        frame = np.zeros((2, 2, 3), dtype=np.uint8)

    class EnvStub:
        env = Thor()
        _reset = True
        _current_step = 0
        _max_episode_steps = 20
        _episode_start_time = 0.0
        language_skill_set = [f"action_{i}" for i in range(8)]
        episode_language_instruction = "navigate to the target"
        episode_log = []
        recorded_actions = []
        _last_event = Event()

        def discrete_action_mapper(self, action):
            self.recorded_actions.append(action)

        def measure_success(self):
            return 0.0, 2.5

        def get_env_feedback(self, event):
            return "ok"

        def save_episode_log_per_step(self, flag):
            pass

    stub = EnvStub()
    original_randint = np.random.randint
    np.random.randint = lambda *args, **kwargs: 7  # sentinel for "random fallback"
    try:
        print("\n== EBNavigationEnv.step ==")
        print("source:", path.relative_to(repo))
        print("passed_action | type | sent_to_env | info['action_id']")
        for action in [3, np.int64(3), "3", 3.0, 8, -1]:
            stub.recorded_actions = []
            stub._current_step = 0
            stub.episode_log = []
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                _, _, _, info = fn(stub, action, "test", 1)
            print(
                f"{action!r} | {type(action).__name__} | "
                f"{stub.recorded_actions[-1]!r} | {info['action_id']!r}"
            )

        # Boundary check for the paper-style example: a valid action with no
        # success on the 19th step continues; after the 20th it stops because
        # the step budget is exhausted.
        print("\n== step-boundary check (valid action, no success) ==")
        print("step_ordinal | start_counter | done | info['env_step']")
        for ordinal, start in [(19, 18), (20, 19)]:
            stub.recorded_actions = []
            stub._current_step = start
            stub.episode_log = []
            with contextlib.redirect_stdout(io.StringIO()):
                _, _, done, info = fn(stub, 3, "test", 1)
            print(f"{ordinal} | {start} | {done} | {info['env_step']}")
    finally:
        np.random.randint = original_randint


def load_distances(repo: Path):
    data_dir = repo / "embodiedbench/envs/eb_navigation/datasets"
    distances = []
    print("\n== shipped EB-Navigation datasets ==")
    print("dataset | tasks | min_dist_m | max_dist_m | mean_dist_m")
    for path in sorted(data_dir.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        tasks = payload["tasks"]
        ds = []
        for task in tasks:
            a = task["agentPose"]["position"]
            g = task["target_position"]
            ds.append(math.hypot(a["x"] - g["x"], a["z"] - g["z"]))
        distances.extend(ds)
        print(
            f"{path.name} | {len(tasks)} | {min(ds):.3f} | "
            f"{max(ds):.3f} | {statistics.mean(ds):.3f}"
        )
    print(
        f"TOTAL | {len(distances)} | {min(distances):.3f} | "
        f"{max(distances):.3f} | {statistics.mean(distances):.3f}"
    )
    print("tasks already within the 1.0 m success radius:", sum(d <= 1.0 for d in distances))
    return distances


def free_space_random_walk(distances, repeats_per_task=2000, seed=20261230):
    """Simplified free-space simulation: uniform 8-action random walk, no obstacles.

    State is (x, y, yaw). Target sits on the +x axis at distance d.
    Actions 0-3 translate 0.25 m ahead/back/right/left; actions 4-5 rotate
    +/-90 degrees; actions 6-7 only tilt the camera. Success is checked
    after every action with the same 1.0 m radius used by measure_success().
    No walls or furniture are modelled, and the target is fixed on the +x axis
    while the agent starts at the origin. This is a simulation frequency under
    these particular conditions, not an upper bound on the real benchmark and
    not an estimate of what happens when a model only occasionally produces an
    unusable reply.
    """
    rng = random.Random(seed)
    success_count = 0
    total = len(distances) * repeats_per_task
    for d in distances:
        for _ in range(repeats_per_task):
            x = y = 0.0
            yaw = 0.0
            hit = False
            for _step in range(20):
                a = rng.randrange(8)
                if a == 0:
                    x += 0.25 * math.cos(yaw)
                    y += 0.25 * math.sin(yaw)
                elif a == 1:
                    x -= 0.25 * math.cos(yaw)
                    y -= 0.25 * math.sin(yaw)
                elif a == 2:
                    x += 0.25 * math.sin(yaw)
                    y -= 0.25 * math.cos(yaw)
                elif a == 3:
                    x -= 0.25 * math.sin(yaw)
                    y += 0.25 * math.cos(yaw)
                elif a == 4:
                    yaw -= math.pi / 2
                elif a == 5:
                    yaw += math.pi / 2
                if math.hypot(x - d, y) <= 1.0:
                    hit = True
                    break
            success_count += int(hit)
    return success_count, total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--repo",
        default="./EmbodiedBench",
        help="path to an EmbodiedBench checkout at the pinned commit",
    )
    parser.add_argument("--repeats", type=int, default=2000)
    args = parser.parse_args()
    repo = Path(args.repo).resolve()

    commit = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    print("repo: <path supplied via --repo>")
    print("HEAD:", commit)
    if commit != PINNED_COMMIT:
        print("WARNING: expected pinned commit", PINNED_COMMIT)
    else:
        print("commit matches pinned version")

    verify_planner(repo)
    verify_env_step(repo)
    distances = load_distances(repo)

    hits, total = free_space_random_walk(distances, args.repeats)
    print("\n== simplified free-space fully-random-policy simulation ==")
    print(f"episodes: {total} (5 sets x 60 tasks x {args.repeats} repeats)")
    print("policy: uniform random action each step, 20 steps, no walls/furniture")
    print(f"successes within 1.0 m: {hits}")
    print(f"success rate: {100.0 * hits / total:.4f}%")
    print("note: target on +x axis, agent starts at origin, no walls;")
    print("      this frequency is NOT a real-scene upper bound and does NOT")
    print("      estimate occasional single-step fallbacks in a real model run.")


if __name__ == "__main__":
    main()
