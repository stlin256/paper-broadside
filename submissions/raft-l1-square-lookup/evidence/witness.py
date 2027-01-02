#!/usr/bin/env python3
"""Stdlib-only witness for the RAFT Eq. (2) lookup-neighborhood mismatch."""
import ast
import hashlib
import itertools
import json
import urllib.request

SOURCE_URL = "https://raw.githubusercontent.com/princeton-vl/RAFT/2888e15a51fa41140771d3f498ed8023cff098d1/core/corr.py"
EXPECTED_SHA256 = "66f85489672e8fbf531135b53cda710594cfd1d900e855200e2bf6268dd7264a"


def flatten(value):
    if isinstance(value, list):
        out = []
        for item in value:
            out.extend(flatten(item))
        return out
    return [value]


def reshape_flat(values, shape):
    values = list(values)
    shape = list(shape)
    if -1 in shape:
        known = 1
        hole = None
        for i, size in enumerate(shape):
            if size == -1:
                hole = i
            else:
                known *= size
        shape[hole] = len(values) // known
    if len(values) != (1 if not shape else __import__("math").prod(shape)):
        raise ValueError((len(values), shape))
    iterator = iter(values)

    def build(dim):
        if dim == len(shape):
            return next(iterator)
        return [build(dim + 1) for _ in range(shape[dim])]

    return build(0)


class Tensor:
    """Small nested-list tensor adapter used only to run the extracted method."""

    def __init__(self, data, shape=None):
        self.data = data
        self._shape = tuple(shape or self._infer_shape(data))

    @staticmethod
    def _infer_shape(data):
        shape = []
        while isinstance(data, list):
            shape.append(len(data))
            data = data[0] if data else None
        return tuple(shape)

    @property
    def shape(self):
        return self._shape

    @property
    def device(self):
        return "cpu"

    def _indices(self):
        return itertools.product(*(range(n) for n in self.shape))

    def _get(self, index):
        value = self.data
        for i in index:
            value = value[i]
        return value

    def _binary(self, other, op):
        if isinstance(other, Tensor):
            a_shape, b_shape = self.shape, other.shape
            rank = max(len(a_shape), len(b_shape))
            out_shape = []
            for i in range(rank):
                a = a_shape[i - (rank - len(a_shape))] if i >= rank - len(a_shape) else 1
                b = b_shape[i - (rank - len(b_shape))] if i >= rank - len(b_shape) else 1
                if a not in (1, b) and b not in (1, a):
                    raise ValueError((a_shape, b_shape))
                out_shape.append(max(a, b))

            def pick(tensor, out_index):
                pad = len(out_shape) - len(tensor.shape)
                return tuple(0 if size == 1 else out_index[j + pad]
                             for j, size in enumerate(tensor.shape))

            vals = [op(self._get(pick(self, idx)), other._get(pick(other, idx)))
                    for idx in itertools.product(*(range(n) for n in out_shape))]
            return Tensor(reshape_flat(vals, out_shape), out_shape)
        return Tensor(reshape_flat(self._map(lambda x: op(x, other)), self.shape), self.shape)

    def _map(self, fn):
        return [fn(x) for x in flatten(self.data)]

    def __add__(self, other):
        return self._binary(other, lambda a, b: a + b)

    def __truediv__(self, other):
        return self._binary(other, lambda a, b: a / b)

    def permute(self, *dims):
        if len(dims) == 1 and isinstance(dims[0], (tuple, list)):
            dims = tuple(dims[0])
        out_shape = tuple(self.shape[d] for d in dims)
        values = []
        for out_index in itertools.product(*(range(n) for n in out_shape)):
            in_index = [0] * len(dims)
            for out_axis, in_axis in enumerate(dims):
                in_index[in_axis] = out_index[out_axis]
            values.append(self._get(tuple(in_index)))
        return Tensor(reshape_flat(values, out_shape), out_shape)

    def reshape(self, *shape):
        if len(shape) == 1 and isinstance(shape[0], (tuple, list)):
            shape = tuple(shape[0])
        return Tensor(reshape_flat(flatten(self.data), shape))

    view = reshape

    def float(self):
        return self

    def contiguous(self):
        return self

    def __repr__(self):
        return "Tensor(shape=%r, data=%r)" % (self.shape, self.data)


