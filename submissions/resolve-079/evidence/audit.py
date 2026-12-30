"""Verify public GenEval logs on unchanged detector outputs, never loading images."""
import argparse
import ast
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import sys
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np

LOG_REV = "5ce9976ed7d2649a08bd909e6c0d3f5ffc6c8b57"
REV = "af4902f24d3ca90ebbb446dd9891a59e0f82725f"
PUBLIC = f"https://raw.githubusercontent.com/OnePunchMonk/bonsai-image-eval/{LOG_REV}/results/runs/"
UPSTREAM = f"https://raw.githubusercontent.com/djghosh13/geneval/{REV}/"
NAMES = ["left of", "right of"]


def read(root, name, url, expected):
    if root:
        raw = (root / name).read_bytes()
    else:
        with urlopen(url, timeout=90) as response:
            raw = response.read()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(name)
    return raw


def references(root):
    raw = read(root, "evaluation_metadata.jsonl", UPSTREAM + "prompts/evaluation_metadata.jsonl",
               "5c48e0813e812e3c373fa5c8ed07a8f0a483be30272b4427b0559c8048e67c13")
    meta = [json.loads(line) for line in raw.splitlines()]
    prompts = {x["prompt"]: x for x in meta if x["tag"] == "position"}
    if len(prompts) != 100:
        raise ValueError("position prompts")
    code = read(root, "evaluate_images.py", UPSTREAM + "evaluation/evaluate_images.py",
                "c0fdeb8315f7d3ed72b56f466652afba5216f854109c6eeea339f9982474ea46")
    tree = ast.parse(code)
    tree.body = [f for f in tree.body if isinstance(f, ast.FunctionDef)
                 and f.name in ("relative_position", "evaluate")]
    if len(tree.body) != 2:
        raise ValueError("functions")
    env = {"np": np, "POSITION_THRESHOLD": 0.1}
    exec(compile(tree, "evaluate_images.py", "exec"), env)
    return prompts, env["evaluate"]


def audit(name, raw, prompts, evaluate):
    tally = Counter()
    matched = Counter()
    seen = set()
    for line in raw.splitlines():
        x = json.loads(line)
        if x["tag"] != "position":
            continue
        m = json.loads(x["metadata"])
        if m != prompts[x["prompt"]] or x["filename"] in seen:
            raise ValueError((name, "metadata or duplicate row"))
        seen.add(x["filename"])
        matched[x["prompt"]] += 1
        objects = {label: [(np.asarray(box, dtype=np.float32), None) for box in boxes]
                   for label, boxes in json.loads(x["details"]).items()}
        official, _ = evaluate(None, objects, m)
        if bool(official) != x["correct"]:
            raise ValueError((name, "archive mismatch"))
        tally["position"] += 1
        first, second = m["include"]
        rel, group = second["position"]
        if rel not in NAMES:
            continue
        if group != 0 or first["count"] != 1 or second["count"] != 1:
            raise ValueError("unexpected position constraints")
        prefix = rel.split()[0]
        tally[prefix] += 1
        tally["horizontal"] += 1
        tally["code"] += int(official)
        tally[prefix + "_code"] += int(official)
        a, b = first["class"], second["class"]
        if not objects.get(a) or not objects.get(b):
            tally["missing"] += 1
            if official:
                raise ValueError("missing class")
            continue
        # First (highest confidence) box only. Use exact inequalities for integer boxes.
        aa = objects[a][0][0][:4].astype(np.float64)
        bb = objects[b][0][0][:4].astype(np.float64)
        if not np.array_equal(aa, np.round(aa)) or not np.array_equal(bb, np.round(bb)):
            raise ValueError("expected integer pixel corners")
        dx2 = int((bb[0] + bb[2]) - (aa[0] + aa[2])) * (1 if rel == "right of" else -1)
        dy2 = int((bb[1] + bb[3]) - (aa[1] + aa[3]))
        width = int(abs(aa[2] - aa[0]) + abs(bb[2] - bb[0]))
        # scaled = 10 * (signed horizontal displacement - 0.1 * width)
        scaled = 5 * dx2 - width
        paper = scaled > 0
        exact_code = paper and 4 * scaled**2 > 25 * (dx2**2 + dy2**2)
        if exact_code != bool(official):
            tally["float_boundary"] += 1
        tally["paper"] += int(paper)
        tally[prefix + "_paper"] += int(paper)
        tally["gain"] += int(paper and not official)
        tally["loss"] += int(official and not paper)
        if paper and not official and (bb[0] > aa[2] or aa[0] > bb[2] or bb[1] > aa[3] or aa[1] > bb[3]):
            tally["gain_disjoint"] += 1
    tally["prompts"] = len(matched)
    tally["balanced_replicas"] = min(matched.values()) if len(matched) == 100 and len(set(matched.values())) == 1 else 0
    return tally


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", type=Path)
    ap.add_argument("--only", help="single run name")
    args = ap.parse_args()
    prompts, evaluate = references(args.offline)
    fields = "prompts balanced_replicas position horizontal missing code paper gain loss gain_disjoint float_boundary left left_code left_paper right right_code right_paper".split()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["run", "sha256"] + fields)
    if args.offline:
        z = ZipFile(args.offline / "logs.zip")
        names = {f.split("/")[2]: f for f in z.namelist()}
        runs = {name: None for name in names}
    else:
        with Path(__file__).with_name("counts.csv").open() as f:
            runs = {r["run"]: r["sha256"] for r in csv.DictReader(f)}
    if len(runs) != 46:
        raise ValueError("expected 46 source files")
    if args.only and args.only not in runs:
        raise ValueError("run name")
    for name in sorted(runs):
        if args.only and args.only != name:
            continue
        if args.offline:
            raw = z.read(names[name])
        else:
            raw = read(None, name, PUBLIC + name + "/results.jsonl", runs[name])
        t = audit(name, raw, prompts, evaluate)
        writer.writerow([name, hashlib.sha256(raw).hexdigest()] + [t[k] for k in fields])


if __name__ == "__main__":
    main()
