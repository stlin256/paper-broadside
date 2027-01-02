#!/usr/bin/env python3
"""AST witness for the pre-fix Stable-Baselines GAE boundary bug.

This file is original MITNC-1.0 (No Claude) code.  It reads a separately
obtained upstream file, checks its SHA-256, extracts the real function with
ast, and executes that function with a tiny standard-library-only numeric shim.
"""
from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import json
from pathlib import Path

EXPECTED_UPSTREAM_SHA256 = "90b7aba91aefafc3c1df8183aa8be19f50ea0fccbc641d5ca46f080fa73e2a2e"
EXPECTED_FIXED_SHA256 = "19aa23712e8773a3aa1f711d0d5041615b2cb19553a1992ae48a965578786d96"
BUG_COMMIT = "c68385aaa4f1362cb74f93f9f3cd6616b0fa5d1d"
FIX_COMMIT = "0e940c791e5f625c07fb4ffa9e042aeb0288caf3"


class Vector(list):
    """Small list subclass for the elementwise operations used by the source."""

    def _binary(self, other, op):
        if isinstance(other, (list, tuple)):
            if len(self) != len(other):
                raise ValueError("vector length mismatch")
            return Vector(op(a, b) for a, b in zip(self, other))
        return Vector(op(a, other) for a in self)

    def __add__(self, other):
        return self._binary(other, lambda a, b: a + b)

    def __radd__(self, other):
        return self.__add__(other)

    def __sub__(self, other):
        return self._binary(other, lambda a, b: a - b)

    def __rsub__(self, other):
        return self._binary(other, lambda a, b: b - a)


class NumpyShim:
    """Only the NumPy operations present in the extracted functions."""

    @staticmethod
    def append(values, value):
        out = Vector(values)
        if isinstance(value, (list, tuple)):
            out.extend(value)
        else:
            out.append(value)
        return out

    @staticmethod
    def empty(size, _dtype):
        return Vector(0.0 for _ in range(size))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def extract_function(path: Path, function_name: str):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    matches = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == function_name]
    if len(matches) != 1:
        raise RuntimeError(f"expected one top-level {function_name}, found {len(matches)}")
    node = matches[0]
    module = ast.Module(body=[node], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"np": NumpyShim}
    exec(compile(module, filename=str(path), mode="exec"), namespace)
    return namespace[function_name], node.lineno, node.end_lineno


def reference_gae(case, gamma=0.9, lam=0.8):
    rewards = case["rewards"]
    dones = case["dones"]
    values = list(case["vpred"]) + [case["nextvpred"]]
    if not (len(rewards) == len(dones) == len(case["vpred"])):
        raise ValueError("reference input lengths differ")
    advantages = [0.0] * len(rewards)
    last = 0.0
    for step in reversed(range(len(rewards))):
        nonterminal = 1.0 - float(dones[step])
        delta = rewards[step] + gamma * values[step + 1] * nonterminal - values[step]
        last = delta + gamma * lam * nonterminal * last
        advantages[step] = last
    return advantages


def run_bug(function, case, gamma=0.9, lam=0.8):
    segment = {
        "dones": Vector(case["dones"]),
        "vpred": Vector(case["vpred"]),
        "nextvpred": case["nextvpred"],
        "rew": Vector(case["rewards"]),
    }
    function(segment, gamma, lam)
    return list(segment["adv"]), list(segment["tdlamret"])


def episode_starts(dones):
    return [True] + dones[:-1] if dones else []


def run_fixed(function, case, gamma=0.9, lam=0.8):
    segment = {
        "episode_starts": Vector(episode_starts(case["dones"])),
        "vpred": Vector(case["vpred"]),
        "nextvpred": case["nextvpred"],
        "rewards": Vector(case["rewards"]),
    }
    function(segment, gamma, lam)
    return list(segment["adv"]), list(segment["tdlamret"])


