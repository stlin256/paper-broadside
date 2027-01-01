#!/usr/bin/env python3
"""Reproduce Terminal-Bench PytestParser counting skipped tests as passed.

Downloads the pinned parser, harness, task test/config, and registry files from
laude-institute/terminal-bench, checks SHA-256 hashes, generates real pytest
output for the same one-pass/four-skip pattern, and feeds it to the repository's
own PytestParser and the _is_resolved method extracted from harness.py.

Third-party dependency: pytest (only to generate the sample pytest output); if
pytest is unavailable, a captured output from pytest 9.2.0 is used instead.
No repository files or benchmark tasks are redistributed here.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import textwrap
import types
import urllib.request
from pathlib import Path

COMMIT = "d28711d0da2675d0bb1d56de45ae5df6082438a3"
RAW = f"https://raw.githubusercontent.com/laude-institute/terminal-bench/{COMMIT}/"

FILES = {
    "pytest_parser.py": (
        "terminal_bench/parsers/pytest_parser.py",
        "1f2ce1f57cf138afb6b280e8618b6a1912cd17fc0cb0eb1a62059ec329a45567",
    ),
    "base_parser.py": (
        "terminal_bench/parsers/base_parser.py",
        "1df4e200ea6e071c183cba8f991c8b7f4d0358c96983125742c2ef8e07eec623",
    ),
    "harness.py": (
        "terminal_bench/harness/harness.py",
        "8e66294f08eef268f9a37f85e169a3cb76ab0dba5e7b8788db7a849fbbeb6dc8",
    ),
    "test_outputs.py": (
        "original-tasks/get-bitcoin-nodes/tests/test_outputs.py",
        "023b0ab7feded0a9406d51fa7d3b86679f195238f159c6d800cd8b7f0dc09fb4",
    ),
    "task.yaml": (
        "original-tasks/get-bitcoin-nodes/task.yaml",
        "cb87979ab4fb810e88a1c26b012a65a833fd1e0386d75df15730e3bc37462496",
    ),
    "registry.json": (
        "registry.json",
        "c485cf43b9a023cebade374bf13421d7d71a82b4426f1e6d8b81f56a3f44b96a",
    ),
}

SAMPLE_TEST = '''
import pytest

@pytest.fixture(scope="module")
def service_ready():
    pytest.skip("Bitcoin service does not appear to be running")

def test_service_process_running():
    assert True

def test_service_responding(service_ready):
    assert True

def test_block_endpoint(service_ready):
    assert True

def test_transaction_endpoint(service_ready):
    assert True

def test_error_handling(service_ready):
    assert True
'''

CAPTURED_PYTEST_OUTPUT = """
============================= test session starts ==============================
collected 5 items

test_outputs.py::test_service_process_running PASSED                     [ 20%]
test_outputs.py::test_service_responding SKIPPED (Bitcoin service do...) [ 40%]
test_outputs.py::test_block_endpoint SKIPPED (Bitcoin service does n...) [ 60%]
test_outputs.py::test_transaction_endpoint SKIPPED (Bitcoin service ...) [ 80%]
test_outputs.py::test_error_handling SKIPPED (Bitcoin service does n...) [100%]

