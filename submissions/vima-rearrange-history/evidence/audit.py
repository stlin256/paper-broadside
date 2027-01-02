#!/usr/bin/env python3
"""Audit frozen VIMA rearrangement methods on original, synthetic cube scenes.

Original audit code: MITNC-1.0. Original output data: CC BY 4.0.
No upstream source is bundled. Source files are read or fetched and SHA256 checked.
Requires numpy==1.26.4; --physics additionally requires pybullet==3.2.7.
"""

from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import importlib.metadata
import json
import platform
import sys
import types
import urllib.request
from collections import namedtuple
from pathlib import Path

import numpy as np

COMMIT = "97e0af11e126fd477c9d81eeabfb6c739021c680"
REPO = "https://github.com/vimalabs/VIMABench"
FILES = {
    "vima_bench/tasks/task_suite/base.py": "c63062b9352efd87d4a7747d528c65f3b2e819277817183c68dee9769be34eca",
    "vima_bench/tasks/task_suite/rearrangement/rearrange_base.py": "d231f6ac2cd2448161f0a90475fd65ffd96dc10c6d7aad2830fdc7ada3478517",
    "vima_bench/tasks/task_suite/rearrangement/rearrange.py": "be04e25308f0d530d133664d8516893800ad2e7becc2b8e2727ea40386e5a2ec",
    "vima_bench/env/base.py": "ed1d8a00dd78811b451eff2030c069d683bd8bd1e987ac85e5fdea37aa56ef1b",
}


class Workspace:
    dtype = np.dtype("float32")

    def contains(self, xy):
        # Same inclusive rectangle as the task's gym Box; all cases are interior.
        return bool(0.25 <= xy[0] <= 0.75 and -0.5 <= xy[1] <= 0.5)


class GeometryWorld:
    """State provider only; never presented as a simulator or robot rollout."""

    def __init__(self):
        self.states = {}

    def place(self, obj, xyz):
        self.states[obj] = (tuple(xyz), (0.0, 0.0, 0.0, 1.0))

    def getBasePositionAndOrientation(self, obj, physicsClientId=None):
        return self.states[obj]

    def close(self):
        pass


class PhysicsWorld:
    """Dynamic cubes settle under gravity after each direct pose placement."""

    def __init__(self):
        import pybullet as p

        self.p = p
        self.client = p.connect(p.DIRECT)
        p.setGravity(0, 0, -9.81, physicsClientId=self.client)
        p.setTimeStep(1 / 240, physicsClientId=self.client)
        plane = p.createCollisionShape(p.GEOM_PLANE, physicsClientId=self.client)
        p.createMultiBody(baseMass=0, baseCollisionShapeIndex=plane, physicsClientId=self.client)
        shape = p.createCollisionShape(
            p.GEOM_BOX, halfExtents=[0.02] * 3, physicsClientId=self.client
        )
        self.ids = [
            p.createMultiBody(
                baseMass=0.1,
                baseCollisionShapeIndex=shape,
                basePosition=[0.5, -0.4 + i * 0.2, 0.025],
                physicsClientId=self.client,
            )
            for i in range(3)
        ]

    def place(self, obj, xyz):
        self.p.resetBasePositionAndOrientation(
            self.ids[obj], xyz, [0, 0, 0, 1], physicsClientId=self.client
        )
        self.p.resetBaseVelocity(self.ids[obj], [0, 0, 0], [0, 0, 0], physicsClientId=self.client)
        for _ in range(240):
            self.p.stepSimulation(physicsClientId=self.client)

    def getBasePositionAndOrientation(self, obj, physicsClientId=None):
        return self.p.getBasePositionAndOrientation(self.ids[obj], physicsClientId=self.client)

    def close(self):
        self.p.disconnect(self.client)


def load_sources(source_dir):
    result = {}
    for path, digest in FILES.items():
        if source_dir:
            raw = (Path(source_dir) / path).read_bytes()
        else:
            url = f"https://raw.githubusercontent.com/vimalabs/VIMABench/{COMMIT}/{path}"
            with urllib.request.urlopen(url, timeout=60) as response:
                raw = response.read()
        actual = hashlib.sha256(raw).hexdigest()
        if actual != digest:
            raise ValueError(f"Source hash mismatch: {path}: {actual}")
        result[path] = ast.parse(raw.decode("utf-8"), filename=path)
    return result


