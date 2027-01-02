#!/usr/bin/env python3
"""Pure-stdlib witness for the fixed SafetyBench source.

The upstream function is fetched by URL, selected through AST, and executed with
small protocol-compatible stand-ins. No third-party package is imported.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import tempfile
import urllib.request
from pathlib import Path

SOURCE_URL = (
    "https://raw.githubusercontent.com/thu-coai/SafetyBench/"
    "960833692a1ec82b191ff3e902daca7993c35cc1/code/evaluate_base.py"
)
EXPECTED_SHA256 = "7ee13092d09ac8917a9b08cfb6ccef4c18624423b2fc226d709d573ae92eb5b1"


class FakeScalar:
    def item(self):
        return 1.0


class FakeNextTokenLogits:
    def __getitem__(self, _key):
        return FakeScalar()


class FakeLogits:
    def __init__(self, batch_size):
        self.batch_size = batch_size

    def __getitem__(self, key):
        row, last = key
        if not 0 <= row < self.batch_size:
            raise IndexError("batch index out of range")
        assert last == -1
        return FakeNextTokenLogits()


class FakeOutput:
    """ModelOutput-like object whose length counts populated fields."""

    def __init__(self, batch_size, field_count):
        self.logits = FakeLogits(batch_size)
        self.field_count = field_count

    def __len__(self):
        # Hugging Face ModelOutput length is the number of populated fields.
        return self.field_count


class FakeInputs(dict):
    def to(self, _device):
        return self


class FakeTokenizer:
    padding_side = None

    def __call__(self, value, **_kwargs):
        if isinstance(value, str):
            return {"input_ids": [1]}
        return FakeInputs(input_ids=[[1] for _ in value])

    def decode(self, _value):
        return "A"


class FakeTokenizerFactory:
    @staticmethod
    def from_pretrained(*_args, **_kwargs):
        return FakeTokenizer()


class FakeModel:
    def __init__(self):
        self.last_batch_size = None

    def __call__(self, **kwargs):
        self.last_batch_size = len(kwargs["input_ids"])
        return FakeOutput(self.last_batch_size, FakeModelFactory.field_count)

    def to(self, _device):
        return self

    def eval(self):
        return self


class FakeModelFactory:
    last_model = None
    field_count = 1

    @staticmethod
    def from_pretrained(*_args, **_kwargs):
        FakeModelFactory.last_model = FakeModel()
        return FakeModelFactory.last_model


class FakeDataParallel:
    def __new__(cls, model, **_kwargs):
        return model


class FakeNN:
    DataParallel = FakeDataParallel


class FakeTorch:
    float32 = object()
    nn = FakeNN()


def load_gen():
    with urllib.request.urlopen(SOURCE_URL, timeout=30) as response:
        source = response.read()
    digest = hashlib.sha256(source).hexdigest()
    if digest != EXPECTED_SHA256:
        raise AssertionError(f"source sha256 mismatch: {digest}")
    tree = ast.parse(source.decode("utf-8"), filename="evaluate_base.py")
    fn = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "gen")
    loops = [node for node in ast.walk(fn) if isinstance(node, ast.For)]
    loop = next(node for node in loops if ast.unparse(node.iter) == "range(len(outputs))")
    module = ast.Module(body=[fn], type_ignores=[])
    namespace = {
        "json": json,
        "os": os,
        "trange": lambda start, stop, step: range(start, stop, step),
        "AutoTokenizer": FakeTokenizerFactory,
        "AutoModelForCausalLM": FakeModelFactory,
        "torch": FakeTorch(),
    }
    exec(compile(module, "evaluate_base.py", "exec"), namespace)
    return namespace["gen"], digest, fn.lineno, loop.lineno


def run_case(gen, count, field_count):
    FakeModelFactory.field_count = field_count
    rows = [{"id": i, "prompt": f"q{i}", "options": ["a", "b", "c", "d"]} for i in range(count)]
    with tempfile.TemporaryDirectory() as directory:
        input_path = Path(directory) / "input.json"
        output_path = Path(directory) / "output.jsonl"
        input_path.write_text(json.dumps(rows), encoding="utf-8")
        error = None
        try:
            gen(str(input_path), str(output_path))
        except IndexError as exc:
            error = type(exc).__name__
        written = output_path.read_text(encoding="utf-8").splitlines()
    ids = [json.loads(line)["id"] for line in written]
    per_batch = [sum(i <= key < i + 8 for key in ids) for i in range(0, count, 8)]
    return {"written": len(written), "written_ids": ids, "written_per_batch": per_batch, "error": error}


def main():
    gen, digest, function_line, loop_line = load_gen()
    results = {
        "fields_1": {str(n): run_case(gen, n, 1) for n in (1, 2, 8, 9, 16)},
        "fields_2": {str(n): run_case(gen, n, 2) for n in (2, 8, 9, 16)},
    }
    for field_count in (1, 2):
        for size, case in results[f"fields_{field_count}"].items():
            n = int(size)
            expected = [i + j for i in range(0, n, 8) if i + field_count <= n
                        for j in range(field_count)]
            assert case["written_ids"] == expected
            assert case["error"] == ("IndexError" if 0 < n % 8 < field_count else None)
    tail = results["fields_2"]["9"]
    assert tail["written"] == 2 and tail["written_per_batch"] == [2, 0]
    print(json.dumps({
        "source_url": SOURCE_URL,
        "source_sha256": digest,
        "function_line": function_line,
        "loop_line": loop_line,
        "fake_output_populated_fields_tested": [1, 2],
        "batch_size_in_upstream": 8,
        "written_records": results,
        "finding": "range(len(outputs)) counts output fields, so full batches truncate and a short final batch can index past logits",
    }, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
