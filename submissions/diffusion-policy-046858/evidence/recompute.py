"""Offline audit for PIR-2026-000086. Python 3.9+ standard library, no network.

By default, start from the derived CSVs. Optional --lift verifies the card
against a local copy of the four image Lift / LSTM-GMM logs in sources.csv.
Optional --metrics checks all 64 original summary logs against the extracts.
"""
from collections import defaultdict
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path
import argparse
import csv
import hashlib
import json
import math

HERE = Path(__file__).resolve().parent
PH = tuple(p + str(i) for p in "SV" for i in (1, 3, 5, 7, 9, 10))
MAIN = PH + ("B2", "K3", "K4")
VARY = ("S5", "S9", "V1", "V7", "V9", "K3")
LOW, HIGH = F("0.468575"), F("0.468585")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(name):
    with (HERE / (name + ".csv")).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def subsets(keys):
    return [s for n in range(1, len(keys) + 1) for s in combinations(keys, n)]


COLUMNS = [PH + b + k for b in subsets(("B1", "B2"))
           for k in subsets(("K1", "K2", "K3", "K4"))]


def gain(pair):
    b, d = pair
    check(0 < b <= 1 and 0 <= d <= 1, pair)
    return d / b - 1


def mean(scores, keys=MAIN):
    return sum(gain(scores[k]) for k in keys) / len(keys)


def hit(x):
    return LOW <= x < HIGH


def pct(x):
    return f"{float(100*x):.10f}%"


def rounds_to(x, printed):
    return F(printed) - F(".005") <= x < F(printed) + F(".005")


def direct_check():
    # These are the per-column maxima from each protocol, not raw model logs.
    groups = defaultdict(dict)
    for r in read("direct"):
        group = groups[r["rule"], r["cutoff"]]
        check(r["key"] not in group, "duplicate direct cell")
        group[r["key"]] = F(r["b"]), F(r["d"])
    check(len(groups) == 20 and len(COLUMNS) == 45, "protocol count")
    matches = 0
    unique, distances = set(), []
    for (rule, cut), scores in groups.items():
        check(set(scores) == set(COLUMNS[-1]), (rule, cut))
        unique.add(tuple(scores[k] for k in COLUMNS[-1]))
        for cols in COLUMNS:
            value = mean(scores, cols)
            matches += hit(value)
            distances.append((abs(value-F("0.46858")), value, rule, cut, cols[12:]))
        if cut in ("row_before", "all_state4500_image2950", "row_at"):
            print(rule, cut, "18:", pct(mean(scores, COLUMNS[-1])), "15:", pct(mean(scores)))
    print("Direct hits (20 x 45):", matches)
    check(matches == 0 and len(unique) == 14, "direct search")
    _, nearest, rule, cut, extra = min(distances)
    print("Distinct score sets:", len(unique), "nearest:", rule, cut, *extra, pct(nearest))
    check(round(float(nearest), 9) == .468674784, "nearest result")


