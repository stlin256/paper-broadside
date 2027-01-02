#!/usr/bin/env python3
"""Pure-stdlib witness for the released Deformable DETR offset-normalization bug.

The script fetches both fixed commits, verifies SHA-256, extracts the real
MSDeformAttn.forward function with AST, and executes it against tiny Python
stubs.  No third-party package and no upstream source file are stored.
"""
from __future__ import annotations

import ast
import hashlib
import json
import types
import urllib.request
import warnings

warnings.filterwarnings("ignore", category=SyntaxWarning)

OLD_SHA = "dc33c7de943647fb306baed46105293dbefb589b"
FIXED_SHA = "11169a60c33333af00a4849f1808023eba96a931"
PATH = "models/ops/modules/ms_deform_attn.py"
RAW_ROOT = "https://raw.githubusercontent.com/fundamentalvision/Deformable-DETR/"
EXPECTED_SOURCE_SHA256 = {
    OLD_SHA: "75fb380cb21c501fd42dec5ee988ae827ad4134590063873b2de49955478ac95",
    FIXED_SHA: "1a093690d4fd1cb50aadba936f3450b54f7919dbed7dc68410a1ee622a40e408",
}


class Column:
    def __init__(self, values):
        self.values = list(values)

    def __mul__(self, other):
        return Product([a * b for a, b in zip(self.values, other.values)])


class Product:
    def __init__(self, values):
        self.values = values

    def sum(self):
        return sum(self.values)


class SpatialShapes:
    """Enough indexing behavior to preserve the upstream expression exactly."""

    def __init__(self, rows):
        self.rows = [tuple(row) for row in rows]  # (H, W), as documented upstream

    def __getitem__(self, key):
        if key == (slice(None), 0) or key == (Ellipsis, 0):
            return Column([row[0] for row in self.rows])
        if key == (slice(None), 1) or key == (Ellipsis, 1):
            return Column([row[1] for row in self.rows])
        # The old and fixed expressions both broadcast this index tuple.
        if isinstance(key, tuple) and key.count(None) >= 4:
            return Normalizer(self.rows)
        raise AssertionError(f"unexpected input_spatial_shapes index: {key!r}")


class Normalizer:
    def __init__(self, rows):
        self.rows = [tuple(row) for row in rows]

    def __getitem__(self, _key):
        return self


class Point:
    def __init__(self, x, y):
        self.values = (float(x), float(y))

    def __add__(self, other):
        return Point(self.values[0] + other.values[0], self.values[1] + other.values[1])

    def __mul__(self, other):
        x, y = other.values if isinstance(other, Point) else (other, other)
        return Point(self.values[0] * x, self.values[1] * y)

    def as_list(self):
        return list(self.values)


class ReferencePoints:
    def __init__(self, dim):
        self.shape = (1, 1, 2, dim)

    def __getitem__(self, key):
        if self.shape[-1] == 4 and key[-1] == slice(2, None):
            return Point(0.4, 0.2)
        return Point(0.5, 0.5)


class OffsetTensor:
    def view(self, *_shape):
        return self

    def __truediv__(self, normalizer):
        if isinstance(normalizer, int):
            return Point(0.2 / normalizer, 0.2 / normalizer)
        # One non-square level is sufficient to distinguish (H,W) from (W,H).
        h, w = normalizer.rows[0]
        return Point(0.2 / h, 0.2 / w)


class GenericTensor:
    def view(self, *_shape):
        return self

    def masked_fill(self, *_args):
        return self


class LinearStub:
    def __init__(self, result):
        self.result = result

    def __call__(self, _x):
        return self.result


class TorchStub:
    @staticmethod
    def stack(items, _dim):
        # fixed code stacks width then height, preserving the actual tensor order
        return Normalizer(list(zip(items[0].values, items[1].values)))


class FunctionalStub:
    @staticmethod
    def softmax(value, _dim):
        return value


