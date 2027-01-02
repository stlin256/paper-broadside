"""Order sensitivity audit using the released nuScenes detection evaluator.

Only the small in-memory annotation database is synthetic. Each call reads a
real JSON file. Use a new work directory; the active input file is reused.
No model, test annotations, sensor data or server connection are required.
"""

import argparse
from collections import Counter
from contextlib import redirect_stderr
import hashlib
from importlib.metadata import version
import io
from itertools import permutations
import json
import math
from pathlib import Path
import platform

import numpy as np
import nuscenes
from nuscenes.eval.common.config import config_factory
from nuscenes.eval.detection.evaluate import DetectionEval
from nuscenes.utils.splits import create_splits_scenes

REV = "b40adc467b919192899405d9b77871afee8efa07"
PIN = {
    "common/data_classes.py": "0a499ec3fc863786467844e37a37456cb10d61050acb8b5b6e38bc9f5ddc1b9f",
    "common/utils.py": "7b6d40fd1e64b94c75a38bcc1e53f7a899f33230d5b8fa9bcfcc310d65949272",
    "common/loaders.py": "9853cb47dd898c85e2032507e6bb419460f173e6b9a3e069675efe0839e72fe7",
    "detection/data_classes.py": "0b5cb2d6614913c9f02a4fdcc3991eb3845b246f92b1eadba6047443a1cb5b72",
    "detection/evaluate.py": "1547188122d60ce0bc8600cb27861b10f624e3d38dbfb08e5569ffebb6cbba6e",
    "detection/algo.py": "460e1691c1391e01fe7c6f4576add6054b29cc280687513a9f9737b7363f4f38",
    "detection/configs/detection_cvpr_2019.json": "217f96cca4e80f790c4674ef72257a6863ee9a85b0ce185bc56488afc32c7a0b",
}
KINDS = [
    ("car", "vehicle.car", "vehicle.parked"),
    ("pedestrian", "human.pedestrian.adult", "pedestrian.standing"),
    ("bus", "vehicle.bus.rigid", "vehicle.stopped"),
    ("truck", "vehicle.truck", "vehicle.parked"),
    ("bicycle", "vehicle.bicycle", "cycle.without_rider"),
    ("barrier", "movable_object.barrier", ""),
    ("motorcycle", "vehicle.motorcycle", "cycle.without_rider"),
    ("construction_vehicle", "vehicle.construction", "vehicle.parked"),
    ("trailer", "vehicle.trailer", "vehicle.parked"),
    ("traffic_cone", "movable_object.trafficcone", ""),
]


def verify():
    root = Path(nuscenes.__file__).resolve().parent / "eval"
    for path, digest in PIN.items():
        if hashlib.sha256((root / path).read_bytes()).hexdigest() != digest:
            raise ValueError("different evaluation source " + path)
    assert version("nuscenes-devkit") == "1.2.0"


def token(i):
    return f"{i + 1:032x}"


