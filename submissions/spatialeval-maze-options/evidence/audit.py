"""Recount Wang et al. (NeurIPS 2024), Maze-Nav. Python 3.12, pyarrow 25.0.1.
python audit.py [--cache DIR] [--verify-modalities] > results.csv
Only the question suffix goes to blind(). No inference service or GPU.
SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""
import argparse
import csv
from collections import Counter
import hashlib
import re
import shutil
import sys
from fractions import Fraction
from pathlib import Path
from urllib.request import urlopen

import pyarrow.parquet as pq

REV = "59ce0450bf65ae8dfa3590062442cf642474d7fe"
DATA = f"https://huggingface.co/datasets/MilaWang/SpatialEval/resolve/{REV}"
DIGESTS = {
    "tqa": ["b4cc6049910f396a5b3ea4640c341f1abad9bc15732cbf4b385f064fcb2e7f32"],
    "vqa": ["624aad413e7eb5dbd4e234ac2a36945b9be2280a9d1c8972c1f2fc886b27b897",
            "b9301e70fd79ec1f828ad04100bb6b546a76bcdf15bae71b9aded77b98d27add"],
    "vtqa": ["a77d3aae86874e952fd0210790f23fe11f3e3f739f1ad17b7cd6e2bc6e741fd7",
             "2558b19f996bb72a7ac82124b9f8ed8cea806c4abacb1e9b05f3b059798d8896"]}
COLUMNS = ["id", "text", "oracle_option", "oracle_answer", "oracle_full_answer"]
INDEX = [(i, k) for i in range(500) for k in range(3)]


def fetch(path, url, digest):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(url, timeout=180) as src, path.open("xb") as dst:
            shutil.copyfileobj(src, dst, 1 << 20)
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise ValueError(f"Check source, delete incomplete cache file and retry: {path}")
    return path


def dataset(cache, mode):
    rows = {}
    for part, digest in enumerate(DIGESTS[mode]):
        filename = f"{mode}/test-{part:05d}-of-{len(DIGESTS[mode]):05d}.parquet"
        path = fetch(cache / filename, f"{DATA}/{filename}", digest)
        for r in pq.read_table(path, columns=COLUMNS).to_pylist():
            if not r["id"].startswith("mazenav."):
                continue
            _, fmt, i, k = r["id"].split(".")
            key = (int(i), int(k))
            assert fmt == mode and key not in rows
            rows[key] = r
    assert set(rows) == set(INDEX)
    return rows


def options(row):
    _, suffix = row["text"].split("Available options:")
    pairs = [re.fullmatch(r"([A-D])\. (\d+|Yes|No)\.?", s.strip()).groups()
             for s in suffix.strip().splitlines()]
    letters, values = zip(*pairs)
    assert "".join(letters) in ("AB", "ABCD") and len(values) == len(set(values))
    return values


def blind(values):
    if all(v.isdigit() for v in values):
        return min(values, key=int)
    assert set(values) == {"Yes", "No"}
    return "Yes"


def maze(r):
    return r["text"].split("ASCII code:\n")[1].split(", where")[0]


def solve(grid, question):
    # East, south, west, north in clockwise order. Row number increases downward.
    cells = {(x, y): c for y, line in enumerate(grid.splitlines())
             for x, c in enumerate(line) if c in "SXE"}
    start, = [p for p in cells if cells[p] == "S"]
    end, = [p for p in cells if cells[p] == "E"]
    pos = start
    route = []
    while pos != end:
        del cells[pos]
        x, y = pos
        adj = [(x+1, y), (x, y+1), (x-1, y), (x, y-1)]
        (d, pos), = [(i, p) for i, p in enumerate(adj) if p in cells]
        route.append(d)
    assert len(cells) == 1
    turns = [(b-a) % 4 for a, b in zip(route, route[1:])]
    assert 2 not in turns
    targets = {"directly above": (0, -1), "directly below": (0, 1),
               "directly to the left": (-1, 0), "directly to the right": (1, 0),
               "to the top left": (-1, -1), "to the top right": (1, -1),
               "to the bottom left": (-1, 1), "to the bottom right": (1, 1)}
    expected, = [v for wording, v in targets.items() if wording in question]
    actual = tuple((b > a) - (b < a) for a, b in zip(start, end))
    return str(turns.count(1)), str(sum(t != 0 for t in turns)), (
        "Yes" if actual == expected else "No")


def signature(r):
    return options(r), tuple(r[k] for k in COLUMNS[2:])


def extended(cache, rows, vqa):
    # Earlier TQA release and the derivative Navigation split, NOT extra trials.
    old = fetch(cache / "extra/october.parquet",
                "https://huggingface.co/datasets/MilaWang/SpatialEval/resolve/"
                "2411c4ccdd21ad17d1086266a2da5ef7263bdd89/tqa/test-00000-of-00001.parquet",
                "8b653b05ff560822f82e6889a4b35f3f21261e39ecb462e2eb82dd8514510428")
    before = {r["id"].replace("spatialmaze.", "mazenav."): r
              for r in pq.read_table(old, columns=COLUMNS).to_pylist()
              if r["id"].startswith("spatialmaze.")}
    assert len(before) == len(rows)
    assert all(r[k] == before[r["id"]][k] for r in rows.values() for k in COLUMNS[1:])
    print("October archive matched", len(before), file=sys.stderr)
    gap = fetch(cache / "extra/nav.parquet",
                "https://huggingface.co/datasets/stogian/srbenchv3/resolve/"
                "70c0b0ea5d2b5e67bdb15e159fabc1aca826ac56/data/test-00000-of-00001.parquet",
                "0afcd446f2a5dca589d0d6bdf5264937905c35e9d3b5b0ec11bd712fc892c6dc")
    data = pq.read_table(gap, columns=["question", "answer", "split"]).to_pylist()
    nav = [(r["question"], r["answer"]) for r in data if r["split"] == "nav"]
    assert len(nav) == 400 and Counter(nav) <= Counter(
        (r["text"], r["oracle_option"]) for r in vqa.values())
    groups = {4: [], 2: []}
    for text, answer in nav:
        opts = options({"text": text})
        assert answer in "ABCD"[:len(opts)] and len(answer) == 1
        groups[len(opts)].append(opts["ABCD".index(answer)] == blind(opts))
    print("Navigation texts and keys matched, including multiplicity", file=sys.stderr)
    print("scope,n,uniform_expected_hits,min_or_yes,accuracy_pct", file=sys.stderr)
    for name, sizes in [("four", [4]), ("two", [2]), ("total", [4, 2])]:
        n = sum(len(groups[k]) for k in sizes)
        expected = sum(Fraction(len(groups[k]), k) for k in sizes)
        hits = sum(sum(groups[k]) for k in sizes)
        print(name, n, expected, hits, f"{100*hits/n:.4f}", sep=",", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("spatialeval-cache"))
    ap.add_argument("--verify-modalities", action="store_true", help="extra 1.43 GB")
    ap.add_argument("--extended", action="store_true", help="include modalities and history, extra 1.83 GB")
    args = ap.parse_args()
    rows = dataset(args.cache, "tqa")
    opts = {idx: options(rows[idx]) for idx in INDEX}
    guesses = {idx: blind(v) for idx, v in opts.items()}
    if args.verify_modalities or args.extended:
        for mode in ["vqa", "vtqa"]:
            other = dataset(args.cache, mode)
            assert all(signature(other[j]) == signature(rows[j]) for j in INDEX)
            if args.extended and mode == "vqa":
                extended(args.cache, rows, other)
            print(mode, len(other), "matched by scene and question", file=sys.stderr)
    seen, first, truth = set(), [], {}
    for i in range(500):
        grid, = {maze(rows[i, k]) for k in range(3)}
        if grid not in seen:
            first.append(i)
            seen.add(grid)
        q = [rows[i, k]["text"].split("information.")[-1].split("Available")[0]
             for k in range(3)]
        assert "right turns" in q[0] and "total turns" in q[1] and "exit" in q[2]
        for k, ans in enumerate(solve(grid, q[2])):
            values = opts[i, k]
            assert len(values) == (4, 4, 2)[k]
            letter = "ABCD"[values.index(ans)]
            assert signature(rows[i, k])[1] == (letter, ans, f"{letter}. {ans}")
            truth[i, k] = ans
    for i in (0, 1):
        print(i, [(opts[i, k], truth[i, k]) for k in range(3)], file=sys.stderr)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["selection", "question", "items", "path_label_matches",
                     "uniform_expected_hits", "always_A", "min_or_yes", "accuracy_pct",
                     "max_or_no", "zero_labels", "positive_items", "min_correct_positive"])
    for group, ids in [("all", range(500)), ("first_per_grid", first)]:
        for k, label in enumerate(["right", "total", "relative", "pooled"]):
            keys = [(i, t) for i in ids for t in range(3) if t == k or k == 3]
            expected = sum(Fraction(1, len(opts[j])) for j in keys)
            hits = sum(guesses[j] == truth[j] for j in keys)
            flip = sum((max(opts[j], key=int) if j[1] < 2 else "No") == truth[j]
                       for j in keys)
            positive = [j for j in keys if j[1] < 2 and int(truth[j]) > 0]
            writer.writerow([group, label, len(keys),
                             sum(truth[j] == rows[j]["oracle_answer"] for j in keys),
                             expected, sum(opts[j][0] == truth[j] for j in keys),
                             hits, f"{100*hits/len(keys):.4f}", flip,
                             sum(truth[j] == "0" for j in keys), len(positive),
                             sum(guesses[j] == truth[j] for j in positive)])


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O so validation is enabled.")
    main()
