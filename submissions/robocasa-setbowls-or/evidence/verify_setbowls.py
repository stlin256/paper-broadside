#!/usr/bin/env python3
"""Reproduce the RoboCasa v0.2 SetBowlsForSoup success-check asymmetry.

This script reads the task file and object_utils.py from git objects at a fixed
commit, checks their SHA-256, loads the real module code with lightweight
import stubs, and calls the real SetBowlsForSoup._check_success() on a fake
simulator state.  It does not run MuJoCo or any policy.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import subprocess
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import numpy as np

V02 = {
    "label": "v0.2",
    "commit": "756598a5be52e052339bb2d957426e39015c2afb",
    "task_path": "robocasa/environments/kitchen/multi_stage/setting_the_table/set_bowls_for_soup.py",
    "task_sha256": "dac7bc323fa2600c91b52584eb2a0da564aa7bfc5e732e6af1383584770b3506",
    "utils_path": "robocasa/utils/object_utils.py",
    "utils_sha256": "744f8429d88cee5f47b21ed6c89a103141c475ac4f887b6ee27439a1648a28f1",
    "buggy_snippet": "bowl1_on_plate2 or bowl2_on_plate1",
}
FIXED = {
    "label": "fixed",
    "commit": "8471065f52d088a0070d310c0d6ed599d099089e",
    "task_path": "robocasa/environments/kitchen/composite/setting_the_table/set_bowls_for_soup.py",
    "task_sha256": "a4bb8f848ea4975253c7bb5eb881c6778261e75e79c5912c48abc5dfa52ec4e0",
    "utils_path": "robocasa/utils/object_utils.py",
    "utils_sha256": "3a7ddb8ba503c5f397baa1513b7b5f370c3c3b2a6a67fa723e83c9472c58af4a",
    "buggy_snippet": "bowl1_on_plate2 and bowl2_on_plate1",
}


def git_out(repo: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(repo), *args])


def read_fixed(repo: Path, spec: dict) -> tuple[bytes, bytes]:
    head = git_out(repo, "rev-parse", "HEAD").decode().strip()
    if head != spec["commit"]:
        raise SystemExit(
            f"{spec['label']}: repo HEAD is {head}, expected {spec['commit']}"
        )
    task = git_out(repo, "show", f"{spec['commit']}:{spec['task_path']}")
    utils = git_out(repo, "show", f"{spec['commit']}:{spec['utils_path']}")
    for name, data, expected in [
        ("task", task, spec["task_sha256"]),
        ("object_utils", utils, spec["utils_sha256"]),
    ]:
        got = hashlib.sha256(data).hexdigest()
        if got != expected:
            raise SystemExit(f"{spec['label']} {name}: sha256 {got} != {expected}")
    return task, utils


def stub_packages() -> None:
    for name in [
        "robosuite",
        "robosuite.utils",
        "robosuite.utils.transform_utils",
        "robosuite.utils.mjcf_utils",
        "robocasa",
        "robocasa.models",
        "robocasa.models.objects",
        "robocasa.models.objects.objects",
        "robocasa.environments",
        "robocasa.environments.kitchen",
        "robocasa.environments.kitchen.kitchen",
        "mujoco",
    ]:
        mod = types.ModuleType(name)
        mod.__path__ = []
        sys.modules[name] = mod
    tu = sys.modules["robosuite.utils.transform_utils"]
    tu.convert_quat = lambda q, to=None: q
    mj = sys.modules["robosuite.utils.mjcf_utils"]
    mj.array_to_string = lambda *a, **k: ""
    mj.string_to_array = lambda *a, **k: np.zeros(3)
    mj.xml_path_completion = lambda *a, **k: ""

    class MJCFObject:  # only needed to satisfy an isinstance check we never hit
        pass

    sys.modules["robocasa.models.objects.objects"].MJCFObject = MJCFObject


def load_module_from_source(name: str, source: bytes):
    mod = types.ModuleType(name)
    mod.__file__ = f"<{name}>"
    sys.modules[name] = mod
    code = compile(source, f"<{name}>", "exec")
    exec(code, mod.__dict__)
    return mod


def load_task(repo: Path, spec: dict, label: str):
    """Return the real task class from the fixed commit's source."""
    task_src, utils_src = read_fixed(repo, spec)
    stub_packages()
    # Load the real object_utils.py from the same commit.
    ou = load_module_from_source(f"robocasa_object_utils_{label}", utils_src)
    # The task module uses `from robocasa.environments.kitchen.kitchen import *`.
    # Provide only the names needed at import/class-definition time; the method
    # under test is executed from the real source below.
    kitchen_stub = sys.modules["robocasa.environments.kitchen.kitchen"]
    kitchen_stub.OU = ou
    kitchen_stub.np = np

    class Kitchen:
        DINING_COUNTER_EXCLUDED_LAYOUTS = ()
        DOUBLE_CAB_EXCLUDED_LAYOUTS = ()

        def __init__(self, *args, **kwargs):
            pass

    kitchen_stub.Kitchen = Kitchen
    kitchen_stub.FixtureType = SimpleNamespace(
        DOOR_TOP_HINGE_DOUBLE="DOOR_TOP_HINGE_DOUBLE",
        CABINET_DOUBLE_DOOR="CABINET_DOUBLE_DOOR",
    )
    task_mod = load_module_from_source(f"task_{label}", task_src)
    return task_mod.SetBowlsForSoup, task_mod, ou


class FakeObj:
    def __init__(self, name: str, horizontal_radius: float = 0.05):
        self.name = name
        self.horizontal_radius = horizontal_radius


class FakeSimData:
    def __init__(self, body_xpos, site_xpos):
        self.body_xpos = body_xpos
        self.site_xpos = site_xpos


