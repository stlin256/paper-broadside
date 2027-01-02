#!/usr/bin/env python3
"""Recompute Holm-Bonferroni decisions from the p-values printed in
arXiv:2604.23178v2 ("Judging the Judges"), Tables 4 and 5, Appendix D.

No external dependencies. Usage: python3 holm_recompute.py
"""

ALPHA = 0.05


def holm(results, m):
    """results: list of (label, p_value). Returns sorted rows with Holm decision."""
    ordered = sorted(results, key=lambda x: x[1])
    rows = []
    for rank, (label, p) in enumerate(ordered, start=1):
        threshold = ALPHA / (m - rank + 1)
        rows.append((rank, label, p, threshold, p < threshold))
    return rows


# Table 5 (p. 18): mixed-effects logistic regression on MT-Bench, n=400 per model.
# Only the eight rows printed in Table 5 are shown; p<0.0001 entered as 0.0001
# (upper bound, so any survival decision is conservative).
TABLE5 = [
    ("Claude S8", 0.0001),
    ("Flash S8", 0.0001),
    ("Claude S5", 0.0009),
    ("Flash S1", 0.004),
    ("Llama S8", 0.011),
    ("Llama S1", 0.090),
    ("GPT-4o S1", 0.344),
    ("Gemini Pro S1", 0.637),
]

# Table 4 (p. 17): McNemar's test with continuity correction on MT-Bench.
# All nine printed rows, p<0.0001 entered as 0.0001 (upper bound).
TABLE4 = [
    ("Claude S8", 0.0001),
    ("Flash S8", 0.0003),
    ("Claude S5", 0.004),
    ("Flash S1", 0.006),
    ("Llama S8", 0.045),
    ("Llama S1", 0.082),
    ("GPT-4o S1", 0.336),
    ("Gemini Pro S1", 0.735),
    ("GPT-4o S8", 0.824),
]


def show(title, results, m):
    print(f"=== {title} (m={m}) ===")
    rows = holm(results, m)
    for rank, label, p, thr, survives in rows:
        print(f"  rank {rank}: {label:15s} p={p:<7.4f} Holm threshold={thr:.4f} -> {'SURVIVES' if survives else 'fails'}")
    survivors = [label for _, label, _, _, ok in rows if ok]
    print(f"  survivors ({len(survivors)}): {', '.join(survivors) if survivors else 'none'}\n")
    return survivors


if __name__ == "__main__":
    s5_20 = show("Table 5 mixed-effects p-values, m=20 (paper's stated family)", TABLE5, 20)
    s4_20 = show("Table 4 McNemar p-values, m=20 (Table 4 caption)", TABLE4, 20)
    s4_7 = show("Table 4 smallest-7 p-values, m=7 (Appendix D 'Multiple testing')", TABLE4[:7], 7)
    s4_9 = show("Table 4 all-9 p-values, m=9 (all rows printed in Table 4)", TABLE4, 9)

    print("=== Cross-check against paper statements ===")
    print(f"Abstract / Sec.1 / Sec.4.2  claim 3 survivors -> Table 5 m=20 gives {len(s5_20)}")
    print(f"Sec.4 'main claims #3' / Sec.5.3 claim 2 survivors -> Table 4 m=20 gives {len(s4_20)}, Table 5 m=20 gives {len(s5_20)}")
    print(f"Appendix D 'Multiple testing' claims 2 survivors under m=7 -> recomputation gives {len(s4_7)}")
    print("Appendix D cites 'Pro S1 (p=0.012)' and 'adjusted threshold 0.05/5=0.010';")
    print("  Table 4 lists Gemini Pro S1 p=0.735 (no p=0.012 row);")
    print("  under m=7 Holm, rank-5 threshold is 0.05/3=0.0167, rank-6 is 0.025; 0.05/5=0.010 is rank 3.")