class OpCapture:
    def __init__(self):
        self.locations = None

    def apply(self, _value, _spatial, _starts, locations, _weights, _step):
        self.locations = locations
        return GenericTensor()


def fetch_and_extract(sha):
    url = RAW_ROOT + sha + "/" + PATH
    source = urllib.request.urlopen(url, timeout=30).read()
    actual = hashlib.sha256(source).hexdigest()
    expected = EXPECTED_SOURCE_SHA256[sha]
    if actual != expected:
        raise AssertionError(f"source hash mismatch for {sha}: {actual} != {expected}")
    tree = ast.parse(source.decode("utf-8"), filename=PATH)
    class_node = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "MSDeformAttn")
    fn_node = next(node for node in class_node.body if isinstance(node, ast.FunctionDef) and node.name == "forward")
    module = ast.Module(body=[fn_node], type_ignores=[])
    namespace = {
        "F": FunctionalStub,
        "torch": TorchStub,
        "MSDeformAttnFunction": types.SimpleNamespace(apply=lambda *args: None),
    }
    exec(compile(ast.fix_missing_locations(module), PATH, "exec"), namespace)
    return namespace["forward"], source.decode("utf-8").splitlines(), actual


def run_forward(sha):
    forward, lines, raw_sha256 = fetch_and_extract(sha)
    capture = OpCapture()
    self = types.SimpleNamespace(
        n_heads=1,
        d_model=1,
        n_levels=2,
        n_points=1,
        im2col_step=64,
        value_proj=LinearStub(GenericTensor()),
        sampling_offsets=LinearStub(OffsetTensor()),
        attention_weights=LinearStub(GenericTensor()),
        output_proj=LinearStub(GenericTensor()),
    )
    # Replace the function global with a capture that records the locations.
    forward.__globals__["MSDeformAttnFunction"] = types.SimpleNamespace(apply=capture.apply)
    query = types.SimpleNamespace(shape=(1, 1, 1))
    flattened = GenericTensor()
    flattened.shape = (1, 8, 1)  # 2*3 + 1*2
    spatial = SpatialShapes([(2, 3), (1, 2)])
    starts = GenericTensor()
    locations = {}
    for dim in (2, 4):
        capture.locations = None
        forward(self, query, ReferencePoints(dim), flattened, spatial, starts, None)
        assert capture.locations is not None
        locations[dim] = capture.locations.as_list()
    return {
        "source_sha256": raw_sha256,
        "sampling_locations_xy": locations[2],
        "box_sampling_locations_xy": locations[4],
        "source_lines": {"branch_start": [i for i, line in enumerate(lines, 1) if "reference_points.shape[-1] == 2" in line][0],
                         "normalization": [i for i, line in enumerate(lines, 1) if "sampling_offsets /" in line][0]},
    }


def main():
    old = run_forward(OLD_SHA)
    fixed = run_forward(FIXED_SHA)
    expected_old = [0.5 + 0.2 / 2.0, 0.5 + 0.2 / 3.0]
    expected_fixed = [0.5 + 0.2 / 3.0, 0.5 + 0.2 / 2.0]
    assert old["sampling_locations_xy"] == expected_old
    assert fixed["sampling_locations_xy"] == expected_fixed
    assert old["sampling_locations_xy"] != fixed["sampling_locations_xy"]
    assert old["box_sampling_locations_xy"] == fixed["box_sampling_locations_xy"] == [0.54, 0.52]
    result = {
        "box_xywh": [0.5, 0.5, 0.4, 0.2],
        "n_points": 1,
        "ast_direct_execution": True,
        "third_party_dependencies": [],
        "input_spatial_shapes_hw": [[2, 3], [1, 2]],
        "reference_point_xy": [0.5, 0.5],
        "offset_xy": [0.2, 0.2],
        "expected_denominator_xy": ["W", "H"],
        "released_parent": old,
        "fixed_merge": fixed,
        "conclusion": "2D points only: released parent uses [H,W] for xy offsets; fixed merge uses [W,H]",
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
