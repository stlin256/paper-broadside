#!/usr/bin/env python3
"""Pure-stdlib witness for Panoptic-DeepLab's merged multi-scale offset path.

It fetches the exact merged-PR source, verifies SHA-256, extracts the upstream
function with AST, and executes it against tiny local stubs. A reference result
uses the per-axis align_corners=True coordinate ratios required by group_pixels.
"""
from __future__ import annotations

import ast
import hashlib
import json
import urllib.request
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = {
    "url": "https://raw.githubusercontent.com/bowenc0221/panoptic-deeplab/d79a357a4861aec68f24abc4ec4c4c72d7321c5c/segmentation/utils/test_utils.py",
    "sha256": "b9ff106bf3b3c10447030fd915df07271cbbf3d37f86d837cecf2dbe0340cfce",
}


@dataclass
class TinyTensor:
    values: list[float]
    shape: tuple[int, ...]

    def __imul__(self, scalar: float):
        self.values = [v * scalar for v in self.values]
        return self


class FunctionalStub:
    @staticmethod
    def interpolate(tensor: TinyTensor, size, mode, align_corners):
        # Spatial interpolation is irrelevant to the unit witness. Preserve
        # channel values and expose the requested output shape.
        return TinyTensor(list(tensor.values), (tensor.shape[0], tensor.shape[1], size[0], size[1]))


def fetch_checked() -> str:
    request = urllib.request.Request(SOURCE["url"], headers={"User-Agent": "paper-broadside-witness"})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = response.read()
    digest = hashlib.sha256(payload).hexdigest()
    if digest != SOURCE["sha256"]:
        raise RuntimeError(f"SHA-256 mismatch: {digest} != {SOURCE['sha256']}")
    return payload.decode("utf-8")


def extract_upstream(source: str):
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "upsample_predictions":
            ast.fix_missing_locations(node)
            module = ast.Module(body=[node], type_ignores=[])
            namespace = {"OrderedDict": OrderedDict, "F": FunctionalStub}
            exec(compile(module, "<upstream.upsample_predictions>", "exec"), namespace)
            return namespace["upsample_predictions"]
    raise LookupError("upsample_predictions not found")


def run_upstream(fn, source_shape, target_shape, scale):
    pred = OrderedDict(
        semantic=TinyTensor([7.0], (1, 1, source_shape[0], source_shape[1])),
        offset=TinyTensor([1.0, 1.0], (1, 2, source_shape[0], source_shape[1])),
    )
    out = fn(pred, target_shape, scale)
    return {key: value.values for key, value in out.items()}


def run_reference(source_shape, target_shape):
    # F.interpolate(..., align_corners=True) maps source index intervals to
    # target index intervals. Offset channels are (offset_y, offset_x).
    fy = (target_shape[0] - 1) / (source_shape[0] - 1)
    fx = (target_shape[1] - 1) / (source_shape[1] - 1)
    return {"semantic": [7.0], "offset": [fy, fx], "factors": [fy, fx]}


def main():
    source = fetch_checked()
    upstream = extract_upstream(source)
    normal = {
        "upstream": run_upstream(upstream, (3, 5), (5, 9), 0.5),
        "reference": run_reference((3, 5), (5, 9)),
    }
    # This is reachable from the merged helper's padding formula: raw image
    # 33x65, scale=.5 -> cropped prediction 16x32 -> target pad 65x97.
    trigger = {
        "upstream": run_upstream(upstream, (16, 32), (65, 97), 0.5),
        "reference": run_reference((16, 32), (65, 97)),
    }
    # Scale=1 separates padding from scale multiplication: 33x65 is still
    # mapped to 65x97, so the helper multiplier is 1 while endpoint factors
    # are 2 on y and 1.5 on x.
    scale_one = {
        "source_shape": [33, 65],
        "target_shape": [65, 97],
        "scale": 1.0,
        "upstream": run_upstream(upstream, (33, 65), (65, 97), 1.0),
        "reference": run_reference((33, 65), (65, 97)),
    }
    result = {
        "source": SOURCE,
        "normal_stride_2": normal,
        "trigger_padded_rectangular": trigger,
        "scale_one_padding_control": scale_one,
        "expected": {
            "normal_offset": [2.0, 2.0],
            "trigger_per_axis_factors": [64 / 15, 96 / 31],
            "trigger_upstream_offset": [2.0, 2.0],
        },
        "interpretation": "The merged helper multiplies both offset_y and offset_x by 1/scale. With align_corners=True and different target/source aspect ratios, group_pixels consumes coordinates whose y and x units require different factors. The upstream result therefore disagrees with the coordinate-consistent reference on both channels in the trigger case.",
    }
    assert scale_one["upstream"]["offset"] == [1.0, 1.0]
    assert scale_one["reference"]["offset"] == [2.0, 1.5]
    (ROOT / "witness-output.txt").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
