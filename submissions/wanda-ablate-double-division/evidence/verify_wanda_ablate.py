"""Offline checks for the Wanda evidence. Python 3.10+, standard library only."""
from fractions import Fraction
from pathlib import Path
from hashlib import sha256
from itertools import product
from statistics import mean, median, stdev
import csv
import math
import re
import struct
import sys

HERE = Path(__file__).resolve().parent


def need(ok, tag):
    if not ok:
        raise ValueError(str(tag))


def close(x, y, tol=1e-10):
    need(math.isfinite(x) and math.isfinite(y) and abs(x-y) <= tol * max(1., abs(y)),
         (x, y, tol))


def manifest(name):
    result = {}
    for line in (HERE / name).read_text(encoding="utf-8").splitlines():
        h, key = line.split("  ", 1)
        need(re.fullmatch("[0-9a-f]{64}", h) and key not in result, key)
        result[key] = h
    return result


def integrity():
    hashes = manifest("outputs.sha256")
    checked = {p.name for p in HERE.iterdir() if p.is_file() and p.name != "outputs.sha256"}
    need(set(hashes) == checked, "inventory")
    for k, v in hashes.items():
        need(sha256((HERE / k).read_bytes()).hexdigest() == v, k)


def numeric(name, columns, keys):
    if name not in ("matrices1.csv", "again0.csv", "again1.csv"):
        return single_table(name, columns, keys)
    with (HERE / "cells.csv").open(encoding="ascii", newline="") as f:
        seeds = {int(r["cell"]): int(r["seed"]) for r in csv.DictReader(f)}
    records = {}
    for seed, part in enumerate((name, name[:-4]+"_seed1.csv")):
        if (HERE / part).is_file():
            values = single_table(part, columns, keys)
            need(values and all(seeds[k[0]] == seed for k in values), "correct file by seed")
            need(not records.keys() & values.keys(), "no repeated observations")
            records.update(values)
    return records


def single_table(name, columns, keys):
    names = columns.split()
    result = {}
    with (HERE / name).open(encoding="utf-8", newline="") as f:
        rows = csv.reader(f)
        need(next(rows) == names, name)
        for values in rows:
            need(len(values) == len(names), (name, len(values)))
            key = tuple(int(t) for t in values[:keys])
            numbers = list(map(float, values[keys:]))
            need(all(map(math.isfinite, numbers)) and key not in result, (name, key))
            result[key] = numbers
    return result


