"""Offline numerical audit. No model, third-party Python package, dataset or network needed."""
import csv
import hashlib
import math
from pathlib import Path
import random
import re
import statistics as st

HERE = Path(__file__).resolve().parent
ATTN = ("d9a294d829371759f1984f9f8fee12408774dda1a3de662313151d86e8513528",
        "5c86746247b0fec4b50a839edcd56e871d12f5ea0ad84f4f9dac32f7783f65fd")


def close(a, b, tol=3e-6):
    assert math.isfinite(a) and math.isfinite(b) and abs(a-b) <= tol, (a, b)


def entries(path):
    d = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        assert re.fullmatch("[0-9a-f]{64}", digest) and name not in d
        d[name] = digest
    return d


def numbers(root, name, header, keys):
    data = {}
    with (root / (name + ".csv")).open(encoding="ascii", newline="") as f:
        reader = csv.reader(f)
        fields = header.split()
        assert next(reader) == fields, name
        for record in reader:
            assert len(record) == len(fields)
            key = tuple(map(int, record[:keys]))
            vals = list(map(float, record[keys:]))
            assert key not in data and all(math.isfinite(v) and
                (v >= 0 or fields[keys+j] == "cov") for j,v in enumerate(vals))
            data[key] = vals
    return data


def mechanism(root):
    grid = [(0, 1, 4, 5), (1, 1, 4, 5), (1, 0, 4, 5), (0, 0, 72, 3),
            (1, 0, 72, 3), (1, 0, 72, 5), (1, 0, 96, 5), (1, 0, 336, 5),
            (1, 0, 504, 5), (1, 0, 1056, 5)]
    rows = numbers(root, "probe", "case mask manual length factor index selected sum mean", 6)
    for case, (mask, manual, length, factor) in enumerate(grid, 1):
        useful = 1 if manual else min(length, factor * math.ceil(math.log(length)))
        taken, original = [], []
        for i in range(length):
            chosen, a, b = rows.pop((case, mask, manual, length, factor, i))
            assert chosen in (0, 1)
            if chosen:
                taken.append(i)
            close(a, i+1 if mask and not chosen else 1)
            close(b, 1)
            original.append(a)
        assert len(taken) == useful and (not manual or taken == [length-1])
        print("probe", case, "fallback", length-useful, "/", length, "original",
              original if length == 4 else max(original))
        if case == 10:
            near = sum(abs(x-1) < 1e-5 for x in original)
            assert near == useful + int(0 not in taken)
            assert sum(x > 1.5 for x in original) == length-near
            print("directly selected", len(taken), "near one", near, "first selected", 0 in taken)
    assert not rows
    # This is a simulation under unit residual variance and zero covariance, without projection.
    gen = random.Random(0)
    totals = [sum(gen.gauss(0, 1) for _ in range(1056)) for _ in range(200)]
    spread = st.pstdev(totals)
    close(spread / st.pstdev(x / 1056 for x in totals), 1056)
    print("simulation only", "sum SD", round(spread, 6),
          "residual fraction", format(1/(1+spread**2), ".5%"))


def report(label, pairs):
    values = []
    for j, metric in enumerate(("MSE", "MAE")):
        a = [pair[j] for pair in pairs]
        b = [pair[j+2] for pair in pairs]
        change = [v-u for u, v in zip(a, b)]
        print(label, metric, "sum %.8f mean %.8f delta %+.8f" %
              (st.mean(a), st.mean(b), st.mean(change)), "lower", sum(v < 0 for v in change),
              "/", len(change), "range [%+.7f, %+.7f]" % (min(change), max(change)))
        values.append(st.mean(change))
    return values