=========================== short test summary info ============================
PASSED test_outputs.py::test_service_process_running
SKIPPED [1] test_outputs.py:10: Bitcoin service does not appear to be running
SKIPPED [1] test_outputs.py:13: Bitcoin service does not appear to be running
SKIPPED [1] test_outputs.py:16: Bitcoin service does not appear to be running
SKIPPED [1] test_outputs.py:19: Bitcoin service does not appear to be running
========================= 1 passed, 4 skipped in 0.01s =========================
"""


def fetch(path: str, dest: Path, sha: str) -> None:
    with urllib.request.urlopen(RAW + path, timeout=60) as response:
        dest.write_bytes(response.read())
    actual = hashlib.sha256(dest.read_bytes()).hexdigest()
    if actual != sha:
        raise SystemExit(f"SHA-256 mismatch for {path}: {actual} != {sha}")


def generate_pytest_output(work: Path) -> tuple[str, str]:
    work.mkdir(parents=True, exist_ok=True)
    (work / "test_outputs.py").write_text(SAMPLE_TEST, encoding="utf-8")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-v", "-rA"],
            cwd=work,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.stdout.strip():
            return result.stdout, f"pytest subprocess (returncode {result.returncode})"
    except (OSError, subprocess.TimeoutExpired):
        pass
    return CAPTURED_PYTEST_OUTPUT, "captured pytest 9.2.0 output"


def load_parser(base_path: Path, parser_path: Path):
    root = base_path.parent.parent
    pkg = types.ModuleType("terminal_bench")
    pkg.__path__ = [str(root)]
    sys.modules["terminal_bench"] = pkg
    utils = types.ModuleType("terminal_bench.utils")
    utils.__path__ = [str(root / "utils")]
    sys.modules["terminal_bench.utils"] = utils

    class _Logger:
        def getChild(self, name):
            return self

        def warning(self, *args, **kwargs):
            pass

    logger_mod = types.ModuleType("terminal_bench.utils.logger")
    logger_mod.logger = _Logger()
    sys.modules["terminal_bench.utils.logger"] = logger_mod

    parsers = types.ModuleType("terminal_bench.parsers")
    parsers.__path__ = [str(root / "parsers")]
    sys.modules["terminal_bench.parsers"] = parsers

    spec = importlib.util.spec_from_file_location("terminal_bench.parsers.base_parser", base_path)
    base = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = base
    spec.loader.exec_module(base)

    spec2 = importlib.util.spec_from_file_location("terminal_bench.parsers.pytest_parser", parser_path)
    parser_mod = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(parser_mod)
    return base, parser_mod


def extract_is_resolved(harness_path: Path, unit_status):
    source = harness_path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    fn = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "_is_resolved"
    )
    segment = textwrap.dedent(ast.get_source_segment(source, fn))
    namespace = {"UnitTestStatus": unit_status}
    exec(segment, namespace)
    return namespace["_is_resolved"]


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="tb-skip-audit-") as tmp:
        work = Path(tmp)
        paths = {}
        for name, (rel, sha) in FILES.items():
            dest = work / name
            fetch(rel, dest, sha)
            paths[name] = dest

        pytest_output, source_note = generate_pytest_output(work / "sample")
        base, parser_mod = load_parser(paths["base_parser.py"], paths["pytest_parser.py"])
        is_resolved = extract_is_resolved(paths["harness.py"], base.UnitTestStatus)

        parsed = parser_mod.PytestParser().parse(pytest_output)
        empty_parsed = parser_mod.PytestParser().parse("=== short test summary info ===\n")

        test_src = paths["test_outputs.py"].read_text(encoding="utf-8")
        task_yaml = paths["task.yaml"].read_text(encoding="utf-8")
        registry = json.loads(paths["registry.json"].read_text(encoding="utf-8"))
        registry_hits = {
            f"{item['name']}@{item['version']}": "get-bitcoin-nodes"
            in (item.get("task_id_subset") or [])
            for item in registry
        }

        out = {
            "commit": COMMIT,
            "pytest_output_source": source_note,
            "pytest_summary_line": [line for line in pytest_output.splitlines() if "passed" in line and "skipped" in line],
            "parsed_results": {k: v.value for k, v in parsed.items()},
            "parsed_all_passed": all(v == base.UnitTestStatus.PASSED for v in parsed.values()),
            "is_resolved_for_parsed": bool(is_resolved(None, parsed)),
            "empty_summary_parsed": {k: v.value for k, v in empty_parsed.items()},
            "is_resolved_for_empty": bool(is_resolved(None, empty_parsed)),
            "task_test_has_pytest_skip": "pytest.skip(\"Bitcoin service does not appear to be running\")" in test_src,
            "task_test_process_check_matches": "bitcoin_service.py" in test_src and "in cmdline" in test_src,
            "task_parser_name": "pytest" if "parser_name: pytest" in task_yaml else "other",
            "registry_contains_task": registry_hits,
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        if not (
            out["parsed_all_passed"]
            and out["is_resolved_for_parsed"]
            and out["is_resolved_for_empty"]
            and out["task_test_has_pytest_skip"]
            and out["task_test_process_check_matches"]
            and out["registry_contains_task"].get("terminal-bench-core@0.1.1")
        ):
            raise SystemExit("Unexpected result; see JSON above")


if __name__ == "__main__":
    main()
