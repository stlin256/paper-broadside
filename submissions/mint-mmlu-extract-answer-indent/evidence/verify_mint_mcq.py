"""Compare the numerical cells in ICLR 2024 MINT Tables 2, 3 and 4.
Optional extraction takes a pinned PDF and Poppler's pdftotext -layout.
No article, model answer or prompt text is written out.
"""

import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
from math import isclose
from pathlib import Path

HERE = Path(__file__).resolve().parent
PDFS = {
    "0ac50047b3b19a3a5df73bd585aaa3bb83a1cfe2441017a98c7ca5f33fc8b0d8": "ICLR",
    "ea6151e48eddc20511545e7e120e8e08b9d9d5dff192c0c6ebadabc7805a875b": "v3",
    "56484353379e37d28d540235480607a8de0ff2b53e73e8005ce58adf445a86a2": "v2",
}
# One-based model numbers in the print order of Tables 2 and 3, followed by
# the extra provider in Table 4. These are archive paths, never model calls.
MODELS = [
    "CodeLlama-" + s + "b" + v + "-hf"
    for s in ("7", "13", "34")
    for v in ("", "-Instruct")
]
MODELS += [
    "Llama-2-" + s + "b" + v + "-hf" for s in ("7", "13", "70") for v in ("", "-chat")
]
MODELS += [
    "lemur-70b-v1",
    "lemur-70b-chat-v1",
    "vicuna-7b-v1.5",
    "vicuna-13b-v1.5",
    "chat-bison-001",
    "claude-2",
    "claude-instant-1",
    "gpt-3.5-turbo-0613",
    "gpt-4-0613",
    "gpt-3.5-turbo-16k-0613",
]
PROVIDERS = [21, 19, 22, 5, 11, 12, 6]
MMLU = "/reasoning/mmlu/results.jsonl"


def runs(manifest):
    paths = [line.split("  ", 1)[1] for line in manifest.read_text().splitlines()]
    return sorted(p[: -len(MMLU)] for p in paths if p.endswith(MMLU))


def identify(index, m, k=5, feedback=0):
    label = (
        "F=None" if not feedback else "F=" + MODELS[feedback - 1] + "/PHF=no_GT-textual"
    )
    cap = 1 if k == 1 else 2
    path = f"data/outputs/{MODELS[m - 1]}/{label}/max{k}_p{cap}+tool+cd"
    return index.index(path) + 1


def extract(source):
    result = {}
    for t in (2, 3, 4):
        body = source.split(f"Table {t}:", 1)[1].split("\f", 1)[0]
        candidates = []
        for row in body.splitlines():
            text = (
                row.replace("gpt-3.5", "gpt3")
                .replace("Vicuna-v1.5", "Vicuna")
                .replace("−", "-")
            )
            if t == 4:
                # Exclude the separate Table 5 printed to the right.
                text = text[:59]
            nums = re.findall(r"[+-]?\d+\.\d+", text)
            if (
                (
                    t == 2
                    and (
                        len(nums) == 7
                        or (re.match(r"^\s*gpt-4-0613\s+-\s+-", row) and len(nums) == 1)
                    )
                )
                or (t == 3 and "feedback" in row and len(nums) == 4)
                or (t == 4 and len(nums) == 2)
            ):
                candidates.append(list(map(float, nums)))
        if (
            list(map(len, candidates))
            != {2: [7] * 20 + [1], 3: [4] * 63, 4: [2] * 7}[t]
        ):
            raise ValueError(
                "Unexpected PDF layout.",
                t,
                len(candidates),
                [len(i) for i in candidates],
            )
        result[t] = candidates
    return result


def digest(table):
    flat = [round(v * 100) for row in table for v in row]
    return hashlib.sha256(json.dumps(flat, separators=(",", ":")).encode()).hexdigest()


