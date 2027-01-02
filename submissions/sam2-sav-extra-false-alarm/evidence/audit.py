"""SA-V evaluator audit. No images from the dataset or model weights needed.

First prepare indices 0..4 in a fresh directory. Each invocation creates three
small synthetic PNG label maps. Then supply the verified official files.
"""

import argparse
import csv
import hashlib
import itertools
import json
from importlib.metadata import version
import math
from pathlib import Path
import platform
import subprocess
import sys
from types import ModuleType

import numpy as np
from PIL import Image

OFFICIAL = "2b90b9f5ceec907a1c18123530e92e794ad901a4"
INITIAL = "0c5f8c54321b08c451d7680e12892f8017f819ca"
PROPOSAL = "19598a317bc452301c82eafc6be03d57d06cd39d"
FILES = {
    "sav_evaluator.py": "1b11190b7de3d141f4610005a1b18235fd9bc97350889a1107b5511fd73ac9c9",
    "utils/sav_benchmark.py": "f63c444825ce5807d2736b2608bdcf2b9c92d2076f029219b087530e1c1bf768",
    "initial.py": "3cfa5e4da22d7966936cd5ca9c04ed0441e839cdb8dd778cc1688a59bd8c27ed",
    "pr784.py": "ea5ecfe6d93d3f3dc410d440ecdc0951d97c291ef99fdea9c46956f06826aada",
}
# Foreground is the same square whenever present. Frame zero is a correct prompt.
BITS = {"truth": "10011", "fewer_errors": "10001", "extra_false_alarm": "11001"}
ROOTS = ("fewer_errors", "extra_false_alarm")


def field(present):
    a = np.zeros((32, 32), dtype=np.uint8)
    if present:
        a[10:22, 10:22] = 255
    return a


MASKS = [field(i) > 0 for i in range(2)]


def name(work, root, i):
    return work / root / "clip" / "000" / f"{i:05d}.png"


def make_frame(work, i):
    for root, pattern in BITS.items():
        p = name(work, root, i)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("xb") as f:
            Image.fromarray(field(int(pattern[i]))).save(f, format="PNG")


def verified(root):
    material = {}
    for rel, digest in FILES.items():
        raw = (root / rel).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("source mismatch: " + rel)
        material[rel] = raw

    def read(rel):
        module = ModuleType("selected_sav")
        module.__file__ = str(root / rel)
        exec(compile(material[rel], rel, "exec"), module.__dict__)
        return module

    return [read(k) for k in ("utils/sav_benchmark.py", "initial.py", "pr784.py")]


def observe(module, work, pred, skip=True):
    score = module.VideoEvaluator(str(work / "truth"), str(work / pred), skip_first_and_last=skip)
    clip, j, f = score("clip")
    assert clip == "clip" and math.isclose(j["000"], f["000"])
    return j["000"]


def cli(source, work, pred, flags):
    result = work / pred / "results.csv"
    # This file is written by the official command in a new fixture folder.
    call = [
        sys.executable,
        "-B",
        str(source / "sav_evaluator.py"),
        "--gt_root",
        str(work / "truth"),
        "--pred_root",
        str(work / pred),
        "-n",
        "1",
        *flags,
    ]
    result_proc = subprocess.run(call, check=True, text=True, capture_output=True, timeout=120)
    with result.open() as f:
        rows = list(csv.reader(f, skipinitialspace=True))
    assert len(rows) == 3 and rows[1][0].strip() == "Global score"
    jf, j, f = map(float, rows[1][2:])
    assert jf == j == f and f"J&F: {jf:.1f}" in result_proc.stdout
    return jf


def feed(module, truth, pred, registered=False):
    ev = module.Evaluator(name="clip", obj_id="000")
    if registered:
        ev.objects_in_gt.add(1)
    for a, b in zip(truth, pred, strict=True):
        ev.feed_frame(mask=MASKS[b], gt=MASKS[a])
    j, f = ev.conclude()
    assert math.isclose(j[1], f[1])
    return {
        "count": len(ev.object_iou[1]),
        "frame_scores": [int(z) for z in ev.object_iou[1]],
        "jf": j[1],
    }