def rounded(values):
    return [round(float(value), 10) for value in values]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, help="path to the pre-fix upstream utils.py")
    parser.add_argument("--fixed-upstream", help="optional path to the fixed upstream utils.py")
    parser.add_argument("--output", default=Path(__file__).with_name("witness-results.json"))
    args = parser.parse_args()

    upstream = Path(args.upstream)
    actual_sha = sha256(upstream)
    if actual_sha != EXPECTED_UPSTREAM_SHA256:
        raise SystemExit(f"upstream SHA-256 mismatch: {actual_sha} != {EXPECTED_UPSTREAM_SHA256}")
    bug_fn, bug_line, bug_end = extract_function(upstream, "add_vtarg_and_adv")

    fixed_meta = None
    fixed_fn = None
    if args.fixed_upstream:
        fixed_path = Path(args.fixed_upstream)
        fixed_sha = sha256(fixed_path)
        if fixed_sha != EXPECTED_FIXED_SHA256:
            raise SystemExit(f"fixed SHA-256 mismatch: {fixed_sha} != {EXPECTED_FIXED_SHA256}")
        fixed_fn, fixed_line, fixed_end = extract_function(fixed_path, "add_vtarg_and_adv")
        fixed_meta = {"path_name": "utils.py", "sha256": fixed_sha, "commit": FIX_COMMIT, "line_start": fixed_line, "line_end": fixed_end}

    cases = [
        {"name": "normal_nonterminal", "rewards": [1.0, 2.0], "dones": [False, False], "vpred": [0.5, 0.7], "nextvpred": 0.9},
        {"name": "terminal_internal", "rewards": [1.0, 2.0, 3.0], "dones": [False, True, False], "vpred": [0.5, 0.7, 0.8], "nextvpred": 0.9},
        {"name": "terminal_last", "rewards": [1.0], "dones": [True], "vpred": [0.5], "nextvpred": 0.0},
        {"name": "empty_segment", "rewards": [], "dones": [], "vpred": [], "nextvpred": 0.0},
    ]
    results = []
    mismatch_cases = []
    fixed_failures = []
    for case in cases:
        expected = rounded(reference_gae(case))
        bug_adv, bug_ret = run_bug(bug_fn, case)
        bug_adv = rounded(bug_adv)
        item = {"name": case["name"], "expected_advantage": expected, "buggy_advantage": bug_adv, "buggy_tdlamret": rounded(bug_ret), "bug_matches_reference": bug_adv == expected}
        ends = list(map(int, case["dones"]))
        starts = list(map(int, episode_starts(case["dones"])))
        item.update(step_end_done=ends, episode_starts=starts,
                    old_continuation=[1 - x for x in (ends + [0])[1:]],
                    fixed_continuation=[1 - x for x in (starts + [0])[1:]])
        if case["name"] == "terminal_internal":
            assert ends == [0, 1, 0] and starts == [1, 0, 1]
            assert item["old_continuation"] == [0, 1, 1]
            assert item["fixed_continuation"] == [1, 0, 1]
        if bug_adv != expected:
            mismatch_cases.append(case["name"])
        if fixed_fn is not None:
            fixed_adv, fixed_ret = run_fixed(fixed_fn, case)
            fixed_adv = rounded(fixed_adv)
            item["fixed_advantage"] = fixed_adv
            item["fixed_tdlamret"] = rounded(fixed_ret)
            item["fixed_matches_reference"] = fixed_adv == expected
            if fixed_adv != expected:
                fixed_failures.append(case["name"])
        results.append(item)

    exceptions = []
    malformed = {"dones": Vector([False]), "vpred": Vector([0.5]), "nextvpred": 0.9}
    try:
        bug_fn(malformed, 0.9, 0.8)
    except KeyError as exc:
        exceptions.append({"name": "missing_reward_key", "exception": type(exc).__name__, "expected": True})
    else:
        exceptions.append({"name": "missing_reward_key", "exception": None, "expected": False})

    malformed_lengths = {"dones": Vector([False]), "vpred": Vector([0.5, 0.7]), "nextvpred": 0.9, "rew": Vector([1.0, 2.0])}
    try:
        bug_fn(malformed_lengths, 0.9, 0.8)
    except IndexError as exc:
        exceptions.append({"name": "mismatched_boundary_lengths", "exception": type(exc).__name__, "expected": True})
    else:
        exceptions.append({"name": "mismatched_boundary_lengths", "exception": None, "expected": False})

    payload = {
        "witness": "AST extraction and execution of Stable-Baselines add_vtarg_and_adv",
        "bug_commit": BUG_COMMIT,
        "upstream": {"path_name": "utils.py", "sha256": actual_sha, "line_start": bug_line, "line_end": bug_end},
        "fixed": fixed_meta,
        "gamma": 0.9,
        "lambda": 0.8,
        "cases": results,
        "bug_mismatch_cases": mismatch_cases,
        "fixed_failures": fixed_failures,
        "exception_checks": exceptions,
        "checks_passed": bool(mismatch_cases == ["terminal_internal"] and not fixed_failures and all(item["expected"] for item in exceptions)),
        "interpretation": "The pre-fix function matches the reference on nonterminal and empty controls, but bootstraps across terminal boundaries. The fixed function matches all regular cases when supplied.",
    }
    output = Path(args.output)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload["checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
