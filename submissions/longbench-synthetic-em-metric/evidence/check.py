"""Independently verify derived scores and denominators with the standard library.
No model, network, answers, prompts, NumPy or upstream code needed for this check.
Optional --pdf checks one fixed paper using Poppler's pdftotext.
"""

import argparse
import csv
import re
import subprocess
import sys
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABELS = [
    "GPT-3.5-Turbo-16k",
    "Llama2-7B-chat-4k",
    "LongChat-v1.5-7B-32k",
    "XGen-7B-8k",
    "InternLM-7B-8k",
    "ChatGLM2-6B",
    "ChatGLM2-6B-32k",
    "Vicuna-v1.5-7B-16k",
]
# These are hand-checked numerical cells of Table 3 in tenths of a percentage point.
TENTHS = [
    [45, 710, 775],
    [21, 98, 5],
    [10, 305, 76],
    [21, 85, 35],
    [30, 60, 9],
    [25, 30, 65],
    [15, 770, 645],
    [65, 45, 50],
]
# Total, original and strict percentages per hand-built control in reproduce.py.
EXPECT = [
    (1, 100, 100),
    (1, 0, 0),
    (1, 0, 0),
    (1, 50, 0),
    (2, 50, 50),
    (2, 75, 50),
    (1, 100, 0),
    (1, 100, 0),
    (1, 66.67, 0),
    (1, 50, 0),
    (1, 0, 0),
    (1, 100, 100),
    (1, 0, 0),
]
FIELDS = "task,row,prompt,generated,attempts,limit,empty,blocks,distinct,hits,strict,single,format,original_pct,strict_pct".split(
    ","
)


def table(pdf):
    names = {
        h: p
        for h, p in (
            line.split("  ", 1)
            for line in (HERE / "inputs.sha256").read_text().splitlines()
        )
        if p.endswith(".pdf")
    }
    source = names[sha256(pdf.read_bytes()).hexdigest()]
    text = subprocess.run(
        ["pdftotext", "-layout", str(pdf.resolve()), "-"],
        capture_output=True,
        check=True,
    ).stdout.decode()
    header = text.split("Table 3: Results", 1)[0].splitlines()[-12:]
    for label, numbers in zip(LABELS, TENTHS, strict=True):
        (line,) = [v.strip() for v in header if v.strip().startswith(label + " ")]
        cols = line.split()[1:]
        start = 4 if source == "v1.pdf" else 5
        assert len(cols) == (12 if start == 4 else 15)
        assert [Fraction(v) * 10 for v in cols[start : start + 3]] == numbers
    print(source, "24 displayed single-task percentages checked, excluding Avg.")


def grid():
    off = []
    for i, nums in enumerate(TENTHS, 1):
        for j, v in enumerate(nums, 1):
            if v % 5:
                off.append((i, j, v))
                # With 5 runs of 200, exactly v total correct gives v/10 percent.
                assert Fraction(100 * v, 5 * 200) == Fraction(v, 10)
                # One arithmetic example with a smaller denominator. Avoid rounding ties.
                d, k = next(
                    (d, k)
                    for d in range(199, 0, -1)
                    for k in range(d + 1)
                    if abs(Fraction(100 * k, d) - Fraction(v, 10)) < Fraction(1, 20)
                )
                print(
                    "outside 200-grid", i, j, v / 10, "percent, example only", k, "/", d
                )
    assert off == [(2, 1, 21), (2, 2, 98), (3, 3, 76), (4, 1, 21), (5, 3, 9)]
    print("off-grid 5/24, five-run average is arithmetically possible")


def read(path, header):
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == header and len(rows) > 1
    assert all(
        len(r) == len(header) and all(re.fullmatch(r"\d+(\.\d+)?", v) for v in r)
        for r in rows[1:]
    )
    return rows[1:]