class TorchShim:
    @staticmethod
    def linspace(start, end, count, device=None):
        if count == 1:
            vals = [float(start)]
        else:
            vals = [float(start) + (float(end) - float(start)) * i / (count - 1)
                    for i in range(count)]
        return Tensor(vals, (count,))

    @staticmethod
    def meshgrid(a, b):
        # PyTorch's legacy default is indexing='ij', matching the pinned source.
        return (Tensor([[a.data[i] for _ in range(len(b.data))]
                        for i in range(len(a.data))], (len(a.data), len(b.data))),
                Tensor([[b.data[j] for j in range(len(b.data))]
                        for _ in range(len(a.data))], (len(a.data), len(b.data))))

    @staticmethod
    def stack(tensors, axis=-1):
        if axis not in (-1, len(tensors[0].shape)):
            raise NotImplementedError(axis)
        shape = tensors[0].shape + (len(tensors),)
        vals = []
        for idx in itertools.product(*(range(n) for n in tensors[0].shape)):
            vals.extend(t._get(idx) for t in tensors)
        return Tensor(reshape_flat(vals, shape), shape)

    @staticmethod
    def cat(tensors, dim=-1):
        if dim != -1 and dim != len(tensors[0].shape) - 1:
            raise NotImplementedError(dim)
        prefix = tensors[0].shape[:-1]
        out_shape = prefix + (sum(t.shape[-1] for t in tensors),)
        vals = []
        for idx in itertools.product(*(range(n) for n in prefix)):
            for t in tensors:
                vals.extend(t._get(idx + (j,)) for j in range(t.shape[-1]))
        return Tensor(reshape_flat(vals, out_shape), out_shape)


torch = TorchShim()
SAMPLED_COORDS = []


def bilinear_sampler(_img, coords, mode="bilinear", mask=False):
    """Deterministic sampler adapter that exposes each source lookup coordinate."""
    # The extracted RAFT method decides the grid. This adapter only returns a
    # scalar per requested coordinate, avoiding torch or any interpolation library.
    n, rows, cols, _ = coords.shape
    SAMPLED_COORDS.append(coords)
    data = []
    for ni in range(n):
        channel = []
        for row in range(rows):
            channel.append([])
            for col in range(cols):
                x, y = coords._get((ni, row, col, 0)), coords._get((ni, row, col, 1))
                channel[-1].append(x + 100 * y)
        data.append([channel])
    return Tensor(data, (n, 1, rows, cols))


def extract_corr_call(source):
    tree = ast.parse(source, filename="core/corr.py")
    corr_class = next(node for node in tree.body
                      if isinstance(node, ast.ClassDef) and node.name == "CorrBlock")
    method = next(node for node in corr_class.body
                  if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                  and node.name == "__call__")
    if not any(isinstance(node, ast.Call)
               and isinstance(node.func, ast.Attribute)
               and node.func.attr == "meshgrid"
               for node in ast.walk(method)):
        raise AssertionError("extracted method has no meshgrid lookup")
    # Compile the actual upstream class node, with imports intentionally absent.
    module = ast.Module(body=[corr_class], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"torch": torch, "bilinear_sampler": bilinear_sampler}
    exec(compile(module, "core/corr.py", "exec"), namespace)
    return namespace["CorrBlock"], method.lineno, method.end_lineno


def main():
    with urllib.request.urlopen(SOURCE_URL, timeout=30) as response:
        source_bytes = response.read()
    actual_sha = hashlib.sha256(source_bytes).hexdigest()
    if actual_sha != EXPECTED_SHA256:
        raise SystemExit("source SHA-256 mismatch: %s" % actual_sha)
    CorrBlock, start_line, end_line = extract_corr_call(source_bytes.decode("utf-8"))

    # Run r=0 control (L1 and L_inf agree), r=2 counterexample, and r=4 default.
    coords = Tensor([[[[0.0]], [[0.0]]]], (1, 2, 1, 1))
    cases = {}
    for label, radius in [("r0_control", 0), ("r2_counterexample", 2), ("r4_default", 4)]:
        SAMPLED_COORDS.clear()
        instance = CorrBlock.__new__(CorrBlock)
        instance.radius = radius
        instance.num_levels = 1
        instance.corr_pyramid = [Tensor([[[[0.0]]]], (1, 1, 1, 1))]
        output = CorrBlock.__call__(instance, coords)
        grid = SAMPLED_COORDS[0]
        offsets = [(grid._get((0, i, j, 0)), grid._get((0, i, j, 1)))
                   for i in range(grid.shape[1]) for j in range(grid.shape[2])]
        l1_valid = [p for p in offsets if abs(p[0]) + abs(p[1]) <= radius]
        outside = [p for p in offsets if p not in l1_valid]
        entry = {
            "radius": radius,
            "levels": 1,
            "upstream_output_shape": list(output.shape),
            "upstream_offsets_emitted": len(offsets),
            "eq2_l1_offsets": len(l1_valid),
            "eq2_l1_offsets_expected": 1 + 2 * radius * (radius + 1),
            "outside_eq2_count": len(outside),
        }
        if radius == 2:
            entry["upstream_offsets"] = offsets
            entry["offsets_outside_eq2"] = outside
        cases[label] = entry
    result = {
        "source_url": SOURCE_URL,
        "source_sha256": actual_sha,
        "ast_target": "CorrBlock.__call__",
        "ast_lines": [start_line, end_line],
        "cases": cases,
        "verdict": "r=0 agrees (1 vs 1); r=2 emits 25 vs 13 and r=4 emits 81 vs 41 (square L_inf grid vs Eq. 2 L1 diamond)",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
