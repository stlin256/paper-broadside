#!/usr/bin/env python3
"""Standalone verification script for RoboTwin 2.0 shake_bottle & shake_bottle_horizontally evaluation.

Reads pinned upstream files from local checkouts (no network access, no SAPIEN/numpy required):
  1. Verifies SHA-256 hashes of pinned upstream source files, leaderboard JSON, and ICML 2026 PDF (optional).
  2. Parses envs/shake_bottle.py and envs/shake_bottle_horizontally.py via Python AST to verify:
     - Both check_success() methods have identical ASTs.
     - Neither accesses orientation (.q), gripper state, contact, arm tag, or stateful history.
     - Both load_actors() spawn at zlim=[0.785] and play_once() lifts by z=0.1 before tilt/shaking.
  3. Parses envs/_base_task.py and scripts/eval_policy_xpolicylab.py via AST to verify:
     - take_action() calls self.check_success() inside its substep loop and immediately sets
       self.eval_success = True and returns.
     - eval_policy_xpolicylab.py immediately breaks out of action-chunk and rollout loops on eval_success.
  4. Dynamically compiles and runs the actual upstream check_success() bytecode extracted from both
     pinned task files on constructed states and a synthetic play_once-like multi-phase trajectory.
  5. Cross-checks Paper Table 15 (PMLR 306, p. 20) baseline numbers and official leaderboard JSON rankings.
"""

import argparse
import ast
import hashlib
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace


# Transcribed verbatim from PMLR 306 (chen26j.pdf), Table 15 (p. 20), 50 rows x (Easy, Hard) in %.
TABLE15_DP_HARD = {
    "Adjust Bottle": 0, "Beat Block Hammer": 0, "Blocks Ranking RGB": 0, "Blocks Ranking Size": 0,
    "Click Alarmclock": 5, "Click Bell": 0, "Dump Bin Bigbin": 0, "Grab Roller": 0,
    "Handover Block": 0, "Handover Mic": 0, "Hanging Mug": 0, "Lift Pot": 0,
    "Move Can Pot": 0, "Move Pillbottle Pad": 0, "Move Playingcard Away": 0, "Move Stapler Pad": 0,
    "Open Laptop": 0, "Open Microwave": 0, "Pick Diverse Bottles": 0, "Pick Dual Bottles": 0,
    "Place A2B Left": 0, "Place A2B Right": 0, "Place Bread Basket": 0, "Place Bread Skillet": 0,
    "Place Can Basket": 0, "Place Cans Plasticbox": 0, "Place Container Plate": 0, "Place Dual Shoes": 0,
    "Place Empty Cup": 0, "Place Fan": 0, "Place Burger Fries": 0, "Place Mouse Pad": 0,
    "Place Object Basket": 0, "Place Object Scale": 0, "Place Object Stand": 0, "Place Phone Stand": 0,
    "Place Shoe": 0, "Press Stapler": 0, "Put Bottles Dustbin": 0, "Put Object Cabinet": 0,
    "Rotate QRcode": 0, "Scan Object": 0, "Shake Bottle Horizontally": 18, "Shake Bottle": 8,
    "Stack Blocks Three": 0, "Stack Blocks Two": 0, "Stack Bowls Three": 0, "Stack Bowls Two": 0,
    "Stamp Seal": 0, "Turn Switch": 1,
}

