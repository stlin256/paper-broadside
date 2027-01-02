#!/usr/bin/env python3
"""Replay CARE-Weight's relation-weight axis change with stdlib-only doubles.

The remote source is fetched at two immutable commits.  The target function is
selected from its AST and executed unchanged.  The tiny Matrix/Torch/F doubles
only provide the operations named by that function, so no ML package is used.
"""

import ast
import hashlib
import json
import math
import urllib.request


REPO = "https://raw.githubusercontent.com/YingtongDou/CARE-GNN"
TARGET = "layers.py"
COMMITS = {
    "bug": {
        "sha": "63a8555162b2e0dbc7676d78e1e15aba158c53f9",
        "source_sha256": "dc3de992b6e588f41b58eb6877c65b0478ac5160d1edbf5246f98b98c189196e",
    },
    "fixed": {
        "sha": "ac8490f296a63fabc422bc04acb0e6fb94a5fa95",
        "source_sha256": "c9a7b10e61d1b99480366eb9d9dd4ba95b6cc142e5e05fa4ad51f47161ac3527",
    },
}


class Vector:
    def __init__(self, values):
        self.values = [float(x) for x in values]

    def __len__(self):
        return len(self.values)

    def __getitem__(self, key):
        return self.values[key]

    def unsqueeze(self, dim):
        if dim != 1:
            raise ValueError("the upstream function requests only unsqueeze(1)")
        return Matrix([[x] for x in self.values])


class Matrix:
    def __init__(self, rows):
        self.rows = [[float(x) for x in row] for row in rows]

    @property
    def shape(self):
        return (len(self.rows), len(self.rows[0]) if self.rows else 0)

    def t(self):
        r, c = self.shape
        return Matrix([[self.rows[i][j] for i in range(r)] for j in range(c)])

    def mm(self, other):
        r, k = self.shape
        k2, c = other.shape
        if k != k2:
            raise ValueError("matrix shape mismatch")
        return Matrix([
            [sum(self.rows[i][q] * other.rows[q][j] for q in range(k)) for j in range(c)]
            for i in range(r)
        ])

    def __getitem__(self, key):
        if isinstance(key, tuple):
            row_key, col_key = key
            row_ids = list(range(self.shape[0]))[row_key] if isinstance(row_key, slice) else [row_key]
            col_ids = list(range(self.shape[1]))[col_key] if isinstance(col_key, slice) else [col_key]
            if isinstance(row_ids, int):
                row_ids = [row_ids]
            if isinstance(col_ids, int):
                col_ids = [col_ids]
            values = [[self.rows[i][j] for j in col_ids] for i in row_ids]
            if isinstance(col_key, int) and isinstance(row_key, slice):
                return Vector([row[0] for row in values])
            return Matrix(values)
        if isinstance(key, slice):
            return Matrix(self.rows[key])
        return Vector(self.rows[key])

    def repeat(self, row_repeats, col_repeats):
        if row_repeats != 1:
            raise ValueError("the upstream function requests only repeat(1, n)")
        return Matrix([row * col_repeats for row in self.rows])

    def __add__(self, other):
        return Matrix([
            [a + b for a, b in zip(row_a, row_b)]
            for row_a, row_b in zip(self.rows, other.rows)
        ])

    def __iadd__(self, other):
        for i, row in enumerate(other.rows):
            for j, value in enumerate(row):
                self.rows[i][j] += value
        return self

    def __mul__(self, other):
        if isinstance(other, Vector):
            return Matrix([[value * other[i] for value in row] for i, row in enumerate(self.rows)])
        if isinstance(other, (int, float)):
            return Matrix([[value * other for value in row] for row in self.rows])
        raise TypeError("unsupported matrix multiplier")


class FakeTorch:
    @staticmethod
    def zeros(size):
        rows, cols = size
        return Matrix([[0.0] * cols for _ in range(rows)])

    @staticmethod
    def mul(left, right):
        return Matrix([
            [a * b for a, b in zip(row_a, row_b)]
            for row_a, row_b in zip(left.rows, right.rows)
        ])


