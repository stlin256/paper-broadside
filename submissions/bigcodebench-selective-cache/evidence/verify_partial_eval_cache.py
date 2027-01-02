#!/usr/bin/env python3
# SPDX-License-Identifier: MITNC-1.0
"""Minimal check of BigCodeBench's partial-result reuse after --selective_evaluate.

Original script: MITNC-1.0. Its produced output/log: CC BY 4.0.
No third-party source or data is embedded. The relevant BigCodeBench modules are
read at run time from git objects of the pinned commit and executed with small
stubs for optional/heavy dependencies (network loaders, process pool, sandbox and
the code executor). The aggregation/caching logic itself is the repository code.

Usage:
    python verify_partial_eval_cache.py [--repo PATH] [--output FILE]
"""

import argparse
import builtins
import contextlib
import io
import json
import os
import pickle
import shutil
import subprocess
import sys
import tempfile
import types
from concurrent.futures import Future
from pathlib import Path


COMMIT = "09dd993f46c3fbf3a799465bb96d524edcb0b199"


def git_show(repo: Path, relpath: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), "show", f"{COMMIT}:{relpath}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"cannot read {relpath} at {COMMIT}: "
            + proc.stderr.decode("utf-8", "replace")
        )
    return proc.stdout.decode("utf-8")


def make_stub(name: str, **attrs):
    mod = types.ModuleType(name)
    for key, value in attrs.items():
        setattr(mod, key, value)
    sys.modules[name] = mod
    return mod


@contextlib.contextmanager
def _temp_dir_context():
    path = tempfile.mkdtemp(prefix="bcb_stub_")
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


class InlineExecutor:
    """Stand-in for ProcessPoolExecutor: runs submitted callables in-process."""

    def __init__(self, max_workers=None):
        self.max_workers = max_workers

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def submit(self, fn, *args, **kwargs):
        future = Future()
        try:
            future.set_result(fn(*args, **kwargs))
        except BaseException as exc:  # surface failures through the Future
            future.set_exception(exc)
        return future


def install_dependency_stubs():
    """Stub only unavailable/heavy optional dependencies."""
    make_stub("appdirs", user_cache_dir=lambda name: os.path.join(tempfile.gettempdir(), name))
    make_stub("tempdir", TempDir=_temp_dir_context)
    make_stub("wget", download=lambda url, out: out)
    make_stub("datasets", load_dataset=lambda *a, **k: None)
    make_stub(
        "termcolor",
        colored=lambda text, color=None, *a, **k: text,
        cprint=lambda text, color=None, *a, **k: print(text),
    )
    make_stub("tqdm", tqdm=lambda it=None, *a, **k: it)
    make_stub("gradio_client", Client=object, handle_file=lambda x: x)
    make_stub("e2b", Sandbox=object)


def load_modules(repo: Path):
    install_dependency_stubs()

    def exec_from_git(relpath, modname, module=None):
        src = git_show(repo, relpath)
        if module is None:
            module = types.ModuleType(modname)
            module.__path__ = []
            sys.modules[modname] = module
        module.__file__ = f"<git:{COMMIT}:{relpath}>"
        exec(compile(src, module.__file__, "exec"), module.__dict__)
        return module

    # Package placeholders so that real submodules can be registered.
    bcb_pkg = make_stub("bigcodebench")
    bcb_pkg.__path__ = []
    gen_pkg = make_stub("bigcodebench.gen")
    gen_pkg.__path__ = []
    make_stub("bigcodebench.gen.util", trusted_check=lambda *a, **k: None)
    make_stub("bigcodebench.generate", run_codegen=lambda *a, **k: None)

    eval_pkg = make_stub("bigcodebench.eval")
    eval_pkg.__path__ = []
    exec_from_git("bigcodebench/eval/utils.py", "bigcodebench.eval.utils")
    exec_from_git("bigcodebench/eval/_special_oracle.py", "bigcodebench.eval._special_oracle")
    exec_from_git("bigcodebench/eval/__init__.py", "bigcodebench.eval", module=eval_pkg)

    data_utils = exec_from_git("bigcodebench/data/utils.py", "bigcodebench.data.utils")
    data_pkg = make_stub(
        "bigcodebench.data",
        load_solutions=data_utils.load_solutions,
        write_directory=data_utils.write_directory,
        write_jsonl=data_utils.write_jsonl,
        get_bigcodebench=lambda *a, **k: None,
        get_bigcodebench_hash=lambda *a, **k: None,
    )
    data_pkg.__path__ = []
    bcb_pkg.data = data_pkg
    bcb_pkg.eval = eval_pkg

    evaluate_mod = exec_from_git("bigcodebench/evaluate.py", "bigcodebench.evaluate")
    return evaluate_mod, eval_pkg, data_utils