def moments(root, include_long=True):
    # Per-row centering is inside each hidden vector, not across the batch.
    cols = "series seed trained evaluated last rows features vx vy cov vz"
    data = numbers(root, "moments-short", cols, 7)
    if include_long:
        for arm in (0, 1):
            extra = numbers(root, f"moments-{arm}", cols, 7)
            assert all(k[0] == 3 and k[2] == k[3] == arm for k in extra)
            assert not data.keys() & extra.keys() and len(extra) == 10
            data.update(extra)
    original = numbers(root, "layers", "series seed trained layer count rms0 rms1 rms_difference max_difference", 4)
    groups = {}
    for series in range(1, 4 if include_long else 3):
        for seed in range(5):
            for arm in (0,1):
                for last in (0,1):
                    initial = None
                    for rule in ((arm,) if series == 3 else (0,1)):
                        rows = 32 if last else 32*(1056 if series == 3 else 72)
                        vals = data.pop((series,seed,arm,rule,last,rows,512))
                        vx, vy, cov, vz = vals
                        assert min(vx,vy,vz) > 0 and cov*cov <= vx*vy+1e-10
                        close(vx+vy+2*cov, vz, 1e-8+1e-6*vz)
                        if initial is None:
                            initial = vx
                        close(vx, initial, 1e-10)
                        if series != 3 and not last:
                            for label,v in ((0,vx),(2,vy),(3,vz)):
                                raw = original[series,seed,arm,label]
                                assert raw[0] == 512*rows and v <= raw[rule+1]**2 + 1e-7
                        if arm == rule:
                            groups.setdefault((series,arm,last),[]).append(vals)
    assert not data
    for key,rows in sorted(groups.items()):
        assert len(rows) == 5
        print("centered decoder inputs", *key, "X Y cov Z",
              *[round(st.fmean(v),7) for v in zip(*rows)])


