"""Audit ADD recall on a local copy of cocoxu/simplification (Python 3.10+).

Usage: python3 -I -B check.py /path/to/unzipped/repository
Only the pinned SARI.py is executed. No network, model, or installed packages.
Add --csv for per-row scores instead of JSON. No corpus text in either output.
"""

import csv
import hashlib
import io
import itertools
import json
import math
from contextlib import redirect_stdout
from fractions import Fraction as Q
from pathlib import Path
import sys

REV = "35570464faa28f8f64d75e1c35b6770048e04adc"
EPS = 1e-12
FILES = {
    "SARI.py":
        "9cbdfc4a3f0474c140a14350f9e1d117aed9f2639d4689d518411e06f037b1db",
    "data/turkcorpus/test.8turkers.tok.norm":
        "5a45e4deb23524dbd06fae0bbaf4a547df8c5d982bf4c9867c0f1462ed99ac46",
    "data/turkcorpus/test.8turkers.tok.turk.0":
        "33399612ddb7ec4f0cd798508ea2928a3ab9b2ec3a9e524a4d5a0da44bf1425a",
    "data/turkcorpus/test.8turkers.tok.turk.1":
        "6ea0d23083ce25c7cceb19f4e454ddde7d8b4010243d7af2ab0a96884587e79b",
    "data/turkcorpus/test.8turkers.tok.turk.2":
        "abe871f586783f6e2273557fbc1ed203b06e5a5c2a52da260113c939ce1e79e3",
    "data/turkcorpus/test.8turkers.tok.turk.3":
        "b4387233b14c123c7cef8d15c2ee7c68244fedb10e6e37008c0eed782b98897e",
    "data/turkcorpus/test.8turkers.tok.turk.4":
        "1abf53f4dc075660322be772b40cdd26545902d5a7fa8746a460ea55301dd847",
    "data/turkcorpus/test.8turkers.tok.turk.5":
        "3bbb08c71bbf692a2b7f2b6421a833397f96574fb9d7ff1dfd2c0f52ea0c52d6",
    "data/turkcorpus/test.8turkers.tok.turk.6":
        "d100c0a63c9a01cde27694f18275e760d3f77bcd8b46ab9f6f832e8bc37c4857",
    "data/turkcorpus/test.8turkers.tok.turk.7":
        "e1956804ef69855a83a6c214acd07373533dad31615de0254ec60e3d0dbbedac",
    "data/systemoutputs/bleu30it.test.output.1best":
        "e70b8b27b91a4b7e984d3d1df8e9f759524d2b13769e9762830aa09c5d622b28",
    "data/systemoutputs/glbleu30it.test.output.1best":
        "fc13be48c5a3a530b1f01ddd8d1521d276d903cfcca2c2467d8e260c635668ab",
    "data/systemoutputs/moses.test.output.1rerank":
        "08fa8d4097368018734e575a00ee62579fd4072196f0cae1d06466409a2bb17d",
    "data/systemoutputs/sari30it.test.output.1best":
        "57a71aeb66d861bebf370c10f31671f4dc62bc229da9bd9336b9963a4b9c00e8",
}


def read_inputs(folder):
    content = {}
    for name, expected in FILES.items():
        data = (folder / name).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Different contents: {name}. Check revision {REV}")
        content[name] = data.decode("utf-8")
    source = content.pop("SARI.py")
    tables = {name: s.splitlines() for name, s in content.items()}
    assert all(len(lines) == 359 and all(lines) for lines in tables.values())
    inputs, *refs = [v for k, v in tables.items() if "/turkcorpus/" in k]
    outputs = {Path(k).name.split(".")[0]: v for k, v in tables.items()
               if "/systemoutputs/" in k}
    assert len(refs) == 8 and len(outputs) == 4 and len(set(inputs)) == 359
    return source, inputs, list(zip(*refs)), outputs


def load(source, restrict):
    lines = source.splitlines(keepends=True)
    if restrict:
        # Counterfactual only. Limit the denominator at L94 to output types.
        assert lines[93].lstrip().startswith("addgramcounterall =")
        lines[93] = lines[93].rstrip() + " & set(cgramcounter)\n"
    ns = {"__name__": "restricted" if restrict else "original"}
    exec(compile("".join(lines), "SARI.py", "exec"), ns)
    return ns


