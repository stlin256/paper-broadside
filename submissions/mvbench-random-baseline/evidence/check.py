"""Recompute MVBench chance levels. Python 3.10+, standard library only."""

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path
from time import sleep
from urllib.request import urlopen


REVISIONS = {
    "8356c6a78f22ee0ecb5b00e1109e23610f6ec975":
        "f70060145166bb252d451192b76d914106fd3b886df0620dd47b7e81e36f8c54",
    "230a2d4fac8900333c61754641c7a13e069ac9c6":
        "64002956c4f1d19f992fdb7076c1348fc5af598c463579243e61ea34add73e5b",
}
TASKS = """
action_antonym action_count action_localization action_prediction action_sequence
character_order counterfactual_inference egocentric_navigation episodic_reasoning
fine_grained_action fine_grained_pose moving_attribute moving_count moving_direction
object_existence object_interaction object_shuffle scene_transition state_change
unexpected_action
""".split()


def fetch(revision, name):
    url = f"https://huggingface.co/datasets/OpenGVLab/MVBench/resolve/{revision}/json/{name}"
    for attempt in range(3):
        try:
            with urlopen(url, timeout=30) as response:
                return response.read()
        except OSError:
            if attempt == 2:
                raise
            sleep(attempt + 1)


def summarize(label, counts):
    n, options = sum(counts.values()), sum(k * m for k, m in counts.items())
    per_question = sum(Fraction(m, k) for k, m in counts.items()) / n
    pooled = Fraction(n, options)
    bins = " ".join(f"{counts[k]:4}" for k in range(1, 6))
    print(f"{label:26} {bins} | {n:4} {options:5} |"
          f" {float(100 * pooled):10.6f} {float(100 * per_question):10.6f}")
    return options, per_question


def audit(revision, directory=None):
    def load(name):
        return (directory / name).read_bytes() if directory else fetch(revision, name)

    names = sorted(task + ".json" for task in TASKS)
    with ThreadPoolExecutor(max_workers=4) as pool:
        files = dict(zip(names, pool.map(load, names)))
    digest = hashlib.sha256()
    for name, raw in files.items():
        digest.update(name.encode("ascii") + b"\0" + raw)
    if digest.hexdigest() != REVISIONS[revision]:
        raise ValueError(f"Check revision and raw file bytes (including newlines): {revision}")

    print(f"\n{revision}  SHA-256 OK")
    print("task                       n(1) n(2) n(3) n(4) n(5) |    N sum_k |"
          "  N/sum_k %   mean 1/k %")
    total = Counter()
    extra = Fraction()
    by_task = {}
    singletons = []
    for name, raw in files.items():
        rows = json.loads(raw)
        if len(rows) != 200:
            raise ValueError(f"Unexpected task size: {name}")
        counts = Counter()
        for index, row in enumerate(rows, 1):
            choices = row["candidates"]
            k = len(choices)
            if not 1 <= k <= 5 or len(set(choices)) != k or choices.count(row["answer"]) != 1:
                raise ValueError(f"Check choices or key: {name} #{index}")
            counts[k] += 1
            if k == 1:
                singletons.append((name, index))
        options, _ = summarize(name[:-5], counts)
        extra += Fraction(1, options)  # mvbench.ipynb, raw line 539
        by_task[name] = counts
        total.update(counts)

    options, chance = summarize("ALL", total)
    notebook = (sum(total.values()) + extra) / options
    print(f"Notebook total: {float(100 * notebook):.6f}%")
    print(f"Question-weighted chance: {100 * chance} percent")
    print("Single-option rows (1-based):", singletons)
    ci = by_task["counterfactual_inference.json"]
    summarize("CI excluding k=1", Counter({k: m for k, m in ci.items() if k > 1}))
    return by_task


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", nargs=2, type=Path, metavar=("FIRST", "LATER"),
                        help="Use the two local json directories in chronological order.")
    args = parser.parse_args()
    first, later = [audit(rev, path) for rev, path in zip(REVISIONS, args.local or [None, None])]
    if first != later:
        raise ValueError("Per-task choice counts differ across revisions")
    print("\nAll 20 task histograms agree across revisions.")