class FakeF:
    def __init__(self):
        self.last_axis = None
        self.last_weights = None

    def softmax(self, values, dim):
        self.last_axis = dim
        rows, cols = values.shape
        out = [[0.0] * cols for _ in range(rows)]
        if dim == 0:
            for j in range(cols):
                exps = [math.exp(values.rows[i][j]) for i in range(rows)]
                denom = sum(exps)
                for i in range(rows):
                    out[i][j] = exps[i] / denom
        elif dim == 1:
            for i in range(rows):
                exps = [math.exp(values.rows[i][j]) for j in range(cols)]
                denom = sum(exps)
                for j in range(cols):
                    out[i][j] = exps[j] / denom
        else:
            raise ValueError("unsupported softmax axis")
        self.last_weights = Matrix(out)
        return self.last_weights

    @staticmethod
    def relu(values):
        return Matrix([[max(0.0, x) for x in row] for row in values.rows])


def fetch_and_extract(commit):
    url = "%s/%s/%s" % (REPO, commit, TARGET)
    with urllib.request.urlopen(url, timeout=30) as response:
        source = response.read()
    digest = hashlib.sha256(source).hexdigest()
    expected = next(item["source_sha256"] for item in COMMITS.values() if item["sha"] == commit)
    if digest != expected:
        raise RuntimeError("source hash mismatch for %s" % commit)
    tree = ast.parse(source.decode("utf-8"), filename=TARGET)
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "weight_inter_agg")
    module = ast.Module(body=[function], type_ignores=[])
    namespace = {"torch": FakeTorch(), "F": None}
    fake_f = FakeF()
    namespace["F"] = fake_f
    exec(compile(ast.fix_missing_locations(module), TARGET, "exec"), namespace)
    return namespace["weight_inter_agg"], fake_f, url, digest


def run_case(commit, self_feats, neigh_feats, alpha):
    function, fake_f, url, digest = fetch_and_extract(commit)
    output = function(
        3,
        Matrix(self_feats),
        Matrix(neigh_feats),
        2,
        Matrix([[1.0, 0.0], [0.0, 1.0]]),
        Matrix(alpha),
        1,
        False,
    )
    return {
        "commit": commit,
        "url": url,
        "source_sha256": digest,
        "softmax_axis": fake_f.last_axis,
        "relation_weights": fake_f.last_weights.rows,
        "relation_weight_row_sums": [sum(row) for row in fake_f.last_weights.rows],
        "output": output.rows,
    }


def rounded(value):
    if isinstance(value, dict):
        return {key: rounded(item) for key, item in value.items()}
    if isinstance(value, list):
        return [rounded(item) for item in value]
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return value
    return round(value, 9)


def main():
    alpha = [[0.0, 0.0, 0.0], [2.0, 0.0, 0.0]]
    zero_neighbors = [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0]]
    trigger_neighbors = [[1.0, 0.0], [0.0, 2.0], [3.0, 4.0]]
    control_bug = run_case(COMMITS["bug"]["sha"], [[0.0, 0.0]], zero_neighbors, alpha)
    control_fixed = run_case(COMMITS["fixed"]["sha"], [[0.0, 0.0]], zero_neighbors, alpha)
    trigger_bug = run_case(COMMITS["bug"]["sha"], [[0.0, 0.0]], trigger_neighbors, alpha)
    trigger_fixed = run_case(COMMITS["fixed"]["sha"], [[0.0, 0.0]], trigger_neighbors, alpha)
    result = {
        "ast_target": "weight_inter_agg",
        "normal_control_zero_neighbors_equal": rounded(control_bug["output"]) == rounded(control_fixed["output"]),
        "trigger_output_differs": rounded(trigger_bug["output"]) != rounded(trigger_fixed["output"]),
        "bug": rounded(trigger_bug),
        "fixed": rounded(trigger_fixed),
        "row_sum_invariant": {
            "bug": rounded(trigger_bug["relation_weight_row_sums"]),
            "fixed": rounded(trigger_fixed["relation_weight_row_sums"]),
            "fixed_rows_sum_to_one": all(abs(x - 1.0) < 1e-9 for x in trigger_fixed["relation_weight_row_sums"]),
        },
    }
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
