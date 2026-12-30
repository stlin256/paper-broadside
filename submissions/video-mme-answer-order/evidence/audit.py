"""Audit one local Video-MME test Parquet. No network calls or per-item output."""
import hashlib
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations
from math import factorial, prod
from pathlib import Path

import duckdb

SHA256 = "7fffab8ed38ecc2f9f0eca4c44d8a11636f0ee96116ede83580c8b9ae0faf986"
LETTERS = "ABCD"
DURATIONS = ("short", "medium", "long")
PERIODS = (1, 2, 3, 4, 5, 6, 8, 10, 12, 20, 30, 50, 100)


def read_rows(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Unexpected SHA-256. Check the dataset revision.")
    with duckdb.connect(":memory:") as db:
        raw = db.execute("""
            SELECT video_id, question_id, duration, sub_category,
                   answer, videoID, question FROM read_parquet(?)
        """, [str(path)]).fetchall()
    rows = []
    for vid, qid, dur, sub, answer, source, question in raw:
        prefix, number = qid.rsplit("-", 1)
        assert prefix == vid and number in ("1", "2", "3")
        assert dur in DURATIONS and answer in tuple(LETTERS)
        rows.append((int(vid), int(number), dur, sub, answer,
                     source, question.strip().lower()))
    rows.sort()
    assert [(r[0], r[1]) for r in rows] == [
        (v, j) for v in range(1, 901) for j in (1, 2, 3)]
    assert len({r[5] for r in rows}) == 900
    assert len({(r[0], r[5]) for r in rows}) == 900
    return rows


def audit_blocks(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r[2], r[3]].append(r)
    assert len(groups) == 90 and len({r[3] for r in rows}) == 30
    patterns = defaultdict(list)
    histograms = []
    for group in groups.values():
        start = group[0][0]
        assert start % 10 == 1 and len(group) == 30
        assert [r[0] for r in group] == [start + i // 3 for i in range(30)]
        key = "".join(r[4] for r in group)
        patterns[key].append(group)
        histograms.append(Counter(key[i:i+3] for i in range(0, 30, 3)))

    repeated = [g for g in patterns.values() if len(g) > 1]
    print("blocks, distinct sequences, repeated classes:",
          len(groups), len(patterns), len(repeated))
    pairs = aligned = same_video = same_text = 0
    excluded = set()
    for matches in sorted(repeated, key=lambda g: (-len(g), g[0][0][0])):
        print("matched ranges:", " ".join(
            f"{g[0][0]:03d}-{g[-1][0]:03d}" for g in matches))
        excluded.update(r[0] for g in matches for r in g)
        for g, h in combinations(matches, 2):
            pairs += 1
            for a, b in zip(g, h):
                aligned += 1
                same_video += a[5] == b[5]
                same_text += a[6] == b[6]
    print("equal pairs, aligned items, same videoID, same text:",
          pairs, aligned, same_video, same_text)

    # Independent uniform permutations of ten whole videos inside each block.
    expected = Fraction()
    for left, right in combinations(histograms, 2):
        if left == right:
            expected += Fraction(prod(factorial(n) for n in left.values()),
                                 factorial(10))
    print("expected equal pairs:", expected, f"({float(expected):.9f})")
    return [r for r in rows if r[0] not in excluded]


def evaluate(rows, folds, feature, shuffle_control=False):
    hits, expectation = [], Fraction()
    for fold in sorted({folds(r) for r in rows}):
        train = defaultdict(Counter)
        test = []
        for r in rows:
            if folds(r) == fold:
                test.append(r)
            else:
                train[feature(r[0], r[1])][r[4]] += 1
        # The first maximum in ABCD order wins ties.
        lookup = {k: max(LETTERS, key=lambda a: c[a]) for k, c in train.items()}
        hits.append(sum(lookup[feature(v, j)] == a for v, j, _, _, a, *_ in test))
        if shuffle_control:
            # Freeze the table. All ten last digits occur once in each block.
            for _, j, _, _, a, *_ in test:
                expectation += Fraction(sum(lookup[feature(d, j)] == a
                                            for d in range(10)), 10)
    return hits, expectation


def main(path):
    rows = read_rows(path)
    counts = Counter(r[4] for r in rows)
    print("A B C D:", *(counts[a] for a in LETTERS))
    unique = audit_blocks(rows)

    def duration(r):
        return DURATIONS.index(r[2])

    def position(v, j):
        return v % 10, j

    for label, get_key in [("constant", lambda v, j: 0),
                           ("question slot", lambda v, j: j),
                           ("last digit", lambda v, j: v % 10),
                           ("both", position)]:
        hits, mean = evaluate(rows, duration, get_key, get_key is position)
        print(label, "short/medium/long:", hits, "total:", sum(hits))
        if get_key is position:
            print("expected hits after test ID shuffle:", float(mean))
    for p in PERIODS:
        hits, _ = evaluate(rows, duration, lambda v, j: (v % p, j))
        print("period", p, "hits", sum(hits))
    for data, fold in [(rows, lambda r: r[3]), (unique, duration)]:
        baseline, _ = evaluate(data, fold, lambda v, j: j)
        both, _ = evaluate(data, fold, position)
        if fold is duration:
            print("unique blocks: slot only vs both (short/medium/long):",
                  baseline, both)
        print("folds, questions, slot only, both, improved folds:",
              len(both), len(data), sum(baseline), sum(both),
              sum(x > y for x, y in zip(both, baseline)))


if __name__ == "__main__":
    if len(sys.argv) != 2 or not __debug__:
        sys.exit("Run without -O: python audit.py /path/to/test.parquet")
    main(Path(sys.argv[1]))