def inspect_points(cols, sources):
    # One training row has ten observation points. A count, unlike a Push-T
    # score, must first be divided by the number of trials per evaluation.
    rows = defaultdict(dict)
    for r in read("checkpoints"):
        k, side, m = r["key"], r["side"], r["model"]
        through, train = int(r["through"]), int(r["train"])
        check((k, m, f"train_{train}") in sources, (k, m, train))
        check(m in cols[k][side+"_model"].split(), (k, side, m))
        ep = tuple(map(int, r["epochs"].split()))
        v = list(map(F, r["values"].split()))
        check(len(ep) == len(v) == 10 and ep == tuple(sorted(set(ep))) and
              all(0 <= n <= through and n % 50 == 0 for n in ep), (k, m, ep))
        if k in ("V10", "S10"):
            check(r["per_eval"] == "score", k)
            per = 1
        else:
            per = int(r["per_eval"])
            check(per == (22 if k in PH else 50) and all(x.denominator == 1 for x in v), k)
        check(all(0 <= x <= per for x in v), k)
        check(max(v) <= F(r["peak"]) <= per, ("peak", k, m))
        g = rows[k, side, m, through, r["role"]]
        check(train not in g, "duplicate training row")
        g[train] = (ep, v, per, r)

    observed, linked, leaders, lift = defaultdict(dict), set(), defaultdict(list), {}
    for (k, side, m, end, role), g in rows.items():
        check(set(g) == {0, 1, 2}, (k, end))
        check(len({item["summary_label"] for ep, v, per, item in g.values()}) == 1, (k, end))
        val = sum(sum(v)/per for _, v, per, _ in g.values()) / 30
        check(rounds_to(val, cols[k][side+"_printed"]), (k, end, val))
        if k in PH:
            peak = sum(F(item["peak"])/per for ep, v, per, item in g.values()) / 3
            pos = cols[k][side+"_model"].split().index(m)
            check(rounds_to(peak, cols[k][side+"_peak"].split()[pos]), (k, m, peak))
        if role == "A":
            leaders[k, side].append(val)
        if k == "V1" and m == "LSTM" and role in ("card", "A"):
            totals = [int(sum(g[j][1])) for j in range(3)]
            lift[end] = g
            print("Lift:", end, totals, "sum", sum(totals), "/ 660")
        if k in VARY + ("B2",) and side == ("d" if k in ("S5","S9","B2") else "b"):
            den = 660 if k in PH else 1500
            num = int(val * den)
            if role == "card":
                continue
            check(num not in observed[k], ("duplicate representative", k, num))
            observed[k][num] = end
            if k in ("K3", "B2"):
                other = {p: F(sum(int(g[j][3]["same_run_p"+p]) for j in range(3)), 1500)
                         for p in ("124" if k == "K3" else "1")}
                if k == "K3":
                    if all(rounds_to(other[p], value) for p, value in
                           zip("124", ("1.00", ".90", ".34"))):
                        linked.add(num)
                else:
                    check(end >= 4500 and rounds_to(other["1"], ".99"), "Block p1")

    check(set(lift) == {750, 2350}, "Lift endpoints")
    for end, expected in ((750, [205, 216, 215]), (2350, [205, 213, 218])):
        check([sum(lift[end][j][1]) for j in range(3)] == expected, ("Lift counts", end))
    for j in range(3):
        check(set(lift[750][j][0]).isdisjoint(lift[2350][j][0]), "overlap")
    for k in MAIN:
        for side in "bd":
            if cols[k][side+"_source"] == "cited":
                check(cols[k][side+"_A"] == cols[k][side+"_printed"], k)
                continue
            vals = leaders[k, side]
            check(len(vals) == len(cols[k][side+"_model"].split()), (k, side))
            check(abs(max(vals)-F(cols[k][side+"_A"])) < F("1e-12"), (k, side))
    check(linked == {1104}, "Kitchen linkage")
    check(len(observed["B2"]) == 10 and observed["B2"][1405] == 4500, "Block endpoints")
    return observed, linked, lift


