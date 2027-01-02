"""Standard library only: python3 -I verify.py. No downloads, no code imports from the submission."""
from collections import Counter, defaultdict
from csv import reader
from hashlib import sha256
from itertools import combinations
from math import exp, fsum, isclose, isfinite, log, sqrt
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent


def check(test, where):
    if not test:
        raise ValueError(where)


def matrix(folder, name, convert=float):
    if name == "pairs":
        parts = 8 if folder == "history" else 4
        return [row for i in range(1, parts + 1) for row in matrix(folder, f"pairs{i:02d}", convert)]
    with (ROOT / folder / (name + ".csv")).open(encoding="ascii", newline="") as f:
        it = reader(f)
        header = next(it)
        rows = [list(map(convert, row)) for row in it]
    check(all(len(r) == len(header) and all(map(isfinite, r)) for r in rows), name)
    return rows


def pct(x):
    return 100 / (1 + exp(-x))


def dot(x, y):
    return fsum(a*b for a, b in zip(x, y, strict=True))


def ranks(values):
    return [1 + sum(x > a for x in values) for a in values]


def quantile(s, q):
    t = sorted(s)
    i, j = divmod((len(t) - 1) * q, 100)
    return (t[i]*(100-j) + t[min(i+1, len(t)-1)]*j) / 100


def used(rows, base, n):
    mids = set(range(1, n+1)) - {base}
    check(len(rows) == len(mids)*500, "wrong grid size")
    check({(r[0], r[1]) for r in rows} == {(m, q) for m in mids for q in range(1, 501)}, "pairing")
    check(all(s in {-2, -1, 0, 1, 2, 8, 9} for r in rows for s in r[2:4]), "judgment code")
    check(all((r[2] == 8) == (r[3] == 8) for r in rows), "missing pair")


def weight(s):
    return 0 if s >= 8 else 3 if abs(s) == 2 else 1


def moments(x, saved, sample):
    n = sum(t for t, _ in x)
    check(saved[0] == n, "expanded rows")
    mu = [fsum(w * v[j] for w, v in x) / n for j in range(4)]
    sd = [sqrt(fsum(w * (v[j] - mu[j])**2 for w, v in x) / (n-int(sample))) for j in range(4)]
    check(all(isclose(u, v, rel_tol=3e-6 if sample else 1e-11, abs_tol=1e-9 if sample else 1e-13)
              for u, v in zip(mu + sd, saved[1:9], strict=True)), "feature moments")
    return [m/s for m, s in zip(saved[1:5], saved[5:9])]


def history():
    folder = "history"
    rows = matrix(folder, "pairs", int)
    scores = matrix(folder, "scores")
    check([r[0] for r in scores] == list(range(1, 73)), "historical model order")
    check([r[0] for r in scores if r[1]] == [26], "historical baseline")
    used(rows, 26, 72)
    ref = {q: vals for q, *vals in matrix(folder, "base", int)}
    check(set(ref) == set(range(1, 501)), "reference questions")
    feat, sizes = [], defaultdict(list)
    sizes[26] = [r[0] for r in ref.values()]
    for m, q, a, b, *tail in rows:
        v = tail[:4]
        if v[0] or a != 8:
            sizes[m].append(v[0])
        d = [(x-y)/(x+y+1) for x, y in zip(ref[q], v, strict=True)]
        feat.append((weight(a)+weight(b), d))
    check(sum(r[2] == 8 for r in rows) == 7, "historical missing pairs")
    check(sum(s == 9 for r in rows for s in r[2:4]) == 13, "missing orders")
    check(sum(r[-1] for r in rows) == 1495, "wrapped pairs")
    params, = matrix(folder, "fit")
    delta = dot(moments(feat, params, False), params[9:])
    beta0 = scores[25][2]
    changed, flips, drops = [], [], []
    for m, base, beta, pub, length, local, old, rank, new, rank2 in scores:
        check(length == local == int(sum(sizes[m])/len(sizes[m])), "token length")
        check(pub == old, "historical released score")
        theta = log(10)*(beta - beta0)
        before, after = pct(theta), pct(theta + (0 if base else delta))
        # get_win_rate_column rounds to hundredths, the old CLI then rounds to tenths.
        check([round(round(v, 2), 1) for v in (before, after)] == [old, new], "historical readout")
        if rank != rank2:
            changed.append(int(m))
        if (before-50)*(after-50) < 0:
            flips.append(int(m))
        if not base:
            drops.append(before - after)
    for i in (6, 8):
        check(ranks([r[i] for r in scores]) == [r[i+1] for r in scores], "historical ranking")
    check(changed == [21, 22, 23, 24, 25, 26] and flips == changed[:-1], "baseline crossings")
    print("history 72/72 scores and lengths; shift", f"{delta:.9f}", "crossings", flips)
    print("  71 unrounded drops pp [min,median,max]", *[f"{x:.6f}" for x in (min(drops), median(drops), max(drops))])


