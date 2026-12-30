"""Diffusion Policy v5, PIR-2026-000091. Python 3.10+, standard library, read-only.

Run python3 -I -B verify.py next to the five CSVs. Optional local inputs:
  --paper FILE                  v5 source archive (only three TeX files are read)
  --metrics DIR                 100 RUN_metrics.txt and 100 RUN_config.txt
  --train DIR --run V10_DP-T    RUN_0.data through RUN_2.data (can repeat --run)
  --train DIR                   all 300 uncompressed training logs
The input ranks cover each complete training group. Only the specified prefix
is eligible. Later observations cannot change the ordering inside that prefix.
"""
import argparse
import csv
import hashlib
import itertools
import json
import math
import re
import tarfile
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from statistics import fmean

HERE = Path(__file__).resolve().parent
DP = ("DP-C", "DP-T")
PUSH = ("S10", "V10")
EPS = 1e-12
DIGEST = {
    "sources": "ecbfd94c01b8641dcb9c7ac6b034cec0a17f13294d2429345d15ad0617d6bcab",
    "series": "022513eb123587a354e99b2e4406531ee7c9b72264000e919d55f45a598e562f",
    "scores": "661b4fb461397f38c6de129cfcab2817d59a72db5c10e224cde47e711dd00810",
    "columns": "7c1fd30428fd442842b4885cf26927784e2124c4abbed00feab795f65911b3f3",
    "picks": "4b9f08aa36bc69b66c0b6d1b5d8ee7424b9b120298ad10cd6ab0d7771e3d5e04",
}


def check(ok, context):
    if not ok:
        raise ValueError(context)


def close(a, b):
    check(abs(float(a) - float(b)) < 1e-10, (a, b))


def rows(name):
    p = HERE / (name + ".csv")
    check(hashlib.sha256(p.read_bytes()).hexdigest() == DIGEST[name], p.name)
    with p.open(encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream)


def load():
    for r in rows("sources"):
        run = r["run"]
        sources[run] = r
        keys[run] = r["keys"].split()
    for r in rows("scores"):
        k, m, run = r["key"], r["model"], r["run"]
        check(k in keys[run] and m == run.split("_")[1], (k, run))
        check((r["source"] == "printed") == (k[0] in "BK" and m in ("BeT", "IBC")), r)
        cells[k][m] = r
    for r in rows("series"):
        run, t = r["run"], int(r["train"])
        g = traces[run, t]
        start, end = int(r["from_epoch"]), int(r["to_epoch"])
        ranks = [int(x) for x in r["loss_rank"].split()]
        size = len(ranks)
        check(1 <= size <= 10 and start == 50*len(g) and end == start + 50*(size - 1), (run, t))
        den = 100 if keys[run][0] in PUSH else int(sources[run]["tests"])
        values = [r["q" + str(j + 1)].split() for j in range(len(keys[run]))]
        check(all(len(x) == size for x in values), (run, t, start))
        partial = r["first22"].split() or [""] * size
        check(len(partial) == size, (run, "first22"))
        for j, rank in enumerate(ranks):
            q = tuple(float(seq[j]) / den for seq in values)
            check(all(0 <= x <= 1 + EPS for x in q), (run, t, len(g)))
            g.append((rank, q, partial[j]))
    check((len(sources), len(traces), len(cells)) == (100, 300, 26), "coverage")
    check(sum(map(len, traces.values())) == 30685 and sum(map(len, cells.values())) == 120, "rows")
    for (run, t), g in traces.items():
        check(len(g) == int(sources[run][f"evals{t}"]) >= int(sources[run]["summary_rows"]), run)
        ranks = {x[0] for x in g}
        check(ranks == set(range(1, len(ranks) + 1)), (run, t, "dense ranks"))
    for k, col in cells.items():
        limit[k] = min(int(sources[r["run"]]["summary_rows"]) for r in col.values())
        # n is a count, so the final available epoch is (n - 1) * 50.
        budget[k] = 60 if k[0] == "V" else 90
        cut[k] = min(limit[k], budget[k])


@lru_cache(None)
def choose(run, t, n):
    g = traces[run, t]
    check(1 <= n <= len(g), (run, t, n))
    last = tuple(range(max(0, n - 10), n))
    order = sorted(range(n), key=lambda j: g[j][0])
    tied = n > 10 and g[order[9]][0] == g[order[10]][0]
    if tied:
        block = [x[1:] for x in g[:n] if x[0] == g[order[9]][0]]
        check(len(set(block)) == 1, (run, t, n, "sensitive tie"))
    return last, tuple(sorted(order[:10])), tied


