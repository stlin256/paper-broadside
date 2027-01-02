#!/usr/bin/env python3
"""Run the fixed Natural Questions span comparator without third-party packages.

The script reads the upstream file supplied by --upstream, verifies its SHA-256,
then executes the upstream Span and nonnull_span_equal definitions extracted by
AST.  It never copies upstream source into this directory.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path

EXPECTED_SHA256 = "83f1783159ef450b5d19d6e8e6935ccb1f974a0b7767b87273e8f843a44ba55e"


def load_upstream_definitions(path: Path):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(
            "SHA-256 mismatch: expected {} got {}".format(EXPECTED_SHA256, digest)
        )
    tree = ast.parse(raw.decode("utf-8"), filename=str(path))
    wanted = []
    found = set()
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "Span":
            wanted.append(node)
            found.add(node.name)
        elif isinstance(node, ast.FunctionDef) and node.name == "nonnull_span_equal":
            wanted.append(node)
            found.add(node.name)
    if found != {"Span", "nonnull_span_equal"}:
        raise SystemExit("required upstream definitions were not found")
    namespace = {}
    module = ast.Module(body=wanted, type_ignores=[])
    exec(compile(module, filename=str(path), mode="exec"), namespace, namespace)
    return namespace["Span"], namespace["nonnull_span_equal"], digest, {
        "Span": next(n.lineno for n in wanted if isinstance(n, ast.ClassDef)),
        "nonnull_span_equal": next(
            n.lineno for n in wanted if isinstance(n, ast.FunctionDef)
        ),
    }


def spec_byte_precedence(span_a, span_b):
    """Independent reading of the documented byte-first rule."""
    have_bytes = all(
        x >= 0
        for x in (
            span_a.start_byte,
            span_a.end_byte,
            span_b.start_byte,
            span_b.end_byte,
        )
    )
    if have_bytes:
        return (span_a.start_byte, span_a.end_byte) == (
            span_b.start_byte,
            span_b.end_byte,
        )
    have_tokens = all(
        x >= 0
        for x in (
            span_a.start_token_idx,
            span_a.end_token_idx,
            span_b.start_token_idx,
            span_b.end_token_idx,
        )
    )
    return have_tokens and (
        (span_a.start_token_idx, span_a.end_token_idx)
        == (span_b.start_token_idx, span_b.end_token_idx)
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--upstream",
        required=True,
        help="Path to the fixed upstream eval_utils.py (<UPSTREAM_ROOT>/eval_utils.py)",
    )
    args = parser.parse_args()
    Span, upstream_equal, digest, lines = load_upstream_definitions(Path(args.upstream))

    cases = []
    def add(name, gold, pred):
        observed = bool(upstream_equal(gold, pred))
        expected = bool(spec_byte_precedence(gold, pred))
        cases.append({"case": name, "upstream": observed, "byte_first_expected": expected})

    add(
        "normal_byte_match",
        Span(10, 20, 1, 2),
        Span(10, 20, 1, 2),
    )
    add(
        "token_only_match",
        Span(-1, -1, 1, 2),
        Span(-1, -1, 1, 2),
    )
    add(
        "conflicting_bytes_same_tokens",
        Span(10, 20, 1, 2),
        Span(11, 21, 1, 2),
    )
    add(
        "matching_bytes_conflicting_tokens",
        Span(10, 20, 1, 2),
        Span(10, 20, 3, 4),
    )
    add(
        "mixed_representation_same_tokens",
        Span(10, 20, 1, 2),
        Span(-1, -1, 1, 2),
    )
    add(
        "mixed_representation_no_shared_offsets",
        Span(10, 20, -1, -1),
        Span(-1, -1, 1, 2),
    )
    add(
        "conflicting_bytes_and_tokens",
        Span(10, 20, 1, 2),
        Span(11, 21, 3, 4),
    )

    null_guard = {}
    try:
        upstream_equal(Span(-1, -1, -1, -1), Span(-1, -1, -1, -1))
    except AssertionError:
        null_guard = {"upstream": "AssertionError", "expected": "AssertionError"}
    else:
        null_guard = {"upstream": "returned", "expected": "AssertionError"}
    cases.append({"case": "null_span_guard", **null_guard})

    contradiction = next(x for x in cases if x["case"] == "conflicting_bytes_same_tokens")
    if contradiction["upstream"] == contradiction["byte_first_expected"]:
        raise SystemExit("the expected upstream contradiction was not reproduced")

    report = {
        "upstream_sha256": digest,
        "executed_definitions": lines,
        "cases": cases,
        "case_counts": {
            "non_null_inputs": sum(item["case"] != "null_span_guard" for item in cases),
            "null_span_guards": sum(item["case"] == "null_span_guard" for item in cases),
        },
        "finding": {
            "upstream_returns": contradiction["upstream"],
            "documented_byte_first_rule": contradiction["byte_first_expected"],
            "interpretation": "When both spans provide byte offsets, unequal bytes must not be rescued by equal token offsets.",
        },
    }
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
