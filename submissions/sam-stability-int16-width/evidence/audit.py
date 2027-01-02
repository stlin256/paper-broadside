"""Original SAM stability-score audit; no weights, neural model, or image dataset.
Fetch immutable public sources, verify Git blob SHA, and execute only reviewed
geometry/counting functions. Emit aggregates for synthetic tensors, not images.
"""

import argparse, ast, copy, hashlib, json, math, platform
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, ItemsView, List, Tuple
from urllib.request import urlopen
import numpy as np
import torch
import torch.nn.functional as F

REV = "dca509fe793f601edb92606367a655c15ac00fdf"
FIRST = "571794162e0887c15d12b809505b902c7bf8b4db"
PATCH = "eff3c1d1f1ac4ef073713db20057c0896d63696d"
PINS = {
    "amg": (
        "facebookresearch/segment-anything",
        REV,
        "segment_anything/utils/amg.py",
        "be064071ef399fea96c673ad173689656c23534a",
    ),
    "auto": (
        "facebookresearch/segment-anything",
        REV,
        "segment_anything/automatic_mask_generator.py",
        "d5a8c969207f119feff7087f94e044403acdff00",
    ),
    "sam": (
        "facebookresearch/segment-anything",
        REV,
        "segment_anything/modeling/sam.py",
        "8074cff6b40addc6b66f7ab4962218eef20da13c",
    ),
    "transforms": (
        "facebookresearch/segment-anything",
        REV,
        "segment_anything/utils/transforms.py",
        "c08ba1e3db751f3a5483a003be38c69c2cf2df85",
    ),
    "predictor": (
        "facebookresearch/segment-anything",
        REV,
        "segment_anything/predictor.py",
        "8a6e6d816955b4c6097e1de6ce6e4ed3bafe327c",
    ),
    "upstream_patch": (
        "Afloat16/segment-anything",
        PATCH,
        "segment_anything/utils/amg.py",
        "50ec56a62c8b6537b48db385c7b9b02c3c0db48d",
    ),
}
SOURCES = {}


def fetch(key):
    repo, rev, path, expected = PINS[key]
    url = f"https://raw.githubusercontent.com/{repo}/{rev}/{path}"
    with urlopen(url, timeout=90) as response:
        raw = response.read()
    blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    if blob != expected:
        raise ValueError("Unreviewed source blob: " + key)
    SOURCES[key] = {
        "url": url,
        "commit": rev,
        "git_blob_sha1": blob,
        "sha256": hashlib.sha256(raw).hexdigest(),
    }
    return ast.parse(raw)


def function(tree, name, cls=None):
    body = (
        tree.body
        if cls is None
        else next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls).body
    )
    return copy.deepcopy(
        next(n for n in body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == name)
    )


def reviewed_exec(nodes, namespace, label):
    for node in nodes:
        for sub in ast.walk(node):
            if isinstance(sub, (ast.Import, ast.ImportFrom)):
                raise ValueError("Unexpected import in reviewed subset")
            if (
                isinstance(sub, ast.Call)
                and isinstance(sub.func, ast.Name)
                and sub.func.id in ["open", "eval", "exec", "compile", "__import__"]
            ):
                raise ValueError("Unexpected execution or I/O in reviewed subset")
    exec(compile(ast.Module(body=nodes, type_ignores=[]), label, "exec"), namespace)


def finite(x):
    x = float(x)
    return x if math.isfinite(x) else str(x)


def exact_counts(logits):
    high = logits > 1.0
    low = logits > -1.0
    inter = int(high.sum(dtype=torch.int64))
    union = int(low.sum(dtype=torch.int64))
    return inter, union, inter / union


class CoordinateIdentity:
    def apply_coords(self, coords, im_size):
        return coords


class CandidateSource:
    """Supplies synthetic final logits at the actual predictor return boundary."""

    def __init__(self, field):
        self.field = field
        self.device = torch.device("cpu")
        self.transform = CoordinateIdentity()
        self.model = SimpleNamespace(mask_threshold=0.0)

    def predict_torch(self, points, labels, *, multimask_output, return_logits):
        assert multimask_output and return_logits
        n = points.shape[0]
        masks = self.field[None, None].expand(n, 3, *self.field.shape).clone()
        scores = torch.tensor([0.99, 0.98, 0.97]).expand(n, 3).clone()
        return masks, scores, None


