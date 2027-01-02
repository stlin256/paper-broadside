#!/usr/bin/env python3
"""Standard-library AST witness for the fixed TimeMixer MAPE implementation."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
from pathlib import Path

EXPECTED_SHA256 = "09e243e50baa6373286d3fe9954ab99075fa254e310b99769318b666ab92806a"


class Scalar:
    """Small IEEE-like scalar used so the witness needs no NumPy."""

    def __init__(self, value: float):
        self.value = float(value)

    def __sub__(self, other):
        return Scalar(self.value - unwrap(other))

    def __truediv__(self, other):
        numerator = self.value
        denominator = unwrap(other)
        if denominator == 0.0:
            if numerator == 0.0:
                return Scalar(math.nan)
            return Scalar(math.copysign(math.inf, numerator))
        return Scalar(numerator / denominator)

    def __gt__(self, other):
        return self.value > unwrap(other)

    def __abs__(self):
        return Scalar(abs(self.value))

    def __float__(self):
        return self.value


def unwrap(value):
    return value.value if isinstance(value, Scalar) else float(value)


class Vector(list):
    def __sub__(self, other):
        return Vector(x - y for x, y in zip(self, other))

    def __truediv__(self, other):
        return Vector(x / y for x, y in zip(self, other))

    def __abs__(self):
        return Vector(abs(x) for x in self)

    def __gt__(self, threshold):
        return [x > threshold for x in self]


class FakeNumpy:
    @staticmethod
    def abs(value):
        return abs(value)

    @staticmethod
    def where(condition, when_true, when_false):
        if isinstance(condition, list):
            return Vector(when_true if flag else x for flag, x in zip(condition, when_false))
        return when_true if condition else when_false

    @staticmethod
    def mean(value):
        if isinstance(value, Vector):
            return sum(value) / len(value)
        return unwrap(value)


def load_mape(upstream: Path):
    raw = upstream.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(f"SHA-256 mismatch: expected {EXPECTED_SHA256}, got {digest}")
    tree = ast.parse(raw.decode("utf-8"), filename=str(upstream))
    node = next(
        (item for item in tree.body if isinstance(item, ast.FunctionDef) and item.name == "MAPE"),
        None,
    )
    if node is None:
        raise SystemExit("MAPE function not found")
    module = ast.Module(body=[node], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"np": FakeNumpy}
    exec(compile(module, filename="<extracted-upstream-MAPE>", mode="exec"), namespace)
    return namespace["MAPE"], digest, f"{node.lineno}-{node.end_lineno}"


def run_case(mape, name, pred, true):
    actual = mape(Scalar(pred), Scalar(true))
    actual_raw = float(actual)
    actual_value = actual_raw if math.isfinite(actual_raw) else None
    actual_special = None if math.isfinite(actual_raw) else ("nan" if math.isnan(actual_raw) else ("+inf" if actual_raw > 0 else "-inf"))
    if true == 0.0:
        expected = None
        status = "undefined_by_paper_denominator"
    else:
        expected = 100.0 * abs(pred - true) / abs(true)
        status = "defined"
    return {
        "name": name,
        "pred": pred,
        "true": true,
        "relative_error": None if true == 0.0 else abs(pred - true) / abs(true),
        "upstream_return": actual_value,
        "upstream_special": actual_special,
        "paper_mape_percent": expected,
        "status": status,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, type=Path)
    args = parser.parse_args()
    mape, digest, lines = load_mape(args.upstream)
    cases = [
        ("exact_match", 1.0, 1.0),
        ("ordinary_100_percent_error", 2.0, 1.0),
        ("at_500_percent_relative_error_boundary", 6.0, 1.0),
        ("above_500_percent_relative_error", 7.0, 1.0),
        ("negative_ground_truth", -2.0, -1.0),
        ("zero_ground_truth_zero_prediction", 0.0, 0.0),
        ("zero_ground_truth_nonzero_prediction", 1.0, 0.0),
    ]
    results = [run_case(mape, *case) for case in cases]
    pred, true = Vector([2, 7]), Vector([1, 1])
    errors = [abs((p - t) / t) for p, t in zip(pred, true)]
    retained = [e for e in errors if e <= 5]
    pair = {"pred": pred, "true": true, "relative_errors": errors,
            "upstream_mean": mape(pred, true), "drop_mean": sum(retained) / len(retained),
            "unclipped_percent": 100 * sum(errors) / len(errors)}
    assert (pair["upstream_mean"], pair["drop_mean"], pair["unclipped_percent"]) == (0.5, 1, 350)
    output = {
        "two_point_control": pair,
        "upstream_file": "utils/metrics.py",
        "upstream_sha256": digest,
        "function": "MAPE",
        "source_lines": lines,
        "paper_formula": "100/F * sum(abs(X_i - Xhat_i) / abs(X_i))",
        "cases": results,
        "checks": {
            "exact_match_is_zero": results[0]["upstream_return"] == 0.0,
            "boundary_is_retained": results[2]["upstream_return"] == 5.0,
            "above_boundary_is_zeroed": results[3]["upstream_return"] == 0.0,
            "paper_uses_percent_scale": results[1]["paper_mape_percent"] == 100.0,
            "zero_denominator_is_undefined": all(r["status"] == "undefined_by_paper_denominator" for r in results[-2:]),
        },
    }
    assert all(output["checks"].values())
    destination = Path(__file__).with_name("witness-output.json")
    destination.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
