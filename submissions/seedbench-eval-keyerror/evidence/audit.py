#!/usr/bin/env python3
"""Run SEED-Bench's pinned eval.py with a tiny synthetic input.

Downloads eval.py at AILab-CVC/SEED-Bench commit
991e849be802b0de1cd4d45d929bf18e249f5b54, verifies its SHA-256, and imports
the unmodified file with minimal torch/tqdm stubs (no model or GPU). It then
exercises run_inference on four synthetic multiple-choice questions and
compares the original code with two patches that only add fields to the stored
prediction record. Standard library only.
"""

from __future__ import annotations

import contextlib
import copy
import gc
import hashlib
import io
import json
import sys
import tempfile
import traceback
import types
import urllib.request
from pathlib import Path

COMMIT = "991e849be802b0de1cd4d45d929bf18e249f5b54"
URL = f"https://raw.githubusercontent.com/AILab-CVC/SEED-Bench/{COMMIT}/eval.py"
SHA256 = "daa0673370cf8e7600974fc7674f1f7b044573de22d50ace7f8c5b61dc594863"


class FakeRanks(list):
    def cpu(self):
        return self


class FakeModel:
    def __init__(self, loss_rows):
        self.loss_rows = list(loss_rows)

    def __call__(self, data_info):
        return self.loss_rows.pop(0)


def install_stubs():
    torch = types.ModuleType("torch")
    torch.manual_seed = lambda seed: None
    torch.cuda = types.SimpleNamespace(
        manual_seed=lambda seed: None,
        manual_seed_all=lambda seed: None,
    )
    torch.backends = types.SimpleNamespace(
        cudnn=types.SimpleNamespace(deterministic=False, benchmark=False)
    )

    def argsort(losses, dim=-1):
        return FakeRanks(sorted(range(len(losses)), key=lambda i: losses[i]))

    torch.argsort = argsort

    @contextlib.contextmanager
    def no_grad():
        yield

    torch.no_grad = no_grad
    tqdm_module = types.ModuleType("tqdm")
    tqdm_module.tqdm = lambda iterable, **kwargs: iterable
    sys.modules["torch"] = torch
    sys.modules["tqdm"] = tqdm_module


def load_module(source: str, name: str):
    module = types.ModuleType(name)
    module.__file__ = f"eval.py@{COMMIT}"
    exec(compile(source, module.__file__, "exec"), module.__dict__)
    return module


def make_question(qid, qtype, answer):
    return {
        "question": "Synthetic question?",
        "choice_a": "alpha",
        "choice_b": "beta",
        "choice_c": "gamma",
        "choice_d": "delta",
        "data_type": "image",
        "data_id": "synthetic.jpg",
        "question_id": qid,
        "answer": answer,
        "question_type_id": qtype,
    }


def loss_row(predicted_index):
    # torch.argsort returns ascending indices; the lowest loss is chosen.
    return [0 if i == predicted_index else 1 for i in range(4)]


def run_case(module, qa, loss_rows):
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = Path(tmp)
        stdout = io.StringIO()
        err = None
        with contextlib.redirect_stdout(stdout):
            try:
                module.run_inference(FakeModel(loss_rows), copy.deepcopy(qa), str(out_dir))
            except Exception as exc:  # recorded and reported below
                err = exc
        error_type = type(err).__name__ if err is not None else None
        error_message = str(err) if err is not None else None
        if err is not None:
            # Drop the exception frame so the unclosed output file is released.
            traceback.clear_frames(err.__traceback__)
            del err
            gc.collect()
        result_path = out_dir / "results.json"
        records = []
        if result_path.exists():
            for line in result_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    records.append(json.loads(line))
        return {
            "stdout": stdout.getvalue().splitlines(),
            "error_type": error_type,
            "error_message": error_message,
            "result_file_exists": result_path.exists(),
            "records": records,
        }