def batch_run(namespace, field, score):
    namespace["calculate_stability_score"] = score
    obj = SimpleNamespace(
        predictor=CandidateSource(field),
        pred_iou_thresh=0.88,
        stability_score_thresh=0.95,
        stability_score_offset=1.0,
    )
    h, w = field.shape
    data = namespace["_process_batch"](
        obj, np.array([[w / 2, h / 2]], dtype=np.float32), (h, w), [0, 0, w, h], (h, w)
    )
    return {
        "supplied_candidates": 3,
        "retained_after_native_batch": len(data["rles"]),
        "reported_stability": [finite(x) for x in data["stability_score"]],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    trees = {k: fetch(k) for k in PINS}
    ns = {
        "torch": torch,
        "np": np,
        "F": F,
        "Any": Any,
        "Dict": Dict,
        "List": List,
        "Tuple": Tuple,
        "ItemsView": ItemsView,
        "deepcopy": copy.deepcopy,
    }
    helpers = [
        "MaskData",
        "calculate_stability_score",
        "batched_mask_to_box",
        "uncrop_boxes_xyxy",
        "uncrop_masks",
        "mask_to_rle_pytorch",
        "is_box_near_crop_edge",
    ]
    nodes = [function(trees["amg"], n) for n in helpers]
    nodes.append(function(trees["auto"], "_process_batch", "SamAutomaticMaskGenerator"))
    nodes.append(function(trees["sam"], "postprocess_masks", "Sam"))
    resize = function(trees["transforms"], "get_preprocess_shape", "ResizeLongestSide")
    resize.decorator_list = []  # Strip staticmethod binding, retain the reviewed body.
    nodes.append(resize)
    reviewed_exec(nodes, ns, "reviewed-official-sam")
    old = ns["calculate_stability_score"]
    fix_ns = {"torch": torch}
    reviewed_exec(
        [function(trees["upstream_patch"], "calculate_stability_score")],
        fix_ns,
        "reviewed-open-pr868",
    )
    fixed = fix_ns["calculate_stability_score"]
    # Historical check is read-only: execute nothing unless the function AST is equal.
    first_url = f"https://raw.githubusercontent.com/facebookresearch/segment-anything/{FIRST}/segment_anything/utils/amg.py"
    with urlopen(first_url, timeout=90) as response:
        first_raw = response.read()
    first_node = function(ast.parse(first_raw), "calculate_stability_score")
    current_node = function(trees["amg"], "calculate_stability_score")
    same_initial = ast.dump(first_node, include_attributes=False) == ast.dump(
        current_node, include_attributes=False
    )
    assert same_initial
    history = {
        "first_commit": FIRST,
        "url": first_url,
        "sha256": hashlib.sha256(first_raw).hexdigest(),
        "same_function_ast_as_current": same_initial,
    }
    results = []
    specifications = [
        ("normal", 1024, 921),
        ("largest_safe_row", 32767, 31784),
        ("negative", 32768, 31785),
        ("above_one", 40000, 36000),
        ("zero_wrapped_union", 65536, 65536),
    ]
    batch_names = {"normal", "negative", "above_one"}
    for name, width, n_high in specifications:
        field = torch.zeros((40, width), dtype=torch.float32)
        field[:, :n_high] = 2.0
        for orientation, f in [("wide", field), ("transposed", field.T)]:
            inter, union, reference = exact_counts(f)
            score = float(old(f[None], 0.0, 1.0)[0])
            patched = float(fixed(f[None], 0.0, 1.0)[0])
            assert abs(patched - reference) < 1e-6
            same_shape_view = f.T.contiguous().T
            contiguous_score = float(old(f.contiguous()[None], 0.0, 1.0)[0])
            same_shape_view_score = float(old(same_shape_view[None], 0.0, 1.0)[0])
            assert (math.isnan(score) and math.isnan(contiguous_score)) or abs(
                contiguous_score - score
            ) < 1e-6
            assert (math.isnan(score) and math.isnan(same_shape_view_score)) or abs(
                same_shape_view_score - score
            ) < 1e-6
            info = {
                "case": name,
                "orientation": orientation,
                "shape": list(f.shape),
                "intersection": inter,
                "union": union,
                "reference_iou": reference,
                "official_stability": finite(score),
                "same_shape_contiguous_stability": finite(contiguous_score),
                "same_shape_noncontiguous_stability": finite(same_shape_view_score),
                "patched_stability": finite(patched),
                "reference_keep_095": reference >= 0.95,
                "official_keep_095": score >= 0.95,
                "patched_keep_095": patched >= 0.95,
                "resized_input_shape": list(ns["get_preprocess_shape"](*f.shape, 1024)),
            }
            assert min(info["resized_input_shape"]) >= 1
            if name in batch_names:
                info["official_batch"] = batch_run(ns, f, old)
                info["patched_batch"] = batch_run(ns, f, fixed)
                assert info["patched_batch"]["retained_after_native_batch"] == (
                    3 if reference >= 0.95 else 0
                )
            results.append(info)
    # Strong reverse check: obtain final logits by the actual upstream interpolation.
    low = torch.zeros((1, 1, 256, 256), dtype=torch.float32)
    low[:, :, :, :230] = 2.0
    post_obj = SimpleNamespace(image_encoder=SimpleNamespace(img_size=1024))
    native = []
    for orientation, original_size, coarse in [
        ("wide", (40, 40000), low),
        ("transposed", (40000, 40), low.transpose(-1, -2)),
    ]:
        input_size = ns["get_preprocess_shape"](*original_size, 1024)
        f = ns["postprocess_masks"](post_obj, coarse, input_size, original_size)[0, 0]
        inter, union, reference = exact_counts(f)
        original = float(old(f[None], 0.0, 1.0)[0])
        patched = float(fixed(f[None], 0.0, 1.0)[0])
        assert reference < 0.95 and abs(patched - reference) < 1e-6
        native.append(
            {
                "orientation": orientation,
                "low_res_shape": list(coarse.shape),
                "input_size": list(input_size),
                "original_size": list(original_size),
                "intersection": inter,
                "union": union,
                "reference_iou": reference,
                "official_stability": finite(original),
                "patched_stability": finite(patched),
                "official_batch": batch_run(ns, f, old),
                "patched_batch": batch_run(ns, f, fixed),
            }
        )
    assert native[0]["official_batch"]["retained_after_native_batch"] == 3
    assert native[1]["official_batch"]["retained_after_native_batch"] == 0
    assert all(x["patched_batch"]["retained_after_native_batch"] == 0 for x in native)
    records = {(r["case"], r["orientation"]): r for r in results}
    assert records["negative", "wide"]["official_keep_095"] is False
    assert records["negative", "wide"]["reference_keep_095"] is True
    assert records["above_one", "wide"]["official_keep_095"] is True
    assert records["above_one", "wide"]["reference_keep_095"] is False
    for key in ["normal", "largest_safe_row"]:
        assert (
            abs(records[key, "wide"]["official_stability"] - records[key, "wide"]["reference_iou"])
            < 1e-6
        )
    # Same shape, same pixel-value multiset and identical positive counts.
    column_band = torch.zeros((40, 40000), dtype=torch.float32)
    column_band[:, :36000] = 2.0
    row_band = torch.zeros_like(column_band)
    row_band[:36, :] = 2.0
    permutation = []
    for label, f in [("column_band", column_band), ("row_band", row_band)]:
        i, u, r = exact_counts(f)
        o = float(old(f[None], 0.0, 1.0)[0])
        q = float(fixed(f[None], 0.0, 1.0)[0])
        permutation.append(
            {
                "arrangement": label,
                "shape": list(f.shape),
                "intersection": i,
                "union": u,
                "reference_iou": r,
                "official_stability": o,
                "patched_stability": q,
                "official_batch": batch_run(ns, f, old),
                "patched_batch": batch_run(ns, f, fixed),
            }
        )
    assert permutation[0]["intersection"] == permutation[1]["intersection"] == 1440000
    assert permutation[0]["union"] == permutation[1]["union"] == 1600000
    assert permutation[0]["official_batch"]["retained_after_native_batch"] == 3
    assert permutation[1]["official_batch"]["retained_after_native_batch"] == 0
    assert all(x["patched_batch"]["retained_after_native_batch"] == 0 for x in permutation)
    # Exclude the paper's separate >=95%-of-image foreground-area filter.
    negative_field = torch.full((40, 40000), -2.0, dtype=torch.float32)
    negative_field[:, :32768] = 0.0
    negative_field[:, :31785] = 2.0
    area_negative = []
    for orientation, f in [("wide", negative_field), ("transposed", negative_field.T)]:
        i, u, r = exact_counts(f)
        o = float(old(f[None], 0.0, 1.0)[0])
        q = float(fixed(f[None], 0.0, 1.0)[0])
        fraction = int((f > 0).sum()) / f.numel()
        assert r >= 0.95 and fraction < 0.95 and abs(q - r) < 1e-6
        area_negative.append(
            {
                "orientation": orientation,
                "shape": list(f.shape),
                "intersection": i,
                "union": u,
                "reference_iou": r,
                "binary_mask_image_fraction": fraction,
                "official_stability": o,
                "patched_stability": q,
                "official_batch": batch_run(ns, f, old),
                "patched_batch": batch_run(ns, f, fixed),
            }
        )
    assert area_negative[0]["official_batch"]["retained_after_native_batch"] == 0
    assert area_negative[1]["official_batch"]["retained_after_native_batch"] == 3
    assert all(v["patched_batch"]["retained_after_native_batch"] == 3 for v in area_negative)
    # A second controlled 256x256 decoder field gives the same false rejection
    # after native interpolation, while its foreground occupies <95% of the image.
    low_negative = torch.full((1, 1, 256, 256), -2.0, dtype=torch.float32)
    low_negative[:, :, :, :210] = 0.0
    low_negative[:, :, :, :203] = 2.0
    native_negative = []
    for orientation, original_size, coarse in [
        ("wide", (40, 40000), low_negative),
        ("transposed", (40000, 40), low_negative.transpose(-1, -2)),
    ]:
        input_size = ns["get_preprocess_shape"](*original_size, 1024)
        f = ns["postprocess_masks"](post_obj, coarse, input_size, original_size)[0, 0]
        i, u, r = exact_counts(f)
        o = float(old(f[None], 0.0, 1.0)[0])
        q = float(fixed(f[None], 0.0, 1.0)[0])
        fraction = int((f > 0).sum()) / f.numel()
        assert r >= 0.95 and fraction < 0.95 and abs(q - r) < 1e-6
        native_negative.append(
            {
                "orientation": orientation,
                "original_size": list(original_size),
                "input_size": list(input_size),
                "intersection": i,
                "union": u,
                "reference_iou": r,
                "binary_mask_image_fraction": fraction,
                "official_stability": o,
                "patched_stability": q,
                "official_batch": batch_run(ns, f, old),
                "patched_batch": batch_run(ns, f, fixed),
            }
        )
    assert native_negative[0]["official_batch"]["retained_after_native_batch"] == 0
    assert native_negative[1]["official_batch"]["retained_after_native_batch"] == 3
    assert all(v["patched_batch"]["retained_after_native_batch"] == 3 for v in native_negative)
    # The 40-pixel case shrinks to a single row. Repeat the *scoring*
    # check at >40 megapixels with 26 rows before padding, one mask at a time.
    panorama = []
    for tag, shape, coarse in [
        ("wide", (1024, 40000), low_negative),
        ("transposed", (40000, 1024), low_negative.transpose(-1, -2)),
    ]:
        inp = ns["get_preprocess_shape"](*shape, 1024)
        assert min(inp) > 1
        field = ns["postprocess_masks"](post_obj, coarse, inp, shape)[0, 0]
        inter, union, iou = exact_counts(field)
        frac = int((field > 0).sum()) / field.numel()
        actual = float(old(field[None], 0.0, 1.0)[0])
        corrected = float(fixed(field[None], 0.0, 1.0)[0])
        assert frac < 0.95 and iou >= 0.95 and abs(corrected - iou) < 1e-6
        assert actual < 0 if tag == "wide" else abs(actual - iou) < 1e-6
        panorama.append(
            dict(
                orientation=tag,
                shape=list(shape),
                input_size=list(inp),
                intersection=inter,
                union=union,
                reference_iou=iou,
                official_stability=actual,
                patched_stability=corrected,
                binary_mask_image_fraction=frac,
            )
        )
    assert all(panorama[0][k] == panorama[1][k] for k in ("intersection", "union"))
    out = {
        "panorama_score_only": panorama,
        "environment": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "numpy": np.__version__,
            "device": "cpu",
        },
        "sources": SOURCES,
        "historical_check": history,
        "scope": "Synthetic logit tensors only. No pretrained weights, model inference, image dataset or paper-table rescore.",
        "independent_reference": "Count thresholded intersection and union in int64, then divide; all tested unions are positive.",
        "prior_public_report": {
            "url": "https://github.com/facebookresearch/segment-anything/pull/868",
            "author": "Afloat16",
            "created": "2026-10-13",
            "state_at_check": "open, unmerged",
            "checked": "2026-12-30",
        },
        "raw_logit_cases": results,
        "native_resize_then_batch_cases": native,
        "same_shape_pixel_permutation": permutation,
        "area_controlled_negative_cases": area_negative,
        "native_negative_cases": native_negative,
        "checks_passed": True,
    }
    if args.output:
        args.output.write_text(
            json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        )
    print(
        json.dumps(
            {
                "checks_passed": True,
                "raw_logit_cases": len(results),
                "native_resize_cases": len(native),
                "negative_score": records["negative", "wide"]["official_stability"],
                "score_above_one": records["above_one", "wide"]["official_stability"],
                "native_wide_retained": native[0]["official_batch"]["retained_after_native_batch"],
                "native_transposed_retained": native[1]["official_batch"][
                    "retained_after_native_batch"
                ],
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main()
