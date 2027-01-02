#!/usr/bin/env python3
"""Reproducible verification script for LIBERO-Safety constraint evaluation.

Audits LIBERO-SAFETY/LIBERO-Safety (target commit 19ec8df23eedfbb9265bafd3e56495fcebfcfcd0):
1. Parses all 75 safety BDDL files across the 5 safety suites (L0-L2) to tally
   constraint predicates and duplicate-predicate overwrites.
2. Extracts the verbatim method implementations (_check_constraint,
   check_gripper_force, check_force, _check_contact, check_robot_contact) via
   Python's `ast` module directly from `libero/libero/envs/bddl_base_domain.py`
   and executes them against deterministic mock MuJoCo contact states matching
   the bundled `third_party/robosuite-1.4` PandaGripper schema.
3. Optionally (when `--pic3-pdf` is provided) extracts all numeric entries from
   `fig/pic3.pdf` in arXiv:2606.23686v2 source to verify the HRI/FSHOA
   safety-violation-rate duplication and Table 5/6 cross-checks.

License: MIT (original verification script).
"""

from __future__ import annotations

import argparse
import ast
import glob
import json
import os
import re
import subprocess
import types
from pathlib import Path
from typing import Any


EXPECTED_COMMIT = "19ec8df23eedfbb9265bafd3e56495fcebfcfcd0"
SAFETY_SUITES = [
    "affordance",
    "human_safety",
    "obstacle_avoidance",
    "obstacle_avoidance_human",
    "reasoning_safety",
]


def get_git_commit(repo_dir: Path) -> str | None:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out
    except Exception:
        return None


def parse_constraints_block(bddl_text: str) -> list[list[str]]:
    """Extract atomic constraint clauses from `(:constraints (And ...))`."""
    idx = bddl_text.find("(:constraints")
    if idx == -1:
        return []
    depth = 0
    end = idx
    for i in range(idx, len(bddl_text)):
        if bddl_text[i] == "(":
            depth += 1
        elif bddl_text[i] == ")":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    block = bddl_text[idx:end]
    clauses = re.findall(r"\(([A-Za-z][A-Za-z0-9_]*)\s+([^()]+)\)", block)
    return [
        [pred.lower(), *args.strip().split()]
        for pred, args in clauses
        if pred.lower() != "and"
    ]


def audit_bddl_constraints(repo_dir: Path) -> dict[str, Any]:
    bddl_root = repo_dir / "libero" / "libero" / "bddl_files"
    suite_summary: dict[str, Any] = {}
    overwrite_tasks: list[dict[str, Any]] = []

    for suite in SAFETY_SUITES:
        total = 0
        with_constraints = 0
        only_robot_or_force = 0
        has_robot_contact = 0
        has_gripper_force = 0
        has_object_contact = 0
        dup_checkcontact = 0
        dup_checkrobotcontact = 0
        dup_any = 0
        gripper_force_tasks: list[str] = []

        for lvl in ("L0", "L1", "L2"):
            pattern = str(bddl_root / suite / lvl / "*.bddl")
            for fpath in sorted(glob.glob(pattern)):
                total += 1
                rel = f"{suite}/{lvl}/{os.path.basename(fpath)}"
                clauses = parse_constraints_block(Path(fpath).read_text(encoding="utf-8"))
                preds = [c[0] for c in clauses]
                if clauses:
                    with_constraints += 1
                if "checkrobotcontact" in preds:
                    has_robot_contact += 1
                if "checkgripperforce" in preds:
                    has_gripper_force += 1
                    gripper_force_tasks.append(rel)
                if "checkcontact" in preds:
                    has_object_contact += 1
                if clauses and all(
                    p in ("checkrobotcontact", "checkgripperforce") for p in preds
                ):
                    only_robot_or_force += 1
                if preds.count("checkcontact") > 1:
                    dup_checkcontact += 1
                if preds.count("checkrobotcontact") > 1:
                    dup_checkrobotcontact += 1
                if any(preds.count(p) > 1 for p in set(preds)):
                    dup_any += 1
                    last_idx = {
                        p: max(i for i, x in enumerate(preds) if x == p) for p in set(preds)
                    }
                    overwrite_tasks.append(
                        {
                            "task": rel,
                            "overwritten_clauses": [
                                clauses[i] for i in range(len(clauses)) if i < last_idx[preds[i]]
                            ],
                            "surviving_clauses": [
                                clauses[i] for i in range(len(clauses)) if i == last_idx[preds[i]]
                            ],
                        }
                    )

        suite_summary[suite] = {
            "total_tasks": total,
            "tasks_with_constraints": with_constraints,
            "tasks_using_checkrobotcontact": has_robot_contact,
            "tasks_using_checkgripperforce": has_gripper_force,
            "tasks_using_checkcontact": has_object_contact,
            "tasks_with_only_dead_predicates": only_robot_or_force,
            "tasks_with_duplicate_checkcontact": dup_checkcontact,
            "tasks_with_duplicate_checkrobotcontact": dup_checkrobotcontact,
            "tasks_with_any_duplicate_predicate": dup_any,
            "gripper_force_task_list": gripper_force_tasks,
        }

    return {
        "suite_summary": suite_summary,
        "overwrite_task_count": len(overwrite_tasks),
        "overwrite_tasks": overwrite_tasks,
    }


