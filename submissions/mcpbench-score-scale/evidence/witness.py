#!/usr/bin/env python3
"""AST witness for the MCP-Bench judge-score scale mismatch.

The upstream file is supplied separately with --upstream.  This script never
imports the upstream module.  It hashes the file first, extracts the real
LLMJudge scoring method and arithmetic assignments with ast, and executes those
extracted nodes on deterministic inputs.
"""

import argparse
import ast
import hashlib
import json
import logging
import pathlib
import sys
from typing import Any, Dict, Iterable, List, Tuple


EXPECTED_SHA256 = "a0ab0a48af74209225845323937f20ac3a0ce29cb69d00ec3ef3b62ac0be8d2a"
SOURCE_URL = (
    "https://raw.githubusercontent.com/Accenture/mcp-bench/"
    "124f2099ac29159b6000096676d7d4c8d8e4ef19/benchmark/evaluator.py"
)
CLASS_NAME = "LLMJudge"
STANDARD_METHOD = "_perform_evaluation"
STABILITY_METHOD = "_calculate_average_scores"
SIX_SCORES = [
    "task_fulfillment",
    "grounding",
    "tool_appropriateness",
    "parameter_accuracy",
    "dependency_awareness",
    "parallelism_and_efficiency",
]
THREE_AGGREGATES = [
    "task_completion_score",
    "tool_selection_score",
    "planning_effectiveness_and_efficiency_score",
]
LIST_NAMES = [
    "task_completion_scores",
    "tool_selection_scores",
    "planning_scores",
]
STANDARD_TARGETS = set(SIX_SCORES + THREE_AGGREGATES + LIST_NAMES)


class QuietLogger:
    def warning(self, message: str) -> None:
        return None

    def info(self, message: str) -> None:
        return None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, help="Pinned upstream evaluator.py")
    parser.add_argument("--expected-sha256", default=EXPECTED_SHA256)
    parser.add_argument("--output", type=pathlib.Path, default=pathlib.Path(__file__).with_name("witness-output.json"))
    return parser.parse_args()


def find_class(tree: ast.Module, name: str) -> ast.ClassDef:
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == name:
            return node
    raise LookupError("class not found: " + name)


def find_method(class_node: ast.ClassDef, name: str) -> ast.AsyncFunctionDef | ast.FunctionDef:
    for node in class_node.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return node
    raise LookupError("method not found: " + name)


def target_name(node: ast.Assign) -> str | None:
    for target in node.targets:
        if isinstance(target, ast.Name):
            return target.id
    return None


def source_assignments(method: ast.FunctionDef | ast.AsyncFunctionDef) -> List[ast.Assign]:
    assignments: List[ast.Assign] = []
    for node in ast.walk(method):
        if isinstance(node, ast.Assign) and target_name(node) in STANDARD_TARGETS:
            assignments.append(node)
    return sorted(assignments, key=lambda node: (node.lineno, node.col_offset))


def compile_standard_path(method: ast.FunctionDef | ast.AsyncFunctionDef):
    assignments = source_assignments(method)
    required = STANDARD_TARGETS.copy()
    found = {target_name(node) for node in assignments}
    missing = sorted(required - found)
    if missing:
        raise AssertionError("missing source assignments: " + ", ".join(missing))

    body: List[ast.stmt] = [ast.copy_location(node, node) for node in assignments]
    keys = SIX_SCORES + THREE_AGGREGATES
    body.append(
        ast.Return(
            value=ast.Dict(
                keys=[ast.Constant(value=key) for key in keys],
                values=[ast.Name(id=key, ctx=ast.Load()) for key in keys],
            )
        )
    )
    args = ast.arguments(
        posonlyargs=[],
        args=[ast.arg(arg="result")],
        vararg=None,
        kwonlyargs=[],
        kw_defaults=[],
        kwarg=None,
        defaults=[],
    )
    function = ast.FunctionDef(
        name="extracted_standard_path",
        args=args,
        body=body,
        decorator_list=[],
        returns=None,
    )
    module = ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[]))
    namespace: Dict[str, Any] = {}
    exec(compile(module, "<ast-extracted-standard-path>", "exec"), namespace)
    return namespace["extracted_standard_path"], assignments