def verify(root=HERE, groups=(1, 2, 3), seeds=range(5)):
    main = numbers(root, "seeds", "series seed arm epochs selected steps windows mse mae", 3)
    curve = numbers(root, "history", "series seed arm epoch batches train val test", 4)
    res = numbers(root, "resample", "series seed trained evaluated draw windows mse mae", 5)
    var = numbers(root, "variables", "series seed arm variable mse mae", 4)
    lay = numbers(root, "layers", "series seed trained layer count rms0 rms1 rms_difference max_difference", 4)
    d = entries(root / "run-sha256.txt")
    entries_expected = set()
    targets = {}
    states = {}
    for series in groups:
        lead = numbers(root, f"lead-{series}", "seed hour mse0 mae0 mse1 mae1", 2)
        x, y = (336, 720) if series == 3 else (48, 24)
        n = (2880-y+1) // 32 * 32
        b = (8640-x-y+1) // 32
        raw, aligned, spaced = [], [], []
        diagnostics = [[] for _ in range(6)]
        print("series", series, "input", x, "forecast", y, "windows", n, "cells", n*y*7)
        for s in seeds:
            filename = f"windows-{series}-{s}"
            columns = "window mse0 mae0 aligned_mse0 aligned_mae0 mse1 mae1 aligned_mse1 aligned_mae1"
            win = numbers(root, filename, columns, 1)
            assert set(win) == {(i,) for i in range(n)}
            for values in win.values():
                for j in range(0, 8, 2):
                    assert values[j] + 1e-9 >= values[j+1]**2
            ahead = [lead.pop((s, t)) for t in range(1, y+1)]
            pair, matched = [], []
            epochs = []
            for arm in (0, 1):
                key = (series, s, arm)
                count, best, steps, windows, mse, mae = main.pop(key)
                assert count == int(count) and 1 <= count <= 6 and steps == b*count and windows == n
                epochs.append(int(count))
                hist = [curve.pop((*key, t)) for t in range(1, int(count)+1)]
                assert all(row[0] == b for row in hist)
                loss = [row[2] for row in hist]
                assert best == max(i for i, val in enumerate(loss, 1) if val == min(loss))
                assert count == 6 or count-best == 3
                for j in range(4, int(count)):
                    assert min(loss[:j]) < min(loss[:j-3])
                prefix = f"{series}-{s}-{arm}"
                assert d[prefix + "/attn"] == ATTN[arm]
                for field in ("initial", "first_batch", "true"):
                    assert d[prefix+"/"+field] == d[f"{series}-{s}-0/{field}"]
                actual = d[prefix + "/true"]
                assert actual == targets.setdefault(series, actual)
                names = ("checkpoint", "pred", "true", "metrics", "cpu_rng_final",
                         "attn", "initial", "first_batch")
                entries_expected.update(prefix + "/" + field for field in names)
                if prefix + "/gpu_rng_final" in d:
                    entries_expected.add(prefix + "/gpu_rng_final")
                for j, expected in enumerate((mse, mae)):
                    close(st.mean(row[4*arm+j] for row in win.values()), expected)
                    close(st.mean(row[2*arm+j] for row in ahead), expected)
                    close(st.mean(var[(*key, c)][j] for c in range(1, 8)), expected)
                for c in range(1, 8):
                    var.pop((*key, c))
                pair += [mse, mae]
                draws = []
                for rule in (0, 1):
                    if series == 3 and rule != arm:
                        continue
                    end = 106 if rule == arm and series != 3 else 102
                    for draw in range(101, end):
                        num, a, e = res.pop((*key, rule, draw))
                        assert num == n and a + 1e-7 >= e*e
                        rprefix = f"{prefix}-{rule}-{draw}"
                        assert d[rprefix + "/true"] == actual
                        entries_expected.update(rprefix + "/" + field
                                                for field in ("pred", "true", "metrics", "cpu_rng_final"))
                        if series != 3 and draw == 101:
                            entries_expected.add(rprefix + "/layers")
                        state = d[rprefix + "/cpu_rng_final"]
                        assert state == states.setdefault((series, s, draw), state)
                        if rule == arm:
                            draws.append((a, e))
                for j in (0, 1):
                    value = st.mean(row[j] for row in draws)
                    close(value, st.mean(row[4*arm+2+j] for row in win.values()))
                    matched.append(value)
                if series != 3:
                    for layer in range(6):
                        num, a, c, gap, maximum = lay.pop((*key, layer))
                        assert num == (32*24*7 if layer == 5 else 32*72*512)
                        assert abs(a-c) - 1e-8 <= gap <= min(a+c, maximum) + 1e-8
                        if layer == 0:
                            assert a == c and gap == maximum == 0
                        diagnostics[layer].append(gap)
            raw.append(pair)
            aligned.append(matched)
            spaced.append([st.mean(win[(i,)][j] for i in range(0, n, y)) for j in (0, 1, 4, 5)])
            print(" seed", s, "epochs", epochs, "MSE and MAE", *[round(t, 7) for t in pair])
        assert not lead
        report("upstream test", raw)
        report("fixed test draws", aligned)
        report(f"diagnostic stride {y}, n={len(range(0,n,y))}", spaced)
        if series != 3:
            print("identical weights, layer RMS of differences",
                  [tuple(round(x, 6) for x in (min(row), max(row))) for row in diagnostics])
    assert not (main or curve or res or var or lay or lead)
    assert entries_expected == set(d)


def per_target(root):
    main = numbers(root, "variables", "series seed arm variable mse mae", 4)
    extra = numbers(root, "factor-variables", "station factor seed arm variable mse mae", 5)
    for series, factor, swap in ((1, 3, False), (2, 5, False), (3, 5, False),
                                 (1, 5, True), (2, 3, True)):
        rows = extra if swap else main
        prefix = (series, factor) if swap else (series,)
        target = []
        falls = [0, 0]
        for c in range(1, 8):
            paired = [rows[(*prefix, seed, 0, c)] + rows[(*prefix, seed, 1, c)]
                      for seed in range(5)]
            for m in (0, 1):
                falls[m] += int(st.mean(v[m+2]-v[m] for v in paired) < 0)
            if c == 7:
                target = paired
        print("series", series, "factor", factor, "lower variables / 7 (MSE MAE)", *falls)
        report("column 7, OT within multivariate", target)
        if not swap:
            leads = numbers(root, f"lead-{series}", "seed hour mse0 mae0 mse1 mae1", 2)
            horizon = 720 if series == 3 else 24
            print("lower lead times (MSE MAE)", *(sum(
                st.mean(leads[s, h][m+2] - leads[s, h][m] for s in range(5)) < 0
                for h in range(1, horizon+1)) for m in (0, 1)), "of", horizon)


