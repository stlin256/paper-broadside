"""Recompute the TAT-QA accounting sign checks from a local checkout.

Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0 and pandas 2.2.3.
Original code under MITNC-1.0. Upstream data and code are not included.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
import sys
from types import ModuleType


REV = "870accc41953dcde885aabeb963d94aabdc0fbc3"
DEV = "dataset_raw/tatqa_dataset_dev.json"
TEST = "dataset_raw/tatqa_dataset_test_gold.json"
SAMPLE = "sample_prediction.json"
DIGESTS = {
    DEV: "8da095a819af6db3c14877c6df2d4d29960e41d1a63dd1fa853507bd2a616af5",
    TEST: "c4d08418359c1d76468dec420ee748a37f48c06b63cb8ec2766f19d5d314b597",
    SAMPLE: "ea7a467d35ea5912fa3068e3eb180c238ea8ba3ca9bcbb29f6a853f174f0d7b6",
    "tatqa_metric.py": "2aeeac479f89f8c76300af1cc0e8d098eb86af84bc386b38b6ab4af484a6dea8",
    "tatqa_utils.py": "a84bb2f960737cf0a53733637a674cc4b20ef030a2be6a4b21dc2c4356f415ec",
}
# Only allow integer amounts with ordinary thousands separators.
POS = re.compile(r"(\$?)([1-9]\d{0,2}(?:,\d{3})+)")
NEG = re.compile(r"(\$?)\(([1-9]\d{0,2}(?:,\d{3})+)\)")
EXAMPLE = "8672c940043ce90c4ab20460bcd7d856"


def load(root):
    source = {}
    for path, digest in DIGESTS.items():
        data = (root / path).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Unexpected {path}. Check {REV} and use LF endings.")
        source[path] = data.decode("utf-8")
    modules = []
    for name in ("tatqa_utils", "tatqa_metric"):
        instance = ModuleType(name)
        sys.modules[name] = instance
        filename = name + ".py"
        exec(compile(source[filename], filename, "exec"), vars(instance))
        modules.append(instance)
    return (*modules, *(json.loads(source[key]) for key in (DEV, TEST, SAMPLE)))


def questions(dataset):
    return [q for section in dataset for q in section["questions"]]


def score(metric, q, pred):
    run = metric.TaTQAEmAndF1()
    run(ground_truth=q, prediction=[pred], pred_scale=q["scale"])
    em, f1, *_ = run.get_overall_metric()
    assert em == f1 and em in (0, 1)
    return int(em)


def paired(metric, data, split):
    totals = {"plain": Counter(), "brackets": Counter()}
    for q in questions(data):
        if q["answer_type"] != "span" or len(q["answer"]) != 1:
            continue
        raw = q["answer"][0]
        match = POS.fullmatch(raw) or NEG.fullmatch(raw)
        if not match:
            continue
        symbol, number = match.groups()
        kind = "plain" if POS.fullmatch(raw) else "brackets"
        tests = {
            "plain": symbol + number,
            "brackets": symbol + "(" + number + ")",
            "brackets_no_commas": symbol + "(" + number.replace(",", "") + ")",
            "explicit_minus": symbol + "-" + number,
        }
        assert raw == tests[kind]
        totals[kind]["n"] += 1
        for label, candidate in tests.items():
            totals[kind][label] += score(metric, q, candidate)
        if q["uid"] == EXAMPLE:
            assert kind == "brackets" and q["scale"] == "thousand"
            assert int(number.replace(",", "")) == 87791 - 67194
            print("test example", q["uid"], file=sys.stderr)
            for label, candidate in tests.items():
                print(label, metric.get_answer_str([candidate], q["scale"]),
                      "EM=F1", score(metric, q, candidate), file=sys.stderr)
    for kind, totals_row in totals.items():
        yield split, kind, totals_row


def sample_run(metric, dev, saved, edit):
    # Same per-question call as tatqa_eval.evaluate_json.
    run = metric.TaTQAEmAndF1()
    changed = 0
    for q in questions(dev):
        raw, scale = saved[q["uid"]]
        pred = raw
        if isinstance(raw, list):
            pred = [edit(x) if NEG.fullmatch(x) else x for x in raw]
        changed += int(pred != raw)
        run(ground_truth=q, prediction=pred, pred_scale=scale)
    outcomes = {r["uid"]: (r["em"], r["f1"]) for r in run._details}
    assert len(outcomes) == len(saved) == run._count == 1668
    return outcomes, changed


def main():
    if not __debug__:
        raise RuntimeError("Run without -O to retain all checks.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="TAT-QA checkout at " + REV)
    parser.add_argument("--sample", action="store_true", help="Score the archived predictions")
    args = parser.parse_args()
    utils, metric, dev, test, saved = load(args.root)
    assert len(questions(dev)) == 1668 and len(questions(test)) == 1663
    assert test[16]["questions"][0]["uid"] == EXAMPLE
    assert [row[1] for row in test[16]["table"]["table"][2:5]] == [
        "$(20,597)", "87,791", "$67,194"]
    out = csv.writer(sys.stdout, lineterminator="\n")
    if not args.sample:
        labels = ["n", "plain", "brackets", "brackets_no_commas", "explicit_minus"]
        out.writerow(["split", "gold"] + labels)
        for split, data in (("dev", dev), ("test_gold", test)):
            for _, kind, row in paired(metric, data, split):
                out.writerow([split, kind, *(row[x] for x in labels)])
        return

    def same(value):
        return value

    trials = [
        ("original", same),
        ("drop_commas", lambda x: x.replace(",", "")),
        ("drop_brackets", lambda x: x.replace("(", "").replace(")", "")),
        ("alternate_sign_parser", same),
    ]
    out.writerow(["condition", "n", "edited_predictions", "em_hits", "mean_f1",
                  "em_changes", "f1_changes"])
    baseline = None
    original = utils.negative_num_handle
    for condition, edit in trials:
        try:
            if condition == "alternate_sign_parser":
                # Counterfactual only. Change the sign test for BOTH sides.
                utils.negative_num_handle = lambda text: original(text.replace(",", ""))
            answers, changed = sample_run(metric, dev, saved, edit)
        finally:
            utils.negative_num_handle = original
        if baseline is None:
            baseline = answers
        ids = [[uid for uid, vals in answers.items() if vals[i] != baseline[uid][i]]
               for i in (0, 1)]
        em, f1 = zip(*answers.values())
        out.writerow([condition, len(answers), changed, int(sum(em)),
                      f"{sum(f1) / len(f1):.9f}", len(ids[0]), len(ids[1])])
        for uid in sorted(set(ids[0]) | set(ids[1])):
            print(condition, uid, "EM", baseline[uid][0], answers[uid][0],
                  "F1", float(baseline[uid][1]), float(answers[uid][1]), file=sys.stderr)


if __name__ == "__main__":
    main()