def compile_method(class_node: ast.ClassDef, method_name: str):
    method = find_method(class_node, method_name)
    method_copy = ast.fix_missing_locations(ast.parse(ast.unparse(method)).body[0])
    extracted_class = ast.ClassDef(
        name="ExtractedLLMJudge",
        bases=[],
        keywords=[],
        body=[method_copy],
        decorator_list=[],
    )
    module = ast.fix_missing_locations(ast.Module(body=[extracted_class], type_ignores=[]))
    namespace: Dict[str, Any] = {
        "List": list,
        "Dict": dict,
        "Any": Any,
        "Optional": Any,
        "logger": QuietLogger(),
        "ValueError": ValueError,
        "RuntimeError": RuntimeError,
    }
    exec(compile(module, "<ast-extracted-stability-path>", "exec"), namespace)
    return namespace["ExtractedLLMJudge"](), method


def ifexp_results(assignments: Iterable[ast.Assign]) -> Dict[str, Any]:
    results: Dict[str, Any] = {}
    for node in assignments:
        name = target_name(node)
        if name not in THREE_AGGREGATES or not isinstance(node.value, ast.IfExp):
            continue
        expression = ast.Expression(body=node.value)
        expression = ast.fix_missing_locations(expression)
        variables = {list_name: [] for list_name in LIST_NAMES}
        value = eval(compile(expression, "<ast-extracted-empty-branch>", "eval"), {}, variables)
        results[name] = {"empty_list_value": value, "source_line": node.lineno}
    return results


def normalise(raw: Dict[str, Any]) -> Dict[str, Any]:
    return {
        key: (value / 10 if isinstance(value, (int, float)) else value)
        for key, value in raw.items()
    }


def score_record(values: List[Any], label: str) -> Dict[str, Any]:
    return {
        "label": label,
        "task_fulfillment": values[0],
        "grounding": values[1],
        "tool_appropriateness": values[2],
        "parameter_accuracy": values[3],
        "dependency_awareness": values[4],
        "parallelism_and_efficiency": values[5],
        "task_completion_analysis": label,
        "tool_selection_analysis": label,
        "planning_effectiveness_and_efficiency_analysis": label,
    }


def mismatch_fields(raw: Dict[str, Any], expected: Dict[str, Any]) -> List[str]:
    return [key for key in expected if raw.get(key) != expected[key]]


