"""CV-Bench count: integrate over *all* uniform replacement distractor sets."""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

DOMAIN = tuple(range(17))


def projected(choices, count):
    return min(choices, key=lambda x: (abs(x - count), x))


@lru_cache(None)
def expected(gold, k, count):
    total = third = minus = available = nearest = 0
    zero = one = fixed = fixed_nearest = fixed_third = 0
    for negatives in combinations([x for x in DOMAIN if x != gold], k - 1):
        options = sorted((*negatives, gold))
        total += 1
        third += options[-3] == gold
        minus += options[-1] - 2 == gold
        available += options[-1] - 2 in options
        if count is not None:
            nearest += projected(options, count) == gold
            zero += options[0] == gold
            one += projected(options, 1) == gold
        if options[0] == 0:
            fixed += 1
            fixed_third += options[-3] == gold
            if count is not None:
                fixed_nearest += projected(options, count) == gold
    return (tuple(Fraction(x, total) for x in (third, minus, available, nearest, zero, one))
            + (Fraction(fixed_third, fixed), Fraction(fixed_nearest, fixed)))


def evaluate(rows, detections=None, cutoff=0.5):
    stats = Counter()
    for item in rows:
        choices = [int(x) for x in item["choices"]]
        k = len(choices)
        truth = choices[ord(item["answer"][1]) - 65]
        if len(set(choices)) != k or sorted(choices)[-3] != max(choices) - 2 or truth not in DOMAIN or 0 not in choices:
            raise ValueError("Unexpected options")
        raw = None
        if detections is not None:
            img = int(Path(item["source_filename"]).stem)
            label = item["target_class"]
            if label is None:
                raise ValueError("Missing class")
            raw = sum(p >= cutoff for p in detections[img].get(label, []))
            stats["free_detector"] += int(raw == truth)
            stats["original_nearest"] += int(projected(choices, raw) == truth)
        p, m, a, v, z, one, ft, fv = expected(truth, k, raw)
        stats["zero_kept_third"] += ft
        stats["original_third"] += int(sorted(choices)[-3] == truth)
        stats["new_third"] += p
        stats["new_max_minus_two"] += m
        stats["new_max_minus_two_available"] += a
        stats["uniform"] += Fraction(1, k)
        if raw is not None:
            stats["new_nearest"] += v
            stats["new_minimum"] += z
            stats["new_constant_one_nearest"] += one
            stats["zero_kept_nearest"] += fv
            stats["original_minimum"] += int(min(choices) == truth)
            stats["original_constant_one_nearest"] += int(projected(choices, 1) == truth)
            stats["raw_zero"] += int(raw == 0)
    return {"n": len(rows), **{k: {"hits": str(v), "percent": 100 * float(v) / len(rows)}
                               for k, v in stats.items()}}


def main(questions, outputs, maximum=16):
    global DOMAIN
    DOMAIN = tuple(range(maximum + 1))
    expected.cache_clear()
    data = questions.read_bytes()
    if sha256(data).hexdigest() != "f9c02a098935191cf0e53bfa8fa2458a71828fdc2df63c251516b1e242de3e43":
        raise ValueError("Unexpected metadata")
    rows = [x for x in map(json.loads, data.splitlines()) if x["task"] == "Count"]
    coco = [x for x in rows if x["source"] == "COCO"]
    if len(rows) != 788 or len(coco) != 446:
        raise ValueError("Unexpected subset")
    det = dict(map(json.loads, outputs.read_text().splitlines()))
    if len(det) != 5000:
        raise ValueError("Incomplete detections")
    print(json.dumps({"full": evaluate(rows), "coco": {
        str(threshold): evaluate(coco, det, threshold) for threshold in (0.3, 0.5, 0.7)}}, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 16)
