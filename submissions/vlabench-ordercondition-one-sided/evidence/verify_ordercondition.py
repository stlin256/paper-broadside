#!/usr/bin/env python3
"""Executable check of VLABench's one-sided OrderCondition offsets.

Loads the real set_dining_table_series config managers and the real
OrderCondition from a fixed checkout of OpenMOSS/VLABench.  Only numpy is
required; heavy physics/asset imports are stubbed and the positions are the
initial configuration positions produced by the real config managers.

Usage:
    python verify_ordercondition.py --repo ../repo [--n 1000]
"""
import argparse
import ast
import hashlib
import importlib.util
import json
import os
import random
import subprocess
import sys
import types
from types import SimpleNamespace


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def fake_package(name, path=None):
    module = types.ModuleType(name)
    module.__path__ = [path] if path else []
    sys.modules[name] = module
    return module


class AnyXML(dict):
    def __missing__(self, key):
        return ["Entity", "obj/dummy.xml"]


class EntityStub:
    pass


class CompositeTaskStub:
    pass


class PressButtonTaskStub:
    pass


class PrimitiveTaskStub:
    pass


class SkillLibStub:
    pass


def load_real_modules(root):
    vlabench = os.path.join(root, "VLABench")
    os.environ["VLABENCH_ROOT"] = vlabench

    fake_package("VLABench", vlabench)
    fake_package("VLABench.configs", os.path.join(vlabench, "configs"))
    load_module("VLABench.configs", os.path.join(vlabench, "configs", "__init__.py"))

    constant = types.ModuleType("VLABench.configs.constant")
    constant.name2class_xml = AnyXML()
    sys.modules["VLABench.configs.constant"] = constant

    fake_package("VLABench.utils", os.path.join(vlabench, "utils"))
    load_module("VLABench.utils.register", os.path.join(vlabench, "utils", "register.py"))
    utils = types.ModuleType("VLABench.utils.utils")
    utils_path = os.path.join(vlabench, "utils", "utils.py")
    tree = ast.parse(open(utils_path, encoding="utf-8").read())
    fn = next(
        n for n in tree.body
        if isinstance(n, ast.FunctionDef) and n.name == "find_key_by_value"
    )
    exec(compile(ast.Module(body=[fn], type_ignores=[]), utils_path, "exec"), utils.__dict__)
    utils.flatten_list = lambda items: sum((x if isinstance(x, list) else [x] for x in items), [])
    utils.euler_to_quaternion = lambda *a, **k: [1.0, 0.0, 0.0, 0.0]
    utils.distance = lambda a, b: float(((a - b) ** 2).sum()) ** 0.5

    def grid_sample(workspace, grid_size, n_samples, farthest_sample=True):
        min_x, max_x, min_y, max_y, _, _ = workspace
        n_row, n_col = grid_size
        x_step = (max_x - min_x) / n_col
        y_step = (max_y - min_y) / n_row
        pts = [
            (min_x + (j + 0.5) * x_step, min_y + (i + 0.5) * y_step)
            for i in range(n_row)
            for j in range(n_col)
        ]
        if farthest_sample:
            raise NotImplementedError("only the farthest_sample=False branch is needed")
        return random.sample(pts, n_samples)

    utils.grid_sample = grid_sample
    sys.modules["VLABench.utils.utils"] = utils
    skill_lib = types.ModuleType("VLABench.utils.skill_lib")
    skill_lib.SkillLib = SkillLibStub
    sys.modules["VLABench.utils.skill_lib"] = skill_lib

    fake_package("VLABench.tasks", os.path.join(vlabench, "tasks"))
    components = types.ModuleType("VLABench.tasks.components")
    components.Button = type("Button", (), {})
    components.RandomGeom = type("RandomGeom", (), {})
    entity_mod = types.ModuleType("VLABench.tasks.components.entity")
    entity_mod.Entity = EntityStub
    sys.modules["VLABench.tasks.components"] = components
    sys.modules["VLABench.tasks.components.entity"] = entity_mod

    dm_task = types.ModuleType("VLABench.tasks.dm_task")
    sys.modules["VLABench.tasks.dm_task"] = dm_task
    load_module("VLABench.tasks.config_manager", os.path.join(vlabench, "tasks", "config_manager.py"))
    load_module("VLABench.tasks.condition", os.path.join(vlabench, "tasks", "condition.py"))

    fake_package("VLABench.tasks.hierarchical_tasks", os.path.join(vlabench, "tasks", "hierarchical_tasks"))
    fake_package(
        "VLABench.tasks.hierarchical_tasks.primitive",
        os.path.join(vlabench, "tasks", "hierarchical_tasks", "primitive"),
    )
    primitive_base = types.ModuleType("VLABench.tasks.hierarchical_tasks.primitive.base")
    primitive_base.PressButtonTask = PressButtonTaskStub
    primitive_base.PrimitiveTask = PrimitiveTaskStub
    sys.modules["VLABench.tasks.hierarchical_tasks.primitive.base"] = primitive_base

    composite = os.path.join(vlabench, "tasks", "hierarchical_tasks", "composite")
    fake_package("VLABench.tasks.hierarchical_tasks.composite", composite)
    composite_base = types.ModuleType("VLABench.tasks.hierarchical_tasks.composite.base")
    composite_base.CompositeTask = CompositeTaskStub
    sys.modules["VLABench.tasks.hierarchical_tasks.composite.base"] = composite_base

    for modname in [
        "set_dining_table_series",
        "rearrange_book_series",
        "play_math_game",
    ]:
        load_module(
            f"VLABench.tasks.hierarchical_tasks.composite.{modname}",
            os.path.join(composite, modname + ".py"),
        )

    return {
        "set_dining": sys.modules["VLABench.tasks.hierarchical_tasks.composite.set_dining_table_series"],
        "book": sys.modules["VLABench.tasks.hierarchical_tasks.composite.rearrange_book_series"],
        "math": sys.modules["VLABench.tasks.hierarchical_tasks.composite.play_math_game"],
        "condition": sys.modules["VLABench.tasks.condition"],
    }


