#!/usr/bin/env python3
"""AST witness for the fixed PNA average-degree defect.

This file uses only the Python standard library.  It reads an external copy of
the exact upstream file, verifies its SHA-256, extracts the original
``deg.to(...)`` and ``self.avg_deg = {...}`` AST nodes, and executes those nodes
against small standard-library tensor stand-ins.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import pathlib
import sys
from typing import Any


EXPECTED_SHA256 = "abe4c33cbc35c05585831a22e081569d9a53e4668e1d6adde4c1c8f50bffc26b"


class FakeScalar:
    def __init__(self, value: float):
        self.value = float(value)

    def item(self) -> float:
        return self.value


class FakeVector:
    def __init__(self, values: list[float]):
        self.values = [float(value) for value in values]

    def to(self, _dtype: Any) -> "FakeVector":
        return self

    def mean(self) -> FakeScalar:
        if not self.values:
            raise ZeroDivisionError("mean of empty vector")
        return FakeScalar(sum(self.values) / len(self.values))

    def __add__(self, other: float) -> "FakeVector":
        return FakeVector([value + float(other) for value in self.values])

    def log(self) -> "FakeVector":
        return FakeVector([math.log(value) for value in self.values])

    def exp(self) -> "FakeVector":
        return FakeVector([math.exp(value) for value in self.values])


class TorchStub:
    float = object()


class SelfStub:
    pass


def find_avg_deg_nodes(tree: ast.AST) -> tuple[ast.Assign, ast.Assign, int, int, str]:
    """Return the original deg assignment and avg_deg value from PNA.__init__."""
    for class_node in ast.walk(tree):
        if not isinstance(class_node, ast.ClassDef):
            continue
        if class_node.name not in {"PNAConv", "PNAConvSimple"}:
            continue
        for function_node in class_node.body:
            if not isinstance(function_node, ast.FunctionDef) or function_node.name != "__init__":
                continue
            deg_node: ast.Assign | None = None
            avg_node: ast.AnnAssign | None = None
            for node in function_node.body:
                if (
                    isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == "deg" for target in node.targets)
                ):
                    deg_node = node
                if (
                    isinstance(node, ast.AnnAssign)
                    and isinstance(node.target, ast.Attribute)
                    and node.target.attr == "avg_deg"
                ):
                    avg_node = node
                    break
            if deg_node is not None and avg_node is not None and avg_node.value is not None:
                avg_assign = ast.Assign(targets=[avg_node.target], value=avg_node.value)
                ast.copy_location(avg_assign, avg_node)
                return deg_node, avg_assign, deg_node.lineno, avg_node.lineno, class_node.name
    raise RuntimeError("PNA __init__ avg_deg assignment was not found")


def run_upstream_expression(source: bytes, histogram: list[int]) -> tuple[dict[str, float], int, int, str]:
    tree = ast.parse(source.decode("utf-8"), filename="upstream-pna.py")
    deg_node, avg_node, deg_lineno, avg_lineno, class_name = find_avg_deg_nodes(tree)
    module = ast.Module(body=[deg_node, avg_node], type_ignores=[])
    ast.fix_missing_locations(module)
    scope: dict[str, Any] = {
        "deg": FakeVector(histogram),
        "torch": TorchStub(),
        "self": SelfStub(),
    }
    exec(compile(module, "upstream-pna.py", "exec"), {"__builtins__": {}}, scope)
    result = getattr(scope["self"], "avg_deg")
    return {key: float(value) for key, value in result.items()}, deg_lineno, avg_lineno, class_name


def expected_from_histogram(histogram: list[int]) -> dict[str, float] | None:
    total = sum(histogram)
    if total == 0:
        return None
    weighted = lambda fn: sum(count * fn(degree) for degree, count in enumerate(histogram)) / total
    return {
        "lin": weighted(float),
        "log": weighted(lambda degree: math.log(degree + 1)),
        "exp": weighted(math.exp),
    }


def expected_from_raw_degrees(degrees: list[int]) -> dict[str, float]:
    total = len(degrees)
    return {
        "lin": sum(degrees) / total,
        "log": sum(math.log(degree + 1) for degree in degrees) / total,
        "exp": sum(math.exp(degree) for degree in degrees) / total,
    }


def close(left: float, right: float) -> bool:
    return math.isclose(left, right, rel_tol=1e-12, abs_tol=1e-12)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, help="external fixed-commit copy of models/pytorch_geometric/pna.py")
    parser.add_argument("--sha256", default=EXPECTED_SHA256)
    parser.add_argument("--output", default="evidence/witness-output.json")
    args = parser.parse_args()

    upstream_path = pathlib.Path(args.upstream)
    source = upstream_path.read_bytes()
    actual_sha = hashlib.sha256(source).hexdigest()
    if actual_sha != args.sha256:
        raise SystemExit(f"SHA256_MISMATCH expected={args.sha256} actual={actual_sha}")

    cases = {
        "mixed_histogram": ([0, 2, 1], "histogram"),
        "trailing_zero_bucket": ([0, 2, 1, 0], "histogram"),
        "single_degree_histogram": ([0, 3], "histogram"),
        "zero_degree_only": ([5], "histogram"),
        "empty_histogram": ([0, 0], "histogram"),
        "raw_degree_control": ([1, 2, 2], "raw_degrees"),
    }
    records: list[dict[str, Any]] = []
    location: dict[str, Any] | None = None
    for name, (histogram, input_kind) in cases.items():
        try:
            actual, deg_lineno, avg_lineno, class_name = run_upstream_expression(source, histogram)
            expected = (
                expected_from_histogram(histogram)
                if input_kind == "histogram"
                else expected_from_raw_degrees(histogram)
            )
            if location is None:
                location = {
                    "class": class_name,
                    "deg_conversion_line": deg_lineno,
                    "avg_deg_assignment_line": avg_lineno,
                }
            if expected is None:
                records.append({
                    "case": name,
                    "histogram": histogram,
                    "input_kind": input_kind,
                    "actual": actual,
                    "expected": "undefined because total training vertices is zero",
                    "verdict": "boundary_only",
                })
                continue
            matches = {key: close(actual[key], expected[key]) for key in expected}
            records.append({
                "case": name,
                "histogram": histogram,
                "input_kind": input_kind,
                "actual": actual,
                "expected": expected,
                "matches": matches,
                "verdict": "matches" if all(matches.values()) else "differs",
            })
        except Exception as exc:  # keep boundary behavior visible in the artifact
            records.append({
                "case": name,
                "histogram": histogram,
                "error": {"type": type(exc).__name__, "message": str(exc)},
                "verdict": "exception",
            })

    mixed, padded = records[:2]
    assert [item["verdict"] for item in records] == [
        "differs", "differs", "differs", "differs", "boundary_only", "matches"]
    assert mixed["expected"] == padded["expected"] == expected_from_raw_degrees([1, 1, 2])
    assert mixed["expected"]["lin"] == 4 / 3
    assert (mixed["actual"]["lin"], padded["actual"]["lin"]) == (1, 0.75)
    mixed_expected = mixed.get("expected")
    mixed_actual = mixed.get("actual")
    scaler_example = None
    if isinstance(mixed_expected, dict) and isinstance(mixed_actual, dict):
        scaler_example = {
            "node_degree": 2,
            "actual_log_scaler": math.log(3) / mixed_actual["log"],
            "paper_log_scaler": math.log(3) / mixed_expected["log"],
        }

    output = {
        "license": "CC BY 4.0",
        "witness": "PNA avg_deg AST execution",
        "upstream_sha256": actual_sha,
        "source": "models/pytorch_geometric/pna.py",
        "location": location,
        "cases": records,
        "log_scaler_example": scaler_example,
        "conclusion": "histogram counts are interpreted as raw degrees by the upstream expression",
    }
    out_path = pathlib.Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    raise SystemExit(main())
