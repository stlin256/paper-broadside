#!/usr/bin/env python3
"""Reproduce the MGSM Unicode-digit scoring mismatch from a fixed upstream file.

Standard library only. The source is fetched by urllib by default, or read from
an optional local path. Only the two real upstream function definitions are
selected by AST and executed unchanged.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import sys
import urllib.request
from pathlib import Path

SOURCE_URL = (
    "https://raw.githubusercontent.com/openai/simple-evals/"
    "652c89d0ca9df547706735883097e9537d40dc47/mgsm_eval.py"
)
EXPECTED_SHA256 = "97297bb6d61d7353012eed610fa5830fe6028b7794afb7e8783d4a7a97ac30d3"
COMMIT = "652c89d0ca9df547706735883097e9537d40dc47"


def load_source() -> tuple[bytes, str]:
    if len(sys.argv) > 2:
        raise SystemExit("usage: witness.py [optional-local-source-path]")
    if len(sys.argv) == 2:
        return Path(sys.argv[1]).read_bytes(), "local"
    request = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "paper-broadside-witness"})
    with urllib.request.urlopen(request, timeout=30) as response:
        if response.status != 200:
            raise RuntimeError(f"source HTTP status {response.status}")
        return response.read(), "remote"


def execute_upstream_functions(source: bytes) -> tuple[dict[str, object], dict[str, str]]:
    tree = ast.parse(source.decode("utf-8"), filename="mgsm_eval.py")
    definitions = {
        node.name: node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    required = ("parse_answer", "score_mgsm")
    if any(name not in definitions for name in required):
        raise RuntimeError("required upstream function not found")
    selected = ast.Module(
        body=[ast.Import(names=[ast.alias(name="re", asname=None)])]
        + [definitions[name] for name in required],
        type_ignores=[],
    )
    ast.fix_missing_locations(selected)
    namespace: dict[str, object] = {}
    exec(compile(selected, "<upstream mgsm_eval.py>", "exec"), namespace)
    locations = {
        name: f"{definitions[name].lineno}-{definitions[name].end_lineno}"
        for name in required
    }
    return namespace, locations


def main() -> None:
    source, source_kind = load_source()
    digest = hashlib.sha256(source).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(
            f"source SHA-256 mismatch: expected {EXPECTED_SHA256}, got {digest}"
        )
    namespace, locations = execute_upstream_functions(source)
    parse_answer = namespace["parse_answer"]
    score_mgsm = namespace["score_mgsm"]
    if not callable(parse_answer) or not callable(score_mgsm):
        raise RuntimeError("upstream functions were not callable")

    cases = []
    for label, response, target in (
        ("ASCII control", "উত্তর: 42", "42"),
        ("Bengali decimal digits", "উত্তর: ৪২", "42"),
    ):
        matches = re.findall(r"\d+", response)
        assert len(matches) == 1 and int(matches[0]) == int(target)
        extracted = parse_answer(response, "উত্তর")
        scored = score_mgsm(target, extracted)
        cases.append(
            {
                "label": label,
                "response": response,
                "integer_count": len(matches),
                "target": target,
                "extracted": extracted,
                "score": scored,
            }
        )

    expected = {
        "ASCII control": {"extracted": "42", "score": True},
        "Bengali decimal digits": {"extracted": "৪২", "score": False},
    }
    for case in cases:
        want = expected[case["label"]]
        if case["extracted"] != want["extracted"] or case["score"] != want["score"]:
            raise AssertionError(f"unexpected result for {case['label']}")

    print(
        json.dumps(
            {
                "source": source_kind,
                "commit": COMMIT,
                "sha256": digest,
                "functions": locations,
                "cases": cases,
                "conclusion": "With one integer per response, Bengali digits are extracted but rejected against the ASCII target.",
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
