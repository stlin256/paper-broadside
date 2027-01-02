"""Consolidate a list of matched Wanda runs, keeping the packed bits private."""
from pathlib import Path
from hashlib import sha256
from math import exp, fsum, isclose, isfinite
import argparse
import csv
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from wanda_source import check


def rows(p):
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write(out, key, names, data):
    with (out / (key + ".csv")).open("x", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(names.split())
        writer.writerows(data)


def hashes(p):
    h = {}
    for line in p.read_text().splitlines():
        digest, name = line.split()
        check(len(digest) == 64 and name not in h, "digest")
        h[name] = digest
    return h


def group(h, keys):
    dig = sha256()
    for key in keys:
        dig.update(bytes.fromhex(h[key]))
    return dig.hexdigest()


def packed(root, key, size, digest, unpack):
    data = (root / (key + ".bits")).read_bytes()
    check(len(data)*8 == size, "bits per matrix")
    if unpack:
        # Original mask hashes cover one byte per bool, unlike zero-pattern hashes.
        import numpy as np
        raw = np.unpackbits(np.frombuffer(data, dtype="uint8"))
    else:
        raw = data
    check(sha256(raw).hexdigest() == digest, "bitset")
    return int.from_bytes(data, "big")


def counts(roots, hs, k, size, expected):
    x, y = (packed(root, k, size, h[k], k.endswith("mask")) for root, h in zip(roots, hs))
    a, b = x.bit_count(), y.bit_count()
    check([a, b] == expected, "popcount")
    return (a, b, (x ^ y).bit_count()), (x, y)


def by_matrix(roots, hs, method, layers, overlap=False):
    records = [rows(p / "matrices.csv") for p in roots]
    n = 0 if method == 4 else 7*layers
    if overlap:
        # A stopped run on the first side may have only a prefix, e.g. 122/224.
        check(len(records[0]) <= n and len(records[1]) == n, "overlap")
        n = len(records[0])
    else:
        check(all(len(r) == n for r in records), "matrix count")
    seq = method in (0, 2)
    for i in range(n):
        a, b = [r[i] for r in records]
        for key in ("id", "rows", "cols", "n"):
            check(a[key] == b[key], key)
        check(int(a["id"]) == i and int(a["n"]) == 128, "calibration")
        height, width = int(a["rows"]), int(a["cols"])
        size = height*width
        prefix = str(i) + "-"
        z, zeros = counts(roots, hs, prefix+"zeros", size, [int(x["zeros"]) for x in (a, b)])
        expected = [int(x["original_mask_count"]) for x in (a, b)]
        if seq:
            masks, choices = counts(roots, hs, prefix+"mask", size, expected)
            check(all(m & bits == m for m, bits in zip(choices, zeros)),
                  "every marked weight is zero after the update")
        else:
            check(expected == [-1, -1], "unexpected mask")
            masks = (-1, -1, -1)

        def same(k):
            return int(hs[0][prefix+k] == hs[1][prefix+k])

        check(same("before") and (overlap or i >= 7 or same("H")), "pairing")
        check(same("zeros") == (z[2] == 0), "zeros")
        if seq:
            check(same("mask") == (masks[2] == 0), "mask")
        errors = [float(x["max_eq_error"]) for x in (a, b)]
        yield [i, height, width, *z, *masks, *errors, same("H"), same("scale"), same("after")]


def diagnostics(roots, layers, method):
    for folder in roots:
        calls = rows(folder / "layers.csv")
        all_ids = {(int(x["layer"]), int(x["call"])) for x in calls}
        check(all_ids == {(l, n) for l in range(layers) for n in range(1, 257)}, "activations")
        check(len(calls) == len(all_ids) and all(int(x["nonfinite"]) == 0 and
              isfinite(float(x["maximum"])) for x in calls), "nonfinite activations")
        h = rows(folder / "grams.csv")
        check(len(h) == (0 if method == 4 else layers*7), "gram count")
        check(all(int(x["id"]) == i and int(x["inputs_bad"]) == 0 and
                  int(x["entries_bad"]) == 0 for i, x in enumerate(h)), "nonfinite statistics")
        yield max(float(x["maximum"]) for x in calls)


def reversed_inputs(base, out, cells):
    ids = {(model, method, fmt, q): i for i, model, method, fmt, q in cells}
    contrasts = []
    for rev, model, method, fmt, order in cells:
        if order != 1:
            continue
        check(method == 0 and fmt == 0, "order control: 50 percent sequential")
        fwd = ids[model, method, fmt, 0]
        depth = 32 if model in (1, 3) else 22
        for v in range(2):
            roots = [base / f"{model}-{method}-{fmt}-{v}-{q}" for q in (0, 1)]
            stream = [hashes(r / "streams.sha256") for r in roots]
            a, b = stream
            for t in range(128):
                check(a[f"cal-{t}"] == b[f"cal-{127-t}"], "same windows, reversed")
            for key in ("test", "validation"):
                check(a[key] == b[key], "evaluation data")
            stats = [rows(root / "matrices.csv") for root in roots]
            for k in range(depth * 7):
                label = f"{k}-"
                check(a[label+"before"] == b[label+"before"], "initial weights")
                row = [s[k] for s in stats]
                size = int(row[0]["rows"]) * int(row[0]["cols"])
                xors = []
                for tag, col in [("zeros", "zeros"), ("mask", "original_mask_count")]:
                    expected = [int(r[col]) for r in row]
                    (_, _, xor), _ = counts(roots, stream, label + tag, size, expected)
                    check((a[label+tag] == b[label+tag]) == (xor == 0), tag)
                    xors.append(xor)
                same = [int(a[label+t] == b[label+t]) for t in ("H", "scale", "after")]
                contrasts.append([fwd, rev, v, k, *xors, *same])
    if contrasts:
        write(out, "orders", "forward reverse version matrix xor mask_xor same_H same_scale "
              "same_output", contrasts)


def omit_blocks(out, cells, tables):
    output = []
    for i, model, r, fmt, order in cells:
        if r == 4:
            continue
        for split in (0, 1):
            obs = [(a, b) for key, block, targets, a, b, _, __ in tables[split] if key == i]
            n = len(obs)
            check(n > 1, "one-block omission")
            total_a, total_b = map(fsum, zip(*obs))
            values = [exp((total_b-b)/(n-1))-exp((total_a-a)/(n-1)) for a, b in obs]
            lo, hi = min(values), max(values)
            output.append([i, split, n, values.index(lo), format(lo, ".16e"),
                           values.index(hi), format(hi, ".16e"), sum(x < 0 for x in values),
                           sum(x == 0 for x in values), sum(x > 0 for x in values)])
    if output:
        write(out, "omit_block", "cell split blocks min_id minimum max_id maximum "
              "negative tied positive", output)


def by_seed(out, stem, names, records, cells):
    # Limit each CSV to what the submission reader can display in full.
    second = {i for i, m, r, s, q in cells if q == 2}
    for suffix in ("", "_seed1"):
        subset = [x for x in records if (x[0] in second) == bool(suffix)]
        if subset:
            write(out, stem + suffix, names, subset)


def more_scores(base, out, cells):
    blocks = [[], []]
    scores = []
    digests = []
    for i, model, method, fmt, order in cells:
        if model != 1 or not (method in (2, 4) or order in (1, 2)):
            continue
        for v in range(1 if method == 4 else 2):
            root = base / f"{model}-{method}-{fmt}-{v}-{order}"
            prefix = f"{i}/{v}/"
            stream = hashes(root / "streams.sha256")
            again = hashes(root / "again.sha256")
            extra = rows(root / "again_blocks.csv")
            original = rows(root / "blocks.csv")
            summary = rows(root / "again_scores.csv")
            check(len(summary) == 4 and len(extra) == 2*len(original), "repeat lengths")
            for name in ("again.sha256", "again_blocks.csv", "again_scores.csv"):
                digests.append(sha256((root / name).read_bytes()).hexdigest()+"  "+prefix+name)
            digests.extend(h+"  "+prefix+tag for tag, h in again.items())
            for turn in (1, 2):
                check(again[f"{turn}/model"] == again["0/model"], "model digest")
                for split, label in enumerate(("test", "validation")):
                    check(again[f"{turn}/{label}"] == stream[label], "split digest")
                    subset = [a for a in extra if (int(a["read"]), int(a["split"])) == (turn, split)]
                    peer = [a for a in original if int(a["split"]) == split]
                    changes = [0, 0]
                    for j, (a, b) in enumerate(zip(subset, peer, strict=True)):
                        check(int(a["block"]) == j == int(b["block"]), "block ID")
                        check(int(a["targets"]) == 2047 == int(b["targets"]), "count")
                        for col, field in enumerate(("ce", "ce32")):
                            changes[col] += float(a[field]) != float(b[field])
                        blocks[split].append([i, v, turn, j, 2047, a["ce"], a["ce32"]])
                    s = summary[(turn-1)*2+split]
                    check([int(s[k]) for k in ("read", "split", "blocks")] ==
                          [turn, split, len(subset)], "rescore")
                    scores.append([i, v, *s.values(), *changes])
    if scores:
        for split, items in enumerate(blocks):
            by_seed(out, f"again{split}", "cell version read block targets ce ce32", items, cells)
        write(out, "readouts", "cell version read split blocks ppl bad bad32 changed changed32", scores)
        (out / "readouts.sha256").write_text("\n".join(digests)+"\n", encoding="ascii")


def harvest(base, out, cells):
    out.mkdir(parents=True, exist_ok=False)
    windows = hashes(HERE / "windows.sha256")
    per_block, per_matrix, runs, scores, totals, all_hashes = {}, {}, [], [], [], []
    ids = set()
    for ident, model, method, fmt, order in cells:
        check(ident not in ids and ident >= 0, "unique run ID")
        ids.add(ident)
        check(model in (0, 1, 2) and method in range(5) and fmt in range(4) and
              order in (0, 1, 2) and (order != 2 or model == 1), "experiment")
        tokenizer = 1 if model == 1 else 0
        layers = 32 if model == 1 else 22
        roots = [base / f"{model}-{method}-{fmt}-{v}-{order}" for v in (0, 1)]
        if method == 4:
            # The unmodified no-update run is shown once. No AblateGPT calls occur.
            roots[1] = roots[0]
        for root in roots:
            check((root / "complete").is_file(), str(root))
        hs = [hashes(root / "streams.sha256") for root in roots]
        check(hs[0].keys() == hs[1].keys(), "paired streams")
        m_ids = range(0 if method == 4 else layers*7)
        for v, (root, h) in enumerate(zip(roots, hs)):
            prefix = f"{ident}/{v}/"
            for k in ["test", "validation"] + [f"cal-{i}" for i in range(128)]:
                want = k
                if k.startswith("cal-"):
                    if order == 1:
                        want = "cal-" + str(127-int(k[4:]))
                    elif order == 2:
                        want = "cal1-" + k[4:]
                check(h[k] == windows[f"{tokenizer}/{want}"], k)
            tags = {"cal": [f"cal-{i}" for i in range(128)], "test": ["test"],
                    "validation": ["validation"]}
            if method != 4:
                for which in ("H", "scale", "before", "after", "zeros", "mask"):
                    if which != "mask" or method in (0, 2):
                        tags[which] = [f"{i}-{which}" for i in m_ids]
                tags["initial-H"] = [f"{i}-H" for i in range(7)]
                if ident in (1, 3, 5, 7, 14):
                    for tag in ("mask", "scale", "before", "zeros", "after"):
                        tags["initial-"+tag] = [f"{i}-{tag}" for i in range(7)]
            check(set(h) == {key for pack in tags.values() for key in pack}, "digest inventory")
            for tag, keys in tags.items():
                all_hashes.append(group(h, keys) + "  " + prefix + tag)
            for name in ("streams.sha256", "matrices.csv", "score.csv", "blocks.csv",
                         "layers.csv", "grams.csv"):
                all_hashes.append(sha256((root/name).read_bytes()).hexdigest()+"  "+prefix+name)
        peaks = list(diagnostics(roots, layers, method))
        runs.append([ident, model, method, fmt, order, layers, 128, 2048, *peaks,
                     int(order == 2), int(order == 1)])
        matrices = list(by_matrix(roots, hs, method, layers))
        per_matrix.setdefault(model, []).extend([[ident, *x] for x in matrices])
        runscores = [rows(root / "score.csv") for root in roots]
        losses = [rows(root / "blocks.csv") for root in roots]
        check(all(len(x) == 2 for x in runscores), "splits")
        params = int(runscores[0][0]["params"])
        zeros = [int(x[0]["zeros"]) for x in runscores]
        if matrices:
            check(params == sum(x[1]*x[2] for x in matrices), "parameter count")
            check(zeros == [sum(x[j] for x in matrices) for j in (3, 4)], "zero count")
            xor = sum(x[5] for x in matrices)
            flip = sum(x[8] for x in matrices) if method in (0, 2) else -1
            same_h, same_scale, same_out = [sum(x[j] for x in matrices) for j in (11, 12, 13)]
        else:
            xor = flip = same_h = same_scale = same_out = -1
        if matrices:
            first = matrices[:7]
            first_weights = sum(x[1]*x[2] for x in first)
            first_xor = sum(x[5] for x in first)
            first_mask = sum(x[8] for x in first) if method in (0, 2) else -1
        else:
            first_weights = first_xor = first_mask = -1
        totals.append([ident, params, *zeros, xor, flip, same_h, same_scale, same_out,
                       first_weights, first_xor, first_mask])
        for split in (0, 1):
            a, b = [x[split] for x in runscores]
            check(all(a[k] == b[k] for k in ("tokens", "blocks", "ignored")), "split size")
            n = int(a["blocks"])
            pp, pp32 = [], []
            arrays = []
            for v, score in enumerate((a, b)):
                check(int(score["split"]) == split and int(score["params"]) == params and
                      int(score["zeros"]) == zeros[v], "score columns")
                chunk = [x for x in losses[v] if int(x["split"]) == split]
                check(len(chunk) == n and all(int(x["block"]) == j and int(x["targets"]) == 2047
                      for j, x in enumerate(chunk)), "targets")
                ce = [(float(x["ce"]), float(x["ce32"])) for x in chunk]
                arrays.append(ce)
                p = float(score["ppl"])
                check(isclose(p, exp(fsum(x for x, _ in ce)/n), rel_tol=3e-6), "loss check")
                pp.append(p)
                pp32.append(exp(fsum(y for _, y in ce)/n))
            for j, (x, y) in enumerate(zip(*arrays)):
                per_block.setdefault(split, []).append([ident, j, 2047, x[0], y[0], x[1], y[1]])
            scores.append([ident, split, n, n*2047, *pp, pp[1]-pp[0], *pp32,
                           pp32[1]-pp32[0], sum(y[0] < x[0] for x, y in zip(*arrays))])
        check(all(len(x) == sum(int(r["blocks"]) for r in runscores[0]) for x in losses),
              "all blocks")
        print("checked", ident, params, xor, flush=True)
    reversed_inputs(base, out, cells)
    omit_blocks(out, cells, per_block)
    more_scores(base, out, cells)
    write(out, "cells", "cell model method format order layers sequences length peak0 peak1 seed reverse", runs)
    write(out, "scores", "cell split blocks targets base equal delta base32 equal32 delta32 lower", scores)
    write(out, "counts", "cell weights z0 z1 xor mask_xor same_H same_scale same_output "
          "first_weights first_xor first_mask", totals)
    for split, values in per_block.items():
        write(out, f"blocks{split}", "cell block targets ce0 ce1 ce32_0 ce32_1", values)
    for model, values in per_matrix.items():
        if values:
            by_seed(out, f"matrices{model}", "cell matrix rows cols z0 z1 xor m0 m1 mask_xor "
                    "error0 error1 same_H same_scale same_output", values, cells)
    (out / "streams.sha256").write_text("\n".join(all_hashes) + "\n", encoding="utf-8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--cells", type=Path, default=HERE / "cells.csv")
    args = cli.parse_args()
    harvest(args.base, args.out,
            [tuple(int(x[k]) for k in ("cell", "model", "method", "format", "order"))
             for x in rows(args.cells)])