def trace_call(module, fn, *args):
    rows = []
    target = module["SARIngram"].__code__

    def on_return(frame, event, result):
        if frame.f_code is target and event == "return":
            local = frame.f_locals
            rows.append((len(local["addgramcountergood"]), len(local["addgramcounter"]),
                         len(local["addgramcounterall"]), local["addscore_recall"], result[2]))

    previous = sys.getprofile()
    try:
        sys.setprofile(on_return)
        value = module[fn](*args)
    finally:
        sys.setprofile(previous)
    return value, rows


def sign(x):
    return int(x > EPS) - int(x < -EPS)


def same(x, y):
    assert abs(x - float(y)) < EPS, (x, y)


def ratio(x, y):
    return Q(x, y) if y else Q(0)


def harmonic(p, r):
    return 2 * p * r / (p + r) if p + r else Q(0)


def types(text, n):
    words = text.lower().split(" ")
    return set(zip(*(words[i:] for i in range(n))))


def counts(src, out, refs, n):
    # Separate implementation using tuples and exact fractions.
    i, o = types(src, n), types(out, n)
    r = set().union(*(types(ref, n) for ref in refs))
    a, b = r - i, o - i
    return len(a & b), len(b), len(a)


def audit(src, out, refs, modules):
    stat = [counts(src, out, refs, n) for n in range(1, 5)]
    values, alt = [], []
    for restrict, module in enumerate(modules):
        score, rows = trace_call(module, "SARIsent", src, out, refs)
        p, r, f = [], [], []
        for (hits, proposed, available), row in zip(stat, rows, strict=True):
            denominator = hits if restrict else available
            assert row[:3] == (hits, proposed, denominator)
            p.append(ratio(hits, proposed))
            r.append(ratio(hits, denominator))
            f.append(harmonic(p[-1], r[-1]))
            same(row[3], r[-1])
            same(row[4], f[-1])
        values.append(score)
        # Sensitivity: change ADD aggregation only, leave KEEP and DEL untouched.
        alt.append(score + float((harmonic(sum(p)/4, sum(r)/4) - sum(f)/4) / 3))
    delta = sum(ratio(2*h, b+h) - ratio(2*h, b+a) for h, b, a in stat) / 12
    same(values[1] - values[0], delta)
    assert sign(values[1] - values[0]) == int(any(0 < h < a for h, _, a in stat))
    return (*values, *alt), stat


def mini(modules):
    result = {}
    for label, out, ref, expected in [
        ("all", "a b c", "a b c", (1, 1)),
        ("partial", "a b", "a b c", (0.5, 1)),
        ("miss", "a d", "a b c", (0, 0)),
        ("empty", "a b", "a", (0, 0)),
    ]:
        audit("a", out, [ref], modules)
        rows = [trace_call(m, "SARIsent", "a", out, [ref])[1][0] for m in modules]
        assert tuple(row[3] for row in rows) == expected
        result[label] = rows
    with redirect_stdout(io.StringIO()) as stream:
        _, toy = trace_call(modules[0], "main")
    assert len(toy) == 12 and [x[3] for x in toy[::4]] == [0.5, 0.5, 0]
    result["main_original_unigrams"] = toy[::4]
    result["main_original_stdout"] = stream.getvalue().splitlines()
    return result


def compare(scores, offset):
    pairs, affected, first, gap = {}, set(), None, []
    for left, right in itertools.combinations(scores, 2):
        tally = dict(flip=0, same_strict=0, tied_both=0, tie_to_strict=0, strict_to_tie=0)
        for ix, (x, y) in enumerate(zip(scores[left], scores[right], strict=True), 1):
            a, b = (x[j]-y[j] for j in (offset, offset+1))
            u, v = sign(a), sign(b)
            if u * v == -1:
                tally["flip"] += 1
                affected.add(ix)
                gap.extend([abs(a), abs(b)])
                if first is None:
                    first = (ix, left, right)
            elif u == v:
                tally["same_strict" if u else "tied_both"] += 1
            else:
                tally["strict_to_tie" if u else "tie_to_strict"] += 1
        assert sum(tally.values()) == 359
        pairs[left + "/" + right] = tally
    return dict(pairs=pairs, totals={k: sum(t[k] for t in pairs.values()) for k in tally},
                unique_inputs_with_flip=len(affected), first_flip=first,
                min_strict_flip_gap=min(gap, default=None))