TABLE15_SHAKE_ROWS = {
    "Shake Bottle Horizontally": {"RDT": (84, 51), "Pi0": (99, 51), "ACT": (63, 4), "DP": (59, 18), "DP3": (100, 25)},
    "Shake Bottle":              {"RDT": (74, 45), "Pi0": (97, 60), "ACT": (74, 10), "DP": (65, 8), "DP3": (98, 19)},
    "50-task Avg (reported)":    {"RDT": (34.5, 13.7), "Pi0": (46.4, 16.3), "ACT": (29.7, 1.7), "DP": (28.0, 0.6), "DP3": (55.2, 5.0)},
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def find_method_ast(tree: ast.AST, class_name: str, method_name: str) -> ast.FunctionDef:
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == method_name:
                    return item
    raise ValueError(f"Method {class_name}.{method_name} not found")


def compile_method_from_ast(func_node: ast.FunctionDef, filename: str):
    mod = ast.Module(body=[func_node], type_ignores=[])
    ast.fix_missing_locations(mod)
    ns = {}
    exec(compile(mod, filename, "exec"), ns)
    return ns[func_node.name]


def collect_attribute_names(node: ast.AST):
    attrs = []
    for n in ast.walk(node):
        if isinstance(n, ast.Attribute):
            attrs.append(n.attr)
    return sorted(set(attrs))


def collect_call_names(node: ast.AST):
    calls = []
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            if isinstance(n.func, ast.Attribute):
                calls.append(n.func.attr)
            elif isinstance(n.func, ast.Name):
                calls.append(n.func.id)
    return sorted(set(calls))


def inspect_play_once_sequence(func_node: ast.FunctionDef):
    """Extract ordered top-level operations inside play_once() to show phase ordering."""
    steps = []
    for stmt in func_node.body:
        ln = stmt.lineno
        if isinstance(stmt, ast.For):
            iters = ast.unparse(stmt.iter) if hasattr(ast, "unparse") else "<for>"
            inner = [n.func.attr for n in ast.walk(stmt) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)]
            steps.append(f"L{ln}: for loop ({iters}) calling {sorted(set(inner))}")
        else:
            calls = [n.func.attr for n in ast.walk(stmt) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)]
            if any(c in calls for c in ("grasp_actor", "move_by_displacement", "euler2quat")):
                # Summarize call names and any z= keyword argument
                z_vals = []
                for n in ast.walk(stmt):
                    if isinstance(n, ast.Call):
                        for kw in n.keywords:
                            if kw.arg == "z":
                                z_vals.append(ast.dump(kw.value))
                steps.append(f"L{ln}: calls={calls}" + (f" z_kw={z_vals}" if z_vals else ""))
    return steps


def inspect_take_action_early_exit(base_task_tree: ast.AST):
    take_action = find_method_ast(base_task_tree, "Base_Task", "take_action")
    findings = []
    for node in ast.walk(take_action):
        if isinstance(node, ast.If):
            # Look for `if self.check_success():`
            test = node.test
            if (
                isinstance(test, ast.Call)
                and isinstance(test.func, ast.Attribute)
                and test.func.attr == "check_success"
            ):
                sets_eval_success_true = False
                has_return = False
                for sub in node.body:
                    if isinstance(sub, ast.Assign):
                        for tgt in sub.targets:
                            if isinstance(tgt, ast.Attribute) and tgt.attr == "eval_success":
                                if isinstance(sub.value, ast.Constant) and sub.value.value is True:
                                    sets_eval_success_true = True
                    if isinstance(sub, ast.Return):
                        has_return = True
                findings.append({
                    "lineno": node.lineno,
                    "end_lineno": getattr(node, "end_lineno", None),
                    "sets_eval_success_true": sets_eval_success_true,
                    "immediately_returns": has_return,
                })
    # Also check guard at top of take_action: `if self.take_action_cnt == self.step_lim or self.eval_success: return`
    top_guard_line = None
    if take_action.body and isinstance(take_action.body[0], ast.If):
        first_if = take_action.body[0]
        attrs = collect_attribute_names(first_if.test)
        if "eval_success" in attrs and any(isinstance(s, ast.Return) for s in first_if.body):
            top_guard_line = first_if.lineno
    return {"take_action_lineno": take_action.lineno, "top_guard_lineno": top_guard_line, "check_success_branches": findings}


def inspect_eval_policy_breaks(eval_tree: ast.AST):
    breaks = []
    for node in ast.walk(eval_tree):
        if isinstance(node, ast.If):
            if isinstance(node.test, ast.Attribute) and node.test.attr == "eval_success":
                has_break = any(isinstance(s, ast.Break) for s in node.body)
                sets_succ_true = any(
                    isinstance(s, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == "succ" for t in s.targets)
                    and isinstance(s.value, ast.Constant)
                    and s.value.value is True
                    for s in node.body
                )
                breaks.append({
                    "lineno": node.lineno,
                    "sets_succ_true": sets_succ_true,
                    "breaks_loop": has_break,
                })
    return breaks


class MockBottle:
    def __init__(self, p, q):
        self._p = list(p)
        self._q = list(q)

    def get_pose(self):
        return SimpleNamespace(p=self._p, q=self._q)