def verify(folder, n, external=False, prefix=""):
    pool = read(
        folder / (prefix + "scores.csv"),
        "revision,case,task,n,original_pct,strict_pct".split(","),
    )
    totals = {}
    for row in pool:
        rev, case, t, count = map(int, row[:4])
        old, strict = map(float, row[4:])
        assert (
            1 <= rev <= 3
            and 0 <= case <= 13
            and 1 <= t <= 3
            and (rev, case, t) not in totals
        )
        totals[rev, case, t] = count, old, strict
        if case:
            assert totals[rev, case, t] == EXPECT[case - 1]
    assert len(totals) == 9 * (13 + int(n > 0))
    print("all three revisions, three tasks, 13 control groups each verified")
    if not n:
        return
    rows = read(folder / (prefix + "rows.csv"), FIELDS)
    assert len(rows) == 3 * n
    for task in range(1, 4):
        data = rows[(task - 1) * n : task * n]
        metrics = []
        for i, row in enumerate(data, 1):
            (
                t,
                r,
                prompt,
                tokens,
                attempts,
                cut,
                empty,
                m,
                d,
                h,
                strict,
                single,
                fmt,
            ) = map(int, row[:-2])
            assert (t, r) == (task, i)
            assert m >= 0 and d >= 0
            if external:
                assert prompt == tokens == attempts == cut == 0
            else:
                assert (
                    0 < prompt < 65536 - 32 and 0 <= tokens <= 32 and 1 <= attempts <= 3
                )
            assert all(v in (0, 1) for v in (cut, empty, strict, single, fmt))
            assert 0 <= d <= m and (m == 0) == (d == 0) and 0 <= h <= m
            assert not empty or not m
            assert d <= m - h + int(h > 0)
            assert not (0 < h < m) or d >= 2
            assert not strict or m == h == d == 1
            assert single == int(m > 0 and h == m) and fmt == single - strict
            raw = Fraction(h, m) if m else Fraction()
            assert (float(row[-2]), float(row[-1])) == (
                round(100 * float(raw), 2),
                100 * strict,
            )
            metrics.append(
                (
                    raw,
                    strict,
                    single,
                    m >= 2,
                    d >= 2,
                    0 < h < m,
                    fmt,
                    m == 0,
                    empty,
                    cut,
                    0 if external else attempts - 1,
                    prompt,
                    tokens,
                )
            )
        sums = list(map(sum, zip(*metrics)))
        (
            ratio,
            exact,
            single,
            multi,
            distinct,
            partial,
            fmt,
            missing,
            empty,
            cut,
            retries,
            prompt,
            tokens,
        ) = sums
        # The gap splits into full numeric hits with other text and partial credits.
        partial_mass = sum(x[0] for x in metrics if x[5])
        assert ratio - exact == fmt + partial_mass and partial <= distinct <= multi
        old = round(100 * sum(float(x[0]) for x in metrics) / n, 2)
        assert abs(float(ratio) * 100 / n - old) <= 0.00500001
        for rev in (1, 2, 3):
            assert totals[rev, 0, task] == (n, old, round(100 * exact / n, 2))
        print(
            "task",
            task,
            "n",
            n,
            "2+ blocks/distinct/partial/no digits/empty",
            multi,
            distinct,
            partial,
            missing,
            empty,
            "original/strict/single sums",
            str(ratio),
            exact,
            single,
        )
        print(
            "  % original/strict/single",
            old,
            100 * exact / n,
            100 * single / n,
            "gap pp format+partial",
            100 * fmt / n,
            float(100 * partial_mass / n),
        )
        if external:
            if task == 3:
                assert metrics[166][:6] == (Fraction(1, 2), 0, 0, True, True, True)
                assert metrics[174][:6] == (Fraction(1), 0, 1, False, False, False)
                assert ratio == Fraction(3, 2) and exact == 0 and single == 1
                print("  card: 167 + 175 = 1/2 + 1. Other 198 sum to 0.")
            print("  generation details unavailable in external archive")
            continue
        print(
            "  length stops/retries",
            cut,
            retries,
            "prompt/generated total",
            prompt,
            tokens,
            "max prompt",
            max(x[11] for x in metrics),
        )


def verify_space(folder, external):
    prefix = "archive_" if external else ""
    values = read(
        folder / (prefix + "spacing.csv"),
        "row,spaced,original_pct,strict_pct,allowed_pct".split(","),
    )
    rows = read(folder / (prefix + "rows.csv"), FIELDS)
    assert len(rows) == 600 and len(values) == 200
    relaxed = []
    for i, (v, r) in enumerate(zip(values, rows[400:], strict=True), 1):
        assert (int(r[0]), int(r[1]), int(v[0])) == (3, i, i)
        spaced = int(v[1])
        assert spaced in (0, 1)
        assert not spaced or (int(r[7]) == 1 and not int(r[10]))
        normalized = int(r[10]) or (spaced and int(r[11]))
        assert list(map(float, v[2:])) == [float(r[13]), float(r[14]), 100 * normalized]
        relaxed.append(normalized)
    shapes = sum(int(r[1]) for r in values)
    if external:
        assert shapes == sum(relaxed) == 0
    else:
        assert shapes == 200 and sum(relaxed) == 199 and relaxed[180] == 0
    print(
        prefix + "spacing.csv",
        "Chinese exact space shape count",
        shapes,
        "normalized correct",
        sum(relaxed),
        "/ 200",
    )


def main():
    if not __debug__:
        sys.exit("Assertions are required.")
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=HERE)
    parser.add_argument(
        "--limit", type=int, default=200, choices=range(201), metavar="N"
    )
    parser.add_argument("--pdf", type=Path, help="optional, requires pdftotext")
    parser.add_argument(
        "--external", action="store_true", help="check a rerun of the archive only"
    )
    args = parser.parse_args()
    if args.pdf:
        table(args.pdf)
    grid()
    verify(args.input, args.limit, args.external)
    if args.input.resolve() == HERE and not args.external:
        assert all(
            (HERE / f).is_file() for f in ("archive_rows.csv", "archive_scores.csv")
        )
    if (args.input / "archive_rows.csv").exists() and not args.external:
        print("Third-party archive, analyzed separately")
        verify(args.input, 200, True, "archive_")
    if args.input.resolve() == HERE and args.limit == 200 and not args.external:
        verify_space(HERE, False)
        verify_space(HERE, True)


if __name__ == "__main__":
    main()
