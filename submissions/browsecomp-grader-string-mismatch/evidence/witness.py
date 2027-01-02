#!/usr/bin/env python3
"""Re-run BrowseComp's grader path from a fixed external source file.

Only the Python standard library is used. The upstream source is never copied.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import warnings
from pathlib import Path

EXPECTED_COMMIT = "652c89d0ca9df547706735883097e9537d40dc47"
EXPECTED_SHA256 = "0bfb33cfdf5fa0e0d7da48068cc86c5a22acc755979be4a2b46f8a821cc44b74"


def find_assignment(tree: ast.Module, name: str) -> ast.Assign:
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name for target in node.targets
        ):
            return node
    raise RuntimeError(f"missing assignment: {name}")


def find_method(tree: ast.Module, class_name: str, method_name: str) -> ast.FunctionDef:
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            for child in node.body:
                if isinstance(child, ast.FunctionDef) and child.name == method_name:
                    return child
    raise RuntimeError(f"missing method: {class_name}.{method_name}")


def find_assigned_expression(method: ast.FunctionDef, target_name: str) -> ast.expr:
    for node in ast.walk(method):
        if isinstance(node, ast.Assign):
            if any(isinstance(t, ast.Name) and t.id == target_name for t in node.targets):
                return node.value
    raise RuntimeError(f"missing {target_name} expression")


class FakeResponse:
    def __init__(self, text: str):
        self.response_text = text


class FakeGrader:
    def __init__(self, text: str):
        self.text = text

    def _pack_message(self, *, content: str, role: str) -> dict[str, str]:
        return {"content": content, "role": role}

    def __call__(self, _messages: list[dict[str, str]]) -> FakeResponse:
        return FakeResponse(self.text)


def main() -> None:
    warnings.filterwarnings("ignore", category=SyntaxWarning)
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--upstream",
        required=True,
        help="Path to the external fixed-checkout browsecomp_eval.py, or its repository root",
    )
    args = parser.parse_args()
    source_path = Path(args.upstream)
    if source_path.is_dir():
        source_path = source_path / "browsecomp_eval.py"
    raw = source_path.read_bytes()
    actual_sha256 = hashlib.sha256(raw).hexdigest()
    if actual_sha256 != EXPECTED_SHA256:
        raise SystemExit(
            f"SHA-256 mismatch: expected {EXPECTED_SHA256}, got {actual_sha256}"
        )

    tree = ast.parse(raw.decode("utf-8"), filename=source_path.name)
    prompt_node = find_assignment(tree, "GRADER_TEMPLATE")
    grade_node = find_method(tree, "BrowseCompEval", "grade_sample")
    call_node = find_method(tree, "BrowseCompEval", "__call__")
    is_correct_expr = find_assigned_expression(call_node, "is_correct")
    is_incorrect_expr = find_assigned_expression(call_node, "is_incorrect")

    module = ast.Module(
        body=[
            ast.Import(names=[ast.alias(name="re")]),
            prompt_node,
            grade_node,
        ],
        type_ignores=[],
    )
    ast.fix_missing_locations(module)
    namespace: dict[str, object] = {}
    exec(compile(module, source_path.name, "exec"), namespace)
    grade_sample = namespace["grade_sample"]

    is_correct_code = compile(ast.fix_missing_locations(ast.Expression(body=is_correct_expr)), source_path.name, "eval")
    is_incorrect_code = compile(ast.fix_missing_locations(ast.Expression(body=is_incorrect_expr)), source_path.name, "eval")

    cases = [
        ("normal_yes", "correct: yes"),
        ("normal_no", "correct: no"),
        ("explanation_then_yes", "reasoning text\ncorrect: yes\nconfidence: 100"),
        ("wrong_case_falls_back", "Correct: yes"),
        ("no_match_falls_back", "no label here"),
        ("empty_falls_back", ""),
    ]
    results = []
    for name, grader_text in cases:
        fake = type("FakeSelf", (), {"grader_model": FakeGrader(grader_text)})()
        returned = grade_sample(fake, "question", "gold", "agent response")
        is_correct = bool(eval(is_correct_code, {}, {"grade_result": returned}))
        is_incorrect = bool(eval(is_incorrect_code, {}, {"grade_result": returned}))
        results.append(
            {
                "case": name,
                "grader_output": grader_text,
                "upstream_grade_sample_return": returned,
                "upstream_is_correct": is_correct,
                "upstream_is_incorrect": is_incorrect,
            }
        )

    expected_protocol = {
        "correct: yes": {"is_correct": True, "is_incorrect": False},
        "correct: no": {"is_correct": False, "is_incorrect": True},
    }
    protocol_check = {
        row["case"]: {
            "is_correct": row["upstream_is_correct"],
            "is_incorrect": row["upstream_is_incorrect"],
        }
        for row in results[:2]
    }
    print(
        json.dumps(
            {
                "upstream_commit": EXPECTED_COMMIT,
                "upstream_sha256": actual_sha256,
                "source_file": "browsecomp_eval.py",
                "extracted_nodes": [
                    "GRADER_TEMPLATE",
                    "BrowseCompEval.grade_sample",
                    "BrowseCompEval.__call__.is_correct",
                    "BrowseCompEval.__call__.is_incorrect",
                ],
                "expected_protocol": expected_protocol,
                "observed": results,
                "protocol_check": protocol_check,
                "all_observed_is_correct_false": all(
                    not row["upstream_is_correct"] for row in results
                ),
                "normal_no_is_incorrect_false": not results[1]["upstream_is_incorrect"],
                "normal_sample_print_accuracy": 0.0,
                "fallback_cases_is_incorrect_true": all(
                    row["upstream_is_incorrect"] for row in results[3:]
                ),
                "conclusion": (
                    "grade_sample returns the full 'correct: yes/no' match via match.group(0), "
                    "while the upstream is_correct and is_incorrect expressions compare that value "
                    "against bare 'yes' and 'no'. Normal 'correct: yes' and 'correct: no' both yield "
                    "is_correct=False and is_incorrect=False; only fallback unparsed strings return bare 'no'."
                ),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