def compare(module, initial, proposal, root, work):
    for k, bits in BITS.items():
        directory = name(work, k, 0).parent
        assert sorted(x.name for x in directory.iterdir()) == [
            name(work, k, n).name for n in range(5)
        ]
        for i, bit in enumerate(bits):
            with Image.open(name(work, k, i)) as im:
                assert np.array_equal(np.asarray(im), field(int(bit)))
        if (work / k / "results.csv").exists():
            raise FileExistsError("use a new work directory")
    output = {}
    for pred in ROOTS:
        truth = list(map(int, BITS["truth"][1:-1]))
        guess = list(map(int, BITS[pred][1:-1]))
        expected = 100 * sum(x == y for x, y in zip(truth, guess)) / len(truth)
        log = feed(module, truth, guess)
        current = observe(module, work, pred)
        first = observe(initial, work, pred)
        changed = observe(proposal, work, pred)
        all_frames = observe(module, work, pred, False)
        assert math.isclose(log["jf"], current) and math.isclose(first, current)
        assert math.isclose(changed, expected)
        assert math.isclose(
            all_frames, 100 * sum(a == b for a, b in zip(BITS["truth"], BITS[pred])) / 5
        )
        scores = {}
        for key, flags in [
            ("default", []),
            ("strict", ["--strict"]),
            ("include_ends", ["--strict", "--do_not_skip_first_and_last_frame"]),
        ]:
            val = cli(root, work, pred, flags)
            assert abs(val - (all_frames if key == "include_ends" else current)) <= 0.051
            scores[key] = val
        output[pred] = {
            "scored_frames": log,
            "official_cli_percent": scores,
            "first_release_video_evaluator": first,
            "pr784_video_evaluator": changed,
            "fixed_three_frames_reference": expected,
        }
    assert output[ROOTS[0]]["scored_frames"]["jf"] < output[ROOTS[1]]["scored_frames"]["jf"]
    return output


def exhaustive(module):
    # Five scored frames after removing endpoints, two possible masks per frame.
    # Exclude all-absent GT so that every run has a defined object-level score.
    n = 5
    patterns = list(itertools.product((0, 1), repeat=n))
    cases = 0
    groups = {
        tag: dict(total=0, increased=0, unchanged=0, decreased=0)
        for tag in ["all", "first_scored_gt_present", "first_scored_gt_absent"]
    }
    for gt in patterns:
        if not any(gt):
            continue
        table = {}
        for pred in patterns:
            cases += 1
            gives = feed(module, gt, pred)
            start = next(i for i in range(n) if gt[i] or pred[i])
            matches = [int(a == b) for a, b in zip(gt, pred)]
            assert gives["count"] == n - start and gives["frame_scores"] == matches[start:]
            assert math.isclose(gives["jf"], 100 * sum(matches[start:]) / (n - start))
            reference = feed(module, gt, pred, True)
            assert math.isclose(reference["jf"], 100 * sum(matches) / n)
            table[pred] = (gives["jf"], reference["jf"])
        for pred in patterns:
            for i in range(n):
                if gt[i] or pred[i]:
                    continue
                altered = pred[:i] + (1,) + pred[i + 1 :]
                assert math.isclose(table[pred][1] - table[altered][1], 100 / n)
                delta = table[altered][0] - table[pred][0]
                key = (
                    "increased" if delta > 1e-9 else "decreased" if delta < -1e-9 else "unchanged"
                )
                for tag in [
                    "all",
                    "first_scored_gt_present" if gt[0] else "first_scored_gt_absent",
                ]:
                    groups[tag]["total"] += 1
                    groups[tag][key] += 1
    assert cases == 992 and groups["all"]["total"] == 1200
    assert groups["all"]["increased"] > 0
    assert (
        groups["first_scored_gt_present"]["total"]
        == groups["first_scored_gt_present"]["decreased"]
    )
    return {
        "pairs_of_gt_and_prediction": cases,
        "one_extra_false_positive": groups,
        "object_registered_in_advance": "all 1200 decrease by 20 points",
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--work", required=True, type=Path)
    p.add_argument("--frame", type=int, choices=range(5))
    p.add_argument("--source", type=Path)
    a = p.parse_args()
    if a.frame is not None:
        make_frame(a.work, a.frame)
        return
    if not a.source:
        p.error("need --source for scoring")
    module, first, proposal = verified(a.source)
    result = {
        "python": platform.python_version(),
        "packages": {
            k: version(k)
            for k in ("numpy", "Pillow", "opencv-python-headless", "scikit-image", "tqdm")
        },
        "commits": {"main": OFFICIAL, "first": INITIAL, "related_closed_pr_784": PROPOSAL},
        "source_sha256": FILES,
        "scope": "Constructed binary masks; no model, published scores, or dataset frames.",
        "sequence": BITS,
        "readouts": compare(module, first, proposal, a.source, a.work),
        "binary_five_scored_frames": exhaustive(module),
    }
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main()
