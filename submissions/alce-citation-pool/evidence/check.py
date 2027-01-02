"""Read one fixed local ALCE file and print aggregate counts only (Python >= 3.10)."""
import csv
import hashlib
import json
import sys
from fractions import Fraction
from itertools import combinations
from pathlib import Path

DIGEST = "cfed9293752413d7c7631f36524dd4ee9ef58b209cdf9c63f6fc1e280b43cca6"
EXTRAS = ("asqa/extra", "eli5/extra")


def label(key):
    if "_interact_" in key:
        return "extra"
    if key.endswith(".rerank"):
        return "rerank"
    if "vicuna-13b" in key:
        return "vicuna"
    return "vanilla"


def observations(row):
    # An empty response contributes no pairs to the pooled comparison.
    batch = zip(row["sentences"], row["automatic_recall_scores"],
                row["automatic_citation_precision_scores"], strict=True)
    for sentence, auto, scores in batch:
        human = sentence["sentence_recall_score"]
        yield "sentence", human, auto
        for note, rating in zip(sentence["citations"], scores, strict=True):
            h = human == 1 and note["citation_precision_score"] > 0
            a = auto == 1 and rating > 0
            yield "citation", int(h), int(a)


def counts(rows):
    # Row-major order: human 0/1 x automatic 0/1.
    cells = {"sentence": [0] * 4, "citation": [0] * 4}
    for item in rows.values():
        for unit, h, a in observations(item):
            cells[unit][2 * h + a] += 1
    return cells


def collect(data):
    groups = {}
    for task, systems in data.items():
        records = {label(k): {q: r for q, r in v.items() if q != "overall_results"}
                   for k, v in systems.items()}
        assert len(systems) == 4
        baseline = records["vanilla"]
        assert len(baseline) == 100
        for name in ("vanilla", "rerank", "vicuna", "extra"):
            rows = records[name]
            assert rows.keys() == baseline.keys()
            assert all(r["question"] == baseline[q]["question"] for q, r in rows.items())
            groups[task + "/" + name] = counts(rows)
        distinct = sum(all(r["output"] != rows[q]["output"] for name, rows
                           in records.items() if name != "extra")
                       for q, r in records["extra"].items())
        assert distinct == {"asqa": 100, "eli5": 99}[task]
    return groups


def pool(keys, groups, unit):
    return tuple(map(sum, zip(*(groups[k][unit] for k in keys), strict=True)))


def metrics(cells):
    a, b, c, d = cells
    n = sum(cells)
    acc = Fraction(a + d, n)
    chance = Fraction((a + b) * (a + c) + (c + d) * (b + d), n * n)
    kappa = (acc - chance) / (1 - chance)
    return acc, kappa, Fraction(a, a + b), Fraction(a, a + c)


def matches(cells, published):
    # Printed units are 0.1 percentage point or 0.001 kappa.
    # Include ties at either edge of the rounding interval.
    return all(abs(1000 * x - y) <= Fraction(1, 2)
               for x, y in zip(metrics(cells), published, strict=True))


def main(path):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        sys.exit("Unexpected input. Check the file and revision in README.md.")
    groups = collect(json.loads(raw))
    listed = tuple(k for k in groups if k not in EXTRAS)
    assert len(groups) == 8 and len(listed) == 6

    targets = {"sentence": (851, 698, 823, 842), "citation": (776, 525, 756, 661)}
    hits = [keys for size in range(1, len(groups) + 1)
            for keys in combinations(groups, size)
            if all(matches(pool(keys, groups, u), t) for u, t in targets.items())]
    if hits != [tuple(groups)]:
        sys.exit("The published figures do not identify a unique full pool.")

    output = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    output.writerow("pool unit answers N h0a0 h0a1 h1a0 h1a1 agree acc_pct kappa "
                    "recall0_pct precision0_pct".split())
    totals = {"listed": listed, "extra": EXTRAS,
              "listed+asqa": listed + EXTRAS[:1], "listed+eli5": listed + EXTRAS[1:],
              "all": tuple(groups)}
    for name, keys in ({k: (k,) for k in groups} | totals).items():
        for unit in targets:
            m = pool(keys, groups, unit)
            acc, kappa, r, p = metrics(m)
            output.writerow([name, unit, len(keys) * 100, sum(m), *m, m[0] + m[3],
                             f"{float(acc * 100):.6f}", f"{float(kappa):.9f}",
                             f"{float(r * 100):.6f}", f"{float(p * 100):.6f}"])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 check.py human_eval_citations_completed.json")
    main(sys.argv[1])