def patch_record_field(source, include_qtype):
    old = (
        "        answer_record = {\n"
        "            'question_id': qa_item['question_id'],\n"
        "            'prediction': pred_id\n"
        "        }\n"
    )
    new = (
        "        answer_record = {\n"
        "            'question_id': qa_item['question_id'],\n"
        "            'prediction': pred_id,\n"
        "            'gt': gt,\n"
    )
    if include_qtype:
        new += "            'q_type_id': qa_item['question_type_id'],\n"
    new += "        }\n"
    if source.count(old) != 1:
        raise SystemExit("Expected answer_record block was not found exactly once")
    return source.replace(old, new)


def main():
    with urllib.request.urlopen(URL, timeout=60) as response:
        raw = response.read()
    actual_sha = hashlib.sha256(raw).hexdigest()
    if actual_sha != SHA256:
        raise SystemExit(f"SHA-256 mismatch: {actual_sha} != {SHA256}")
    source = raw.decode("utf-8")
    lines = source.splitlines()

    line_checks = {
        "line_115": lines[114].strip(),
        "line_116_to_119": [line.strip() for line in lines[115:119]],
        "line_130": lines[129].strip(),
        "line_132_to_134": [line.strip() for line in lines[131:134]],
    }
    if (
        line_checks["line_115"] != "gt = qa_item['answer']"
        or line_checks["line_116_to_119"] != [
            "answer_record = {",
            "'question_id': qa_item['question_id'],",
            "'prediction': pred_id",
            "}",
        ]
        or line_checks["line_130"]
        != "pred, gt, data_type = item['prediction'], item['gt'], item['q_type_id']"
    ):
        raise SystemExit("Pinned line assertions changed; inspect source")

    install_stubs()
    original = load_module(source, "seedbench_eval_original")
    partial = load_module(
        patch_record_field(source, include_qtype=False), "seedbench_eval_add_gt"
    )
    full = load_module(
        patch_record_field(source, include_qtype=True), "seedbench_eval_add_both"
    )

    qa = [
        make_question("q1", 1, "A"),  # predicted A: correct
        make_question("q2", 1, "A"),  # predicted B: wrong
        make_question("q3", 3, "C"),  # predicted C: correct
        make_question("q4", 3, "D"),  # predicted A: wrong
    ]
    loss_rows = [loss_row(0), loss_row(1), loss_row(2), loss_row(0)]

    result_original = run_case(original, qa, loss_rows)
    result_add_gt = run_case(partial, qa, loss_rows)
    result_add_both = run_case(full, qa, loss_rows)

    output = {
        "commit": COMMIT,
        "url": URL,
        "sha256": actual_sha,
        "line_checks": line_checks,
        "synthetic_qa": [
            {"id": q["question_id"], "type": q["question_type_id"], "answer": q["answer"]}
            for q in qa
        ],
        "predicted_letters": ["A", "B", "C", "A"],
        "original": result_original,
        "add_gt_only": result_add_gt,
        "add_gt_and_q_type_id": result_add_both,
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))

    ok = True
    ok &= result_original["error_type"] == "KeyError"
    ok &= result_original["error_message"] == "'gt'"
    ok &= len(result_original["records"]) == 4
    ok &= all(set(r) == {"question_id", "prediction"} for r in result_original["records"])
    ok &= any("Calculating accuracy" in line for line in result_original["stdout"])

    ok &= result_add_gt["error_type"] == "KeyError"
    ok &= result_add_gt["error_message"] == "'q_type_id'"

    ok &= result_add_both["error_type"] is None
    ok &= len(result_add_both["records"]) == 4
    ok &= all(
        set(r) == {"question_id", "prediction", "gt", "q_type_id"}
        for r in result_add_both["records"]
    )
    control_stdout = result_add_both["stdout"]
    expected_lines = [
        "Data type 1: 50.00%",
        "Data type 3: 50.00%",
        "Total accuracy: 50.00%",
    ]
    ok &= all(line in control_stdout for line in expected_lines)

    if not ok:
        raise SystemExit("Unexpected result; see JSON above")


if __name__ == "__main__":
    main()
