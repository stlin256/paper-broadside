"""Audit capitalization after the fixed Listen-to-Reason shuffle.
Original code, MITNC-1.0. See README for versions and scope.
Only metadata, the ZIP central directory, and pinned Python sources are read.
"""
import argparse
import ast
import csv
import hashlib
from pathlib import Path
import random
import re
import struct
import sys
from tempfile import TemporaryDirectory
import urllib.request

import numpy as np
import pandas as pd

HF = ("https://huggingface.co/datasets/gamma-lab-umd/MMAU-Pro/resolve/"
      "b8516c217464d53be36d6dc334fda3cd578ed103/")
SRC = ("https://raw.githubusercontent.com/poonehmousavi/listen-to-reason/"
       "f310606f1680f062787b71bc3393e371c71260e5/")
FILES = {
    "test.parquet": (HF + "test.parquet", "6a0d3d5ded7ea0ced0aa73365a75804a9eeec19db00216890b2349975d097c97"),
    "zipdir.bin": (HF + "data.zip", "66291d16704e0243c7b413e45f46d771d3f949392e51b2b27d0392eed5078c2a"),
    "benchmarks.py": (SRC + "l2r/benchmarks.py", "618662e50c49c9075ab4b7560af419a38f1fbbcdcb90b241ef50539d7ca603c4"),
    "reader.py": (SRC + "l2r/reason/reader.py", "40022bffbbfdc87e1942262003deb50c03be59c8f343ec16e256ae3e0f947d1c"),
    "audio_llm.py": (SRC + "baselines/audio_llm.py", "1783ee3f1d294b2f7e1dc00a08931d4dbb9c504ff0481966727f0853c2ec813f"),
}


def obtain(folder, offline):
    for name, (url, digest) in FILES.items():
        if offline:
            raw = (offline / name).read_bytes()
        else:
            tail = name == "zipdir.bin"
            headers = {"Range": "bytes=-731370"} if tail else {}
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=90) as res:
                if tail and (res.status != 206 or
                             res.headers.get("Content-Range") != "bytes 47505508040-47506239409/47506239410"):
                    raise RuntimeError("The server did not honor the directory-only byte range.")
                raw = res.read(731370 if tail else 2000000)
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Source mismatch: " + name)
        (folder / name).write_bytes(raw)


def directory(raw):
    # ZIP64 central directory. Read names only, never unpack any member.
    names = set()
    pos = 0
    while raw[pos:pos + 4] == b"PK\x01\x02":
        size, extra, comment = struct.unpack_from("<HHH", raw, pos + 28)
        names.add(raw[pos + 46:pos + 46 + size].decode("utf-8"))
        pos += 46 + size + extra + comment
    assert pos == 731272 and raw[pos:pos+4] == b"PK\x06\x06" and len(names) == 5788
    return names


def parts(path, functions, constants, **namespace):
    # Execute only listed definitions in the hash-pinned sources.
    tree = ast.parse(path.read_bytes())
    tree.body = [n for n in tree.body if
                 (isinstance(n, ast.FunctionDef) and n.name in functions) or
                 (isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
                  and n.targets[0].id in constants)]
    exec(compile(tree, path.name, "exec"), namespace)
    return namespace


def choose(flags):
    """The only prediction input is a tuple of booleans in displayed order."""
    return flags.index(True) if sum(flags) == 1 else 0