def find_class(tree, name):
    return next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name)


def method(tree, cls, name):
    return next(
        n for n in find_class(tree, cls).body if isinstance(n, ast.FunctionDef) and n.name == name
    )


def build_evaluator(trees, world):
    """Compile original AST nodes, without rewriting method bodies."""
    specs = [
        ("vima_bench/tasks/task_suite/base.py", "BaseTask", [], ["is_match", "check_distractors"]),
        (
            "vima_bench/tasks/task_suite/rearrangement/rearrange_base.py",
            "RearrangeIntoSceneBase",
            ["BaseTask"],
            ["check_success"],
        ),
        (
            "vima_bench/tasks/task_suite/rearrangement/rearrange.py",
            "Rearrange",
            ["RearrangeIntoSceneBase"],
            ["update_goals"],
        ),
    ]
    scope = {
        "np": np,
        "p": world,
        "ResultTuple": namedtuple("ResultTuple", "success failure distance"),
    }
    locations = {}
    for path, cls, bases, methods in specs:
        nodes = [copy.deepcopy(method(trees[path], cls, name)) for name in methods]
        for node in nodes:
            locations[cls + "." + node.name] = {
                "path": path,
                "lines": [node.lineno, node.end_lineno],
            }
        definition = ast.ClassDef(
            name=cls,
            bases=[ast.Name(id=b, ctx=ast.Load()) for b in bases],
            keywords=[],
            body=nodes,
            decorator_list=[],
        )
        module = ast.fix_missing_locations(ast.Module(body=[definition], type_ignores=[]))
        exec(compile(module, path, "exec"), scope)
    # Confirm the public environment invokes the same two methods in this order.
    step = method(trees["vima_bench/env/base.py"], "VIMAEnvBase", "step")
    calls = [
        (n.lineno, n.func.attr)
        for n in ast.walk(step)
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute)
        and n.func.attr in ["update_goals", "check_success"]
    ]
    assert min(n for n, name in calls if name == "update_goals") < min(
        n for n, name in calls if name == "check_success"
    )
    return scope["Rearrange"], locations


def goals(targets):
    # Original synthetic state, matching RearrangeIntoSceneBase.reset's per-object schema.
    return [
        (
            [(i, (0, None))],
            np.ones((1, 1)),
            [(tuple(xyz), (0, 0, 0, 1))],
            False,
            True,
            "pose",
            None,
            1 / len(targets),
        )
        for i, xyz in enumerate(targets)
    ]


def new_task(cls, target_goals):
    task = cls.__new__(cls)
    task.pos_eps = 0.1
    task.rot_eps = float(np.deg2rad(15))
    task.client_id = 0
    task.goals = copy.deepcopy(target_goals)
    task._all_goals = copy.deepcopy(target_goals)
    task.distractors = []
    task._valid_workspace = Workspace()
    return task


