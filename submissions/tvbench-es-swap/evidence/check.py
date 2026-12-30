"""TVBench ES audit. Python 3.9+ with standard library only.

python check.py                         # fetch the two pinned public JSONs
python check.py frozen.json initial.json # offline, same byte-for-byte inputs
No videos or model calls. Print counts only.
"""
from collections import Counter
from hashlib import sha256
from itertools import combinations, permutations
import json
from pathlib import Path
import sys
from urllib.request import urlopen

BASE = "https://huggingface.co/datasets/FunAILab/TVBench/resolve/"
FILE = "/json/egocentric_sequence.json"
FROZEN = ("1d933b2aced8da5d6b315bb6a37807d126e05526",
          "0204be63082e6b44024e6b0bebc81227d5c040581c72c5248e41b7795c27cd3c")
INITIAL = ("4501d2f1152782217d1dc4eaccceb558b067805b",
           "de5067296c74acc26e7d072b9dc849317c8603d2da05b6dfa19998392ee94205")


def load(snapshot, path):
    rev, digest = snapshot
    if path is None:
        with urlopen(BASE + rev + FILE, timeout=60) as response:
            raw = response.read()
    else:
        raw = Path(path).read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError("Unexpected file for " + rev)
    return json.loads(raw)


def one_swap(a, b):
    """Can swapping two unequal actions transform a into b?"""
    diff = [i for i in range(len(a)) if a[i] != b[i]]
    if len(diff) != 2:
        return False
    i, j = diff
    return a[i] == b[j] and a[j] == b[i]


def degrees(options):
    actions = [s.split(", ") for s in options]
    if len(options) != 4 or any(Counter(x) != Counter(actions[0]) for x in actions):
        raise ValueError("Expected four permutations of the same actions")
    counts = [0] * 4
    for i, j in combinations(range(4), 2):
        if one_swap(actions[i], actions[j]):
            counts[i] += 1
            counts[j] += 1
    return counts


def predict(options):
    """This function receives only the four candidate strings of one row."""
    counts = degrees(options)
    return options[counts.index(0)] if counts.count(0) == 1 else None


def audit(rows, old):
    choices = [tuple(r["candidates"]) for r in rows]
    if len(rows) != len(old) or any(len(set(c)) != 4 for c in choices):
        raise ValueError("Check row counts and distinctness of frozen options")
    predictions = [predict(c) for c in choices]
    for c, guess in zip(choices, predictions):
        if any(predict(order) != guess for order in permutations(c)):
            raise RuntimeError("Order dependence")

    # Separate batch diagnostic. Each string occurs at most once in each row.
    occurrences = Counter(s for c in choices for s in c)
    batch = []
    for c in choices:
        scores = [occurrences[s] - 1 for s in c]
        best = max(scores)
        batch.append(c[scores.index(best)] if scores.count(best) == 1 else None)

    # Only now read labels, for scoring and version comparisons.
    keys = [r["answer"] for r in rows]
    hits = sum(p == a for p, a in zip(predictions, keys))
    abstain = predictions.count(None)
    neighbors = Counter(degrees(c)[c.index(a)] for c, a in zip(choices, keys))
    print("rows, hits, misses, abstentions:", len(rows), hits,
          len(rows) - hits - abstain, abstain)
    print("24 option orders per row: invariant")
    print("gold neighbors -> rows:", sorted(neighbors.items()))
    print("one-swap distractors:", sum(k * v for k, v in neighbors.items()))
    print("gold string multiplicity -> distinct strings:",
          sorted(Counter(Counter(keys).values()).items()))
    print("min other-row occurrences of gold:", min(occurrences[a] - 1 for a in keys))
    print("max other-row occurrences of distractor:",
          max(occurrences[s] - 1 for c, a in zip(choices, keys) for s in c if s != a))
    print("batch hits:", sum(p == a for p, a in zip(batch, keys)))

    # Compare array positions only. Basenames alone are not unique video IDs.
    print("initial rows with a prediction:",
          sum(predict(r["candidates"]) is not None for r in old))
    changed, changed_hits = 0, 0
    for prev, now, p in zip(old, rows, predictions):
        if (prev["question"] != now["question"] or
                prev["video"].split("/")[-1] != now["video"].split("/")[-1]):
            raise ValueError("Unexpected row alignment")
        before, after = prev["candidates"], now["candidates"]
        j = after.index(now["answer"])
        diff = [i for i in range(4) if before[i] != after[i]]
        if diff == [j] and before[j] == prev["answer"]:
            changed += 1
            changed_hits += int(p == now["answer"])
    print("only keyed option changed, hits there:", changed, changed_hits)


if __name__ == "__main__":
    if len(sys.argv) not in (1, 3):
        raise SystemExit("Usage: python check.py [frozen.json initial.json]")
    paths = sys.argv[1:] or [None, None]
    audit(load(FROZEN, paths[0]), load(INITIAL, paths[1]))
