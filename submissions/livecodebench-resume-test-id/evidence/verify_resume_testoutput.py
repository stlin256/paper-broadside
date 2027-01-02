#!/usr/bin/env python3
# SPDX-License-Identifier: MITNC-1.0
# Original verification code (MITNC-1.0, No Claude); its output is CC BY 4.0.
"""Reproduce the resume-filter defect in LiveCodeBench at a pinned commit.

The script imports the real runner/main.py and the real test_output_metrics at
runtime from the pinned repository passed as --repo. Optional third-party imports that are absent here are
replaced with tiny empty stubs; no model generation or network access is used.
Only our own synthetic benchmark rows and old-result rows are supplied.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import platform
import subprocess
import sys
import tempfile
import types
from argparse import Namespace
from pathlib import Path

EXPECTED_COMMIT = "28fef95ea8c9f7a547c8329f2cd3d32b92c1fa24"
REPO: Path


def git(*args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(REPO), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    global REPO
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True, type=Path)
    parsed = parser.parse_args()
    REPO = parsed.repo.resolve()
    head = git("rev-parse", "HEAD")
    dirty = git("status", "--porcelain")
    print("[version]")
    print("python:", platform.python_version())
    print("platform:", platform.platform())
    print("repo: <repo> (path supplied with --repo; local paths normalized in this log)")
    print("commit:", head)
    print("expected_commit:", EXPECTED_COMMIT)
    print("worktree_clean:", dirty == "")
    assert head == EXPECTED_COMMIT, "unexpected commit"
    assert dirty == "", "repo worktree must be clean"

    files = [
        "lcb_runner/runner/main.py",
        "lcb_runner/runner/scenario_router.py",
        "lcb_runner/evaluation/compute_test_output_prediction_metrics.py",
        "lcb_runner/benchmarks/test_output_prediction.py",
        "lcb_runner/prompts/test_output_prediction.py",
        "README.md",
    ]
    print("[fixed_source_sha256]")
    for rel in files:
        print(rel, sha256(REPO / rel))

    # main.py imports parser (torch), benchmarks (datasets), prompts (anthropic)
    # and base_runner (tqdm). None are used by the real code path under test:
    # get_args/build_prompt_benchmark/build_runner/get_metrics are replaced.
    n_imports = {
        "torch": types.SimpleNamespace(
            cuda=types.SimpleNamespace(device_count=lambda: 0)
        ),
        "datasets": types.SimpleNamespace(load_dataset=lambda *a, **k: []),
        "tqdm": types.SimpleNamespace(tqdm=lambda x=None, **k: x if x is not None else []),
        "anthropic": types.SimpleNamespace(HUMAN_PROMPT="\n\nHuman:", AI_PROMPT="\n\nAssistant:"),
    }
    print("[optional_import_mode]")
    for name, attrs in n_imports.items():
        try:
            __import__(name)
            print(name, "real")
        except Exception:
            module = types.ModuleType(name)
            for key, value in vars(attrs).items():
                setattr(module, key, value)
            sys.modules[name] = module
            print(name, "stub")

    # Some prompt modules open fixture paths relative to the repository root.
    os.chdir(REPO)
    sys.path.insert(0, str(REPO))
    import numpy as np  # noqa: F401
    from lcb_runner.evaluation.compute_test_output_prediction_metrics import test_output_metrics
    from lcb_runner.runner import main as M
    from lcb_runner.utils.scenarios import Scenario

    print("numpy:", np.__version__)
    print("main_module:", Path(M.__file__).resolve().relative_to(REPO).as_posix())

    class Row:
        def __init__(self, qid: str, tid: int):
            self.question_id = qid
            self.test_id = tid

        def insert_output(self, output_list, pred_list):
            return {
                "question_id": self.question_id,
                "test_id": self.test_id,
                "output_list": output_list,
                "pred_list": pred_list,
            }

        def __repr__(self):
            return f"{self.question_id}/{self.test_id}"

    fake_model = types.SimpleNamespace(model_repr="fake", model_style=None)

    def run_resume(rows, old_saved):
        captured = {}

        class FakeRunner:
            def run_main(self, remaining, fmt):
                captured["remaining"] = [(r.question_id, r.test_id) for r in remaining]
                return [
                    [f"assert f() == {r.test_id}"] for r in remaining
                ]

        def fake_get_metrics(scenario, args, bench, combined):
            captured["benchmark_len"] = len(bench)
            captured["generations_len"] = len(combined)
            captured["eval_sample_count"] = len(
                [b for b in bench]
            )
            # Empty dict: main only writes the generation file we inspect.
            return [{"pass@1": 0.0}, {}, []]

        with tempfile.TemporaryDirectory(prefix="lcb_resume_verify_") as tmp:
            out_path = Path(tmp) / "Scenario.testoutputprediction_1_0.2.json"
            out_path.write_text(json.dumps(old_saved), encoding="utf-8")
            args = Namespace(
                model="fake",
                scenario=Scenario.testoutputprediction,
                n=1,
                temperature=0.2,
                cot_code_execution=False,
                debug=False,
                evaluate=True,
                continue_existing=True,
                continue_existing_with_eval=False,
                codegen_n=10,
            )
            saved_funcs = (
                M.get_args,
                M.LanguageModelStore,
                M.build_prompt_benchmark,
                M.get_output_path,
                M.build_runner,
                M.get_metrics,
            )
            M.get_args = lambda: args
            M.LanguageModelStore = {"fake": fake_model}
            M.build_prompt_benchmark = lambda a: (rows, None)
            M.get_output_path = lambda repr_, a: str(out_path)
            M.build_runner = lambda a, m: FakeRunner()
            M.get_metrics = fake_get_metrics
            try:
                M.main()
            finally:
                (
                    M.get_args,
                    M.LanguageModelStore,
                    M.build_prompt_benchmark,
                    M.get_output_path,
                    M.build_runner,
                    M.get_metrics,
                ) = saved_funcs
            saved_rows = json.loads(out_path.read_text(encoding="utf-8"))
        captured["saved"] = [(r["question_id"], r["test_id"]) for r in saved_rows]
        return captured

    def old_row(qid: str, tid: int):
        return {
            "question_id": qid,
            "test_id": tid,
            "output_list": [f"assert f() == {tid}"],
            "pred_list": [f"assert f() == {tid}"],
        }

    def empty_old_row(qid: str, tid: int):
        return {
            "question_id": qid,
            "test_id": tid,
            "output_list": [],
            "pred_list": [],
        }

    # ---- Normal control: unique question_id per row. ----
    control_rows = [Row("q1", 0), Row("q2", 0), Row("q3", 0), Row("q4", 0)]
    control = run_resume(control_rows, [old_row("q1", 0)])
    print("\n[control: four unique question_ids, old result q1/0]")
    print("expected_remaining:", [("q2", 0), ("q3", 0), ("q4", 0)])
    print("actual_remaining:  ", control["remaining"])
    print("saved_rows:        ", control["saved"])
    print("benchmark_len:", control["benchmark_len"], "generations_len:", control["generations_len"])
    assert control["remaining"] == [("q2", 0), ("q3", 0), ("q4", 0)]
    assert control["saved"] == [("q1", 0), ("q2", 0), ("q3", 0), ("q4", 0)]
    assert control["benchmark_len"] == 4 and control["generations_len"] == 4
    ctrl_samples = [{"output": "0"} for _ in range(4)]
    ctrl_gens = [["0"] for _ in range(4)]
    ctrl_metrics, ctrl_results = test_output_metrics(ctrl_samples, ctrl_gens, k_list=[1])
    print("real test_output_metrics pass@1:", ctrl_metrics["pass@1"])
    assert ctrl_metrics["pass@1"] == 1.0

    # ---- Minimal counterexample: two test_ids share question_id q1. ----
    case_rows = [Row("q1", 0), Row("q1", 1), Row("q2", 0), Row("q2", 1)]
    case = run_resume(case_rows, [old_row("q1", 0)])
    expected_remaining = [("q1", 1), ("q2", 0), ("q2", 1)]
    skipped = [pair for pair in expected_remaining if pair not in case["remaining"]]
    print("\n[case: two test_ids share q1, old result only q1/0]")
    print("expected_remaining:", expected_remaining)
    print("actual_remaining:  ", case["remaining"])
    print("skipped_unfinished: ", skipped)
    print("saved_rows:        ", case["saved"])
    print("benchmark_len:", case["benchmark_len"], "generations_len:", case["generations_len"])
    assert case["remaining"] == [("q2", 0), ("q2", 1)]
    assert skipped == [("q1", 1)]
    assert case["saved"] == [("q1", 0), ("q2", 0), ("q2", 1)]
    assert case["benchmark_len"] == 4 and case["generations_len"] == 3

    # Feed the counts main() just produced to the real metric function.
    case_samples = [{"output": "0"} for _ in range(case["benchmark_len"])]
    case_gens = [["0"] for _ in range(case["generations_len"])]
    try:
        test_output_metrics(case_samples, case_gens, k_list=[1])
        raise AssertionError("expected IndexError from test_output_metrics")
    except IndexError as exc:
        print("real test_output_metrics raised:", type(exc).__name__, str(exc))

    # Minimal partial-result input directly matched to the empty-output filter:
    # q1/0 is nonempty, q1/1 is explicitly present but empty.  Lines 44-48
    # drop the empty row, while the surviving q1/0 still blocks q1/1 by id.
    partial_old = [old_row("q1", 0), empty_old_row("q1", 1)]
    partial = run_resume(case_rows, partial_old)
    print("\n[case B: stored q1/0 nonempty plus stored q1/1 with empty output_list]")
    print("stored before filter:", [(r["question_id"], r["test_id"], len(r["output_list"])) for r in partial_old])
    print("expected_remaining:", expected_remaining)
    print("actual_remaining:  ", partial["remaining"])
    print("saved_rows:        ", partial["saved"])
    print("benchmark_len:", partial["benchmark_len"], "generations_len:", partial["generations_len"])
    assert partial["remaining"] == [("q2", 0), ("q2", 1)]
    assert partial["saved"] == [("q1", 0), ("q2", 0), ("q2", 1)]
    assert partial["benchmark_len"] == 4 and partial["generations_len"] == 3
    partial_samples = [{"output": "0"} for _ in range(partial["benchmark_len"])]
    partial_gens = [["0"] for _ in range(partial["generations_len"])]
    try:
        test_output_metrics(partial_samples, partial_gens, k_list=[1])
        raise AssertionError("expected IndexError from partial-result test")
    except IndexError as exc:
        print("real test_output_metrics raised:", type(exc).__name__, str(exc))

    print("\nRESULT: REPRODUCED (resume filter skips q1/1; real metrics then raise IndexError)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
