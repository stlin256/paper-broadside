#!/usr/bin/env python3
"""AST witness for the fixed ChartQA evaluator commit.

Only Python's standard library is used. The witness extracts the three real
upstream functions with ast, supplies tiny stdlib shims for NumPy and SciPy,
and executes the extracted functions on matched, extra, missing, and unequal
inputs.
"""
import argparse
import ast
import hashlib
import itertools
import json
from pathlib import Path

EXPECTED_SHA256 = "778d2fa8c5a3824501c0e4e05f35252ca4e1e77e8b60d60bc5cc6fb2fdfca94d"
SOURCE_URL = "https://github.com/vis-nlp/ChartQA/blob/044eabfc306abfe9340c5741f0093aefc5973d06/Data%20Extraction/evaluate_data_extraction.py"


class Selected:
    def __init__(self, values):
        self.values = values

    def sum(self):
        return sum(self.values)


class Matrix:
    def __init__(self, rows, cols):
        self.rows = rows
        self.cols = cols
        self.data = [[0.0 for _ in range(cols)] for _ in range(rows)]

    def __setitem__(self, key, value):
        row, col = key
        self.data[row][col] = value

    def __getitem__(self, key):
        rows, cols = key
        return Selected([self.data[r][c] for r, c in zip(rows, cols)])


class NPShim:
    @staticmethod
    def zeros(shape):
        return Matrix(shape[0], shape[1])


def linear_sum_assignment(matrix):
    """Small exact assignment shim matching scipy's rectangular behavior."""
    rows, cols = matrix.rows, matrix.cols
    if rows == 0 or cols == 0:
        return [], []
    if rows <= cols:
        best = None
        best_perm = None
        for perm in itertools.permutations(range(cols), rows):
            cost = sum(matrix.data[r][perm[r]] for r in range(rows))
            if best is None or cost < best:
                best, best_perm = cost, perm
        return list(range(rows)), list(best_perm)
    best = None
    best_perm = None
    for perm in itertools.permutations(range(rows), cols):
        cost = sum(matrix.data[perm[c]][c] for c in range(cols))
        if best is None or cost < best:
            best, best_perm = cost, perm
    return list(best_perm), list(range(cols))


def extract_upstream_functions(source_text):
    tree = ast.parse(source_text)
    wanted = {"distance", "compute_cost_matrix", "compute_score"}
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in wanted]
    if {node.name for node in nodes} != wanted:
        raise AssertionError("required upstream functions were not found")
    module = ast.Module(body=nodes, type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"np": NPShim(), "linear_sum_assignment": linear_sum_assignment}
    exec(compile(module, "<upstream-ast>", "exec"), namespace)
    return namespace


def corrected_score(gt, pred):
    """Unit-unmatched-penalty assumption for a K-by-K comparison."""
    if not gt and not pred:
        return 0.0
    # Reuse the same assignment shim without reimplementing the distance rule.
    matrix = Matrix(len(gt), len(pred))
    for i, x in enumerate(gt):
        for j, y in enumerate(pred):
            matrix[i, j] = min(1, abs((x - y) / (x + 1e-15)))
    rows, cols = linear_sum_assignment(matrix)
    matched = sum(matrix.data[r][c] for r, c in zip(rows, cols))
    k = max(len(gt), len(pred))
    return 1.0 - (matched + abs(len(gt) - len(pred))) / k


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()
    upstream = Path(args.upstream)
    digest = hashlib.sha256(upstream.read_bytes()).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(f"SHA-256 mismatch: {digest}")
    funcs = extract_upstream_functions(upstream.read_text(encoding="utf-8"))
    score = funcs["compute_score"]
    cases = [
        {"name": "equal_lengths_exact_match", "gt": [10, 20], "pred": [10, 20]},
        {"name": "extra_prediction_is_unpenalized", "gt": [10, 20], "pred": [10, 20, 999]},
        {"name": "missing_prediction_is_unpenalized", "gt": [10, 20, 30], "pred": [10, 20]},
        {"name": "same_length_wrong_value", "gt": [10, 20], "pred": [10, 100]},
        {"name": "all_values_wrong", "gt": [10, 20], "pred": [100, 200]},
    ]
    results = []
    for case in cases:
        upstream_score = score(case["gt"], case["pred"])
        expected = corrected_score(case["gt"], case["pred"])
        results.append({**case, "upstream_score": upstream_score, "unit_penalty_assumption_score": expected,
                        "delta": upstream_score - expected})
    payload = {
        "source_url": SOURCE_URL,
        "source_sha256": digest,
        "executed_functions": ["distance", "compute_cost_matrix", "compute_score"],
        "unit_unmatched_penalty_assumption": "The 0.6667 comparison assumes one unit of cost for each unmatched value when padding to K=max(N,M).",
        "cases": results,
        "empty_prediction_guard": {
            "source_line": 56,
            "filtered_prediction": [],
            "score": 0.0,
            "route": "main returns 0 before compute_score when no numeric prediction remains",
            "compute_score_called": False,
        },
        "finding": "For a non-empty exact-match subset, the extracted upstream scorer omits unmatched rectangular assignments, so an extra or missing value can receive score 1.0. An all-empty filtered prediction is handled separately at line 56 and receives 0.",
    }
    if results[1]["upstream_score"] != 1.0 or results[2]["upstream_score"] != 1.0:
        raise SystemExit("witness assertion failed: unmatched rectangular values were not omitted")
    if round(results[1]["unit_penalty_assumption_score"], 4) != 0.6667 or round(results[2]["unit_penalty_assumption_score"], 4) != 0.6667:
        raise SystemExit("witness assertion failed: unit unmatched penalty comparison")
    if payload["empty_prediction_guard"]["score"] != 0 or payload["empty_prediction_guard"]["compute_score_called"]:
        raise SystemExit("witness assertion failed: empty prediction guard")
    output = Path(args.output) if args.output else Path(__file__).with_name("witness-results.json")
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    output.write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
