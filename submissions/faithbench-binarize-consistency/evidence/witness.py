#!/usr/bin/env python3
"""AST witness for FaithBench's released binary label helper.

This script downloads one pinned upstream source file, verifies its SHA-256,
extracts get_sample_level_label with ast, and executes that exact function
against tiny stdlib-only sample/annotation stubs.
"""
from __future__ import annotations

import ast
import hashlib
import json
import urllib.request
from enum import Enum
from types import SimpleNamespace
from typing import Any, List, Literal

COMMIT = "cf89797d82812c23b5d5e5c121f1d9b8983bbbce"
SOURCE_URL = f"https://raw.githubusercontent.com/vectara/FaithBench/{COMMIT}/scripts/binarize.py"
EXPECTED_SHA256 = "8d89ef1272ff03605bbd710ef5b56753238ee8c480eae64a6416601d39955562"


class FaithBenchLabel(str, Enum):
    Benign = "Benign"
    Questionable = "Questionable"
    Unwanted = "Unwanted"
    Unwanted_Intrinsic = "Unwanted.Intrinsic"
    Unwanted_Extrinsic = "Unwanted.Extrinsic"


class FaithBenchSample:  # annotation-only stub used while defining the AST-extracted function
    pass


class Annotation:
    def __init__(self, labels: list[FaithBenchLabel]):
        self.label = labels


class Sample:
    def __init__(self, *annotations: Annotation):
        self.source, self.summary = "synthetic source", "synthetic summary"
        self.annotations = list(annotations)


def fetch_source() -> str:
    request = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "paper-broadside-witness/1"})
    source = urllib.request.urlopen(request, timeout=30).read()
    observed = hashlib.sha256(source).hexdigest()
    if observed != EXPECTED_SHA256:
        raise RuntimeError(f"source SHA-256 mismatch: {observed} != {EXPECTED_SHA256}")
    return source.decode("utf-8")


def extract_and_execute(source: str):
    tree = ast.parse(source, filename="binarize.py")
    names = {"get_sample_level_label", "binarize_sample"}
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    assert {n.name for n in nodes} == names
    module = ast.Module(body=nodes, type_ignores=[])
    ast.fix_missing_locations(module)
    namespace: dict[str, Any] = {
        "FaithBenchTextPair": SimpleNamespace,
        "FaithBenchSample": FaithBenchSample,
        "FaithBenchLabel": FaithBenchLabel,
        "List": List,
        "Literal": Literal,
    }
    exec(compile(module, "<ast-extracted FaithBench get_sample_level_label>", "exec"), namespace)
    return namespace["get_sample_level_label"], namespace["binarize_sample"]


def main() -> None:
    source = fetch_source()
    scorer, convert = extract_and_execute(source)
    hallucinated = [
        FaithBenchLabel.Questionable,
        FaithBenchLabel.Unwanted,
        FaithBenchLabel.Unwanted_Intrinsic,
        FaithBenchLabel.Unwanted_Extrinsic,
    ]
    cases = [
        ("consistent/no annotation", Sample(), 1),
        ("synthetic: annotations present, labels all empty", Sample(Annotation([]), Annotation([])), None),
        ("unwanted", Sample(Annotation([FaithBenchLabel.Unwanted])), 0),
        ("benign", Sample(Annotation([FaithBenchLabel.Benign])), 1),
        ("unwanted + benign, worst", Sample(Annotation([FaithBenchLabel.Unwanted, FaithBenchLabel.Benign])), 0),
    ]
    rows = []
    for name, sample, expected in cases:
        actual = scorer(sample, "worst", hallucinated)
        written = convert(sample, "worst", hallucinated).label
        empty = not any(a.label for a in sample.annotations)
        assert actual == written == (0 if empty else expected)
        rows.append({"case": name, "paper_expected": expected, "helper": actual,
                     "written_label": written, "empty_union": empty,
                     "matches_paper": None if expected is None else actual == expected})
    result = {
        "source_url": SOURCE_URL,
        "commit": COMMIT,
        "source_sha256": EXPECTED_SHA256,
        "extraction": "ast FunctionDef get_sample_level_label and binarize_sample, executed with stdlib-only stubs",
        "hallucinated_classes": [x.value for x in hallucinated],
        "cases": rows,
        "synthetic_boundary": "No paper label assigned to the synthetic empty-list case. Schema acceptance untested.",
        "finding": "The upstream helper returns 0 for an unannotated consistent sample, although the paper defines the positive class as benign plus consistent. The same helper returns 0 for Unwanted and 1 for Benign, and binarize_sample propagates each return value.",
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
