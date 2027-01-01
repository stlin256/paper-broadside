#!/usr/bin/env python3
"""Offline check of arXiv:2512.15431v2 Table 6 (AndroidDaily End-to-End). Standard library only.

Question: can the printed two-decimal success rates come from 235 tasks, and if not,
which pooled attempt counts reproduce a whole row?

Usage: python3 verify_denominator.py [path/to/Android Daily.csv]
The CSV (optional) is the public task list; it is only used to re-count labels.
This recomputes published numbers. It does not run any model or phone task.
"""
import csv, random, sys

TASKS = 235
NMAX = 3 * TASKS  # the paper uses "maximum 3 attempts per task" elsewhere (Table 4, Pass@3)
ROWS = {  # total, then (Filter, Query, Analyze), (Atomic, Comp., Cond.), (Low, Mid, High)
    "UI-TARS-1.5": (56.64, [(57.64, 65.97, 36.71), (61.41, 13.64, 60.38), (57.05, 54.90, 57.89)]),
    "Step-GUI-4B": (49.06, [(44.77, 64.29, 33.72), (54.03, 19.61, 42.86), (51.21, 38.32, 59.52)]),
    "Step-GUI-8B": (52.50, [(52.50, 63.82, 32.95), (59.09, 14.00, 42.86), (54.08, 44.55, 61.54)]),
}
FIG7_8B = [36.50, 39.94, 47.46, 49.54, 50.69, 52.50]
PUBLIC = [(106, 93, 36), (174, 30, 31), (164, 47, 24)]
LABELS = [("信息处理类型", ("信息筛选", "信息查询", "信息分析")),
          ("任务复杂度", ("原子任务", "复合任务", "条件/循环任务")),
          ("任务模糊度", ("低模糊度", "中模糊度", "高模糊度"))]


def shown(k, n):
    """Printed value x100 under half-up rounding and under truncation (exact integers)."""
    return (20000 * k + n) // (2 * n), 10000 * k // n


def counts(p, n):
    """All k with k/n printing as p, accepting rounding or truncation."""
    t = round(p * 100)
    g = t * n // 10000
    return [k for k in range(max(0, g - 1), min(n, g + 2) + 1) if t in shown(k, n)]


def solve(total, parts, nmax):
    """(K, N), N<=nmax, where each of the three groupings splits K and N exactly."""
    table = {c: {n: set(ks) for n in range(1, nmax + 1) if (ks := counts(c, n))}
             for g in parts for c in g}
    out = []
    for N in range(3, nmax + 1):
        for K in counts(total, N):
            ok = True
            for a, b, c in parts:
                A, B, C = table[a], table[b], table[c]
                if not any((nc := N - na - nb) > 0 and nc in C
                           and any(K - x - y in C[nc] for x in ka for y in kb)
                           for na, ka in A.items() if na < N
                           for nb, kb in B.items() if na + nb < N):
                    ok = False
                    break
            if ok:
                out.append((K, N))
    return out


def main():
    print("[1] One pass over 235 tasks: nearest attainable totals")
    for m, (t, _) in ROWS.items():
        k = int(t * TASKS / 100)
        print(f"  {m}: printed {t:.2f}; {k}/235={100*k/235:.2f}, {k+1}/235={100*(k+1)/235:.2f}; match={counts(t, TASKS)}")
    print("[2] Equal number of complete passes R (R x 235 attempts): R<=10 that match")
    for m, (t, _) in ROWS.items():
        print(f"  {m}:", [R for R in range(1, 11) if counts(t, TASKS * R)])
    print("[3] Figure 7, Step-GUI-8B rounds 1-6: matches k/235?", [bool(counts(p, TASKS)) for p in FIG7_8B])
    print("[4] Positive controls that should match their stated denominators")
    print("  scenario shares 78,61,43,37,16 of 235:", [f"{100*k/235:.2f}" for k in (78, 61, 43, 37, 16)])
    print("  AndroidWorld (116 tasks) Figure 7: 75.86 ->", counts(75.86, 116), "; 80.17 ->", counts(80.17, 116))
    print("[5] Excluding tasks from a single pass (N<=235, no label assumption)")
    for m, (t, p) in ROWS.items():
        print(f"  {m}:", solve(t, p, TASKS))
    print(f"[6] Pooled attempts, N<={NMAX}, no label assumption: every joint solution")
    for m, (t, p) in ROWS.items():
        print(f"  {m}:", [f"{K}/{N}={100*K/N:.2f}" for K, N in solve(t, p, NMAX)])
    rng = random.Random(0)
    hit = 0
    for i in range(300):
        t, p = list(ROWS.values())[i % 3]
        j = lambda x: round(x + rng.uniform(-1, 1), 2)
        hit += bool(solve(j(t), [tuple(map(j, g)) for g in p], NMAX))
    print(f"[7] False-positive control: 300 rows with every cell jittered by up to 1 point; rows with a solution: {hit}")
    print("[8] Total recombined with the public label counts (differs by grouping)")
    for m, (t, p) in ROWS.items():
        v = [sum(c * n for c, n in zip(g, N)) / TASKS for g, N in zip(p, PUBLIC)]
        print(f"  {m}: printed {t:.2f}; type {v[0]:.2f}, complexity {v[1]:.2f}, ambiguity {v[2]:.2f}")
    if len(sys.argv) > 1:
        rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8-sig")))
        got = [tuple(sum(r[c] == v for r in rows) for v in vs) for c, vs in LABELS]
        print("[9] Public CSV:", len(rows), "tasks; label counts", got, "match" if got == PUBLIC else "DIFFER")


if __name__ == "__main__":
    main()
