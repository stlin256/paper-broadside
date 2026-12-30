#!/usr/bin/env python3
"""Re-run the pinned SciCode inspect_ai scorer on all-generated-steps-pass cases.

This exercises the scoring/accounting method from SciCode, not a model.  It
loads eval/inspect_ai/scicode.py from the pinned commit (checked by SHA-256),
stubs its optional packages and the generated-script subprocess (which is
configured to succeed), then calls the repository's real
ScicodeEvaluator.test_code().
"""
from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
import types
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

COMMIT = "e3158ea011d4235245a547460d3688d7ccbf9900"
SCORER_PATH = "eval/inspect_ai/scicode.py"
SCORER_SHA256 = "d007ac9250ec596849ea1a71e3be78c254ff3c80163b09d1320250af5ca8194a"
SUPPLIED = {"13": (15, 5), "62": (6, 0), "76": (4, 2)}
CONTROL = ("control", 3, None)


def stub_module(name: str, **attrs):
    module = types.ModuleType(name)
    module.__dict__.update(attrs)
    sys.modules[name] = module
    return module


def load_scorer(scorer_file: Path):
    """Load the pinned source with import-only stubs for inspect_ai/scicode."""
    source = scorer_file.read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    if digest != SCORER_SHA256:
        raise SystemExit(f"{SCORER_PATH} hash mismatch: {digest}")

    class Placeholder:
        pass

    def decorator(*args, **kwargs):
        if len(args) == 1 and callable(args[0]) and not kwargs:
            return args[0]
        return lambda fn: fn

    def metric_fn(*args, **kwargs):
        if len(args) == 1 and callable(args[0]) and not kwargs:
            return args[0]
        return lambda fn: fn

    stub_module("inspect_ai", Task=Placeholder, task=decorator)
    stub_module("inspect_ai.dataset", Sample=Placeholder, hf_dataset=lambda *a, **k: None)
    stub_module(
        "inspect_ai.solver",
        solver=decorator,
        TaskState=Placeholder,
        Generate=Placeholder,
    )
    stub_module(
        "inspect_ai.scorer",
        scorer=decorator,
        mean=lambda *a, **k: (lambda values: sum(values) / len(values)),
        metric=metric_fn,
        Metric=Placeholder,
        Score=Placeholder,
        Target=Placeholder,
    )
    stub_module(
        "scicode.parse.parse",
        extract_function_name=lambda *a, **k: None,
        get_function_from_code=lambda *a, **k: None,
    )
    stub_module(
        "scicode.gen.models",
        generate_dummy_response=lambda *a, **k: "",
        extract_python_script=lambda *a, **k: "",
    )

    namespace = {"__name__": "scicode_eval_under_test", "__file__": SCORER_PATH}
    old_cwd = os.getcwd()
    # scicode.py reads ../data/*.txt at import time. This is correct for a
    # checkout's eval/inspect_ai/scicode.py path.
    os.chdir(scorer_file.resolve().parent)
    try:
        exec(compile(source.decode("utf-8"), SCORER_PATH, "exec"), namespace)
    finally:
        os.chdir(old_cwd)
    return namespace, digest


def run_case(namespace, problem_id: str, n_steps: int, supplied_idx, root: Path):
    """Create all generated-step files and call the real test_code()."""
    root = root / problem_id
    code_dir = root / "code"
    log_dir = root / "log"
    work_dir = root / "work"
    generated = code_dir / "generated_code" / "without_background"
    generated.mkdir(parents=True)
    work_dir.mkdir(parents=True)

    sub_steps = []
    for idx in range(n_steps):
        step_id = f"{problem_id}.{idx + 1}"
        sub_steps.append({"step_number": step_id, "test_cases": []})
        if idx != supplied_idx:
            # A passing generated answer. The subprocess is stubbed to return 0
            # below, so no test target or numerical data is needed.
            (generated / f"{step_id}.py").write_text(
                "# all generated steps pass\n", encoding="utf-8"
            )

    evaluator = namespace["ScicodeEvaluator"](
        h5py_file="unused_dummy_targets.h5",
        code_dir=code_dir,
        log_dir=log_dir,
        with_background=False,
    )
    old_cwd = os.getcwd()
    os.chdir(work_dir)
    try:
        result = evaluator.test_code(
            {"problem_id": problem_id, "sub_steps": sub_steps}
        )
    finally:
        os.chdir(old_cwd)
    return result, len(sub_steps)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--scorer-file",
        type=Path,
        required=True,
        help="Path to SciCode's eval/inspect_ai/scicode.py at the pinned commit",
    )
    args = parser.parse_args()
    namespace, digest = load_scorer(args.scorer_file)

    original_subprocess = subprocess
    original_run = subprocess.run

    def all_pass(*a, **k):
        return original_subprocess.CompletedProcess(a[0] if a else [], 0, "", "")

    # Only the module's test runner is replaced; the scorer's counting logic
    # remains the pinned repository code.
    namespace["subprocess"] = types.SimpleNamespace(
        run=all_pass,
        CalledProcessError=original_subprocess.CalledProcessError,
        TimeoutExpired=original_subprocess.TimeoutExpired,
    )
    print("SciCode inspect_ai scorer reproduction")
    print(f"commit: {COMMIT}")
    print(f"{SCORER_PATH} sha256: {digest}")
    print("scenario: every generated sub-step passes; the supplied step is given in the prompt")
    print()
    with tempfile.TemporaryDirectory(prefix="scicode_accounting_") as tmp:
        root = Path(tmp)
        rows = []
        for problem_id, (n_steps, supplied_idx) in SUPPLIED.items():
            result, count = run_case(namespace, problem_id, n_steps, supplied_idx, root)
            problem_correct, total_correct, total_steps = result
            rows.append((problem_id, count, result))
            print(
                f"problem {problem_id}: sub_steps={count}, supplied index={supplied_idx + 1}, "
                f"generated steps={count - 1}, returned "
                f"(problem_correct={problem_correct}, total_correct={total_correct}, "
                f"total_steps={total_steps})"
            )
            assert result == (0, n_steps - 1, n_steps), result

        control_id, control_n, control_skip = CONTROL
        result, count = run_case(namespace, control_id, control_n, control_skip, root)
        print(
            f"control problem (no supplied step): sub_steps={count}, generated steps={count}, "
            f"returned (problem_correct={result[0]}, total_correct={result[1]}, "
            f"total_steps={result[2]})"
        )
        assert result == (1, control_n, control_n), result

        print()
        print("Paper test split: 65 main problems / 288 evaluated subproblems.")
        print("Current published split: 291 sub_steps, including the 3 supplied steps.")
        print("With every generated step passing, the scorer returns 288/291 correct:")
        print(f"  subproblem aggregate ceiling = {288 / 291 * 100:.4f}%")
        print("Three problems can never satisfy total_correct == total_steps:")
        print(f"  main-problem ceiling = {62 / 65 * 100:.4f}% (62/65)")
        print("done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
