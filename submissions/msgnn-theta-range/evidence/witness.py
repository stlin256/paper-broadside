#!/usr/bin/env python3
"""AST witness for the MSGNN phase-range typo.

The script fetches two public fixed commits, checks source hashes, extracts the
upstream function with ast, and executes it against a tiny standard-library
Tensor/torch stub. It intentionally does not import the upstream module.
"""
from __future__ import annotations
import ast
import cmath
import hashlib
import json
import math
import urllib.request
from typing import Any, Optional

COMMITS = {
    "initial": {
        "commit": "9b944c4b432d3cea5d5995fa65b8235a0edd686d",
        "url": "https://raw.githubusercontent.com/SherylHYX/MSGNN/9b944c4b432d3cea5d5995fa65b8235a0edd686d/src/get_magnetic_signed_Laplacian.py",
        "sha256": "bace330a06dc3ec99391aac16c607a0478ad0f66fd7d2ec2186f9d590ce43511",
    },
    "latest": {
        "commit": "da5cfd40ba10f21d3843b6c00e3ab29773d5f042",
        "url": "https://raw.githubusercontent.com/SherylHYX/MSGNN/da5cfd40ba10f21d3843b6c00e3ab29773d5f042/src/get_magnetic_signed_Laplacian.py",
        "sha256": "1925fa8241f207030c89ceed70e8768aad412a774527d46411fb9ec959887b65",
    },
}


def _shape(x):
    if isinstance(x, list):
        return (len(x),) + (_shape(x[0]) if x else ())
    return ()


def _map(x, fn):
    return [_map(v, fn) for v in x] if isinstance(x, list) else fn(x)


class Tensor:
    def __init__(self, data):
        self.data = data.data if isinstance(data, Tensor) else data

    def size(self, dim=None):
        shape = _shape(self.data)
        return shape if dim is None else shape[dim]

    def __getitem__(self, key):
        if isinstance(key, tuple):
            a, b = key
            rows = self.data[a] if isinstance(a, slice) else self.data[a]
            if isinstance(rows, list) and rows and isinstance(rows[0], list):
                return Tensor([row[b] for row in rows])
            return Tensor(rows[b])
        if isinstance(key, Tensor):
            key = key.data
        out = self.data[key]
        return Tensor(out) if isinstance(out, list) else out

    def __iter__(self):
        return iter(self.data)

    def __neg__(self):
        return Tensor(_map(self.data, lambda x: -x))

    def _bin(self, other, op):
        other = other.data if isinstance(other, Tensor) else other
        if isinstance(self.data, list):
            if isinstance(other, list):
                vals = []
                for a, b in zip(self.data, other):
                    v = Tensor(a)._bin(b, op)
                    vals.append(v.data if isinstance(v, Tensor) else v)
                return Tensor(vals)
            return Tensor(_map(self.data, lambda x: op(x, other)))
        return op(self.data, other)

    def __add__(self, other): return self._bin(other, lambda a, b: a + b)
    def __radd__(self, other): return self._bin(other, lambda a, b: b + a)
    def __sub__(self, other): return self._bin(other, lambda a, b: a - b)
    def __rsub__(self, other): return self._bin(other, lambda a, b: b - a)
    def __mul__(self, other): return self._bin(other, lambda a, b: a * b)
    def __rmul__(self, other): return self._bin(other, lambda a, b: b * a)
    def __truediv__(self, other): return self._bin(other, lambda a, b: a / b)
    def __rtruediv__(self, other): return self._bin(other, lambda a, b: b / a)
    def pow_(self, power):
        self.data = _map(self.data, lambda x: x ** power)
        return self

    @property
    def real(self): return Tensor(_map(self.data, lambda x: x.real if isinstance(x, complex) else x))
    @property
    def imag(self): return Tensor(_map(self.data, lambda x: x.imag if isinstance(x, complex) else 0.0))

    def masked_fill_(self, mask, value):
        vals = mask.data if isinstance(mask, Tensor) else mask
        self.data = [value if m else v for v, m in zip(self.data, vals)]
        return self

    def tolist(self): return self.data
    def __repr__(self): return f"Tensor({self.data!r})"


class TorchStub:
    Tensor = Tensor
    LongTensor = Tensor
    float = float

    @staticmethod
    def ones(n, dtype=None, device=None): return Tensor([1.0] * n)
    @staticmethod
    def cat(xs, dim=0):
        xs = [x.data if isinstance(x, Tensor) else x for x in xs]
        if dim == 0: return Tensor(sum(xs, []))
        raise NotImplementedError(dim)
    @staticmethod
    def stack(xs, dim=0):
        xs = [x.data if isinstance(x, Tensor) else x for x in xs]
        if dim == 0: return Tensor(xs)
        if dim == 1: return Tensor([list(row) for row in zip(*xs)])
        raise NotImplementedError(dim)
    @staticmethod
    def abs(x): return Tensor(_map(x.data, abs))
    @staticmethod
    def exp(x): return Tensor(_map(x.data, cmath.exp))


torch = TorchStub()
np = type("NP", (), {"pi": math.pi})()


