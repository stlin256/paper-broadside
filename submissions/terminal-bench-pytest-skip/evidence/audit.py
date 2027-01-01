#!/usr/bin/env python3
"""Reproduce Terminal-Bench PytestParser counting skipped tests as passed.

Downloads pinned parser, harness, task test/config, and registry files from
laude-institute/terminal-bench, checks SHA-256 hashes, generates real pytest
output for the same one-pass/four-skip pattern, and feeds it to the repository's
own PytestParser and the _is_resolved method extracted from harness.py.

Also checks the registry mapping for terminal-bench-core 0.1.0 / 0.1.1
(including the 60-second registered configs versus the 180-second archived
original task) and explicitly checks input counts, parsed result count, the
all-passed, four-failed, and empty-summary boundaries.

Third-party dependencies: pytest (only to generate the sample pytest output;
if unavailable, a captured output from pytest 9.2.0 is used) and packaging
(used to evaluate the registry version constraints).
No repository files or benchmark tasks are redistributed here.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import textwrap
import types
import urllib.request
from pathlib import Path

from packaging.version import Version
from packaging.specifiers import SpecifierSet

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
    "run-tests.sh": (
        "original-tasks/get-bitcoin-nodes/run-tests.sh",
        "bf5938028cef06958e877e281b7e5712620e6342c69ca7436b2e9d6bbe178a8b",
    ),
    "pyproject.toml": (
        "pyproject.toml",
        "db4d0ba91accf08df508327f465154e3f13b8699321346a3bfed5f71b66fb021",
    ),
    "registry.json": (
        "registry.json",
        "c485cf43b9a023cebade374bf13421d7d71a82b4426f1e6d8b81f56a3f44b96a",
    ),
}

# 0.1.0 and 0.1.1 registry entries point at different commits and paths.
VERSION_TARGETS = {
    "0.1.0": {
        "commit": "5540a73173a3ab90bf9fc7f8106fddb4fba6bd5e",
        "dir": "dataset/tasks/get-bitcoin-nodes",
        "task_yaml_sha": "e7d8de4f0f8c608cd4372270965218b3c279dbb9d7299b78b0bb9fc31354da57",
        "test_outputs_sha": "023b0ab7feded0a9406d51fa7d3b86679f195238f159c6d800cd8b7f0dc09fb4",
        "run_tests_sha": "00a027492204f1b321fab096f77f57c75655e2b76af5287908d62c688da48b4c",
    },
    "0.1.1": {
        "commit": "91e10457b5410f16c44364da1a34cb6de8c488a5",
        "dir": "tasks/get-bitcoin-nodes",
        "task_yaml_sha": "cb5f3974459e1bfef9ea78ba9ad5f9bae8147a92209553ddce60f8d143bde0ae",
        "test_outputs_sha": "023b0ab7feded0a9406d51fa7d3b86679f195238f159c6d800cd8b7f0dc09fb4",
        "run_tests_sha": "00a027492204f1b321fab096f77f57c75655e2b76af5287908d62c688da48b4c",
    },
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


def fetch(commit: str, path: str, dest: Path, sha: str) -> None:
    url = f"https://raw.githubusercontent.com/laude-institute/terminal-bench/{commit}/{path}"
    with urllib.request.urlopen(url, timeout=60) as response:
        dest.write_bytes(response.read())
    actual = hashlib.sha256(dest.read_bytes()).hexdigest()
    if actual != sha:
        raise SystemExit(f"SHA-256 mismatch for {path}@{commit}: {actual} != {sha}")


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


def max_test_timeout(task_yaml_text: str) -> float | None:
    m = re.search(r"^max_test_timeout_sec:\s*([0-9.]+)", task_yaml_text, re.M)
    return float(m.group(1)) if m else None


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="tb-skip-audit-") as tmp:
        work = Path(tmp)
        paths = {}
        for name, (rel, sha) in FILES.items():
            dest = work / name
            fetch(COMMIT, rel, dest, sha)
            paths[name] = dest

        pytest_output, source_note = generate_pytest_output(work / "sample")
        base, parser_mod = load_parser(paths["base_parser.py"], paths["pytest_parser.py"])
        is_resolved = extract_is_resolved(paths["harness.py"], base.UnitTestStatus)

        parsed = parser_mod.PytestParser().parse(pytest_output)
        empty_parsed = parser_mod.PytestParser().parse("=== short test summary info ===\n")

        summary_lines = [
            line.strip()
            for line in pytest_output.splitlines()
            if "passed" in line and "skipped" in line
        ]
        counts = None
        for line in summary_lines:
            m = re.search(r"(\d+)\s+passed,\s+(\d+)\s+skipped", line)
            if m:
                counts = {"passed": int(m.group(1)), "skipped": int(m.group(2))}
                break
        if counts is None:
            raise SystemExit("Could not parse pytest passed/skipped counts")

        all_pass_summary = "=== short test summary info ===\n" + "\n".join(
            f"PASSED test_outputs.py::test_{i}" for i in range(5)
        )
        four_failed_summary = (
            "=== short test summary info ===\n"
            "PASSED test_outputs.py::test_service_process_running\n"
            "FAILED test_outputs.py::test_service_responding\n"
            "FAILED test_outputs.py::test_block_endpoint\n"
            "FAILED test_outputs.py::test_transaction_endpoint\n"
            "FAILED test_outputs.py::test_error_handling\n"
        )
        all_pass_parsed = parser_mod.PytestParser().parse(all_pass_summary)
        four_failed_parsed = parser_mod.PytestParser().parse(four_failed_summary)

        test_src = paths["test_outputs.py"].read_text(encoding="utf-8")
        task_yaml = paths["task.yaml"].read_text(encoding="utf-8")
        registry = json.loads(paths["registry.json"].read_text(encoding="utf-8"))
        registry_hits = {
            f"{item['name']}@{item['version']}": "get-bitcoin-nodes"
            in (item.get("task_id_subset") or [])
            for item in registry
        }
        registry_meta = {
            f"{item['name']}@{item['version']}": {
                "terminal_bench_version": item.get("terminal_bench_version"),
                "commit_hash": item.get("commit_hash"),
                "dataset_path": item.get("dataset_path"),
            }
            for item in registry
            if item.get("name") == "terminal-bench-core"
            and item.get("version") in ("0.1.0", "0.1.1")
        }

        version_mapping = {}
        for version, target in VERSION_TARGETS.items():
            vwork = work / f"v{version}"
            vwork.mkdir()
            task_path = vwork / "task.yaml"
            test_path = vwork / "test_outputs.py"
            run_path = vwork / "run-tests.sh"
            fetch(target["commit"], f"{target['dir']}/task.yaml", task_path, target["task_yaml_sha"])
            fetch(target["commit"], f"{target['dir']}/tests/test_outputs.py", test_path, target["test_outputs_sha"])
            fetch(target["commit"], f"{target['dir']}/run-tests.sh", run_path, target["run_tests_sha"])
            version_mapping[version] = {
                "commit": target["commit"],
                "task_yaml_path": f"{target['dir']}/task.yaml",
                "task_yaml_sha256": target["task_yaml_sha"],
                "test_outputs_sha256": target["test_outputs_sha"],
                "test_matches_archive": target["test_outputs_sha"]
                == FILES["test_outputs.py"][1],
                "max_test_timeout_sec": max_test_timeout(task_path.read_text(encoding="utf-8")),
                "run_tests_sha256": target["run_tests_sha"],
                "run_tests_matches_archive": target["run_tests_sha"]
                == FILES["run-tests.sh"][1],
                "terminal_bench_version": registry_meta[f"terminal-bench-core@{version}"][
                    "terminal_bench_version"
                ],
            }

        pyproject_version_match = re.search(
            r'^version\s*=\s*"([^"]+)"', paths["pyproject.toml"].read_text(encoding="utf-8"), re.M
        )
        pinned_version = pyproject_version_match.group(1) if pyproject_version_match else None

        out = {
            "commit": COMMIT,
            "pytest_output_source": source_note,
            "pytest_summary_line": summary_lines,
            "input_counts": counts,
            "parsed_result_count": len(parsed),
            "parsed_passed_count": sum(
                v == base.UnitTestStatus.PASSED for v in parsed.values()
            ),
            "parsed_results": {k: v.value for k, v in parsed.items()},
            "parsed_all_passed": all(v == base.UnitTestStatus.PASSED for v in parsed.values()),
            "is_resolved_for_parsed": bool(is_resolved(None, parsed)),
            "all_five_passed": {
                "parsed_result_count": len(all_pass_parsed),
                "all_passed": all(
                    v == base.UnitTestStatus.PASSED for v in all_pass_parsed.values()
                ),
                "is_resolved": bool(is_resolved(None, all_pass_parsed)),
            },
            "four_failed": {
                "parsed_result_count": len(four_failed_parsed),
                "all_passed": all(
                    v == base.UnitTestStatus.PASSED for v in four_failed_parsed.values()
                ),
                "is_resolved": bool(is_resolved(None, four_failed_parsed)),
            },
            "empty_summary_parsed": {k: v.value for k, v in empty_parsed.items()},
            "empty_summary_is_empty_set": len(empty_parsed) == 0,
            "empty_summary_all_true": bool(all([])),
            "is_resolved_for_empty": bool(is_resolved(None, empty_parsed)),
            "task_test_has_pytest_skip": "pytest.skip(\"Bitcoin service does not appear to be running\")" in test_src,
            "task_test_process_check_matches": "bitcoin_service.py" in test_src and "in cmdline" in test_src,
            "task_parser_name": "pytest" if "parser_name: pytest" in task_yaml else "other",
            "archive_task_max_test_timeout_sec": max_test_timeout(task_yaml),
            "registry_contains_task": registry_hits,
            "registry_metadata": registry_meta,
            "version_mapping": version_mapping,
            "pinned_pyproject_version": pinned_version,
            "version_compatibility": {
                "0.1.0_allows_pinned": pinned_version is not None
                and SpecifierSet(
                    registry_meta["terminal-bench-core@0.1.0"]["terminal_bench_version"]
                ).contains(Version(pinned_version), prereleases=True),
                "0.1.1_allows_pinned": pinned_version is not None
                and SpecifierSet(
                    registry_meta["terminal-bench-core@0.1.1"]["terminal_bench_version"]
                ).contains(Version(pinned_version), prereleases=True),
            },
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))

        if not (
            counts == {"passed": 1, "skipped": 4}
            and len(parsed) == 5
            and out["parsed_passed_count"] == 5
            and out["parsed_all_passed"]
            and out["is_resolved_for_parsed"]
            and out["all_five_passed"]["parsed_result_count"] == 5
            and out["all_five_passed"]["all_passed"]
            and out["all_five_passed"]["is_resolved"]
            and out["four_failed"]["parsed_result_count"] == 5
            and not out["four_failed"]["all_passed"]
            and not out["four_failed"]["is_resolved"]
            and out["empty_summary_is_empty_set"]
            and out["empty_summary_all_true"]
            and out["is_resolved_for_empty"]
            and out["task_test_has_pytest_skip"]
            and out["task_test_process_check_matches"]
            and out["registry_contains_task"].get("terminal-bench-core@0.1.0")
            and out["registry_contains_task"].get("terminal-bench-core@0.1.1")
            and out["archive_task_max_test_timeout_sec"] == 180.0
            and all(v["max_test_timeout_sec"] == 60.0 for v in version_mapping.values())
            and all(v["test_matches_archive"] for v in version_mapping.values())
            and all(not v["run_tests_matches_archive"] for v in version_mapping.values())
            and not out["version_compatibility"]["0.1.0_allows_pinned"]
            and out["version_compatibility"]["0.1.1_allows_pinned"]
        ):
            raise SystemExit("Unexpected result; see JSON above")


if __name__ == "__main__":
    main()
