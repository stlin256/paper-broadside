#!/usr/bin/env python3
"""Reproduce a narrow MBPP train/test overlap audit using public, pinned data.

Original audit code: MITNC-1.0 on acceptance; measured output: CC BY 4.0.
Third-party MBPP files retain their own license and are NOT bundled here.
Only six inspected records are executed. No model, credentials or packages needed.
Usage: python3 verify_overlap.py --source-dir PATH --output results.json
Omit --source-dir to download the sources into a temporary directory.
"""
import argparse
import ast
import collections
import hashlib
import json
import platform
from pathlib import Path
import tempfile
import urllib.request
import warnings

DATA_REPO = "https://raw.githubusercontent.com/google-research/google-research"
SOURCES = {
    "initial": (
        "2251e8c67a7fe7d6348714967ee101080b28e956", "mbpp.jsonl",
        "mbpp-initial.jsonl", "0b7004a79cd62d9ec7ecdd5a6e5f0ef1210ff00b286df3c5d5b57bf38c58e19a"),
    "updated": (
        "f82046ba5aabbbb427dbfd38a254d26bff08b533", "mbpp.jsonl",
        "mbpp.jsonl", "ccf64ceae9c5403bf50a044cb6d505bfd2a2963ee58338ba268fd65beab92a9f"),
    "sanitized": (
        "f82046ba5aabbbb427dbfd38a254d26bff08b533", "sanitized-mbpp.json",
        "sanitized-mbpp.json", "ca95deaa9a01ef0a6f439f88bcf0dd3db3563d22f22aad6cae04ebb9a8d8c8e9"),
}


def get_source(name, directory):
    commit, filename, local_name, expected = SOURCES[name]
    url = f"{DATA_REPO}/{commit}/mbpp/{filename}"
    path = directory / local_name
    if path.exists():
        raw = path.read_bytes()
    else:
        with urllib.request.urlopen(url, timeout=30) as response:
            raw = response.read()
        path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    if digest != expected:
        raise ValueError(f"Source hash mismatch: {name}, {digest}")
    text = raw.decode("utf-8")
    rows = json.loads(text) if filename.endswith(".json") else [json.loads(s) for s in text.splitlines()]
    return rows, {"url": url, "sha256": digest, "records": len(rows)}


def structure(code):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        return ast.dump(ast.parse(code), include_attributes=False)


def cross_pairs(rows, key):
    train = collections.defaultdict(list)
    for row in rows:
        if 601 <= row["task_id"] <= 974:
            train[key(row)].append(row["task_id"])
    return sorted([[x["task_id"], other]
                   for x in rows if 11 <= x["task_id"] <= 510
                   for other in train.get(key(x), [])])


def guarded_run(source_row, target_row, alias=None):
    # Fail closed: only these manually read functions/tests may be executed.
    if (source_row["task_id"], target_row["task_id"]) not in {(704, 248), (602, 217), (872, 216)}:
        raise ValueError("Unreviewed record pair")
    code_tree = ast.parse(source_row["code"])
    forbidden = (ast.Import, ast.ImportFrom, ast.With, ast.AsyncWith, ast.ClassDef)
    if any(isinstance(n, forbidden) for n in ast.walk(code_tree)):
        raise ValueError("Unexpected executable structure")
    if not all(isinstance(n, ast.FunctionDef) for n in code_tree.body):
        raise ValueError("Expected only function definitions")
    allowed = {"all": all, "map": map, "enumerate": enumerate}
    ns = {"__builtins__": allowed}
    exec(compile(code_tree, "<inspected-MBPP-reference>", "exec"), ns)
    if alias:
        ns[alias[0]] = ns[alias[1]]
    observations = []
    for test in target_row["test_list"]:
        assertion = ast.parse(test).body[0]
        if not isinstance(assertion, ast.Assert):
            raise ValueError("Expected an assertion")
        comparison = assertion.test
        if not (isinstance(comparison, ast.Compare) and len(comparison.ops) == 1
                and isinstance(comparison.ops[0], ast.Eq)):
            raise ValueError("Expected a single equality test")
        value = eval(compile(ast.Expression(comparison.left), "<input>", "eval"), ns)
        expected = ast.literal_eval(comparison.comparators[0])
        try:
            exec(test, ns)
            passed = True
        except AssertionError:
            passed = False
        observations.append({"input_expression": ast.unparse(comparison.left),
                             "actual": value, "expected": expected, "passed": passed})
    return {"train_id": source_row["task_id"], "test_id": target_row["task_id"],
            "function_alias_only": list(alias) if alias else None,
            "passed": sum(x["passed"] for x in observations),
            "total": len(observations), "tests": observations}


