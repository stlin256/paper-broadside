"""One validation call, two AP readouts. Original fixtures only, no weights.

Use --work with a new directory. Without --source, obtain seven fixed sources
from the authors' repository. Only the reviewed subset is compiled. COCOeval
uses local synthetic JSON. Each case reuses the two scratch JSON paths.
"""

import argparse
import ast
from contextlib import redirect_stdout
import hashlib
from importlib.metadata import version
import io
import json
import math
import os
from pathlib import Path
import platform
from itertools import combinations
from types import SimpleNamespace as NS
from urllib.request import urlopen

import numpy as np
import torch

REV = "453c6e38a51e9d1d5a2aa5fb7f1014a711913397"
PINS = {
    "model": (
        "ultralytics/engine/model.py",
        "b9e987dfe093c0a4cc6db8899c8aad45e08dcbee5310af550fbdfbbf7548ab18",
    ),
    "validator": (
        "ultralytics/engine/validator.py",
        "5575014e5d6af0c20548b8e78d7b1a250b8a555b0644a34f8305da612add5486",
    ),
    "ten": (
        "ultralytics/models/yolov10/val.py",
        "14291e2108d54cb96a920142332226425b83f0967b3040f4ae8edebb0616389c",
    ),
    "detect": (
        "ultralytics/models/yolo/detect/val.py",
        "3c8ad581ed9dc918d261f0af38ece97a90269dc6a663d48915b78ff2852856da",
    ),
    "metrics": (
        "ultralytics/utils/metrics.py",
        "539d0c8ad2fe7d05f5da613768938e5a03edace402971932c7c4174761243e03",
    ),
    "ops": (
        "ultralytics/utils/ops.py",
        "6d236078c9c052d222ae85bea4cd83a1254dcc2f054829caf44333db1e1973de",
    ),
    "converter": (
        "ultralytics/data/converter.py",
        "0c9e5a4a4ef0f9104aaabac0054a0e6a13ff2e071c9fbba3252995b9f3a4069b",
    ),
}
MAP = "metrics/mAP50-95(B)"
SIDE = 640
TOP = 300
SEQUENCES = {"A": [0], "B": [0, 2, 3, 4, 1], "both_hits": [0, 1], "miss_only": [2]}
AP_COCO = {"A": 51 / 101, "B": (51 + 50 * 0.4) / 101, "both_hits": 1.0, "miss_only": 0.0}


def checked_trees(directory):
    trees = {}
    for name, (path, digest) in PINS.items():
        if directory is None:
            url = f"https://raw.githubusercontent.com/THU-MIG/yolov10/{REV}/{path}"
            with urlopen(url, timeout=90) as stream:
                raw = stream.read()
        else:
            raw = (directory / (name + ".py")).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("unexpected source: " + path)
        trees[name] = ast.parse(raw)
    return trees


def get_nodes(tree, names):
    result = []
    for name in names.split():
        (node,) = [
            n
            for n in tree.body
            if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name == name
        ]
        result.append(node)
    return result


def extract(tree, names, env, owner=None):
    if owner:
        (tree,) = get_nodes(tree, owner)
    nodes = get_nodes(tree, names)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<verified selection>", "exec"), env)
    return {n.name: env[n.name] for n in nodes}


def fail(message):
    raise RuntimeError(str(message))


def noop(*a, **kw):
    pass


class Timer:
    t = 0

    def __init__(self, **kw):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def requirements(x):
    assert x == "pycocotools>=2.0.6" and version("pycocotools") == "2.0.10"


def setup(trees):
    # No imports of the training package. Bind the inference decorator to
    # torch.inference_mode on CPU and bypass filesystem/config integrations.
    env = dict(
        torch=torch,
        np=np,
        os=os,
        Path=Path,
        json=json,
        SimpleClass=object,
        smart_inference_mode=torch.inference_mode,
        Profile=Timer,
        callbacks=NS(add_integration_callbacks=noop),
        TQDM=lambda iterable, **kw: iterable,
        select_device=lambda *args: torch.device("cpu"),
        check_imgsz=lambda sz, **kw: sz,
        de_parallel=lambda model: model,
        LOGGER=NS(info=noop, warning=fail),
        colorstr=lambda *a: "",
        check_requirements=requirements,
    )
    env["ops"] = NS(
        **extract(trees["ops"], "xywh2xyxy xyxy2xywh scale_boxes clip_boxes v10postprocess", env)
    )
    env["converter"] = NS(**extract(trees["converter"], "coco80_to_coco91_class", env))
    extract(trees["metrics"], "box_iou smooth compute_ap ap_per_class Metric DetMetrics", env)
    init = extract(trees["metrics"], "__init__", env, "ConfusionMatrix")
    env["ConfusionMatrix"] = type("ConfusionMatrix", (), init)
    # Bind the original class methods in their usual inheritance order.
    base = extract(
        trees["validator"], "__call__ match_predictions check_stats", env, "BaseValidator"
    )
    detect = extract(
        trees["detect"],
        "preprocess init_metrics get_desc _prepare_batch _prepare_pred update_metrics _process_batch pred_to_json get_stats finalize_metrics eval_json",
        env,
        "DetectionValidator",
    )
    ten = extract(trees["ten"], "postprocess", env, "YOLOv10DetectionValidator")
    env["validate"] = type("Selected", (), {**base, **detect, **ten, "run_callbacks": noop})
    extract(trees["model"], "val", env, "Model")
    return env