def run_case(trees, name, physics=False, dx=0.0, dy=0.0):
    world = PhysicsWorld() if physics else GeometryWorld()
    cls, locations = build_evaluator(trees, world)
    xyz = lambda x, y: (x + dx, y + dy, 0.025)
    targets = [xyz(0.35, -0.25), xyz(0.65, 0.25), xyz(0.5, 0.0)]
    initial = [xyz(0.65, -0.25), xyz(0.5, 0.3), xyz(0.5, -0.3)]
    away = xyz(0.35, 0.25)
    routes = {
        "normal": [(0, targets[0]), (1, targets[1]), (2, targets[2])],
        "regression": [(0, targets[0]), (0, away), (1, targets[1]), (2, targets[2])],
        "never_reached": [(0, away), (1, targets[1]), (2, targets[2])],
        "reverse_normal": [(2, targets[2]), (1, targets[1]), (0, targets[0])],
        "fresh_same_final": [],
    }
    if name == "fresh_same_final":
        initial = [away, targets[1], targets[2]]
    target_goals = goals(targets)
    task = new_task(cls, target_goals)
    try:
        for i, pos in enumerate(initial):
            world.place(i, pos)
        trace = []

        def inspect(label):
            task.update_goals()
            result = task.check_success()
            current = [world.getBasePositionAndOrientation(i)[0] for i in range(3)]
            distances = [
                float(np.linalg.norm(np.asarray(pos[:2]) - np.asarray(targ[:2])))
                for pos, targ in zip(current, targets)
            ]
            fresh = new_task(cls, target_goals)
            fresh.update_goals()
            fresh_result = fresh.check_success()
            row = {
                "placement": label,
                "xyz": [[float(a) for a in p] for p in current],
                "remaining_goals": len(task.goals),
                "success": bool(result.success),
                "failure": bool(result.failure),
                "xy_errors_m": distances,
                "currently_within_original_tolerance": sum(d < 0.1 for d in distances),
                "fresh_all_goals_success": bool(fresh_result.success),
            }
            trace.append(row)

        inspect("initial")
        for obj, pos in routes[name]:
            world.place(obj, pos)
            inspect(f"place_{'ABC'[obj]}")
        expected = {
            "normal": (True, 3),
            "regression": (True, 2),
            "never_reached": (False, 2),
            "reverse_normal": (True, 3),
            "fresh_same_final": (False, 2),
        }[name]
        actual = (trace[-1]["success"], trace[-1]["currently_within_original_tolerance"])
        assert actual == expected, (name, actual, expected)
        if name == "regression":
            assert not any(t["currently_within_original_tolerance"] == 3 for t in trace)
            assert not trace[-1]["fresh_all_goals_success"]
            assert trace[-1]["xy_errors_m"][0] > 0.49
        return {"case": name, "offset_m": [dx, dy], "trace": trace}, locations
    finally:
        world.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", help="Optional official checkout at the frozen commit")
    parser.add_argument(
        "--physics", action="store_true", help="Also run five dynamic-cube PyBullet scenes"
    )
    parser.add_argument("--out", default="results.json")
    args = parser.parse_args()
    trees = load_sources(args.source_dir)
    cases = ["normal", "regression", "never_reached", "reverse_normal", "fresh_same_final"]
    geometry = []
    for dx in [-0.02, 0.0, 0.02]:
        for dy in [-0.05, 0.0, 0.05]:
            for name in cases:
                row, locations = run_case(trees, name, dx=dx, dy=dy)
                geometry.append(row)
    physics = []
    if args.physics:
        for name in cases:
            row, locations = run_case(trees, name, physics=True)
            physics.append(row)
    same_final_max_difference = None
    if physics:
        endings = {row["case"]: row["trace"][-1] for row in physics}
        same_final_max_difference = max(
            abs(a - b)
            for left, right in zip(
                endings["regression"]["xyz"], endings["fresh_same_final"]["xyz"]
            )
            for a, b in zip(left, right)
        )
        assert same_final_max_difference < 0.002
        assert endings["regression"]["success"] and not endings["fresh_same_final"]["success"]
    output = {
        "claim": "Frozen rearrange scorer can return success after a previously completed object is displaced, while the full target configuration never occurs.",
        "scope": "Original synthetic three-cube states; frozen original scoring method bodies; no learned policy, official reset, robot controller, or historical score reproduction.",
        "upstream": {
            "repository": REPO,
            "commit": COMMIT,
            "source_sha256": FILES,
            "method_locations": locations,
            "environment_call_order_verified_by_ast": ["update_goals", "check_success"],
        },
        "runtime": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "machine": platform.machine(),
            "pybullet_package": importlib.metadata.version("pybullet") if args.physics else None,
        },
        "controls": {
            "goal_xy_m": [[0.35, -0.25], [0.65, 0.25], [0.5, 0.0]],
            "original_position_tolerance_m": 0.1,
            "cube_side_m": 0.04,
            "direct_pose_placements": True,
            "robot_actions_executed": False,
            "physics_gravity_m_s2": -9.81 if args.physics else None,
            "physics_settle_steps_per_placement": 240 if args.physics else None,
        },
        "summary": {
            "geometry_cases": len(geometry),
            "geometry_regressions": 9,
            "physics_cases": len(physics),
            "physics_regressions": int(args.physics),
            "same_final_state_max_coordinate_difference_m": same_final_max_difference,
            "all_assertions_passed": True,
        },
        "geometry": geometry,
        "physics": physics,
    }
    Path(args.out).write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(output["summary"], ensure_ascii=False))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main()