def inspect_full(rows):
    d = {x["task_id"]: x for x in rows}
    assert len(d) == len(rows) == 974
    counts = {"prompt": sum(1 <= n <= 10 for n in d),
              "test": sum(11 <= n <= 510 for n in d),
              "validation": sum(511 <= n <= 600 for n in d),
              "train": sum(601 <= n <= 974 for n in d)}
    assert counts == {"prompt": 10, "test": 500, "validation": 90, "train": 374}
    exact_text = cross_pairs(rows, lambda x: x["text"])
    stripped_code = cross_pairs(rows, lambda x: x["code"].rstrip())
    same_ast = cross_pairs(rows, lambda x: structure(x["code"]))
    assert exact_text == [[216, 872], [217, 602], [248, 704]]
    assert stripped_code == same_ast == [[248, 704]]
    shared = set(structure(s) for s in d[248]["test_list"]) & set(structure(s) for s in d[704]["test_list"])
    primary = guarded_run(d[704], d[248])
    alias_positive = guarded_run(d[872], d[216], ("check_subset_list", "check_subset"))
    alias_negative = guarded_run(d[602], d[217], ("first_Repeated_Char", "first_repeated_char"))
    # Negative control: same input but subtract the final term. This does not pass.
    wrong_code = "def harmonic_sum(n):\n    return sum(1 / k for k in range(1, n))\n"
    control_ns = {"__builtins__": {"sum": sum, "range": range}}
    exec(wrong_code, control_ns)
    wrong_passed = []
    for s in d[248]["test_list"]:
        try:
            exec(s, control_ns)
            wrong_passed.append(True)
        except AssertionError:
            wrong_passed.append(False)
    assert primary["passed"] == 3 and alias_positive["passed"] == 3 and alias_negative["passed"] == 2
    assert wrong_passed == [False, False, False]
    return {"split_counts": counts,
            "exact_text_pairs_test_train": exact_text,
            "rstrip_code_pairs_test_train": stripped_code,
            "ast_identical_pairs_test_train": same_ast,
            "primary": {"raw_code_equal": d[248]["code"] == d[704]["code"],
                        "rstrip_code_equal": d[248]["code"].rstrip() == d[704]["code"].rstrip(),
                        "ast_equal": structure(d[248]["code"]) == structure(d[704]["code"]),
                        "code_length_test": len(d[248]["code"]),
                        "code_length_train": len(d[704]["code"]),
                        "shared_assertions_after_AST_normalization": len(shared),
                        "execution": primary},
            "additional_positive_with_renaming": alias_positive,
            "negative_same_text_but_different_sentinel": alias_negative,
            "negative_wrong_harmonic_sum_passed": wrong_passed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="mbpp-overlap-") as tmp:
        directory = args.source_dir if args.source_dir else Path(tmp)
        if not directory.is_dir():
            raise ValueError("source-dir must already exist")
        initial, initial_meta = get_source("initial", directory)
        updated, updated_meta = get_source("updated", directory)
        sanitized, sanitized_meta = get_source("sanitized", directory)
        sanitized_ids = {x["task_id"] for x in sanitized}
        presence = {str(n): n in sanitized_ids for n in (216, 217, 248, 602, 704, 872)}
        result = {"python": platform.python_version(),
                  "scope": "Public data audit and reference-program transfer; no model inference or retraining.",
                  "sources": {"initial": initial_meta, "updated": updated_meta, "sanitized": sanitized_meta},
                  "initial": inspect_full(initial), "updated": inspect_full(updated),
                  "sanitized_presence": presence,
                  "sanitized_exact_text_pairs_test_train": cross_pairs(sanitized, lambda x: x["prompt"])}
        assert presence == {"216": False, "217": False, "248": True, "602": True, "704": False, "872": False}
        encoded = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.write_text(encoded, encoding="utf-8")
        print(encoded, end="")


if __name__ == "__main__":
    main()