class FakeEntity(EntityStub):
    def __init__(self, name, pos):
        self.name = name
        self.pos = [float(x) for x in pos]
        self.mjcf_model = SimpleNamespace(worldbody=SimpleNamespace(name=name))


class FakePhysics:
    def __init__(self, positions):
        self.positions = positions

    def bind(self, worldbody):
        return SimpleNamespace(xpos=list(self.positions[worldbody.name]))


def build_order_condition(mods, config, positions, cond_key="order"):
    condition_mod = mods["condition"]
    spec = dict(config["task"]["conditions"][cond_key])
    names = list(spec["entities"])
    entities = [FakeEntity(n, positions[n]) for n in names]
    kwargs = {k: v for k, v in spec.items() if k != "entities"}
    cond = condition_mod.OrderCondition(entities=entities, **kwargs)
    physics = FakePhysics(positions)
    return cond, entities, physics


def extract_set_dining_positions(config):
    positions = {}
    for comp in config["task"]["components"]:
        cpos = comp.get("position", [0, 0, 0])
        for sub in comp.get("subentities", []) or []:
            spos = sub.get("position", [0, 0, 0])
            positions[sub["name"]] = [cpos[i] + spos[i] for i in range(3)]
    return positions


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="../repo")
    ap.add_argument("--n", type=int, default=1000)
    args = ap.parse_args()
    root = os.path.abspath(args.repo)

    mods = load_real_modules(root)
    cond_mod = mods["condition"]
    set_dining = mods["set_dining"]

    commit = subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip()
    print("commit:", commit)
    print("commit info:", subprocess.check_output(["git", "-C", root, "log", "-1", "--format=%cI %s"], text=True).strip())
    for rel in [
        "VLABench/tasks/condition.py",
        "VLABench/tasks/hierarchical_tasks/composite/set_dining_table_series.py",
        "VLABench/tasks/hierarchical_tasks/composite/rearrange_book_series.py",
        "VLABench/tasks/hierarchical_tasks/composite/play_math_game.py",
        "VLABench/tasks/config_manager.py",
        "VLABench/tasks/dm_task.py",
    ]:
        print("sha256", rel, sha256_file(os.path.join(root, rel)))
    print()

    # ---------------- set_dining_chopstick / set_dining_table initial layouts
    stats = {}
    for task_name, cls_name, condition_key in [
        ("set_dining_chopstick", "SetDiningTableChopstickConfigManager", "set_dining_chopstick"),
        ("set_dining_table", "SetDiningTableConfigManager", "set_dining_table"),
    ]:
        cls = getattr(set_dining, cls_name)
        rows = []
        for seed in range(args.n):
            random.seed(seed)
            mgr = cls(task_name)
            config = mgr.get_seen_task_config()
            positions = extract_set_dining_positions(config)
            cond, entities, physics = build_order_condition(mods, config, positions)
            met = cond.is_met(physics)
            rows.append((seed, met, positions, config["task"]["conditions"]))
        true_rows = [r for r in rows if r[1]]
        stats[task_name] = len(true_rows)
        print(f"=== {task_name}: initial OrderCondition true {len(true_rows)}/{len(rows)} ({100.0*len(true_rows)/len(rows):.2f}%) ===")
        print("  condition spec:", rows[0][3])
        print("  first true seed:", true_rows[0][0] if true_rows else None)
        if true_rows:
            print("  first true positions:", {k: [round(x, 4) for x in v] for k, v in true_rows[0][2].items()})
        false_rows = [r for r in rows if not r[1]]
        if false_rows:
            print("  first false seed:", false_rows[0][0])
            print("  first false positions:", {k: [round(x, 4) for x in v] for k, v in false_rows[0][2].items()})
        # breakdown of the two axis checks for the third axis only
        print()

    # Example config details for seed 0 / control seed
    random.seed(0)
    mgr = set_dining.SetDiningTableChopstickConfigManager("set_dining_chopstick")
    cfg0 = mgr.get_seen_task_config()
    pos0 = extract_set_dining_positions(cfg0)
    print("seed 0 set_dining_chopstick positions:", {k: [round(x, 4) for x in v] for k, v in pos0.items()})
    print("seed 0 conditions:", json.dumps(cfg0["task"]["conditions"], ensure_ascii=False))

    # ---------------- set_dining_table wrong-direction counterexamples
    print()
    print("=== set_dining_table OrderCondition with stub coordinates (offset=0.1, axis=[0]) ===")
    spec = dict(stats)  # keep linter quiet; not used
    base = {"knife": [-0.2, 0.0, 0.84], "plate": [0.0, 0.0, 0.84], "fork": [0.2, 0.0, 0.84]}
    cases = {
        "normal_all_on_table": {"knife": [-0.2, 0.0, 0.84], "plate": [0.0, 0.0, 0.84], "fork": [0.2, 0.0, 0.84]},
        "fork_0.5m_above": {"knife": [-0.2, 0.0, 0.84], "plate": [0.0, 0.0, 0.84], "fork": [0.2, 0.0, 1.34]},
        "fork_0.5m_below": {"knife": [-0.2, 0.0, 0.84], "plate": [0.0, 0.0, 0.84], "fork": [0.2, 0.0, 0.34]},
        "fork_0.5m_behind": {"knife": [-0.2, 0.0, 0.84], "plate": [0.0, 0.0, 0.84], "fork": [0.2, 0.5, 0.84]},
        "fork_0.5m_in_front": {"knife": [-0.2, 0.0, 0.84], "plate": [0.0, 0.0, 0.84], "fork": [0.2, -0.5, 0.84]},
        "knife_0.5m_in_front": {"knife": [-0.2, -0.5, 0.84], "plate": [0.0, 0.0, 0.84], "fork": [0.2, 0.0, 0.84]},
        "knife_0.5m_behind": {"knife": [-0.2, 0.5, 0.84], "plate": [0.0, 0.0, 0.84], "fork": [0.2, 0.0, 0.84]},
    }
    cfg_for_shape = cfg0  # entities order is the same for set_dining_table variants
    for name, positions in cases.items():
        cond = cond_mod.OrderCondition(
            entities=[FakeEntity(n, positions[n]) for n in ["knife", "plate", "fork"]],
            axis=[0],
            offset=0.1,
        )
        print(f"  {name}: success={cond.is_met(FakePhysics(positions))} positions={positions}")

    # ---------------- book_rearrange and play_math_game: order-only check
    print()
    print("=== book_rearrange / play_math_game order-only initial check ===")
    print("(both also have a `contain` condition; container key-site geometry is not in the repo assets,")
    print(" so the full initial condition cannot be evaluated without downloading assets)")
    for label, cls_name, kwargs, task_name in [
        ("book_rearrange", "BookRearrangeConfigManager", {}, "book_rearrange"),
        ("play_math_game", "MathGameConfigManager", {}, "play_math_game"),
    ]:
        module = mods["book"] if label == "book_rearrange" else mods["math"]
        cls = getattr(module, cls_name)
        order_true = 0
        rows = []
        for seed in range(args.n):
            random.seed(seed)
            mgr = cls(task_name)
            config = mgr.get_seen_task_config()
            positions = {}
            for comp in config["task"]["components"]:
                if comp["class"] == "Entity":
                    continue
            # book: target entities are top-level components; math: digit cubes are top-level
            for comp in config["task"]["components"]:
                nm = comp.get("name")
                if nm in (None, "table") or comp.get("subentities"):
                    continue
                positions[nm] = list(comp.get("position", [0, 0, 0]))
            spec = config["task"]["conditions"]["order"]
            names = spec["entities"]
            missing = [n for n in names if n not in positions]
            if missing:
                rows.append((seed, None, missing, config["task"]["conditions"]))
                continue
            cond = cond_mod.OrderCondition(
                entities=[FakeEntity(n, positions[n]) for n in names],
                axis=spec.get("axis", [0]),
                offset=spec.get("offset", 0.1),
            )
            met = cond.is_met(FakePhysics(positions))
            if met:
                order_true += 1
            rows.append((seed, met, positions, config["task"]["conditions"]))
        print(f"--- {label}: order-only true {order_true}/{args.n} ({100.0*order_true/args.n:.2f}%) ---")
        missing_rows = [r for r in rows if r[1] is None]
        if missing_rows:
            print("  seeds with a referenced entity not found as top-level component:", len(missing_rows),
                  "example:", missing_rows[0][0], missing_rows[0][2])
        print("  conditions keys:", list(rows[0][3].keys()))
        print("  order spec:", rows[0][3].get("order"))
        if label == "book_rearrange":
            print("  note: target entities are substrings? example positions:",
                  {k: [round(x, 3) for x in v] for k, v in list((rows[0][2] or {}).items())[:4]})
        else:
            print("  example target names:", rows[0][3].get("order", {}).get("entities"))
    print()
    print("=== initial-condition summary ===")
    print(json.dumps({k: {"true": v, "n": args.n} for k, v in stats.items()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