def single(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def examples():
    # Rows give the two sums of squares and their unscaled cross product.
    a, b, c = [(4, 1, 2)], [(0, 5, 0)], [(1, 4, 2)]
    yield [[a], [a]]
    yield [[a], [b]]
    yield [[b], [a]]
    yield [[a, b]]
    yield [[a, b], [c]]
    yield [[a], [b, c]]
    yield [[a+b, c+a], [b+c]]
    yield [[a, b, c], [b, c], [a]]


def closed_form_ablate(batches):
    # One batch norm already sums over all examples and tokens in that batch.
    total, acc = 0, [Fraction(), Fraction()]
    for batch in batches:
        total += len(batch)
        for j in range(2):
            acc[j] += Fraction(2, total) * sum(t[j] for x in batch for t in x)
    return [x / total for x in acc]


def batch_tests():
    expected, results = set(), {}
    for case, batches in enumerate(examples(), 1):
        s = [Fraction(), Fraction()]
        sums = [0, 0, 0]
        n = 0
        for i, batch in enumerate(batches, 1):
            old, n = n, n + len(batch)
            ss = [sum(t[j] for x in batch for t in x) for j in range(3)]
            sums = [x+y for x, y in zip(sums, ss)]
            new = [v*Fraction(old, n) + Fraction(2*ss[j], n*n) for j, v in enumerate(s)]
            s = closed_form_ablate(batches[:i])
            need(new == s, "closed form")
            for v in range(3):
                scores = s if v == 0 else [Fraction(y, n) for y in sums[:2]]
                mask = int(scores[1] < scores[0])
                result = [len(batch), len(batch[0]), n, *map(float, scores), mask]
                gram = [2*sums[j]/n for j in (0, 2, 1)] if v != 2 else []
                key = case, i, v
                results[key] = result, gram
                expected.add(key)
    with (HERE / "batches.csv").open(newline="") as f:
        rows = csv.reader(f)
        need(next(rows) == "case batch size tokens n impl x0 x1 h00 h01 h11 removed".split(), "header")
        for row in rows:
            need(len(row) == 12, "width")
            key = tuple(int(row[j]) for j in (0, 1, 5))
            expected.remove(key)
            result, gram = results[key]
            for v, x in zip(result, [*row[2:5], *row[6:8], row[11]], strict=True):
                close(float(x), v, 2e-6)
            if gram:
                for x, y in zip(row[8:11], gram, strict=True):
                    close(float(x), y, 2e-6)
            else:
                need(row[8:11] == [""] * 3, "no H on WrappedGPT")
    need(not expected, "missing calls")
    for case, count, value in [(2, 2, [4., 3.5, 1]), (3, 2, [2., 5.5, 0]), (4, 1, [2., 3., 0])]:
        need(results[case, count, 0][0][3:] == value, case)
        need(results[case, count, 1][0][3:] == [2., 3., 0], "equal")
        print("case", case, "two columns, removed (zero based)", value)
    # Recheck the withdrawn formula explicitly, without using it for any model score.
    first, last = (4, 1), (1, 9)
    right = [Fraction(2*x, 3) + Fraction(2*y, 9) for x, y in zip(first, last)]
    wrong = [Fraction(2*x, 3) + Fraction(4*y, 9) for x, y in zip(first, last)]
    need(right == closed_form_ablate(list(examples())[5]), "unequal batch sizes")
    need(results[6, 2, 0][0][3:] == [*map(float, right), 1], "case 6 class")
    need(wrong[0] < wrong[1] and right[0] > right[1], "withdrawn formula flips ranking")
    print("case 6, actual formula vs withdrawn formula", right, wrong)
    print("raw class readouts", len(results), "checked")


def coefficients():
    values = numeric("coefficients.csv",
                     "schedule position batch size end original equal ordinary half_diag", 2)
    need(set(values) == set(product(range(4), range(1, 129))), "coefficient grid")
    ends = (range(1, 129), range(2, 129, 2), (1, 4, 8, 16, 32, 64, 128), (128,))
    for g, boundaries in enumerate(ends):
        start = 0
        profile = []
        for j, stop in enumerate(boundaries, 1):
            for i in range(start+1, stop+1):
                batch, count, end, old, new, ordinary, h = values[g, i]
                need([batch, count, end] == [j, stop-start, stop], "batch boundaries")
                close(old*64*stop, 1, 1e-6)
                need(new == ordinary, "equal and ordinary match")
                for v in (new, h):
                    close(v*128, 1, 1e-6)
                profile.append(old)
            start = stop
        if g == 0:
            need(round(100*sum(profile[:8])/sum(profile), 2) == 50.02, "first eight")
        print("identity probe", g, "first/last, normalized first/equal",
              profile[0]/profile[-1], profile[0]*128/sum(profile))


def weights(n=128):
    # Normalize the coefficients, not the data-dependent contributions.
    raw = [Fraction(1, j) for j in range(1, n + 1)]
    w = [x / sum(raw) for x in raw]
    effective = 1 / sum(x*x for x in w)
    need(sum(w) == 1 and w[0] / w[-1] == n, "profile")
    need(round(float(w[0]*n), 2) == 23.56 and round(float(effective), 2) == 18.03, "scale")
    print("first/last", n, "first/equal %.6f, first share %.6f%%, Kish %.6f" %
          (w[0]*n, 100*w[0], effective))


def interrupted():
    digests = manifest("failure.sha256")
    tags = ("H", "scale", "before", "mask", "after", "zeros")
    columns = [f"{i}-{k}" for i in range(57) for k in (tags if i < 56 else tags[:4])]
    different = {k for k in columns if digests["0/"+k] != digests["1/"+k]}
    need(len(digests) == 2*len(columns), "first incomplete trial")
    need(different == {"56-H", "56-scale", "56-mask"}, "point of divergence")
    nan = struct.pack("<I", 0xffc00000)
    need(math.isnan(struct.unpack("<f", nan)[0]), "binary32")
    need(sha256(nan * (2048*2048)).hexdigest() == digests["0/56-H"], "H matches NaNs")
    need(sha256(nan * 2048).hexdigest() == digests["0/56-scale"], "scale matches NaNs")
    mask = (b"\x01"*1024 + b"\x00"*1024)*2048
    need(sha256(mask).hexdigest() == digests["0/56-mask"], "mask")
    print("failed attempt only: first 56 matrices match retry, next H digest matches NaNs")


def windows():
    import random
    data = numeric("tokens.csv", "model split rows tokens full_blocks tail", 2)
    win = numeric("windows.csv", "model seed window first stop new_positions", 3)
    hashes = manifest("windows.sha256")
    need((len(data), len(win), len(hashes)) == (6, 384, 390), "streams")
    for m in (0, 1):
        for k, name in enumerate(("test", "validation", "train")):
            rows, n, full, tail = data[m, k]
            need(rows == (4358, 3760, 36718)[k], "parquet rows")
            need(n.is_integer() and divmod(n, 2048) == (full, tail), "blocking")
            need(f"{m}/{name}" in hashes, "split ID")
        original = set()
        for seed in range(1+m):
            rng = random.Random(seed)
            covered = set()
            tag = "cal" if seed == 0 else "cal1"
            for i in range(128):
                a, b, c = win.pop((m, seed, i))
                start = rng.randint(0, int(data[m, 2][1])-2048-1)
                need((a, b) == (start, start+2048), "window")
                before = len(covered)
                covered.update(range(start, start+2048))
                need(len(covered)-before == c and f"{m}/{tag}-{i}" in hashes, "overlap")
            print("tokenizer", m, "seed", seed, "distinct positions", len(covered), "/", 128*2048)
            if not seed:
                original = covered
            else:
                print("training positions common to both seeds", len(original & covered))
    need(not win, "unassigned windows")
    return data, hashes


def dimensions(model):
    d, kv, h = (4096, 4096, 11008) if model == 1 else (2048, 256, 5632)
    return [(d, d), (kv, d), (kv, d), (d, d), (h, d), (h, d), (d, h)]


def check_set(a, b, x, p):
    need(all(u.is_integer() and 0 <= u <= p for u in (a, b, x)), "bitset sizes")
    need(abs(a-b) <= x <= min(a+b, 2*p-a-b), "symmetric difference")
    need((a+b-x) % 2 == 0, "intersection")


def scratch(prefix, name, header, records, digests):
    # Rebuild the numeric logs in the order emitted by the observation hooks.
    import io
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header.split())
    writer.writerows(records)
    need(sha256(out.getvalue().encode()).hexdigest() == digests[prefix+name+".csv"],
         (prefix, name, "raw file"))


def read_matrices(model, cells, totals, hashes):
    data = numeric(f"matrices{model}.csv",
                   "cell matrix rows cols z0 z1 xor m0 m1 mask_xor error0 error1 "
                   "same_H same_scale same_output", 2)
    shapes = dimensions(model)
    for (i,), (m, r, s, q, n, *_) in cells.items():
        if m != model or r == 4:
            continue
        same = [0, 0, 0]
        counts = [0, 0, 0, 0, 0 if r in (0, 2) else -1]
        max_err = [0, 0]
        unmerged = [[], []]
        for j in range(7*int(n)):
            row = data.pop((i, j))
            a, b, z0, z1, xor, c, d, mask, e0, e1, gram, scale, after = row
            need((a, b) == shapes[j % 7], (i, j, "shape"))
            size = a*b
            check_set(z0, z1, xor, size)
            for k, x in enumerate([size, z0, z1, xor]):
                counts[k] += int(x)
            if r in (0, 2):
                check_set(c, d, mask, size)
                need(z0 >= c and z1 >= d, "selected weights are zero")
                need(abs(xor-mask) <= z0-c+z1-d, "extra zero bound")
                counts[4] += int(mask)
                if r == 0:
                    removed = int(b * (.7 if s == 3 else .5))
                    need(c == d == removed*a, "rowwise mask")
            else:
                need((c, d, mask) == (-1, -1, -1), "no external mask")
            if j == 6:
                first = [counts[0], counts[3], counts[4]]
            need((j >= 7 or gram == 1) and (after == 0 or xor == 0), "paired digests")
            for k, x in enumerate([gram, scale, after]):
                need(x in (0, 1), "binary")
                same[k] += int(x)
            need(e0 >= 0 and e1 >= 0, "relative diagnostic")
            max_err = list(map(max, max_err, [e0, e1]))
            for v, (zeros, selected, error) in enumerate([(z0, c, e0), (z1, d, e1)]):
                unmerged[v].append([j, int(a), int(b), 128, int(zeros), int(selected), error])
        for v in (0, 1):
            scratch(f"{i}/{v}/", "matrices",
                    "id rows cols n zeros original_mask_count max_eq_error", unmerged[v], hashes)
        need(max_err[0] > .1 and max_err[1] < .001, "scale vs half-diagonal check")
        need(totals[i,] == [*counts, *same, *first], "per-matrix totals")
        for j, tag in enumerate(["H", "scale", "after"]):
            need((hashes[f"{i}/0/{tag}"] == hashes[f"{i}/1/{tag}"]) ==
                 (same[j] == 7*n), "array hashes")
        for tag, delta in [("zeros", counts[3]), ("mask", counts[4])]:
            if delta != -1:
                need((hashes[f"{i}/0/{tag}"] == hashes[f"{i}/1/{tag}"]) == (delta == 0),
                     "bitset hashes")
        if r == 2:
            need(counts[4] == 0, "magnitude decisions coincide")
            print("magnitude control", i, "H and output hashes in common", same[0], same[2])
        need(first[0] == sum(a*b for a, b in shapes), "first-layer size")
        print("cell", i, "first layer, weights, zero and mask differences", *first)
        print("cell", i, "changed zero locations %d/%d = %.5f%%" %
              (counts[3], counts[0], 100*counts[3]/counts[0]), "mask", counts[4],
              "max relative errors", *max_err)
    need(not data, "unassigned matrices")


