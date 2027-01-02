"""Offline LongBench checks. Requires upstream imports. Run with python -IB.

Read only pinned blobs from a local LongBench Git clone. Run the unchanged CLI,
then replace one line in the ordinary scorer in a disposable directory.
The optional private files come from generate.py and must not be published.
"""

import argparse
import contextlib
import csv
import hashlib
import io
import json
import os
import re
import runpy
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REVS = [
    "5998677d87ee7d0c1c6f3b694ee5813ae392cf25",
    "26505c81c149b0b6232e9e1ae4e9bac2477f0397",
    "2e00731f8d0bff23dc4325161044d0ed8af94c1e",
]
TASKS = ["passage_count", "passage_retrieval_en", "passage_retrieval_zh"]
GOLD = ["7", "Paragraph 7", "段落7"]
MANIFEST = "bae0e4fee9ab6f56da5dc5966441222fae5138608769886ce4a31a13362a9b87"
RECORDS = "task,row,prompt,generated,attempts,limit,empty,blocks,distinct,hits,strict,single,format,original_pct,strict_pct".split(
    ","
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def get_sources(path):
    raw = (HERE / "inputs.sha256").read_bytes()
    if sha(raw) != MANIFEST:
        raise ValueError("Unexpected input manifest or line endings.")
    keys = {p: h for h, p in (r.split("  ", 1) for r in raw.decode().splitlines())}
    code = []
    for rev in REVS:
        prefix = "LongBench/" if rev == REVS[-1] else ""
        blob = {}
        for key in (
            "metrics.py",
            "eval.py",
            "pred.py",
            "config/dataset2prompt.json",
            "config/dataset2maxlen.json",
        ):
            name = prefix + key
            p = subprocess.run(
                [
                    "git",
                    "--no-replace-objects",
                    "-C",
                    str(path.resolve()),
                    "cat-file",
                    "blob",
                    rev + ":" + name,
                ],
                check=True,
                capture_output=True,
            )
            if sha(p.stdout) != keys[rev + "/" + name]:
                raise ValueError("Unexpected blob " + name)
            blob[key] = p.stdout
        code.append(blob)
    return keys, code


def variant(src):
    lines = src.splitlines(keepends=True)
    assert lines[65].startswith(b"def scorer(") and lines[72] == lines[54]
    assert b"dataset2metric[dataset](prediction, ground_truth," in lines[72]
    lines[72] = (
        b"            score = max(score, float(prediction.strip() == ground_truth.strip()))\n"
    )
    return b"".join(lines)


def examples(j):
    a = GOLD[j]
    b = a.replace("7", "8")
    joint = "或" if j == 2 else " or "
    samples = [
        [a],
        [b],
        [""],
        [a + joint + b],
        [a, b],
        [a, a + joint + b],
        [("答案：" if j == 2 else "Answer: ") + a],
        [a + joint + a],
        [a + joint + a + joint + b],
        [a + ".0"],
        [a.replace("7", "07")],
        ["   " + a + " \n"],
        ["none"],
    ]
    return [
        (i + 1, [dict(pred=p, answers=[a], all_classes=None, length=0) for p in items])
        for i, items in enumerate(samples)
    ]


def private_rows(src, keys, archive, private, number):
    if sha(archive.read_bytes()) != keys["data.zip"]:
        raise ValueError("Unexpected dataset.")
    fmt = json.loads(src["config/dataset2prompt.json"])
    cap = json.loads(src["config/dataset2maxlen.json"])
    rows = []
    with zipfile.ZipFile(archive) as z:
        for j, t in enumerate(TASKS):
            name = "data/" + t + ".jsonl"
            raw = z.read(name)
            assert sha(raw) == keys[name] and cap[t] == 32
            records = [json.loads(r) for r in raw.splitlines()]
            assert len(records) == len(set(r["_id"] for r in records)) == 200
            samples = []
            for i, q in enumerate(records, 1):
                assert q["all_classes"] is None and len(q["answers"]) == 1
                assert re.fullmatch(GOLD[j].replace("7", r"\d+"), q["answers"][0])
                if i > number:
                    continue
                srcfile = private / f"{j + 1}-{i:03d}.json"
                if srcfile.is_symlink() or not srcfile.resolve().is_relative_to(
                    private.resolve()
                ):
                    raise ValueError("Expected regular private data files.")
                out = json.loads(srcfile.read_text(encoding="utf-8"))
                assert out["task"] == j + 1 and out["row"] == i
                formatted = fmt[t].format(context=q["context"], input=q["input"])
                body = dict(
                    model="qwen3.5:35b",
                    messages=[dict(role="user", content=formatted)],
                    stream=False,
                    think=False,
                    options=dict(temperature=0, seed=42, num_ctx=65536, num_predict=32),
                    keep_alive="10m",
                )
                request = sha(
                    json.dumps(body, ensure_ascii=False, sort_keys=True).encode()
                )
                if request != out["input"]:
                    raise ValueError("Prediction does not match the input and options.")
                assert (
                    out["reason"] in ("stop", "length")
                    and 0 < out["prompt"] < 65536 - 32
                )
                assert 0 <= out["generated"] <= 32 and isinstance(out["pred"], str)
                sample = dict(
                    pred=out["pred"],
                    answers=q["answers"],
                    all_classes=None,
                    length=q["length"],
                )
                meta = [
                    j + 1,
                    i,
                    out["prompt"],
                    out["generated"],
                    out["attempts"],
                    int(out["reason"] == "length"),
                ]
                samples.append((sample, meta))
            rows.append(samples)
    return rows


def measure(sample):
    pred = sample["pred"]
    ref = sample["answers"][0]
    blocks = re.findall(r"\d+", pred)
    (gold,) = re.findall(r"\d+", ref)
    hits = blocks.count(gold)
    exact = int(pred.strip() == ref.strip())
    unique = int(bool(blocks) and hits == len(blocks))
    return [
        int(not pred.strip()),
        len(blocks),
        len(set(blocks)),
        hits,
        exact,
        unique,
        unique - exact,
    ]


def evaluate(blob, cases):
    """Call the full non-E entry point, including JSONL I/O, and its per-row scorer."""
    result = {}
    before = Path.cwd(), sys.argv, sys.path[:]
    old_module = sys.modules.pop("metrics", None)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            wd = Path(tmp).resolve()
            os.chdir(wd)
            sys.path.insert(0, str(wd))
            for file in ("metrics.py", "eval.py"):
                (wd / file).write_bytes(blob[file])
            with contextlib.redirect_stdout(io.StringIO()):
                for case, inputs in cases.items():
                    dest = wd / "pred" / str(case)
                    dest.mkdir(parents=True)
                    for j, task in enumerate(TASKS):
                        with (dest / (task + ".jsonl")).open(
                            "x", encoding="utf-8"
                        ) as f:
                            for sample in inputs[j]:
                                f.write(json.dumps(sample, ensure_ascii=False) + "\n")
                    sys.argv = ["eval.py", "--model", str(case)]
                    g = runpy.run_path(str(wd / "eval.py"), run_name="__main__")
                    assert (
                        Path(sys.modules["metrics"].__file__).resolve()
                        == wd / "metrics.py"
                    )
                    scores = json.loads((dest / "result.json").read_text())
                    assert set(scores) == set(TASKS)
                    for j, task in enumerate(TASKS):
                        singles = [
                            g["scorer"](
                                task, [v["pred"]], [v["answers"]], v["all_classes"]
                            )
                            for v in inputs[j]
                        ]
                        result[case, j] = (scores[task], singles)
            os.chdir(before[0])
    finally:
        os.chdir(before[0])
        sys.argv = before[1]
        sys.path[:] = before[2]
        sys.modules.pop("metrics", None)
        if old_module is not None:
            sys.modules["metrics"] = old_module
    return result


def save(dest, header, rows):
    with dest.open("x", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def substitute(rows_file, number):
    """Exercise original code with invented strings having the released score features.
    A consistency check only. Do not mistake the substitutes for real outputs.
    """
    with rows_file.open(encoding="utf-8", newline="") as f:
        table = list(csv.reader(f))
    if table[0] != RECORDS or len(table) != 1 + 3 * number:
        raise ValueError("Unexpected numerical file.")
    result = [[], [], []]
    for ix, line in enumerate(table[1:]):
        feat = list(map(int, line[:-2]))
        task, row, _, _, _, _, empty, n, d, h, strict = feat[:11]
        assert (task, row) == (ix // number + 1, ix % number + 1)
        assert empty in (0, 1) and 0 <= h <= n <= 1024 and 0 <= d <= n
        gold = GOLD[task - 1]
        if strict:
            pred = gold
        elif not n:
            pred = "" if empty else "none"
        else:
            words = ["7"] * h
            n_wrong = d - int(h > 0)
            assert 0 <= n_wrong <= n - h and (n == h) == (n_wrong == 0)
            words.extend(str(40 + (j % n_wrong)) for j in range(n - h))
            pred = "synthetic " + " ".join(words)
        sample = dict(pred=pred, answers=[gold], all_classes=None, length=0)
        assert measure(sample) == feat[6:]
        result[task - 1].append((sample, feat[:6]))
    return result


def stored_rows(base, archive, keys):
    """Read the external baseline as data only. Verify all three ordered answer/length lists."""
    raw = (HERE / "archive.sha256").read_bytes()
    if sha(raw) != "70689d32ca27506dd97d6d1d77bcfa900ead798d574825e5469710b184e5fcee":
        raise ValueError("Unexpected archive manifest.")
    sums = {p: h for h, p in (r.split("  ", 1) for r in raw.decode().splitlines())}
    if sha(archive.read_bytes()) != keys["data.zip"]:
        raise ValueError("Unexpected LongBench archive.")

    def read(name):
        path = "pred/llama2-7b-chat.json/" + name
        data = (base / path).read_bytes()
        if sha(data) != sums[path]:
            raise ValueError("Unexpected external input " + name)
        return data

    output = []
    with zipfile.ZipFile(archive) as z:
        for j, t in enumerate(TASKS, 1):
            name = "data/" + t + ".jsonl"
            data = z.read(name)
            assert sha(data) == keys[name]
            gold = [json.loads(line) for line in data.splitlines()]
            preds = [json.loads(line) for line in read(t + ".jsonl").splitlines()]
            assert len(preds) == len(gold) == 200
            assert len({(x["answers"][0], x["length"]) for x in gold}) == 200
            task = []
            for i, (q, v) in enumerate(zip(gold, preds, strict=True), 1):
                assert set(v) == {
                    "pred",
                    "answers",
                    "length",
                    "all_classes",
                } and isinstance(v["pred"], str)
                assert v["answers"] == q["answers"] and len(q["answers"]) == 1
                assert (
                    v["length"] == q["length"]
                    and v["all_classes"] == q["all_classes"] is None
                )
                # No runtime metadata in the third-party files. Zeros mean unknown here.
                task.append((v, [j, i, 0, 0, 0, 0]))
            output.append(task)
            print("archive task", j, "n, ordered unique keys matched", len(task))
    return output, json.loads(read("result.json"))


def main():
    if not __debug__:
        sys.exit("Assertions are required.")
    ap = argparse.ArgumentParser()
    ap.add_argument("clone", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--archive", type=Path)
    ap.add_argument("--private", type=Path)
    ap.add_argument(
        "--external", type=Path, help="root of the pinned third-party archive"
    )
    ap.add_argument(
        "--substitute", type=Path, help="score invented strings with released features"
    )
    ap.add_argument(
        "--limit", type=int, choices=range(1, 201), default=200, metavar="N"
    )
    args = ap.parse_args()
    if args.external and (args.private or args.limit != 200):
        ap.error("Use all 200 per task in the external group, without --private.")
    if args.substitute and (args.archive or args.private or args.external):
        ap.error("Keep private scoring and substitute replay separate.")
    if bool(args.private or args.external) != bool(args.archive):
        ap.error("Use --archive with --private or --external. Omit for toy cases.")
    if args.out.exists() and any(args.out.iterdir()):
        ap.error("Choose an empty output directory.")
    os.umask(0o077)
    keys, code = get_sources(args.clone)
    cases = {i: [dict(examples(j))[i] for j in range(3)] for i in range(1, 14)}
    live = None
    external_scores = None
    if args.external:
        live, external_scores = stored_rows(args.external, args.archive, keys)
    if args.private:
        live = private_rows(code[1], keys, args.archive, args.private, args.limit)
        raw_out = [[x[0]["pred"] for x in task] for task in live]
        print(
            "inference output set SHA256",
            sha(
                json.dumps(raw_out, ensure_ascii=False, separators=(",", ":")).encode()
            ),
        )
    elif args.substitute:
        print("Substitute strings only. Not a generation run.")
        live = substitute(args.substitute, args.limit)
    if live:
        cases[0] = [[v[0] for v in items] for items in live]
    args.out.mkdir(parents=True, exist_ok=True)
    aggregate, per_task, baseline = [], [], None
    for ix, blob in enumerate(code, 1):
        old = evaluate(blob, cases)
        altered = variant(blob["eval.py"])
        new = evaluate({**blob, "eval.py": altered}, cases)
        print("revision", ix, "edited eval.py SHA256", sha(altered))
        if baseline is not None:
            assert (old, new) == baseline
        baseline = (old, new)
        for case, inputs in sorted(cases.items()):
            for j in range(3):
                total, scored = old[case, j]
                strict, scored_s = new[case, j]
                if case == 0 and external_scores is not None:
                    diff = total - external_scores[TASKS[j]]
                    print("original minus stored, pp", ix, j + 1, diff)
                    assert diff == 0
                aggregate.append([ix, case, j + 1, len(inputs[j]), total, strict])
                scores, stricts = [], []
                for i, sample in enumerate(inputs[j]):
                    fields = measure(sample)
                    _, n, _, hits, exact, _, _ = fields
                    s = hits / n if n else 0
                    assert scored[i] == round(100 * s, 2) and scored_s[i] == 100 * exact
                    scores.append(s)
                    stricts.append(exact)
                    if case == 0 and ix == 2:
                        per_task.append(
                            [*live[j][i][1], *fields, scored[i], scored_s[i]]
                        )
                assert total == round(100 * sum(scores) / len(scores), 2)
                assert strict == round(100 * sum(stricts) / len(stricts), 2)
                if case in (0, 6):
                    print(
                        "case",
                        case,
                        "task",
                        j + 1,
                        "n",
                        len(scores),
                        "original and strict",
                        total,
                        strict,
                    )
    save(
        args.out / "scores.csv",
        "revision,case,task,n,original_pct,strict_pct".split(","),
        aggregate,
    )
    if live:
        save(args.out / "rows.csv", RECORDS, per_task)


if __name__ == "__main__":
    main()
