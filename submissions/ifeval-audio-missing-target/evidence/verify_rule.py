#!/usr/bin/env python3
"""Load selected upstream rule functions by AST and exercise every relevant branch.
Only Python's standard library is used. The upstream source stays outside this directory.
"""
from __future__ import annotations

import argparse
import ast
import contextlib
import hashlib
import io
from pathlib import Path

EXPECTED_SHA256 = "4757e39c0c4cffb75d25664e68f510fd05a3f37f5558451224b9c80c48e14d29"
REQUIRED_FUNCTIONS = {"format_test", "includes_word", "is_word_uppercase", "is_word_lowercase"}


def load_upstream(path: Path) -> dict[str, object]:
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    print(f"upstream_file={path.name}")
    print(f"sha256={digest}")
    if digest != EXPECTED_SHA256:
        raise SystemExit("SHA256_MISMATCH")
    tree = ast.parse(raw.decode("utf-8"), filename=str(path))
    functions = {
        node.name: node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    missing = REQUIRED_FUNCTIONS - functions.keys()
    if missing:
        raise SystemExit("MISSING_FUNCTIONS=" + ",".join(sorted(missing)))
    # The selected functions use only re and each other. Compile the actual AST nodes
    # from the fixed file instead of reimplementing or copying upstream source.
    imports = [
        node
        for node in tree.body
        if isinstance(node, ast.Import)
        and any(alias.name == "re" for alias in node.names)
    ]
    selected = imports + [functions[name] for name in sorted(REQUIRED_FUNCTIONS)]
    module = ast.Module(body=selected, type_ignores=[])
    ast.fix_missing_locations(module)
    namespace: dict[str, object] = {}
    exec(compile(module, filename="<fixed-upstream-ast>", mode="exec"), namespace, namespace)
    print("loaded_functions=" + ",".join(sorted(REQUIRED_FUNCTIONS)))
    return namespace


def conventions(text, target, predicate):
    import re
    words = re.findall(r"\b" + re.escape(target) + r"\b", text, re.IGNORECASE)
    present = bool(words)
    return present, any(map(predicate, words)), present and all(map(predicate, words))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, type=Path)
    args = parser.parse_args()
    ns = load_upstream(args.upstream)
    format_test = ns["format_test"]
    upper = ns["is_word_uppercase"]
    lower = ns["is_word_lowercase"]

    for rule, helper, predicate in (("5", upper, str.isupper), ("6", lower, str.islower)):
        for text in ("banana", "APPLE", "apple", "APPLE apple"):
            present, required_any, required_all = conventions(text, "apple", predicate)
            assert bool(format_test(text, "1", "apple")) == present
            observed = bool(format_test(text, rule, "apple"))
            assert observed == bool(helper(text, "apple")) == (not present or required_any)
            print(f"rule={rule} text={text!r} rule1_present={present} observed={observed} "
                  f"required_any={required_any} required_all={required_all}")
    assert format_test("anything", "", "")
    print("empty_rule_skip=True")

    # Exercise the explicit unknown-rule branch without retaining its diagnostic text.
    diagnostic = io.StringIO()
    with contextlib.redirect_stdout(diagnostic):
        unknown = bool(format_test("anything", "99", "x"))
    print(f"unknown_rule: observed={unknown} expected=False [{('OK' if not unknown else 'MISMATCH')}]")
    assert not unknown
    print("witness=ABSENCE_ACCEPTED_OR_ANY_MATCH; correctness depends on task wording")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