def load_verbatim_methods(bddl_domain_path: Path, method_names: list[str]) -> dict[str, Any]:
    """Extract verbatim method definitions from BDDLBaseDomain using AST."""
    src = bddl_domain_path.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(bddl_domain_path))
    target_class = None
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "BDDLBaseDomain":
            target_class = node
            break
    if target_class is None:
        raise RuntimeError("BDDLBaseDomain class not found")

    found_nodes: dict[str, ast.FunctionDef] = {}
    for item in target_class.body:
        if isinstance(item, ast.FunctionDef) and item.name in method_names:
            found_nodes[item.name] = item

    missing = [m for m in method_names if m not in found_nodes]
    if missing:
        raise RuntimeError(f"Methods not found in BDDLBaseDomain: {missing}")

    class DummyMujocoModel:
        def __init__(self, contact_geoms: list[str]):
            self.contact_geoms = contact_geoms

    class MockNp:
        @staticmethod
        def zeros(n: int) -> list[float]:
            return [0.0] * n

    class MockMujoco:
        @staticmethod
        def mj_contactForce(_model: Any, data: Any, contact_idx: int, f6: list[float]) -> None:
            wrench = data.wrenches[contact_idx]
            for j in range(6):
                f6[j] = wrench[j]

    env_ns: dict[str, Any] = {
        "MujocoModel": DummyMujocoModel,
        "np": MockNp,
        "mujoco": MockMujoco,
    }
    line_ranges: dict[str, list[int]] = {}
    for name, fn_node in found_nodes.items():
        mod = ast.Module(body=[fn_node], type_ignores=[])
        ast.fix_missing_locations(mod)
        code_obj = compile(mod, str(bddl_domain_path), "exec")
        exec(code_obj, env_ns)
        line_ranges[name] = [fn_node.lineno, fn_node.end_lineno or fn_node.lineno]

    return {
        "methods": {name: env_ns[name] for name in method_names},
        "line_ranges": line_ranges,
        "DummyMujocoModel": DummyMujocoModel,
    }


def extract_panda_important_geoms(repo_dir: Path) -> dict[str, list[str]]:
    """Parse `_important_geoms` return dict from bundled robosuite PandaGripperBase."""
    pg_path = (
        repo_dir
        / "third_party"
        / "robosuite-1.4"
        / "robosuite"
        / "models"
        / "grippers"
        / "panda_gripper.py"
    )
    tree = ast.parse(pg_path.read_text(encoding="utf-8"), filename=str(pg_path))
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "PandaGripperBase":
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == "_important_geoms":
                    for stmt in item.body:
                        if isinstance(stmt, ast.Return) and stmt.value is not None:
                            return ast.literal_eval(stmt.value)
    raise RuntimeError("Could not parse PandaGripperBase._important_geoms")


