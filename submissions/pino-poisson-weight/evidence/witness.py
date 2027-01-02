#!/usr/bin/env python3
"""AST-only witness for the historical PoissonEqnLoss weighting bug.

The script downloads two pinned upstream files, extracts the exact
PoissonEqnLoss class with ast, and executes its __call__ method using
small deterministic loss stubs. No third-party Python package is imported.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import types
import urllib.request

BAD_URL = "https://raw.githubusercontent.com/neuraloperator/neuraloperator/c974096a91fe484ae4059810f6bdddc0c8922b0d/neuralop/losses/equation_losses.py"
FIX_URL = "https://raw.githubusercontent.com/neuraloperator/neuraloperator/33c5f944e1575fe41927c0f2f0c9f9a4813df68c/neuralop/losses/equation_losses.py"
BAD_SHA256 = "d5c3cade16ffba52ac4686a5f07b95745b3747ff7eb9fc84050d99682baf12e6"
FIX_SHA256 = "eb14bf24c9580ddda33afdf2d71ef366fb86418259c7bf414fd5d3c0dfaf94b9"


def get_bytes(source: str) -> bytes:
    if source.startswith("https://"):
        with urllib.request.urlopen(source, timeout=30) as response:
            return response.read()
    with open(source, "rb") as handle:
        return handle.read()


def class_from_source(source: str, expected_sha256: str):
    data = get_bytes(source)
    digest = hashlib.sha256(data).hexdigest()
    if digest != expected_sha256:
        raise SystemExit(f"hash mismatch for pinned source: {digest}")
    tree = ast.parse(data.decode("utf-8"), filename="pinned_upstream.py")
    class_node = next(
        node for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "PoissonEqnLoss"
    )
    call_node = next(
        node for node in class_node.body
        if isinstance(node, ast.FunctionDef) and node.name == "__call__"
    )
    dispatch_if = next(
        node for node in call_node.body
        if isinstance(node, ast.If) and isinstance(node.test, ast.Call)
    )
    scalar_assignment = next(
        node for node in dispatch_if.orelse
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "interior_loss" for target in node.targets)
    )
    operator = type(scalar_assignment.value.op).__name__
    namespace = {
        "F": types.SimpleNamespace(mse_loss=lambda *args, **kwargs: None),
        "warnings": types.SimpleNamespace(warn=lambda *args, **kwargs: None),
    }
    module = ast.Module(body=[class_node], type_ignores=[])
    ast.fix_missing_locations(module)
    exec(compile(module, "pinned_upstream.py", "exec"), namespace)
    return namespace["PoissonEqnLoss"], {
        "sha256": digest,
        "class_line": class_node.lineno,
        "call_line": call_node.lineno,
        "scalar_operator": operator,
        "scalar_line": scalar_assignment.lineno,
    }


class ConstantLoss:
    def __init__(self, value: float):
        self.value = value
        self.calls = 0

    def __call__(self, *args, **kwargs):
        self.calls += 1
        return self.value


def make_instance(cls, interior_weight: float, boundary_weight: float, interior: float, boundary: float):
    obj = cls.__new__(cls)
    obj.interior_weight = interior_weight
    obj.boundary_weight = boundary_weight
    obj.interior_loss = ConstantLoss(interior)
    obj.boundary_loss = ConstantLoss(boundary)
    return obj


def run_case(cls, case):
    obj = make_instance(
        cls,
        case["interior_weight"],
        case["boundary_weight"],
        case["interior"],
        case["boundary"],
    )
    if case["dict_branch"]:
        out = {"domain": object(), "boundary": object()}
        y = {"boundary": object()}
    else:
        out = object()
        y = object()
    actual = obj(out, y)
    expected = (
        case["interior_weight"] * case["interior"]
        + case["boundary_weight"] * case["boundary"]
    )
    return {
        "name": case["name"],
        "dict_branch": case["dict_branch"],
        "interior_weight": case["interior_weight"],
        "boundary_weight": case["boundary_weight"],
        "interior": case["interior"],
        "boundary": case["boundary"],
        "actual": actual,
        "expected_weighted_sum": expected,
        "delta": actual - expected,
        "interior_calls": obj.interior_loss.calls,
        "boundary_calls": obj.boundary_loss.calls,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bad", default=BAD_URL)
    parser.add_argument("--fixed", default=FIX_URL)
    args = parser.parse_args()
    bad_cls, bad_meta = class_from_source(args.bad, BAD_SHA256)
    fixed_cls, fixed_meta = class_from_source(args.fixed, FIX_SHA256)
    cases = [
        {"name": "off_scalar", "interior_weight": 0.0, "boundary_weight": 1.0, "interior": 100.0, "boundary": 0.0, "dict_branch": False},
        {"name": "off_dict", "interior_weight": 0.0, "boundary_weight": 1.0, "interior": 100.0, "boundary": 0.0, "dict_branch": True},
        {"name": "unit_scalar", "interior_weight": 1.0, "boundary_weight": 1.0, "interior": 3.0, "boundary": 5.0, "dict_branch": False},
        {"name": "weighted_scalar_minimal", "interior_weight": 0.01, "boundary_weight": 1.0, "interior": 100.0, "boundary": 0.0, "dict_branch": False},
        {"name": "zero_interior_scalar", "interior_weight": 0.01, "boundary_weight": 2.0, "interior": 0.0, "boundary": 4.0, "dict_branch": False},
        {"name": "dict_branch_control", "interior_weight": 0.01, "boundary_weight": 2.0, "interior": 3.0, "boundary": 4.0, "dict_branch": True},
    ]
    print(json.dumps({"source": "bad", **bad_meta}, sort_keys=True))
    print(json.dumps({"source": "fixed", **fixed_meta}, sort_keys=True))
    for case in cases:
        old = run_case(bad_cls, case)
        new = run_case(fixed_cls, case)
        assert new["delta"] == 0
        if case["dict_branch"]:
            assert old["delta"] == 0
        else:
            assert old["actual"] == case["interior_weight"] + case["interior"] + case["boundary_weight"] * case["boundary"]
        if case["name"].startswith("off_"):
            assert new["actual"] == 0
            assert old["actual"] == (0 if case["dict_branch"] else 100)
        print(json.dumps({"source": "bad", **old}, sort_keys=True))
        print(json.dumps({"source": "fixed", **new}, sort_keys=True))


if __name__ == "__main__":
    main()
