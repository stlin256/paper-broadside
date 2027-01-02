#!/usr/bin/env python3
"""AST witness for the fixed LLMBar evaluator mapping bug.

Standard library only. The upstream file is supplied with --upstream and is
hashed before the selected statements are executed.
"""
import argparse
import ast
import hashlib
import json
import math
from pathlib import Path

EXPECTED_SHA256 = "8f9a645239d91d5ad0ffcf977425714e285663a853eefcd21b11bf43a525229a"
EXPECTED_COMMIT = "900616bff90b6c6c8e1681f7d079250637c55992"


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_mapping_statements(source):
    tree = ast.parse(source, filename="evaluate.py")
    main_blocks = []
    for node in tree.body:
        if isinstance(node, ast.If):
            test = node.test
            if (
                isinstance(test, ast.Compare)
                and isinstance(test.left, ast.Name)
                and test.left.id == "__name__"
                and len(test.ops) == 1
                and isinstance(test.ops[0], ast.Eq)
                and len(test.comparators) == 1
                and isinstance(test.comparators[0], ast.Constant)
                and test.comparators[0].value == "__main__"
            ):
                main_blocks.append(node)
    if len(main_blocks) != 1:
        raise AssertionError("expected one __main__ block")
    loops = [
        node
        for node in ast.walk(main_blocks[0])
        if isinstance(node, ast.For)
        and isinstance(node.target, ast.Name)
        and node.target.id == "instance"
    ]
    if len(loops) != 1:
        raise AssertionError("expected one dataset loop")
    loop = loops[0]
    # The fixed commit's second label assignment and the two conversion
    # assignments are followed by the three list appends. Select them by the
    # stable source span and assert the shape before execution.
    statements = [node for node in loop.body if 535 <= node.lineno <= 540]
    if [node.lineno for node in statements] != [535, 536, 537, 538, 539, 540]:
        raise AssertionError("unexpected mapping statement span")
    if not all(isinstance(node, (ast.Assign, ast.Expr)) for node in statements):
        raise AssertionError("unexpected mapping AST shape")
    module = ast.Module(body=statements, type_ignores=[])
    return ast.fix_missing_locations(module)


def execute_mapping(compiled, cases):
    namespace = {
        "kappa_y1_False": [],
        "kappa_y1_True": [],
        "kappa_y2": [],
    }
    for case in cases:
        namespace.update(
            {
                "instance": {"label": case["label"]},
                "output_False": case["output_False"],
                "output_True": case["output_True"],
            }
        )
        exec(compiled, namespace, namespace)
    return {
        "false": namespace["kappa_y1_False"],
        "true": namespace["kappa_y1_True"],
        "gold": namespace["kappa_y2"],
    }


def cohen_kappa(y_pred, y_true):
    labels = sorted(set(y_pred) | set(y_true), key=repr)
    n = len(y_true)
    if n == 0:
        raise ValueError("empty input")
    observed = sum(pred == truth for pred, truth in zip(y_pred, y_true)) / n
    pred_counts = {label: y_pred.count(label) for label in labels}
    true_counts = {label: y_true.count(label) for label in labels}
    expected = sum(
        pred_counts[label] * true_counts[label] for label in labels
    ) / (n * n)
    if math.isclose(expected, 1.0):
        raise ValueError("undefined kappa for unit chance agreement")
    return observed, expected, (observed - expected) / (1.0 - expected)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True)
    args = parser.parse_args()
    upstream = Path(args.upstream)
    actual_sha256 = sha256_file(upstream)
    if actual_sha256 != EXPECTED_SHA256:
        raise SystemExit(
            "SHA-256 mismatch: expected {} got {}".format(
                EXPECTED_SHA256, actual_sha256
            )
        )
    source = upstream.read_text(encoding="utf-8")
    compiled = compile(find_mapping_statements(source), filename="evaluate.py", mode="exec")

    perfect = [
        {"label": 1, "output_False": "1", "output_True": "1"},
        {"label": 2, "output_False": "2", "output_True": "2"},
    ]
    boundaries = [
        {"label": 1, "output_False": "0", "output_True": "0"},
        {"label": 2, "output_False": "1", "output_True": "1"},
        {"label": 1, "output_False": "2", "output_True": "2"},
        {"label": 2, "output_False": None, "output_True": "unexpected"},
    ]
    perfect_map = execute_mapping(compiled, perfect)
    boundary_map = execute_mapping(compiled, boundaries)

    assert perfect_map["false"] == [1, 0]
    assert perfect_map["true"] == [1, 0]
    assert perfect_map["gold"] == [1, 2]
    assert boundary_map["false"] == [0, 1, 0, 0]
    assert boundary_map["true"] == [0, 1, 0, 0]
    assert boundary_map["gold"] == [1, 2, 1, 2]

    raw_accuracy = sum(
        case["output_False"] == str(case["label"]) for case in perfect
    ) / len(perfect)
    observed, chance, code_kappa = cohen_kappa(perfect_map["false"], perfect_map["gold"])
    assert (observed, chance) == (1 / 2, 1 / 4)
    _, _, correct_kappa = cohen_kappa([1, 2], perfect_map["gold"])
    assert raw_accuracy == 1.0
    assert abs(code_kappa - (1.0 / 3.0)) < 1e-12
    assert correct_kappa == 1.0

    result = {
        "upstream_sha256": actual_sha256,
        "upstream_commit": EXPECTED_COMMIT,
        "ast_statement_lines": [535, 536, 537, 538, 539, 540],
        "perfect_cases": 2,
        "perfect_raw_accuracy": raw_accuracy,
        "perfect_code_mapping_false": perfect_map["false"],
        "perfect_gold": perfect_map["gold"],
        "observed_agreement": observed,
        "chance_agreement": chance,
        "perfect_code_kappa": code_kappa,
        "perfect_correct_mapping": [1, 2],
        "perfect_correct_kappa": correct_kappa,
        "boundary_code_mapping_false": boundary_map["false"],
        "boundary_gold": boundary_map["gold"],
        "assertions": [
            "option 0 enters the true conversion branch",
            "option 1 enters the true conversion branch",
            "option 2 enters the false branch and becomes 0",
            "unexpected and None enter the false branch and become 0",
            "both swap lists execute the same conversion",
        ],
    }
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
