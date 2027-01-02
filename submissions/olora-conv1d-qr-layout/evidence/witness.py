#!/usr/bin/env python3
"""AST witness for PEFT's OLoRA Conv1D layout bug.

Only the Python standard library is used. The upstream method is parsed from
--upstream and --fixed at runtime, its SHA-256 is checked, and the extracted
method is executed against small tensor-like test doubles.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
from pathlib import Path

BAD_SHA256 = "8af2755a466182ba970e107fd0a18914a85d23c7dedfe9cdb36f5c89e2497b10"
FIXED_SHA256 = "186a454c40467b964dc7e31a01dea447233469f22addd509a0160b2c38df75a1"


class ShapeMismatch(RuntimeError):
    pass


class Matrix:
    def __init__(self, rows):
        self.rows = [[float(value) for value in row] for row in rows]
        if not self.rows or not self.rows[0]:
            raise ValueError("empty matrix")
        width = len(self.rows[0])
        if any(len(row) != width for row in self.rows):
            raise ValueError("ragged matrix")

    @property
    def shape(self):
        return (len(self.rows), len(self.rows[0]))

    @property
    def data(self):
        return self

    @data.setter
    def data(self, value):
        value = unwrap(value)
        self.rows = [row[:] for row in value.rows]

    def clone(self):
        return Matrix(self.rows)

    def to(self, _dtype):
        return self

    def contiguous(self):
        return self

    def __getitem__(self, key):
        if isinstance(key, tuple):
            row_key, col_key = key
            selected_rows = self.rows[row_key]
            if isinstance(selected_rows, list) and selected_rows and isinstance(selected_rows[0], float):
                selected_rows = [selected_rows]
            selected = [row[col_key] for row in selected_rows]
            return Matrix(selected)
        selected = self.rows[key]
        if isinstance(selected, list) and selected and isinstance(selected[0], float):
            return Matrix([selected])
        return Matrix(selected)

    def transpose(self):
        return Matrix([list(col) for col in zip(*self.rows)])

    def __matmul__(self, other):
        other = unwrap(other)
        m, k = self.shape
        k2, n = other.shape
        if k != k2:
            raise ShapeMismatch(f"matmul {self.shape} @ {other.shape}")
        return Matrix(
            [
                [sum(self.rows[i][p] * other.rows[p][j] for p in range(k)) for j in range(n)]
                for i in range(m)
            ]
        )

    def __mul__(self, scalar):
        if isinstance(scalar, (int, float)):
            return Matrix([[scalar * value for value in row] for row in self.rows])
        return NotImplemented

    def __rmul__(self, scalar):
        return self.__mul__(scalar)

    def __add__(self, other):
        other = unwrap(other)
        if self.shape != other.shape:
            raise ShapeMismatch(f"add {self.shape} + {other.shape}")
        return Matrix(
            [[a + b for a, b in zip(row_a, row_b)] for row_a, row_b in zip(self.rows, other.rows)]
        )

    def __sub__(self, other):
        other = unwrap(other)
        if self.shape != other.shape:
            raise ShapeMismatch(f"sub {self.shape} - {other.shape}")
        return Matrix(
            [[a - b for a, b in zip(row_a, row_b)] for row_a, row_b in zip(self.rows, other.rows)]
        )

    def __isub__(self, other):
        result = self - other
        self.rows = result.rows
        return self

    def max_abs_diff(self, other):
        other = unwrap(other)
        if self.shape != other.shape:
            return math.inf
        return max(
            abs(a - b)
            for row_a, row_b in zip(self.rows, other.rows)
            for a, b in zip(row_a, row_b)
        )

    def rounded(self):
        return [[round(value, 8) for value in row] for row in self.rows]

    def __repr__(self):
        return f"Matrix(shape={self.shape}, rows={self.rounded()!r})"


def unwrap(value):
    return value.data if isinstance(value, TensorBox) else value


def thin_qr(matrix):
    """Small reduced QR used only as a torch.linalg.qr test double."""
    matrix = unwrap(matrix)
    m, n = matrix.shape
    k = min(m, n)
    columns = [[matrix.rows[i][j] for i in range(m)] for j in range(n)]
    q_columns = []
    r = [[0.0 for _ in range(n)] for _ in range(k)]
    for j in range(k):
        vector = columns[j][:]
        for i, q in enumerate(q_columns):
            coefficient = sum(q[p] * columns[j][p] for p in range(m))
            r[i][j] = coefficient
            vector = [value - coefficient * q[p] for p, value in enumerate(vector)]
        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            raise ValueError("singular toy input")
        q = [value / norm for value in vector]
        q_columns.append(q)
        r[j][j] = norm
    for j in range(k):
        for column in range(j + 1, n):
            r[j][column] = sum(q_columns[j][p] * columns[column][p] for p in range(m))
    q = Matrix([[q_columns[column][row] for column in range(k)] for row in range(m)])
    return q, Matrix(r)


class FakeLinalg:
    @staticmethod
    def qr(matrix):
        return thin_qr(matrix)


class FakeTorch:
    float32 = "float32"
    float16 = "float16"
    bfloat16 = "bfloat16"
    linalg = FakeLinalg()


class TensorBox:
    def __init__(self, matrix, expected_shape=None):
        self._data = unwrap(matrix)
        self.expected_shape = expected_shape
        self.dtype = FakeTorch.float32
        self.device = "cpu"

    @property
    def data(self):
        return self._data

    @data.setter
    def data(self, value):
        value = unwrap(value)
        if self.expected_shape is not None and value.shape != self.expected_shape:
            raise ShapeMismatch(
                f"assignment {value.shape} does not match expected {self.expected_shape}"
            )
        self._data = value.clone()

    def to(self, _dtype):
        return self._data

    def __matmul__(self, other):
        return self._data @ unwrap(other)

    def __mul__(self, scalar):
        if isinstance(scalar, (int, float)):
            return self._data * scalar
        return NotImplemented

    def __rmul__(self, scalar):
        return self.__mul__(scalar)


class Adapter:
    def __init__(self, shape):
        self.weight = TensorBox(Matrix([[0.0] * shape[1] for _ in range(shape[0])]), shape)


class BaseLayer:
    def __init__(self, stored_weight):
        self.weight = TensorBox(stored_weight)


class FakeLayer:
    def __init__(self, stored_weight, out_features, in_features, fan_in_fan_out):
        self.base = BaseLayer(stored_weight)
        self.scaling = {"adapter": 1.0}
        self.r = {"adapter": 1}
        self.fan_in_fan_out = fan_in_fan_out
        self.lora_A = {"adapter": Adapter((1, in_features))}
        self.lora_B = {"adapter": Adapter((out_features, 1))}

    def get_base_layer(self):
        return self.base


def transpose(value, fan_in_fan_out=False):
    value = unwrap(value)
    return value.transpose() if fan_in_fan_out else value


def extract_olora(path):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    node = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "olora_init"
    )
    function_module = ast.Module(body=[node], type_ignores=[])
    ast.fix_missing_locations(function_module)
    namespace = {
        "torch": FakeTorch,
        "get_bnb_param_type": lambda _weight: None,
        "dequantize_module_weight": lambda _base: None,
        "transpose": transpose,
    }
    exec(compile(function_module, str(path), "exec"), namespace)
    return namespace["olora_init"]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_checked(path, expected, label):
    actual = sha256(path)
    if actual != expected:
        raise SystemExit(f"{label} SHA-256 mismatch: {actual} != {expected}")
    return extract_olora(path)


def run_case(function, name, logical_weight, fan_in_fan_out, expect_error=False):
    logical_weight = Matrix(logical_weight)
    stored_weight = logical_weight.transpose() if fan_in_fan_out else logical_weight.clone()
    out_features, in_features = logical_weight.shape
    layer = FakeLayer(stored_weight.clone(), out_features, in_features, fan_in_fan_out)
    original_stored = stored_weight.clone()
    try:
        function(layer, "adapter")
        status = "ok"
        error = None
    except ShapeMismatch as exc:
        status = "shape_error"
        error = str(exc)
    if expect_error:
        if status != "shape_error":
            raise AssertionError(f"{name}: expected shape_error, got {status}")
        return {"name": name, "status": status, "error": error}
    if status != "ok":
        raise AssertionError(f"{name}: unexpected {status}: {error}")
    factors = layer.lora_B["adapter"].weight @ layer.lora_A["adapter"].weight
    adapter_stored_delta = transpose(factors, fan_in_fan_out)
    effective_stored = layer.base.weight.data + adapter_stored_delta
    error = effective_stored.max_abs_diff(original_stored)
    peaks = []
    if error > 1e-7:
        for i, row in enumerate(original_stored.rows):
            for j, value in enumerate(row):
                effective = effective_stored.rows[i][j]
                if math.isclose(abs(effective - value), error, abs_tol=1e-10):
                    peaks.append({
                        "row_1based": i + 1, "column_1based": j + 1,
                        "original": value, "BA": round(factors.rows[i][j], 8),
                        "BA_transposed": round(adapter_stored_delta.rows[i][j], 8),
                        "after_addback": round(effective, 8),
                    })
    return {
        "name": name,
        "status": status,
        "original_stored": original_stored.rounded(),
        "effective_stored": effective_stored.rounded(),
        "max_error_positions": peaks,
        "max_abs_error": round(error, 8),
        "preserves_initial_forward": error < 1e-7,
    }




def run_unsupported_dtype(function):
    layer = FakeLayer(Matrix([[1.0, 2.0], [3.0, 4.0]]), 2, 2, False)
    layer.base.weight.dtype = "int8"
    try:
        function(layer, "adapter")
    except TypeError as exc:
        return {"name": "unsupported_dtype", "status": "type_error", "error": str(exc)}
    raise AssertionError("unsupported_dtype: expected TypeError")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--fixed", required=True, type=Path)
    args = parser.parse_args()
    bad = load_checked(args.upstream, BAD_SHA256, "upstream")
    fixed = load_checked(args.fixed, FIXED_SHA256, "fixed")

    logical_square = [[1.0, 2.0], [3.0, 4.0]]
    logical_rectangular = [[1.0, 2.0], [3.0, 4.0], [5.0, 7.0]]
    results = [
        run_case(bad, "bad_linear_control", logical_rectangular, False),
        run_case(bad, "bad_conv1d_rectangular", logical_rectangular, True, expect_error=True),
        run_case(bad, "bad_conv1d_square", logical_square, True),
        run_case(fixed, "fixed_conv1d_rectangular", logical_rectangular, True),
        run_case(fixed, "fixed_conv1d_square", logical_square, True),
        run_unsupported_dtype(bad),
    ]
    if not results[0]["preserves_initial_forward"]:
        raise AssertionError("Linear control must preserve the initial forward")
    if results[1]["status"] != "shape_error":
        raise AssertionError("rectangular Conv1D must expose the bad shape path")
    if results[2]["preserves_initial_forward"]:
        raise AssertionError("square Conv1D must expose the wrong-layout residual")
    assert results[2]["max_abs_error"] == 0.2
    assert [(p["row_1based"], p["column_1based"], p["BA"], p["BA_transposed"],
             p["after_addback"]) for p in results[2]["max_error_positions"]] == [
        (1, 2, 2.2, 2.0, 2.8), (2, 1, 2.0, 2.2, 2.2)]
    if not results[3]["preserves_initial_forward"] or not results[4]["preserves_initial_forward"]:
        raise AssertionError("fixed Conv1D path must preserve the initial forward")
    if results[5]["status"] != "type_error":
        raise AssertionError("unsupported dtype branch must raise TypeError")
    print(json.dumps({"upstream_sha256": BAD_SHA256, "fixed_sha256": FIXED_SHA256, "results": results}, ensure_ascii=False, indent=2))
    print("PASS: AST-extracted bad and fixed upstream methods distinguish Linear, rectangular Conv1D, and square Conv1D cases.")


if __name__ == "__main__":
    main()
