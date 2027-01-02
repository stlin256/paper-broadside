#!/usr/bin/env python3
"""Stdlib-only witness for CodeScope's program-synthesis scorer.

The script reads the fixed upstream file supplied with --upstream, checks its
SHA-256, extracts the real count_passed_problems function with ast, and runs
that function against small JSONL fixtures.  No third-party package is
imported and no bytecode is written.
"""

import argparse
import ast
import contextlib
import hashlib
import io
import json
import os
import tempfile
from pathlib import Path


EXPECTED_SHA256 = (
    "10b38ad308d651cad2d0014f99b8a29b8bee6474c95dc0e1932f96a3374c9e1d"
)
SUPPORTED = [
    "C++",
    "Java",
    "Python",
    "C",
    "C#",
    "Ruby",
    "Go",
    "JavaScript",
    "Kotlin",
    "PHP",
    "Rust",
    "Perl",
    "D",
    "Delphi",
]


def load_upstream_function(path):
    raw = Path(path).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(
            "SHA-256 mismatch: expected " + EXPECTED_SHA256 + ", got " + digest
        )
    tree = ast.parse(raw.decode("utf-8"), filename="<upstream>")
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "count_passed_problems"
    )
    module = ast.Module(body=[function], type_ignores=[])
    namespace = {"os": os, "json": json}
    exec(compile(module, "<upstream-count-passed-problems>", "exec"), namespace)
    return namespace["count_passed_problems"], digest


def write_jsonl(path, rows):
    with Path(path).open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def invoke(function, rows, optional=None):
    optional = optional or {}
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        result_path = root / "results.jsonl"
        write_jsonl(result_path, rows)
        paths = []
        for name in ("perl", "d", "delphi"):
            path = optional.get(name)
            if path is None:
                paths.append("")
                continue
            path = root / (name + ".json")
            path.write_text(json.dumps({"accepted": optional[name]}), encoding="utf-8")
            paths.append(str(path))
        output = io.StringIO()
        result = {"exception_type": None, "exception_key": None, "stdout": ""}
        try:
            with contextlib.redirect_stdout(output):
                function(SUPPORTED, str(result_path), *paths)
        except Exception as exc:  # the exception class is the observable result
            result["exception_type"] = type(exc).__name__
            if isinstance(exc, KeyError) and exc.args:
                result["exception_key"] = exc.args[0]
        result["stdout"] = output.getvalue().strip()
        return result


def passed(src_uid, lang, difficulty=800):
    return {
        "src_uid": src_uid,
        "lang_cluster": lang,
        "difficulty": difficulty,
        "testcases": [{"exec_outcome": "PASSED"}],
    }


def failed(src_uid, lang, difficulty=800):
    return {
        "src_uid": src_uid,
        "lang_cluster": lang,
        "difficulty": difficulty,
        "testcases": [{"exec_outcome": "WRONG_ANSWER"}],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    function, digest = load_upstream_function(args.upstream)
    cases = {}

    # The smallest live failure: official spelling is C++, while the scorer's
    # dictionary was built with c++.
    cases["uppercase_pass"] = invoke(function, [passed("p0", "C++")])
    cases["lowercase_control"] = invoke(function, [passed("p0", "c++")])

    # A failed candidate takes the non-counting branch and therefore avoids the
    # bad lookup.  This is a control for the exact trigger condition.
    cases["uppercase_failed_control"] = invoke(function, [failed("p0", "C++")])

    # Duplicate IDs and all four difficulty boundaries exercise the append,
    # duplicate, Easy, Hard, and ignored branches.
    cases["dedupe_and_boundaries"] = invoke(
        function,
        [
            passed("easy", "python", 1500),
            passed("hard-low", "python", 1501),
            passed("hard-high", "python", 2700),
            passed("ignored", "python", 2701),
            passed("easy", "python", 1500),
        ],
    )

    # Exercise all three optional accepted-file branches, including duplicate
    # handling and int conversion of their difficulty fields.
    cases["optional_accepted_files"] = invoke(
        function,
        [],
        {
            "perl": {
                "a": {"src_uid": "perl-a", "difficulty": "1500"},
                "b": {"src_uid": "perl-a", "difficulty": "1500"},
            },
            "d": {"a": {"src_uid": "d-a", "difficulty": "1501"}},
            "delphi": {"a": {"src_uid": "delphi-a", "difficulty": "2701"}},
        },
    )
    cases["empty_results"] = invoke(function, [])
    for lang, key in (("C++", "uppercase_empty_tests"), ("c++", "lowercase_empty_tests")):
        row = dict(passed("p0", lang), testcases=[])
        cases[key] = invoke(function, [row])
    assert cases["uppercase_empty_tests"] == cases["uppercase_pass"]
    assert cases["lowercase_empty_tests"] == cases["lowercase_control"]
    assert cases["uppercase_failed_control"] == cases["empty_results"]
    assert "c++  Easy: 0" in cases["empty_results"]["stdout"]
    assert "c++  Easy: 1" in cases["lowercase_control"]["stdout"]

    # Every official language label has the same case-sensitive trigger.
    cases["all_uppercase_labels"] = {}
    for language in SUPPORTED:
        result = invoke(function, [passed("p0", language)])
        assert (result["exception_type"], result["exception_key"]) == ("KeyError", language)
        cases["all_uppercase_labels"][language] = {
            "exception_type": result["exception_type"],
            "exception_key": result["exception_key"],
        }

    # Relevant error exits in the same function.
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        missing = root / "missing.jsonl"
        try:
            function(SUPPORTED, str(missing), "", "", "")
        except Exception as exc:
            cases["missing_results_file"] = {"exception_type": type(exc).__name__}
        malformed = root / "malformed.jsonl"
        malformed.write_text("{", encoding="utf-8")
        try:
            function(SUPPORTED, str(malformed), "", "", "")
        except Exception as exc:
            cases["malformed_json"] = {"exception_type": type(exc).__name__}

    result = {"upstream_sha256": digest, "cases": cases}
    output = Path(args.output) if args.output else Path(__file__).with_name("witness-results.json")
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
