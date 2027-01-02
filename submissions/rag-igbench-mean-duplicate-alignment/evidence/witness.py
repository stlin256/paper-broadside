#!/usr/bin/env python3
"""AST witness for the fixed RAG-IGBench aggregation function.

The source is fetched by URL at run time. No upstream source text is embedded here.
Only Python's standard library is used.
"""
from __future__ import annotations

import ast
import contextlib
import hashlib
import io
import json
import re
import tempfile
import urllib.request
from pathlib import Path

SOURCE_URL = (
    "https://raw.githubusercontent.com/USTC-StarTeam/RAG-IGBench/"
    "10b39ee502de515b437d52c05b06fd3dd0078aa9/score/scores.py"
)
SOURCE_SHA256 = "efc67095663eeb37939ffab24b5d80043d1011c14c050fc05d1f6e74de0e1dd5"


def load_real_main():
    source = urllib.request.urlopen(SOURCE_URL, timeout=30).read()
    digest = hashlib.sha256(source).hexdigest()
    if digest != SOURCE_SHA256:
        raise RuntimeError(f"source hash mismatch: {digest}")
    tree = ast.parse(source.decode("utf-8"), filename="score/scores.py")
    main_node = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    module = ast.Module(body=[main_node], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"json": json}
    exec(compile(module, "score/scores.py", "exec"), namespace)
    print("source_sha256", digest)
    print("ast_function", main_node.name)
    return namespace["main"]


def run_case(main, name, row):
    with tempfile.TemporaryDirectory() as td:
        input_path = Path(td) / "scores.jsonl"
        input_path.write_text(json.dumps(row) + "\n", encoding="utf-8")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            main(type("Args", (), {"input_file": str(input_path)})())
    text = output.getvalue().strip()
    match = re.search(r"integrated_score:\s*([-+0-9.eE]+)", text)
    if not match:
        raise AssertionError(f"no integrated score in output for {name}: {text}")
    observed = float(match.group(1))
    expected = sum(row[k] for k in (
        "rouge1_score", "edit_distance", "kendall_score",
        "alignment_score", "clip_score"
    )) / 5
    print(name, "observed", observed, "expected_arithmetic_mean", expected)
    print(name, "raw", text.replace("\n", " | "))
    return observed, expected


def main():
    scorer = load_real_main()
    table3 = {
        "rouge1_score": 57.42,
        "edit_distance": 51.28,
        "kendall_score": 46.50,
        "alignment_score": 38.81,
        "clip_score": 36.04,
    }
    observed, expected = run_case(scorer, "table3_gpt4o", table3)
    if abs(observed - expected) < 1e-9:
        raise AssertionError("table row unexpectedly matches the duplicate-alignment implementation")
    if abs(expected - 46.01) > 1e-9:
        raise AssertionError(f"paper row arithmetic check changed: {expected}")
    swapped = dict(table3, rouge1_score=table3["alignment_score"],
                   alignment_score=table3["rouge1_score"])
    new_score, new_mean = run_case(scorer, "swapped_rouge_alignment", swapped)
    assert abs(new_mean - expected) < 1e-9
    for row, score, mean in ((table3, observed, expected), (swapped, new_score, new_mean)):
        bias = (row["alignment_score"] - row["rouge1_score"]) / 5
        assert abs(score - mean - bias) < 1e-9
        print(f"script_minus_mean {score - mean:+.3f}")
    assert observed < expected < new_score
    one_metric = {
        "rouge1_score": 1.0,
        "edit_distance": 0.0,
        "kendall_score": 0.0,
        "alignment_score": 0.0,
        "clip_score": 0.0,
    }
    observed, expected = run_case(scorer, "rouge_only_minimal", one_metric)
    if observed != 0.0 or expected != 0.2:
        raise AssertionError(f"minimal counterexample changed: {observed} vs {expected}")
    equal = {key: 1.0 for key in (
        "rouge1_score", "edit_distance", "kendall_score", "alignment_score", "clip_score"
    )}
    observed, expected = run_case(scorer, "equal_control", equal)
    if abs(observed - expected) > 1e-9:
        raise AssertionError(f"equal control failed: {observed} vs {expected}")
    print("verdict", "FAILS_ARITHMETIC_MEAN_WHEN_ROUGE_DIFFERS_FROM_ALIGNMENT")


if __name__ == "__main__":
    main()