class FakeSim:
    def __init__(self, body_xpos, site_xpos):
        self.data = FakeSimData(body_xpos, site_xpos)


class FakeEnv:
    def __init__(self, cls, gripper_xyz=(5.0, 5.0, 5.0)):
        self.objects = {
            "plate1": FakeObj("plate1", 0.15),
            "plate2": FakeObj("plate2", 0.15),
            "bowl1": FakeObj("bowl1"),
            "bowl2": FakeObj("bowl2"),
        }
        self.obj_body_id = {name: i for i, name in enumerate(self.objects)}
        self.sim = FakeSim(np.zeros((4, 3)), np.array([gripper_xyz]))

        class Robot:
            eef_site_id = {"right": 0}

        self.robots = [Robot()]
        self.contact_pairs = set()
        # Bind the real method and a fake contact predicate.
        self._check_success = cls._check_success.__get__(self, cls)

    def check_contact(self, obj, other):
        return frozenset((obj.name, other.name)) in self.contact_pairs

    def place(self, bowl1, bowl2):
        """bowl state is 'cab', 'plate1' or 'plate2'."""
        xy = {
            "cab": (0.0, 3.0, 0.8),
            "plate1": (1.0, 0.0, 0.8),
            "plate2": (-1.0, 0.0, 0.8),
        }
        pos = self.sim.data.body_xpos
        pos[self.obj_body_id["plate1"]] = (1.0, 0.0, 0.8)
        pos[self.obj_body_id["plate2"]] = (-1.0, 0.0, 0.8)
        pos[self.obj_body_id["bowl1"]] = xy[bowl1]
        pos[self.obj_body_id["bowl2"]] = xy[bowl2]
        self.contact_pairs = set()
        for bowl, state in [("bowl1", bowl1), ("bowl2", bowl2)]:
            if state in ("plate1", "plate2"):
                self.contact_pairs.add(frozenset((bowl, state)))


def evaluate(cls, label: str):
    env = FakeEnv(cls)
    states = ["cab", "plate1", "plate2"]
    rows = []
    for b1 in states:
        for b2 in states:
            env.place(b1, b2)
            # Use the same real helpers as the evaluator for the intended rule.
            ou = sys.modules[f"robocasa_object_utils_{label}"]
            b1p1 = bool(ou.check_obj_in_receptacle(env, "bowl1", "plate1"))
            b1p2 = bool(ou.check_obj_in_receptacle(env, "bowl1", "plate2"))
            b2p1 = bool(ou.check_obj_in_receptacle(env, "bowl2", "plate1"))
            b2p2 = bool(ou.check_obj_in_receptacle(env, "bowl2", "plate2"))
            actual = bool(env._check_success())
            intended = (b1p1 and b2p2) or (b1p2 and b2p1)
            rows.append((b1, b2, actual, intended))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, type=Path, help="v0.2 checkout")
    ap.add_argument("--fixed-repo", type=Path, help="optional current-main checkout")
    args = ap.parse_args()

    print(f"python {sys.version.split()[0]}; numpy {np.__version__}")
    rows = []
    for spec, repo, label in [(V02, args.repo, "v02")]:
        cls, mod, ou = load_task(repo, spec, label)
        print(f"\n== {spec['label']} ==")
        print(f"commit {spec['commit']}")
        print(f"task   {spec['task_path']} sha256 {spec['task_sha256']}")
        print(f"utils  {spec['utils_path']} sha256 {spec['utils_sha256']}")
        print(
            "condition: bowls_set = (bowl1_on_plate1 and bowl2_on_plate2) or "
            "(bowl1_on_plate2 or bowl2_on_plate1)"
        )
        print("truth table (bowl1, bowl2, actual_success, intended_two_plates)")
        rows = evaluate(cls, label)
        for b1, b2, actual, intended in rows:
            print(f"  {b1:6s} {b2:6s} actual={actual!s:5s} intended={intended!s:5s}"
                  + ("  <-- mismatch" if actual != intended else ""))
        actual_true = sum(r[2] for r in rows)
        intended_true = sum(r[3] for r in rows)
        fp = sum((r[2] and not r[3]) for r in rows)
        fn = sum((not r[2] and r[3]) for r in rows)
        print(f"actual true {actual_true}/9; intended true {intended_true}/9; "
              f"false positives {fp}; false negatives {fn}")
        ce = next(r for r in rows if r[0] == "plate1" and r[1] == "plate1")
        print("specific counterexample: bowl1=plate1, bowl2=plate1 "
              "(both bowls on one plate, plate2 empty) -> "
              f"actual={ce[2]}, intended={ce[3]}")
        assert (actual_true, intended_true, fp, fn) == (6, 2, 4, 0), rows

    if args.fixed_repo:
        spec = FIXED
        cls, mod, ou = load_task(args.fixed_repo, spec, "fixed")
        print(f"\n== {spec['label']} ==")
        print(f"commit {spec['commit']}")
        print(f"task   {spec['task_path']} sha256 {spec['task_sha256']}")
        print(f"utils  {spec['utils_path']} sha256 {spec['utils_sha256']}")
        print(
            "condition: bowls_set = (bowl1_on_plate1 and bowl2_on_plate2) or "
            "(bowl1_on_plate2 and bowl2_on_plate1)"
        )
        rows = evaluate(cls, "fixed")
        actual_true = sum(r[2] for r in rows)
        intended_true = sum(r[3] for r in rows)
        fp = sum((r[2] and not r[3]) for r in rows)
        fn = sum((not r[2] and r[3]) for r in rows)
        print(f"truth-table mismatches vs intended: {fp + fn}/9; "
              f"actual true {actual_true}/9; intended true {intended_true}/9")
        assert (fp, fn, actual_true, intended_true) == (0, 0, 2, 2), rows


if __name__ == "__main__":
    main()
