"""Optional, standard-library comparison with the original inputs.
Only numerical summaries and indices. Does not import or run either repository.
"""

import argparse
import csv
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import string
import zipfile

HERE = Path(__file__).resolve().parent
TASKS = ["passage_count", "passage_retrieval_en", "passage_retrieval_zh"]
EARLY = {
    "175e6aeff489e0ed95733a055a47cb786df8ea0d": "5f97abb5457f43a28d7c15526f54ed4fe93a706e94402d16479efb9f23b020a7",
    "d54153dd9afb2a426632308d464e9eefd29063be": "aba77cb0bdca05099599a476e87a9dc2e5f041de70d5581188319985ab69e580",
}
ZH = "c0727f406d1aec908999f5555039adfa92e76e0a99248add4df95d3939b326a0"


def read_manifest(file, digest):
    raw = (HERE / file).read_bytes()
    assert sha256(raw).hexdigest() == digest
    return {
        p: h for h, p in (line.split("  ", 1) for line in raw.decode().splitlines())
    }


def verify(path, digest):
    with path.open("rb") as f:
        h = sha256()
        while data := f.read(2**20):
            h.update(data)
    assert h.hexdigest() == digest


def reference(path, early):
    keys = read_manifest(
        "inputs.sha256",
        "bae0e4fee9ab6f56da5dc5966441222fae5138608769886ce4a31a13362a9b87",
    )
    verify(path, keys["data.zip"])
    gold = []
    with zipfile.ZipFile(path) as src:
        for t in TASKS:
            k = "data/" + t + ".jsonl"
            raw = src.read(k)
            assert sha256(raw).hexdigest() == keys[k]
            rows = [json.loads(line) for line in raw.splitlines()]
            assert len(rows) == len({q["_id"] for q in rows}) == 200
            assert all(
                len(q["answers"]) == 1 and q["all_classes"] is None for q in rows
            )
            assert len({(q["answers"][0], q["length"]) for q in rows}) == 200
            gold.append(rows)
    print("reference, tasks 1-3: 200 unique IDs and unique (answer, length) pairs each")
    if early:
        for ix, (rev, digest) in enumerate(EARLY.items()):
            old = early / (rev + ".zip")
            verify(old, digest)
            with zipfile.ZipFile(old) as src:
                for t, now in zip(TASKS, gold, strict=True):
                    k = "data/" + t + ".jsonl"
                    raw = src.read(k)
                    scalar = ix == 0 and t == TASKS[2]
                    assert sha256(raw).hexdigest() == (ZH if scalar else keys[k])
                    items = [json.loads(line) for line in raw.splitlines()]
                    if scalar:
                        for obj in items:
                            assert isinstance(obj["answers"], str)
                            obj["answers"] = [obj["answers"]]
                    assert items == now
                    print(
                        rev[:7],
                        t,
                        "identical after wrapping" if scalar else "same bytes",
                        len(items),
                    )
    return gold


def groups(text):
    # Stream Unicode decimal characters. Do not call the upstream regular expression.
    value = ""
    for ch in text + " ":
        if ch.isdecimal():
            value += ch
        elif value:
            yield value
            value = ""


def compare(pred, gold, row, task, index):
    val = list(groups(pred))
    (target,) = groups(gold)
    hit = val.count(target)
    n = len(val)
    num = Fraction(hit, n) if n else Fraction()
    exact = int(pred.strip() == gold.strip())
    clean = int(num == 1)
    assert [
        int(row[name])
        for name in (
            "task",
            "row",
            "empty",
            "blocks",
            "distinct",
            "hits",
            "strict",
            "single",
            "format",
        )
    ] == [
        task,
        index,
        int(not pred.strip()),
        n,
        len(set(val)),
        hit,
        exact,
        clean,
        clean - exact,
    ]
    assert float(row["original_pct"]) == round(100 * float(num), 2)
    assert int(float(row["strict_pct"])) == 100 * exact
    return num


def inspect_templates(gold, path):
    verify(path, "56d22ad4f382169c2b8a11ff4c982a4a1bea096c8152b0f0b85b64686b157c30")
    fmt = json.loads(path.read_bytes())
    for j, (name, items) in enumerate(zip(TASKS, gold, strict=True), 1):
        keys = [v[1] for v in string.Formatter().parse(fmt[name]) if v[1]]
        assert keys == (["context"] if j == 1 else ["context", "input"])
        prompts = set()
        for r in items:
            s = fmt[name].format(context=r["context"], input=r["input"])
            assert (
                s
                == fmt[name].format(**r)
                == fmt[name].format(**{**r, "answers": [], "length": 0, "_id": None})
            )
            prompts.add(s)
            if j > 1:
                label = r"Paragraph\s*([0-9]+)" if j == 2 else r"段落\s*([0-9]+)"
                assert not re.search(label, r["input"])
                labels = set(re.findall(label, r["context"]))
                (target,) = groups(r["answers"][0])
                assert len(labels) == 30 and target in labels
        assert len(prompts) == 200
        print(
            "task",
            j,
            "200 unique prompts, keys",
            keys,
            "unchanged if answer and ID metadata cleared",
        )
        if j > 1:
            print(
                "  contexts with 30 distinct label numbers: 200, abstracts matching label pattern: 0"
            )