def enumerate_counts(cols, observed, linked):
    # Only within the stated assumptions. Compare to the *rounding interval*.
    options = {}
    for k, row in cols.items():
        for side in "bd":
            if row[side+"_fixed"]:
                options[k, side] = [F(row[side+"_fixed"])]
                if k in MAIN:
                    check(row[side+"_fixed"] == row[side+"_A"], k)
            else:
                check(k in VARY, k)
                den = 660 if k in PH else 1500
                options[k, side] = [F(x, den) for x in range(den+1)
                                    if rounds_to(F(x, den), row[side+"_printed"])]
    possible = []
    for keys in COLUMNS:
        lo = sum(min(options[k,"d"])/max(options[k,"b"])-1 for k in keys)/len(keys)
        hi = sum(max(options[k,"d"])/min(options[k,"b"])-1 for k in keys)/len(keys)
        if lo < HIGH and hi >= LOW:
            possible.append(keys)
    check(possible == [MAIN], "conditional column sets")
    print("Conditional column sets:", len(possible), "of 45. Extras:", *MAIN[12:])
    # Convert the contributions to integers on a common grid to avoid rounding.
    fixed = sum(gain((options[k,"b"][0], options[k,"d"][0])) for k in MAIN if k not in VARY)
    terms = []
    for k in VARY:
        den = 660 if k in PH else 1500
        terms.append([(int((d if k in ("S5","S9") else b)*den), d/b-1)
                      for b, d in product(options[k,"b"], options[k,"d"])])
    lo, hi = LOW*len(MAIN)-fixed, HIGH*len(MAIN)-fixed
    scale = math.lcm(lo.denominator, hi.denominator,
                     *(v.denominator for t in terms for n, v in t))
    lower, upper = int(lo*scale), int(hi*scale)
    totals = [0, 0, 0, 0]
    grid = [[(n, int(x*scale)) for n, x in t] for t in terms]
    for combo in product(*grid):
        totals[0] += 1
        if lower <= sum(x for _, x in combo) < upper:
            totals[1] += 1
            if all(n in observed[k] for k, (n, _) in zip(VARY, combo)):
                totals[2] += 1
                if combo[-1][0] in linked:
                    totals[3] += 1
    print("Combinations / round / observed / linked:", *totals)
    check(totals == [185220, 291, 4, 1], totals)


def examples(cols, observed, linked):
    base = {k: [F(cols[k][s+"_A"]) for s in "bd"] for k in MAIN}
    for k, pair in base.items():
        check(f"{float(100*gain(pair)):.8f}" == cols[k]["gain_A_pct"], (k, "contribution"))
    print("A, sum of 15 relative gains:", f"{float(mean(base)*len(MAIN)):.12f}")
    print("A, mean relative gain:", f"{float(mean(base)):.12f}")
    updated = {k: [max(base[k][i], F(cols[k][s+"_next_score"] or "0"))
                   for i, s in enumerate("bd")] for k in MAIN}
    changes = [k for k in MAIN if base[k] != updated[k]]
    check(changes == ["S3","S7"], changes)
    check(pct(mean(updated)) == "46.9559824178%", "reselection")
    print("With other public scores:", *changes, pct(mean(updated)))
    valid = {}
    names = ("B2",) + VARY
    options = [sorted(linked if k=="K3" else observed[k]) for k in names]
    for counts in product(*options):
        scores = {k: list(v) for k, v in base.items()}
        for k, n in zip(names, counts):
            side = 1 if k in ("S5","S9","B2") else 0
            scores[k][side] = F(n, 660 if k in PH else 1500)
        value = mean(scores)
        if hit(value):
            valid[counts] = value
    check(len(valid) == 4, "extended search")
    for r in read("examples"):
        counts = tuple(int(r[k+"_count"]) for k in names)
        for k, n in zip(names, counts):
            check(int(r[k+"_through"]) == observed[k][n], k)
        value = valid.pop(counts)
        check(pct(value)[:-1] == r["mean_pct"], r["example"])
        if r["example"] == "A":
            check(value == mean(base), "example A")
        print(r["example"], pct(value), "-> 0.46858")
    check(not valid, "missing examples")