def xywh(cell):
    # Distinct 16x16 boxes, no fractional corners or overlaps.
    assert 0 <= cell < 400
    return [12 + 24 * (cell % 20), 12 + 24 * (cell // 20), 16, 16]


def coco_box(cell):
    x, y, w, h = xywh(cell)
    return [x - 8, y - 8, w, h]


class Batch(list):
    pass


def run_case(env, folder, name, all_categories, fixed=None):
    mapping = env["converter"].coco80_to_coco91_class()
    labels = {i: str(c) for i, c in enumerate(mapping)}
    assert len(mapping) == 80
    others = [(5 + c, c) for c in range(1, 80)] if all_categories else []
    targets = [(0, 0), (1, 0)] + others
    front = [(i, 0) for i in SEQUENCES[name]] + others
    # Always take the real top-300 path. Fill only other classes with lower
    # scores. When present, their single ground truth is always matched first.
    predictions = front + [(85 + j, 1 + j % 79) for j in range(TOP - len(front))]
    assert max(sum(c == k for i, c in predictions) for k in range(80)) <= 6
    tensor = torch.full((1, 84, 8400), 1e-6)
    for rank, (cell, category) in enumerate(predictions):
        tensor[0, :4, rank] = torch.tensor(xywh(cell))
        tensor[0, 4 + category, rank] = 0.99 - 0.002 * rank
    data = dict(
        info={},
        images=[dict(id=1, width=SIDE, height=SIDE, file_name="1.jpg")],
        categories=[dict(id=i, name=str(i)) for i in mapping],
        annotations=[
            dict(
                id=i + 1,
                image_id=1,
                category_id=mapping[c],
                bbox=coco_box(cell),
                area=256,
                iscrowd=0,
            )
            for i, (cell, c) in enumerate(targets)
        ],
    )
    anno = folder / "annotations" / "instances_val2017.json"
    anno.write_text(json.dumps(data))
    n = len(targets)
    loader = Batch(
        [
            {
                "img": torch.zeros((1, 3, SIDE, SIDE), dtype=torch.uint8),
                "im_file": ["1.jpg"],
                "ori_shape": [(SIDE, SIDE)],
                "ratio_pad": [((1.0, 1.0), (0.0, 0.0))],
                "batch_idx": torch.zeros(n),
                "cls": torch.tensor([[c] for i, c in targets], dtype=torch.float32),
                "bboxes": torch.tensor([xywh(i) for i, c in targets], dtype=torch.float32) / SIDE,
            }
        ]
    )
    loader.dataset = Batch(["1.jpg"])
    loader.dataset.im_files = ["1.jpg"]

    class Source:
        # Return synthetic head scores, no detector inference.
        device = torch.device("cpu")
        fp16 = engine = jit = False
        stride = 32
        pt = True
        names = labels
        eval = warmup = noop

        def __call__(self, image, **kw):
            return {"one2one": tensor}

    env["AutoBackend"] = lambda **kw: Source()
    env["check_det_dataset"] = lambda path: dict(
        path=folder, val=str(folder / "coco" / "val2017.txt")
    )
    captured = {}

    class Observer(env["validate"]):
        def __init__(self, args, _callbacks):
            self.args = NS(
                **args,
                augment=False,
                dnn=False,
                device="cpu",
                half=False,
                split="val",
                plots=False,
                imgsz=SIDE,
                conf=0.001,
                max_det=TOP,
                single_cls=False,
                save_hybrid=False,
                save_txt=False,
                save_json=False,
            )
            self.dataloader = loader
            self.metrics = env["DetMetrics"]()
            self.save_dir = folder
            self.speed = self.metrics.speed.copy()
            self.iouv = torch.linspace(0.5, 0.95, 10)
            self.niou = len(self.iouv)

        def __call__(self, *a, **kw):
            stats = super().__call__(*a, **kw)
            captured.update(stats=stats, validator=self)
            return stats

    model = NS(overrides={}, callbacks={}, model=object())
    trace = io.StringIO()
    with redirect_stdout(trace):
        returned = env["val"](model, validator=Observer, data="coco.yaml", batch=256)
    validator = captured["validator"]
    assert validator.is_coco and validator.args.save_json and returned is validator.metrics
    assert returned is model.metrics and len(validator.jdict) == TOP
    for item, (cell, c) in zip(validator.jdict, predictions):
        assert item["bbox"] == coco_box(cell) and item["category_id"] == mapping[c]
    assert all(a["score"] > b["score"] for a, b in zip(validator.jdict, validator.jdict[1:]))
    if fixed is not None:
        fingerprint = (
            sorted((x["category_id"], tuple(x["bbox"])) for x in validator.jdict),
            [(x["category_id"], x["score"]) for x in validator.jdict],
        )
        assert fixed.setdefault("fingerprint", fingerprint) == fingerprint
    flags = validator.stats["tp"][0]
    correct = [point in targets for point in predictions]
    assert flags.shape == (TOP, 10) and torch.equal(
        flags, torch.tensor(correct)[:, None].expand_as(flags)
    )
    # Compare the printed COCO AP to the scalar captured from its return dict.
    lines = [
        l
        for l in trace.getvalue().splitlines()
        if "Average Precision" in l and "0.50:0.95" in l and "area=   all" in l
    ]
    (line,) = lines
    reported = float(line.rsplit("=", 1)[1])
    official = float(captured["stats"][MAP])
    internal = float(returned.results_dict[MAP])
    expected = (AP_COCO[name] + len(others)) / (1 + len(others))
    assert math.isclose(official, expected, abs_tol=1e-9)
    assert abs(reported - official) <= 0.000501 and math.isclose(internal, float(returned.box.map))
    assert math.isclose(captured["stats"]["metrics/mAP50(B)"], official, abs_tol=1e-8)
    return {
        "case": name,
        "gt_classes": 1 + len(others),
        "gt_boxes": len(targets),
        "predictions": len(predictions),
        "class0_matches": [int(x) for x in correct[: len(SEQUENCES[name])]],
        "per_class_max_detections": max(sum(c == k for i, c in predictions) for k in range(80)),
        "stdout_coco_ap": reported,
        "validator_stats_ap": official,
        "model_val_box_map": internal,
        "independent_coco_ap": expected,
        "checks": "all labels, boxes, score order and matches at 10 thresholds",
    }


def sweep(env, work, all_classes):
    # Two fixed hits, four fixed misses. Keep within-group ordering constant.
    # Only assign the six confidence ranks differently to the same boxes.
    controls = []
    fixed = {}
    for first, second in combinations(range(1, 7), 2):
        good = iter([0, 1])
        bad = iter([2, 3, 4, 5])
        key = "hits-" + str(first) + "-" + str(second)
        SEQUENCES[key] = [next(good) if r in (first, second) else next(bad) for r in range(1, 7)]
        # Full recall. 51 thresholds up to .5, 50 above. The interpolated
        # precision is the maximum at each reachable recall or higher.
        AP_COCO[key] = (51 * max(1 / first, 2 / second) + 50 * (2 / second)) / 101
        controls.append(run_case(env, work, key, all_classes, fixed))
    inversions = []
    ties = 0
    for left, right in combinations(controls, 2):
        dx = left["validator_stats_ap"] - right["validator_stats_ap"]
        dy = left["model_val_box_map"] - right["model_val_box_map"]
        if min(abs(dx), abs(dy)) < 1e-10:
            ties += 1
        elif dx * dy < 0:
            inversions.append([left["case"], right["case"]])
    assert len(controls) == 15
    assert ["hits-1-6", "hits-2-3"] in inversions
    return dict(
        same_boxes_and_scores_verified=True,
        comparisons=105,
        near_ties=ties,
        strict_reversals=inversions,
        cases=controls,
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "--source",
        type=Path,
        help="optional directory of pinned inputs named by the keys in PINS plus .py",
    )
    p.add_argument("--work", required=True, type=Path, help="new scratch directory")
    args = p.parse_args()
    env = setup(checked_trees(args.source))
    torch.set_num_threads(1)
    args.work.mkdir(parents=True, exist_ok=False)
    (args.work / "annotations").mkdir()
    rows = []
    for all_classes in [False, True]:
        for name in SEQUENCES:
            rows.append(run_case(env, args.work, name, all_classes))
        a, b, perfect, miss = rows[-4:]
        assert a["validator_stats_ap"] < b["validator_stats_ap"]
        assert a["model_val_box_map"] > b["model_val_box_map"]
        assert perfect["model_val_box_map"] > a["model_val_box_map"] > miss["model_val_box_map"]
    sweeps = [sweep(env, args.work, mode) for mode in (False, True)]
    result = {
        "revision": REV,
        "files_sha256": PINS,
        "python": platform.python_version(),
        "packages": {k: version(k) for k in ("torch", "numpy", "pycocotools")},
        "scope": "Controlled detector head output. No real images, checkpoints, training or historical table replication.",
        "rows": rows,
        "equal_six_box_controls": sweeps,
    }
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main()
