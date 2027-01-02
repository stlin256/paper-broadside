#!/usr/bin/env python3
"""AST witness for the pinned DocVQA2026 evaluator.

The script intentionally loads the evaluator from a caller-supplied file.  It
does not copy or reimplement the upstream decision path.  Third-party imports
are replaced by tiny standard-library stubs so the witness stays dependency
free.
"""

import argparse
import ast
import datetime as _datetime
import hashlib
import json
import re
import string
import sys
import types


EXPECTED_SHA256 = "3081f538386e76a79de27af30de18cee36a48188a0832c3e858359a11d404ea1"


class _Levenshtein:
    @staticmethod
    def distance(left, right):
        previous = list(range(len(right) + 1))
        for i, a in enumerate(left, 1):
            current = [i]
            for j, b in enumerate(right, 1):
                current.append(min(
                    current[-1] + 1,
                    previous[j] + 1,
                    previous[j - 1] + (a != b),
                ))
            previous = current
        return previous[-1]


class _DateParser:
    @staticmethod
    def parse(value, fuzzy=False):
        if fuzzy:
            raise ValueError("fuzzy parsing is intentionally unavailable")
        formats = (
            "%Y-%m-%d",
            "%b %d %Y",
            "%B %d %Y",
            "%b %d, %Y",
            "%B %d, %Y",
        )
        for fmt in formats:
            try:
                return _datetime.datetime.strptime(value, fmt)
            except ValueError:
                pass
        raise ValueError("not a supported date")


def _load_upstream(path):
    raw = open(path, "rb").read()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(
            "SHA-256 mismatch: expected %s, got %s" % (EXPECTED_SHA256, digest)
        )
    tree = ast.parse(raw.decode("utf-8"), filename=path)
    wanted = {
        "get_anls",
        "is_string_correct",
        "parse_magnitude_unit",
        "evaluate_docvqa_prediction",
    }
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in wanted]
    if {node.name for node in nodes} != wanted:
        raise SystemExit("required upstream functions were not found")
    module = ast.Module(body=nodes, type_ignores=[])
    namespace = {
        "Levenshtein": _Levenshtein,
        "re": re,
        "string": string,
        "ast": ast,
        "parser": _DateParser,
    }
    exec(compile(module, path, "exec"), namespace)
    return namespace


def _normalise(value):
    translator = str.maketrans(string.punctuation, " " * len(string.punctuation))
    value = value.lower().translate(translator)
    value = re.sub(r"\b(a|an|the)\b", " ", value)
    return " ".join(value.split())


def _paper_relaxed_expected(prediction, ground_truth):
    pred = _normalise(prediction)
    gold = _normalise(ground_truth)
    if not pred and not gold:
        similarity = 1.0
    elif not pred or not gold:
        similarity = 0.0
    else:
        distance = _Levenshtein.distance(pred, gold)
        similarity = 1.0 - distance / max(len(pred), len(gold))
    return similarity > 0.9, similarity


def _case(name, raw_prediction, ground_truth, expected, reason, finding=False):
    return {
        "name": name,
        "raw_prediction": raw_prediction,
        "ground_truth": ground_truth,
        "expected": expected,
        "reason": reason,
        "finding": finding,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True)
    args = parser.parse_args()
    ns = _load_upstream(args.upstream)
    evaluate = ns["evaluate_docvqa_prediction"]

    relaxed_ok, relaxed_similarity = _paper_relaxed_expected(
        "2024 report", "2024 reports"
    )
    text_ok, similarity = _paper_relaxed_expected("experiments", "experiment")
    assert text_ok and similarity == 10 / 11
    calls = []
    original = ns["is_string_correct"]

    def trace(prediction, ground_truths, threshold):
        calls.append({"candidates": ground_truths, "threshold": threshold})
        return original(prediction, ground_truths, threshold)

    ns["is_string_correct"] = trace
    cases = [
        _case("text_alone", "FINAL ANSWER: experiments", "experiment", text_ok,
              "10/11 exceeds 0.9"),
        _case("mixed_candidates", "FINAL ANSWER: experiments", ["experiment", "2024"], text_ok,
              "same text candidate with an additional numeric alternative", finding=True),
        _case("strict_win_in_mixed_list", "FINAL ANSWER: 2024", ["experiment", "2024"], True,
              "a strict match returns before the numeric fallback guard"),
        _case("strict_numeric_match", "FINAL ANSWER: 50 kg", "50 kg", True,
              "numeric value and unit are identical"),
        _case("strict_numeric_unit_mismatch", "FINAL ANSWER: 50 g", "50 kg", False,
              "numeric value matches but unit does not"),
        _case("date_match", "FINAL ANSWER: 2024-01-01", "Jan 1 2024", True,
              "same calendar date after normalization"),
        _case("date_mismatch", "FINAL ANSWER: 2024-01-02", "Jan 1 2024", False,
              "different calendar dates"),
        _case("version_exact", "FINAL ANSWER: 1.2.3", "1.2.3", True,
              "identical version-like strings"),
        _case("version_mismatch", "FINAL ANSWER: 1.2.4", "1.2.3", False,
              "different version-like strings"),
        _case("relaxed_text_match", "FINAL ANSWER: Macadam & Gravel", "macadam gravel", True,
              "punctuation and case normalization leave identical text"),
        _case("leading_digit_text_false_negative", "FINAL ANSWER: 2024 report", "2024 reports",
              relaxed_ok, "paper ANLS similarity is %.12f, above 0.9" % relaxed_similarity,
              finding=True),
        _case("multiple_ground_truth_variants", "FINAL ANSWER: macadam gravel",
              "['macadam & gravel', 'macadam gravel']", True,
              "the best textual candidate is an exact match"),
        _case("malformed_ground_truth_literal", "FINAL ANSWER: answer", "['answer'", True,
              "literal parsing falls back to the raw ground-truth string"),
        _case("empty_answer", "FINAL ANSWER: ", "", True,
              "both normalized strings are empty and ANLS is one"),
        _case("missing_marker", "answer without marker", "answer without marker", False,
              "the required extraction tag is absent"),
        _case("non_string_prediction", 123, "123", False,
              "non-string prediction is converted, then has no extraction tag"),
        _case("invalid_date_falls_through", "FINAL ANSWER: not a date", "not a date", True,
              "date parser raises and relaxed text matching handles the text"),
    ]

    results = []
    for item in cases:
        calls.clear()
        actual, extracted = evaluate(item["raw_prediction"], item["ground_truth"])
        passed = actual == item["expected"]
        results.append({
            **item,
            "actual": actual,
            "relaxed_calls": calls.copy(),
            "extracted": extracted,
            "pass": passed,
        })

    leading = next(x for x in results if x["name"] == "leading_digit_text_false_negative")
    assert results[0]["relaxed_calls"] == [{"candidates": ["experiment"], "threshold": 0.9}]
    assert not any(item["relaxed_calls"] for item in [results[1], results[2], leading])
    controls = [x for x in results if not x["finding"]]
    finding_cases = [x for x in results if x["finding"]]
    control_failures = [x for x in controls if not x["pass"]]
    confirmed_findings = [x for x in finding_cases if not x["pass"]]
    print(json.dumps({
        "upstream_sha256": EXPECTED_SHA256,
        "case_count": len(results),
        "control_case_count": len(controls),
        "control_failures": control_failures,
        "confirmed_findings": confirmed_findings,
        "leading_digit_text": leading,
        "all_cases": results,
    }, ensure_ascii=False, indent=2))
    if control_failures or len(confirmed_findings) != 2:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
