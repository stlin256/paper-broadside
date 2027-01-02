#!/usr/bin/env python3
"""Execute the pinned upstream MASE function without copying its source."""

import argparse
import ast
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace


EXPECTED_SHA256 = "05a94a3852eb9a160a08fafd5f0acfe74558e3fa6d2533c906b21362f99a9405"


class _Column:
    """Small list-like column that supports the operations used by upstream code."""

    def __init__(self, values):
        self.values = [float(value) for value in values]

    def __len__(self):
        return len(self.values)

    def __iter__(self):
        for value in self.values:
            yield _Column([value])

    def __getitem__(self, index):
        return self.values[index]

    def __sub__(self, other):
        return _Column(a - b for a, b in zip(self.values, other.values))

    def __abs__(self):
        return _Column(abs(value) for value in self.values)

    def __add__(self, other):
        if isinstance(other, _Column):
            return _Column(a + b for a, b in zip(self.values, other.values))
        return _Column(value + other for value in self.values)

    def __radd__(self, other):
        if other == 0:
            return self
        return self.__add__(other)

    def __truediv__(self, other):
        return _Column(value / other for value in self.values)


def _load_upstream_mase(path: Path, expected_sha256: str):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != expected_sha256:
        raise SystemExit(
            "SHA-256 mismatch: expected %s, got %s" % (expected_sha256, digest)
        )
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    function = next(
        node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "mase"
    )
    module = ast.Module(body=[function], type_ignores=[])
    namespace = {"np": SimpleNamespace(ndarray=object)}
    exec(compile(module, filename=str(path), mode="exec"), namespace)
    return namespace["mase"]


def _expected_mase(actual, predicted, hist_data, seasonality):
    numerator = sum(abs(a - p) for a, p in zip(actual, predicted)) / len(predicted)
    denominator = sum(
        abs(hist_data[i] - hist_data[i - seasonality])
        for i in range(seasonality, len(hist_data))
    ) / (len(hist_data) - seasonality)
    return numerator / denominator


def _run_case(mase, name, actual, predicted, hist_data, seasonality, expected_kind):
    try:
        observed = mase(
            _Column(actual),
            _Column(predicted),
            hist_data,
            seasonality=seasonality,
        )
        if expected_kind == "skip":
            passed = observed == -1
            expected = -1
        elif expected_kind == "valid":
            expected = _expected_mase(actual, predicted, hist_data, seasonality)
            passed = math.isclose(observed, expected, rel_tol=1e-12, abs_tol=1e-12)
        elif expected_kind == "exception":
            raise AssertionError("exception case returned a value")
        elif expected_kind == "different":
            expected = _expected_mase(actual, predicted, hist_data, seasonality)
            passed = not math.isclose(observed, expected, rel_tol=1e-12, abs_tol=1e-12)
            result = {
                "name": name,
                "status": "ok" if passed else "mismatch",
                "observed": observed,
                "expected": expected,
                "difference": observed - expected,
                "seasonality": seasonality,
                "hist_length": len(hist_data),
            }
            differences = [
                abs(hist_data[i] - hist_data[i - seasonality])
                for i in range(seasonality, len(hist_data))
            ]
            result.update({
                "full_seasonal_differences": differences,
                "full_difference_mean": sum(differences) / len(differences),
                "upstream_difference_indices_zero_based": list(range(seasonality + 1, len(hist_data))),
                "upstream_difference_values": differences[1:],
            })
            return result
        else:
            raise AssertionError("unknown expected kind")
        result = {
            "name": name,
            "status": "ok" if passed else "mismatch",
            "observed": observed,
            "expected": expected,
            "difference": observed - expected,
            "seasonality": seasonality,
            "hist_length": len(hist_data),
        }
        if expected_kind == "valid":
            differences = [
                abs(hist_data[i] - hist_data[i - seasonality])
                for i in range(seasonality, len(hist_data))
            ]
            result.update({
                "full_seasonal_differences": differences,
                "full_difference_mean": sum(differences) / len(differences),
                "upstream_difference_indices_zero_based": list(range(seasonality + 1, len(hist_data))),
                "upstream_difference_values": differences[1:],
            })
        return result
    except Exception as exc:  # boundary behavior is evidence too
        if expected_kind == "exception":
            passed = type(exc).__name__ == "ZeroDivisionError"
            return {
                "name": name,
                "status": "ok" if passed else "mismatch",
                "exception_type": type(exc).__name__,
                "exception": str(exc),
                "expected_exception": "ZeroDivisionError",
                "seasonality": seasonality,
                "hist_length": len(hist_data),
            }
        return {
            "name": name,
            "status": "exception",
            "exception_type": type(exc).__name__,
            "exception": str(exc),
            "seasonality": seasonality,
            "hist_length": len(hist_data),
        }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--expected-sha256", default=EXPECTED_SHA256)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    mase = _load_upstream_mase(args.upstream, args.expected_sha256)

    cases = [
        _run_case(
            mase,
            "zero-forecast-error-control",
            [10, 10],
            [10, 10],
            [0, 10, 30, 60, 100, 150],
            3,
            "valid",
        ),
        _run_case(
            mase,
            "valid-seasonality-3-counterexample",
            [20, 20],
            [10, 10],
            [0, 10, 30, 60, 100, 150],
            3,
            "different",
        ),
        _run_case(
            mase,
            "valid-seasonality-1-counterexample",
            [3, 3],
            [2, 2],
            [0, 1, 3, 6, 10],
            1,
            "different",
        ),
        _run_case(
            mase,
            "documented-default-skip",
            [1, 1],
            [0, 0],
            [0, 1, 2, 3],
            2,
            "skip",
        ),
        _run_case(
            mase,
            "short-history-boundary",
            [1],
            [0],
            [0, 1, 2, 3],
            3,
            "exception",
        ),
    ]
    result = {
        "upstream_sha256": hashlib.sha256(args.upstream.read_bytes()).hexdigest(),
        "expected_sha256": args.expected_sha256,
        "cases": cases,
        "interpretation": {
            "formula_start_index": "seasonality",
            "upstream_start_index": "seasonality + 1",
            "formula": "mean absolute forecast error divided by mean absolute seasonal-naive training difference",
        },
    }
    statuses = [case["status"] for case in cases]
    if statuses != ["ok"] * len(cases):
        raise SystemExit("witness assertions failed: " + repr(cases))
    payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(payload, encoding="utf-8")
    print(payload, end="")


if __name__ == "__main__":
    main()
