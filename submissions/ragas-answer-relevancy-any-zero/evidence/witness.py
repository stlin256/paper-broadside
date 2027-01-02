#!/usr/bin/env python3
"""AST witness for RAGAS ResponseRelevancy scoring regression.
Only Python standard library is used. Sources are fetched by fixed commit and
verified before the target method is extracted and executed.
"""
import ast
import hashlib
import json
import urllib.request
import typing as t
from types import SimpleNamespace

OLD_SHA = "8b943a778cea56fdd1df7d3e44dff207a21e68bf"
FIX_SHA = "4026f4fa4094674433b182e57a7c112ab617e7db"
PATH = "src/ragas/metrics/_answer_relevance.py"
EXPECTED = {
    OLD_SHA: "3ddf553c76e59b23577b51751cb330c08c1d29ce2294b26801b1cc202eee4c7d",
    FIX_SHA: "f7d515ec78522ab48d5aa3212e875e15e1fb3163bae7c0f31637262fd3ef3c25",
}

class _NumpyStub:
    nan = float("nan")
    @staticmethod
    def any(values):
        return any(values)
    @staticmethod
    def all(values):
        return all(values)

class _LoggerStub:
    def warning(self, message):
        pass

class _Vector:
    def __init__(self, values):
        self.values = list(values)
    def mean(self):
        return sum(self.values) / len(self.values)


def fetch_and_extract(commit):
    url = f"https://raw.githubusercontent.com/explodinggradients/ragas/{commit}/{PATH}"
    request = urllib.request.Request(url, headers={"User-Agent": "paper-broadside-witness/1.0"})
    source = urllib.request.urlopen(request, timeout=30).read()
    digest = hashlib.sha256(source).hexdigest()
    if digest != EXPECTED[commit]:
        raise RuntimeError(f"SHA-256 mismatch for {commit}: {digest}")
    tree = ast.parse(source.decode("utf-8"), filename=PATH)
    method = None
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "ResponseRelevancy":
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and child.name == "_calculate_score":
                    method = child
                    break
    if method is None:
        raise RuntimeError(f"target method not found in {commit}")
    # The target method is extracted from the verified upstream AST. Its
    # annotations are postponed strings in the upstream file, so no imports are needed.
    module = ast.Module(body=[method], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"np": _NumpyStub(), "logger": _LoggerStub(), "t": t, "ResponseRelevanceOutput": object}
    exec(compile(module, PATH, "exec"), namespace)
    return namespace["_calculate_score"], digest


def run(method):
    metric = SimpleNamespace(
        calculate_similarity=lambda question, generated: _Vector([0.8] * len(generated))
    )
    row = {"user_input": "q", "response": "同一条回答"}
    table = {}
    for first in (0, 1):
        for second in (0, 1):
            for third in (0, 1):
                flags = (first, second, third)
                generated = [
                    SimpleNamespace(question=f"q{index}", noncommittal=flag)
                    for index, flag in enumerate(flags, 1)
                ]
                table["".join(str(flag) for flag in flags)] = method(metric, generated, row)
    return table


def main():
    old_method, old_digest = fetch_and_extract(OLD_SHA)
    fix_method, fix_digest = fetch_and_extract(FIX_SHA)
    old_table = run(old_method)
    fixed_table = run(fix_method)
    for combination in ("000", "111"):
        assert abs(old_table[combination] - fixed_table[combination]) < 1e-12
    for combination in ("001", "010", "011", "100", "101", "110"):
        assert abs(old_table[combination] - 0.0) < 1e-12
        assert abs(fixed_table[combination] - 0.8) < 1e-12
    assert abs(old_table["000"] - 0.8) < 1e-12
    assert abs(old_table["111"] - 0.0) < 1e-12
    result = {
        "old_commit": OLD_SHA,
        "old_source_sha256": old_digest,
        "fixed_commit": FIX_SHA,
        "fixed_source_sha256": fix_digest,
        "similarities": [0.8, 0.8, 0.8],
        "combination_table": {
            combination: {
                "old": old_table[combination],
                "fixed": fixed_table[combination],
            }
            for combination in sorted(old_table)
        },
        "mixed_combinations": 6,
        "mixed_combinations_note": "6/8 are constructed combinations only and do not estimate real evaluation frequency.",
    }
    print(json.dumps(result, sort_keys=True, indent=2))

if __name__ == "__main__":
    main()
