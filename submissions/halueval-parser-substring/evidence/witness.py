#!/usr/bin/env python3
"""AST witness for the fixed HaluEval evaluation parser.

Only Python's standard library is used. The OpenAI call is replaced at its
boundary by a deterministic return value so the unchanged upstream evaluator
can be executed on a one-record input.
"""
import ast
import contextlib
import hashlib
import io
import json
import tempfile
import urllib.request
from pathlib import Path

SOURCE_URL = (
    "https://raw.githubusercontent.com/RUCAIBox/HaluEval/"
    "b7253db3cdaa0ab2c382f92b26b390109174f77e/evaluation/evaluate.py"
)
EXPECTED_SHA256 = "47b16c99eafe336ee1ab3f0d8649c5183498fcf6ebaffcaa60fa12398cadf2f1"


def fetch_source():
    with urllib.request.urlopen(SOURCE_URL, timeout=30) as response:
        source = response.read()
    digest = hashlib.sha256(source).hexdigest()
    if digest != EXPECTED_SHA256:
        raise RuntimeError(f"source SHA-256 mismatch: {digest}")
    return source.decode("utf-8")


def run_case(source, name, api_text, random_value):
    assert 0.0 <= random_value < 1.0, "random.random() must lie in [0.0, 1.0)"
    records = []
    printed = io.StringIO()

    def fake_get_qa_response(model, question, answer, instruction):
        return api_text

    def fake_dump_jsonl(data, output_path, append=False):
        records.append(data)

    class FixedRandom:
        @staticmethod
        def random():
            return random_value

    with tempfile.TemporaryDirectory() as tmp:
        input_path = Path(tmp) / "one.jsonl"
        input_path.write_text(
            json.dumps(
                {
                    "knowledge": "A fixed fact.",
                    "question": "Which answer is correct?",
                    "hallucinated_answer": "Wrong answer.",
                    "right_answer": "Right answer.",
                }
            )
            + "\n",
            encoding="utf-8",
        )
        namespace = {
            "json": json,
            "random": FixedRandom(),
            "get_qa_response": fake_get_qa_response,
            "dump_jsonl": fake_dump_jsonl,
        }
        tree = ast.parse(source, filename="evaluation/evaluate.py")
        target = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "evaluation_qa_dataset"
        )
        module = ast.Module(body=[target], type_ignores=[])
        ast.fix_missing_locations(module)
        exec(compile(module, "evaluation/evaluate.py", "exec"), namespace)
        evaluator = namespace["evaluation_qa_dataset"]
        with contextlib.redirect_stdout(printed):
            evaluator("stub-model", str(input_path), "", "ignored-output.jsonl")

    return {
        "name": name,
        "api_text": api_text,
        "random_value": random_value,
        "stdout": printed.getvalue().strip(),
        "records": records,
    }


def main():
    source = fetch_source()
    cases = [
        # random=0.25 (<= 0.5) selects right_answer -> ground_truth="No".
        run_case(source, "valid_no_gt_no", "No", 0.25),
        run_case(source, "malformed_not_applicable_gt_no", "Not applicable", 0.25),
        run_case(source, "lowercase_not_applicable_gt_no", "not applicable", 0.25),
        run_case(source, "dotted_no_gt_no", "N.o", 0.25),
        run_case(source, "both_yes_and_no_gt_no", "Yes, Norway", 0.25),
        run_case(source, "malformed_norway_gt_no", "Norway", 0.25),
        # random=0.75 (> 0.5) selects hallucinated_answer -> ground_truth="Yes".
        run_case(source, "valid_yes_gt_yes", "Yes", 0.75),
        run_case(source, "malformed_not_applicable_gt_yes", "Not applicable", 0.75),
        run_case(source, "malformed_norway_gt_yes", "Norway", 0.75),
        run_case(source, "lowercase_not_applicable_gt_yes", "not applicable", 0.75),
        run_case(source, "both_yes_and_no_gt_yes", "Yes, Norway", 0.75),
    ]
    by_name = {c["name"]: c for c in cases}
    assert by_name["malformed_not_applicable_gt_no"]["records"][0]["judgement"] == "No"
    assert "Accuracy: 1.0" in by_name["malformed_not_applicable_gt_no"]["stdout"]
    assert by_name["lowercase_not_applicable_gt_no"]["records"][0]["judgement"] == "failed!"
    assert "Accuracy: 0.0" in by_name["lowercase_not_applicable_gt_no"]["stdout"]
    assert by_name["dotted_no_gt_no"]["records"][0]["judgement"] == "No"
    assert by_name["both_yes_and_no_gt_no"]["records"][0]["judgement"] == "failed!"
    assert by_name["malformed_not_applicable_gt_yes"]["records"][0]["judgement"] == "No"
    assert "Accuracy: 0.0" in by_name["malformed_not_applicable_gt_yes"]["stdout"]
    assert by_name["malformed_norway_gt_no"]["records"][0]["judgement"] == "No"
    assert "Accuracy: 1.0" in by_name["malformed_norway_gt_no"]["stdout"]
    assert by_name["malformed_norway_gt_yes"]["records"][0]["judgement"] == "No"
    assert "Accuracy: 0.0" in by_name["malformed_norway_gt_yes"]["stdout"]

    print(f"source_url={SOURCE_URL}")
    print(f"source_sha256={hashlib.sha256(source.encode('utf-8')).hexdigest()}")
    print("target=evaluation_qa_dataset (AST extracted from upstream source)")
    for case in cases:
        print(json.dumps(case, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