def raw_lift(root, manifest, lift):
    # No download. Digests are for the uncompressed files.
    logs = {}
    for part in ("metrics","train_0","train_1","train_2"):
        meta = manifest["V1","LSTM",part]
        path = root / (part + ".txt")
        check(path.stat().st_size == int(meta["bytes"]), part)
        data = path.read_bytes()
        check(hashlib.sha256(data).hexdigest() == meta["sha256"], part)
        logs[part] = [json.loads(line) for line in data.splitlines()
                      if part == "metrics" or b'"test/mean_score"' in line]
    # A control followed by the first one-checkpoint disagreement on Lift.
    for end, target in ((500, (623, 623)), (550, (624, 630))):
        totals = [0, 0]
        swaps = []
        for i in range(3):
            rows = [r for r in logs[f"train_{i}"] if r["epoch"] <= end]
            last, low = rows[-10:], sorted(rows, key=lambda r: r["train_loss"])[:10]
            for j, subset in enumerate((last, low)):
                for r in subset:
                    v = [x for k, x in r.items() if k.startswith("test/sim_max_reward_")]
                    check(len(v) == 22 and all(x in (0, 1) for x in v), "Lift control")
                    totals[j] += sum(v)
                    if r not in (low if j == 0 else last):
                        swaps.append((i, r["epoch"], sum(v)))
        check(tuple(totals) == target, (end, totals))
        check(swaps == ([] if end == 500 else [(0, 450, 15), (0, 50, 21)]), swaps)
        ref, = [r for r in logs["metrics"] if r["epoch"] == end]
        check(abs(ref["k_min_train_loss/test_mean_score"]-totals[1]/660) < 1e-12, end)
        print("Lift control at", end, "last10 and lowest-loss counts:", *totals)
    for end, group in lift.items():
        for i in range(3):
            rows = [r for r in logs[f"train_{i}"] if r["epoch"] <= end]
            chosen = sorted(sorted(rows, key=lambda r: r["train_loss"])[:10],
                            key=lambda r: r["epoch"])
            check(tuple(q["epoch"] for q in chosen) == group[i][0], (end, i))
            for q, n in zip(chosen, group[i][1]):
                values = [v for k,v in q.items() if k.startswith("test/sim_max_reward_")]
                check(len(values) == 22 and all(v in (0,1) for v in values) and
                      sum(values) == n and abs(q["test/mean_score"] - float(n/22)) < 1e-12, (end, i))
        ref, = [r for r in logs["metrics"] if r["epoch"] == end]
        check(abs(ref["k_min_train_loss/test_mean_score"]-636/660) < 1e-12, end)
    print("Lift: all four source files, both selections and the 60 counts match.")


