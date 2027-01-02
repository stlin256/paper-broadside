"""Reconstruct the 2024-11-14 v0.1 inputs locally; no downloads or model calls."""
import argparse
import contextlib
import csv
import glob
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
PIN = "e58309591a3ddf80ed06a74fe63fe3fa9853f5079bc9f36e9a92b973d9f7fba6"
ROOT = "data/arena-hard-v0.1/"
ANS = ROOT + "model_answer/"
JUD = ROOT + "model_judgment/gpt-4-1106-preview/"
BASE = "gpt-4-0314"
KEYS = ["token_len", "header_count", "list_count", "bold_count"]
LABEL = {"A>>B": 2, "A>B": 1, "A=B": 0, "B>A": -1, "B>>A": -2, None: 9}


def inputs(args):
    raw = (HERE / "legacy.sha256").read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("wrong manifest")
    selected = {}
    for line in raw.decode().splitlines():
        expected, location = line.split("  ")
        prefix, name = location.split("/", 1)
        path = (getattr(args, prefix) / name).resolve()
        with path.open("rb") as f:
            actual = hashlib.file_digest(f, "sha256").hexdigest()
        if actual != expected:
            raise ValueError("wrong file: " + name)
        selected[name] = path
    return selected


def read(path):
    with path.open(encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def table(text):
    pat = r"(?m)^(\S+)\s*\|\s*score:\s*([0-9.]+).*?average #tokens:\s*(\d+)"
    return {k: (float(s), int(n)) for k, s, n in re.findall(pat, text)}


def published(src):
    doc = src["README.md"].read_text(encoding="utf-8")
    return table(doc.split("\x60\x60\x60console")[1].split("\x60\x60\x60")[0])


def prepared(src, temp, tokenizer, names):
    # Map the present UID schema to the old schema without changing answer text.
    questions = {r["uid"]: i for i, r in enumerate(read(src[ROOT+"question.jsonl"]), 1)}
    assert len(questions) == 500
    incoming = temp / "raw"
    incoming.mkdir()
    outgoing = temp / ANS
    (temp / JUD).mkdir(parents=True)
    refs = {}
    order = []
    for name, path in src.items():
        if name.startswith(ANS):
            with (incoming / path.name).open("x", encoding="utf-8") as f:
                for row in read(path):
                    q = questions[row["uid"]]
                    assert path.stem == row["model"] and path.stem in names
                    answer = row["messages"][-1]["content"]["answer"]
                    assert (q, path.stem) not in refs
                    refs[q, path.stem] = answer
                    item = dict(question_id=q, model_id=path.stem, choices=[dict(turns=[dict(content=answer)])])
                    f.write(json.dumps(item, ensure_ascii=False) + "\n")
        if name.startswith(JUD):
            order.append(name)
            with (temp / name).open("x", encoding="utf-8") as f:
                for row in read(path):
                    assert row["baseline"] == BASE and row["judge"] == "gpt-4-1106-preview"
                    assert row["model"] == path.stem and path.stem in names
                    games = [dict(score=r["score"]) for r in row["games"]]
                    item = dict(question_id=questions[row["uid"]], model=path.stem, games=games)
                    f.write(json.dumps(item) + "\n")
    assert len(order) == len(names) - 1 == 71
    # Local cl100k_base cache is verified above. No model inference or API keys.
    env = dict(PATH=os.defpath, LC_ALL="C.UTF-8", OPENBLAS_NUM_THREADS="1",
               OMP_NUM_THREADS="1", TIKTOKEN_CACHE_DIR=str(tokenizer.resolve()))
    script = temp / "add_markdown_info.py"
    script.write_bytes(src[script.name].read_bytes())
    subprocess.run([sys.executable, "-IB", str(script), "--dir", str(incoming),
                    "--output-dir", str(outgoing)], check=True, env=env, cwd=temp,
                   capture_output=True, timeout=1200)
    counts = {}
    for file in outgoing.glob("*.jsonl"):
        for row in read(file):
            q = row["question_id"]
            assert row["choices"][0]["turns"][0]["content"] == refs[q, file.stem]
            md = row["conv_metadata"]
            counts[q, file.stem] = [v if type(v) is int else sum(v.values())
                                     for v in (md[k] for k in KEYS)]
    assert counts.keys() == refs.keys()
    print("prepared", len(counts), "model answers", flush=True)
    return order, counts, questions, refs


def match(text, candidate):
    if text == candidate:
        return 0
    # Some logged prompts contain a textual dictionary, not bare content.
    # Compare the literal bytes; do not evaluate data as Python.
    for p, s in [("{'content': " + repr(text) + ", 'token_len': ", "}"),
                 ("{'token_len': ", ", 'content': " + repr(text) + "}")]:
        if candidate.startswith(p) and candidate.endswith(s) and candidate[len(p):-len(s)].isdigit():
            return 1
    raise ValueError("answer not located in recorded order")


def pairs(src, names, order, counts, questions, refs):
    rows = []
    seen = set()
    for file in order:
        for rec in read(src[file]):
            q, m = questions[rec["uid"]], rec["model"]
            assert (q, m) not in seen and len(rec["games"]) == 2
            seen.add((q, m))
            formats = []
            for i, game in enumerate(rec["games"]):
                fmt = []
                for role, key in zip("AB", (BASE, m) if i == 0 else (m, BASE)):
                    pattern = "<|The {} of Assistant " + role + "'s Answer|>"
                    t = game["user_prompt"].split(pattern.format("Start") + "\n", 1)[1]
                    t = t.split("\n" + pattern.format("End"), 1)[0]
                    fmt.append(match(refs[q, key], t))
                formats.append(max(fmt))
            assert formats[0] == formats[1]
            a, b = [LABEL[g["score"]] for g in rec["games"]]
            rows.append([names.index(m)+1, q, a, b, *counts[q, m], formats[0]])
    for m in names:
        if m != BASE:
            for q in range(1, 501):
                if (q, m) not in seen:
                    rows.append([names.index(m)+1, q, 8, 8, *counts.get((q, m), [0]*4), 0])
    return rows


def run(src, temp, order, correction=None):
    stage = temp / ("zero" if correction is not None else "original")
    stage.mkdir()
    for name in ("utils.py", "utils_math.py", "show_result.py"):
        raw = src[name].read_bytes()
        if name == "utils_math.py" and correction is not None:
            # The baseline has the POSITIVE log(10) column in this release.
            anchor = b"lr.fit(X, Y)\n\n    elo_scores = SCALE * lr.coef_[0] + INIT_RATING"
            assert raw.count(anchor) == 1
            addition = ("\n    elo_scores[models[baseline_model]] -= SCALE / math.log(10) * "
                        "np.dot(lr.coef_[0][p:], " + repr(correction.tolist()) + ")")
            raw = raw.replace(anchor, anchor + addition.encode("ascii"))
        (stage / name).write_bytes(raw)
    info = {"fits": []}
    normal = glob.glob

    def listing(pattern, *args, **kwargs):
        got = normal(pattern, *args, **kwargs)
        if pattern.startswith(JUD):
            assert sorted(got) == sorted(order)
            return order
        return got

    def observe(frame, event, value):
        if event != "return" or value is None:
            return
        func = frame.f_code.co_name
        if func == "construct_style_matrices":
            loc = frame.f_locals
            info["mu"], info["sd"] = loc["style_mean"], loc["style_std"]
            info["expanded"] = len(value[1]) // 2
            info["models"] = list(value[2].index)
        elif func == "fit_bt":
            info["fits"].append(frame.f_locals["lr"].coef_[0].copy())

    prev, cwd, argv = sys.path[:], os.getcwd(), sys.argv
    buf = io.StringIO()
    try:
        sys.path.insert(0, str(stage))
        os.chdir(temp)
        sys.argv = ["show_result.py", "--style-control"]
        with patch.object(glob, "glob", listing), contextlib.redirect_stdout(buf), \
                contextlib.redirect_stderr(io.StringIO()):
            sys.setprofile(observe)
            runpy.run_path(str(stage / "show_result.py"), run_name="__main__")
    finally:
        sys.setprofile(None)
        sys.path[:], sys.argv = prev, argv
        os.chdir(cwd)
        for key in ("utils", "utils_math"):
            sys.modules.pop(key, None)
    info["table"] = table(buf.getvalue())
    print(stage.name, len(info["fits"]), "fits", info["expanded"], "expanded comparisons",
          hashlib.sha256(buf.getvalue().encode()).hexdigest(), flush=True)
    return info


def emit(out, name, header, rows):
    with (out / name).open("x", encoding="ascii", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header.split())
        w.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for label in ("history", "archive", "tokenizer", "out"):
        parser.add_argument(label, type=Path)
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("run without -O")
    src = inputs(args)
    issued = published(src)
    names = list(issued)
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        order, md, questions, answers = prepared(src, temp, args.tokenizer, names)
        rows = pairs(src, names, order, md, questions, answers)
        a = run(src, temp, order)
        ratio = a["mu"] / a["sd"]
        b = run(src, temp, order, ratio)
    assert a["models"] == b["models"] and len(a["fits"]) == 101
    assert np.array_equal(a["fits"], b["fits"])
    assert a["table"].keys() == b["table"].keys() == issued.keys()
    co = a["fits"][0]
    betas = dict(zip(a["models"], co[:-4], strict=True))
    shift = co[-4:] @ ratio
    args.out.mkdir(parents=True, exist_ok=True)
    for i, start in enumerate(range(0, len(rows), 4500), 1):
        emit(args.out, f"pairs{i:02d}.csv", "model q first second length header list bold wrapped",
             rows[start:start+4500])
    emit(args.out, "base.csv", "q length header list bold", ([q, *md[q, BASE]] for q in range(1, 501)))
    emit(args.out, "fit.csv", "rows m1 m2 m3 m4 s1 s2 s3 s4 g1 g2 g3 g4",
         [[a["expanded"], *a["mu"], *a["sd"], *co[-4:]]])
    table_rows = []
    for i, m in enumerate(names, 1):
        r = []
        for t in (a, b):
            score = t["table"][m][0]
            r.extend([score, 1 + sum(p > score for p, n in t["table"].values())])
        theta = (betas[m] - betas[BASE]) * math.log(10)
        for pol, value in enumerate((r[0], r[2])):
            p = 100 / (1 + math.exp(-theta - shift * (m != BASE) * pol))
            assert abs(p - value) <= .0550001
        table_rows.append([i, int(m == BASE), betas[m], *issued[m], a["table"][m][1], *r])
        print(i, m, *r)
    emit(args.out, "scores.csv", "model base beta published length local before rank after rank2", table_rows)
    print("exact published scores", sum(x[3] == x[6] for x in table_rows), "of", len(names))
    print("exact mean lengths", sum(x[4] == x[5] for x in table_rows), "of", len(names))
    print("log odds shift", shift, "changed ranks", sum(x[7] != x[9] for x in table_rows))


if __name__ == "__main__":
    main()