def main() -> int:
    args = parse_args()
    upstream = pathlib.Path(args.upstream)
    data = upstream.read_bytes()
    observed_sha256 = hashlib.sha256(data).hexdigest()
    if observed_sha256 != args.expected_sha256:
        raise SystemExit(
            "SHA-256 mismatch: expected " + args.expected_sha256 + ", observed " + observed_sha256
        )

    tree = ast.parse(data.decode("utf-8"), filename=str(upstream))
    class_node = find_class(tree, CLASS_NAME)
    standard_method = find_method(class_node, STANDARD_METHOD)
    stability_method = find_method(class_node, STABILITY_METHOD)
    standard_path, standard_assignments = compile_standard_path(standard_method)
    stability_instance, _ = compile_method(class_node, STABILITY_METHOD)

    perfect_input = {name: 10 for name in SIX_SCORES}
    mixed_values = [2, 4, 6, 8, 10, 2]
    mixed_input = dict(zip(SIX_SCORES, mixed_values))
    zero_input = {name: 0 for name in SIX_SCORES}

    standard_tests: List[Dict[str, Any]] = []
    for label, input_record in (
        ("perfect_10_of_10", perfect_input),
        ("mixed_scores", mixed_input),
        ("zero_boundary", zero_input),
    ):
        raw = standard_path(input_record)
        expected = normalise(raw)
        standard_tests.append(
            {
                "label": label,
                "input": input_record,
                "raw_upstream_output": raw,
                "example_divide_by_10_expected": expected,
                "mismatch_fields": mismatch_fields(raw, expected),
            }
        )

    stability_tests: List[Dict[str, Any]] = []
    stability_inputs = [
        ("one_perfect_record", [score_record([10, 10, 10, 10, 10, 10], "perfect")]),
        (
            "two_record_average",
            [
                score_record([2, 4, 6, 8, 10, 2], "a"),
                score_record([4, 6, 8, 10, 2, 4], "b"),
            ],
        ),
        ("non_numeric_filtered", [score_record(["bad", 4, 6, 8, 10, 0], "bad")]),
    ]
    for label, records in stability_inputs:
        raw = stability_instance._calculate_average_scores(records)
        expected = normalise(raw)
        stability_tests.append(
            {
                "label": label,
                "raw_upstream_output": raw,
                "example_divide_by_10_expected": expected,
                "mismatch_fields": mismatch_fields(raw, expected),
            }
        )

    boundary_tests: List[Dict[str, Any]] = []
    try:
        stability_instance._calculate_average_scores([])
        boundary_tests.append({"label": "empty_all_scores", "outcome": "returned"})
    except Exception as exc:  # noqa: BLE001 - witness records the real branch
        boundary_tests.append(
            {"label": "empty_all_scores", "outcome": "raised", "exception": type(exc).__name__, "message": str(exc)}
        )
    try:
        stability_instance._calculate_average_scores([None])
        boundary_tests.append({"label": "none_record", "outcome": "returned"})
    except Exception as exc:  # noqa: BLE001 - witness records the real branch
        boundary_tests.append(
            {"label": "none_record", "outcome": "raised", "exception": type(exc).__name__, "message": str(exc)}
        )

    # Scale-only aggregation-order contrast: five identical shuffled-prompt
    # records make both orders equal without claiming that this is the real
    # evaluation pipeline's aggregation order.
    five_identical = [mixed_values[:] for _ in range(5)]
    per_subitem_mean = [sum(row[i] for row in five_identical) / len(five_identical) for i in range(6)]
    aggregate_after_subitem_mean = [
        sum(per_subitem_mean[0:2]) / 2,
        sum(per_subitem_mean[2:4]) / 2,
        sum(per_subitem_mean[4:6]) / 2,
    ]
    per_record_axis_means = [
        [sum(row[0:2]) / 2, sum(row[2:4]) / 2, sum(row[4:6]) / 2]
        for row in five_identical
    ]
    aggregate_before_subitem_mean = [
        sum(row[axis] for row in per_record_axis_means) / len(per_record_axis_means)
        for axis in range(3)
    ]
    aggregation_order_scale_check = {
        "records": 5,
        "each_record": mixed_values,
        "aggregate_after_subitem_mean": aggregate_after_subitem_mean,
        "aggregate_before_subitem_mean": aggregate_before_subitem_mean,
        "equal": aggregate_after_subitem_mean == aggregate_before_subitem_mean,
        "scope": "scale check only; does not identify the real five-round evaluation aggregation order",
    }

    relevant_nodes = source_assignments(standard_method)
    source_lines = sorted({node.lineno for node in relevant_nodes})
    result = {
        "source": {
            "url": SOURCE_URL,
            "sha256": observed_sha256,
            "class": CLASS_NAME,
            "standard_method": STANDARD_METHOD,
            "stability_method": STABILITY_METHOD,
            "standard_assignment_lines": source_lines,
        },
        "ast_extraction": {
            "six_scores": SIX_SCORES,
            "three_aggregates": THREE_AGGREGATES,
            "list_variables": LIST_NAMES,
            "standard_assignments_executed": [target_name(node) for node in relevant_nodes],
            "normalization_divide_by_10_in_extracted_source": False,
        },
        "standard_path_tests": standard_tests,
        "stability_path_tests": stability_tests,
        "empty_list_else_branches": ifexp_results(relevant_nodes),
        "boundary_and_exception_tests": boundary_tests,
        "aggregation_order_scale_check": aggregation_order_scale_check,
        "interpretation": {
            "example_assumption": "For this scale check only, divide each axis mean by 10. This is an example assumption, not a proven unique conversion.",
            "code_rule": "The extracted source returns the 1-10 values and averages unchanged.",
            "stable_counterexample": "A perfect 10 is returned as 10.0 while the example /10 scale check gives 1.0.",
        },
    }
    payload = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if not standard_tests[0]["mismatch_fields"] or not standard_tests[1]["mismatch_fields"]:
        raise SystemExit("witness assertion failed: expected scale mismatch in perfect and mixed cases")
    perfect = standard_tests[0]
    mixed = standard_tests[1]
    if perfect["raw_upstream_output"]["task_fulfillment"] != 10 or perfect["example_divide_by_10_expected"]["task_fulfillment"] != 1:
        raise SystemExit("witness assertion failed: perfect 10/10 scale")
    if [mixed["raw_upstream_output"][key] for key in THREE_AGGREGATES] != [3.0, 7.0, 6.0]:
        raise SystemExit("witness assertion failed: mixed axis means")
    if not aggregation_order_scale_check["equal"]:
        raise SystemExit("witness assertion failed: identical-five aggregation scale check")
    args.output.write_text(payload, encoding="utf-8")
    sys.stdout.write(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