def one(run, t, k, n, first22=False):
    g = traces[run, t]
    j = keys[run].index(k)
    last, low, _ = choose(run, t, n)

    def value(i):
        return int(g[i][2]) / 22 if first22 else g[i][1][j]

    return (fmean(value(i) for i in last), fmean(value(i) for i in low),
            max(value(i) for i in range(n)), value(n - 1))


@lru_cache(None)
def score(k, m, n, first22=False):
    run = cells[k][m]["run"]
    return tuple(map(fmean, zip(*(one(run, t, k, n, first22) for t in range(3)))))


def matches(number, target):
    d = abs(number - float(target))
    check(abs(d - 0.005) > EPS, ("midpoint", number, target))
    return d < 0.005


def scan(k, mode="main", *, extended=False, peaks=False):
    # Always keep the same summary horizon for the baseline-source controls.
    models = [m for m, r in cells[k].items() if mode == "logged" or
              (r["source"] == "log" and (mode != "three" or m in (*DP, "LSTM")))]
    end = limit[k]
    if extended:
        end = min(len(traces[r["run"], t]) for r in cells[k].values() for t in range(3))
    hits = (set(), set())
    def point(m, n):
        reduced = mode == "22" and cells[k][m]["run"] in ("V2_DP-C", "V4_DP-C")
        return score(k, m, n, reduced)
    for n in range(10, end + 1):
        for j in (0, 1):
            if all(matches(point(m, n)[j], cells[k][m]["printed"]) and
                   (not peaks or not cells[k][m]["printed_peak"] or
                    matches(point(m, n)[2], cells[k][m]["printed_peak"])) for m in models):
                hits[j].add(50 * (n - 1))
    return hits


def compare(x, y):
    return int(x > y + EPS) - int(y > x + EPS)


def rank(a, m):
    return 1 + sum(compare(x, a[m]) > 0 for x in a.values())


def winners(a):
    return tuple(m for m in a if rank(a, m) == 1)


def order(a):
    return " > ".join(" = ".join(m for m in a if rank(a, m) == r)
                      for r in sorted({rank(a, m) for m in a}))


def column(k, n, mode="main"):
    a, b = {}, {}
    for m, r in cells[k].items():
        if (mode == "fixed" and m not in DP) or (mode != "logged" and r["source"] == "printed"):
            a[m] = b[m] = float(r["printed"])
        else:
            cohort = mode == "22" and r["run"] in ("V2_DP-C", "V4_DP-C")
            a[m], b[m] = score(k, m, n, cohort)[:2]
    return a, b


def best(a):
    return max(a[m] for m in DP), max(a[m] for m in a if m not in DP)


def gain(d, b):
    check(b > 0, "zero baseline")
    return 100 * (d / b - 1)


def results(group, mode="main", offset=0):
    pairs = [column(k, min(limit[k], budget[k] + offset), mode) for k in group]
    return [fmean(gain(*best(pair[j])) for pair in pairs) for j in (0, 1)]


def numbers(s):
    return list(map(int, s.split()))


