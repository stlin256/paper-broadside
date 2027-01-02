"""Audit the same-episode SED upper bound and construct synthetic controls.

Run without arguments for the synthetic TSV, or pass 'bounds' for the
rounding checks. No external dependencies, file access or network calls.
"""
from fractions import Fraction
from itertools import product
import csv
import sys


# Only the needed SR and SED readings, in tenths of a percentage point.
# Ilharco et al., arXiv:1907.05446v2, p. 4, Table 2.
READINGS = (
    ("R2R", "random", 51, 58),
    ("R4R", "random", 137, 165),
    ("R2R", "goal", 437, 319),
    ("R4R", "goal", 287, 96),
    ("R2R", "fidelity", 444, 339),
    ("R4R", "fidelity", 285, 94),
)


def bounds():
    out = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    out.writerow("task agent gap_pp low_pp high_pp incompatible".split())
    for task, agent, sr, sed in READINGS:
        # Each value can differ from print by up to 0.05 percentage points.
        gap = sed - sr
        out.writerow((task, agent, f"{gap / 10:.1f}", f"{(gap - 1) / 10:.1f}",
                      f"{(gap + 1) / 10:.1f}", int(gap > 1)))


# Undirected toy graph. Each edge is 4 m, so success within 3 m requires C.
EDGES = {"AB", "AD", "BC", "BE", "CD", "DE"}
REFERENCE = "ABC"
ROUTES = ("ABC", "ADC", "ABE", "ADE")


def actions(path):
    return tuple(zip(path, path[1:]))


def edits(x, y):
    """Unit-cost insertions, deletions and replacements of directed moves."""
    prev = list(range(len(y) + 1))
    for i, u in enumerate(x, 1):
        row = [i]
        for j, v in enumerate(y, 1):
            row.append(min(row[-1] + 1, prev[j] + 1, prev[j - 1] + (u != v)))
        prev = row
    return prev[-1]


def score(path):
    a, b = actions(REFERENCE), actions(path)
    if not path or path[0] != REFERENCE[0]:
        raise ValueError("Expected a path from A")
    if any(u + v not in EDGES and v + u not in EDGES for u, v in b):
        raise ValueError("Invalid edge")
    success = int(path[-1] == REFERENCE[-1])
    similarity = 1 - Fraction(edits(a, b), max(len(a), len(b)))
    return success, similarity, success * similarity


def mix(counts):
    if len(counts) != len(ROUTES) or min(counts) < 0 or sum(counts) != 1000:
        raise ValueError("Expected four counts totaling 1000")
    return tuple(Fraction(sum(n * score(p)[k] for p, n in zip(ROUTES, counts)), 10)
                 for k in range(3))


def controls():
    expected = ((1, 1, 1), (1, 0, 0), (0, Fraction(1, 2), 0), (0, 0, 0))
    if tuple(map(score, ROUTES)) != expected:
        raise ValueError("Toy cases failed")
    # Two equiprobable choices followed by three give six uniform walks.
    paths = ["A" + mid + end for mid in "BD" for end in "ACE"]
    scored = [score(route) for route in paths]
    totals = tuple(sum(col) for col in zip(*scored))
    if totals != (2, 2, 1):
        raise ValueError("Uniform two-step control failed")

    checked = 0
    for size in range(5):
        for suffix in product("ABCDE", repeat=size):
            p = "A" + "".join(suffix)
            if any("".join(sorted(edge)) not in EDGES for edge in actions(p)):
                continue
            s, z, sed = score(p)
            if not (0 <= z <= 1 and 0 <= sed <= s):
                raise ValueError("Upper bound failed")
            checked += 1
    # Alternate between vertex sets {A, C, E} and {B, D}.
    if checked != 1 + 2 + 6 + 12 + 36:
        raise ValueError("Unexpected number of legal walks")


def synthetic():
    # Hypothesis only: the displayed score was ungated mean similarity.
    # These counts are artificial and are not samples of the paper's policy.
    samples = (
        ("random_A", (137, 0, 56, 807)),
        ("random_B", (0, 137, 330, 533)),
        ("goal", (96, 191, 0, 713)),
        ("fidelity", (94, 191, 0, 715)),
    )
    target = {agent: (sr, sed) for task, agent, sr, sed in READINGS if task == "R4R"}
    out = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    out.writerow(("scenario", *ROUTES, "success_pct", "ungated_pct", "sed_pct"))
    for label, counts in samples:
        success, raw, sed = mix(counts)
        if (10 * success, 10 * raw) != target[label.split("_")[0]]:
            raise ValueError("Synthetic margins do not match")
        out.writerow((label, *counts, *(f"{float(x):.1f}" for x in (success, raw, sed))))


if __name__ == "__main__":
    controls()
    if len(sys.argv) == 1:
        synthetic()
    elif sys.argv[1:] == ["bounds"]:
        bounds()
    else:
        sys.exit("Usage: python3 check.py [bounds]")
