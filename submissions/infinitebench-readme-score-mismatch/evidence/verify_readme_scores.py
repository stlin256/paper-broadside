#!/usr/bin/env python3
"""Compare InfiniteBench README result cells with released predictions/scorers.

Reads the pinned commit from a local git checkout via `git show` (no network,
no model calls). The current scoring functions are extracted verbatim from the
pinned src/compute_scores.py. The pre-change functions are a small standalone
reimplementation of the same two predicates at parent commit 1bcc19f
(immediately before ae0cdc5, 2024-08-23).

Usage:
    python verify_readme_scores.py --repo path/to/InfiniteBench
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

COMMIT = "51d9b37b0f1790ead936df2243abbf7f0420e439"
PARENT_BEFORE_SCORE_CHANGE = "1bcc19fed13028375bd134ce28c8363dba579111"
SCORER_PATH = "src/compute_scores.py"
README_PATH = "README.md"
SCORER_SHA256 = "ef4b3d6144b41271866071b0d7da2073166b71ac74fac4deafcb6c26515f5d6b"
README_SHA256 = "ae3bfd502be4afc97f77f7adfdd30115c6243fc9e1390fa6eba7a3bafb69f97d"
MODELS = [
    ("gpt4", "GPT-4"),
    ("yarn-mistral", "YaRN-Mistral-7B"),
    ("kimi", "Kimi-Chat"),
    ("claude2", "Claude 2"),
    ("yi-6b-200k", "Yi-6B-200K"),
    ("yi-34b-200k", "Yi-34B-200K"),
    ("chatglm3", "ChatGLM-3-6B-128K"),
]
TASKS = [
    ("En.MC", "longbook_choice_eng"),
    ("Code.Debug", "code_debug"),
]


def git_text(repo: Path, spec: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "show", spec],
        check=True,
        capture_output=True,
    ).stdout.decode("utf-8")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def parse_readme_table(text: str):
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.startswith("| Task Name") and "GPT-4" in line:
            start = i
            break
    if start is None:
        raise SystemExit("README result table not found")
    header = [c.strip() for c in lines[start].strip().strip("|").split("|")]
    table = {}
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells[0] in ("En.MC", "Code.Debug"):
            table[cells[0]] = cells[1:]
    return header[1:], table


def cell_to_upper(text: str) -> float | None:
    text = text.strip()
    if text.startswith("<"):
        return 5.0
    return float(text.rstrip("%"))


def cell_matches(text: str, value_pct: float) -> bool:
    text = text.strip()
    if text.startswith("<"):
        return value_pct < 5.0
    return abs(value_pct - float(text.rstrip("%"))) < 0.005


def current_functions(scorer_src: str):
    tree = ast.parse(scorer_src)
    wanted = {
        "get_score_one_code_debug",
        "get_score_one_longbook_choice_eng",
    }
    nodes = [
        n
        for n in tree.body
        if isinstance(n, ast.FunctionDef) and n.name in wanted
    ]
    if {n.name for n in nodes} != wanted:
        raise SystemExit("expected scorer functions not found in pinned source")
    ns = {"re": re}
    exec(
        compile(ast.Module(body=nodes, type_ignores=[]), SCORER_PATH, "exec"),
        ns,
    )
    return {
        "En.MC": ns["get_score_one_longbook_choice_eng"],
        "Code.Debug": ns["get_score_one_code_debug"],
    }


# Standalone reimplementation of the two functions at parent commit 1bcc19f
# (before ae0cdc5), for attribution of the README table. See README of this
# submission for the diff and commit links.
def pre_change_choice(pred: str, label, model_name: str) -> bool:
    pred = pred.strip()
    if pred == "":
        return False
    if pred[0] in "ABCD":
        return pred[0] in label
    if pred in label:
        return True
    for c in ["\n", '"', "'", ".", ",", "?", "!", "{", "}"]:
        pred = pred.replace(c, " ")
    while "  " in pred:
        pred = pred.replace("  ", " ")
    for prefix in ["answer is:", "answer:", "answer is", "option is"]:
        idx = pred.find(prefix)
        if idx == -1:
            continue
        if len(pred) < idx + len(prefix) + 1:
            return False
        after_prefix = pred[idx + len(prefix) + 1 :]
        for s in label:
            if after_prefix.startswith(s):
                return True
        return False
    for word in pred.split():
        if word in "ABCD":
            return word in label
    return False


def pre_change_code_debug(pred: str, label, model_name: str) -> bool:
    pred = pred.strip()
    label_c = label[1]
    fn_name = label[0]
    if pred[:2] in [f"{label_c}.", f"{label_c}:"]:
        return True
    pred = pred.strip()
    for c in ["\n", "`", "'", '"', "-", "*", "Option", "option"]:
        pred = pred.replace(c, " ")
    while "  " in pred:
        pred = pred.replace("  ", " ")
    for prefix in ["answer is:", "is:", "answer:", "correct option is:"]:
        idx = pred.find(prefix)
        if idx == -1:
            continue
        if len(pred) < idx + len(prefix) + 1:
            return False
        pred = pred[idx + len(prefix) + 1 :]
        for s in [label_c, fn_name]:
            if pred.startswith(s):
                return True
        return False
    return False


PRE_CHANGE = {"En.MC": pre_change_choice, "Code.Debug": pre_change_code_debug}


def get_pred(row: dict) -> str:
    for key in ("prediction", "pred"):
        if key in row:
            return row[key]
    raise ValueError("prediction field missing")


def get_label(row: dict):
    for key in ("ground_truth", "label"):
        if key in row:
            return row[key]
    raise ValueError("label field missing")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path("InfiniteBench"))
    args = parser.parse_args()

    try:
        git_text(args.repo, f"{COMMIT}:{SCORER_PATH}")
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"commit {COMMIT} is not available in {args.repo}") from exc

    scorer_src = git_text(args.repo, f"{COMMIT}:{SCORER_PATH}")
    readme_src = git_text(args.repo, f"{COMMIT}:{README_PATH}")
    if sha256_text(scorer_src) != SCORER_SHA256:
        raise SystemExit("compute_scores.py SHA-256 mismatch at pinned commit")
    if sha256_text(readme_src) != README_SHA256:
        raise SystemExit("README.md SHA-256 mismatch at pinned commit")

    print("InfiniteBench README result cells vs pinned predictions/scorer")
    print(f"commit: {COMMIT}")
    print(f"parent used for pre-change predicate: {PARENT_BEFORE_SCORE_CHANGE}")
    print(f"{SCORER_PATH} sha256: {SCORER_SHA256}")
    print(f"{README_PATH} sha256: {README_SHA256}")
    print()

    header, table = parse_readme_table(readme_src)
    cur_fns = current_functions(scorer_src)

    all_cells = 0
    current_matches = 0
    pre_matches = 0
    for task_label, task_file in TASKS:
        cells = table[task_label]
        if len(cells) != len(MODELS):
            raise SystemExit(f"unexpected column count for {task_label}")
        print(f"== {task_label} ({task_file}) ==")
        print(
            f"{'model':18s} {'n':>4s} {'README':>9s} {'current':>9s} "
            f"{'pre-change':>11s}  {'cur==README':>11s} {'pre==README':>11s}"
        )
        for (key, display), cell in zip(MODELS, cells):
            raw = git_text(
                args.repo,
                f"{COMMIT}:results/{key}/preds_{task_file}.jsonl",
            )
            rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
            cur_fn = cur_fns[task_label]
            pre_fn = PRE_CHANGE[task_label]
            cur_hits = 0
            pre_hits = 0
            for row in rows:
                pred = get_pred(row)
                label = get_label(row)
                cur_hits += int(cur_fn(pred, label, key))
                pre_hits += int(pre_fn(pred, label, key))
            n = len(rows)
            cur_pct = 100.0 * cur_hits / n
            pre_pct = 100.0 * pre_hits / n
            cur_ok = cell_matches(cell, cur_pct)
            pre_ok = cell_matches(cell, pre_pct)
            all_cells += 1
            current_matches += int(cur_ok)
            pre_matches += int(pre_ok)
            print(
                f"{display:18s} {n:4d} {cell:>9s} {cur_pct:8.2f}% "
                f"{pre_pct:10.2f}%  {str(cur_ok):>11s} {str(pre_ok):>11s}"
            )
        print()
    print(
        f"Summary: README cells reproduced by current scorer {current_matches}/{all_cells}; "
        f"by pre-change scorer {pre_matches}/{all_cells}."
    )
    print(
        "The pre-change functions are a standalone reimplementation of the "
        "parent-commit behavior; the primary observation is the current "
        "fixed-commit scorer versus the fixed-commit README table."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