def make_problem(index: int):
    task_id = f"BigCodeBench/{index}"
    return {
        "task_id": task_id,
        "complete_prompt": "def task_func():\n    \"\"\"Synthetic task.\"\"\"\n",
        "instruct_prompt": "Synthetic task.",
        "canonical_solution": "    return 1\n",
        "code_prompt": "def task_func():\n",
        "test": "class TestCases:\n    pass\n",
        "entry_point": "task_func",
    }


def write_samples(path: Path):
    rows = []
    for index in (0, 1, 2):
        # two samples per task; only task 0 passes
        marker = "PASS_SENTINEL" if index == 0 else "FAIL_SENTINEL"
        for _ in range(2):
            rows.append({"task_id": f"BigCodeBench/{index}", "solution": marker})
    with open(path, "w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def instrument(evaluate_mod, eval_pkg, data_utils, cache_dir: Path, problems):
    evaluate_mod.CACHE_DIR = str(cache_dir)
    evaluate_mod.get_bigcodebench = lambda subset="full": problems
    evaluate_mod.get_bigcodebench_hash = lambda subset="full": "synthetic-full"
    evaluate_mod.load_solutions = data_utils.load_solutions
    evaluate_mod.ProcessPoolExecutor = InlineExecutor
    evaluate_mod.trusted_check = lambda code, test_code, task_id, *a, **k: {
        "task_id": task_id,
        "time": 0.01,
    }

    def fake_untrusted_check(solution, test_code, entry_point, *a, **k):
        if "PASS_SENTINEL" in solution:
            return eval_pkg.PASS, {}
        return eval_pkg.FAIL, {}

    evaluate_mod.untrusted_check = fake_untrusted_check


def run_evaluate(evaluate_mod, samples: Path, selective: str):
    old_input = builtins.input
    builtins.input = lambda prompt="": "y"
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            evaluate_mod.evaluate(
                split="complete",
                subset="full",
                samples=str(samples),
                execution="local",
                selective_evaluate=selective,
                calibrated=False,
                parallel=1,
                pass_k="1",
                save_pass_rate=True,
            )
    finally:
        builtins.input = old_input
    return buf.getvalue()


def summarize(result_path: Path, cache_path: Path):
    with open(result_path, "r", encoding="utf-8") as handle:
        eval_data = json.load(handle)
    pass_path = Path(str(result_path).replace("eval_results.json", "pass_at_k.json"))
    with open(pass_path, "r", encoding="utf-8") as handle:
        pass_data = json.load(handle)
    cache_keys = []
    if cache_path.exists():
        with open(cache_path, "rb") as handle:
            cache_keys = sorted(pickle.load(handle).keys())
    return {
        "eval_task_count": len(eval_data["eval"]),
        "eval_task_ids": sorted(eval_data["eval"].keys()),
        "pass_at_k": pass_data,
        "groundtruth_cache_keys": cache_keys,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    repo = Path(args.repo)
    head = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        stdout=subprocess.PIPE,
        check=True,
    ).stdout.decode().strip()

    lines = []
    root = None

    def say(text=""):
        text = str(text)
        if root is not None:
            text = text.replace(str(root), "<tmp>")
        text = text.replace(str(repo.resolve()), "<repo>").replace(str(repo), "<repo>")
        lines.append(str(text))
        print(text)

    say("BigCodeBench partial-result reuse check")
    say("repo: <repo> (path supplied with --repo; local paths normalized in this log)")
    say(f"HEAD: {head} (pinned commit: {COMMIT})")
    say("script license: MITNC-1.0; output license: CC BY 4.0")
    say("source loaded from git objects at run time; no repository source embedded")
    say()

    evaluate_mod, eval_pkg, data_utils = load_modules(repo)
    problems = {f"BigCodeBench/{i}": make_problem(i) for i in (0, 1, 2)}
    expected_full = 1.0 / 3.0
    say(f"dataset: 3 synthetic tasks; 2 samples each; task 0 passes, tasks 1-2 fail")
    say(f"expected full-set pass@1 by definition: 1/3 = {expected_full:.3f}")
    say()

    root = Path(tempfile.mkdtemp(prefix="bcb_partial_cache_"))
    try:
        # ---------------- Normal control: fresh files, full run ----------------
        control_dir = root / "control"
        control_dir.mkdir()
        control_samples = control_dir / "control.jsonl"
        write_samples(control_samples)
        control_cache = control_dir / "cache"
        instrument(evaluate_mod, eval_pkg, data_utils, control_cache, problems)
        out = run_evaluate(evaluate_mod, control_samples, "")
        result = summarize(control_dir / "control_eval_results.json", control_cache / "synthetic-full.pkl")
        say("=== CONTROL: full run, fresh result file and fresh ground-truth cache ===")
        say(out.rstrip())
        say("summary: " + json.dumps(result, ensure_ascii=True, sort_keys=True))
        say()

        # ---------------- Case: selective run first, then full run ----------------
        case_dir = root / "case"
        case_dir.mkdir()
        case_samples = case_dir / "samples.jsonl"
        write_samples(case_samples)
        case_cache = case_dir / "cache"
        instrument(evaluate_mod, eval_pkg, data_utils, case_cache, problems)

        out1 = run_evaluate(evaluate_mod, case_samples, "BigCodeBench/0,BigCodeBench/1")
        first = summarize(case_dir / "samples_eval_results.json", case_cache / "synthetic-full.pkl")
        say("=== CASE 1: --selective_evaluate BigCodeBench/0,BigCodeBench/1 ===")
        say(out1.rstrip())
        say("summary: " + json.dumps(first, ensure_ascii=True, sort_keys=True))
        say()

        out2 = run_evaluate(evaluate_mod, case_samples, "")
        second = summarize(case_dir / "samples_eval_results.json", case_cache / "synthetic-full.pkl")
        say("=== CASE 2: same samples file, NO --selective_evaluate (full run) ===")
        say(out2.rstrip())
        say("summary: " + json.dumps(second, ensure_ascii=True, sort_keys=True))
        say()

        say("=== CACHE-HIT CHECK: compare actual scored task-id sets ===")
        say("CASE 1 actual scored task ids: " + ", ".join(first["eval_task_ids"]))
        say("CASE 2 actual scored task ids: " + ", ".join(second["eval_task_ids"]))
        fresh_dir = root / "fresh_after_case"
        fresh_dir.mkdir()
        fresh_samples = fresh_dir / "samples.jsonl"
        shutil.copyfile(case_samples, fresh_samples)
        fresh_cache = fresh_dir / "fresh_cache"
        instrument(evaluate_mod, eval_pkg, data_utils, fresh_cache, problems)
        out_fresh = run_evaluate(evaluate_mod, fresh_samples, "")
        fresh = summarize(fresh_dir / "samples_eval_results.json", fresh_cache / "synthetic-full.pkl")
        say("FRESH RESULT+CACHE actual scored task ids: " + ", ".join(fresh["eval_task_ids"]))
        say("FRESH RESULT+CACHE pass@1: " + str(fresh["pass_at_k"].get("pass@1")))
        assert first["eval_task_ids"] == ["BigCodeBench/0", "BigCodeBench/1"]
        assert second["eval_task_ids"] == ["BigCodeBench/0", "BigCodeBench/1"]
        assert fresh["eval_task_ids"] == [
            "BigCodeBench/0", "BigCodeBench/1", "BigCodeBench/2"
        ]
        assert abs(fresh["pass_at_k"]["pass@1"] - expected_full) < 1e-12
        say()

        reported = second["pass_at_k"].get("pass@1")
        say("=== VERDICT ===")
        say(f"full run reported pass@1 = {reported}")
        say(f"expected over all 3 tasks   = {expected_full:.6f}")
        say(f"tasks actually scored       = {second['eval_task_count']} of 3")
        say(f"metadata written            = split={second['pass_at_k'].get('split')!r}, "
            f"subset={second['pass_at_k'].get('subset')!r}, "
            f"groundtruth_pass_rate={second['pass_at_k'].get('gt_pass_rate')!r}")
        say("ground-truth cache keys after CASE 1: " + ", ".join(first["groundtruth_cache_keys"]))
        say("ground-truth cache keys after CASE 2: " + ", ".join(second["groundtruth_cache_keys"]))
        say()
        say("Please also review CASE 2 stdout above for the printed split/subset label.")
        say()

        # The documented remedy for cached results is to delete the result file.
        # Restore the cache directory used by CASE 1/2 first: the fresh control
        # above changed the module-level CACHE_DIR and must not mask this branch.
        instrument(evaluate_mod, eval_pkg, data_utils, case_cache, problems)
        assert evaluate_mod.CACHE_DIR == str(case_cache)
        say("=== CASE 3 CACHE TARGET: restored original case_cache; assertion passed ===")
        for name in ("samples_eval_results.json", "samples_pass_at_k.json"):
            path = case_dir / name
            if path.exists():
                path.unlink()
        say("=== CASE 3: delete samples_eval_results.json (documented rerun remedy), "
            "then full run ===")
        try:
            out3 = run_evaluate(evaluate_mod, case_samples, "")
            third_keys = []
            cache_path = case_cache / "synthetic-full.pkl"
            if cache_path.exists():
                with open(cache_path, "rb") as handle:
                    third_keys = sorted(pickle.load(handle).keys())
            say("CASE 3 completed without an exception")
            say(out3.rstrip())
            say("ground-truth cache keys after CASE 3: " + ", ".join(third_keys))
        except BaseException as exc:
            say(f"CASE 3 raised {type(exc).__name__}: {exc}")
            cache_path = case_cache / "synthetic-full.pkl"
            third_keys = []
            if cache_path.exists():
                with open(cache_path, "rb") as handle:
                    third_keys = sorted(pickle.load(handle).keys())
            say("ground-truth cache keys after CASE 3: " + ", ".join(third_keys))
        say()
    finally:
        shutil.rmtree(root, ignore_errors=True)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
