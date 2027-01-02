#!/usr/bin/env python3
"""Standard-library witness for the DINOv2 KoLeo diagonal-mask defect.

Downloads two pinned public source blobs (current main HEAD and open PR #603),
verifies their SHA-256 digests, parses them with ``ast``, extracts the real
``KoLeoLoss`` class, and executes both ``pairwise_NNs_inner`` and ``forward``
on a minimal tensor stub (zero external dependencies, zero bundled source).
"""

import ast
import contextlib
import hashlib
from functools import lru_cache
import json
import math
import urllib.request


BUGGY_URL = (
    "https://raw.githubusercontent.com/facebookresearch/dinov2/"
    "7764ea0f912e53c92e82eb78a2a1631e92725fc8/dinov2/loss/koleo_loss.py"
)
FIXED_URL = (
    "https://raw.githubusercontent.com/facebookresearch/dinov2/"
    "a21eb6e76c1962a6419da0777db57b145bd8340b/dinov2/loss/koleo_loss.py"
)
BUGGY_SHA256 = "ddccd75b7985d5e584f0fe6f3fb1ac474b9cbd9a6fd6fb6c6ae471ca479085d1"
FIXED_SHA256 = "1c69332550b1a35905481f299a9655784d4847d8206cd78c683b227b4f992b31"


class FakeTensor1D:
    def __init__(self, values):
        self.values = [float(v) for v in values]

    def __add__(self, scalar):
        return FakeTensor1D([v + float(scalar) for v in self.values])

    def __neg__(self):
        return FakeTensor1D([-v for v in self.values])

    def mean(self):
        return sum(self.values) / len(self.values)

    def tolist(self):
        return list(self.values)


class FakeTensor:
    def __init__(self, rows):
        self.rows = [list(map(float, row)) for row in rows]

    @property
    def shape(self):
        return (len(self.rows), len(self.rows[0]) if self.rows else 0)

    def t(self):
        return FakeTensor(list(map(list, zip(*self.rows))))

    def view(self, shape):
        if shape != -1:
            raise AssertionError("witness only needs view(-1)")
        return FlatView(self)

    def __getitem__(self, idx):
        if isinstance(idx, FakeIndex):
            return FakeTensor([self.rows[i] for i in idx.values])
        raise AssertionError("unexpected index type")


class FlatView:
    def __init__(self, parent):
        self.parent = parent
        self.indices = list(range(parent.shape[0] * parent.shape[1]))

    def __getitem__(self, key):
        if not isinstance(key, slice):
            raise AssertionError("witness only needs a slice")
        self.indices = self.indices[key]
        return self

    def fill_(self, value):
        width = self.parent.shape[1]
        for flat_index in self.indices:
            row, col = divmod(flat_index, width)
            self.parent.rows[row][col] = float(value)
        return self.parent


class FakeIndex:
    def __init__(self, values):
        self.values = list(values)

    def tolist(self):
        return list(self.values)


class FakeAmp:
    @staticmethod
    @contextlib.contextmanager
    def autocast(enabled=False):
        del enabled
        yield


class FakeCuda:
    amp = FakeAmp


class FakeTorch:
    cuda = FakeCuda

    @staticmethod
    def mm(left, right):
        out = []
        for row in left.rows:
            out_row = []
            for col in zip(*right.rows):
                out_row.append(sum(a * b for a, b in zip(row, col)))
            out.append(out_row)
        return FakeTensor(out)

    @staticmethod
    def max(tensor, dim):
        if dim != 1:
            raise AssertionError("witness only needs row-wise max")
        values = []
        indices = []
        for row in tensor.rows:
            index = max(range(len(row)), key=lambda i: row[i])
            values.append(row[index])
            indices.append(index)
        return FakeTensor([[value] for value in values]), FakeIndex(indices)

    @staticmethod
    def log(tensor):
        return FakeTensor1D([math.log(v) for v in tensor.values])


class FakeFunctional:
    @staticmethod
    def normalize(tensor, eps=1e-12, p=2, dim=-1):
        assert p == 2 and dim == -1
        out = []
        for row in tensor.rows:
            denom = max(math.sqrt(sum(v * v for v in row)), eps)
            out.append([v / denom for v in row])
        return FakeTensor(out)


class FakeModule:
    def __init__(self, *args, **kwargs):
        del args, kwargs


class FakePairwiseDistance:
    """Matches PyTorch nn.PairwiseDistance(p=2, eps=1e-8): norm(x1 - x2 + eps, p=2)."""

    def __init__(self, p=2.0, eps=1e-6):
        self.p = p
        self.eps = eps

    def __call__(self, x1, x2):
        out = []
        for r1, r2 in zip(x1.rows, x2.rows):
            out.append(math.sqrt(sum((a - b + self.eps) ** 2 for a, b in zip(r1, r2))))
        return FakeTensor1D(out)