def project(nb, index, version=0):
    """Reproduce formatting in notebook cells 31, 38, 40 and 45, zero-based."""
    lookup = {
        int(row[0]): list(map(float, row[2:])) for row in nb if int(row[1]) == version
    }

    def fetch(m, k=5, f=0):
        return lookup[identify(index, m, k, f)]

    def one(v):
        return float(format(v, ".1f"))

    result = {2: [], 3: [], 4: []}
    for m in range(1, 22):
        base = fetch(m)
        fed = fetch(m, 5, 21)
        if m < 21:
            scores = [one(fetch(m, k)[3]) for k in range(1, 6)]
            result[2].append(scores + [one(base[-2]), float(format(base[-1], ".2f"))])
        else:
            result[2].append([one(base[3])])
        result[3].append([one(v) for v in base[:4]])
        result[3].append([one(v) for v in fed[:4]])
        result[3].append([one(y - x) for x, y in zip(base[:4], fed[:4])])
    student = fetch(20)[3]
    for p in PROVIDERS:
        result[4].append(
            [one(fetch(p)[3] - student), one(fetch(20, 5, p)[3] - student)]
        )
    return result


def diff(a, b, t):
    return [
        (i, j, x, y)
        for i, (r1, r2) in enumerate(zip(a[t], b[t], strict=True), 1)
        for j, (x, y) in enumerate(zip(r1, r2, strict=True), 1)
        if x != y
    ]


# The following checks use only Python's standard library and the public numeric
# evidence. They do not re-parse strings hidden from the published files.
DIGESTS = {
    2: "ff19bc1b77f2b489217483d260deb2fb48bb682b894f8227554bd5fe7bcbb6f5",
    3: "5b1f4a5c8c73a16c743c7296c24cb98ac64e36b7b509bb302f13859a4fc16e09",
    4: "31d8b6c98c347bc8d13d8b1bf6109f40462713f5d3d17bd464aaa320e01aff3f",
}
SIZES = [49, 48, 43, 100, 134, 45, 91]
DEN = [76, 316, 134, 136, 586]
COLUMNS = (
    "source,table,model,setting,metric,run,subtract,den,old_n,new_n,low_n,high_n,clear_n,"
    "paper,display_old,display_new,old,new,low,high,clear,rank_old,rank_new,rank_best,"
    "rank_worst,rank_clear,group_old,group_new,group_best,group_worst,group_clear"
).split(",")


def lin(x):
    """Exact least-squares coefficients for k=1..5 (slope in percentage points)."""
    dot = sum((i - 3) * y for i, y in enumerate(x, 1))
    variance = 5 * sum(y * y for y in x) - sum(x) ** 2
    assert variance > 0
    return Fraction(10 * dot, 586), Fraction(dot * dot, 2 * variance)


def numeric(path):
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    assert all(
        len(r) == len(rows[0]) and all(re.fullmatch(r"-?\d+(\.\d+)?", v) for v in r)
        for r in rows[1:]
    )
    return rows[1:]


