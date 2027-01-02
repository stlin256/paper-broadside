#!/usr/bin/env python3
# SPDX-License-Identifier: MITNC-1.0
# Verification output (name: verify_output.txt) is offered under CC BY 4.0.
"""
Minimal, self-contained check of WorkArena's change-request scheduling validator.

What it does
------------
1. Reads the fixed upstream source from git objects (no third-party source is
   copied into this file and no network is used).
2. Executes the real ``ManageChangeRequestScheduleTask.validate`` method from
   that source. Only its external dependencies are replaced by stubs:
   ``table_api_call`` returns synthetic rows, and the final compositional
   parent check returns success so that the spacing logic is isolated.
3. Runs a normal-control / minimal-counterexample matrix with only risks that
   the default generator can produce (2 or 3), then exhaustively enumerates
   all 48 class/risk-sequence combinations across the eight task classes.

Run (Python 3.10+, NumPy, Git):
    python verify_tight_priority_schedule.py --repo <path-to-WorkArena> --out verify_output.txt

Exit status: 0 if the documented discrepancy is reproduced, 2 otherwise.
"""
from __future__ import annotations

import argparse
import ast
import contextlib
import hashlib
import io
import itertools
import json
import re
import subprocess
import sys
import types
from datetime import datetime, timedelta

import numpy as np

COMMIT = "e885130962f61fb64ac305497996a46cfc7d18f0"
HISTORICAL_COMMIT = "d79032d28fa843e4a71c40c7f5fdebfe54a67d32"
SCHEDULE_PATH = "src/browsergym/workarena/tasks/compositional/manage_change_request_schedule.py"
FORM_PATH = "src/browsergym/workarena/tasks/form.py"
PROTOCOL_PATH = "src/browsergym/workarena/data_files/setup_files/knowledge/protocols.json"
CURRICULUM_PATH = "src/browsergym/workarena/tasks/compositional/utils/curriculum.py"

MODULE_NAME = "browsergym.workarena.tasks.compositional.manage_change_request_schedule"
PACKAGE = "browsergym.workarena.tasks.compositional"


def git_show(repo: str, path: str) -> bytes:
    proc = subprocess.run(
        ["git", "-C", repo, "show", f"{COMMIT}:{path}"],
        capture_output=True,
    )
    if proc.returncode != 0:
        raise SystemExit(
            "git show failed for %s at %s:\n%s"
            % (path, COMMIT, proc.stderr.decode("utf-8", "replace"))
        )
    return proc.stdout


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# --------------------------------------------------------------------------
# Stubs: only the imports / side dependencies of the upstream module
# --------------------------------------------------------------------------
class _Faker:
    def __init__(self, *args, **kwargs):
        pass


class _Page:
    pass


class _AbstractServiceNowTask:
    pass


class _SNowInstance:
    pass


class _HumanEvalTask:
    pass


class _CompositionalTask:
    """Stand-in for CompositionalTask.validate (the final L3 check)."""

    def __init__(self, *args, **kwargs):
        pass

    def validate(self, page, chat_messages):
        return (1, True, "stubbed final compositional validation",
                {"message": "stubbed final compositional validation"})


class _FilterAndDoTask(_CompositionalTask):
    """Stand-in with the same inheritance shape used by the real source."""


def _make_edit_task_class():
    return type("EditChangeRequestScheduleTask", (), {})