def score(cells, lengths, totals, hashes):
    raw = {(i, v): [] for (i,) in cells for v in (0, 1)}
    unmerged = {key: [] for key in raw}
    scores = numeric("scores.csv", "cell split blocks targets base equal delta base32 equal32 "
                     "delta32 lower", 2)
    for k in (0, 1):
        blocks = numeric(f"blocks{k}.csv", "cell block targets ce0 ce1 ce32_0 ce32_1", 2)
        for (i,), (model, r, *_) in cells.items():
            m = int(model == 1)
            n = int(lengths[m, k][2])
            count, targets, a, b, delta, p0, p1, diff, lower = scores.pop((i, k))
            need((count, targets) == (n, n*2047), "denominator")
            ce = [blocks.pop((i, j)) for j in range(n)]
            for row in ce:
                need(row[0] == 2047 and min(row[1:]) >= 0, "block")
                if r == 4:
                    need(row[1] == row[2] and row[3] == row[4], "no-update reference")
            expected = [math.exp(mean(z[t] for z in ce)) for t in (1, 2, 3, 4)]
            for j, p in enumerate((a, b, p0, p1)):
                close(p, expected[j], 3e-6 if j < 2 else 1e-10)
            need(delta == b-a and diff == p1-p0, "perplexity difference")
            for v in (0, 1):
                unmerged[i, v].extend([k, j, 2047, row[1+v], row[3+v]] for j, row in enumerate(ce))
                params, zeros = int(totals[i,][0]), int(totals[i,][1+v])
                raw[i, v].append([k, int(lengths[m, k][1]), n, int(lengths[m, k][3]),
                                  (a, b)[v], params, zeros])
            need(lower == sum(x[2] < x[1] for x in ce), "block direction")
            if r in (2, 3):
                differences = [j for j, x in enumerate(ce) if x[1] != x[2] or x[3] != x[4]]
                print("magnitude control", i, k, "different blocks", len(differences), differences[:8])
                if model == 2 and r == 2:
                    for tag in ("before", "H", "mask", "after", "zeros"):
                        need(hashes[f"{i}/0/{tag}"] == hashes[f"{i}/1/{tag}"], "tiny " + tag)
                    need(differences == ([] if k == 0 else [1]), "tiny negative control")
                    if k == 1:
                        need(ce[1][1:3] == [2.34375, 2.47265625], "control anomaly")
                        print("validation block 1", *ce[1])
            print("split", k, "cell", i, "n", n, "PPL %.7g %.7g change %+.7g" %
                  (a, b, delta), "FP32 change %+.7g" % diff, "lower", int(lower))
        need(not blocks, "unmatched blocks")
    need(not scores, "unmatched scores")
    for i, v in raw:
        scratch(f"{i}/{v}/", "blocks", "split block targets ce ce32", unmerged[i, v], hashes)
        scratch(f"{i}/{v}/", "score", "split tokens blocks ignored ppl params zeros",
                raw[i, v], hashes)


def more_scores():
    cells = numeric("cells.csv", "cell model method format order layers sequences length "
                    "peak0 peak1 seed reverse", 1)
    selected = [(i, v) for (i,), (model, r, fmt, q, *_) in cells.items()
                if model == 1 and (r in (2, 4) or q in (1, 2))
                for v in range(1 if r == 4 else 2)]
    if not selected:
        return
    original = [numeric(f"blocks{k}.csv", "cell block targets ce0 ce1 ce32_0 ce32_1", 2)
                for k in (0, 1)]
    other = [numeric(f"again{k}.csv", "cell version read block targets ce ce32", 4)
             for k in (0, 1)]
    totals = numeric("readouts.csv", "cell version read split blocks ppl bad bad32 changed changed32", 4)
    digests = manifest("readouts.sha256")
    streams = manifest("streams.sha256")
    allowed = set()
    for i, v in selected:
        prefix = f"{i}/{v}/"
        for name in ("again_blocks.csv", "again_scores.csv", "again.sha256"):
            allowed.add(prefix+name)
        baseline = digests[prefix+"0/model"]
        labels = ["0/model"]
        full, summary = [], []
        for turn in (1, 2):
            for split, label in enumerate(("test", "validation")):
                labels.append(f"{turn}/{label}")
                token = digests[prefix+labels[-1]]
                need(sha256(bytes.fromhex(token)).hexdigest() == streams[prefix+label], "read tokens")
                n, p, bad, bad32, diff, diff32 = totals.pop((i, v, turn, split))
                need(n == sum(j == i for j, _ in original[split]), "more blocks")
                ce = []
                changed, changed32 = [], []
                for j in range(int(n)):
                    targets, x, y = other[split].pop((i, v, turn, j))
                    need(targets == 2047 and all(z == -1 or z >= 0 for z in (x, y)), "loss")
                    ref = original[split][i, j]
                    if x != ref[1+v]:
                        changed.append(j)
                    if y != ref[3+v]:
                        changed32.append(j)
                    ce.append((x, y))
                    full.append([turn, split, j, 2047, -1 if x < 0 else x, -1 if y < 0 else y])
                need([bad, bad32] == [sum(a[j] < 0 for a in ce) for j in (0, 1)], "invalid CE")
                need((diff, diff32) == (len(changed), len(changed32)), "changed CE")
                if bad:
                    need(p == -1, "missing PPL")
                else:
                    close(math.exp(mean(x for x, y in ce)), p, 3e-6)
                summary.append([turn, split, int(n), -1 if p < 0 else p, int(bad), int(bad32)])
                if changed or changed32:
                    print("extra read", i, v, turn, split, "changed blocks and first IDs",
                          len(changed), changed[:8], len(changed32), changed32[:8])
            labels.append(f"{turn}/model")
            need(baseline == digests[prefix+labels[-1]], "same parameters")
        allowed.update(prefix+k for k in labels)
        report = "".join(digests[prefix+k]+"  "+k+"\n" for k in labels)
        need(sha256(report.encode()).hexdigest() == digests[prefix+"again.sha256"], "read log")
        scratch(prefix, "again_blocks", "read split block targets ce ce32", full, digests)
        scratch(prefix, "again_scores", "read split blocks ppl bad bad32", summary, digests)
    need(allowed == set(digests) and not totals and not any(other), "unused reads")
    print("two additional whole test and validation evaluations in", len(selected), "runs")