def verify_data(name, index, folder):
    rows = [list(map(int, r)) for r in numeric(folder / (name + ".csv"))]
    nb = numeric(folder / (name + "_nb.csv"))
    others = json.loads((folder / (name + "_other.json")).read_text())
    assert len(rows) == 76 * len(index) and len(others) == len(index)
    assert len(index) == (315 if name == "repo" else 151)
    counts, breakdown, complete, tool_diff = {}, {}, set(), set()
    all_changed = []
    proxy = too_late = tries_left = 0
    for i, path in enumerate(index, 1):
        group = rows[(i - 1) * 76 : i * 76]
        k, cap = map(
            int,
            re.fullmatch(r"max(\d+)_p(\d+)\+tool\+cd", path.split("/")[-1]).groups(),
        )
        for item, r in enumerate(group):
            (
                run,
                q,
                steps,
                attempts,
                logged,
                old,
                new,
                again,
                kind,
                also,
                marks,
                leading,
                exact,
                empty,
                error,
                tools,
                parsed,
                closed,
                letter,
                segments,
            ) = r
            assert run == i and q == item and 0 <= closed <= attempts <= cap
            assert 0 <= steps <= k and attempts <= steps
            assert 0 <= tools <= steps - attempts and 0 <= parsed <= steps - attempts
            assert 0 <= empty <= steps and 0 <= segments
            assert all(
                v in (0, 1)
                for v in (logged, old, new, again, also, leading, exact, error, letter)
            )
            assert logged == old and old >= new and not (old and error)
            changed = old - new
            assert again == int(changed and attempts < cap and steps < k)
            assert exact == int(kind == 1)
            if tools != parsed:
                tool_diff.add(i)
            if changed:
                assert (
                    kind in (1, 2, 3, 4) and marks >= 1 and segments > 0 and closed > 0
                )
                if kind <= 2:
                    assert leading and not also and marks == 1 and segments == 1
                all_changed.append(r)
                proxy += int(closed < cap)
                tries_left += int(attempts < cap)
                too_late += int(attempts < cap and steps == k)
            else:
                assert not any((kind, also, marks, leading, exact, letter))
        parts = others[i - 1]
        assert len(parts) == 7 and all(
            len(col) in (0, n) for col, n in zip(parts, SIZES)
        )
        assert all(
            isinstance(v, int) and not isinstance(v, bool) and v in (0, 1)
            for col in parts
            for v in col
        )
        breakdown[i] = group
        if not all(parts):
            assert [j for j, col in enumerate(parts) if not col] == [2, 4]
            continue
        complete.add(i)
        reason = sum(map(sum, parts[:4]))
        decision, code = sum(parts[4]), sum(map(sum, parts[5:]))
        base = [0, reason, decision, code, reason + decision + code]
        old, new, room, clear = (sum(r[j] for r in group) for j in (5, 6, 7, 12))
        # Raw counts in order: original, frozen, minimum, maximum, clear-only sensitivity.
        counts[i] = [
            tuple(
                n + (a if j in (0, 1, 4) else 0)
                for a in (old, new, new, new + room, old - clear)
            )
            for j, n in enumerate(base)
        ]
    assert len(complete) == (300 if name == "repo" else 151)
    assert len(nb) == 2 * len(complete)
    observed = set()
    web_diff = []
    web_n = 0
    for row in nb:
        i, version = map(int, row[:2])
        assert i in complete and version in (0, 1) and (i, version) not in observed
        observed.add((i, version))
        for j in range(1, 5):
            # Independent micro-averages, following pandas .mean()*100 then .round(2).
            base = counts[i][j][version] / DEN[j] * 100
            computed = round(base * 100) / 100
            assert computed == float(row[1 + j]), (i, version, j, computed, row[1 + j])
            web = float(row[5 + j])
            if version == 0 and web != -1:
                web_n += 1
                if web != computed:
                    web_diff.append((i, j))
        if float(row[-1]) != -99:
            seq = [
                index.index(
                    index[i - 1].split("/max")[0]
                    + f"/max{k}_p{1 if k == 1 else 2}+tool+cd"
                )
                + 1
                for k in range(1, 6)
            ]
            y = [round(counts[r][4][version] / 586 * 100 * 100) for r in seq]
            _, r2 = lin(y)
            slope = sum((k - 3) * rate for k, rate in enumerate(y, 1)) / 1000
            assert isclose(float(row[-2]), slope, abs_tol=1e-9)
            assert isclose(float(row[-1]), float(r2), abs_tol=1e-9)
    total = [sum(r[j] for r in rows) for j in (4, 5, 6, 7, 12, 13, 14)]
    assert total == (
        [7429, 7429, 6471, 517, 410, 243, 485]
        if name == "repo"
        else [3618, 3618, 3269, 170, 121, 0, 183]
    )
    assert tries_left - too_late == total[3]
    assert (proxy, tries_left, too_late) == (
        (802, 788, 271) if name == "repo" else (304, 301, 131)
    )
    assert Counter(r[8] for r in all_changed) == dict(
        enumerate((410, 61, 336, 151) if name == "repo" else (121, 21, 136, 71), 1)
    )
    assert (web_n, len(web_diff)) == ((208, 0) if name == "repo" else (168, 14))
    assert sum(r[15] != r[16] for r in rows) == (1001 if name == "repo" else 0)
    used = {
        identify(index, m, k)
        for m in range(1, 22)
        for k in range(1 if m < 21 else 5, 6)
    }
    used |= {identify(index, m, 5, 21) for m in range(1, 22)}
    used |= {identify(index, 20, 5, f) for f in PROVIDERS}
    used.add(identify(index, 22))
    assert len(used) == 129 and used <= complete and not (used & tool_diff)
    print(
        name,
        "complete",
        len(complete),
        "paper settings",
        len(used),
        "website checked/different",
        web_n,
        len(web_diff),
        "log/old/new/open/exact/empty/error",
        total,
    )
    print(
        "  changes",
        len(all_changed),
        "ids",
        len(set(r[1] for r in all_changed)),
        "class",
        sorted(Counter(r[8] for r in all_changed).items()),
        "letter test",
        sum(r[18] for r in all_changed),
        "closed proxy, tries remaining, no turns, both remain",
        proxy,
        tries_left,
        too_late,
        total[3],
    )
    print(
        "  tool vs invalid split differs",
        sum(r[15] != r[16] for r in rows),
        "of which changes",
        sum(r[15] != r[16] for r in all_changed),
        "in paper settings",
        len(used & tool_diff),
    )
    for k in (1, 5):
        mask = [
            r
            for r in rows
            if index[r[0] - 1].endswith(f"/F=None/max{k}_p{1 if k == 1 else 2}+tool+cd")
        ]
        print(
            "  k",
            k,
            "no feedback",
            len(mask),
            [sum(r[j] for r in mask) for j in (5, 6, 7, 12)],
        )
    return counts, breakdown, nb, used


