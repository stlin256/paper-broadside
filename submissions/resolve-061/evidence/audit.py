"""Pairwise GSM8K sensitivity, using pinned model outputs. Python 3.9+."""
import hashlib
import itertools
import json
import sys
from pathlib import Path
from urllib.request import urlopen

ROOT = "https://raw.githubusercontent.com/openai/grade-school-math/3101c7d5072418e28b9008a6636bde82a006892c/grade_school_math/data/"
MODELS = ("6b_finetuning", "6b_verification", "175b_finetuning", "175b_verification")


def read(name, digest):
    if len(sys.argv) == 2:
        raw = (Path(sys.argv[1]) / name).read_bytes()
    else:
        with urlopen(ROOT + name, timeout=90) as f:
            raw = f.read()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(name)
    return [json.loads(row) for row in raw.splitlines()]


def answer(text, sep="A: "):
    _, marker, value = text.rpartition(sep)
    return value.strip().replace(",", "") if marker else None


def counts(rows, i, j):
    # Both correct, i only, j only, both incorrect.
    return [sum((r[i], r[j]) == pair for r in rows)
            for pair in [(True, True), (True, False), (False, True), (False, False)]]


def main():
    test = read("test.jsonl", "3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14")
    archive = read("example_model_solutions.jsonl", "4bc62db838f8418365d51c627bd66294cbdca9fb7f01519cb13f0dce8c51580b")
    if len(test) != len(archive) or len(test) != 1319:
        raise ValueError("length")
    original, corrected = [], []
    for index, (t, a) in enumerate(zip(test, archive), 1):
        gold = answer(t["answer"], "#### ")
        if a["question"] != t["question"] or not gold or gold != answer(a["ground_truth"]):
            raise ValueError(f"alignment at {index}")
        pred = [answer(a[key]["solution"]) for key in MODELS]
        row = [p == gold for p in pred]
        if row != [a[key]["is_correct"] for key in MODELS]:
            raise ValueError(f"flags at {index}")
        original.append(row)
        if index != 750:
            corrected.append([p == "240" for p in pred] if index == 455 else row)
    keep = original[:749] + original[750:]
    print("order:", *MODELS)
    for label, rows in [("original", original), ("drop750", keep), ("also fix455", corrected)]:
        print(label, len(rows), [sum(col) for col in zip(*rows)])
    for i, j in itertools.combinations(range(4), 2):
        deltas = []
        for rows in (original, keep, corrected):
            _, a, b, _ = counts(rows, i, j)
            deltas.append(100 * (b - a) / len(rows))
        if deltas[1] != deltas[2]:
            raise ValueError("paired difference changed with 455")
        print(i, j, counts(original, i, j), counts(keep, i, j),
              "gaps (pp):", *(round(d, 6) for d in deltas),
              "change:", round(deltas[1] - deltas[0], 6))


if __name__ == "__main__":
    main()
