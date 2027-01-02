#!/usr/bin/env python3
"""Execute the upstream batch-count expression without copying upstream code."""
import argparse
import ast
import hashlib
import json
from pathlib import Path

EXPECTED_SHA256 = "9dbbf3aa48ac3a1005bde02161d812065926e7dacc3179b85256e587f47b2092"


def find_batch_assignments(source):
    tree = ast.parse(source, filename="upstream_train.py")
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name in {"train_one_epoch", "eval_one_epoch"}:
            for child in ast.walk(node):
                if isinstance(child, ast.Assign):
                    if any(isinstance(t, ast.Name) and t.id == "num_batches" for t in child.targets):
                        found.append((node.name, child.lineno, child.value))
    return found


def execute_expression(expr, file_size, batch_size):
    expression = ast.Expression(expr)
    expression = ast.fix_missing_locations(expression)
    code = compile(expression, "upstream_batch_expression", "eval")
    return eval(code, {"file_size": file_size, "BATCH_SIZE": batch_size}, {})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True)
    args = parser.parse_args()
    path = Path(args.upstream)
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit("sha256 mismatch for upstream file")
    source = data.decode("utf-8")
    assignments = find_batch_assignments(source)
    if len(assignments) != 2:
        raise SystemExit("expected two upstream num_batches assignments")
    expressions = {name: ast.unparse(expr) for name, _, expr in assignments}
    if set(expressions.values()) != {"file_size // BATCH_SIZE"}:
        raise SystemExit("unexpected upstream batch expression")

    cases = [
        ("exact_multiple", 48, 24),
        ("one_item_remainder", 49, 24),
        ("smaller_than_batch", 23, 24),
        ("empty_input", 0, 24),
        ("room_inference_batch_one", 49, 1),
        ("room_inference_batch_seven", 49, 7),
    ]
    rows = []
    for name, file_size, batch_size in cases:
        num_batches = execute_expression(assignments[0][2], file_size, batch_size)
        covered = num_batches * batch_size
        rows.append({
            "case": name,
            "file_size": file_size,
            "batch_size": batch_size,
            "upstream_num_batches": num_batches,
            "covered_items_by_range_loop": covered,
            "omitted_items": file_size - covered,
        })

    try:
        execute_expression(assignments[0][2], 1, 0)
    except ZeroDivisionError:
        zero_batch = "rejected with ZeroDivisionError"
    else:
        zero_batch = "unexpectedly accepted"

    result = {
        "upstream_file": path.name,
        "sha256": digest,
        "assignments": [
            {"function": name, "line": line, "expression": expressions[name]}
            for name, line, _ in assignments
        ],
        "cases": rows,
        "zero_batch_case": zero_batch,
        "finding": "Training validation covers only full input blocks when file_size is not divisible by BATCH_SIZE; the room-inference batch-size 1 and 7 controls cover all 49 blocks.",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