def mean(seq):
    return math.fsum(seq)/len(seq)


def main(folder):
    source, inputs, refs, outputs = read_inputs(folder)
    modules = [load(source, flag) for flag in (False, True)]
    report = dict(revision=REV, epsilon=EPS, inputs=len(inputs), references=8,
                  trace_columns="hits, proposed, denominator, recall, ADD_F1",
                  mini_order="original, restricted", trace=mini(modules),
                  score_order="original, restricted, ADD_PR_first_original, ADD_PR_first_restricted",
                  files={})
    scores, stats = {}, {}
    for label, lines in outputs.items():
        records = [audit(s, o, r, modules) for s, o, r in zip(inputs, lines, refs, strict=True)]
        scores[label], stats[label] = zip(*records)
        gained = sum(sign(y-x) for x, y, *_ in scores[label])
        report["files"][label] = dict(increased=gained, unchanged=359-gained,
                                      means=[mean(c) for c in zip(*scores[label])])
    report["primary"] = compare(scores, 0)
    # Exploratory, post hoc: the only flipped pair with one hit in <=2
    # proposed unigrams, <=8 reference additions, no other partial match
    # in this output, and an unchanged competing score.
    candidates = []
    for j in range(len(inputs)):
        for a, b in itertools.permutations(outputs, 2):
            x, y = scores[a][j][:2]
            u, v = scores[b][j][:2]
            h, proposed, available = stats[a][j][0]
            if (h == 1 and proposed <= 2 and available <= 8
                    and not any(0 < k < total for k, _, total in stats[a][j][1:])
                    and sign(x-u) == -1 and sign(y-v) == 1 and sign(u-v) == 0):
                candidates.append([j + 1, a, b])
    report["simple_example_candidates"] = candidates
    report["line_338"] = {k: dict(scores=scores[k][337],
                                  hits_proposed_available_n1_to_4=stats[k][337])
                          for k in outputs}
    # Bounds over any 350 rows kept in common. No claim of historical identity.
    by_line = [sum(sign((scores[a][i][0] - scores[b][i][0])) *
                   sign((scores[a][i][1] - scores[b][i][1])) == -1
                   for a, b in itertools.combinations(outputs, 2))
               for i in range(len(inputs))]
    assert sum(by_line) == report["primary"]["totals"]["flip"]
    report["any_350_flip_range"] = [sum(sorted(by_line)[:350]), sum(sorted(by_line)[-350:])]
    bounds = []
    for j in (0, 1):
        diffs = sorted(a[j] - b[j] for a, b in zip(scores["glbleu30it"], scores["moses"]))
        bounds.append([mean(diffs[:350]), mean(diffs[-350:])])
    report["any_350_glbleu30it_minus_moses_mean_range"] = bounds
    # A file-order plausibility check, not a certificate of row identity.
    def overlap(s, t):
        a, b = types(s, 1), types(t, 1)
        return len(a & b) / len(a | b)
    audit_columns = list(zip(*refs)) + list(outputs.values())
    report["mean_type_jaccard_matched_vs_next"] = [
        [mean([overlap(s, t) for s, t in zip(inputs, column)]),
         mean([overlap(s, t) for s, t in zip(inputs, column[1:] + column[:1])])]
        for column in audit_columns]
    report["num_outputs_equal_input"] = {
        k: sum(s.lower() == t.lower() for s, t in zip(inputs, col))
        for k, col in outputs.items()}
    report["alternate_ADD_aggregation"] = compare(scores, 2)
    if report["primary"]["first_flip"]:
        line, l, r = report["primary"]["first_flip"]
        report["example"] = {tag: dict(line=line, scores=scores[tag][line-1],
                                      hits_proposed_available_n1_to_4=stats[tag][line-1])
                             for tag in (l, r)}
    if len(sys.argv) == 3:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(["line"] + [k+"_"+label for k in scores
                                     for label in ("original", "restricted")] + ["flips"])
        for j, count in enumerate(by_line):
            writer.writerow([j+1] + [f"{v:.12f}" for k in scores for v in scores[k][j][:2]]
                            + [count])
    else:
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    if sys.argv[2:] not in ([], ["--csv"]) or len(sys.argv) < 2 or not __debug__:
        raise SystemExit("Run python3 -I -B check.py PATH_TO_REPOSITORY [--csv] without -O")
    main(Path(sys.argv[1]))