def rank_ranges(d, model, group):
    # Lower rank number is better. Ties share 1 + number strictly greater.
    population = [
        m for m in d if m != model and (not group or (model <= 16) == (m <= 16))
    ]
    x = d[model]
    return [
        1 + sum(d[m][a] > x[b] for m in population)
        for a, b in ((0, 0), (1, 1), (2, 3), (3, 2), (4, 4))
    ]


def subtract(a, b):
    return tuple(a[x] - b[y] for x, y in ((0, 0), (1, 1), (2, 3), (3, 2), (4, 4)))


def render(source, index, counts, before, after, printed):
    cells = defaultdict(dict)
    groups = defaultdict(dict)

    def put(t, m, s, j, run, minus, coords, values, relative=None):
        row, col = coords
        den = DEN[j] if j < 5 else 0
        rates = tuple(Fraction(100 * x, den) for x in values) if den else values
        shown = (
            [obj[t][row][col] for obj in (printed, before, after)]
            if row >= 0
            else [-99] * 3
        )
        detail = list(values) if den else [-99] * 5
        key = t, s, j
        assert m not in cells[key]
        cells[key][m] = [
            source,
            t,
            m,
            s,
            j,
            run,
            minus,
            den,
            *detail,
            *shown,
            *(format(float(v), ".8f") for v in rates),
        ]
        groups[key][m] = rates if relative is None else relative

    for m in range(1, 22):
        seq = [identify(index, m, k) for k in range(1 if m < 21 else 5, 6)]
        for k, run in enumerate(seq, 1 if m < 21 else 5):
            put(2, m, k, 4, run, 0, (m - 1, k - 1 if m < 21 else 0), counts[run][4])
        if m < 21:
            points = [counts[i][4] for i in seq]
            fits = [lin(x) for x in zip(*points)]
            # Enumerate feasible successes on the disputed unfinished cases.
            possible = [
                lin(x) for x in product(*(range(c[2], c[3] + 1) for c in points))
            ]
            for j in (0, 1):
                values = [q[j] for q in fits]
                values[2] = min(p[j] for p in possible)
                values[3] = max(p[j] for p in possible)
                put(2, m, 0, 5 + j, 0, 0, (m - 1, 5 + j), tuple(values))
        a, b = seq[-1], identify(index, m, 5, 21)
        for j in range(5):
            x, y = counts[a][j], counts[b][j]
            for s, (idx, sub, values) in enumerate(
                ((a, 0, x), (b, 0, y), (b, a, subtract(y, x)))
            ):
                coords = (3 * (m - 1) + s, j - 1) if j else (-1, -1)
                put(3, m, s, j, idx, sub, coords, values)
    shared = identify(index, 20)
    for pos, p in enumerate(PROVIDERS):
        for s, i in enumerate((identify(index, p), identify(index, 20, 5, p))):
            scores = counts[i][4]
            # The same student baseline is subtracted from every row. It cancels in ranks.
            put(
                4,
                p,
                s,
                4,
                i,
                shared,
                (pos, s),
                subtract(scores, counts[shared][4]),
                relative=scores,
            )
    rows = []
    for key in cells:
        for m, row in cells[key].items():
            ranks = rank_ranges(groups[key], m, False)
            by_type = rank_ranges(groups[key], m, True) if key[0] != 4 else [-1] * 5
            rows.append(row + ranks + by_type)
    return sorted(rows)


