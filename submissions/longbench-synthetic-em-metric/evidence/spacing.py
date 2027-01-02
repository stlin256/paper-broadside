"""Post-hoc test. Chinese passage retrieval only. Changes one scorer line.

Run with python -IB and the same environment as reproduce.py. No model calls.
Input: either the third-party directory or the original private generation files.
"""

import argparse
import csv
import hashlib
import io
import os
from pathlib import Path
import re
import runpy
import sys

HERE = Path(__file__).resolve().parent


def additional_space(code):
    lines = code.splitlines(keepends=True)
    assert len(lines) >= 73 and b"dataset2metric[dataset]" in lines[72]
    # Reference strings checked below, e.g. the synthetic string 段落7.
    lines[72] = (
        b"            score = max(score, float(prediction.strip() == ground_truth.strip() or "
        b"(dataset == 'passage_retrieval_zh' and prediction.strip() == "
        b"ground_truth[:2] + ' ' + ground_truth[2:])))\n"
    )
    return b"".join(lines)


def main():
    if not __debug__:
        sys.exit("Do not disable assertions.")
    p = argparse.ArgumentParser()
    p.add_argument("clone", type=Path)
    p.add_argument("data", type=Path)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--private", type=Path)
    group.add_argument("--external", type=Path)
    p.add_argument("--out", type=Path, help="Write a new file instead of comparing.")
    args = p.parse_args()
    os.umask(0o077)
    # Load our local scoring harness without adding the working directory to sys.path.
    harness = HERE / "reproduce.py"
    assert (
        hashlib.sha256(harness.read_bytes()).hexdigest()
        == "3f72676e653fbc862119b93bfccc6282c8f11a634aedde1cc1f44e1accf85bf9"
    )
    lib = runpy.run_path(str(harness))
    keys, blobs = lib["get_sources"](args.clone)
    if args.private:
        live = lib["private_rows"](blobs[1], keys, args.data, args.private, 200)
        dest = HERE / "spacing.csv"
    else:
        live, _ = lib["stored_rows"](args.external, args.data, keys)
        dest = HERE / "archive_spacing.csv"
    samples = [[x[0] for x in task] for task in live]
    zh = samples[2]
    assert len(zh) == 200 and all(
        re.fullmatch(r"段落[0-9]+", row["answers"][0]) for row in zh
    )
    a = "段落7"
    # Canonical, one ASCII space, wrong digit, two spaces, tab, prose, zero, two answers.
    probe = [
        a,
        "段落 7",
        "段落 8",
        "段落  7",
        "段落\t7",
        "例 " + a,
        "段落 07",
        "段落 7 段落8",
    ]
    cases = {
        0: samples,
        1: [
            [dict(pred=ref, answers=[ref], all_classes=None, length=0)]
            for ref in lib["GOLD"][:2]
        ]
        + [[dict(pred=x, answers=[a], all_classes=None, length=0) for x in probe]],
    }
    baseline = None
    for rev, blob in enumerate(blobs, 1):
        raw = blob["eval.py"]
        changes = [raw, lib["variant"](raw), additional_space(raw)]
        assert all(
            sum(x != y for x, y in zip(raw.splitlines(), src.splitlines(), strict=True))
            == 1
            for src in changes[1:]
        )
        results = [lib["evaluate"]({**blob, "eval.py": src}, cases) for src in changes]
        if baseline is not None:
            assert baseline == results
        baseline = results
        before, strict, allowed = results
        assert strict[1, 2][1] == [100, 0, 0, 0, 0, 0, 0, 0]
        assert allowed[1, 2][1] == [100, 100, 0, 0, 0, 0, 0, 0]
        assert before[1, 2][1] == [100, 100, 0, 100, 100, 100, 0, 50]
        for t in [0, 1]:
            assert strict[0, t] == allowed[0, t]
        print(
            "revision",
            rev,
            "Chinese original/strict/space %",
            [v[0, 2][0] for v in results],
        )
    print("space variant SHA256", hashlib.sha256(changes[2]).hexdigest())
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(["row", "spaced", "original_pct", "strict_pct", "allowed_pct"])
    for i, row in enumerate(zh, 1):
        text = row["pred"].strip()
        spaced = int(bool(re.fullmatch(r"段落 [0-9]+", text)))
        numbers = [r[0, 2][1][i - 1] for r in baseline]
        expected = text.replace(" ", "", 1) if spaced else text
        assert numbers[2] == 100 * int(expected == row["answers"][0])
        writer.writerow([i, spaced, *numbers])
    data = table.getvalue().encode()
    if args.out:
        with args.out.open("xb") as f:
            f.write(data)
    else:
        assert data == dest.read_bytes()
    print("200 Chinese rows", hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