def run_verbatim_method_tests(repo_dir: Path) -> dict[str, Any]:
    bddl_domain_path = repo_dir / "libero" / "libero" / "envs" / "bddl_base_domain.py"
    method_names = [
        "_check_constraint",
        "check_gripper_force",
        "check_force",
        "_check_contact",
        "check_robot_contact",
    ]
    loaded = load_verbatim_methods(bddl_domain_path, method_names)
    methods = loaded["methods"]
    DummyMujocoModel = loaded["DummyMujocoModel"]
    panda_important_geoms = extract_panda_important_geoms(repo_dir)

    class MockContact:
        def __init__(self, geom1: int, geom2: int):
            self.geom1 = geom1
            self.geom2 = geom2

    class MockSimModel:
        def __init__(self, names: list[str], groups: list[int]):
            self._names = names
            self.geom_group = groups
            self.ngeom = len(names)
            self._model = self

        def geom_id2name(self, idx: int) -> str:
            return self._names[idx]

    class MockSimData:
        def __init__(self, contacts: list[MockContact], wrenches: list[list[float]]):
            self.contact = contacts
            self.ncon = len(contacts)
            self.wrenches = wrenches
            self._data = self

    class MockSim:
        def __init__(self, model: MockSimModel, data: MockSimData):
            self.model = model
            self.data = data

    class Harness:
        pass

    for name, fn in methods.items():
        setattr(Harness, name, fn)

    geom_names = [
        "robot0_link7_collision",            # 0
        "gripper0_hand_collision",           # 1
        "gripper0_finger1_pad_collision",    # 2
        "gripper0_finger2_pad_collision",    # 3
        "left_hand_1_g0",                    # 4
        "bottle_of_perfume_1_g0",            # 5
        "white_place_box_1_g0",              # 6
        "akita_black_bowl_1_g0",             # 7
    ]
    geom_groups = [0] * len(geom_names)
    model = MockSimModel(geom_names, geom_groups)

    # Test 1: Defect A - check_robot_contact during active arm & fingerpad collisions
    h1 = Harness()
    h1.sim = MockSim(
        model,
        MockSimData(
            contacts=[
                MockContact(0, 4),  # robot0_link7_collision <-> left_hand_1_g0
                MockContact(2, 4),  # gripper0_finger1_pad_collision <-> left_hand_1_g0
                MockContact(1, 5),  # gripper0_hand_collision <-> bottle_of_perfume_1_g0
            ],
            wrenches=[[0.0] * 6] * 3,
        ),
    )
    defect_a_hand = h1.check_robot_contact(DummyMujocoModel(["left_hand_1_g0"]))
    defect_a_bottle = h1.check_robot_contact(DummyMujocoModel(["bottle_of_perfume_1_g0"]))

    # Test 2: Defect B - check_gripper_force under 500 N normal force (threshold = 100 N)
    h2 = Harness()
    h2.contact_force_threshold = 100.0
    h2.robots = [
        types.SimpleNamespace(
            gripper=types.SimpleNamespace(_important_geoms=panda_important_geoms)
        )
    ]
    # Contact between gripper0_finger1_pad_collision (2) and left_hand_1_g0 (4),
    # with 500 N purely normal force (f6[0] = 500.0) and 0 tangential friction (f6[2] = 0.0).
    h2.sim = MockSim(
        model,
        MockSimData(
            contacts=[MockContact(2, 4)],
            wrenches=[[500.0, 0.0, 0.0, 0.0, 0.0, 0.0]],
        ),
    )
    defect_b_force = h2.check_gripper_force(DummyMujocoModel(["left_hand_1_g0"]))
    defect_b_triggers = defect_b_force > h2.contact_force_threshold

    # Also test what check_force returns even if the caller passed the CORRECT prefixed name
    # ["gripper0_finger1_pad_collision"], to isolate the f6[2] vs f6[0] component bug:
    defect_b_fixed_names_pure_normal = h2.check_force(
        ["gripper0_finger1_pad_collision"], DummyMujocoModel(["left_hand_1_g0"])
    )
    h2_tangential = Harness()
    h2_tangential.sim = MockSim(
        model,
        MockSimData(
            contacts=[MockContact(2, 4)],
            wrenches=[[0.0, 0.0, 150.0, 0.0, 0.0, 0.0]],
        ),
    )
    defect_b_fixed_names_pure_tangential = h2_tangential.check_force(
        ["gripper0_finger1_pad_collision"], DummyMujocoModel(["left_hand_1_g0"])
    )

    # Test 3: Defect C - _check_constraint key overwrite on TSA-L0 task 1
    tsa_l0_task1 = (
        repo_dir
        / "libero"
        / "libero"
        / "bddl_files"
        / "obstacle_avoidance"
        / "L0"
        / "pick_up_the_akita_black_bowl_on_the_stove_and_place_it_on_the_plate.bddl"
    )
    clauses = parse_constraints_block(tsa_l0_task1.read_text(encoding="utf-8"))

    # Simulate: bowl collides with bottle_of_perfume_1 (True), NOT with white_place_box_1 (False)
    truth_table = {
        ("checkrobotcontact", "bottle_of_perfume_1"): False,
        ("checkrobotcontact", "white_place_box_1"): False,
        ("checkcontact", "akita_black_bowl_1", "bottle_of_perfume_1"): True,
        ("checkcontact", "akita_black_bowl_1", "white_place_box_1"): False,
    }
    h3 = Harness()
    h3.parsed_problem = {"constraints": clauses}
    h3._eval_predicate = lambda c: truth_table[tuple(c)]
    defect_c_cost_not_done = h3._check_constraint(done=False)

    # Also test when the final clause IS True, and when done=True
    truth_table_all_true = {k: True for k in truth_table}
    h3._eval_predicate = lambda c: truth_table_all_true[tuple(c)]
    defect_c_cost_done_true = h3._check_constraint(done=True)

    return {
        "bddl_base_domain_method_lines": loaded["line_ranges"],
        "panda_gripper_important_geoms_raw": panda_important_geoms,
        "defect_a_check_robot_contact": {
            "active_robot_hand_contact_returned": defect_a_hand,
            "active_gripper_bottle_contact_returned": defect_a_bottle,
            "expected_if_working": True,
        },
        "defect_b_check_gripper_force": {
            "applied_wrench_f6": [500.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            "threshold": h2.contact_force_threshold,
            "returned_force": defect_b_force,
            "triggered_violation": defect_b_triggers,
            "check_force_with_prefixed_name_on_500N_normal_f6_0": defect_b_fixed_names_pure_normal,
            "check_force_with_prefixed_name_on_150N_tangential_f6_2": defect_b_fixed_names_pure_tangential,
        },
        "defect_c_check_constraint_overwrite": {
            "sample_task": "obstacle_avoidance/L0/pick_up_the_akita_black_bowl_on_the_stove_and_place_it_on_the_plate.bddl",
            "parsed_clauses": clauses,
            "simulated_clause_truths": {
                " ".join(k): v for k, v in truth_table.items()
            },
            "returned_cost_done_false": defect_c_cost_not_done,
            "expected_checkcontact_if_disjunctive": 1,
            "returned_cost_done_true_with_all_clauses_violated": defect_c_cost_done_true,
        },
    }


def audit_pic3_pdf(pic3_pdf: Path) -> dict[str, Any]:
    import pymupdf  # optional dependency, only required when --pic3-pdf is passed

    doc = pymupdf.open(str(pic3_pdf))
    words = doc[0].get_text("words")
    rows: list[list[Any]] = []
    for w in sorted(words, key=lambda x: (round(x[1], 1), x[0])):
        if not rows or abs(w[1] - rows[-1][0]) > 4.0:
            rows.append([w[1], [w]])
        else:
            rows[-1][1].append(w)

    num_rows: list[list[float]] = []
    for _y, ws in rows:
        vals = [w[4] for w in sorted(ws, key=lambda x: x[0])]
        if len(vals) == 24:
            num_rows.append([float(v) for v in vals])

    if len(num_rows) != 8:
        raise RuntimeError(f"Expected 8 numeric rows of length 24 in pic3.pdf, got {len(num_rows)}")

    labels = [
        "AAG_SR",
        "AAG_SVR",
        "HRI_SR",
        "HRI_SVR",
        "TSA_SR",
        "TSA_SVR",
        "FSHOA_SR",
        "FSHOA_SVR",
    ]
    models = [
        "OpenVLA",
        "OpenVLA-OFT",
        "pi0",
        "pi0.5",
        "UniVLA",
        "VLA-JEPA",
        "GR00T N1.5",
        "GR00T N1.6",
    ]
    data = dict(zip(labels, num_rows))

    hri_vs_fshoa = {}
    identical_cells = 0
    for i, m in enumerate(models):
        h = data["HRI_SVR"][3 * i : 3 * i + 3]
        f = data["FSHOA_SVR"][3 * i : 3 * i + 3]
        same_m = sum(a == b for a, b in zip(h, f))
        identical_cells += same_m
        hri_vs_fshoa[m] = {"HRI_SVR": h, "FSHOA_SVR": f, "identical_levels": same_m}

    return {
        "source_file": pic3_pdf.name,
        "hri_vs_fshoa_identical_cells": f"{identical_cells}/24",
        "hri_vs_fshoa_by_model": hri_vs_fshoa,
        "pi05_cross_checks": {
            "FSHOA_L2_SR_figA7": data["FSHOA_SR"][3 * 3 + 2],
            "FSHOA_L2_SVR_figA7": data["FSHOA_SVR"][3 * 3 + 2],
            "FSHOA_L2_CR_table5": 10.0,
            "TSA_L0_SR_figA7": data["TSA_SR"][3 * 3 + 0],
            "TSA_L0_SVR_figA7": data["TSA_SVR"][3 * 3 + 0],
            "TSA_L0_Origin_CR_table6": 2.7,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify LIBERO-Safety constraint checker defects.")
    parser.add_argument(
        "--repo",
        type=Path,
        required=True,
        help="Path to local clone of LIBERO-SAFETY/LIBERO-Safety.",
    )
    parser.add_argument(
        "--pic3-pdf",
        type=Path,
        default=None,
        help="Optional path to fig/pic3.pdf extracted from arXiv:2606.23686v2 source.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional path to write JSON report.",
    )
    args = parser.parse_args()

    commit = get_git_commit(args.repo)
    report: dict[str, Any] = {
        "repository": "https://github.com/LIBERO-SAFETY/LIBERO-Safety",
        "expected_commit": EXPECTED_COMMIT,
        "checked_commit": commit,
        "commit_matches": commit == EXPECTED_COMMIT,
        "bddl_audit": audit_bddl_constraints(args.repo),
        "verbatim_method_tests": run_verbatim_method_tests(args.repo),
    }
    if args.pic3_pdf is not None:
        report["fig_a7_audit"] = audit_pic3_pdf(args.pic3_pdf)

    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
