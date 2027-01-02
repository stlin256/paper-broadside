#!/usr/bin/env python3
"""Re-score MMLU-Pro official published model outputs with compute_accuracy.py's
Level 1 and Level 2 extraction rules.

Usage:
    python3 rescore_mmlu_pro.py OUTPUT_JSON [OUTPUT_JSON ...]

Each input is a JSON array exported from the official ZIPs at
https://github.com/TIGER-AI-Lab/MMLU-Pro/tree/main/eval_results
(older files use "response" or "rationale" as the text key, newer ones use "model_outputs").

The two extraction functions and the fallback letter list / seed reproduce
compute_accuracy.py at commit dd30333537e6e38051ab13c101893474e5cb6c2c.
Only Python's standard library is used.
"""

import json
import random
import re
import sys
from collections import Counter

LETTERS = list("ABCDEFGHIJ")
SEED = 12345


def l1(text):
    match = re.search(r"answer is \(?([A-J])\)?", text)
    return match.group(1) if match else None


def l2(text):
    match = l1(text)
    if match:
        return match
    # compute_accuracy.py: extract_again
    match = re.search(r".*[aA]nswer:\s*([A-J])", text)
    if match:
        return match.group(1)
    # compute_accuracy.py: extract_final
    match = re.search(r"\b[A-J]\b(?!.*\b[A-J]\b)", text, re.DOTALL)
    return match.group(0) if match else None


def score(entries, text_key, extractor, seed=SEED):
    random.seed(seed)
    correct = 0
    fallback = 0
    invalid = 0
    expected_invalid = 0.0
    for e in entries:
        pred = extractor(e[text_key])
        if pred is None:
            fallback += 1
            n = len(e["options"])
            expected_invalid += max(0, (10 - n)) / 10.0
            pred = random.choice(LETTERS)
            if ord(pred) - 65 >= n:
                invalid += 1
        correct += int(pred == e["answer"])
    return {
        "n": len(entries),
        "correct": correct,
        "acc": 100.0 * correct / len(entries),
        "fallback": fallback,
        "invalid_letter": invalid,
        "expected_invalid": expected_invalid,
    }


def main(paths):
    for path in paths:
        with open(path, encoding="utf-8") as f:
            entries = json.load(f)
        text_key = next(k for k in ("model_outputs", "response", "rationale") if k in entries[0])
        s1 = score(entries, text_key, l1)
        s2 = score(entries, text_key, l2)

        fb1 = [e for e in entries if l1(e[text_key]) is None]
        recover = sum(1 for e in fb1 if l2(e[text_key]) is not None)
        opt_dist = Counter(len(e["options"]) for e in fb1)

        print("==", path)
        print("  rows:", s1["n"], "text_key:", text_key)
        print("  l1: acc=%.4f%% (%d/%d) fallback=%d (<10 options=%d) invalid_letter=%d expected_invalid=%.1f"
              % (s1["acc"], s1["correct"], s1["n"], s1["fallback"],
                 sum(v for k, v in opt_dist.items() if k < 10), s1["invalid_letter"], s1["expected_invalid"]))
        print("  l1 fallback option-count distribution:", dict(sorted(opt_dist.items())))
        print("  l2: acc=%.4f%% (%d/%d) fallback=%d invalid_letter=%d expected_invalid=%.1f"
              % (s2["acc"], s2["correct"], s2["n"], s2["fallback"], s2["invalid_letter"], s2["expected_invalid"]))
        print("  l2 recovers %d of %d l1 fallbacks; accuracy delta=%.4f pp (%d questions)"
              % (recover, s1["fallback"], s2["acc"] - s1["acc"], s2["correct"] - s1["correct"]))
        if "gpt4o(2024-05-13)" in path:
            seeds = [(seed, score(entries, text_key, l1, seed)) for seed in (1, 42, 2024, 12345)]
            print("  l1 seed sensitivity:", "; ".join(
                "seed=%d acc=%.4f%% invalid=%d" % (s, r["acc"], r["invalid_letter"])
                for s, r in seeds))
        print()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("pass at least one official output JSON file")
    main(sys.argv[1:])