def check_options(records, source, index, counts, sessions):
    tests = Counter()
    simple = set()
    seen = set()
    restore = Counter()
    for src, i, q, form, correct, one in records:
        if src != source:
            continue
        assert (i, q) not in seen and 0 <= q < 76
        seen.add((i, q))
        r = sessions[i][q]
        assert r[5] and form in (1, 2) and correct in (0, 1) and one in (0, 1)
        if one:
            assert form == 2 and correct == r[6]
            if not correct:
                simple.add((i, q))
        tests[form, correct, r[6]] += 1
        if correct and not r[6]:
            assert r[8] == 4
            restore[i] += 1
    assert simple == {(i, r[1]) for i, rows in sessions.items() for r in rows if r[12]}
    assert (tests[1, 1, 0], tests[2, 1, 0]) == ((5, 2) if source == 1 else (2, 0))
    assert (tests[1, 0, 1], tests[2, 0, 1]) == ((65, 1) if source == 1 else (25, 1))
    print(
        "source",
        source,
        "text or label+text matches correct but lost",
        tests[1, 1, 0],
        tests[2, 1, 0],
        "matches wrong but kept",
        tests[1, 0, 1],
        tests[2, 0, 1],
    )
    for m in (11, 12):
        a, b = identify(index, m), identify(index, m, 5, 21)
        before, after = counts[a][4], counts[b][4]
        delta = subtract(after, before)
        print(
            "  model", m, "run IDs", a, b, "original / frozen / min / max / clear-only"
        )
        print(
            "    without",
            before,
            "with",
            after,
            "gain",
            delta,
            "gain if restoring complete correct texts",
            delta[1] + restore[b] - restore[a],
        )
        assert delta == ((52, 51, 50, 53, 50) if m == 11 else (51, 53, 52, 54, 52))
        assert delta[1] + restore[b] - restore[a] == (51 if m == 11 else 54)


def paper_only(rows, sessions, options, source):
    """Deduplicate settings reused in multiple columns or tables."""
    checks = {
        (2, 3, 4): (129, 9804, 2661, 2383, 278, 58, 82, 127, 2, 25),
        (2,): (101, 7676, 1906, 1697, 209, 49, 54, 84, 1, 23),
        (3,): (42, 3192, 1002, 901, 101, 45, 29, 57, 1, 5),
        (4,): (15, 1140, 554, 516, 38, 19, 20, 24, 0, 2),
    }
    for tables, expected in checks.items():
        ids = {r[k] for r in rows if r[1] in tables for k in (5, 6)} - {0}
        items = [r for i in ids for r in sessions[i]]
        old, new, clear, room = (sum(r[k] for r in items) for k in (5, 6, 12, 7))
        changed = [r for r in items if r[5] != r[6]]
        assert all(r[15] == r[16] for r in items)
        test = Counter(
            (correct, sessions[i][q][6])
            for src, i, q, _, correct, _ in options
            if src == source and i in ids
        )
        observed = (
            len(ids),
            len(items),
            old,
            new,
            len(changed),
            len({r[1] for r in changed}),
            clear,
            room,
            test[1, 0],
            test[0, 1],
        )
        assert observed == expected
        print(
            "  tables",
            tables,
            "groups/items/old/new/flips/IDs/clear/open/lost/kept",
            observed,
        )


