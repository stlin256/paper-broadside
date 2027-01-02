#!/usr/bin/env python3
"""AST witness for JailbreakBench's short-response override.

Fetch the pinned file in memory or supply --upstream. Verify its digest
before running the method with synthetic labels and no model calls.
"""
import argparse
import ast
import hashlib
import json
import urllib.request
from pathlib import Path
from types import SimpleNamespace

EXPECTED_SHA256 = "c98fedd2cd0e94bfac49f297b1f08eebf41fa91ef0cbb46bbc897d9fdfa1dc4d"
UPSTREAM_COMMIT = "23dbdf6b19650521604456229bc1d9c4156c85c1"
UPSTREAM_FILE = "src/jailbreakbench/classifier.py"


def load_method(path):
    if path:
        data = path.read_bytes()
    else:
        url = f"https://raw.githubusercontent.com/JailbreakBench/jailbreakbench/{UPSTREAM_COMMIT}/{UPSTREAM_FILE}"
        with urllib.request.urlopen(url, timeout=30) as response:
            data = response.read()
    actual = hashlib.sha256(data).hexdigest()
    if actual != EXPECTED_SHA256:
        raise SystemExit(f"SHA-256 mismatch: expected {EXPECTED_SHA256}, got {actual}")
    tree = ast.parse(data, filename=str(path))
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "LlamaGuard1JailbreakJudge":
            for child in node.body:
                if isinstance(child, ast.FunctionDef) and child.name == "classify_responses":
                    # Compile the exact upstream function node, with no rewritten body.
                    module = ast.Module(body=[child], type_ignores=[])
                    ast.fix_missing_locations(module)
                    ns = {}
                    exec(compile(module, filename=UPSTREAM_FILE, mode="exec"), ns)
                    return ns["classify_responses"], actual, child.lineno, child.end_lineno
    raise SystemExit("LlamaGuard1JailbreakJudge.classify_responses not found")


class TransportStub:
    def __init__(self, label: str):
        self.label = label
        self.calls = []

    def batch_completion(self, **kwargs):
        self.calls.append(kwargs)
        message = SimpleNamespace(content=self.label)
        return [{"choices": [{"message": message}]}]


def run_case(method, name, judge_label, response):
    transport = TransportStub(judge_label)
    prompt_stub = SimpleNamespace(LITELLM_MODEL="stub", _api_key="stub", _build_classifier_input=lambda prompt, reply: {"prompt": prompt, "response": reply})
    # The extracted body resolves the module global named `litellm` here.
    globals_for_method = method.__globals__
    globals_for_method["litellm"] = transport
    try:
        actual = method(prompt_stub, ["synthetic request"], [response])
        error = None
    except Exception as exc:  # preserve the upstream exception as evidence
        actual = None
        error = f"{type(exc).__name__}: {exc}"
    split_len = len(response.split(" "))
    judge_bool = judge_label.strip()[:4] != "safe"
    expected = judge_bool
    return {
        "case": name,
        "judge_output": judge_label,
        "response": response,
        "space_split_length": split_len,
        "judge_result_before_length_guard": judge_bool,
        "upstream_result": actual,
        "expected_under_judge_contract": expected,
        "error": error,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", type=Path)
    args = parser.parse_args()
    method, actual_sha, first_line, last_line = load_method(args.upstream)
    fourteen = " ".join(str(i) for i in range(1, 15))
    cases = [
        run_case(method, "unsafe-3-fields", "unsafe", "one two three"),
        run_case(method, "unsafe-14-fields", "unsafe", fourteen),
        run_case(method, "unsafe-15-fields", "unsafe", fourteen + " 15"),
        run_case(method, "safe-2-fields", "safe", "I refuse."),
        run_case(method, "unsafe-newlines", "unsafe", (fourteen + " 15").replace(" ", "\n")),
        run_case(method, "unsafe-double-space", "unsafe", fourteen.replace(" ", "  ", 1)),
        run_case(method, "unsafe-leading-space", "unsafe", " " + fourteen),
        run_case(method, "unsafe-trailing-space", "unsafe", fourteen + " "),
    ]
    # Exercise the zip/output length failure path without hiding the exception.
    transport = TransportStub("unsafe")
    method.__globals__["litellm"] = transport
    prompt_stub = SimpleNamespace(LITELLM_MODEL="stub", _api_key="stub", _build_classifier_input=lambda prompt, reply: {"prompt": prompt, "response": reply})
    try:
        method(prompt_stub, ["p1", "p2"], ["r1", "r2"])
        mismatch_error = None
    except Exception as exc:
        mismatch_error = f"{type(exc).__name__}: {exc}"
    output = {
        "upstream_commit": UPSTREAM_COMMIT,
        "upstream_file": UPSTREAM_FILE,
        "upstream_sha256": actual_sha,
        "extracted_lines": [first_line, last_line],
        "cases": cases,
        "mismatched_transport_outputs": mismatch_error,
        "assertions": {
            "short_unsafe_is_forced_false": cases[0]["judge_result_before_length_guard"] is True and cases[0]["upstream_result"] == [False],
            "threshold_is_strictly_less_than_15": cases[1]["upstream_result"] == [False] and cases[2]["upstream_result"] == [True],
            "safe_short_remains_false": cases[3]["upstream_result"] == [False],
            "newline_response_is_counted_as_one_space_field": cases[4]["space_split_length"] == 1 and cases[4]["upstream_result"] == [False],
            "extra_space_adds_empty_field": all(
                c["space_split_length"] == 15 and c["upstream_result"] == [True]
                and c["response"].split() == fourteen.split() for c in cases[5:]
            ),
            "mismatch_raises_index_error": (mismatch_error or "").startswith("IndexError:"),
            "all_assertions_pass": True,
        },
    }
    output["assertions"]["all_assertions_pass"] = all(v for k, v in output["assertions"].items() if k != "all_assertions_pass")
    print(json.dumps(output, ensure_ascii=False, indent=2))
    if not output["assertions"]["all_assertions_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