def swapped(root):
    """Five new seed pairs per station. Check identities against the earlier baseline."""
    d = entries(root / "factor-sha256.txt")
    components = numbers(root, "factor-variables", "station factor seed arm variable mse mae", 5)
    previous = entries(root / "run-sha256.txt")
    rows = numbers(root, "factor-seeds", "station factor seed arm epochs selected steps windows mse mae", 4)
    trace = numbers(root, "factor-history", "station factor seed arm epoch batches train val test", 5)
    epochs = 0
    for station, factor in ((1, 5), (2, 3)):
        results = []
        for seed in range(5):
            errors = numbers(root, f"factor-{station}-{seed}", "seed window mse0 mae0 mse1 mae1", 2)
            values = [errors.pop((seed, j)) for j in range(2848)]
            assert not errors
            pair = []
            for arm in (0, 1):
                key = (station, factor, seed, arm)
                count, best, steps, n, mse, mae = rows.pop(key)
                assert n == 2848 and count == int(count) and 1 <= count <= 6 and steps == 267*count
                epochs += int(count)
                hist = [trace.pop((*key, t)) for t in range(1, int(count)+1)]
                assert all(t[0] == 267 for t in hist)
                val = [t[2] for t in hist]
                assert best == 1 + val.index(min(val)) and val.count(min(val)) == 1
                assert count == 6 or count - best == 3
                for t in range(4, int(count)):
                    assert min(val[:t]) < min(val[:t-3])
                prefix = f"{station}-{seed}-{arm}/"
                for k in ("attn", "initial", "first_batch", "true"):
                    assert d.pop(prefix+k) == previous[prefix+k]
                for k in ("checkpoint", "pred", "metrics", "cpu_rng_final", "gpu_rng_final"):
                    if k != "gpu_rng_final" or prefix+k in previous:
                        d.pop(prefix+k)
                col = 2*arm
                for x in values:
                    assert x[col] + 2e-8*max(1, x[col]) >= x[col+1]**2
                close(st.mean(row[col] for row in values), mse)
                close(st.mean(row[col+1] for row in values), mae)
                parts = [components.pop((*key, c)) for c in range(1, 8)]
                close(st.mean(v[0] for v in parts), mse)
                close(st.mean(v[1] for v in parts), mae)
                pair.extend([mse, mae])
            results.append(pair)
        report(f"extra station {station} factor {factor}", results)
    assert not (d or rows or trace or components)
    print("extra", epochs, "epochs", 267*epochs, "updates", 2*5*2848, "paired windows")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    sums = HERE / "SHA256SUMS.txt"
    if sums.exists():
        manifest = entries(sums)
        assert set(manifest) == {f.name for f in HERE.iterdir() if f.is_file() and f != sums}
        files = entries(HERE / "sources-sha256.txt")
        assert len(files) == 43 and files["Informer2020/models/attn.py"] == ATTN[0]
        assert files["ETDataset/ETT-small/ETTh1.csv"] == "f18de3ad269cef59bb07b5438d79bb3042d3be49bdeecf01c1cd6d29695ee066"
        assert files["ETDataset/ETT-small/ETTh2.csv"] == "a3dc2c597b9218c7ce1cd55eb77b283fd459a1d09d753063f944967dd6b9218b"
        for name, expected in manifest.items():
            f = HERE / name
            assert f.parent == HERE and f.is_file() and not f.is_symlink()
            assert hashlib.sha256(f.read_bytes()).hexdigest() == expected, name
    history = numbers(HERE, "versions",
        "revision start end unmasked_mean causal_axis causal_line same_init same_update", 8)
    for j in range(1, 11):
        start, end, line = [(66,74,73), (73,81,80), (65,73,72), (65,73,72),
                            (70,79,78)][min(j-1,4)]
        row = j, start, end, int(j >= 5), -1 if j <= 3 else -2, line, int(j >= 5), int(j >= 8)
        assert history.pop(row) == []
    assert not history
    mechanism(HERE)
    verify()
    moments(HERE)
    swapped(HERE)
    per_target(HERE)
    print("OK. This checks stored numbers, not training or provenance of the data.")