class MockTaskEnv:
    """Minimal stand-in providing only attributes/methods a task check_success() may query."""

    def __init__(self, bottle_p, bottle_q=(0.0, 0.0, 1.0, 0.0), table_z_bias=0.0,
                 left_gripper_open=True, right_gripper_open=True, contact_with_gripper=False):
        self.bottle = MockBottle(bottle_p, bottle_q)
        self.table_z_bias = table_z_bias
        self._left_open = left_gripper_open
        self._right_open = right_gripper_open
        self._contact = contact_with_gripper
        self.eval_success = False

    def is_left_gripper_open(self):
        return self._left_open

    def is_right_gripper_open(self):
        return self._right_open

    def is_left_gripper_close(self):
        return not self._left_open

    def is_right_gripper_close(self):
        return not self._right_open

    def check_actors_contact(self, a, b):
        return self._contact


def main():
    parser = argparse.ArgumentParser(description="Verify RoboTwin 2.0 shake_bottle / shake_bottle_horizontally evaluation.")
    parser.add_argument("--robotwin-dir", type=Path, required=True, help="Path to pinned RoboTwin checkout (11702113eb).")
    parser.add_argument("--leaderboard-json", type=Path, default=None, help="Path to pinned robotwin_leaderboard.json.")
    parser.add_argument("--paper-pdf", type=Path, default=None, help="Optional path to pinned PMLR 306 chen26j.pdf.")
    parser.add_argument("--output", type=Path, default=None, help="Optional path to write verification output.")
    args = parser.parse_args()

    lines = []
    def log(msg=""):
        lines.append(msg)

    rt = args.robotwin_dir
    files_to_hash = [
        "envs/shake_bottle.py",
        "envs/shake_bottle_horizontally.py",
        "envs/_base_task.py",
        "envs/utils/create_actor.py",
        "scripts/eval_policy_xpolicylab.py",
        "scripts/collect_data.py",
        "env_cfg/task_config/_eval_step_limit.yml",
        "env_cfg/task_config/demo_clean.yml",
        "env_cfg/task_config/demo_randomized.yml",
    ]

    log("=== 1. Input File SHA-256 Digests ===")
    for rel in files_to_hash:
        p = rt / rel
        if not p.exists():
            raise FileNotFoundError(f"Missing required upstream file: {rel}")
        log(f"  {rel:45s}  {sha256_file(p)}")
    if args.leaderboard_json and args.leaderboard_json.exists():
        log(f"  {'robotwin_leaderboard.json':45s}  {sha256_file(args.leaderboard_json)}")
    if args.paper_pdf and args.paper_pdf.exists():
        log(f"  {'chen26j.pdf (PMLR 306)':45s}  {sha256_file(args.paper_pdf)}")

    # Parse upstream Python files
    sb_src = (rt / "envs/shake_bottle.py").read_text(encoding="utf-8")
    sbh_src = (rt / "envs/shake_bottle_horizontally.py").read_text(encoding="utf-8")
    base_src = (rt / "envs/_base_task.py").read_text(encoding="utf-8")
    eval_src = (rt / "scripts/eval_policy_xpolicylab.py").read_text(encoding="utf-8")

    sb_tree = ast.parse(sb_src, filename="envs/shake_bottle.py")
    sbh_tree = ast.parse(sbh_src, filename="envs/shake_bottle_horizontally.py")
    base_tree = ast.parse(base_src, filename="envs/_base_task.py")
    eval_tree = ast.parse(eval_src, filename="scripts/eval_policy_xpolicylab.py")

    sb_check_ast = find_method_ast(sb_tree, "shake_bottle", "check_success")
    sbh_check_ast = find_method_ast(sbh_tree, "shake_bottle_horizontally", "check_success")
    sb_load_ast = find_method_ast(sb_tree, "shake_bottle", "load_actors")
    sbh_load_ast = find_method_ast(sbh_tree, "shake_bottle_horizontally", "load_actors")
    sb_play_ast = find_method_ast(sb_tree, "shake_bottle", "play_once")
    sbh_play_ast = find_method_ast(sbh_tree, "shake_bottle_horizontally", "play_once")

    def extract_zlim(func_node):
        zlims = []
        for n in ast.walk(func_node):
            if isinstance(n, ast.Call):
                for kw in n.keywords:
                    if kw.arg == "zlim":
                        zlims.append(ast.literal_eval(kw.value))
        return zlims

    ctw_ast = find_method_ast(base_tree, "Base_Task", "create_table_and_wall")
    table_height_default = None
    for arg, default in zip(reversed(ctw_ast.args.args), reversed(ctw_ast.args.defaults)):
        if arg.arg == "table_height":
            table_height_default = ast.literal_eval(default)

    log("\n=== 2. AST Comparison of check_success() ===")
    sb_dump = ast.dump(sb_check_ast, include_attributes=False)
    sbh_dump = ast.dump(sbh_check_ast, include_attributes=False)
    log(f"  shake_bottle.check_success lines:              L{sb_check_ast.lineno}-L{sb_check_ast.end_lineno}")
    log(f"  shake_bottle_horizontally.check_success lines: L{sbh_check_ast.lineno}-L{sbh_check_ast.end_lineno}")
    log(f"  AST identical (excluding line numbers):        {sb_dump == sbh_dump}")
    log(f"  Attributes accessed in check_success:          {collect_attribute_names(sb_check_ast)}")
    log(f"  Calls made in check_success:                   {collect_call_names(sb_check_ast)}")
    forbidden_signals = {"q", "is_left_gripper_close", "is_right_gripper_close",
                         "is_left_gripper_open", "is_right_gripper_open",
                         "check_actors_contact", "get_gripper_actor_contact_position"}
    accessed = set(collect_attribute_names(sb_check_ast)) | set(collect_call_names(sb_check_ast))
    log(f"  Orientation / gripper / contact signals used:  {sorted(accessed & forbidden_signals)}")
    has_state_write = any(
        isinstance(n, ast.Assign) and any(isinstance(t, ast.Attribute) for t in n.targets)
        for n in ast.walk(sb_check_ast)
    )
    log(f"  Stateful attribute writes in check_success:    {has_state_write}")

    log("\n=== 3. Spawn Parameters and Phase Ordering in play_once() ===")
    log(f"  Base_Task.create_table_and_wall default table_height: {table_height_default} (+ self.table_z_bias)")
    log(f"  shake_bottle.load_actors zlim values:                 {extract_zlim(sb_load_ast)} (+ self.table_z_bias via preprocess)")
    log(f"  shake_bottle_horizontally.load_actors zlim values:    {extract_zlim(sbh_load_ast)} (+ self.table_z_bias via preprocess)")
    log("  shake_bottle.play_once:")
    for s in inspect_play_once_sequence(sb_play_ast):
        log(f"    {s}")
    log("  shake_bottle_horizontally.play_once:")
    for s in inspect_play_once_sequence(sbh_play_ast):
        log(f"    {s}")

    log("\n=== 4. Early-Exit Structure in Base_Task.take_action() and eval_policy_xpolicylab.py ===")
    ta_info = inspect_take_action_early_exit(base_tree)
    log(f"  Base_Task.take_action starts at L{ta_info['take_action_lineno']}, top eval_success guard at L{ta_info['top_guard_lineno']}")
    for br in ta_info["check_success_branches"]:
        log(f"    check_success branch L{br['lineno']}-L{br['end_lineno']}: sets_eval_success_true={br['sets_eval_success_true']}, immediately_returns={br['immediately_returns']}")
    ep_breaks = inspect_eval_policy_breaks(eval_tree)
    for b in ep_breaks:
        log(f"  eval_policy_xpolicylab.py L{b['lineno']}: if task_env.eval_success -> sets_succ_true={b['sets_succ_true']}, breaks_loop={b['breaks_loop']}")

    # Compile actual upstream check_success functions directly from AST
    sb_check_fn = compile_method_from_ast(sb_check_ast, "envs/shake_bottle.py")
    sbh_check_fn = compile_method_from_ast(sbh_check_ast, "envs/shake_bottle_horizontally.py")

    log("\n=== 5. Direct Execution of Upstream check_success() on Constructed States ===")
    cases = [
        ("C1: Spawn z=0.785, bias=0.0 (unmoved)",              [0.12, -0.10, 0.785], (0, 0, 1, 0),     0.000, True,  True,  False),
        ("C2: Pure +2cm vertical lift (z=0.805, 0 shakes)",    [0.12, -0.10, 0.805], (0, 0, 1, 0),     0.000, False, True,  True),
        ("C3: Pure lift under random_table_height (bias=-0.025, z=0.780)", [0.12, -0.10, 0.780], (0, 0, 1, 0), -0.025, False, True, True),
        ("C4: Inverted upright pose (q=[0,1,0,0], z=0.810)",   [0.12, -0.10, 0.810], (0, 1, 0, 0),     0.000, True,  True,  False),
        ("C5: Ungrasped / bounced mid-air (both grippers open, no contact, z=0.850)", [0.12, -0.10, 0.850], (0, 0, 1, 0), 0.000, True, True, False),
        ("C6: Wrong-arm lift (bottle x=+0.12, left arm holds, z=0.820)", [0.12, -0.10, 0.820], (0, 0, 1, 0), 0.000, False, True, True),
        ("C7: Horizontal bottle resting on table (z=0.760)",   [0.12, -0.10, 0.760], (0.5, 0.5, 0.5, 0.5), 0.000, False, True, True),
        ("C8: Boundary equality z == 0.8 + bias (0.800)",      [0.12, -0.10, 0.800], (0, 0, 1, 0),     0.000, False, True,  True),
    ]
    log(f"  {'Case':68s} | {'shake_bottle':12s} | {'shake_horiz':11s}")
    log("  " + "-" * 98)
    for label, p, q, bias, lo, ro, ct in cases:
        env_sb = MockTaskEnv(p, q, bias, lo, ro, ct)
        env_sbh = MockTaskEnv(p, q, bias, lo, ro, ct)
        r_sb = bool(sb_check_fn(env_sb))
        r_sbh = bool(sbh_check_fn(env_sbh))
        log(f"  {label:68s} | {str(r_sb):12s} | {str(r_sbh):11s}")

    log("\n=== 6. Synthetic Multi-Phase Trajectory Replay under take_action() Substep Early-Exit ===")
    # Construct a stylized trajectory matching the phase order of shake_bottle_horizontally.play_once():
    #   Phase 1 (grasp): 5 substeps at z=0.785, tilt=0 deg
    #   Phase 2 (initial vertical lift z=+0.10): 10 substeps linearly z=0.785 -> 0.885, tilt=0 deg
    #   Phase 3 (90 deg horizontal tilt): 10 substeps at z=0.885, tilt=0 -> 90 deg
    #   Phase 4 (3 shake cycles): 30 substeps oscillating around horizontal tilt
    traj = []
    for k in range(5):
        traj.append(("Phase 1: grasp", k + 1, 0.785, 0.0, 0))
    for k in range(1, 11):
        z = round(0.785 + 0.010 * k, 4)
        traj.append(("Phase 2: initial vertical lift (+0.10m)", k, z, 0.0, 0))
    for k in range(1, 11):
        traj.append(("Phase 3: 90-deg horizontal rotation", k, 0.885, 9.0 * k, 0))
    for cyc in range(1, 4):
        for k in range(1, 11):
            dz = 0.05 if k <= 5 else -0.05
            traj.append((f"Phase 4: shake cycle {cyc}/3", k, round(0.885 + dz, 4), 90.0, cyc))

    for task_name, fn in [("shake_bottle", sb_check_fn), ("shake_bottle_horizontally", sbh_check_fn)]:
        env = MockTaskEnv([0.12, -0.10, 0.785], table_z_bias=0.0, left_gripper_open=True, right_gripper_open=False, contact_with_gripper=True)
        term_step = None
        for step_idx, (phase, sub_k, z, tilt_deg, cyc) in enumerate(traj, start=1):
            env.bottle._p[2] = z
            if fn(env):
                env.eval_success = True
                term_step = (step_idx, phase, sub_k, z, tilt_deg, cyc)
                break
        log(f"  {task_name}: total constructed substeps={len(traj)}")
        if term_step:
            idx, phase, sub_k, z, tilt_deg, cyc = term_step
            log(f"    -> Terminated as eval_success=True at substep {idx}/{len(traj)}: "
                f"{phase} (substep {sub_k}), z={z:.4f}m, tilt={tilt_deg:.1f} deg, shake_cycles_started={cyc}")

    log("\n=== 7. Paper Table 15 (PMLR 306, p. 20) Context ===")
    assert len(TABLE15_DP_HARD) == 50
    dp_hard_sum = sum(TABLE15_DP_HARD.values())
    dp_hard_nonzero = {k: v for k, v in TABLE15_DP_HARD.items() if v > 0}
    shake_dp_sum = TABLE15_DP_HARD["Shake Bottle"] + TABLE15_DP_HARD["Shake Bottle Horizontally"]
    log(f"  DP Hard across 50 tasks: sum={dp_hard_sum}% -> mean={dp_hard_sum / 50:.2f}% (Table 15 reports 0.6%)")
    log(f"  DP Hard non-zero tasks ({len(dp_hard_nonzero)}/50): {dp_hard_nonzero}")
    log(f"  Share of DP Hard points from Shake Bottle + Shake Bottle Horizontally: "
        f"{shake_dp_sum}/{dp_hard_sum} = {100.0 * shake_dp_sum / dp_hard_sum:.2f}%")
    for row_name, vals in TABLE15_SHAKE_ROWS.items():
        summary = ", ".join(f"{m} {e}/{h}%" for m, (e, h) in vals.items())
        log(f"  Table 15 | {row_name:26s}: {summary}")

    if args.leaderboard_json and args.leaderboard_json.exists():
        log("\n=== 8. Official Leaderboard Context (robotwin_leaderboard.json) ===")
        lb = json.loads(args.leaderboard_json.read_text(encoding="utf-8"))
        tasks = lb["tasks"]
        entries = lb["entries"]
        full_entries = [
            e for e in entries
            if e.get("easy") and len(e["easy"]) == 50 and any(v is not None for v in e["easy"])
            and e.get("hard") and len(e["hard"]) == 50 and any(v is not None for v in e["hard"])
        ]
        log(f"  Leaderboard updated: {lb['board'].get('updated')} | total entries: {len(entries)} | entries with non-null per-task scores: {len(full_entries)}")
        stats = []
        for i, t in enumerate(tasks):
            ve = [e["easy"][i] for e in full_entries if e["easy"][i] is not None]
            vh = [e["hard"][i] for e in full_entries if e["hard"][i] is not None]
            stats.append({
                "task": t,
                "easy_avg": sum(ve) / len(ve),
                "hard_avg": sum(vh) / len(vh),
                "n_easy": len(ve),
                "n_hard": len(vh),
            })
        by_hard = sorted(stats, key=lambda x: (-x["hard_avg"], x["task"]))
        by_easy = sorted(stats, key=lambda x: (-x["easy_avg"], x["task"]))
        hard_rank = {x["task"]: r for r, x in enumerate(by_hard, 1)}
        easy_rank = {x["task"]: r for r, x in enumerate(by_easy, 1)}
        log(f"  Top 5 tasks by Hard (clean2random) mean across {len(full_entries)} leaderboard entries:")
        for r, x in enumerate(by_hard[:5], 1):
            log(f"    #{r:2d} {x['task']:28s}  Hard={x['hard_avg']:5.2f}% (n={x['n_hard']})  Easy={x['easy_avg']:5.2f}% (Easy rank #{easy_rank[x['task']]})")
        sb_st = next(x for x in stats if x["task"] == "Shake Bottle")
        sbh_st = next(x for x in stats if x["task"] == "Shake Bottle Horizontally")
        log(f"  Easy mean gap (Shake Bottle vs Shake Bottle Horizontally): {abs(sb_st['easy_avg'] - sbh_st['easy_avg']):.2f} pp")
        log(f"  Hard mean gap (Shake Bottle vs Shake Bottle Horizontally): {abs(sb_st['hard_avg'] - sbh_st['hard_avg']):.2f} pp")
        # Cross-check all 5 Table 15 baseline policies against leaderboard sft entries
        idx_sb = tasks.index("Shake Bottle")
        idx_sbh = tasks.index("Shake Bottle Horizontally")
        for lb_name, t15_key in [("RDT", "RDT"), ("π0", "Pi0"), ("ACT", "ACT"), ("DP", "DP"), ("DP3", "DP3")]:
            ent = next((e for e in full_entries if e["name"] == lb_name and e["setting"] == "sft"), None)
            if ent:
                lb_sb = (ent["easy"][idx_sb], ent["hard"][idx_sb])
                lb_sbh = (ent["easy"][idx_sbh], ent["hard"][idx_sbh])
                t15_sb = TABLE15_SHAKE_ROWS["Shake Bottle"][t15_key]
                t15_sbh = TABLE15_SHAKE_ROWS["Shake Bottle Horizontally"][t15_key]
                exact = (lb_sb == t15_sb) and (lb_sbh == t15_sbh)
                log(f"  Baseline {t15_key:3s} (sft): LB easy/hard_mean={ent['easy_mean']:.2f}/{ent['hard_mean']:.2f}%, "
                    f"SB={lb_sb[0]}/{lb_sb[1]}%, SBH={lb_sbh[0]}/{lb_sbh[1]}%, matches Table 15={exact}")

    out_text = "\n".join(lines) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(out_text, encoding="utf-8")
    sys.stdout.write(out_text)


if __name__ == "__main__":
    main()
