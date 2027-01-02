"""Consolidate the 31 fresh run directories. Only numbers and hashes leave scratch."""
import csv
from pathlib import Path
import argparse
from statistics import fmean, median, stdev


def rows(file):
    with file.open(encoding="utf-8", newline="") as f:
        return list(csv.reader(f))


def write(out, name, data):
    selected = {"episodes": ("reward",), "omit_one": ("base", "proposal", "delta")}
    for col in selected.get(name, ()):
        index = data[0].index(col)
        for row in data[1:]:
            value = float(row[index])
            text = format(value, ".1f" if value.is_integer() else ".16f")
            if float(text).hex() != value.hex():
                text = format(value, ".16e")
            if float(text).hex() != value.hex():
                raise ValueError("reward round trip")
            row[index] = text
    with (out / (name + ".csv")).open("x", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(data)


def format_actor(names, row):
    # One representation per measured variable; do not round to display precision.
    continuous = {"min_abs_L", "min_abs_den", "min_S", "max_S", "avg_S", "avg_H", "max_grad"}
    for i, (k, text) in enumerate(zip(names, row, strict=True)):
        if k in continuous:
            exact = float(text)
            row[i] = format(exact, ".16e")
            if float(row[i]).hex() != exact.hex():
                raise ValueError("decimal round trip")
    return row


def collect(root, out):
    out.mkdir(parents=True, exist_ok=False)
    index = [(i, k, v) for i in (1, 2, 3) for k in range(1, 6) for v in (0, 1)]
    index.append((1, 1, 2))
    files = {}
    hashes, values = [], {}
    for key in index:
        code = "-".join(map(str, key))
        src = root / code
        if not (src / "complete").exists():
            raise ValueError(code)
        for label in ("points", "episodes", "actor"):
            names, *rs = rows(src / (label + ".csv"))
            table = files.setdefault(label, [["task", "seed", "version", *names]])
            if table[0][3:] != names:
                raise ValueError("different columns")
            for row in rs:
                if label == "actor":
                    row = format_actor(names, row)
                table.append([*key, *row])
                if label == "points":
                    values[(*key, int(row[0]))] = float(row[2])
        for line in (src / "stream.sha256").read_text().splitlines():
            digest, name = line.split()
            hashes.append(digest + "  " + code + "/" + name)
    for label, table in files.items():
        if label == "actor":
            for i in (1, 2, 3):
                write(out, f"actor{i}", [table[0]] + [r for r in table[1:] if r[0] == i])
        else:
            write(out, label, table)
    (out / "states.sha256").write_text("\n".join(hashes) + "\n")
    pairs = ["task seed step base proposal delta".split()]
    summary = ["task step seeds base proposal mean_delta median_delta sd_delta lo hi positive".split()]
    sensitivity = ["task omit base proposal delta".split()]
    for task in (1, 2, 3):
        for step in range(0, 50001, 10000):
            a, b = [[values[task, k, v, step] for k in range(1, 6)] for v in (0, 1)]
            delta = [y - x for x, y in zip(a, b)]
            for k in range(5):
                pairs.append([task, k + 1, step, a[k], b[k], delta[k]])
            summary.append([task, step, 5, fmean(a), fmean(b), fmean(delta), median(delta),
                            stdev(delta), min(delta), max(delta), sum(x > 0 for x in delta)])
            if step == 50000:
                for k in range(5):
                    means = [fmean(items[:k]+items[k+1:]) for items in (a, b, delta)]
                    sensitivity.append([task, k+1, *means])
    write(out, "omit_one", sensitivity)
    write(out, "pairs", pairs)
    write(out, "summary", summary)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("runs", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    collect(args.runs, args.out)