def remove_self_loops(edge_index, edge_weight):
    pairs = list(zip(edge_index.data[0], edge_index.data[1]))
    keep = [i for i, (a, b) in enumerate(pairs) if a != b]
    return Tensor([[edge_index.data[0][i] for i in keep], [edge_index.data[1][i] for i in keep]]), Tensor([edge_weight.data[i] for i in keep]) if edge_weight is not None else None


def maybe_num_nodes(edge_index, num_nodes=None):
    return num_nodes if num_nodes is not None else max(edge_index.data[0] + edge_index.data[1]) + 1


def coalesce(edge_index, edge_attr, *args):
    # The witness graph has no duplicate directed edges, so coalescing is exact.
    return edge_index, edge_attr


def scatter(src, index, dim=0, dim_size=None, reduce="sum"):
    out = [0.0] * dim_size
    for value, i in zip(src.data, index.data): out[i] += value
    return Tensor(out)


def scatter_add(src, index, dim=0, dim_size=None):
    return scatter(src, index, dim=dim, dim_size=dim_size, reduce="sum")


def add_self_loops(edge_index, edge_weight=None, fill_value=1.0, num_nodes=None):
    n = num_nodes if num_nodes is not None else max(edge_index.data[0] + edge_index.data[1]) + 1
    out_index = Tensor([edge_index.data[0] + list(range(n)), edge_index.data[1] + list(range(n))])
    if edge_weight is None: return out_index, None
    vals = edge_weight.data + [fill_value] * n
    return out_index, Tensor(vals)


def to_scipy_sparse_matrix(*args, **kwargs): raise NotImplementedError


def eigsh(*args, **kwargs): raise NotImplementedError


def extract_and_run(source: bytes, label: str):
    tree = ast.parse(source.decode("utf-8"))
    fn = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "get_magnetic_signed_Laplacian")
    # Compile the actual upstream function node, rather than a reimplementation.
    module = ast.Module(body=[fn], type_ignores=[])
    ast.fix_missing_locations(module)
    ns = {
        "torch": torch, "np": np, "Optional": Optional,
        "remove_self_loops": remove_self_loops, "maybe_num_nodes": maybe_num_nodes,
        "coalesce": coalesce, "scatter": scatter, "scatter_add": scatter_add,
        "add_self_loops": add_self_loops, "to_scipy_sparse_matrix": to_scipy_sparse_matrix,
        "eigsh": eigsh,
    }
    exec(compile(module, f"<{label}:get_magnetic_signed_Laplacian>", "exec"), ns)
    fn = ns["get_magnetic_signed_Laplacian"]
    edge_index = Tensor([[0], [1]])
    edge_weight = Tensor([1.0])
    normal = fn(edge_index, edge_weight, normalization=None, num_nodes=2, q=0.0)
    q0 = 1 / (2 * (edge_weight.data[0] - 0))
    assert q0 == 0.5
    paper_q0 = fn(edge_index, edge_weight, normalization=None, num_nodes=2, q=q0)
    trigger = fn(edge_index, edge_weight, normalization=None, num_nodes=2, q=q0 / 2)
    return {
        "ast_function": fn.__name__,
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "q0": q0, "q0_over_two": q0 / 2,
        "zero_control": {"real": normal[1].tolist(), "imag": normal[2].tolist()},
        "at_paper_q0": {"real": paper_q0[1].tolist(), "imag": paper_q0[2].tolist()},
        "at_half_q0": {"real": trigger[1].tolist(), "imag": trigger[2].tolist()},
        "phase_rad_paper_q0": [2 * math.pi * q0 * 1.0, 2 * math.pi * q0 * -1.0],
        "phase_rad_half_q0": [2 * math.pi * (q0 / 2) * 1.0, 2 * math.pi * (q0 / 2) * -1.0],
    }


def fetch(spec):
    body = urllib.request.urlopen(spec["url"], timeout=30).read()
    got = hashlib.sha256(body).hexdigest()
    if got != spec["sha256"]:
        raise SystemExit(f"SHA mismatch for {spec['commit']}: {got} != {spec['sha256']}")
    return body


def main():
    out = {"method": "AST extract and execute", "commits": {}}
    for label, spec in COMMITS.items():
        out["commits"][label] = {"commit": spec["commit"], **extract_and_run(fetch(spec), label)}
    # Both source versions contain the same phase expression and therefore the
    # same counterexample. q=0 is the normal control. q=0.25 gives +/- pi/2.
    for label, result in out["commits"].items():
        assert result["zero_control"]["imag"][:2] == [0.0, 0.0]
        assert result["at_paper_q0"]["real"][:2] == [0.5, 0.5]
        assert result["phase_rad_half_q0"] == [math.pi / 2, -math.pi / 2]
        paper_ims = result["at_paper_q0"]["imag"][:2]
        assert all(abs(x) < 1e-12 for x in paper_ims), (label, paper_ims)
        ims = result["at_half_q0"]["imag"][:2]
        assert ims == [-0.5, 0.5], (label, ims)
        assert any(x < 0 for x in ims), (label, ims)
    out["conclusion"] = "For the unit edge, q0/2=0.25 preserves direction at +/-pi/2. At q0=0.5 the phases +/-pi coincide after exponentiation."
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
