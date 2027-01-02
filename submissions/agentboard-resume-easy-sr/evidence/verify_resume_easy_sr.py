#!/usr/bin/env python3
"""Check AgentBoard's resumed-task metric record without running an LLM.

The script reads eval_main.py and SummaryLogger from the fixed git commit.
Only external services and heavyweight presentation dependencies are stubbed:
the real main(), skip branch, argument parser, and log_run_result run.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import types
from pathlib import Path

import yaml


COMMIT = "bb7255e2daf1989069a186dad9e53f70680961db"
SHA256 = {
    "agentboard/eval_main.py": "287562667ceedd26f7faddecc76cbb87414eac736c7fd4be1fead7698bd28237",
    "agentboard/utils/logging/logger.py": "3c3fe61780970182ce01f7c274b76666131eaa467715fc8c36031c4043c9005e",
}


def git_blob(repo: Path, relpath: str) -> bytes:
    return subprocess.check_output(
        ["git", "-C", str(repo), "show", f"{COMMIT}:{relpath}"]
    )


def module(name: str, **attrs) -> types.ModuleType:
    m = types.ModuleType(name)
    for key, value in attrs.items():
        setattr(m, key, value)
    sys.modules[name] = m
    return m


class DummySummaryLogger:
    """Placeholder only for the small live evaluation task."""


class DummyTable:
    """Minimal wandb.Table used while running the real summary writer."""

    def __init__(self, *args, **kwargs):
        self.rows = []

    def add_data(self, *args):
        self.rows.append(args)


def make_task(easy_sr: float, hard_sr: float, easy_pr: float, hard_pr: float):
    class Task:
        def evaluate(self):
            # Means are 0.5, 0.5, and 0.75; hard/easy values are distinct.
            return (
                [1, 0],
                [0.8, 0.2],
                [1.0, 0.5],
                [],
                easy_sr,
                hard_sr,
                easy_pr,
                hard_pr,
            )

    return Task()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True, type=Path)
    args = parser.parse_args()
    repo = args.repo.resolve()

    head = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
    ).strip()
    print("AgentBoard commit:", head)
    assert head == COMMIT, (head, COMMIT)

    blobs = {}
    for rel, expected in SHA256.items():
        data = git_blob(repo, rel)
        got = hashlib.sha256(data).hexdigest()
        print(f"sha256 {got}  {rel}")
        assert got == expected, (rel, got, expected)
        blobs[rel] = data.decode("utf-8")

    for i, line in enumerate(
        blobs["agentboard/eval_main.py"].splitlines(), start=1
    ):
        if 149 <= i <= 155:
            print(f"eval_main.py:{i}: {line}")
    for i, line in enumerate(
        blobs["agentboard/utils/logging/logger.py"].splitlines(), start=1
    ):
        if 40 <= i <= 49:
            print(f"logger.py:{i}: {line}")

    # Presentation and external-service modules are not part of the tested path.
    for name in ["plotly", "plotly.graph_objects", "plotly.subplots", "plotly.express"]:
        module(name)
    module("plotly", graph_objects=sys.modules["plotly.graph_objects"])
    module("plotly.subplots", make_subplots=lambda *a, **k: None)
    module("plotly.express")
    module("matplotlib")
    module("matplotlib.pyplot")
    module("pandas")
    module(
        "wandb",
        init=lambda *a, **k: None,
        Table=DummyTable,
        log=lambda *a, **k: None,
    )
    module("dotenv", load_dotenv=lambda *a, **k: None)

    # Load the real SummaryLogger class, with only plotting imports stubbed.
    logger_path = repo / "agentboard/utils/logging/logger.py"
    logger_spec = importlib.util.spec_from_file_location(
        "agentboard_real_summary_logger", logger_path
    )
    assert logger_spec and logger_spec.loader
    real_logger = importlib.util.module_from_spec(logger_spec)
    logger_spec.loader.exec_module(real_logger)
    # Keep the real metric aggregation and file append; skip only the later
    # baseline/radar visualisations, which need a live W&B run and pandas.
    real_logger.SummaryLogger.log_summary = lambda self: self.log_summary_metric()
    sys.modules["utils.logging.logger"] = real_logger

    # Lightweight package placeholders for the real logger import.
    utils = module("utils")
    utils.__path__ = []
    logging_pkg = module("utils.logging")
    logging_pkg.__path__ = []
    utils.logging = logging_pkg
    logging_pkg.logger = real_logger

    class FakeLog:
        def info(self, *args, **kwargs):
            pass

        def finish(self, *args, **kwargs):
            pass

    logging_pkg.agent_logger = module(
        "utils.logging.agent_logger", AgentLogger=lambda *a, **k: FakeLog()
    )
    module("llm", load_llm=lambda *a, **k: object())

    task_calls = []
    fresh_values = {"easy_sr": 0.4, "hard_sr": 0.1, "easy_pr": 0.3, "hard_pr": 0.05}

    def load_task(*a, **k):
        task_calls.append(1)
        return make_task(**fresh_values)

    module("tasks", load_task=load_task)

    eval_main_path = repo / "agentboard/eval_main.py"
    eval_spec = importlib.util.spec_from_file_location(
        "agentboard_real_eval_main", eval_main_path
    )
    assert eval_spec and eval_spec.loader
    eval_main = importlib.util.module_from_spec(eval_spec)
    eval_spec.loader.exec_module(eval_main)

    records = []
    original_log_run_result = real_logger.SummaryLogger.log_run_result

    def spy(self, *a, **k):
        ret = original_log_run_result(self, *a, **k)
        records.append(dict(self.current_run_metrics[-1]))
        return ret

    real_logger.SummaryLogger.log_run_result = spy

    with tempfile.TemporaryDirectory(prefix="agentboard_verify_") as td:
        td = Path(td)
        cfg = td / "cfg.yaml"
        cfg.write_text(
            "llm:\n"
            "  dummy:\n"
            "    name: dummy\n"
            "    engine: dummy\n"
            "agent:\n"
            "  name: fake\n"
            "env:\n"
            "  webshop: {}\n"
            "  webarena: {}\n"
            "run: {}\n",
            encoding="utf-8",
        )

        def stored(
            task_name, success_rate, progress_rate, grounding_acc,
            hard_sr, easy_sr, hard_pr, easy_pr,
        ):
            return {
                "task_name": task_name,
                "success_rate": success_rate,
                "progress_rate": progress_rate,
                "grounding_acc": grounding_acc,
                "success_rate_hard": hard_sr,
                "success_rate_easy": easy_sr,
                "progress_rate_hard": hard_pr,
                "progress_rate_easy": easy_pr,
            }

        webshop_ok = stored("webshop", 0.5, 0.5, 0.75, 0.1, 0.4, 0.05, 0.3)
        webarena_ok = stored("webarena", 0.5, 0.5, 0.75, 0.2, 0.6, 0.1, 0.6)
        summary_ok = stored("web_summary", 0.5, 0.5, 0.75, 0.15, 0.5, 0.075, 0.45)

        def seed_log(dirname, rows):
            directory = td / dirname
            directory.mkdir()
            (directory / "all_results.txt").write_text(
                "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
            )
            return directory

        def read_jsonl(path):
            return [
                json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]

        def run(tasks, log_dir, values=None):
            if values is not None:
                fresh_values.update(values)
            sys.argv = [
                "eval_main.py",
                "--cfg-path",
                str(cfg),
                "--tasks",
                *tasks,
                "--model",
                "dummy",
                "--log_path",
                str(log_dir),
                "--baseline_dir",
                str(td / "baseline"),
            ]
            records.clear()
            task_calls.clear()
            eval_main.main()
            assert len(records) == len(tasks), records
            return list(records)

        fresh = run(["webshop"], td / "fresh")
        resumed = run(["webshop"], td / "fresh")
        print("\nfresh run record:", json.dumps(fresh[0], sort_keys=True))
        print("resumed run record:", json.dumps(resumed[0], sort_keys=True))
        print("fresh task evaluate calls:", 1)
        print("resumed task evaluate calls:", len(task_calls))
        assert len(task_calls) == 0
        assert fresh[0]["success_rate_easy"] == 0.4
        assert fresh[0]["success_rate_hard"] == 0.1
        assert resumed[0]["success_rate_easy"] == 0.1
        assert resumed[0]["success_rate_hard"] == 0.1
        assert resumed[0]["progress_rate_easy"] == 0.3
        assert resumed[0]["progress_rate_hard"] == 0.05
        assert resumed[0]["success_rate"] == fresh[0]["success_rate"] == 0.5
        assert resumed[0]["progress_rate"] == fresh[0]["progress_rate"] == 0.5
        assert resumed[0]["grounding_acc"] == fresh[0]["grounding_acc"] == 0.75
        print("RESULT: fresh easy_sr=0.4, resumed easy_sr=0.1 (hard_sr=0.1); real skip branch did not call load_task.")

        # The in-memory error can also reach disk when log_summary_metric finds
        # a complete task group without an existing summary record.
        print("\n[summary A1: one stored task; fresh webarena completes the web group]")
        dir_a1 = seed_log("summary_a1", [webshop_ok])
        before_a1 = (dir_a1 / "all_results.txt").read_text(encoding="utf-8")
        rec_a1 = run(
            ["webshop", "webarena"], dir_a1,
            {"easy_sr": 0.6, "hard_sr": 0.2, "easy_pr": 0.6, "hard_pr": 0.1},
        )
        rows_a1 = read_jsonl(dir_a1 / "all_results.txt")
        summary_a1 = next(r for r in rows_a1 if r["task_name"] == "web_summary")
        print("before lines:", len(before_a1.splitlines()), "after lines:", len(rows_a1))
        print("old webshop row unchanged:", rows_a1[0] == webshop_ok)
        print("new webarena easy/hard:", rec_a1[1]["success_rate_easy"], rec_a1[1]["success_rate_hard"])
        print("new web_summary easy_sr:", summary_a1["success_rate_easy"], "expected:", 0.5)
        assert len(before_a1.splitlines()) == 1 and len(rows_a1) == 3
        assert rows_a1[0] == webshop_ok
        assert rows_a1[1]["task_name"] == "webarena"
        assert rec_a1[1]["success_rate_easy"] == 0.6
        assert summary_a1["success_rate_easy"] == 0.35
        print("A1 RESULT: old task row preserved; web_summary appended with 0.35 instead of 0.50.")

        print("\n[summary A2: two stored tasks, no web_summary; both tasks skipped]")
        dir_a2 = seed_log("summary_a2", [webshop_ok, webarena_ok])
        before_a2 = (dir_a2 / "all_results.txt").read_bytes()
        rec_a2 = run(["webshop", "webarena"], dir_a2)
        rows_a2 = read_jsonl(dir_a2 / "all_results.txt")
        summary_a2 = next(r for r in rows_a2 if r["task_name"] == "web_summary")
        print("before lines:", len(before_a2.splitlines()), "after lines:", len(rows_a2))
        print("task rows unchanged:", rows_a2[:2] == [webshop_ok, webarena_ok])
        print("new web_summary easy_sr:", summary_a2["success_rate_easy"], "expected:", 0.5)
        assert len(before_a2.splitlines()) == 2 and len(rows_a2) == 3
        assert rows_a2[:2] == [webshop_ok, webarena_ok]
        assert abs(summary_a2["success_rate_easy"] - 0.15) < 1e-12
        assert len(task_calls) == 0
        print("A2 RESULT: existing task rows preserved; web_summary appended with 0.15 instead of 0.50.")

        print("\n[summary B: two stored tasks and an existing web_summary; both tasks skipped]")
        dir_b = seed_log("summary_b", [webshop_ok, webarena_ok, summary_ok])
        before_b = (dir_b / "all_results.txt").read_bytes()
        rec_b = run(["webshop", "webarena"], dir_b)
        after_b = (dir_b / "all_results.txt").read_bytes()
        print("before lines:", len(before_b.splitlines()), "after lines:", len(after_b.splitlines()))
        print("file byte-identical:", before_b == after_b)
        print("existing web_summary easy_sr remains:", summary_ok["success_rate_easy"])
        assert before_b == after_b
        assert len(rec_b) == 2
        assert len(task_calls) == 0
        print("B RESULT: file unchanged and existing web_summary remains 0.50; wrong in-memory mean is not rewritten.")
        print("\nSUMMARY AUDIT: task rows are not rewritten; a new web_summary can be appended; an existing summary is not replaced.")


if __name__ == "__main__":
    main()
