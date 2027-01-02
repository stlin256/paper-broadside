#!/usr/bin/env python3
"""AST witness for the fixed MMOCR WordMetric expression.

Standard-library only. It extracts and executes the exact upstream assignment
that compiles the default symbol-filter regular expression.
"""
import argparse
import ast
import hashlib
import json
import re
import sys
from pathlib import Path

EXPECTED_SHA256 = "83b1fb3a8efd1ba78f7ffee5833ad1121b51360c769a0647809fb2a24c0d1c65"


class Box:
    pass


def find_init_assignment(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "WordMetric":
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name == "__init__":
                    for statement in item.body:
                        if isinstance(statement, ast.Assign):
                            for target in statement.targets:
                                if (isinstance(target, ast.Attribute)
                                        and target.attr == "valid_symbol"):
                                    return item, statement
    raise RuntimeError("WordMetric.__init__ assignment not found")


def default_for_parameter(init_node, name):
    args = init_node.args.args
    defaults = init_node.args.defaults
    offset = len(args) - len(defaults)
    for index, arg in enumerate(args):
        if arg.arg == name:
            default_index = index - offset
            if default_index < 0:
                raise RuntimeError(f"parameter {name} has no default")
            return ast.literal_eval(defaults[default_index])
    raise RuntimeError(f"parameter {name} not found")


def execute_upstream_expression(statement, default_pattern):
    module = ast.Module(body=[statement], type_ignores=[])
    ast.fix_missing_locations(module)
    box = Box()
    namespace = {"re": re, "self": box, "valid_symbol": default_pattern}
    exec(compile(module, "<upstream-expression>", "exec"), namespace, namespace)
    return box.valid_symbol


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()
    upstream = Path(args.upstream)
    raw = upstream.read_bytes()
    actual_sha256 = hashlib.sha256(raw).hexdigest()
    if actual_sha256 != EXPECTED_SHA256:
        raise SystemExit(
            f"SHA-256 mismatch: expected {EXPECTED_SHA256}, got {actual_sha256}")
    tree = ast.parse(raw.decode("utf-8"), filename=str(upstream))
    init_node, assignment = find_init_assignment(tree)
    default_pattern = default_for_parameter(init_node, "valid_symbol")
    compiled = execute_upstream_expression(assignment, default_pattern)

    def normalize(value):
        return compiled.sub("", value.lower())

    cases = [
        {"name": "case_only", "prediction": "AbC", "truth": "abc"},
        {"name": "ordinary_symbol_removed", "prediction": "A_B", "truth": "AB"},
        {"name": "caret_symbol_should_be_removed", "prediction": "A^B", "truth": "AB"},
        {"name": "unicode_kept", "prediction": "北京", "truth": "北京"},
        {"name": "empty_boundary", "prediction": "", "truth": ""},
        {"name": "only_punctuation_boundary", "prediction": "_-", "truth": ""},
    ]
    observed = []
    for case in cases:
        pred_norm = normalize(case["prediction"])
        truth_norm = normalize(case["truth"])
        observed.append({
            **case,
            "prediction_normalized": pred_norm,
            "truth_normalized": truth_norm,
            "upstream_match": pred_norm == truth_norm,
        })
    try:
        compiled.sub("", b"abc")
    except Exception as exc:  # boundary/type branch of re.Pattern.sub
        bytes_exception = type(exc).__name__
    else:
        bytes_exception = None

    corrected = execute_upstream_expression(assignment, r"[^A-Za-z0-9\u4e00-\u9fa5]")
    comparison = []
    for value in ("^A", "A^", "A"):
        custom = corrected.sub("", value.lower())
        comparison.append({
            "prediction": value, "truth": "A", "default": normalize(value), "custom": custom,
            "default_match": normalize(value) == normalize("A"),
            "custom_match": custom == corrected.sub("", "a"),
        })
    assert [r["default_match"] for r in comparison] == [False, False, True]
    assert all(r["custom_match"] for r in comparison)
    caret_corrected_match = (
        corrected.sub("", "A^B".lower()) == corrected.sub("", "AB".lower()))
    result = {
        "upstream_sha256": actual_sha256,
        "ast_target": "WordMetric.__init__ self.valid_symbol assignment",
        "assignment_line": assignment.lineno,
        "default_pattern_length": len(default_pattern),
        "cases": observed,
        "valid_symbol_comparison": comparison,
        "bytes_exception": bytes_exception,
        "corrected_caret_case_matches": caret_corrected_match,
        "assertions": {
            "case_only_matches": observed[0]["upstream_match"],
            "ordinary_symbol_removed": observed[1]["upstream_match"],
            "caret_is_not_removed": not observed[2]["upstream_match"],
            "caret_should_match_after_correct_filter": caret_corrected_match,
            "unicode_kept": observed[3]["upstream_match"],
            "empty_boundary": observed[4]["upstream_match"],
            "punctuation_boundary": observed[5]["upstream_match"],
            "bytes_type_error": bytes_exception == "TypeError",
        },
    }
    if not all(result["assertions"].values()):
        raise SystemExit("witness assertion failed")
    out = Path(args.out) if args.out else upstream.parent / "witness-results.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
