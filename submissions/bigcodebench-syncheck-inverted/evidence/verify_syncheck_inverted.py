#!/usr/bin/env python3
# SPDX-License-Identifier: MITNC-1.0
"""Run BigCodeBench's real syncheck.script() on synthetic sample counts.

Original script: MITNC-1.0. Its produced output/log: CC BY 4.0.
No third-party source or data is embedded. bigcodebench/syncheck.py is read
from a git object of the pinned commit at run time. Only the termcolor module,
the dataset provider and load_solutions are replaced by small stubs, because
the real ones need network downloads and the full dataset.

Usage:
    python verify_syncheck_inverted.py --repo PATH [--output FILE]

The repository can also be supplied with the BCB_REPO environment variable.
If neither is given, the git top-level directory containing the current
directory is used. There is no machine-specific default path in this file.
"""

import argparse
import contextlib
import io
import os
import subprocess
import sys
import types
from pathlib import Path


COMMIT = "09dd993f46c3fbf3a799465bb96d524edcb0b199"
TASK_SOLUTION = "def task_func():\n    return 1\n"


def run(cmd, cwd=None):
    return subprocess.run(
        cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )


def resolve_repo(explicit):
    if explicit:
        return Path(explicit)
    env = os.environ.get("BCB_REPO")
    if env:
        return Path(env)
    proc = run(["git", "rev-parse", "--show-toplevel"])
    if proc.returncode == 0:
        return Path(proc.stdout.decode("utf-8", "replace").strip())
    raise SystemExit(
        "无法定位仓库：请传 --repo PATH，或设置 BCB_REPO，或在 git 仓库内运行。"
    )


def git_show(repo: Path, relpath: str) -> str:
    proc = run(["git", "-C", str(repo), "show", f"{COMMIT}:{relpath}"])
    if proc.returncode != 0:
        raise RuntimeError(
            f"cannot read {relpath} at {COMMIT}: "
            + proc.stderr.decode("utf-8", "replace")
        )
    return proc.stdout.decode("utf-8")


def load_real_syncheck(repo: Path, state):
    """Execute the repository's syncheck.py with stubbed data providers."""
    src = git_show(repo, "bigcodebench/syncheck.py")

    class ColoredStub(types.ModuleType):
        pass

    termcolor = ColoredStub("termcolor")
    termcolor.colored = lambda text, color=None, *a, **k: text
    sys.modules["termcolor"] = termcolor

    bcb = types.ModuleType("bigcodebench")
    bcb.__path__ = []
    data = types.ModuleType("bigcodebench.data")

    def load_solutions(samples):
        if samples != "synthetic-samples":
            raise AssertionError("load_solutions should be called with the stub path")
        for row in state["solutions"]:
            yield dict(row)

    def get_bigcodebench(*args, **kwargs):
        return state["dataset"]

    data.load_solutions = load_solutions
    data.get_bigcodebench = get_bigcodebench
    bcb.data = data
    sys.modules["bigcodebench"] = bcb
    sys.modules["bigcodebench.data"] = data

    module = types.ModuleType("bigcodebench.syncheck")
    module.__file__ = f"<git:{COMMIT}:bigcodebench/syncheck.py>"
    sys.modules["bigcodebench.syncheck"] = module
    exec(compile(src, module.__file__, "exec"), module.__dict__)
    return module


def make_problem(task_id: str):
    return {
        "task_id": task_id,
        "complete_prompt": "def task_func():\n",
        "entry_point": "task_func",
    }


def make_rows(task_id: str, count: int):
    return [
        {
            "task_id": task_id,
            "solution": TASK_SOLUTION,
            "_identifier": f"{task_id} (synthetic sample {i})",
        }
        for i in range(count)
    ]