def omissions():
    intervals = numeric("omit_block.csv", "cell split blocks min_id minimum max_id maximum "
                        "negative tied positive", 2)
    cells = numeric("cells.csv", "cell model method format order layers sequences length "
                    "peak0 peak1 seed reverse", 1)
    for split in range(2):
        blocks = numeric(f"blocks{split}.csv", "cell block targets ce0 ce1 ce32_0 ce32_1", 2)
        for (i,), (_, method, *other) in cells.items():
            if method == 4:
                continue
            n, m, low, h, high, lower, same, higher = intervals.pop((i, split))
            need(n == sum(j == i for j, _ in blocks) and n > 1, "omitted count")
            need(m.is_integer() and h.is_integer() and 0 <= min(m, h) <= max(m, h) < n,
                 "extreme block ID")
            a, b = [[blocks[i, j][v] for j in range(int(n))] for v in (1, 2)]
            values = []
            for j in range(int(n)):
                x = math.fsum(a[:j]+a[j+1:]) / (n-1)
                y = math.fsum(b[:j]+b[j+1:]) / (n-1)
                values.append(math.exp(y)-math.exp(x))
            for x, y in ((min(values), low), (values[int(m)], low),
                         (max(values), high), (values[int(h)], high)):
                close(x, y, 1e-11)
            need((lower, same, higher) == (sum(x < 0 for x in values), values.count(0),
                                           sum(x > 0 for x in values)), "omitted signs")
            print("omit one block", i, split, "range %+.6g to %+.6g" % (low, high),
                  "negative/zero/positive", *map(int, (lower, same, higher)))
    need(not intervals, "unassigned omission results")


METHODS = ("format seed version split seq iter blocks gap gap32 lowest low_block highest "
           "high_block positive tied negative")


def compare_methods():
    """Compare the two update rules within one drawing of the calibration windows."""
    cells = numeric("cells.csv", "cell model method format order layers sequences length "
                    "peak0 peak1 seed reverse", 1)
    ids = {(int(m), int(f), int(seed)): i
           for (i,), (model, m, f, q, _, _, _, _, _, seed, reverse) in cells.items()
           if model == 1 and m in (0, 1) and not reverse and q in (0, 2)}
    scores = numeric("scores.csv", "cell split blocks targets base equal delta base32 equal32 "
                     "delta32 lower", 2)
    tables = [numeric(f"blocks{k}.csv", "cell block targets ce0 ce1 ce32_0 ce32_1", 2)
              for k in (0, 1)]
    for fmt, seed, v, split in product(range(4), range(2), range(2), range(2)):
        s, t = (ids[m, fmt, seed] for m in (0, 1))
        a, b = (scores[i, split] for i in (s, t))
        n = int(a[0])
        need(b[0] == n == (156, 137)[split] and a[1] == b[1] == n*2047, "method pair")
        reduced = []
        for i in (s, t):
            loss = [tables[split][i, j][1+v] for j in range(n)]
            total = math.fsum(loss)
            close(math.exp(total/n), scores[i, split][2+v], 3e-6)
            reduced.append([math.exp((total-x)/(n-1)) for x in loss])
        diffs = [x-y for x, y in zip(*reduced)]
        lo, hi = min(diffs), max(diffs)
        yield (fmt, seed, v, split, s, t, n, a[2+v]-b[2+v], a[5+v]-b[5+v],
               lo, diffs.index(lo), hi, diffs.index(hi), sum(x > 0 for x in diffs),
               diffs.count(0), sum(x < 0 for x in diffs))


def check_methods():
    table = numeric("methods.csv", METHODS, 4)
    records = list(compare_methods())
    for row in records:
        saved = table.pop(row[:4])
        for idx, (obs, ref) in enumerate(zip(saved, row[4:], strict=True)):
            if idx in (3, 4, 5, 7):
                close(obs, ref)
            else:
                need(obs == ref, "method table")
    need(not table, "unused method comparisons")
    for target in (False, True):
        pool = [r for r in records if (r[0] == 3) == target]
        print("sequential minus iterative", "70%" if target else "v3 formats", len(pool),
              "positive", sum(r[7] > 0 for r in pool), "positive using CE32",
              sum(r[8] > 0 for r in pool), "lowest gap", min(r[7] for r in pool),
              "positive after deleting a block", sum(r[13] for r in pool),
              "of", sum(r[6] for r in pool), "lowest after deletion", min(r[9] for r in pool))


def cross_seed(cells, streams):
    # Compare only pairs that differ in this extra sampling choice.
    ids = {tuple(fields[:4]): i for (i,), fields in cells.items()}
    scores = numeric("scores.csv", "cell split blocks targets base equal delta base32 equal32 "
                     "delta32 lower", 2)
    pairs = []
    for (m, r, fmt, order), later in ids.items():
        if order != 2:
            continue
        earlier = ids[m, r, fmt, 0]
        pairs.append((earlier, later))
        for v in range(2):
            for tag in ("test", "validation", "cal", "initial-H", "before"):
                a, b = (streams[f"{i}/{v}/{tag}"] for i in (earlier, later))
                need((a == b) == (tag in ("test", "validation", "before")), "two calibration draws")
    for split in (0, 1):
        if not pairs:
            continue
        for j, which in ((4, "native"), (7, "same logits, fp32 CE")):
            signs = [scores[a, split][j] * scores[b, split][j] for a, b in pairs]
            same, opposite = sum(d > 0 for d in signs), sum(d < 0 for d in signs)
            print("two seeds", split, which, "same sign", same, "opposite", opposite,
                  "zero in at least one", len(signs)-same-opposite)