def verify_picks():
    seen, overlap = set(), {}
    for r in rows("picks"):
        k, run, t, n = r["key"], r["run"], int(r["train"]), int(r["epoch"]) // 50 + 1
        a, b, tied = choose(run, t, n)
        u, v = ({50 * i for i in seq} for seq in (a, b))
        for field, wanted in zip(("last_epochs", "loss_epochs", "removed", "added"),
                                 (u, v, u - v, v - u)):
            check(numbers(r[field]) == sorted(wanted), (run, t, n, field))
        check(int(r["overlap"]) == len(u & v) and int(r["ambiguous"]) == tied, r)
        check(int(r["trials"]) == 10 * int(sources[run]["tests"]), r)
        for name, x in zip(("last", "loss"), one(run, t, k, n)):
            close(x, r[name])
            if k not in PUSH:
                close(x * int(r["trials"]), r["hits_" + name])
        seen.add((k, run, t, n))
        if n == cut[k]:
            overlap[run, t] = len(u & v)
    wanted = {(k, c["run"], t, n) for k in cells for c in cells[k].values()
              if c["source"] == "log" for t in range(3)
              for n in ([cut[k], cut[k] + 1] if k in PUSH else [cut[k]])}
    check(seen == wanted and len(seen) == 351 and len(overlap) == 288, "selection coverage")
    run = "V10_DP-T"
    sets = [{(t, i) for t in range(3) for i in choose(run, t, 60)[j]} for j in (0, 1)]
    a, b = sets
    groups = (a & b, a - b, b - a)
    totals = [math.fsum(traces[run, t][i][1][0] for t, i in s) for s in groups]
    check(list(map(len, groups)) == [25, 5, 5], "Push-T exchange")
    check([round(v, 6) for v in totals] == [16.314484, 3.166791, 3.356166], "card sums")
    print("V10 DP-T @2950: shared, removed, added:", totals)
    for label, models in [("DP", DP), ("LSTM", ("LSTM",))]:
        count = [v for (run, t), v in overlap.items() if run.split("_")[1] in models]
        print(f"Overlap {label}: {fmean(count):.4f} / 10, identical {count.count(10)}/{len(count)}")


def verify_results():
    core = [k for k in cells if k not in "S2 S4 S6 S8 V2 V4 V6 V8".split()]
    complete = [k for k in core if cut[k] == budget[k]]
    check(len(core) == 18 and len(complete) == 16, "non-mh sets")
    sv = [k for k in cells if k[0] in "SV"]
    main, moves, changes = {}, defaultdict(list), []
    first, rel, reruns = Counter(), Counter(), Counter()
    for r in rows("columns"):
        k, n = r["key"], int(r["epochs"]) // 50 + 1
        check(n == cut[k] and int(r["full"]) == int(n == budget[k]), k)
        check((k in core) == (r["condition"] != "mh"), k)
        check(int(r["n_windows"]) == limit[k] - 9 and int(r["latest_epoch"]) == 50 * (limit[k] - 1), k)
        main[k] = scan(k)
        check(main[k] == scan(k, peaks=True), (k, "peak check"))
        for j, name in enumerate(("last_epochs", "loss_epochs")):
            check(sorted(main[k][j]) == numbers(r[name]), (k, name))
        a, b = column(k, n)
        for m, c in cells[k].items():
            for name, values in (("last", a), ("loss", b)):
                close(values[m], c[name])
                check(rank(values, m) == int(c["rank_" + name]), (k, m, name))
            close(100 * (b[m] - a[m]), c["delta_pts"])
            if c["source"] == "log":
                check(int(c["epoch"]) == (n - 1) * 50, (k, m))
                moves[m in DP].append(abs(float(c["delta_pts"])))
                if c["peak"]:
                    close(score(k, m, n)[2], c["peak"])
            if c["rerun_mean"]:
                x, y, z, _ = score(k, m, 91)
                for j, value in enumerate((x, y)):
                    reruns["printed", j] += matches(value, c["printed"])
                    reruns["rerun", j] += matches(value, c["rerun_mean"]) and matches(z, c["rerun_peak"])
        for side, values in (("last", a), ("loss", b)):
            check(r["order_" + side] == order(values), (k, side))
            d, base = best(values)
            close(d, r["dp_" + side])
            close(base, r["base_" + side])
            close(gain(d, base), r["gain_" + side + "_pct"])
        delta = gain(*best(b)) - gain(*best(a))
        close(delta, r["delta_pp"])
        if k in core:
            close(delta / 18, r["contribution_18_pp"])
        pairs = [(compare(a[x], a[y]), compare(b[x], b[y])) for x, y in itertools.combinations(a, 2)]
        for name, value in (("pairs", len(pairs)), ("strict_flips", sum(x*y < 0 for x, y in pairs)),
                            ("tie_changes", sum((x == 0) != (y == 0) for x, y in pairs))):
            check(value == int(r[name]), (k, name))
            rel[name] += value
        check(winners(a) == winners(b) and set(winners(a)) <= set(DP), k)
        first[winners(a)] += 1
        for i in range(n - 9, n + 1):
            x, y = map(winners, column(k, i))
            if x != y:
                changes.append((k, (i - 1) * 50, set(x).isdisjoint(y)))
    check(set(main) == set(cells), "column coverage")
    print("Windows:", sum(n - 9 for n in limit.values()), "in budget:", sum(n - 9 for n in cut.values()))
    ties = sum(choose(run, t, n)[2] for run, t in traces
               for n in range(10, int(sources[run]["summary_rows"]) + 1))
    print("Ties across the tenth loss:", ties)
    print("Same winners:", dict(first), "pair comparisons:", dict(rel))
    print("Last ten cutoffs, changes (True = disjoint):", changes)
    for j in (0, 1):
        print("Tables 1-2, rule", j, {k: sorted(main[k][j]) for k in sv if main[k][j]})
        alt = {k: scan(k, "three")[j] for k in sv}
        print("LSTM + DP only, matching columns:", sum(bool(v) for v in alt.values()),
              "Push-T:", [sorted(alt[k]) for k in PUSH])
    for mode, extended in (("main", False), ("main", True), ("logged", False)):
        for block in (("B1", "B2"), ("K1", "K2", "K3", "K4")):
            matches_by_key = [scan(k, mode, extended=extended) for k in block]
            both = [sorted(set.intersection(*group)) for group in zip(*matches_by_key)]
            print(block[0][0], mode, "training" if extended else "summary", both)
    print("S1-S9 DP-C @4500, printed means / rerun joint matches:", dict(reruns))
    for flag, values in moves.items():
        print("DP" if flag else "baselines", len(values), "mean absolute change", fmean(values))
    for label, group, mode, shift in [
        ("non-mh", core, "main", 0), ("complete", complete, "main", 0),
        ("all", cells, "main", 0), ("inclusive", core, "main", 1),
        ("all logged", core, "logged", 0), ("fixed baselines", core, "fixed", 0)
    ]:
        x, y = results(group, mode, shift)
        print(f"{label} ({len(group)}): {x:.6f}% -> {y:.6f}% ({y-x:+.6f} pp)")
    pairs = [(best(a), best(b)) for a, b in (column(k, cut[k]) for k in core)]
    for j in (0, 1):
        print("non-mh scores, DP and baseline", [round(100*fmean(p[j][i] for p in pairs), 6) for i in (0, 1)])
    print("Change DP alone / baseline alone (pp):",
          fmean(gain(y, b) - gain(x, b) for (x, b), (y, d) in pairs),
          fmean(gain(x, d) - gain(x, b) for (x, b), (y, d) in pairs))
    for k, m in [("V10", "DP-T"), ("S10", "BeT"), ("V10", "DP-C")]:
        for n in (cut[k], cut[k] + 1):
            print(k, m, 50 * (n - 1), score(k, m, n)[:2])
    for k in ("V2", "V4"):
        print(k, "22 tests, mean matches:", [sorted(h) for h in scan(k, "22")])
        for mode, den in (("main", 1500), ("22", 660)):
            pair = column(k, cut[k], mode)
            print(k, mode, [(round(x["DP-C"]*den), winners(x)) for x in pair])
    for k, n in [("S7", 90), ("V3", 55), ("V3", 56)]:
        print(k, 50 * (n - 1), [{m: round(660*x) for m, x in a.items()} for a in column(k, n)])


