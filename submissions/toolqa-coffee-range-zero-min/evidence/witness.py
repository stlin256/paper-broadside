#!/usr/bin/env python3
"""Execute ToolQA's fixed Coffee Hard generator with stdlib-only dataframe doubles."""
from __future__ import annotations

import ast
import hashlib
import json
import urllib.request
from pathlib import Path

COMMIT = "acf55534d6dcd81df84df7b5d01ebdd14508367a"
URL = f"https://raw.githubusercontent.com/night-chen/ToolQA/{COMMIT}/dataset_generation/hard_questions/hard_coffee.ipynb"
EXPECTED_SHA256 = "35e833522aab866bca0fcd03ffe8ecd13083b0c998892c5fd7e6e591fa226049"
OUT = Path(__file__).with_name("witness-output.txt")


class Mask:
    def __init__(self, values):
        self.values = list(values)

    def __and__(self, other):
        return Mask(a and b for a, b in zip(self.values, other.values))


class Series:
    def __init__(self, frame, column):
        self.frame = frame
        self.column = column

    def unique(self):
        out = []
        for row in self.frame.rows:
            value = row[self.column]
            if value not in out:
                out.append(value)
        return out

    def __ge__(self, other):
        return Mask(row[self.column] >= other for row in self.frame.rows)

    def __le__(self, other):
        return Mask(row[self.column] <= other for row in self.frame.rows)


class LocIndexer:
    def __init__(self, frame):
        self.frame = frame

    def __getitem__(self, mask):
        return FakeFrame([row for row, keep in zip(self.frame.rows, mask.values) if keep])


class IlocIndexer:
    def __init__(self, frame):
        self.frame = frame

    def __getitem__(self, index):
        return self.frame.rows[index]


class FakeFrame:
    def __init__(self, rows):
        self.rows = [dict(row) for row in rows]
        self.loc = LocIndexer(self)
        self.iloc = IlocIndexer(self)

    def __getitem__(self, column):
        return Series(self, column)

    def __len__(self):
        return len(self.rows)


class FixedRandom:
    def randint(self, low, high):
        # Select the second date in the two-date witness range.
        assert (low, high) == (1, 1)
        return 1


def fetch_and_extract():
    with urllib.request.urlopen(URL, timeout=30) as response:
        source = response.read()
    actual = hashlib.sha256(source).hexdigest()
    if actual != EXPECTED_SHA256:
        raise RuntimeError(f"SHA-256 mismatch: {actual} != {EXPECTED_SHA256}")
    notebook = json.loads(source)
    cell_source = next(
        "".join(cell["source"])
        for cell in notebook["cells"]
        if cell.get("cell_type") == "code"
        and "def question21_gen" in "".join(cell.get("source", []))
    )
    tree = ast.parse(cell_source, filename="hard_coffee.ipynb:cell-11")
    target = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "question21_gen")
    module = ast.Module(body=[target], type_ignores=[])
    namespace = {"random": FixedRandom()}
    exec(compile(module, "hard_coffee.ipynb:question21_gen", "exec"), namespace)
    return namespace["question21_gen"], actual


def run_case(rows, expected_range):
    generator, _ = fetch_and_extract()
    questions, next_id = generator(FakeFrame(rows), 1, [], 100)
    got = questions[0]["answer"]
    if got != expected_range + " USD":
        raise AssertionError(f"expected {expected_range} USD, got {got}")
    return questions, next_id


def main():
    generator, source_sha256 = fetch_and_extract()
    control_rows = [
        {"Date": "2000-01-03", "Low": 0.0, "High": 5.0, "Currency": "USD"},
        {"Date": "2000-01-04", "Low": 2.0, "High": 6.0, "Currency": "USD"},
    ]
    trigger_rows = [
        {"Date": "2000-01-03", "Low": 2.0, "High": 5.0, "Currency": "USD"},
        {"Date": "2000-01-04", "Low": 4.0, "High": 6.0, "Currency": "USD"},
    ]
    control_questions, _ = generator(FakeFrame(control_rows), 1, [], 100)
    trigger_questions, _ = generator(FakeFrame(trigger_rows), 1, [], 100)
    control_expected = "6.0 USD"  # max(5, 6) - min(0, 2)
    trigger_expected = "4.0 USD"  # max(5, 6) - min(2, 4)
    if control_questions[0]["answer"] != control_expected:
        raise AssertionError(control_questions)
    if trigger_questions[0]["answer"] != "6.0 USD":
        raise AssertionError(trigger_questions)
    text = "\n".join([
        "ToolQA Coffee Hard witness",
        f"source_url={URL}",
        f"source_sha256={source_sha256}",
        "target=question21_gen (AST extracted from fixed notebook cell)",
        "control_input=Low=[0.0,2.0], High=[5.0,6.0]",
        "control_expected=max(High)-min(Low)=6.0 USD",
        "control_output=" + json.dumps(control_questions[0], ensure_ascii=False, sort_keys=True),
        "trigger_input=Low=[2.0,4.0], High=[5.0,6.0]",
        "trigger_expected=max(High)-min(Low)=4.0 USD",
        "trigger_output=" + json.dumps(trigger_questions[0], ensure_ascii=False, sort_keys=True),
        "assertion=positive lows never update upstream lowest_price initialized to zero",
        "result=PASS",
    ]) + "\n"
    OUT.write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
