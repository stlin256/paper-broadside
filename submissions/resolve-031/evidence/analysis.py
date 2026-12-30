"""POPE Popular: fixed noun prior versus held-out detector responses."""
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import islice
import json
from pathlib import Path
import re
import sys

NO = {"bottle", "car", "chair", "cup", "dining table"}


def load(path, digest):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != digest:
        raise ValueError(path)
    return [json.loads(x) for x in raw.splitlines()]


def synthetic(objects, ranking):
    return [(name, True) for name in objects[:3]] + [
        (name, False) for name in islice((c for c in ranking if c not in objects), 3)]


def measure(rows, threshold, predictions):
    out = {}
    for label in ("rule", "detector"):
        def predict(img, obj):
            if label == "rule":
                return obj not in NO
            return max(predictions[img].get(obj, [0.0])) >= threshold
        cm = Counter((predict(i, c), y) for i, c, y in rows)
        tp, fp, tn, fn = (cm[True, True], cm[True, False], cm[False, False], cm[False, True])
        out[label] = {"tp_fp_tn_fn": [tp, fp, tn, fn],
                      "acc": 100 * (tp + tn) / len(rows), "f1": 200 * tp / (2 * tp + fp + fn)}
    delta = {k: out["detector"][k] - out["rule"][k] for k in ("acc", "f1")}
    return {"n": len(rows), **out, "delta_pp": delta}


def groups(rows, cutoff, detections):
    bins = defaultdict(list)
    for i, c, y in rows:
        bins[c, y].append((i, c, y))
    balanced, expected, support = [], 0, {}
    for c in sorted(set(c for _, c, _ in rows)):
        both = [bins[c, flag] for flag in (True, False)]
        m = min(map(len, both))
        if not m:
            continue
        support[c] = m
        for group in both:
            balanced.extend(group[:m])
            expected += m * sum((max(detections[i].get(obj, [0.0])) >= cutoff) == y
                                for i, obj, y in group) / len(group)
    return {"raw": measure(rows, cutoff, detections),
            "common_before_balance": measure([r for r in rows if r[1] in support], cutoff, detections),
            "matched": measure(balanced, cutoff, detections),
            "matched_pairs_by_noun": support,
            "mean_matched_detector_accuracy": 100 * expected / len(balanced)}


def main(folder, filepath):
    annotations = load(folder / "annotations.json", "026b85c4c8679c1cb144127f88504af30df042fed09fdad56419a335fafe0b2d")
    released = load(folder / "popular.json", "fa3a986eb3d586ceb527371112ad7170f398835cbe0a3f08a7e888771dbd8bd6")
    det = dict(map(json.loads, filepath.read_text().splitlines()))
    old = [(int(r["image"].split("_")[-1][:-4]),
            re.fullmatch(r"Is there an? (.+) in the image\?", r["text"])[1],
            r["label"] == "yes") for r in released]
    before = {i for i, _, _ in old}
    labels = {r["image_id"]: r["objects"] for r in annotations}
    if len(det) != 5000 or len(before) != 500 or len(labels) != 40504 or not det.keys() <= labels.keys():
        raise ValueError("unexpected image coverage")
    # Exclude both the published 500 and the entire image split used for this test.
    ref = [x for i, x in labels.items() if i not in before and i not in det and len(x) >= 3]
    freq = Counter(obj for objects in ref for obj in objects)
    ranking = [k for k, v in freq.most_common()]
    totals = Counter(pair for x in ref for pair in synthetic(x, ranking))
    if {c for c in ranking if totals[c, False] > totals[c, True]} != NO:
        raise ValueError("Prior changed after holdout")
    fresh_ids = [i for i in det if i not in before and len(labels[i]) >= 3]
    fresh_ids.sort(key=lambda i: sha256(f"POPE-031/{i}".encode()).digest())
    original_overlap = [r for r in old if r[0] in det]
    unseen = [(i, c, y) for i in fresh_ids for c, y in synthetic(labels[i], ranking)]
    if len(fresh_ids) != 2743 or len(original_overlap) != 444:
        raise ValueError("unexpected holdout size")
    if len({(i, c) for i, c, _ in unseen}) != 6 * len(fresh_ids):
        raise ValueError("duplicate question")
    print(json.dumps({"reference_images": len(ref), "original_rule_hits": sum(
        (c not in NO) == y for _, c, y in old),
        "subsets": {name: {str(cut): groups(rows, cut, det) for cut in (0.3, 0.5, 0.7)}
                    for name, rows in [("old_74", original_overlap), ("new_500", unseen[:3000]),
                                       ("new_2743", unseen)]}}, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