def verify_paper(path):
    check(path.stat().st_size == 10006752, path.name)
    check(hashlib.sha256(path.read_bytes()).hexdigest() ==
          "d05b5bb2b4bb1cb352c28db595b85e71a19d6e169927a7c3a8cb1cd257d5807e", path.name)
    model = dict(zip(("LSTM", "IBC", "BeT", "DP-C", "DP-T"),
                     ("LSTM-GMM", "IBC", "BET", "DiffusionPolicy-C", "DiffusionPolicy-T")))
    files = {}
    with tarfile.open(path) as source:
        for name in ("low_dim", "image", "low_dim_bet"):
            member = source.getmember(f"table/table_{name}.tex")
            check(member.isfile() and member.size < 250000, member.name)
            files[member.name] = source.extractfile(member).read().decode().splitlines()
    for k, col in cells.items():
        i = int(k[1:]) - 1 + (2 if k[0] == "K" else 0)
        for m, r in col.items():
            lines = files[r["tex"]]
            line = lines[int(r["line"]) - 1]
            check(line.split()[0] == model[m], (k, m))
            vals = re.findall(r"\b[01]\.\d\d\b", line)
            if k[0] in "SV":
                check(vals[2*i:2*i+2] == [r["printed_peak"], r["printed"]], r)
            else:
                check(vals[i] == r["printed"], r)
            if r["rerun_mean"]:
                check(lines[59].startswith("% DiffusionPolicy-C"), k)
                alt = re.findall(r"\b[01]\.\d\d\b", lines[59])
                check(alt[2*i:2*i+2] == [r["rerun_peak"], r["rerun_mean"]], r)
    print("Verified v5 TeX: 120 means, 90 peaks, 9 inactive rerun cells.")


