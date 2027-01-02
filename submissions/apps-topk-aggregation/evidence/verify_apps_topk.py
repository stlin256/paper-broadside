#!/usr/bin/env python3
"""Standard-library witness for the APPS multi-candidate aggregation path."""
from __future__ import annotations

import argparse
import ast
import contextlib
import hashlib
import io
import json
import pathlib

EXPECTED_SHA256 = "5065901e3efd735ffc2fcbd7c3d275c7347639cc1d2155061d9a769ebef12154"


class FakeArray:
    def __init__(self, value):
        self.value = value

    def __gt__(self, other):
        return FakeArray([[item > other for item in row] for row in self.value])

    def __iter__(self):
        return iter(self.value)


class FakeNumpy:
    @staticmethod
    def asarray(value):
        return FakeArray(value)

    @staticmethod
    def mean(value):
        if isinstance(value, FakeArray):
            value = value.value
        if value and isinstance(value[0], (int, float, bool)):
            return sum(value) / len(value)
        flat = [item for row in value for item in row]
        return sum(flat) / len(flat)

    @staticmethod
    def all(value):
        return all(item for row in value for item in row)


def load_upstream_print_results(path: pathlib.Path):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(f"SHA256 mismatch: expected {EXPECTED_SHA256}, got {digest}")
    tree = ast.parse(raw.decode("utf-8"), filename=str(path))
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "print_results")
    namespace = {"np": FakeNumpy, "Dict": dict, "argparse": argparse}
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(path), "exec", dont_inherit=True), namespace)
    return namespace["print_results"], digest


def invoke(print_results, rows, debug=False):
    stream = io.StringIO()
    with contextlib.redirect_stdout(stream):
        print_results({"0": rows}, argparse.Namespace(debug=debug))
    return stream.getvalue()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True)
    parser.add_argument("--results")
    args = parser.parse_args()
    path = pathlib.Path(args.upstream)
    print_results, digest = load_upstream_print_results(path)

    one_candidate = invoke(print_results, [[True, True]])
    no_args = io.StringIO()
    with contextlib.redirect_stdout(no_args):
        print_results({"0": [[True]]})
    debug_one_candidate = invoke(print_results, [[True, True]], debug=True)
    def best(rows):
        return {"test_case_average": max(sum(row)/len(row) for row in rows),
                "strict_accuracy": float(any(map(all, rows)))}

    rows = [[True, True], [False, False]]
    two_candidates = invoke(print_results, rows)
    expected_best_of_two = best(rows)
    split = [[True, False], [False, True]]
    split_output = invoke(print_results, split)
    per_test = [any(column) for column in zip(*split)]
    split_best = best(split)
    expected_one_candidate = {"test_case_average": 1.0, "strict_accuracy": 1.0}

    result = {
        "upstream_sha256": digest,
        "source_function": "print_results",
        "control_one_candidate": {
            "rows": [[True, True]],
            "official_output": one_candidate,
            "debug_output": debug_one_candidate,
            "no_args_output": no_args.getvalue(),
            "expected_best_of_one": expected_one_candidate,
        },
        "counterexample_two_candidates": {
            "rows": [[True, True], [False, False]],
            "official_output": two_candidates,
            "expected_best_of_two": expected_best_of_two,
            "expected_reason": "the first candidate passes every test, so best-of-two remains 100% test-case average and 100% strict accuracy",
        },
        "complementary": {"rows": split, "official_output": split_output,
                          "best_program": split_best, "per_test_or": per_test,
                          "per_test_strict": float(all(per_test))},
        "assertions": {
            "sha256_checked": digest == EXPECTED_SHA256,
            "one_candidate_control_is_100_percent": "Test Case Average (average accuracy over problems) = 1.0" in one_candidate and "Strict Accuracy (all test cases passed / total problems) = 1.0" in one_candidate,
            "debug_branch_runs": "number of test cases run = 1" in debug_one_candidate,
            "no_args_skip_branch_runs": "Test Case Average (average accuracy over problems) = 1.0" in no_args.getvalue(),
            "two_candidate_official_average_is_50_percent": "Test Case Average (average accuracy over problems) = 0.5" in two_candidates,
            "two_candidate_official_strict_is_zero": "Strict Accuracy (all test cases passed / total problems) = 0.0" in two_candidates,
            "best_program_full": expected_best_of_two == expected_one_candidate,
            "split_official": split_output == two_candidates,
            "split_best": split_best == {"test_case_average": 0.5, "strict_accuracy": 0.0},
            "split_per_test": all(per_test),
        },
    }
    result["all_assertions_pass"] = all(result["assertions"].values())
    encoded = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    print(encoded, end="")
    if args.results:
        pathlib.Path(args.results).write_text(encoded, encoding="utf-8")
    if not result["all_assertions_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
