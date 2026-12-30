"""Recompute a turn-position audit from pinned question tables, without video.

Run with Python 3.12 and pyarrow 25.0.1. Only downloads missing metadata files
to --cache, never runs dataset code. Output is deterministic and contains counts
and rates, not question or answer texts.
"""
import argparse
import hashlib
import json
import pathlib
import re
import statistics
import urllib.request
from collections import Counter, defaultdict
from fractions import Fraction

import pyarrow.parquet as pq

REV = "3dlg-hcvc/ReVSI", "345a811321e2c9ec2b91a2e8df13e3a124584fa8"
VSI = "nyu-visionx/VSI-Bench", "3a6a1cf9ac54c403509b15260897cc6ddc41b408"
INPUTS = {
    "all": (REV, "all_frame/test-00000-of-00001.parquet",
            "d7b1daf6b4ab3cbb6191b775ee0d300745fa270439417c21dec034e27658b9e4"),
    "64": (REV, "64_frame/test-00000-of-00001.parquet",
           "dbd7a5a1f2069fe7c6c4dc34016e5cb604c4b139c93c94d2b993a1a51f54c6bc"),
    "32": (REV, "32_frame/test-00000-of-00001.parquet",
           "86c70c4c52d9d0d8ed6dd5cb619ea61359d2be17a83f3a0a0fd2e843846dffdf"),
    "16": (REV, "16_frame/test-00000-of-00001.parquet",
           "435960ec3339f6be87161e1e143eca6fd027923f1d19976a35396ec34fea435d"),
    "original": (VSI, "test.jsonl",
                 "aa3ff8cc2010e555f4f865ff96483812ec0b275005b68562f53bb114ad4db9db"),
    "debiased": (VSI, "test_debiased.parquet",
                 "dd4fcb087f724652f9f178af4ff6ebf2be1eb11bf7ffba51ce2b8396329ee9e1"),
}


def read(cache, spec):
    (repo, sha), path, digest = spec
    dest = cache / repo.replace("/", "_") / path
    if dest.exists():
        raw = dest.read_bytes()
    else:
        url = f"https://huggingface.co/datasets/{repo}/resolve/{sha}/{path}"
        with urllib.request.urlopen(url, timeout=90) as stream:
            raw = stream.read(3_000_000)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Unexpected file hash for {path}")
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
    if path.endswith(".jsonl"):
        rows = map(json.loads, raw.splitlines())
    else:
        rows = pq.ParquetFile(dest).read(use_threads=False).to_pylist()
    return [x for x in rows if x["question_type"] == "route_planning"]


def predict(first_blank, options, turn="Turn Back"):
    # Before the first movement, a starting turn is unrestricted.
    start = int(first_blank)
    keep = [i for i, seq in enumerate(options) if turn not in seq[start:]]
    return keep or list(range(len(options)))


def trial(row):
    steps = row["question"].lower().split("1. ")[1]
    assert steps.startswith(("[please fill in]", "go "))
    first_blank = steps.startswith("[please fill in]")
    assert steps.split("go ")[0].count("[please fill in]") == int(first_blank)
    choices = row["options"]
    assert [s[:3] for s in choices] == [f"{l}. " for l in "ABCD"[:len(choices)]]
    assert len(choices) in (3, 4) and len({s[3:] for s in choices}) == len(choices)
    options = [s[3:].split(", ") for s in choices]
    for seq in options:
        assert len(seq) == steps.count("[please fill in]")
        assert set(seq) <= {"Turn Left", "Turn Right", "Turn Back"}
    kept = predict(first_blank, options)
    controls = [predict(first_blank, options, t) for t in ("Turn Left", "Turn Right")]
    controls.append(predict(False, options))
    gold = "ABCD".index(row["ground_truth"])
    assert gold < len(options)
    score = lambda ids: Fraction(int(gold in ids), len(ids))
    return dict(n=len(options), k=len(kept), correct=gold in kept,
                id=row["id"], first_blank=first_blank, dataset=row["dataset"],
                scene=(row["dataset"], row.get("scene_id", row.get("scene_name"))),
                uniform=Fraction(1, len(options)), filtered=score(kept),
                left=score(controls[0]), right=score(controls[1]), any_back=score(controls[2]),
                first_kept_correct=(kept[0] == gold), last_kept_correct=(kept[-1] == gold),
                back_at_start=(first_blank and options[gold][0] == "Turn Back"))


def pct(values):
    return round(float(100 * statistics.mean(values)), 6)


def metrics(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["scene"]].append(row)
    wrong = sum(x["n"] - 1 for x in rows)
    missed = [x["id"] for x in rows if not x["correct"]]
    return {
        "questions": len(rows), "scenes": len(groups),
        "original_choices": dict(Counter(x["n"] for x in rows)),
        "remaining_choices": dict(Counter(x["k"] for x in rows)),
        "distractors": wrong, "removed_distractors": sum(x["n"] - x["k"] for x in rows) - len(missed),
        "removed_gold_ids": missed,
        "only_remaining_correct": sum(x["k"] == 1 and x["correct"] for x in rows),
        "gold_back_before_moving": sum(x["back_at_start"] for x in rows),
        "expected_pct": {k: pct(x[k] for x in rows)
                         for k in ("uniform", "filtered", "left", "right", "any_back")},
        "scene_macro_pct": {k: pct(statistics.mean(x[k] for x in group)
                                   for group in groups.values()) for k in ("uniform", "filtered")},
        "first_kept_hits": sum(x["first_kept_correct"] for x in rows),
        "last_kept_hits": sum(x["last_kept_correct"] for x in rows),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=pathlib.Path, default=pathlib.Path("cache"))
    args = parser.parse_args()
    inputs = {k: read(args.cache, spec) for k, spec in INPUTS.items()}
    index = {x["id"]: x for x in inputs["all"]}
    assert len(index) == len(inputs["all"]) and not inputs["16"]
    for name in ("32", "64"):
        for row in inputs[name]:
            assert all(row[k] == index[row["id"]][k] for k in (
                "scene_id", "dataset", "question", "options", "ground_truth"))
    results = {k: [trial(x) for x in rows] for k, rows in inputs.items()}
    all_rows = results["all"]
    # Match the same four-step layout across the two releases.
    def layout(question):
        return tuple(s.startswith("[please fill in]") if s.startswith(("[please fill in]", "go "))
                     else None for s in re.split(r"\b\d+\. ", question.lower())[1:])

    four = {k: metrics([trial(x) for x in inputs[k]
                        if layout(x["question"]) == (True, False, True, False)
                        and len(x["options"]) == 4])
            for k in ("all", "original", "debiased")}
    report = {k: metrics(rows) if rows else {"questions": 0} for k, rows in results.items()}
    report["four_step_turn_walk_turn_walk"] = four
    for field in ("first_blank", "dataset"):
        report["by_" + field] = {
            str(v): metrics([x for x in all_rows if x[field] == v])
            for v in sorted({x[field] for x in all_rows})
        }
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
