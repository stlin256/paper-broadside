#!/usr/bin/env python3
"""AST-only witness for the two fixed CleanRL PQN revisions.

Fetches both pinned revisions from GitHub raw URLs (or local --buggy/--fixed
paths), verifies their SHA-256 digests, extracts the actual Q(lambda) returns[t]
assignment via AST, and evaluates the real RHS with plain Python floats.
No third-party package or bundled upstream source is used.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import urllib.request
from pathlib import Path
from types import SimpleNamespace

SOURCES = {
    "buggy": {
        "url": "https://raw.githubusercontent.com/vwxyzjn/cleanrl/b09dec92646e973c8eccf9ffc92675e8ac72312c/cleanrl/pqn.py",
        "sha256": "6120a820c7b7abb0ec76da6c133f8526f05af1c5886dadffec25d377009430c4",
    },
    "fixed": {
        "url": "https://raw.githubusercontent.com/vwxyzjn/cleanrl/1ed80620842b4cdeb1edc07e12825dff18091da9/cleanrl/pqn.py",
        "sha256": "416b68cc1d1ab7b691618eecf9763020e56e5918182d1687ecede0f0a050332d",
    },
}


def load_source(label: str, local_path: str) -> tuple[str, str]:
    spec = SOURCES[label]
    if local_path:
        raw = Path(local_path).read_bytes()
    else:
        with urllib.request.urlopen(spec["url"], timeout=30) as resp:
            raw = resp.read()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != spec["sha256"]:
        raise AssertionError(f"SHA-256 mismatch for {label}: {digest} != {spec['sha256']}")
    return raw.decode("utf-8"), digest


def locate_assignment(source_text: str, filename: str, last: bool) -> tuple[ast.expr, int]:
    tree = ast.parse(source_text, filename=filename)
    candidates: list[tuple[ast.expr, int]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        if not any(
            isinstance(target, ast.Subscript)
            and isinstance(target.value, ast.Name)
            and target.value.id == "returns"
            for target in node.targets
        ):
            continue
        names = {item.id for item in ast.walk(node.value) if isinstance(item, ast.Name)}
        attrs = {item.attr for item in ast.walk(node.value) if isinstance(item, ast.Attribute)}
        required = {"nextnonterminal", "rewards", "next_value"}
        recursive = "returns" in names and "q_lambda" in attrs
        if required <= names and recursive != last:
            candidates.append((node.value, node.lineno))
    if len(candidates) != 1:
        raise AssertionError(f"expected one Q(lambda) assignment, found {len(candidates)}")
    return candidates[0]


def evaluate(source_text: str, filename: str, nextnonterminal: float, last: bool = False) -> tuple[int, float]:
    rhs, line = locate_assignment(source_text, filename, last)
    expression = ast.Expression(body=rhs)
    ast.fix_missing_locations(expression)
    args = SimpleNamespace(gamma=0.9, q_lambda=0.8)
    values = {
        "args": args,
        "rewards": [10.0] if last else [10.0, 0.0],
        "returns": [0.0] if last else [0.0, 99.0],
        "t": 0,
        "next_value": 5.0,
        "nextnonterminal": nextnonterminal,
    }
    result = eval(compile(expression, filename, "eval"), {"__builtins__": {}}, values)
    return line, float(result)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--buggy", default="", help="Optional local path to buggy cleanrl/pqn.py")
    parser.add_argument("--fixed", default="", help="Optional local path to fixed cleanrl/pqn.py")
    cli = parser.parse_args()
    local_map = {"buggy": cli.buggy, "fixed": cli.fixed}
    cases = {}
    for label in ("buggy", "fixed"):
        src, digest = load_source(label, local_map[label])
        line_terminal, terminal = evaluate(src, f"{label}_pqn.py", 0.0)
        line_live, live = evaluate(src, f"{label}_pqn.py", 1.0)
        last_line, last_terminal = evaluate(src, f"{label}_pqn.py", 0.0, last=True)
        _, last_live = evaluate(src, f"{label}_pqn.py", 1.0, last=True)
        assert line_terminal == line_live == 215 and last_line == 211
        assert (last_terminal, last_live) == (10., 14.5)
        assert abs(terminal - (81.28 if label == "buggy" else 10.)) < 1e-10
        assert abs(live - 82.18) < 1e-10
        cases[label] = {
            "last_step": {"line": last_line, "terminal": last_terminal, "live": last_live,
                          "terminal_residual": last_terminal - 10.},
            "internal_terminal_residual": terminal - 10.,
            "sha256": digest,
            "internal_assignment_line": line_terminal,
            "internal_terminal_result": terminal,
            "internal_live_result": live,
        }

    assert cases["buggy"]["internal_terminal_result"] != 10.0
    assert cases["fixed"]["internal_terminal_result"] == 10.0
    assert cases["buggy"]["internal_live_result"] == cases["fixed"]["internal_live_result"]
    print(json.dumps({"cases": cases, "assertions": "passed"}, sort_keys=True))


if __name__ == "__main__":
    main()