def install_stubs(table_stub):
    module_specs = {
        "faker": {"Faker": _Faker},
        "playwright": {},
        "playwright.sync_api": {"Page": _Page},
        "playwright.sync_api._generated": {"Page": _Page},
        "browsergym": {},
        "browsergym.workarena": {},
        "browsergym.workarena.tasks": {},
        "browsergym.workarena.tasks.base": {"AbstractServiceNowTask": _AbstractServiceNowTask},
        "browsergym.workarena.tasks.form": {
            "EditChangeRequestScheduleTask": _make_edit_task_class()
        },
        "browsergym.workarena.tasks.knowledge": {
            "KnowledgeBaseSearchTask": type("KnowledgeBaseSearchTask", (), {})
        },
        "browsergym.workarena.tasks.compositional": {},
        "browsergym.workarena.tasks.compositional.base": {"HumanEvalTask": _HumanEvalTask},
        "browsergym.workarena.tasks.compositional.filter_and_do": {
            "FilterAndDoTask": _FilterAndDoTask
        },
        "browsergym.workarena.tasks.send_chat_message": {},
        "browsergym.workarena.api": {},
        "browsergym.workarena.api.change_request": {
            "create_change_request": lambda *a, **k: ("cr_sys_id", "CR0000001")
        },
        "browsergym.workarena.api.utils": {
            "table_api_call": table_stub,
            "db_delete_from_table": lambda *a, **k: None,
        },
        "browsergym.workarena.config": {"EXPECTED_CHANGE_REQUEST_COLUMNS_PATH": "stub.json"},
        "browsergym.workarena.instance": {"SNowInstance": _SNowInstance},
    }
    for name, attrs in module_specs.items():
        mod = types.ModuleType(name)
        if name.count(".") < 4:
            mod.__path__ = []  # mark packages
        for key, value in attrs.items():
            setattr(mod, key, value)
        sys.modules[name] = mod


class TableStub:
    def __init__(self):
        self.rows = []

    def __call__(self, *args, **kwargs):
        # table_api_call(instance=..., table="change_request", params=...)
        return {"result": [dict(row) for row in self.rows]}


def load_upstream_module(source: str, table_stub: TableStub):
    install_stubs(table_stub)
    namespace = {
        "__name__": MODULE_NAME,
        "__package__": PACKAGE,
        "__file__": SCHEDULE_PATH,
    }
    exec(compile(source, SCHEDULE_PATH, "exec"), namespace)
    return namespace


