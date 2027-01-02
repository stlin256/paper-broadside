#!/usr/bin/env python3
"""Pure-stdlib witness for the fixed-commit hd_loss indentation defect.

The script fetches both pinned upstream blobs, verifies their SHA-256 digests,
extracts the real hd_loss FunctionDef with ast, and executes those extracted
functions against a tiny deterministic tensor double. No third-party package is
imported and no source code is copied into this witness.
"""
import ast
import hashlib
import json
import urllib.request

BUGGY_COMMIT = "b040e147adfa027bbc071b624bedf0ae84dfc922"
FIXED_COMMIT = "2e5fcb7e524e5afde5119b70c9af3d0c8f02f6ff"
PATH = "mmseg/models/losses/huasdorff_distance_loss.py"
PINNED = {
    BUGGY_COMMIT: {
        "sha256": "7c507670dc7208fff73e49d1152349c52ff0d66a358917a9e7dbfa36e0941ac9",
    },
    FIXED_COMMIT: {
        "sha256": "a67885e4c3f207bf5cdb749edc23ace13832d59fd705ee0bd5f2d6efab737ad5",
    },
}


def fetch_pinned(commit):
    url = f"https://raw.githubusercontent.com/open-mmlab/mmsegmentation/{commit}/{PATH}"
    with urllib.request.urlopen(url, timeout=30) as response:
        body = response.read()
        status = getattr(response, "status", 200)
    digest = hashlib.sha256(body).hexdigest()
    expected = PINNED[commit]["sha256"]
    if status != 200:
        raise RuntimeError(f"HTTP {status} for {url}")
    if digest != expected:
        raise RuntimeError(f"SHA mismatch for {commit}: {digest} != {expected}")
    return body.decode("utf-8")


def nested_map(value, fn):
    if isinstance(value, list):
        return [nested_map(item, fn) for item in value]
    return fn(value)


def nested_zip(left, right, fn):
    if isinstance(left, list) and isinstance(right, list):
        if len(left) != len(right):
            raise ValueError("shape mismatch")
        return [nested_zip(a, b, fn) for a, b in zip(left, right)]
    if isinstance(left, list):
        return [nested_zip(a, right, fn) for a in left]
    if isinstance(right, list):
        return [nested_zip(left, b, fn) for b in right]
    return fn(left, right)


def shape_of(value):
    shape = []
    while isinstance(value, list):
        shape.append(len(value))
        value = value[0] if value else []
    return tuple(shape)


def flatten(value):
    if isinstance(value, list):
        for item in value:
            yield from flatten(item)
    else:
        yield value


class FakeTensor:
    """Minimal tensor-like value sufficient for the extracted upstream body."""

    def __init__(self, data):
        self.data = data

    @property
    def shape(self):
        return shape_of(self.data)

    def __getitem__(self, key):
        if not isinstance(key, tuple):
            key = (key,)
        ndim = len(self.shape)
        expanded = []
        ellipsis_seen = False
        for item in key:
            if item is Ellipsis:
                if ellipsis_seen:
                    raise IndexError("multiple ellipses")
                ellipsis_seen = True
                expanded.extend([slice(None)] * (ndim - len(key) + 1))
            else:
                expanded.append(item)
        expanded.extend([slice(None)] * (ndim - len(expanded)))

        def select(value, axis):
            if axis == len(expanded):
                return value
            selector = expanded[axis]
            if isinstance(selector, slice):
                values = value[selector]
                return [select(item, axis + 1) for item in values]
            return select(value[selector], axis + 1)

        return FakeTensor(select(self.data, 0))

    def float(self):
        return self

    def mean(self):
        values = list(flatten(self.data))
        return sum(values) / len(values)

    def _binary(self, other, op):
        right = other.data if isinstance(other, FakeTensor) else other
        return FakeTensor(nested_zip(self.data, right, op))

    def __add__(self, other):
        return self._binary(other, lambda a, b: a + b)

    def __radd__(self, other):
        return self._binary(other, lambda a, b: b + a)

    def __sub__(self, other):
        return self._binary(other, lambda a, b: a - b)

    def __rsub__(self, other):
        return self._binary(other, lambda a, b: b - a)

    def __mul__(self, other):
        return self._binary(other, lambda a, b: a * b)

    def __rmul__(self, other):
        return self._binary(other, lambda a, b: b * a)

    def __pow__(self, other):
        return FakeTensor(nested_map(self.data, lambda a: a**other))

    def __truediv__(self, other):
        return self._binary(other, lambda a, b: a / b)



class FakeTorch:
    @staticmethod
    def einsum(_equation, left, right):
        return left * right


def extract_hd_loss(source):
    tree = ast.parse(source)
    candidates = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "hd_loss"]
    if len(candidates) != 1:
        raise RuntimeError(f"expected one top-level hd_loss, found {len(candidates)}")
    function = candidates[0]
    module = ast.Module(body=[function], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"Tensor": FakeTensor, "torch": FakeTorch(), "weighted_loss": lambda f: f}
    exec(compile(module, "<pinned mmsegmentation hd_loss>", "exec"), namespace)
    return namespace["hd_loss"]


def run(function, ignore_index):
    seg_soft = FakeTensor([[[[0.0]], [[2.0]], [[3.0]]]])
    gt = FakeTensor([[[0.0]]])
    seg_dtm = FakeTensor([[[[0.0]], [[1.0]], [[1.0]]]])
    gt_dtm = FakeTensor([[[[0.0]], [[0.0]], [[0.0]]]])
    return function(seg_soft, gt, seg_dtm, gt_dtm, class_weight=None, ignore_index=ignore_index)


def outcome(function, ignore_index):
    try:
        value = run(function, ignore_index)
        return {"status": "ok", "value": round(float(value), 12)}
    except Exception as exc:  # the buggy first-ignored-class path is expected
        return {"status": "error", "type": type(exc).__name__, "message": str(exc)}


def main():
    sources = {}
    for commit in (BUGGY_COMMIT, FIXED_COMMIT):
        source = fetch_pinned(commit)
        sources[commit] = source
        print(json.dumps({"commit": commit, "sha256": hashlib.sha256(source.encode()).hexdigest(), "bytes": len(source.encode("utf-8"))}, sort_keys=True))

    buggy = extract_hd_loss(sources[BUGGY_COMMIT])
    fixed = extract_hd_loss(sources[FIXED_COMMIT])
    for ignore_index in (255, 2, 1):
        print(json.dumps({
            "ignore_index": ignore_index,
            "buggy": outcome(buggy, ignore_index),
            "fixed": outcome(fixed, ignore_index),
        }, sort_keys=True))

    # Independent Eq. (4) scalar for the foreground class in this one-voxel input.
    # It is reported only as a transparent reference for the chosen synthetic input.
    paper_eq4_foreground = ((2.0 - 0.0) ** 2) * ((1.0 ** 2) + (0.0 ** 2))
    print(json.dumps({"paper_eq4_foreground_unweighted": paper_eq4_foreground}, sort_keys=True))


if __name__ == "__main__":
    main()