def reversed_inputs(cells, hashes):
    pairs = [(int(i), int(m), int(n)) for (i,), (m, r, s, q, n, *_) in cells.items() if q == 1]
    if not pairs:
        return
    extras = numeric("orders.csv",
                     "forward reverse version matrix xor mask_xor same_H same_scale same_output", 4)
    for rev, model, depth in pairs:
        need(cells[rev,][1:4] == [0, 0, 1], "order experiment")
        fwd, = [int(i) for (i,), v in cells.items() if v[:4] == [model, 0, 0, 0]]
        matrices = numeric(f"matrices{model}.csv",
                           "cell matrix rows cols z0 z1 xor m0 m1 mask_xor error0 error1 "
                           "same_H same_scale same_output", 2)
        values = [[0]*6 for _ in range(2)]
        for j in range(7*depth):
            a, b = (matrices[i, j] for i in [fwd, rev])
            size = a[0]*a[1]
            cross = []
            for v in (0, 1):
                row = extras.pop((fwd, rev, v, j))
                xor, mask, gram, scale, same = row
                cross.append(row)
                check_set(a[2+v], b[2+v], xor, size)
                check_set(a[5+v], b[5+v], mask, size)
                need(abs(xor-mask) <= a[2+v]-a[5+v]+b[2+v]-b[5+v], "extra zeros")
                need(all(k in (0, 1) for k in row[2:]) and (not same or xor == 0),
                     "flags under reversal")
                values[v] = [x+y for x, y in zip(values[v], [size, *row])]
                if j == 6:
                    print("reversed", fwd, rev, "version", v, "first layer", *map(int, values[v]))
            # A bit flips an even number of times on this four-edge closed path.
            for edge, pos in [(0, 4), (1, 7)]:
                edges = [a[pos], b[pos], cross[0][edge], cross[1][edge]]
                need(sum(edges) % 2 == 0 and 2*max(edges) <= sum(edges), "four-way distances")
            for h in range(3):
                flags = [a[10+h], b[10+h], cross[0][2+h], cross[1][2+h]]
                need(sum(flags) != 3, "transitivity of digests")
        for v in (0, 1):
            for tag, n, target in zip(("zeros", "mask", "H", "scale", "after"), values[v][1:],
                                      (0, 0, depth*7, depth*7, depth*7)):
                equal = hashes[f"{fwd}/{v}/{tag}"] == hashes[f"{rev}/{v}/{tag}"]
                need(equal == (n == target), "order stream " + tag)
            print("reversed", fwd, rev, "version", v, "all layers", *map(int, values[v]))
    need(not extras, "unassigned order rows")


def runs():
    lengths, tokens = windows()
    raw = numeric("cells.csv", "cell model method format order layers sequences length peak0 peak1 seed reverse", 1)
    totals = numeric("counts.csv", "cell weights z0 z1 xor mask_xor same_H same_scale "
                     "same_output first_weights first_xor first_mask", 1)
    digests = manifest("streams.sha256")
    need(raw and totals.keys() == raw.keys(), "paired experiments")
    expected, specs, initial, models = set(), set(), {}, set()
    for (i,), (m, r, s, q, n, sz, seqlen, x, y, seed, rev) in raw.items():
        need((m, r, s, q) not in specs, "duplicate conditions")
        specs.add((m, r, s, q))
        need(m in (0, 1, 2) and r in range(5) and s in range(4) and q in (0, 1, 2), "design")
        need((seed, rev) == (int(q == 2), int(q == 1)), "seed or order")
        need(q != 2 or (m == 1 and r in (0, 1)), "second draw scope")
        need((n, sz, seqlen) == (32 if m == 1 else 22, 128, 2048), "pruning scope")
        need(0 < min(x, y) <= max(x, y) <= 65504, "activation diagnostics")
        weights, a, b, *extra = totals[i,]
        need(weights == n*sum(h*w for h, w in dimensions(m)), "all target weights")
        if r == 4:
            need(a == b and extra == [-1]*8, "unpaired reference")
        else:
            models.add(int(m))
        t = int(m == 1)
        keys = ("streams.sha256", "matrices.csv", "score.csv", "blocks.csv", "layers.csv",
                "grams.csv", "test", "validation", "cal")
        if r != 4:
            keys += ("H", "scale", "before", "after", "zeros", "initial-H")
            if r in (0, 2):
                keys += ("mask",)
            if i in (1, 3, 5, 7, 14) and f"{i}/0/initial-mask" in digests:
                keys += ("initial-mask", "initial-scale", "initial-before")
                if f"{i}/0/initial-zeros" in digests:
                    keys += ("initial-zeros", "initial-after")
        for v in (0, 1):
            prefix = f"{i}/{v}/"
            expected.update(prefix+k for k in keys)
            for key in ("test", "validation", "cal"):
                label = "cal1" if seed else "cal"
                labels = [key] if key != "cal" else [f"{label}-{j}" for j in range(128)]
                if rev:
                    labels.reverse()
                stream = b"".join(bytes.fromhex(tokens[f"{t}/{label}"]) for label in labels)
                need(sha256(stream).hexdigest() == digests[prefix+key], "scored stream")
            if r != 4:
                for tag in ("before", "initial-H"):
                    bucket = t if tag == "before" else (m, q)
                    digest = digests[prefix+tag]
                    need(initial.setdefault((tag, bucket), digest) == digest,
                         (i, v, "initial arrays", tag))
    need(expected == digests.keys(), "streams")
    for m in sorted(models):
        read_matrices(m, raw, totals, digests)
    score(raw, lengths, totals, digests)
    reversed_inputs(raw, digests)
    cross_seed(raw, digests)


