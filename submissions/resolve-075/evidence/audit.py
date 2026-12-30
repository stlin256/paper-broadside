"""Integer bounds from Zhu et al., arXiv:2610.08649v1, Appendix C and Tables S4/S5."""
from itertools import product

N = 500
# Printed tenths of a percent or percentage point, restricted to Video-MME.
FLIPS = (478, 518, 516)     # Qwen2.5, Qwen3, InternVL2.5
SWINGS = (26, 38, 22)
BOTH = (350, 364, 320)      # AB, BC, AC
EXACTLY_ONE = (296, 306, 354)


def count(displayed):
    possible = [k for k in range(N + 1) if 2 * abs(1000 * k - N * displayed) <= N]
    if len(possible) != 1:
        raise ValueError("Non-unique inverse rounding")
    return possible[0]


def bounds():
    a, b, c = map(count, FLIPS)
    ab, bc, ac = map(count, BOTH)
    xor = (a + b - 2 * ab, b + c - 2 * bc, a + c - 2 * ac)
    if xor != tuple(map(count, EXACTLY_ONE)):
        raise ValueError("Tables disagree")
    print("flip:", a, b, c, "swing in hits:", *map(count, SWINGS))
    print("pairwise intersections:", ab, bc, ac, "symmetric differences:", *xor)
    feasible = []
    for t in range(N + 1):
        # Cells indexed 000 through 111, bits A B C = any flip on this question.
        bins = [N - a - b - c + ab + bc + ac - t,
                c - ac - bc + t, b - ab - bc + t, bc - t,
                a - ab - ac + t, ac - t, ab - t, t]
        if min(bins) < 0:
            continue
        if sum(bins) != N:
            raise ValueError("Partition error")
        cells = dict(zip(product((0, 1), repeat=3), bins))
        totals = [sum(n for key, n in cells.items() if all(key[i] for i in group))
                  for group in [(0,), (1,), (2,), (0, 1), (1, 2), (0, 2)]]
        if totals != [a, b, c, ab, bc, ac]:
            raise ValueError("Marginals do not agree")
        feasible.append([sum(n for key, n in cells.items() if sum(key) >= k)
                         for k in (1, 2, 3)])
    print("feasible triples:", len(feasible))
    for k, vector in enumerate(zip(*feasible), 1):
        print("at least", k, "models:", min(vector), max(vector))


if __name__ == "__main__":
    bounds()
