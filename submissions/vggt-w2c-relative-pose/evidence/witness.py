#!/usr/bin/env python3
"""AST witness for the VGGT Co3D relative-pose evaluator.

The script fetches two public, fixed revisions, extracts only the target
function AST, and executes those original function bodies with a tiny
standard-library SE(3) test double. No third-party package is imported.
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import urllib.request
import pathlib
import sys

PARENT_URL = (
    "https://raw.githubusercontent.com/facebookresearch/vggt/"
    "a4deda5d2b2ca04a6e13c803f88740fcb8597262/evaluation/test_co3d.py"
)
FIX_URL = (
    "https://raw.githubusercontent.com/facebookresearch/vggt/"
    "4b8be14b574b58c91ecd699122daf3d8004901d4/evaluation/test_co3d.py"
)
PARENT_SHA256 = "0a206ed0ed86b46de7d35cafd40511d3758dafcff3cf8e3668ca411b8d493027"
FIX_SHA256 = "911c10b62f7abb533e453d344c2fbf95326b44e9b9838cff666294f0e26d9c49"


def fetch(url: str, expected_sha256: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "paper-broadside-witness/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        data = response.read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != expected_sha256:
        raise AssertionError(f"unexpected source hash for {url}: {digest}")
    return data


class Index(list):
    pass


class Tensor:
    """Small batch tensor double supporting only operations used by the target."""

    def __init__(self, values):
        self.values = values

    def __getitem__(self, key):
        if isinstance(key, Index):
            return Tensor([self.values[i] for i in key])
        if isinstance(key, tuple):
            if len(key) != 3 or key[0] != slice(None):
                raise TypeError(f"unsupported index {key!r}")
            row_selector, col_selector = key[1], key[2]
            selected = []
            for matrix in self.values:
                rows = matrix[row_selector]
                if isinstance(col_selector, slice):
                    selected.append([row[col_selector] for row in rows])
                elif isinstance(col_selector, int):
                    selected.append([row[col_selector] for row in rows])
                else:
                    raise TypeError(f"unsupported index {key!r}")
            return Tensor(selected)
        return self.values[key]

    def bmm(self, other):
        return Tensor([matmul(a, b) for a, b in zip(self.values, other.values)])


def matmul(a, b):
    return [
        [sum(a[i][k] * b[k][j] for k in range(len(b))) for j in range(len(b[0]))]
        for i in range(len(a))
    ]


def transpose3(r):
    return [[r[j][i] for j in range(3)] for i in range(3)]


def closed_form_inverse_se3(batch):
    out = []
    for pose in batch.values:
        r = [row[:3] for row in pose[:3]]
        t = [pose[i][3] for i in range(3)]
        rt = transpose3(r)
        inv_t = [-sum(rt[i][k] * t[k] for k in range(3)) for i in range(3)]
        out.append([rt[0] + [inv_t[0]], rt[1] + [inv_t[1]], rt[2] + [inv_t[2]], [0, 0, 0, 1]])
    return Tensor(out)


def build_pair_index(num_frames):
    if num_frames != 2:
        raise AssertionError("witness intentionally uses the smallest two-frame pair")
    return Index([0]), Index([1])


def rotation_angle(rot_gt, rot_pred):
    result = []
    for rg, rp in zip(rot_gt.values, rot_pred.values):
        relative = matmul(rg, transpose3(rp))
        trace = sum(relative[i][i] for i in range(3))
        cosine = max(-1.0, min(1.0, (trace - 1.0) / 2.0))
        result.append(math.degrees(math.acos(cosine)))
    return result


def translation_angle(t_gt, t_pred):
    result = []
    for a, b in zip(t_gt.values, t_pred.values):
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        cosine = sum(x * y for x, y in zip(a, b)) / (norm_a * norm_b)
        cosine = max(-1.0, min(1.0, cosine))
        angle = math.degrees(math.acos(cosine))
        result.append(min(angle, 180.0 - angle))
    return result


def load_target(source: bytes):
    tree = ast.parse(source.decode("utf-8"))
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "se3_to_relative_pose_error")
    module = ast.Module(body=[node], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {
        "build_pair_index": build_pair_index,
        "closed_form_inverse_se3": closed_form_inverse_se3,
        "rotation_angle": rotation_angle,
        "translation_angle": translation_angle,
    }
    exec(compile(module, "<upstream-se3_to_relative_pose_error>", "exec"), namespace)
    return namespace["se3_to_relative_pose_error"]


def identity():
    return [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]


def z_rotation_90_with_x_translation():
    return [[0, -1, 0, 1], [1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]


def run_case(fn, predicted, ground_truth):
    return fn(Tensor(predicted), Tensor(ground_truth), 2)


def main():
    output_path = pathlib.Path(sys.argv[sys.argv.index("--output") + 1]) if "--output" in sys.argv else pathlib.Path(__file__).with_name("witness-output.txt")
    parent = fetch(PARENT_URL, PARENT_SHA256)
    fixed = fetch(FIX_URL, FIX_SHA256)
    parent_fn = load_target(parent)
    fixed_fn = load_target(fixed)

    same = [identity(), z_rotation_90_with_x_translation()]
    normal_parent = run_case(parent_fn, same, same)
    normal_fixed = run_case(fixed_fn, same, same)

    gt = [identity(), z_rotation_90_with_x_translation()]
    pred = [identity(), [[1, 0, 0, 1], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]]
    counter_parent = run_case(parent_fn, pred, gt)
    counter_fixed = run_case(fixed_fn, pred, gt)

    if normal_parent != ([0.0], [0.0]) or normal_fixed != ([0.0], [0.0]):
        raise AssertionError(f"normal control failed: {normal_parent!r} {normal_fixed!r}")
    if counter_parent != ([90.0], [0.0]) or counter_fixed != ([90.0], [90.0]):
        raise AssertionError(f"counterexample failed: {counter_parent!r} {counter_fixed!r}")

    result = {
        "stdlib_only": True,
        "ast_executed": True,
        "parent_source_sha256": hashlib.sha256(parent).hexdigest(),
        "fixed_source_sha256": hashlib.sha256(fixed).hexdigest(),
        "normal_control": {"original": normal_parent, "fixed": normal_fixed},
        "minimal_counterexample": {
            "ground_truth_pose_1": "Rz(90 deg), t=(1,0,0)",
            "prediction_pose_1": "Rz(0 deg), t=(1,0,0)",
            "original": counter_parent,
            "fixed": counter_fixed,
        },
        "interpretation": "Original inverse(T_i)@T_j hides the translation-direction error in this w2c pair; fixed T_i@inverse(T_j) reports 90 degrees.",
    }
    if result["normal_control"]["original"] != ([0.0], [0.0]) or result["normal_control"]["fixed"] != ([0.0], [0.0]):
        raise AssertionError("normal control mismatch")
    if result["minimal_counterexample"]["original"] != ([90.0], [0.0]) or result["minimal_counterexample"]["fixed"] != ([90.0], [90.0]):
        raise AssertionError("relative pose counterexample mismatch")
    payload = json.dumps(result, sort_keys=True, indent=2) + "\n"
    output_path.write_text(payload, encoding="utf-8")
    print(payload, end="")


if __name__ == "__main__":
    main()
