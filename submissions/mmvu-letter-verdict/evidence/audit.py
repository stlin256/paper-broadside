"""MMVU validation archive consistency audit. Python 3.11+, standard library.

Run python audit.py --cache CACHE > results.csv. The diagnostics on stderr
are aggregate checks. Public artifacts are downloaded only if missing.
SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""
import argparse
import ast
import asyncio
import contextlib
import csv
import hashlib
import json
import os
import sys
import tempfile
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from urllib.request import urlopen

GH = "https://raw.githubusercontent.com/yale-nlp/MMVU/4d54223d912f498707c105ab645a921abce6e39a/"
HF = "https://huggingface.co"
DATA = "yale-nlp/MMVU-evaluation-results"
REV = "0a3663132b7a032047bd3cde662d5a9a565b7af3"
DIRECT = "direct-output_evaluation_output/"
COT = "cot_evaluation_output/"
LETTERS = tuple("ABCDE")
PIN = {
    "eval.py": "e968fec09ca74f8acc08ae8f6f166588771ecba90e9956c5728ed83ef48fecd2",
    "val.json": "f7c1ac4f9fa9770960b17ef16a3b6861f777ba04ae818dccd0ea6cda34d2213d",
}
MANIFEST = "2e6b96626e7e36c0443b34a862101f4a1a09af5c7117821395386cc308c37053"


def fetch(path, url):
    if path.is_file():
        return path.read_bytes()
    path.parent.mkdir(exist_ok=True, parents=True)
    for attempt in range(4):
        try:
            with urlopen(url, timeout=90) as response:
                data = response.read()
            path.write_bytes(data)
            return data
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def materials(cache):
    def github(name, path):
        data = fetch(cache / name, GH + path)
        assert hashlib.sha256(data).hexdigest() == PIN[name], name
        return data

    code = github("eval.py", "utils/eval_utils.py")
    val = json.loads(github("val.json", "data/validation.json"))
    listing = json.loads(fetch(cache / "manifest.json",
                               f"{HF}/api/datasets/{DATA}/revision/{REV}?blobs=true"))
    assert listing["sha"] == REV
    files = {s["rfilename"]: s["blobId"] for s in listing["siblings"]
             if s["rfilename"].startswith((DIRECT, COT)) and s["rfilename"].endswith(".json")}
    assert hashlib.sha256(json.dumps(sorted(files.items())).encode()).hexdigest() == MANIFEST
    direct = sorted(name[len(DIRECT):] for name in files if name.startswith(DIRECT))
    assert len(direct) == 29

    def load(name):
        raw = fetch(cache / name, f"{HF}/datasets/{DATA}/resolve/{REV}/{name}")
        blob = b"blob " + str(len(raw)).encode() + b"\0" + raw
        assert hashlib.sha1(blob).hexdigest() == files[name], name
        return json.loads(raw)

    with ThreadPoolExecutor(5) as pool:
        rows = dict(zip(direct, pool.map(load, [DIRECT + key for key in direct])))
        excluded = {k: len(v) for k, v in rows.items() if len(v) != len(val)}
        assert excluded == {"glm-4v-plus-0111_4frame.json": 2}
        keys = [k for k in direct if k not in excluded]
        cot = dict(zip(keys, pool.map(load, [COT + key for key in keys])))
    return code, {r["id"]: r for r in val}, [(k, rows[k], cot[k]) for k in keys]


def replay_function(code):
    # The source SHA256 is checked before parsing. Only the three instruction
    # constants and the two evaluation functions are used, with no API client.
    tree = ast.parse(code)
    tree.body = [node for node in tree.body if isinstance(node, ast.Assign)
                 or getattr(node, "name", "") in ("prepare_evaluation_message", "get_acc_async")]
    scope = dict(os=os, json=json, EvaluationOutput=object)
    exec(compile(tree, "eval_utils.py", "exec"), scope)

    def replay(rows, val):
        prompts = []

        async def offline(**kwargs):
            prompts.extend(kwargs["messages"])
            return [SimpleNamespace(correct=r["correct"], extracted_answer=r["extracted_answer"])
                    for r in rows]

        scope["generate_from_openai_chat_completion_structured_format"] = offline
        examples = [dict(r, answer=r["ground_truth_answer"],
                         question_type=val[r["id"]]["question_type"]) for r in rows]
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            acc, output = asyncio.run(scope["get_acc_async"](examples, None))
        hits = sum(r["correct"] for r in rows)
        assert output == rows and acc == hits / len(rows) and len(prompts) == len(rows)
        return hits, prompts

    return replay


def main(cache):
    code, val, pairs = materials(cache)
    replay = replay_function(code)
    assert len(val) == 1000
    multiple = {k for k, r in val.items() if r["question_type"] == "multiple-choice"}
    assert len(multiple) == 625
    columns = ["hits", "single", "extracted_diff", "archive_hits", "letter_hits", "loss",
               "gain", "rescored", "same_version_loss", "trim_single", "trim_loss", "trim_gain"]
    groups = defaultdict(list)
    totals = Counter()
    ref = {}
    table = []
    for key, direct, cot in pairs:
        summary = {"file": key}
        for mode, rows in (("direct", direct), ("cot", cot)):
            assert len(rows) == len(val) and {r["id"] for r in rows} == set(val)
            hits, prompts = replay(rows, val)
            counts = Counter(hits=hits)
            for r, prompt in zip(rows, prompts, strict=True):
                uid, ans, raw = r["id"], r["ground_truth_answer"], r["response"]
                score = r["correct"]
                assert type(score) is bool
                fields = (r["question"], list(r["choices"].items()) if isinstance(r["choices"], dict)
                          else r["choices"], ans)
                assert ref.setdefault(uid, fields) == fields
                if uid not in multiple:
                    continue
                assert ans in LETTERS and tuple(r["choices"]) == LETTERS
                if isinstance(raw, str) and raw.strip() in LETTERS:
                    counts["trim_single"] += 1
                    counts["trim_loss"] += (raw.strip() == ans and not score)
                    counts["trim_gain"] += (raw.strip() != ans and score)
                if raw not in LETTERS:
                    continue
                counts["single"] += 1
                counts["archive_hits"] += score
                counts["letter_hits"] += raw == ans
                counts["extracted_diff"] += raw != r["extracted_answer"]
                counts["loss"] += (raw == ans and not score)
                counts["gain"] += (raw != ans and score)
                if raw == ans and not score:
                    assert raw != r["extracted_answer"] and ans == val[uid]["answer"]
                    counts["same_version_loss"] += (
                        r["question"] == val[uid]["question"] and r["choices"] == val[uid]["choices"])
                if mode == "direct":
                    group = (uid, json.dumps(prompt, ensure_ascii=False))
                    groups[group].append((key, raw, ans, r["extracted_answer"], score))
            counts["rescored"] = hits - counts["archive_hits"] + counts["letter_hits"]
            for field in columns:
                summary[mode + "_" + field] = counts[field]
        totals.update({k: v for k, v in summary.items() if k != "file"})
        table.append(summary)

    writer = csv.DictWriter(sys.stdout, fieldnames=list(table[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(table)
    writer.writerow(dict(file="TOTAL", **totals))
    mixed = {k: v for k, v in groups.items() if len({r[-1] for r in v}) > 1}
    print("groups, repeated, discordant, discordant IDs, missed in discordant groups:",
          len(groups), sum(len(v) >= 2 for v in groups.values()), len(mixed),
          len({k[0] for k in mixed}), sum(not r[-1] for v in mixed.values() for r in v),
          file=sys.stderr)
    for (uid, _), records in mixed.items():
        if uid == "validation_145":
            print(uid, Counter(r[1:] for r in records), file=sys.stderr)
            for r in records:
                if not r[-1] or r[0] == "Qwen2-VL-7B-Instruct_1fps.json":
                    print(r, file=sys.stderr)
    print("archive vs GitHub, differing questions / answer keys:",
          sum(val[i]["question"] != q for i, (q, _, a) in ref.items()),
          sum(val[i]["answer"] != a for i, (q, _, a) in ref.items()), file=sys.stderr)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to preserve all integrity checks.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path("mmvu-cache"))
    main(parser.parse_args().cache.resolve())