def audit(gold, path, external, results):
    if external:
        manifest = read_manifest(
            "archive.sha256",
            "70689d32ca27506dd97d6d1d77bcfa900ead798d574825e5469710b184e5fcee",
        )
        for file, digest in manifest.items():
            verify(path / file, digest)
        base = path / "pred" / "llama2-7b-chat.json"
        old_scores = json.loads((base / "result.json").read_bytes())
    with (results / ("archive_rows.csv" if external else "rows.csv")).open(
        encoding="utf-8", newline=""
    ) as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 600
    spacing = results / ("archive_spacing.csv" if external else "spacing.csv")
    with_spaces = []
    if spacing.is_file():
        with spacing.open(encoding="utf-8", newline="") as f:
            with_spaces = list(csv.DictReader(f))
        assert len(with_spaces) == 200
    output = []
    for j, (task, items) in enumerate(zip(TASKS, gold, strict=True), 1):
        numbers, texts = [], []
        lists, templates, no_marker, unequal, partial = [], [], [], [], []
        if external:
            stored = [
                json.loads(s)
                for s in (base / (task + ".jsonl")).read_bytes().splitlines()
            ]
            assert len(stored) == 200
        for i, q in enumerate(items, 1):
            row = rows[200 * (j - 1) + (i - 1)]
            if external:
                v = stored[i - 1]
                assert all(
                    v[key] == q[key] for key in ("answers", "length", "all_classes")
                )
            else:
                v = json.loads((path / f"{j}-{i:03d}.json").read_bytes())
                assert (v["task"], v["row"]) == (j, i)
                assert [
                    int(row[k]) for k in ("prompt", "generated", "attempts", "limit")
                ] == [
                    v["prompt"],
                    v["generated"],
                    v["attempts"],
                    int(v["reason"] == "length"),
                ]
            p = v["pred"]
            texts.append(p)
            score = compare(p, q["answers"][0], row, j, i)
            numbers.append(score)
            if 0 < score < 1:
                partial.append(i)
                if j == 1 and re.fullmatch(r"[\d,\s]+", p):
                    lists.append(i)
                if j == 2 and re.search(r"\bformat\b.*\blike\b", p, re.I | re.S):
                    templates.append(i)
            if j == 3 and with_spaces:
                spaced = with_spaces[i - 1]
                tail = p.strip().removeprefix("段落 ")
                exact_pattern = (
                    tail != p.strip() and tail.isascii() and tail.isdecimal()
                )
                assert int(spaced["spaced"]) == int(exact_pattern)
                correct = (("段落" + tail) if exact_pattern else p.strip()) == q[
                    "answers"
                ][0]
                assert float(spaced["allowed_pct"]) == 100 * int(correct)
            if score and j == 3 and "段落" not in p:
                no_marker.append(i)
            if (
                j == 3
                and len(set(groups(p))) == 2
                and re.fullmatch(r"\s*答案是：段落\d+\s+答案是：段落\d+\s*", p)
            ):
                unequal.append(i)
        print("task", j, "sum", sum(numbers), "partial IDs", partial)
        if j == 1:
            print("  partial with digits, commas and whitespace only", lists)
        if j == 2:
            print("  partial containing format then like", templates)
        if j == 3:
            print(
                "  two answers with distinct paragraph labels",
                unequal,
                "positive without paragraph label",
                no_marker,
            )
        if external:
            assert round(100 * sum(map(float, numbers)) / 200, 2) == old_scores[task]
            if j == 1:
                assert lists == [57, 102, 126]
            if j == 2:
                assert templates == [31, 63, 136, 154, 155, 156]
            if j == 3:
                assert 167 in unequal and partial == [167] and no_marker == [175]
                assert numbers[166] == Fraction(1, 2) and numbers[174] == 1
                assert sum(numbers) == Fraction(3, 2)
        output.append(texts)
    if not external:
        raw = json.dumps(output, ensure_ascii=False, separators=(",", ":")).encode()
        print("inference output set SHA256", sha256(raw).hexdigest())
    if with_spaces:
        print("checked 200 additional Chinese spacing features against raw predictions")
    print("600 row features checked")


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Do not disable assertions.")
    p = argparse.ArgumentParser()
    p.add_argument("archive", type=Path)
    p.add_argument(
        "--early",
        type=Path,
        help="additional data.zip files named with full revision plus .zip",
    )
    p.add_argument("--external", type=Path, help="root of the third-party data")
    p.add_argument(
        "--private", type=Path, help="saved local predictions from generate.py"
    )
    p.add_argument("--results", type=Path, default=HERE)
    p.add_argument(
        "--templates", type=Path, help="optional 26505c8 dataset2prompt.json"
    )
    args = p.parse_args()
    data = reference(args.archive, args.early)
    if args.templates:
        inspect_templates(data, args.templates)
    if args.external:
        print("external")
        audit(data, args.external, True, args.results)
    if args.private:
        print("local")
        audit(data, args.private, False, args.results)