# --------------------------------------------------------------------------
# Synthetic change requests
# --------------------------------------------------------------------------
def build_rows(risk_to_duration, goal_type, gaps, risks, impacts, base_start):
    """gaps[i] is the pause between end of request i-1 and start of request i."""
    rows = []
    start = base_start
    previous_end = None
    for i, (risk, impact) in enumerate(zip(risks, impacts)):
        if i > 0:
            start = previous_end + gaps[i]
        end = start + timedelta(days=risk_to_duration[risk])
        rows.append(
            {
                # The change_request table returns these choice fields as strings.
                "impact": str(impact),
                "risk": str(risk),
                "start_date": start.strftime("%Y-%m-%d %H:%M:%S"),
                "end_date": end.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        previous_end = end
    return rows


def make_task(namespace, goal_type):
    cls = namespace["ManageChangeRequestScheduleTask"]
    task = cls.__new__(cls)  # skip __init__ (would call ServiceNow APIs)
    task.goal_type = goal_type
    task.instance = object()
    task.change_request_hashtag = "#SERIES-UNIT-TEST"
    task.schedule_start_date = datetime(2030, 1, 1, 0, 0, 0)
    task.schedule_end_date = datetime(2030, 2, 1, 0, 0, 0)
    return task


# --------------------------------------------------------------------------
# Static checks from the same git objects
# --------------------------------------------------------------------------
def static_checks(schedule_src: str, form_src: str, protocol_raw: bytes, curriculum_src: str):
    findings = {}

    schedule_lines = schedule_src.splitlines()
    for idx, line in enumerate(schedule_lines, 1):
        if "max_difference = 1 if self.goal_type" in line:
            findings["schedule_max_difference_line"] = (idx, line.strip())
    findings["schedule_validate_start"] = next(
        i for i, l in enumerate(schedule_lines, 1) if l.startswith("    def validate(")
    )
    findings["schedule_gap_compare_line"] = next(
        i for i, l in enumerate(schedule_lines, 1)
        if "timedelta(hours=max_difference)" in l
    )

    form_tree = ast.parse(form_src)
    form_lines = form_src.splitlines()
    tight_priority_goal = None
    tight_priority_goal_line = None
    for node in form_tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "EditChangeRequestScheduleTask":
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == "get_pretty_printed_description":
                    for sub in ast.walk(item):
                        if isinstance(sub, ast.If) and isinstance(sub.test, ast.Compare):
                            left = sub.test.left
                            comps = sub.test.comparators
                            if (
                                isinstance(left, ast.Attribute)
                                and left.attr == "goal_type"
                                and comps
                                and isinstance(comps[0], ast.Constant)
                                and comps[0].value == "tight priority"
                            ):
                                tight_priority_goal_line = sub.lineno
                                tight_priority_goal = " ".join(
                                    n.value
                                    for n in ast.walk(sub)
                                    if isinstance(n, ast.Constant) and isinstance(n.value, str)
                                )
    findings["form_tight_priority_goal_line"] = tight_priority_goal_line
    findings["form_tight_priority_goal"] = tight_priority_goal
    findings["form_goal_has_one_hour"] = bool(
        tight_priority_goal and "one hour" in tight_priority_goal.lower()
    )

    protocols = json.loads(protocol_raw.decode("utf-8"))
    protocol_text = None
    for entry in protocols:
        if entry.get("item") == "Scheduling Your Change Requests":
            protocol_text = re.sub(r"<[^>]+>", " ", entry["article"])
            protocol_text = re.sub(r"\s+", " ", protocol_text)
            break
    findings["protocol_text"] = protocol_text
    findings["protocol_has_one_hour"] = bool(
        protocol_text and "no more than one hour" in protocol_text.lower()
    )

    schedule_tree = ast.parse(schedule_src)
    tight_priority_classes = []
    for node in schedule_tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        for sub in ast.walk(node):
            if isinstance(sub, ast.Call):
                for kw in sub.keywords:
                    if (
                        kw.arg == "goal_type"
                        and isinstance(kw.value, ast.Constant)
                        and kw.value.value == "tight priority"
                    ):
                        if node.name not in tight_priority_classes:
                            tight_priority_classes.append(node.name)
    findings["tight_priority_classes"] = tight_priority_classes
    uniform_risk_by_class = {}
    for node in schedule_tree.body:
        if isinstance(node, ast.ClassDef) and node.name in tight_priority_classes:
            segment = ast.get_source_segment(schedule_src, node) or ""
            uniform_risk_by_class[node.name] = "uniform_risk=False" in segment
    findings["tight_priority_uniform_risk_by_class"] = uniform_risk_by_class

    lists = {}
    for node in schedule_tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in (
                "SMALL_BASE_SCHEDULING_TASKS",
                "SMALL_TIGHT_SCHEDULING_TASKS",
                "LARGE_BASE_SCHEDULING_TASKS",
                "LARGE_TIGHT_SCHEDULING_TASKS",
            ) and isinstance(node.value, ast.List):
                lists[node.targets[0].id] = [
                    e.id for e in node.value.elts if isinstance(e, ast.Name)
                ]
    findings["schedule_lists"] = lists
    findings["curriculum_mentions_small_tight"] = curriculum_src.count("SMALL_TIGHT_SCHEDULING_TASKS")
    findings["curriculum_mentions_large_tight"] = curriculum_src.count("LARGE_TIGHT_SCHEDULING_TASKS")
    return findings


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def _main_body(args):
    blobs = {
        "schedule": git_show(args.repo, SCHEDULE_PATH),
        "form": git_show(args.repo, FORM_PATH),
        "protocols": git_show(args.repo, PROTOCOL_PATH),
        "curriculum": git_show(args.repo, CURRICULUM_PATH),
    }
    schedule_src = blobs["schedule"].decode("utf-8")
    form_src = blobs["form"].decode("utf-8")
    curriculum_src = blobs["curriculum"].decode("utf-8")

    print("Repository: <repo> (path supplied with --repo; local paths normalized in this log)")
    print("Fixed commit:", COMMIT)
    print("Source read from git objects (git show <commit>:<path>):")
    for label, path in (
        ("schedule", SCHEDULE_PATH),
        ("form", FORM_PATH),
        ("protocols", PROTOCOL_PATH),
        ("curriculum", CURRICULUM_PATH),
    ):
        print("  %-10s sha256=%s  %s" % (label, sha256(blobs[label]), path))
    try:
        historical = subprocess.run(
            ["git", "-C", args.repo, "show", f"{HISTORICAL_COMMIT}:{SCHEDULE_PATH}"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True,
        ).stdout.decode("utf-8")
        hist_line = next(
            line.strip() for line in historical.splitlines()
            if "max_difference = 1 if self.goal_type" in line
        )
        print("Historical public commit %s: %s" % (HISTORICAL_COMMIT[:7], hist_line))
    except (subprocess.CalledProcessError, StopIteration):
        print("Historical commit %s is not present in this clone; historical check skipped."
              % HISTORICAL_COMMIT[:7])

    checks = static_checks(schedule_src, form_src, blobs["protocols"], curriculum_src)
    max_line, max_text = checks["schedule_max_difference_line"]
    print()
    print("Static checks from the same git objects")
    print("  schedule.py:%d  %s" % (max_line, max_text))
    print("  schedule.py:%d  gap comparison uses timedelta(hours=max_difference)"
          % checks["schedule_gap_compare_line"])
    print("  form.py:%s  tight-priority goal text contains 'one hour': %s"
          % (checks["form_tight_priority_goal_line"], checks["form_goal_has_one_hour"]))
    print("    goal text: %s" % checks["form_tight_priority_goal"])
    print("  protocols.json  'Scheduling Your Change Requests' contains 'no more than one hour': %s"
          % checks["protocol_has_one_hour"])
    tp_classes = checks["tight_priority_classes"]
    print("  tight-priority task classes: %d" % len(tp_classes))
    for name in tp_classes:
        print("    - %s  uniform_risk=False: %s"
              % (name, checks["tight_priority_uniform_risk_by_class"].get(name)))
    assert all(checks["tight_priority_uniform_risk_by_class"].values())
    for list_name in ("SMALL_TIGHT_SCHEDULING_TASKS", "LARGE_TIGHT_SCHEDULING_TASKS"):
        members = checks["schedule_lists"].get(list_name, [])
        tp_in_list = [m for m in members if m in tp_classes]
        print("  %s: %d entries, %d are tight-priority" % (list_name, len(members), len(tp_in_list)))
    print("  curriculum.py mentions SMALL_TIGHT/LARGE_TIGHT: %d / %d"
          % (checks["curriculum_mentions_small_tight"], checks["curriculum_mentions_large_tight"]))

    table_stub = TableStub()
    namespace = load_upstream_module(schedule_src, table_stub)
    risk_to_duration = namespace["ManageChangeRequestScheduleTask"].risk_to_duration
    seed0_two = [int(x) for x in np.random.RandomState(0).randint(2, 4, 2)]
    seed0_three = [int(x) for x in np.random.RandomState(0).randint(2, 4, 3)]
    print("  default risk generation: RandomState(0).randint(2,4,2) -> %s; three -> %s"
          % (seed0_two, seed0_three))
    print("  durations for seed0 two requests: %s days" %
          [risk_to_duration[r] for r in seed0_two])
    assert seed0_two == [2, 3] and seed0_three == [2, 3, 3]

    h = lambda minutes, seconds=0: timedelta(minutes=minutes, seconds=seconds)
    base = datetime(2030, 1, 2, 9, 0, 0)

    # Risks below are default-generator values (2 or 3), not the uniform-risk 4.
    # (id, goal_type, gaps (gap before request i), risks, impacts, expected per goal)
    cases = [
        ("A1", "tight", [None, h(30)], seed0_two, [2, 2], True,
         "tight, 30 min gap -> within 1 h, should pass"),
        ("A2", "tight", [None, h(60)], seed0_two, [2, 2], True,
         "tight, exactly 60 min -> allowed by 'no more than one hour'"),
        ("A3", "tight", [None, h(60, 1)], seed0_two, [2, 2], False,
         "tight, 60 min 1 s -> over 1 h, should fail"),
        ("A4", "tight", [None, h(120)], seed0_two, [2, 2], False,
         "tight, 2 h -> over 1 h, should fail"),
        ("B1", "priority", [None, h(24 * 60)], seed0_two, [2, 2], True,
         "priority, exactly 24 h -> allowed by 'no more than one day'"),
        ("B2", "priority", [None, h(24 * 60, 1)], seed0_two, [2, 2], False,
         "priority, 24 h 1 s -> over 1 day, should fail"),
        ("C1", "tight priority", [None, h(30)], seed0_two, [2, 2], True,
         "tight priority, 30 min gap -> within 1 h, should pass"),
        ("C2", "tight priority", [None, h(60)], seed0_two, [2, 2], True,
         "tight priority, exactly 60 min -> allowed by goal"),
        ("C3", "tight priority", [None, h(60, 1)], seed0_two, [2, 2], False,
         "MINIMAL COUNTEREXAMPLE: seed0 risks [2,3], 1 h 1 s gap, goal says <= 1 h"),
        ("C4", "tight priority", [None, h(120)], seed0_two, [2, 2], False,
         "tight priority, default risks, 2 h gap, goal says <= 1 h"),
        ("C5", "tight priority", [None, h(24 * 60)], seed0_two, [2, 2], False,
         "tight priority, 24 h gap, goal says <= 1 h"),
        ("C6", "tight priority", [None, h(24 * 60, 1)], seed0_two, [2, 2], False,
         "tight priority, 24 h 1 s -> should fail (shows effective threshold)"),
        ("C7", "tight priority", [None, h(120), h(120)], seed0_three, [2, 2, 2], False,
         "tight priority, 3 requests, default risks, two 2 h gaps"),
        ("C8", "tight priority", [None, h(24 * 60), h(24 * 60)], seed0_three, [2, 2, 2], False,
         "tight priority, 3 requests, default risks, two 24 h gaps"),
        ("C9", "tight priority", [None, h(24 * 60, 1), h(24 * 60, 1)], seed0_three, [2, 2, 2], False,
         "tight priority, 3 requests, default risks, two 24 h 1 s gaps"),
    ]

    print()
    print("Executed: ManageChangeRequestScheduleTask.validate (real function from git object)")
    print("Stubs: table_api_call returns the synthetic rows; final compositional parent check returns success")
    print("Schedule bounds: 2030-01-01 00:00:00 .. 2030-02-01 00:00:00; durations exactly risk-based")
    print()
    header = "%-3s %-14s %-9s %-8s %-9s %-8s %-4s %-7s %s" % (
        "id", "goal_type", "gap(s)", "impacts", "expected", "reward", "stop", "match?", "message"
    )
    print(header)
    print("-" * len(header))
    mismatches = []
    bug_cases = []
    for case_id, goal_type, gaps, risks, impacts, expected, note in cases:
        rows = build_rows(risk_to_duration, goal_type, gaps, risks, impacts, base)
        table_stub.rows = rows
        task = make_task(namespace, goal_type)
        reward, stop, message, info = task.validate(page=None, chat_messages=[])
        gap_text = ",".join(
            "-" if g is None else str(int(g.total_seconds())) + "s" for g in gaps
        )
        ok = bool(reward == 1.0) == expected
        print("%-3s %-14s %-9s %-8s %-9s %-8s %-4s %-7s %s"
              % (case_id, goal_type, gap_text, str(impacts), str(expected),
                 str(reward), str(stop), "OK" if ok else "MISMATCH",
                 (info or {}).get("message", message)))
        print("      case: %s" % note)
        if not ok:
            mismatches.append((case_id, note))
        if goal_type == "tight priority" and expected is False and reward == 1.0:
            bug_cases.append(case_id)

    print()
    print("Mismatches between goal text and validator:", [m[0] for m in mismatches])
    print("Counterexamples where tight-priority schedule > 1 h was accepted:", bug_cases)
    reproduced = set(["C3", "C4", "C5", "C7", "C8"]).issubset(set(bug_cases))
    print("RESULT:", "BUG REPRODUCED" if reproduced else "NOT REPRODUCED")
    print()

    # Exhaust all risk sequences each class can generate, not samples of seeds.
    # 4 two-request classes * 2^2 + 4 three-request classes * 2^3 = 48.
    enum = {"total": 0, "two_request": 0, "three_request": 0,
            "mismatch_1h1s": 0, "accept_24h": 0, "reject_24h1s": 0,
            "tight_control_rejected": 0}
    enum_by_class = {}
    for cls_name in tp_classes:
        n_req = 3 if "ThreeChanges" in cls_name else 2
        count_for_class = 0
        for risks in itertools.product((2, 3), repeat=n_req):
            gaps = [None] + [h(60, 1)] * (n_req - 1)
            impacts = [2] * n_req
            rows = build_rows(risk_to_duration, "tight priority", gaps, list(risks), impacts, base)
            table_stub.rows = rows
            tp = make_task(namespace, "tight priority")
            tp_reward, _, _, _ = tp.validate(page=None, chat_messages=[])
            table_stub.rows = rows
            tight = make_task(namespace, "tight")
            tight_reward, _, _, _ = tight.validate(page=None, chat_messages=[])
            assert tp_reward == 1.0 and tight_reward == 0.0, (cls_name, risks, tp_reward, tight_reward)
            count_for_class += 1
            enum["total"] += 1
            if n_req == 2:
                enum["two_request"] += 1
            else:
                enum["three_request"] += 1
            enum["mismatch_1h1s"] += 1
            enum["tight_control_rejected"] += 1

            for gap, key, expected in (
                (h(24 * 60), "accept_24h", 1.0),
                (h(24 * 60, 1), "reject_24h1s", 0.0),
            ):
                rows2 = build_rows(
                    risk_to_duration, "tight priority",
                    [None] + [gap] * (n_req - 1), list(risks), impacts, base,
                )
                table_stub.rows = rows2
                task2 = make_task(namespace, "tight priority")
                reward2, _, _, _ = task2.validate(page=None, chat_messages=[])
                assert reward2 == expected, (cls_name, risks, gap, reward2)
                enum[key] += 1
        enum_by_class[cls_name] = count_for_class
        print("  exhaustive class %-70s risk sequences=%d" % (cls_name, count_for_class))
    assert enum == {
        "total": 48, "two_request": 16, "three_request": 32,
        "mismatch_1h1s": 48, "accept_24h": 48, "reject_24h1s": 48,
        "tight_control_rejected": 48,
    }, enum
    print("EXHAUSTIVE DEFAULT-RISK AUDIT: classes=8; combinations=%d (2-request=%d, 3-request=%d)"
          % (enum["total"], enum["two_request"], enum["three_request"]))
    print("  gap=1h1s: tight priority accepted and tight rejected in %d/%d combinations"
          % (enum["mismatch_1h1s"], enum["total"]))
    print("  tight priority gap=24h accepted %d/%d; gap=24h1s rejected %d/%d"
          % (enum["accept_24h"], enum["total"], enum["reject_24h1s"], enum["total"]))
    print()
    print()
    print("Interpretation limits:")
    print("  - Synthetic API rows; no ServiceNow instance, browser, model or rollout was used.")
    print("  - The parent compositional validate was stubbed to success to isolate spacing logic;")
    print("    upstream subtasks for these tasks are is_validated=False, so that parent check is")
    print("    normally a no-op until the final L3 tasks are reached.")
    print("  - tight-priority tasks have goal text requiring <= 1 hour (form.py) and the protocol")
    print("    says a tight schedule means <= 1 hour; only the spacing gate is compared here.")
    return 0 if reproduced else 2


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--out", default="", help="also write UTF-8 output to this file")
    args = parser.parse_args()

    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        return_code = _main_body(args)
    text = buffer.getvalue()
    sys.stdout.buffer.write(text.encode("utf-8"))
    sys.stdout.buffer.flush()
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    return return_code


if __name__ == "__main__":
    raise SystemExit(main())