def box(i, k, score):
    name, _, attr = KINDS[k]
    return dict(
        sample_token=token(i),
        translation=[float(6 * (k % 4) - 9), float(7 * (k // 4) + 4), 1.0],
        size=[2.0, 4.0, 2.0],
        rotation=[1.0, 0.0, 0.0, 0.0],
        velocity=[0.0, 0.0],
        detection_name=name,
        detection_score=score,
        attribute_name=attr,
    )


class SyntheticRecords:
    """Only the records used by load_gt, add_center_dist and filter_eval_boxes."""

    def __init__(self, flags, reverse=False):
        self.version = "v1.0-trainval"
        self.attribute = [dict(name=a, token=a) for a in sorted({x[2] for x in KINDS if x[2]})]
        self.sample = []
        self.tables = {
            "sample": {},
            "sample_annotation": {},
            "scene": {},
            "sample_data": {},
            "ego_pose": {},
        }
        for i, positive in enumerate(flags):
            s = token(i)
            # Real list of split names only. There are no real labels in this test.
            self.tables["scene"][s] = {"name": create_splits_scenes()["val"][i]}
            self.tables["sample_data"][s] = {"ego_pose_token": s}
            self.tables["ego_pose"][s] = {"translation": [0.0, 0.0, 0.0]}
            sample = {"token": s, "scene_token": s, "anns": [], "data": {"LIDAR_TOP": s}}
            self.sample.append(sample)
            self.tables["sample"][s] = sample
            for k, (_, category, attr) in enumerate(KINDS):
                # The nine other classes have one perfect match each in sample A.
                if (k == 0 and not positive) or (k > 0 and i != 0):
                    continue
                pred = box(i, k, 0.9)
                ann = f"gt-{i}-{k}"
                sample["anns"].append(ann)
                self.tables["sample_annotation"][ann] = dict(
                    token=ann,
                    category_name=category,
                    attribute_tokens=[attr] if attr else [],
                    num_lidar_pts=12,
                    num_radar_pts=0,
                    **{key: pred[key] for key in ("translation", "rotation", "size")},
                )
        if reverse:
            self.sample.reverse()

    def get(self, table, key):
        return self.tables[table][key]

    def box_velocity(self, key):
        return np.zeros(3)


def inputs(scores):
    meta = {
        "use_camera": False,
        "use_lidar": True,
        "use_radar": False,
        "use_map": False,
        "use_external": False,
    }
    vals = {token(i): [box(i, 0, s)] for i, s in enumerate(scores)}
    vals[token(0)].extend(box(0, k, 0.9) for k in range(1, 10))
    return {"meta": meta, "results": vals}


def score(root, config, records, canonical, order):
    reordered = {
        "meta": canonical["meta"],
        "results": {token(i): canonical["results"][token(i)] for i in order},
    }
    raw = json.dumps(reordered, separators=(",", ":"))
    assert json.loads(raw) == canonical
    path = root / "active.json"
    path.write_text(raw)
    with redirect_stderr(io.StringIO()):
        obj = DetectionEval(
            records, config, str(path), "val", output_dir=str(root / "scores"), verbose=False
        )
        assert obj.pred_boxes.sample_tokens == [token(i) for i in order]
        assert len(obj.pred_boxes.all) == len(order) + 9
        assert len(obj.gt_boxes.all) == sum(len(s["anns"]) for s in records.sample)
        m, md = obj.evaluate()
    by_threshold = [float(m.get_label_ap("car", t)) for t in config.dist_ths]
    ap = by_threshold[0]
    assert all(math.isclose(x, ap, abs_tol=1e-10) for x in by_threshold)
    assert all(math.isclose(m.mean_dist_aps[k], 1.0) for k in config.class_names if k != "car")
    assert all(abs(v) < 1e-10 for v in m.tp_errors.values())
    assert math.isclose(m.mean_ap, (9 + ap) / 10, abs_tol=1e-10)
    assert math.isclose(m.nd_score, (1 + m.mean_ap) / 2, abs_tol=1e-10)
    return dict(
        order=[i + 1 for i in order],
        car_ap=ap,
        mAP=float(m.mean_ap),
        NDS=float(m.nd_score),
        car_ap_by_distance=by_threshold,
        precision_at_recall_11_20_50_99_100=[
            float(md[("car", 2.0)].precision[i]) for i in (11, 20, 50, 99, 100)
        ],
    )


def two(root, cfg):
    # A contains one correct car, B contains a false alarm. The two input
    # orders have the same sample-to-list mapping and the same per-list order.
    records = SyntheticRecords([True, False])
    master = inputs([0.8, 0.8])
    a, b = [score(root, cfg, records, master, o) for o in [(0, 1), (1, 0)]]
    # 90 bins from .11 through 1.00; threshold and re-normalize at .1.
    fp_first = sum(max(0.0, i / 200 - 0.1) for i in range(11, 101)) / (90 * 0.9)
    tp_first = (89 * 0.9 + 0.4) / (90 * 0.9)
    assert math.isclose(a["car_ap"], fp_first) and math.isclose(b["car_ap"], tp_first)
    assert score(root, cfg, SyntheticRecords([True, False], True), master, (0, 1)) == a
    assert score(root, cfg, SyntheticRecords([True, False], True), master, (1, 0)) == b
    controls = []
    for sa, sb, expect in [(0.8001, 0.8, tp_first), (0.8, 0.8001, fp_first)]:
        alt = inputs([sa, sb])
        c, d = [score(root, cfg, records, alt, o) for o in [(0, 1), (1, 0)]]
        assert math.isclose(c["car_ap"], expect) and c["car_ap"] == d["car_ap"]
        controls.append({"scores": [sa, sb], "AP_per_order": [c["car_ap"], d["car_ap"]]})
    return {
        "tied_score": 0.8,
        "A_then_B": a,
        "B_then_A": b,
        "manual_AP": [fp_first, tp_first],
        "change_only_ground_truth_order": "same outputs",
        "unequal_score_controls": controls,
    }


def sweep(root, cfg, tied):
    flags = [True, False, True, False, True, False]
    scores = [0.8] * 6 if tied else [0.86, 0.85, 0.84, 0.83, 0.82, 0.81]
    records = SyntheticRecords(flags)
    master = inputs(scores)
    hist = Counter()
    grouped = {}
    lo = hi = None
    for order in permutations(range(6)):
        item = score(root, cfg, records, master, order)
        ap = item["car_ap"]
        hist[round(ap, 12)] += 1
        ranking = order[::-1] if tied else tuple(range(6))
        form = "".join("T" if flags[i] else "F" for i in ranking)
        assert math.isclose(grouped.setdefault(form, ap), ap, abs_tol=1e-10)
        if lo is None or ap < lo["car_ap"]:
            lo = item
        if hi is None or ap > hi["car_ap"]:
            hi = item
    assert sum(hist.values()) == 720
    assert len(grouped) == (20 if tied else 1)
    assert len(hist) > 1 if tied else len(hist) == 1
    return dict(
        scores=scores,
        permutations=720,
        distinct_ap_at_12_places=len(hist),
        counts=[[k, v] for k, v in sorted(hist.items())],
        ap_by_hit_order=grouped,
        minimum=lo,
        maximum=hi,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--work", type=Path, required=True, help="a new directory for the synthetic input"
    )
    args = parser.parse_args()
    verify()
    args.work.mkdir(parents=True, exist_ok=False)
    cfg = config_factory("detection_cvpr_2019")
    assert cfg.dist_ths == [0.5, 1.0, 2.0, 4.0] and cfg.min_recall == cfg.min_precision == 0.1
    result = {
        "scope": "Synthetic annotations and detections. No sensor data, real predictions or leaderboard submission.",
        "source_revision": REV,
        "sha256": PIN,
        "python": platform.python_version(),
        "packages": {k: version(k) for k in ("nuscenes-devkit", "numpy", "pyquaternion")},
        "two_samples": two(args.work, cfg),
        "six_equal": sweep(args.work, cfg, True),
        "six_distinct": sweep(args.work, cfg, False),
    }
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main()