def conference_layer():
    vals = numeric("iclr_layer.csv", "matrix format total m0 m1 mask_xor z0 z1 "
                   "zero_xor miss0 miss1 extra0 extra1 changed", 2)
    iclr = manifest("iclr_layer.sha256")
    fixed = manifest("fixed.sha256")
    full = manifest("streams.sha256")
    git = numeric("matrices1.csv", "cell matrix rows cols z0 z1 xor m0 m1 mask_xor "
                  "error0 error1 same_H same_scale same_output", 2)
    need(set(vals) == set(product(range(7), range(4))), "conference layer coverage")
    keys = set()
    for i in range(7):
        for name in ("input", "before"):
            k = f"{name}/{i}"
            keys.add(k)
            need(iclr[k] == fixed[k], "fixed layer " + name)
        for v in (0, 1):
            for t in ("H", "scale"):
                keys.add(f"{v}/{i}-{t}")
                need(iclr[f"{v}/{i}-{t}"] == fixed[f"{v}/0/{i}-{t}"], t)
        for s in range(4):
            row = vals[i, s]
            n, a, b, d, x, y, z, u, v, e, f, changed = row
            r, c = dimensions(1)[i]
            need(n == r*c and all(t.is_integer() and 0 <= t <= n for t in row), "matrix")
            need(a == b == r*(c*(7 if s == 3 else 5)//10), "plan at entry")
            check_set(a, b, d, n)
            check_set(x, y, z, n)
            for m, h, lost, extra in ((a, x, u, e), (b, y, v, f)):
                need(m-lost == h-extra, "missed and extra zeros")
                check_set(m, h, lost+extra, n)
            need(z <= changed <= n-(x+y-z)//2, "changed weights")
            for t, diff in (("mask", d), ("zeros", z), ("after", changed)):
                k0, k1 = [f"{w}/{s}/{i}-{t}" for w in (0, 1)]
                keys.update((k0, k1))
                need((iclr[k0] == iclr[k1]) == (diff == 0), "hash and counts " + t)
                if t == "mask" and s != 3:
                    need(iclr[k0] == fixed[f"0/0/{i}-mask"] and
                         iclr[k1] == fixed[f"1/0/{i}-mask"], "shared 50 percent plan")
            if s in (0, 3):
                need(u == v == 0 and abs(d-z) <= e+f, "unstructured")
            need(git[1+2*s, i][:2] == [r, c], "GitHub shape")
    need(set(iclr) == keys, "ICLR layer digest inventory")
    for s in range(4):
        cell = 1+2*s
        totals = [sum(int(vals[i, s][j]) for i in range(7)) for j in range(12)]
        zeros = sum(int(git[cell, i][4]) for i in range(7))
        print("ICLR first layer", s, "counts", *totals, "GitHub zero change", zeros)
        for v in (0, 1):
            matched = []
            for t in ("before", "H", "scale", "mask", "zeros", "after"):
                codes = []
                for i in range(7):
                    k = f"{v}/{s}/{i}-{t}"
                    if t == "before":
                        k = f"before/{i}"
                    elif t in ("H", "scale"):
                        k = f"{v}/{i}-{t}"
                    codes.append(bytes.fromhex(iclr[k]))
                agrees = sha256(b"".join(codes)).hexdigest() == full[f"{cell}/{v}/initial-{t}"]
                if t in ("before", "H", "scale") or (t == "mask" and s in (0, 3)):
                    need(agrees, "first-layer match " + t)
                if agrees:
                    matched.append(t)
            print("GitHub matching arrays", cell, v, *matched)


def fixed_inputs():
    indexed = manifest("fixed.sha256")
    digests = manifest("streams.sha256")
    keys = {f"{k}/{i}" for k in ("input", "before") for i in range(7)}
    expected = numeric("orders.csv", "forward reverse version matrix xor mask_xor "
                       "same_H same_scale same_output", 4)
    rows = numeric("fixed.csv", "matrix version total native reference fwd_gap rev_gap "
                   "shared native_only ref_only", 2)
    need(len(rows) == 14, "frozen rows")
    for v in (0, 1):
        totals = [0] * 8
        for q, cell in enumerate((1, 14)):
            for tag in ("mask", "scale", "H", "fp64", "before"):
                pack = [f"{v}/{q}/{i}-{tag}" if tag != "before" else f"before/{i}"
                        for i in range(7)]
                keys.update(pack)
                if tag != "fp64":
                    h = sha256(b"".join(bytes.fromhex(indexed[key]) for key in pack))
                    need(h.hexdigest() == digests[f"{cell}/{v}/initial-{tag}"],
                         ("initial arrays", cell, v, tag))
        for i in range(7):
            row = rows[i, v]
            totals = [a+b for a,b in zip(totals, map(int,row))]
            n, native, ref, fwd, rev, both, left, right = row
            need(n == (4096**2 if i < 4 else 4096*11008), "matrix elements")
            need(all(y.is_integer() and y >= 0 for y in row), "mask counts")
            need(native == expected[1, 14, v, i][1], "first layer vs complete job")
            need(both + left == native and both + right == ref, "order overlap")
            for x in (native, ref, fwd, rev):
                check_set(n/2, n/2, x, n)
            check_set(fwd, rev, left + right, n)
            a,b = (indexed[f"{v}/{q}/{i}-mask"] for q in (0,1))
            c,d = (indexed[f"{v}/{q}/{i}-fp64"] for q in (0,1))
            for x, y, diff in [(a,b,native), (c,d,ref), (a,c,fwd), (b,d,rev)]:
                need((x == y) == (diff == 0), "mask hash and distance")
            if v:
                need(ref == 0, "order-free double reference")
        print("frozen inputs", v, "N, native, fp64, gaps, shared, native only, ref only", *totals)
    need(keys == indexed.keys(), "first-layer hashes")


def conference():
    # The eight columns are orthogonal. H is diagonal, so OBS error
    # compensation does not move weights between columns in this control.
    values = numeric("conference.csv", "example edition version format batch width "
                     "mask zeros x0 x1", 4)
    for edition, version in product((0, 1), repeat=2):
        for case, fmt in ((0, 0), (1, 0), (2, 0), (2, 1), (2, 2)):
            batches, width, mask, zeros, x0, x1 = values.pop((case, edition, version, fmt))
            if case < 2:
                left, right = [4, 1], [0, 5]
            else:
                left = [4, 0, 5, 0, 6, 0, 7, 0]
                right = [0, 4.25, 0, 5.25, 0, 6.25, 0, 7.25]
            need((width, batches) == (len(left), 1 if case == 1 else 2), "conference")
            eq = [(x+y)/2 for x, y in zip(left, right)]
            scores = eq if version or case == 1 else [x+y/2 for x, y in zip(left, right)]
            close(x0, scores[0], 2e-6)
            close(x1, scores[1], 2e-6)

            def select(seq, pattern):
                m = (len(seq), 8, 4)[pattern]
                chosen = []
                for i in range(0, len(seq), m):
                    chosen.extend(sorted(range(i, i+m), key=seq.__getitem__)[:m//2])
                return sum(1 << i for i in chosen)

            need(mask == select(scores, fmt if edition else 0), "mask at entry")
            actual = select(eq, fmt) if fmt and not edition else mask
            need(zeros == actual, "zeros after update")
    need(not values, "conference grid")
    print("ICLR archive and GitHub class outcomes checked, including grouped negative control")


def check_triple(a, b, c, ab, bc, ac, size):
    # a, b, c are counts, and ab, bc, ac are symmetric differences.
    # There must be a possible size for the triple intersection.
    for x, y, d in ((a, b, ab), (b, c, bc), (a, c, ac)):
        check_set(x, y, d, size)
    r, s, t = (a+b-ab)/2, (b+c-bc)/2, (a+c-ac)/2
    low = max(0, r+t-a, r+s-b, s+t-c)
    high = min(r, s, t, size-a-b-c+r+s+t)
    need(low <= high, "three compatible sets")


def overlap_check(j, n, m, method, i, v, changed, records, book, cross):
    # The interrupted or repeated process is always the first side.
    unmerged = []
    first = [None, None, None]
    sizes = [0, 0, 0]
    primary_zero_xor, measured = 0, 0
    common = numeric(f"matrices{int(m)}.csv",
                     "cell matrix rows cols z0 z1 xor m0 m1 mask_xor error0 error1 "
                     "same_H same_scale same_output", 2)
    for k in range(n):
        a, b, z0, z1, u, c, d, x, e0, e1, h, scale, after = records.pop((j, k))
        need((a, b) == dimensions(m)[k % 7], "repeated matrix shape")
        size = a*b
        match = common[i, k]
        primary_zero_xor += int(match[4])
        need((z1, d, e1) == (match[2+v], match[5+v], match[8+v]), "matched reference")
        need(e0 >= 0 and e1 >= 0, "diagnostic")
        need(f"{k}-before" not in changed, "repeated weights")
        check_set(z0, z1, u, size)
        check_flags = [("H", h), ("scale", scale), ("after", after), ("zeros", int(u == 0))]
        if method in (0, 2):
            check_set(c, d, x, size)
            need(z0 >= c and z1 >= d and abs(u-x) <= z0-c+z1-d, "repeated mask")
            check_flags.append(("mask", int(x == 0)))
        else:
            need(c == d == x == -1, "no explicit mask")
        if cross is not None:
            u2, x2 = cross.pop((j, k))
            check_triple(z0, z1, match[3-v], u, match[4], u2, size)
            if method in (0, 2):
                check_triple(c, d, match[6-v], x, match[7], x2, size)
                need(abs(u2-x2) <= z0-c+match[3-v]-match[6-v], "opposite mask")
            else:
                need(x2 == -1, "implicit choices")
            measured += int(u2)
        for tag, flag in check_flags:
            need(flag == int(f"{k}-{tag}" not in changed), "repeated digest " + tag)
        need(not after or u == 0, "changed zero positions")
        for offset, identical in enumerate([after, u == 0, x <= 0]):
            if first[offset] is None and not identical:
                first[offset] = k
        unmerged.append([k, int(a), int(b), 128, int(z0), int(c), e0])
        sizes[0] += int(size)
        sizes[1] += int(u)
        sizes[2] += max(0, int(x))
    scratch(f"{j}/0/", "matrices",
            "id rows cols n zeros original_mask_count max_eq_error", unmerged, book)
    print("trial", j, "compared", n, "matrices; weights, zero and recorded mask XOR", *sizes,
          "first changed output, zeros, mask", *first)
    # The Hamming distances refer to the same positions in the common prefix.
    floor = abs(primary_zero_xor - sizes[1])
    print("primary pair on that prefix", primary_zero_xor,
          "minimum differences between repeat and opposite rule", floor)
    if cross is not None:
        need(floor <= measured <= primary_zero_xor + sizes[1], "total differences")
        print("complete replay vs opposite rule", measured)


def rechecks():
    common = numeric("overlap.csv", "trial matrix rows cols z0 z1 xor m0 m1 mask_xor "
                     "error0 error1 same_H same_scale same_output", 2)
    cross = numeric("cross_repeats.csv", "trial matrix xor mask_xor", 2)
    data = numeric("attempts.csv", "trial cell version kind matrices layers grams streams diff "
                   "layer_diff gram_diff failed_line minor", 1)
    cells = numeric("cells.csv", "cell model method format order layers sequences length peak0 peak1 seed reverse", 1)
    act = numeric("layers_changed.csv", "trial layer call peak bad peer_peak peer_bad", 3)
    gram = numeric("grams_changed.csv", "trial matrix inputs entries diag0 peer_inputs "
                   "peer_entries peer_diag0", 2)
    block = numeric("repeat_blocks.csv", "trial split block targets ce ce32", 3)
    score = numeric("repeat_scores.csv", "trial split tokens blocks ignored ppl params zeros", 2)
    original = manifest("streams.sha256")
    repeat = manifest("attempts.sha256")
    failures = manifest("failure.sha256")
    book = numeric("tokens.csv", "model split rows tokens full_blocks tail", 2)
    need(set(data) == {(n,) for n in range(len(data))}, "repeat IDs")
    allowed = set()
    main_blocks = [numeric(f"blocks{k}.csv", "cell block targets ce0 ce1 ce32_0 ce32_1", 2)
                   for k in (0, 1)]
    for (j,), row in data.items():
        need(all(x.is_integer() and x >= 0 for x in row), "repeat values")
        i, v, kind, n, nl, ng, h, diff, delta_l, delta_g, line, minor = map(int, row)
        m, method, fmt, order, depth = cells[i,][:5]
        need(kind in (0, 1, 2, 3) and v in (0, 1), "repeat conditions")
        if kind < 2:
            need(line in (98, 100) and 0 < minor <= dimensions(m)[n % 7][1],
                 "Cholesky error location")
        else:
            need((line, minor) == ((0, 0) if kind == 2 else (176, 0)), "exit point")
        labels = ["streams.sha256", "blocks.csv", "score.csv", "matrices.csv"]
        if kind:
            labels.extend(["layers.csv", "grams.csv"])
        for key in labels:
            for side in (0, 1):
                allowed.add(f"{j}/{side}/{key}")
            need(repeat[f"{j}/1/{key}"] == original[f"{i}/{v}/{key}"], "linked to main run")
        changed = {s.split("/diff/", 1)[1] for s in repeat if s.startswith(f"{j}/0/diff/")}
        need(len(changed) == diff and h >= 128, "stream differences")
        for tag in changed:
            pair = [f"{j}/{k}/diff/{tag}" for k in (0, 1)]
            allowed.update(pair)
            need(not tag.startswith("cal-") and repeat[pair[0]] != repeat[pair[1]], "different")
            if kind == 0:
                need(all(repeat[s] == failures[f"{k}/{tag}"] for k, s in enumerate(pair)),
                     "earliest run")
        if method != 4:
            overlap_check(j, n, m, method, i, v, changed, common, repeat,
                          cross if kind == 2 else None)
        layer_keys = [key for key in act if key[0] == j]
        gram_keys = [key for key in gram if key[0] == j]
        need((len(layer_keys), len(gram_keys)) == (delta_l, delta_g), "event counts")
        # For these observed failures the last projection of the layer is next.
        # One affected channel spans its row and column of the square Gram matrix.
        case = (m, method, fmt, order, v, kind, n)
        if case == (1, 0, 0, 0, 0, 1, 158):
            need((line, minor) == (100, 2300), "second factorization")
            need((nl, ng, h) == (5760, 159, 1080) and diff == delta_l == delta_g == 0,
                 "identical recorded prefix")
        if case in ((1, 0, 0, 0, 1, 1, 76), (1, 1, 0, 0, 1, 1, 174),
                    (1, 0, 2, 0, 1, 1, 13)):
            layer, column = divmod(n, 7)
            need(column == 6 and ng == n+1 and nl == layer * 256+128, "interruption step")
            need(h == 128 + n*(6 if method == 0 else 5) + (4 if method == 0 else 3),
                 "interrupted stream count")
            call = {76: 21, 174: 14, 13: 49}[n]
            tags = ["H", "scale", "mask"] if method == 0 else ["H", "scale"]
            need(changed == {f"{n}-{t}" for t in tags}, "interrupted streams")
            need(layer_keys == [(j, layer, call)] and gram_keys == [(j, n)], "failure location")
            height, width = dimensions(m)[column]
            need(act[j, layer, call][1] == height, "output count")
            need(gram[j, n][:2] == [1, 2*width-1], "row plus column count")
        for key in layer_keys:
            _, layer, call = key
            peak, bad, ref_peak, ref_bad = act.pop(key)
            need(0 <= layer < depth and 1 <= call <= 256 and layer*256+call <= nl, "layer ID")
            need((peak, bad) != (ref_peak, ref_bad) and ref_bad == 0 and ref_peak >= 0, "activation")
            need((peak == -1) == (bad > 0), "failed peak")
            if bad or key in layer_keys[:2]:
                print("layer mismatch", key, peak, bad, "reference", ref_peak, ref_bad)
        for key in gram_keys:
            a, b, d, u, w, z = gram.pop(key)
            need(0 <= key[1] < ng and (a, b, d) != (u, w, z), "Gram mismatch")
            need(u == w == 0 and z >= 0 and a >= 0 and b >= 0, "finite reference")
            if a or b or key in gram_keys[:2]:
                print("Gram mismatch", key, a, b, d, "reference", u, w, z)
        if kind == 0:
            need((n, nl, ng, h, diff) == (56, 0, 0, 468, 3), "TinyLlama failed trial")
        prefix = f"{j}/0/"
        raw, summary = [], []
        if kind in (2, 3):
            need(n == ng == 7*depth and nl == 256*depth, "full pruning stage")
            for key, amount in (("streams.sha256", diff), ("layers.csv", delta_l),
                                ("grams.csv", delta_g)):
                need((repeat[prefix+key] == repeat[f"{j}/1/{key}"]) == (amount == 0),
                     "raw file comparison")
            partial = False
            for k in (0, 1):
                finished = (j, k) in score
                if finished:
                    need(not partial, "score order")
                    length, count, missing, ppl, params, zeros = score.pop((j, k))
                    need([length, count, missing] == book[int(m in (1, 3)), k][1:], "tokens")
                else:
                    count = sum(a == j and b == k for a, b, _ in block)
                    need(kind == 3 and count < book[int(m == 1), k][2], "partial blocks")
                    need(not partial or not count, "incomplete trial sequence")
                    partial = True
                losses, changed_native, changed_fp32 = [], [], []
                for t in range(int(count)):
                    tokens, ce, ce32 = block.pop((j, k, t))
                    need(tokens == 2047 and min(ce, ce32) >= 0, "repeat CE")
                    raw.append([k, t, 2047, ce, ce32])
                    losses.append(ce)
                    other = main_blocks[k][i, t]
                    if ce != other[1+v]:
                        changed_native.append(t)
                    if ce32 != other[3+v]:
                        changed_fp32.append(t)
                if kind == 2 and (m, method, fmt, order) == (2, 2, 0, 0):
                    mismatches = [1] if k == v == 1 else []
                    need(changed_native == changed_fp32 == mismatches, "control repeat")
                    need(diff == delta_l == delta_g == 0, "control repeat streams")
                    need(all(a[3] == main_blocks[k][i, a[1]][1] and
                             a[4] == main_blocks[k][i, a[1]][3] for a in raw if a[0] == k),
                         "agreement of repeated magnitude controls")
                print("repeat vs reference", j, k, "different blocks and first IDs",
                      "native", len(changed_native), changed_native[:8],
                      "FP32", len(changed_fp32), changed_fp32[:8])
                if kind == 3 and m == method == fmt == order == v == 0:
                    need(diff == delta_l == delta_g == 0, "tiny repeated streams")
                    need(changed_native == changed_fp32 == ([135] if k == 0 else []),
                         "loss difference in interrupted replay")
                    need(len(losses) == (166 if k == 0 else 70), "tiny prefix")
                if not finished:
                    print("partial replay", j, i, v, k, "blocks", int(count), "no score")
                    continue
                close(math.exp(mean(losses)), ppl, 3e-6)
                summary.append([k, int(length), int(count), int(missing), ppl, int(params), int(zeros)])
                print("replay", j, i, v, k, ppl)
            need(partial == (kind == 3), "partial status")
        scratch(prefix, "blocks", "split block targets ce ce32", raw, repeat)
        scratch(prefix, "score", "split tokens blocks ignored ppl params zeros", summary, repeat)
        print("trial", j, "kind", kind, "complete reference file matches",
              [key for key in labels if repeat[prefix+key] == repeat[f"{j}/1/{key}"]])
    need(not cross and not common and not act and not gram and not score and not block,
         "replay rows")
    need(allowed == set(repeat), "replay manifest")


if __name__ == "__main__":
    if sys.argv[1:] == ["--methods"]:
        output = csv.writer(sys.stdout, lineterminator="\n")
        output.writerow(METHODS.split())
        output.writerows(compare_methods())
        sys.exit()
    need(len(sys.argv) == 1, "expected no arguments or --methods")
    integrity()
    batch_tests()
    conference()
    coefficients()
    weights()
    interrupted()
    runs()
    omissions()
    check_methods()
    more_scores()
    rechecks()
    fixed_inputs()
    conference_layer()
    print("PASS")