def call_script(module, nsample_check):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        module.script(
            samples="synthetic-samples",
            nsample_check=nsample_check,
            verbose=False,
        )
    return buf.getvalue()


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default=None)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    repo = resolve_repo(args.repo).resolve()
    head = run(["git", "-C", str(repo), "rev-parse", "HEAD"]).stdout.decode().strip()
    lines = []

    def say(text=""):
        lines.append(str(text))
        print(text)

    say("BigCodeBench syncheck completeness-condition check")
    say("repo: <repo> (path supplied with --repo; local paths normalized in this log)")
    say(f"HEAD: {head}")
    say(f"pinned commit read for source: {COMMIT}")
    say("script license: MITNC-1.0; output license: CC BY 4.0")
    say("dataset provider and load_solutions are synthetic stubs")
    say("the executed script() and syntax_check() are the repository code")
    say("expected reading: 'nsample_check=2' means 2 samples are expected;")
    say("the script's own warning says 'only has N samples! But 2 are expected.'")
    say()

    state = {"dataset": {}, "solutions": []}
    module = load_real_syncheck(repo, state)

    # Normal control: the sample-count check is disabled.
    state["dataset"] = {tid: make_problem(tid) for tid in ("Task/1", "Task/2", "Task/3")}
    state["solutions"] = (
        make_rows("Task/1", 1) + make_rows("Task/2", 2) + make_rows("Task/3", 3)
    )
    out = call_script(module, None)
    say("=== CONTROL: nsample_check=None, tasks with 1/2/3 samples present ===")
    say(out.rstrip())
    say("control observed: no missing-task warning; completeness check skipped")
    say()

    observations = {}
    for count in (1, 2, 3):
        tid = f"Task/N{count}"
        state["dataset"] = {tid: make_problem(tid)}
        state["solutions"] = make_rows(tid, count)
        out = call_script(module, 2)
        warned = "only has" in out
        complete = "tasks complete!" in out
        incomplete = "tasks incomplete!" in out
        observations[count] = {
            "warned": warned,
            "summary_complete": complete,
            "summary_incomplete": incomplete,
        }
        say(f"=== CASE nfiles={count} (single task, nsample_check=2) ===")
        say(out.rstrip())
        say(
            f"observed: warned={warned}, summary_complete={complete}, "
            f"summary_incomplete={incomplete}"
        )
        say()

    # Zero samples take the earlier missing-task branch, before the comparator.
    state["dataset"] = {"Task/N0": make_problem("Task/N0")}
    state["solutions"] = []
    out = call_script(module, 2)
    assert "Task/N0 is missing!" in out and "only has" not in out
    say("=== ZERO-SAMPLE BOUNDARY (single task, nsample_check=2) ===")
    say(out.rstrip())
    say("zero observed: missing-task branch; not governed by the nfiles <= nsample_check comparison")
    say()

    # Aggregate: under-sampled, exact, and over-sampled tasks in one run.
    state["dataset"] = {tid: make_problem(tid) for tid in ("Task/1", "Task/2", "Task/3")}
    state["solutions"] = (
        make_rows("Task/1", 1) + make_rows("Task/2", 2) + make_rows("Task/3", 3)
    )
    out = call_script(module, 2)
    say("=== AGGREGATE: tasks with 1, 2, and 3 samples, nsample_check=2 ===")
    say(out.rstrip())
    say()

    say("=== VERDICT (nsample_check=2) ===")
    expected = {1: "incomplete", 2: "complete", 3: "complete"}
    for count in (1, 2, 3):
        obs = observations[count]
        actual = (
            "incomplete"
            if obs["summary_incomplete"]
            else ("complete" if obs["summary_complete"] else "neither")
        )
        say(
            f"nfiles={count}: expected={expected[count]}; actual summary={actual}; "
            f"warning_printed={obs['warned']}; "
            f"{'MATCH' if actual == expected[count] else 'MISMATCH'}"
        )
    say()
    say("Note: with the warning text 'only has N samples! But K are expected',")
    say("the 1-sample task should be warned while the 3-sample task should not.")

    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