def verify_metrics(root):
    records = observations = misplaced = 0
    for run, ref in sources.items():
        def read(kind):
            p = root / (run + "_" + kind + ".txt")
            check(p.stat().st_size < 2_000_000, p.name)
            data = p.read_bytes()
            check(hashlib.sha256(data).hexdigest() == ref[kind + "_sha256"], p.name)
            return data.decode("utf-8")
        cfg = read("config")
        def field(name):
            found = re.findall("^" + name + r":[ \t]+(\S+)", cfg, flags=re.M)
            check(len(found) == 1, (run, name))
            return found[0]
        envs = field("    n_envs")
        tests = int(field("    n_test")) if envs == "null" else int(envs) - int(field("    n_train"))
        check(tests == int(ref["tests"]) and int(field("  rollout_every")) == 50, run)
        check(field("exp_name") == ref["experiment"], run)
        lines = read("metrics").splitlines()
        check(len(lines) == int(ref["summary_rows"]), run)
        records += len(lines)
        for i, line in enumerate(lines):
            obj = json.loads(line)
            for k in keys[run]:
                m = run.split("_")[1]
                fieldname = cells[k][m]["field"]
                _, low, peak, single = score(k, m, i + 1)
                for label, value in (("last", single), ("max", peak), ("k_min_train_loss", low)):
                    close(obj[label + "/" + fieldname], value)
                observations += 1
                misplaced += obj["epoch"] != 50*i
    print("Verified summary + config pairs:", len(sources), "rows:", records,
          "metric rows:", observations, "different epoch labels:", misplaced)


def verify_train(root, runs):
    count = epochs = 0
    for run in runs:
        for t in range(3):
            path = root / f"{run}_{t}.data"
            check(0 < path.stat().st_size < 2_400_000_000, path.name)
            digest, losses = hashlib.sha256(), []
            g = traces[run, t]
            with path.open("rb") as f:
                while line := f.readline(1 << 20):
                    check(len(line) < (1 << 20), path.name)
                    digest.update(line)
                    if b'"test/mean_score"' not in line:
                        continue
                    obj = json.loads(line)
                    i = len(losses)
                    check(i < len(g) and obj["epoch"] == 50 * i, (run, t, i))
                    losses.append(obj["train_loss"])
                    for j, k in enumerate(keys[run]):
                        name = cells[k][run.split("_")[1]]["field"].replace("test_", "test/", 1)
                        close(obj[name], g[i][1][j])
                    if g[i][2]:
                        values = [obj[tag] for tag in sorted(obj) if tag.startswith("test/sim_max_reward_")]
                        check(len(values) == 50 and sum(values[:22]) == int(g[i][2]), (run, t, i))
            check(digest.hexdigest() == sources[run][f"sha256_{t}"], path.name)
            check(len(losses) == len(g) and all(map(math.isfinite, losses)), path.name)
            ranks = {v: j + 1 for j, v in enumerate(sorted(set(losses)))}
            check([ranks[v] for v in losses] == [x[0] for x in g], (run, t, "ranks"))
            count += 1
            epochs += len(g)
    print("Verified training logs:", count, "evaluations:", epochs)


if __name__ == "__main__":
    sources, keys, cut, limit, budget = {}, {}, {}, {}, {}
    traces, cells = defaultdict(list), defaultdict(dict)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper", type=Path)
    parser.add_argument("--metrics", type=Path)
    parser.add_argument("--train", type=Path)
    parser.add_argument("--run", action="append")
    args = parser.parse_args()
    load()
    if args.run and (not args.train or not set(args.run) <= set(sources)):
        parser.error("--run requires --train and a run from sources.csv")
    verify_picks()
    verify_results()
    if args.paper:
        verify_paper(args.paper)
    if args.metrics:
        verify_metrics(args.metrics)
    if args.train:
        verify_train(args.train, sorted(set(args.run or sources)))
    print("OK: checked 5 CSVs, 120 score pairs, 26 columns and 351 selection rows.")