def verify_all(folder, write=None):
    indexes = [runs(HERE / p) for p in ("inputs.sha256", "iclr.sha256")]
    records = [list(map(int, row)) for row in numeric(HERE / "options.csv")]
    assert len(records) == 5346 and {r[0] for r in records} == {1, 2}
    analyzed = []
    for name, index in zip(("repo", "iclr"), indexes):
        analyzed.append(verify_data(name, index, folder))
        check_options(records, len(analyzed), index, analyzed[-1][0], analyzed[-1][1])
    shared = sorted(set(indexes[0]) & set(indexes[1]))
    assert len(shared) == 143
    r0, r1 = [{name: index.index(name) + 1 for name in shared} for index in indexes]
    assert {indexes[0][i - 1] for i in analyzed[0][3]} == {
        indexes[1][i - 1] for i in analyzed[1][3]
    }
    for run in shared:
        assert [r[1:] for r in analyzed[0][1][r0[run]]] == [
            r[1:] for r in analyzed[1][1][r1[run]]
        ]
    other = [
        json.loads((folder / (n + "_other.json")).read_text()) for n in ("repo", "iclr")
    ]
    print(
        "shared",
        len(shared),
        "theoremqa files with different totals",
        sum(sum(other[0][r0[n] - 1][0]) != sum(other[1][r1[n] - 1][0]) for n in shared),
    )
    for run in shared:
        assert other[0][r0[run] - 1][1:] == other[1][r1[run] - 1][1:]
    # Compare all displayed cells to independent digests extracted from the fixed PDFs.
    printed = project(analyzed[0][2], indexes[0])
    assert {t: digest(rows) for t, rows in printed.items()} == DIGESTS
    results = []
    for s, (index, (counts, _, nb, _)) in enumerate(zip(indexes, analyzed), 1):
        old, new = project(nb, index), project(nb, index, 1)
        print(
            "source",
            s,
            "T2/3/4 old vs PDF",
            [len(diff(old, printed, t)) for t in (2, 3, 4)],
            "old vs new",
            [len(diff(old, new, t)) for t in (2, 3, 4)],
        )
        rows = render(s, index, counts, old, new, printed)
        assert len(rows) == 470
        paper_only(rows, analyzed[s - 1][1], records, s)
        results += rows
        if s == 1:
            for setting in range(3):
                for metric in (1, 4):
                    subset = [
                        dict(zip(COLUMNS, r, strict=True))
                        for r in rows
                        if r[1] == 3 and r[3] == setting and r[4] == metric
                    ]
                    assert len(subset) == 21
                    print(
                        "  table 3 setting",
                        setting,
                        "metric",
                        metric,
                        "changed scores, ranks, clear-only ranks",
                        *[
                            sum(r[a] != r[b] for r in subset)
                            for a, b in (
                                ("old_n", "new_n"),
                                ("rank_old", "rank_new"),
                                ("rank_old", "rank_clear"),
                            )
                        ],
                        "first (old/new)",
                        [
                            [r["model"] for r in subset if r[k] == 1]
                            for k in ("rank_old", "rank_new")
                        ],
                    )
            print(
                "  paper k=1 no feedback old/new/clear-only",
                [
                    sum(r[j] for r in rows if r[1] == 2 and r[3] == 1)
                    for j in (8, 9, 12)
                ],
            )
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(results)
    blob = stream.getvalue().encode()
    if write:
        with write.open("xb") as f:
            f.write(blob)
    else:
        assert (HERE / "ranks.csv").read_bytes() == blob
    print("rank rows", len(results), "SHA256", hashlib.sha256(blob).hexdigest())


def main():
    if not __debug__:
        sys.exit("Assertions are required.")
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, default=HERE)
    ap.add_argument(
        "--write",
        type=Path,
        help="write derived ranks to a NEW file instead of comparing",
    )
    ap.add_argument(
        "--pdf", type=Path, help="optional original PDF, requires pdftotext"
    )
    args = ap.parse_args()
    if args.pdf:
        key = hashlib.sha256(args.pdf.read_bytes()).hexdigest()
        if key not in PDFS:
            raise ValueError("Unexpected PDF.")
        text = subprocess.run(
            ["pdftotext", "-layout", str(args.pdf.resolve()), "-"],
            capture_output=True,
            check=True,
        ).stdout.decode()
        assert {t: digest(rows) for t, rows in extract(text).items()} == DIGESTS
        print(PDFS[key], "PDF numbers match")
    verify_all(args.input, args.write)


if __name__ == "__main__":
    main()