class FakeNN:
    Module = FakeModule
    PairwiseDistance = FakePairwiseDistance


@lru_cache(maxsize=2)
def load_koleo(url, expected_sha256):
    request = urllib.request.Request(url, headers={"User-Agent": "paper-broadside-witness"})
    source = urllib.request.urlopen(request, timeout=30).read()
    digest = hashlib.sha256(source).hexdigest()
    if digest != expected_sha256:
        raise AssertionError(f"SHA-256 mismatch for {url}: {digest}")
    tree = ast.parse(source.decode("utf-8"), filename=url)
    class_node = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "KoLeoLoss"
    )
    method_node = next(
        node
        for node in class_node.body
        if isinstance(node, ast.FunctionDef) and node.name == "pairwise_NNs_inner"
    )
    fwd_node = next(
        node
        for node in class_node.body
        if isinstance(node, ast.FunctionDef) and node.name == "forward"
    )
    module = ast.Module(body=[class_node], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"torch": FakeTorch, "nn": FakeNN, "F": FakeFunctional}
    exec(compile(module, filename=url, mode="exec"), namespace)
    return namespace["KoLeoLoss"], digest, method_node.lineno, fwd_node.lineno


def euclidean(left, right):
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(left, right)))


def oracle_neighbors(points):
    result = []
    for i, point in enumerate(points):
        candidates = [(euclidean(point, other), j) for j, other in enumerate(points) if j != i]
        result.append(min(candidates)[1])
    return result


def run_case(url, digest, points):
    cls, observed_digest, method_line, fwd_line = load_koleo(url, digest)
    mod = cls()
    indices = mod.pairwise_NNs_inner(FakeTensor(points)).tolist()
    loss_val = mod.forward(FakeTensor(points))
    return {
        "url": url,
        "sha256": observed_digest,
        "ast_lines": {"pairwise_NNs_inner": method_line, "forward": fwd_line},
        "indices": indices,
        "euclidean_distances": [euclidean(points[i], points[j]) for i, j in enumerate(indices)],
        "koleo_forward_loss": loss_val,
    }


def main():
    antipodal = [[1.0, 0.0], [-1.0, 0.0]]
    orthogonal_control = [[1.0, 0.0], [0.0, 1.0]]

    oracle_anti = oracle_neighbors(antipodal)
    oracle_ctrl = oracle_neighbors(orthogonal_control)

    buggy_ctrl = run_case(BUGGY_URL, BUGGY_SHA256, orthogonal_control)
    fixed_ctrl = run_case(FIXED_URL, FIXED_SHA256, orthogonal_control)
    buggy_anti = run_case(BUGGY_URL, BUGGY_SHA256, antipodal)
    fixed_anti = run_case(FIXED_URL, FIXED_SHA256, antipodal)

    assert buggy_ctrl["indices"] == oracle_ctrl == [1, 0]
    assert fixed_ctrl["indices"] == oracle_ctrl == [1, 0]
    assert buggy_anti["indices"] == [0, 0]
    assert fixed_anti["indices"] == oracle_anti == [1, 0]

    three = antipodal + [[0.0, 1.0]]
    oracle_three = oracle_neighbors(three)
    main_three = run_case(BUGGY_URL, BUGGY_SHA256, three)
    pr_three = run_case(FIXED_URL, FIXED_SHA256, three)
    assert main_three["indices"] == pr_three["indices"] == oracle_three == [2, 2, 0]
    maxima = [max(sum(a*b for a, b in zip(x, y)) for j, y in enumerate(three) if j != i)
              for i, x in enumerate(three)]
    assert maxima == [0.0, 0.0, 0.0]
    result = {
        "three_point_control": {
            "points": three, "max_other_dot": maxima, "oracle_indices": oracle_three,
            "buggy_main": main_three, "open_pr603": pr_three,
        },
        "orthogonal_control": {
            "points": orthogonal_control,
            "oracle_indices": oracle_ctrl,
            "buggy_main": buggy_ctrl,
            "open_pr603": fixed_ctrl,
        },
        "antipodal_counterexample": {
            "points": antipodal,
            "oracle_indices": oracle_anti,
            "buggy_main": buggy_anti,
            "open_pr603": fixed_anti,
        },
        "assertions": {
            "control_matches_oracle": True,
            "buggy_main_selects_self_on_antipodal": buggy_anti["indices"][0] == 0,
            "open_pr603_matches_oracle_on_antipodal": fixed_anti["indices"] == oracle_anti,
        },
    }
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
