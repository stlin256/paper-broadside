#!/usr/bin/env python3
"""Run selected functions from a fixed upstream file without third-party imports.

The upstream source is loaded by path, hashed first, then its real function bodies
are compiled from the AST. No upstream source is copied into this directory.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import tempfile
from types import SimpleNamespace

EXPECTED_SHA256 = "daa0673370cf8e7600974fc7674f1f7b044573de22d50ace7f8c5b61dc594863"


class NoOpContext:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False


class RankedValues(list):
    def cpu(self):
        return self


class FakeTorch:
    @staticmethod
    def no_grad():
        return NoOpContext()

    @staticmethod
    def argsort(values, dim=-1):
        return RankedValues(sorted(range(len(values)), key=values.__getitem__))


def load_upstream_functions(path):
    raw = open(path, "rb").read()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(
            "SHA256 mismatch: expected %s, got %s" % (EXPECTED_SHA256, digest)
        )
    tree = ast.parse(raw.decode("utf-8"), filename="<UPSTREAM_ROOT>/eval.py")
    wanted = {"is_integer_string", "filter_questions", "run_inference"}
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in wanted]
    if {node.name for node in nodes} != wanted:
        raise SystemExit("required upstream functions were not found")
    run_node = next(node for node in nodes if node.name == "run_inference")
    record_keys = []
    lookup_keys = []
    for node in ast.walk(run_node):
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "answer_record" for target in node.targets):
            if isinstance(node.value, ast.Dict):
                record_keys = [key.value for key in node.value.keys if isinstance(key, ast.Constant)]
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id == "item":
            key_node = node.slice
            if isinstance(key_node, ast.Constant) and isinstance(key_node.value, str):
                lookup_keys.append(key_node.value)
    field_check = {
        "answer_record_keys": record_keys,
        "aggregation_lookup_keys": sorted(set(lookup_keys)),
    }
    namespace = {
        "os": os,
        "json": json,
        "tqdm": lambda items: items,
        "torch": FakeTorch,
        "cc3m_dir": "<UPSTREAM_ROOT>/seed_bench_image",
        "dimension10_dir": "<UPSTREAM_ROOT>/SSV2/videos",
        "dimension11_dir": "<UPSTREAM_ROOT>/EPIC-KITCHENS/videos/test",
        "dimension12_dir": "<UPSTREAM_ROOT>/BreakfastII/videos",
    }
    module = ast.Module(body=nodes, type_ignores=[])
    ast.fix_missing_locations(module)
    exec(compile(module, "<UPSTREAM_ROOT>/eval.py", "exec"), namespace)
    return namespace, digest, field_check


def question(question_id, data_type="image", question_type_id=1, answer="A"):
    result = {
        "question_id": question_id,
        "question": "synthetic control",
        "choice_a": "A",
        "choice_b": "B",
        "choice_c": "C",
        "choice_d": "D",
        "data_type": data_type,
        "question_type_id": question_type_id,
        "data_id": "sample.bin",
        "answer": answer,
    }
    if question_type_id in (11, 12):
        result["segment"] = [0.0, 1.0]
    return result


def run_case(run_inference, qa_anno, label):
    calls = []

    class FakeModel:
        def __call__(self, data_info):
            calls.append(dict(data_info))
            return [0.0, 1.0, 2.0, 3.0]

    with tempfile.TemporaryDirectory() as output_dir:
        try:
            run_inference(FakeModel(), qa_anno, output_dir)
            status = "completed"
            error = None
        except Exception as exc:  # the upstream failure is the observed result
            status = "raised"
            error = {"type": type(exc).__name__, "message": str(exc)}
        result_path = os.path.join(output_dir, "results.json")
        if os.path.exists(result_path):
            lines = open(result_path, encoding="utf-8").read().splitlines()
        else:
            lines = []
    safe_calls = []
    for call in calls:
        safe = {key: value for key, value in call.items() if key != "data_path"}
        safe["data_path"] = "<derived path>"
        safe_calls.append(safe)
    return {"label": label, "status": status, "error": error, "records_written": lines, "model_calls": safe_calls}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True)
    args = parser.parse_args()
    namespace, digest, field_check = load_upstream_functions(args.upstream)
    filter_questions = namespace["filter_questions"]
    run_inference = namespace["run_inference"]

    questions = [
        question("image-1", "image", 1),
        question("image-9", "image", 9),
        question("video-10", "video", 10),
        question("video-11", "video", 11),
        question("video-12", "video", 12),
    ]
    filter_checks = {
        "image": [item["question_id"] for item in filter_questions(questions, "image")],
        "video": [item["question_id"] for item in filter_questions(questions, "video")],
        "all": [item["question_id"] for item in filter_questions(questions, "all")],
        "integer_11": [item["question_id"] for item in filter_questions(questions, "11")],
    }
    try:
        filter_questions(questions, "invalid")
    except Exception as exc:
        filter_checks["invalid"] = {"type": type(exc).__name__, "message": str(exc)}

    cases = [
        run_case(run_inference, [question("normal-image", "image", 1)], "normal nonempty image"),
        run_case(run_inference, [question("video-10", "video", 10)], "video type 10"),
        run_case(run_inference, [question("video-11", "video", 11)], "video type 11 with segment"),
        run_case(run_inference, [question("video-12", "video", 12)], "video type 12 with segment"),
        run_case(run_inference, [], "empty input boundary"),
    ]

    invalid_data_type = question("invalid-data-type", "audio", 1)
    cases.append(run_case(run_inference, [invalid_data_type], "invalid data_type branch"))
    invalid_video_type = question("invalid-video-type", "video", 13)
    cases.append(run_case(run_inference, [invalid_video_type], "invalid video question_type_id branch"))

    expected_prediction = "A"
    expected_gold = "A"
    expected_accuracy = 100.0 if expected_prediction == expected_gold else 0.0
    print(json.dumps({
        "upstream_sha256": digest,
        "source": "<UPSTREAM_ROOT>/eval.py",
        "static_field_check": field_check,
        "filter_checks": filter_checks,
        "expected_single_item_accuracy_percent": expected_accuracy,
        "cases": cases,
        "interpretation": {
            "nonempty": "each valid nonempty case writes a prediction record then raises before accuracy output",
            "empty": "empty input skips the item loop and raises on zero denominator",
            "invalid_branches": "invalid input is rejected before model inference",
        },
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
