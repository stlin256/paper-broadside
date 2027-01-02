#!/usr/bin/env python3
"""AST witness for the pinned LiveBench Zebra Puzzle scorer.

Downloads one fixed upstream file, verifies its SHA-256, extracts the named
function with the Python AST, and runs controls plus a minimal false-positive
counterexample.  The test strings are synthetic and avoid embedding benchmark
prompts or source excerpts.
"""
from __future__ import annotations

import ast
import copy
import hashlib
import json
import re
import urllib.request

SOURCE_URL = (
    "https://raw.githubusercontent.com/livebench/LiveBench/"
    "1d1006a0d10ece52c2e706f8a208a659b5bbb96f/"
    "livebench/process_results/reasoning/zebra_puzzle/utils.py"
)
EXPECTED_SHA256 = "7cdf1e0ad0a8a24392c4835dd5c27f0b511958226bc20992b4050b875b99ae3c"


def load_pinned_function():
    source_bytes = urllib.request.urlopen(SOURCE_URL, timeout=30).read()
    actual = hashlib.sha256(source_bytes).hexdigest()
    if actual != EXPECTED_SHA256:
        raise RuntimeError(f"source hash mismatch: {actual}")
    tree = ast.parse(source_bytes.decode("utf-8"), filename="zebra_puzzle_utils.py")
    node = next(
        n for n in tree.body
        if isinstance(n, ast.FunctionDef)
        and n.name == "zebra_puzzle_process_results"
    )
    module = ast.Module(
        body=[ast.Import(names=[ast.alias(name="re", asname=None)]), node],
        type_ignores=[],
    )
    ast.fix_missing_locations(module)
    namespace = {"re": re}
    exec(compile(module, "zebra_puzzle_utils.py", "exec"), namespace)
    original = namespace[node.name]
    # Counterfactual: keep only equality, preserving parsing and aggregation.
    strict = copy.deepcopy(node)
    condition, = [n for n in ast.walk(strict) if isinstance(n, ast.If) and n.lineno == 115]
    alternatives = condition.test.values[1]
    assert isinstance(alternatives.op, ast.Or)
    equal, contains = alternatives.values
    assert isinstance(equal.ops[0], ast.Eq) and isinstance(contains.ops[0], ast.In)
    condition.test.values[1] = equal
    exec(compile(ast.Module(body=[strict], type_ignores=[]), "strict-control", "exec"), namespace)
    return original, namespace[node.name], actual


def main():
    scorer, strict, source_hash = load_pinned_function()
    four = "1, alpha, beta, gamma"
    cases = [
        ("exact", four, four, 4, 4),
        ("wrong first digit", four, "10, alpha, beta, gamma", 4, 3),
        ("single", "2", "20", 1, 0),
        ("bonus", "alpha, 1", "alpha, 10", 2, 1),
        ("unrelated digit", "alpha, 1", "alpha, 20", 1, 1),
    ]
    results = []
    for name, truth, answer, matches, exact in cases:
        tagged = f"<solution>{answer}</solution>"
        total = len(truth.split(","))
        observed = scorer(truth, tagged)
        control = strict(truth, tagged)
        for score, count in [(observed, matches), (control, exact)]:
            assert score == 0.5 * (count / total) + 0.5 * (count == total)
        results.append({
            "case": name, "synthetic_truth": truth, "answer": answer, "total": total,
            "upstream_matches": matches, "strict_matches": exact,
            "observed_upstream_score": observed, "strict_control_score": control,
            "upstream_bonus": 0.5 * (matches == total), "strict_bonus": 0.5 * (exact == total),
        })
    print(json.dumps({
        "source_url": SOURCE_URL,
        "source_sha256": source_hash,
        "function": "zebra_puzzle_process_results",
        "results": results,
        "finding": "Wrong numeric prefixes are accepted because gt_word in llm_word has no token boundary.",
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