def resampled(folder, main):
    rows = matrix(folder, "seeds")
    check([(r[0], r[1]) for r in rows] == [(s, m) for s in range(20) for m in range(1,29)], "seed grid")
    totals = Counter()
    for seed in range(20):
        block = rows[seed*28:seed*28+28]
        for j in (2, 4, 6, 8):
            check(ranks([r[j] for r in block]) == [r[j+1] for r in block], "rank at seed")
        for r, summary in zip(block, main):
            check(round(r[2],1) == r[4] and round(r[6],1) == r[8], "seed rounding")
            if seed == 0:
                check([r[2], r[4], r[6], r[8]] == [summary[j] for j in (3,5,9,11)], "seed 0 replay")
        cand = [r for r in block if r[1] != 24]
        check(all(x[2] > x[6] for x in cand), "observed direction")
        for j in (2,4):
            totals[j, "cross"] += any((u[j]-50)*(u[j+4]-50)<0 for u in cand)
            totals[j, "pairs"] += any((u[j]-v[j])*(u[j+4]-v[j+4])<0 for u,v in combinations(cand,2))
            totals[j, "ranks"] += any(r[j+1] != r[j+5] for r in block)
    print("  seeds of 20 with any strict candidate reversal, any rank change incl. baseline",
          [(totals[j, "pairs"], totals[j, "ranks"]) for j in (2,4)], "(raw, displayed)")
    check(totals[2, "pairs"] == 7, "unrounded reversals")


def modern(folder):
    rows = matrix(folder, "pairs", int)
    used(rows, 24, 28)
    feat, missing, nulls = [], 0, 0
    for mid, q, a, b, *cells in rows:
        if max(a, b) >= 8:
            missing += (a == 8)
            nulls += (max(a,b) == 9)
            continue
        v, ref = cells[:4], cells[4:]
        d = [(v[0]-ref[0])/(v[0]+ref[0])]
        for j in range(1,4):
            x, y = v[j]/(1+v[0]), ref[j]/(1+ref[0])
            d.append((x-y)/(x+y+1))
        feat.append((weight(a)+weight(b), d))
    check((missing, nulls) == ((0,10) if folder == "gemini" else (1,0)), "missing or null")
    meta, = matrix(folder, "moments")
    ratio = moments(feat, meta, True)
    fits = matrix(folder, "fits")
    check([r[0] for r in fits] == list(range(1, 101)), "round count")
    deltas = [-dot(f[-4:], ratio) for f in fits]
    check(max(deltas)<0, "observed shifts")
    scores = matrix(folder, "scores")
    check([r[0] for r in scores] == list(range(1, 29)), "model ids")
    worst = []
    for m, r in enumerate(scores, 1):
        for side in (0,1):
            pp = [pct(f[m]-f[24]+(shift if side and m!=24 else 0)) for f,shift in zip(fits,deltas)]
            for i, q in enumerate((5,50,95)):
                worst.append(abs(quantile(pp,q)-r[2+6*side+i]))
            check(round(r[3+6*side],1) == r[5+6*side], "display rounding")
    # The upstream win-probability path uses float32. Use saved values around rounding boundaries.
    check(max(worst) < .00003, "coefficients disagree with reported quantiles")
    cand = [row for row in scores if row[0]!=24]
    for j in (5, 11):
        check(ranks([r[j] for r in scores]) == [r[j+1] for r in scores], "display rank")
        check(ranks([r[j] for r in cand]) == [r[j+2] for r in cand], "candidate rank")
    drops = [r[3]-r[9] for r in cand]
    print(folder, len(feat), int(meta[0]), "max quantile residual pp", f"{max(worst):.9f}")
    print("  published matches", sum(r[1] == r[5] for r in scores), "of 28, max difference",
          max(abs(r[1]-r[5]) for r in scores))
    print("  unrounded drops pp [min,median,max]", *[f"{x:.6f}" for x in (min(drops), median(drops), max(drops))])
    print("  all-row rank changes, unrounded and displayed",
          *[sum(a!=b for a,b in zip(ranks([r[j] for r in scores]), ranks([r[j+6] for r in scores])))
            for j in (3,5)])
    grad = matrix(folder, "gradient")
    other = matrix(folder, "sensitivity")
    check(len(grad) == 100 and all(r[1]>r[5] and r[2]>r[6] for r in grad), "optimizer comparison")
    print("  max difference from uncentred refit pp", max(abs(r[1]-s[9]) for r,s in zip(other,scores,strict=True)))
    resampled(folder, scores)


def main():
    history()
    for folder in ("gemini", "gpt41"):
        modern(folder)
    listed = {}
    for line in (ROOT / "outputs.sha256").read_text(encoding="ascii").splitlines():
        h, f = line.split("  ")
        listed[f] = h
    files = [p for sub in ("gemini", "gpt41", "history") for p in (ROOT/sub).glob("*.csv")]
    check(len(files) == 31 and {str(f.relative_to(ROOT).as_posix()) for f in files} == set(listed), "manifest")
    for path, h in listed.items():
        check(sha256((ROOT/path).read_bytes()).hexdigest() == h, "digest mismatch: " + path)
    print("OK")


if __name__ == "__main__":
    main()
