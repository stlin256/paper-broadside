#!/usr/bin/env python3
"""AST witness for the fixed verl REINFORCE++ return function.

This file uses only the Python standard library.  It extracts the named
function from an externally supplied upstream file, checks that file's
SHA-256, and executes its real loop with a tiny tensor-compatible shim.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import pathlib
import sys

OLD_SHA256 = "e5576259f2873db1ef61b04bb6f48ed1639e8d62d68d5742788ca107ed952723"
FIXED_SHA256 = "0ec87b90cba24fa0aa959adff573efb2cc49434d705621cf546be231e56a8932"


class Tensor:
    def __init__(self, data):
        if isinstance(data, Tensor):
            data = data.data
        self.data = _copy_nested(data)

    @property
    def shape(self):
        if not isinstance(self.data, list):
            return ()
        if not self.data:
            return (0,)
        if isinstance(self.data[0], list):
            return (len(self.data), len(self.data[0]))
        return (len(self.data),)

    def _binary(self, other, op):
        return Tensor(_binary_data(self.data, other.data if isinstance(other, Tensor) else other, op))

    def __add__(self, other):
        return self._binary(other, lambda a, b: a + b)

    def __radd__(self, other):
        return self._binary(other, lambda a, b: b + a)

    def __sub__(self, other):
        return self._binary(other, lambda a, b: a - b)

    def __rsub__(self, other):
        return self._binary(other, lambda a, b: b - a)

    def __mul__(self, other):
        return self._binary(other, lambda a, b: a * b)

    def __rmul__(self, other):
        return self._binary(other, lambda a, b: b * a)

    def __getitem__(self, key):
        if isinstance(key, tuple):
            row_key, col_key = key
            if row_key != slice(None):
                raise NotImplementedError("witness only needs all-row slicing")
            if not isinstance(col_key, int):
                raise NotImplementedError("witness only needs integer columns")
            return Tensor([row[col_key] for row in self.data])
        return self.data[key]

    def __setitem__(self, key, value):
        if isinstance(key, tuple):
            row_key, col_key = key
            if row_key != slice(None) or not isinstance(col_key, int):
                raise NotImplementedError("witness only needs all-row integer columns")
            vals = value.data if isinstance(value, Tensor) else value
            if isinstance(vals, list):
                for i, val in enumerate(vals):
                    self.data[i][col_key] = val
            else:
                for row in self.data:
                    row[col_key] = vals
            return
        self.data[key] = value.data if isinstance(value, Tensor) else value

    def tolist(self):
        return _copy_nested(self.data)


class _NoGrad:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class _TorchShim:
    Tensor = Tensor

    @staticmethod
    def zeros_like(value):
        def zeros(x):
            if isinstance(x, list):
                return [zeros(y) for y in x]
            return 0.0
        return Tensor(zeros(value.data))

    @staticmethod
    def no_grad():
        return _NoGrad()


class _FunctionalShim:
    @staticmethod
    def masked_whiten(values, mask):
        # The witness checks the returned raw returns.  A no-op is sufficient
        # to execute the upstream function without third-party dependencies.
        return values


def _copy_nested(value):
    if isinstance(value, list):
        return [_copy_nested(x) for x in value]
    return value


def _binary_data(left, right, op):
    if isinstance(left, list):
        if isinstance(right, list):
            if len(left) != len(right):
                raise ValueError("shape mismatch")
            return [_binary_data(a, b, op) for a, b in zip(left, right)]
        return [_binary_data(a, right, op) for a in left]
    if isinstance(right, list):
        return [_binary_data(left, b, op) for b in right]
    return op(left, right)


def _extract_function(source_text):
    tree = ast.parse(source_text)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "compute_reinforce_plus_plus_outcome_advantage":
            if isinstance(node, ast.AsyncFunctionDef):
                raise TypeError("unexpected async upstream function")
            node.decorator_list = []
            # Keep the executable body from upstream while avoiding imports or
            # annotation-only dependencies in this standard-library witness.
            for arg in list(node.args.args) + list(node.args.kwonlyargs):
                arg.annotation = None
            node.args.vararg = None if node.args.vararg is None else node.args.vararg
            node.returns = None
            return node
    raise LookupError("target function not found")


def _load_upstream(path, expected_sha256):
    raw = pathlib.Path(path).read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    if actual != expected_sha256:
        raise SystemExit(f"SHA-256 mismatch: expected {expected_sha256}, got {actual}")
    node = _extract_function(raw.decode("utf-8"))
    module = ast.Module(body=[node], type_ignores=[])
    ast.fix_missing_locations(module)
    ns = {"torch": _TorchShim(), "verl_F": _FunctionalShim()}
    exec(compile(module, "<upstream AST witness>", "exec"), ns)
    return ns["compute_reinforce_plus_plus_outcome_advantage"], actual


def _expected_returns(rewards, mask, gamma):
    running = [0.0 for _ in rewards]
    out = [[0.0 for _ in row] for row in rewards]
    width = len(rewards[0]) if rewards else 0
    for t in range(width - 1, -1, -1):
        for i in range(len(rewards)):
            if mask[i][t]:
                running[i] = rewards[i][t] + gamma * running[i]
                out[i][t] = running[i]
            else:
                out[i][t] = 0.0
    return out


def _run_case(fn, name, rewards, mask, gamma, expected=None):
    try:
        _, returns = fn(Tensor(rewards), Tensor(mask), config=type("Config", (), {"gamma": gamma})())
        got = returns.tolist()
        expected_value = _expected_returns(rewards, mask, gamma) if expected is None else expected
        positions = [[j for j, valid in enumerate(row) if valid] for row in mask]
        valid_returns = [[row[j] for j in indices] for row, indices in zip(got, positions)]
        return {
            "name": name,
            "valid_positions_zero_based": positions,
            "valid_returns_before_whitening": valid_returns,
            "status": "pass" if got == expected_value else "mismatch",
            "got": got,
            "expected": expected_value,
        }
    except Exception as exc:  # exercised by the explicit error case below
        return {"name": name, "status": "error", "error_type": type(exc).__name__, "error": str(exc)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True)
    parser.add_argument("--expected-sha256", default=OLD_SHA256)
    parser.add_argument("--label")
    args = parser.parse_args()
    fn, actual = _load_upstream(args.upstream, args.expected_sha256)

    cases = [
        _run_case(fn, "normal_all_valid", [[0.0, 0.0, 0.0, 1.0]], [[1, 1, 1, 1]], 1.0),
        _run_case(fn, "internal_observation_span", [[0.0, 0.0, 0.0, 0.0, 0.0, 1.0]], [[1, 1, 0, 0, 1, 1]], 1.0),
        _run_case(fn, "internal_observation_discounted", [[0.0, 0.0, 0.0, 0.0, 0.0, 1.0]], [[1, 1, 0, 0, 1, 1]], 0.5),
        _run_case(fn, "trailing_padding", [[0.0, 1.0, 0.0, 0.0]], [[1, 1, 0, 0]], 1.0),
        _run_case(fn, "all_zero_mask", [[0.0, 0.0]], [[0, 0]], 1.0),
        _run_case(fn, "empty_sequence", [[]], [[]], 1.0),
    ]
    try:
        fn(Tensor([[1.0]]), Tensor([[1]]), config=None)
    except AssertionError:
        error_case = {"name": "missing_config", "status": "pass", "expected_error": "AssertionError"}
    except Exception as exc:
        error_case = {"name": "missing_config", "status": "mismatch", "expected_error": "AssertionError", "got_error": type(exc).__name__}
    else:
        error_case = {"name": "missing_config", "status": "mismatch", "expected_error": "AssertionError", "got": "no error"}
    cases.append(error_case)

    old = actual == OLD_SHA256
    assert old or actual == FIXED_SHA256
    assert [c["name"] for c in cases if c["status"] != "pass"] == (
        ["internal_observation_span", "internal_observation_discounted"] if old else [])
    assert cases[1]["valid_positions_zero_based"] == [[0, 1, 4, 5]]
    assert cases[1]["valid_returns_before_whitening"] == ([[0, 0, 1, 1]] if old else [[1, 1, 1, 1]])
    result = {
        "quantity": "raw returns before whitening, no advantage values measured",
        "label": args.label or ("old-2781c1e4" if old else "fixed-8a1bf6d5"),
        "upstream_sha256": actual,
        "target": "compute_reinforce_plus_plus_outcome_advantage",
        "cases": cases,
        "mismatch_count": sum(case.get("status") == "mismatch" for case in cases),
        "error_count": sum(case.get("status") == "error" for case in cases),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