def run(folder):
    names = directory((folder / "zipdir.bin").read_bytes())

    class Entry:
        def __init__(self, name):
            self.name = name

        def exists(self):
            return self.name in names

    def data(dataset, name):
        assert dataset == "MMAU-Pro"
        return folder / name if name == "test.parquet" else Entry(name)

    loader = parts(folder / "benchmarks.py",
                   {"_norm", "choices_str", "match_gold", "shuffle_options", "_item", "load_mmaupro"},
                   {"SHUFFLE_SEED", "LETTERS"}, data=data, random=random, re=re)
    reader = parts(folder / "reader.py", {"user_text", "accuracy"},
                   {"ASK", "EXPLAIN", "STRICT"}, np=np)
    extract = parts(folder / "audio_llm.py", {"_norm", "extract_letter"}, {"_CONCLUSION"}, re=re)
    raw = pd.read_parquet(folder / "test.parquet")
    spatial = raw[raw.category == "spatial_audio"]
    assert len(raw) == 5305 and len(spatial) == 325 and raw.id.is_unique
    assert all(len(paths) == 1 and paths[0] in names for paths in spatial.audio_path)
    assert loader["SHUFFLE_SEED"] == 20260925
    items = loader["load_mmaupro"]()
    assert len(items) == 4133
    metadata = {r.id: r for r in raw.itertuples(index=False)}
    records = []
    for item in items:
        if item["group"] not in ("spatial_audio","music"): continue
        r = metadata[item["id"]]
        opts = item["choices"]
        # Compare the actual displayed option line with and without case.
        # Option letters and the loader's original gold remain fixed.
        guesses = {}
        for rule in ("caps", "lower"):
            text = item["choices_str"]
            if rule == "lower":
                text = text.lower()
            prompt = reader["user_text"](dict(item, choices_str=text), "", "ours")
            line = prompt.removeprefix(item["question"] + "\n").split("\n\n", 1)[0]
            assert text == line
            flags = tuple(ch.isupper() for ch in re.findall(r"(?:^|  )\([a-z]\) (.)", line))
            expected = tuple(bool(v) and v[0].isupper() and rule == "caps" for v in opts.values())
            assert flags == expected,(item["group"], flags, expected)
            if rule == "caps":
                unique = sum(flags) == 1
            guesses[rule] = list(opts)[choose(flags)]
        guesses["first"] = "a"
        parsed = {k: extract["extract_letter"]("(" + v + ")", item["options_norm"])
                  for k, v in guesses.items()}
        assert guesses == parsed and parsed["first"] == parsed["lower"]
        if r.category == "spatial_audio":
            # Alternative: cap-only rule without fallback. Under any permutation
            # the single uppercase-initial text stays attached to the same label.
            assert len(set(v.lower() for v in opts.values())) == len(opts)
            assert opts[item["gold"]].lower() == r.answer.strip().lower()
        records.append(dict(group=r.category, duration=r.length_type, unique=unique,
                            n=len(opts), gold=item["gold"], **parsed))
    subset = [x for x in records if x["group"] == "spatial_audio"]
    assert len(subset) == 321
    unique = [x for x in subset if x["unique"]]
    groups = {"spatial": subset, "unique": unique,
              "other": [x for x in subset if not x["unique"]],
              "unique_non_a": [x for x in unique if x["caps"] != "a"]}
    for n in (2, 3, 4, 8):
        groups[f"options_{n}"] = [x for x in subset if x["n"] == n]
    for d in ("short", "medium"):
        groups[d] = [x for x in subset if x["duration"] == d]
    for label in ("music",):
        ref = [x for x in records if x["group"] == label]
        groups[label] = ref
        groups[label + "_unique"] = [x for x in ref if x["unique"]]
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["group", "n", "first", "caps", "lower", "gains", "losses",
                     "unique_a", "unique_b", "unique_c", "unique_d", "unique_later",
                     "first_accuracy", "caps_accuracy", "lower_accuracy"])
    for name, group in groups.items():
        def count(key):
            return sum(x[key] == x["gold"] for x in group)
        def acc(key):
            value = reader["accuracy"](group, key)
            assert value == round(count(key) / len(group), 4)
            return f"{value:.4f}"
        gains = sum(x["first"] != x["gold"] == x["caps"] for x in group)
        losses = sum(x["first"] == x["gold"] != x["caps"] for x in group)
        distribution = [sum(x["unique"] and x["caps"] in block for x in group)
                        for block in ("a", "b", "c", "d", "efghijklmnopqrstuvwxyz")]
        writer.writerow([name, len(group), count("first"), count("caps"), count("lower"),
                         gains, losses, *distribution, acc("first"), acc("caps"), acc("lower")])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to keep assertions enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Local directory of the five pinned inputs")
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        obtain(Path(temp), args.source)
        run(Path(temp))