def endpoint(records, k, cut):
    """An epoch label and a zero-based evaluation index can differ."""
    cap = 3000 if k.startswith("V") else 4500
    if cut == "all_state4500_image2950":
        cut = "row_before" if k.startswith("V") else "row_at"
    if cut in ("state4450_image2950", "state4500_image2950"):
        cut = "before" if k == "V10" or (k == "S10" and cut.startswith("state4450")) else "at"
    if cut == "at":
        return next((r for r in records if r["label"] >= cap), records[-1])
    if cut in ("floor", "before"):
        return next(r for r in reversed(records) if r["label"] < cap + int(cut == "floor"))
    if cut in ("row_before", "row_at"):
        return records[min(len(records)-1, cap//50-int(cut == "row_before"))]
    if cut == "nearest":
        return min(records, key=lambda r: abs(r["label"]-cap))
    check(cut == "end", cut)
    return records[-1]


def raw_metrics(root, cols, observed, linked):
    """Recheck 20 strategies, the reference rows, and six sets of counts."""
    data = defaultdict(dict)
    for meta in read("sources"):
        if meta["part"] != "metrics":
            continue
        keys, m = meta["keys"].split(), meta["model"]
        check(keys[0] in cols and m in ("LSTM", "BeT", "IBC", "DP-T", "DP-C"), keys)
        path = root / (keys[0]+"_"+m) / "metrics.txt"
        check(path.stat().st_size == int(meta["bytes"]), path)
        blob = path.read_bytes()
        check(hashlib.sha256(blob).hexdigest() == meta["sha256"], path)
        log = [json.loads(x) for x in blob.splitlines()]
        for k in keys:
            field = {"B": "test_p"+k[1:], "K": "test_p_"+k[1:]}.get(k[0], "test_mean_score")
            values, records = [], []
            for r in log:
                values.append(r["last/"+field])
                records.append(dict(label=r["epoch"], peak=r["max/"+field],
                                    last10=math.fsum(values[-10:])/10,
                                    k_min_train_loss=r["k_min_train_loss/"+field]))
            data[k][m] = records
    check(sum(map(len, data.values())) == 84, "method count")

    def score(k, m, rule, cut):
        if m in ("IBC", "BeT") and k[0] in "BK":
            return F(cols[k]["cited_"+m]), "cited"
        row = endpoint(data[k][m], k, cut)
        value = row[rule]
        if k in ("S10", "V10"):
            return F(str(value)), str(row["label"])
        den = 660 if k in PH else 1500
        check(abs(value*den-round(value*den)) < 1e-8, (k, m, cut))
        return F(round(value*den), den), str(row["label"])

    for r in read("direct"):
        k = r["key"]
        for side, models in (("b", ("LSTM", "IBC", "BeT")), ("d", ("DP-C", "DP-T"))):
            ref = {m: score(k, m, r["rule"], r["cutoff"]) for m in models if m in data[k]}
            top = max(x for x, label in ref.values())
            winners = {m: label for m, (x, label) in ref.items() if x == top}
            listed = dict(zip(r[side+"_model"].split(), r[side+"_label"].split()))
            check(winners == listed and abs(top-F(r[side])) < F("1e-12"), (r, winners))

    rule, cut = "k_min_train_loss", "state4500_image2950"
    for rec in read("checkpoints"):
        if rec["summary_label"]:
            label = data[rec["key"]][rec["model"]][int(rec["through"])//50]["label"]
            check(label == int(rec["summary_label"]), ("label", rec["key"], label))
    for k, col in cols.items():
        for side in "bd":
            if col[side+"_source"] == "cited":
                continue
            leaders = col[side+"_model"].split()
            peaks = col[side+"_peak"].split()
            matching = []
            for pos, m in enumerate(leaders):
                def fits(r):
                    return (abs(r[rule]-float(col[side+"_printed"])) < .005 and
                            (not peaks or abs(r["peak"]-float(peaks[pos])) < .005))

                if fits(endpoint(data[k][m], k, cut)):
                    matching.append(score(k, m, rule, cut)[0])
                if col[side+"_source"] == "unknown":
                    den = 660 if k in PH else 1500
                    matches = {i: round(r[rule]*den) for i, r in enumerate(data[k][m])
                               if i >= 9 and fits(r)}
                    check(set(matches.values()) == set(observed[k]), (k, "counts"))
                    for n, end in observed[k].items():
                        check(matches[end//50] == n, (k, end, n))
                    if k == "K3":
                        same = {n for i, n in matches.items()
                                if all(abs(data["K"+p][m][i][rule]-v) < .005
                                       for p, v in zip("124", (1., .90, .34)))}
                        check(same == linked, "cross-metric check")
            if len(matching) == len(leaders):
                check(col[side+"_source"] == "compatible" and
                      max(matching) == F(col[side+"_fixed"]), (k, side))
            else:
                check(col[side+"_source"] == "unknown", (k, side))
            others = [score(k, m, rule, cut)[0] for m in data[k]
                      if m.startswith("DP-") == (side == "d") and m not in leaders]
            check(max(others, default=0) == F(col[side+"_next_score"] or "0"), (k, side))
    print("64 summary files: 360 pairs, reference scores and six count sets match.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--lift", type=Path, help="directory with metrics.txt and train_0.txt ... train_2.txt")
    cli.add_argument("--metrics", type=Path, help="root containing the 64 metrics paths in sources.csv")
    args = cli.parse_args()
    cols = {r["key"]: r for r in read("columns")}
    sources = read("sources")
    check(len({r["url"] for r in sources}) == len(sources) == 169, "source count")
    check(sum(r["part"] == "metrics" for r in sources) == 64, "metrics count")
    manifest = {(k, r["model"], r["part"]):r for r in sources for k in r["keys"].split()}
    printed = {k:(F(r["b_printed"]), F(r["d_printed"])) for k,r in cols.items()}
    print("Printed: 18:", pct(mean(printed, COLUMNS[-1])), "15:", pct(mean(printed)))
    direct_check()
    observed, linked, lift = inspect_points(cols, manifest)
    enumerate_counts(cols, observed, linked)
    examples(cols, observed, linked)
    if args.metrics:
        raw_metrics(args.metrics, cols, observed, linked)
    if args.lift:
        raw_lift(args.lift, manifest, lift)


if __name__ == "__main__":
    main()
