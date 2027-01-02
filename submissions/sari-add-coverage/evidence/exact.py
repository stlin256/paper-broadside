"""Check pairs.csv with rational arithmetic. Does not import the upstream code.

Run on the same verified dataset as check.py, with this script next to pairs.csv.
"""
from collections import Counter
import csv
from fractions import Fraction
from itertools import combinations
from pathlib import Path
import sys


def divide(num, denom):
    return Fraction(num, denom) if denom else Fraction(0)


def f1(p, r):
    return divide(2*p*r, p+r)


def fragments(text, n):
    words = text.split(" ")
    return Counter(tuple(words[i:i+n]) for i in range(len(words) + 1 - n))


def score(source, candidate, references):
    scores = [Fraction(0), Fraction(0)]
    m = len(references)
    for n in range(1, 5):
        x, y = fragments(source, n), fragments(candidate, n)
        r = sum((fragments(t, n) for t in references), Counter())

        # KEEP and DELETE follow the standalone Python scorer in both runs.
        kept = [t for t in x if y[t]]
        common = {t: min(m*x[t], m*y[t], r[t]) for t in x}
        kp = divide(sum(divide(common[t], m*min(x[t], y[t])) for t in kept), len(kept))
        kr = divide(sum(divide(common[t], min(m*x[t], r[t])) for t in x),
                    sum(r[t] > 0 for t in x))
        removed = [m*(x[t]-y[t]) for t in x if x[t] > y[t]]
        credit = sum(divide(max(m*(x[t]-y[t])-r[t], 0), m*(x[t]-y[t]))
                     for t in x if x[t] > y[t])
        dp = divide(credit, len(removed))

        # Evaluate the ADD sums directly over types. The only switch is domain.
        hits = sum(t in r and t not in x for t in y)
        ap = divide(hits, sum(t not in x for t in y))
        for j, domain in enumerate((r, y)):
            ar = divide(hits, sum(t in r and t not in x for t in domain))
            scores[j] += (f1(kp, kr) + dp + f1(ap, ar)) / 12
    return scores


def main(root):
    def read(path):
        lines = path.read_text(encoding="utf-8").lower().splitlines()
        assert len(lines) == 359
        return lines

    prefix = root / "data/turkcorpus"
    sources = read(prefix / "test.8turkers.tok.norm")
    references = list(zip(*(read(prefix / f"test.8turkers.tok.turk.{k}") for k in range(8))))
    files = sorted((root / "data/systemoutputs").glob("*.test.output.*"))
    outputs = [read(f) for f in files]
    assert len(files) == 4
    with Path(__file__).with_name("pairs.csv").open(encoding="utf-8", newline="") as f:
        header, *rows = csv.reader(f)
    assert [f.name.split(".")[0] + "_original" for f in files] == header[1:-1:2]
    assert len(rows) == len(sources)
    tally = Counter()
    for j, row in enumerate(rows):
        pairs = [score(sources[j], lines[j], references[j]) for lines in outputs]
        assert int(row[0]) == j+1
        for actual, saved in zip(sum(pairs, []), row[1:-1], strict=True):
            assert abs(actual - Fraction(saved)) < Fraction(51, 10**14)
        products = [(a-c)*(b-d) for (a, b), (c, d) in combinations(pairs, 2)]
        assert sum(v < 0 for v in products) == int(row[-1])
        tally.update("zero_product" if v == 0 else "flip" if v < 0 else "same"
                     for v in products)
    print(len(rows), dict(sorted(tally.items())))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Run python3 -I -B exact.py PATH_TO_REPOSITORY without -O")
    main(Path(sys.argv[1]))
