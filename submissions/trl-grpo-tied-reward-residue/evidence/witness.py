#!/usr/bin/env python3
"""AST witness for the fixed and pre-fix TRL GRPO reward branch.

The script downloads two pinned upstream blobs, checks their SHA-256 values,
extracts the real ``GRPOTrainer._generate_and_score_completions`` branch, and
executes that extracted branch with a pure-Python IEEE-754 float32 tensor stub
(no torch or third-party package, and no artificial error injection).
"""

from __future__ import annotations

import ast
import hashlib
import json
import math
import struct
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "witness-output.txt"
COMMITS = {
    "before": {
        "commit": "d6239edfb39a823e5a7d9ed98fc50dc015e64dcf",
        "sha256": "a7a21b8e4023c9076bddf152221af3d09fa089dadbe15d241e3ee90df0264dfa",
    },
    "after": {
        "commit": "651791eb03249025d946a7a951d9fdc3ece28ec7",
        "sha256": "d7d8c5a0a4ae03a36c96a6cab01e0a21c1f8ad33aeab4d782ed00614edfa477b",
    },
}


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def _map2(data, fn):
    if isinstance(data, list):
        return [_map2(x, fn) for x in data]
    return fn(data)


class FakeTensor:
    """Minimal tensor-like object for the extracted upstream statements."""

    def __init__(self, data, *, bools: bool = False):
        self.data = data if isinstance(data, list) else data
        self.bools = bools

    def __repr__(self):
        return f"FakeTensor({self.data!r})"

    @property
    def ndim(self):
        if not isinstance(self.data, list):
            return 0
        return 1 if not self.data or not isinstance(self.data[0], list) else 2

    def _binary(self, other, fn):
        other_data = other.data if isinstance(other, FakeTensor) else other

        def rec(a, b):
            if isinstance(a, list):
                if isinstance(b, list):
                    if a and not isinstance(a[0], list) and len(b) == 1 and isinstance(b[0], list):
                        return [rec(x, y) for x, y in zip(a, b[0])]
                    if a and not isinstance(a[0], list) and len(b) == 1 and not isinstance(b[0], list):
                        return [rec(x, b[0]) for x in a]
                    if len(a) == len(b):
                        return [rec(x, y) for x, y in zip(a, b)]
                    return [rec(x, b) for x in a]
                return [rec(x, b) for x in a]
            if isinstance(b, list):
                return [rec(a, y) for y in b]
            return fn(a, b)

        return FakeTensor(rec(self.data, other_data))

    def __mul__(self, other):
        return self._binary(other, lambda a, b: f32(a * b))

    __rmul__ = __mul__

    def __add__(self, other):
        return self._binary(other, lambda a, b: f32(a + b))

    __radd__ = __add__

    def __sub__(self, other):
        return self._binary(other, lambda a, b: f32(a - b))

    def __rsub__(self, other):
        return FakeTensor(other)._binary(self, lambda a, b: f32(a - b))

    def __truediv__(self, other):
        return self._binary(other, lambda a, b: f32(a / b))

    def __neg__(self):
        return FakeTensor(_map2(self.data, lambda x: f32(-x)))

    def __pow__(self, power):
        return FakeTensor(_map2(self.data, lambda x: f32(x**power)))

    def __eq__(self, other):
        return self._binary(other, lambda a, b: a == b)

    def __invert__(self):
        return FakeTensor(_map2(self.data, lambda x: not x), bools=True)

    def __and__(self, other):
        return self._binary(other, lambda a, b: bool(a and b))

    def to(self, _device):
        return self

    def unsqueeze(self, dim):
        if dim == 0:
            return FakeTensor([self.data])
        raise NotImplementedError(dim)

    def view(self, *shape):
        flat = [x for row in self.data for x in row] if self.ndim == 2 else list(self.data)
        if len(shape) == 2 and shape[0] == -1:
            n = shape[1]
            return FakeTensor([flat[i : i + n] for i in range(0, len(flat), n)])
        raise NotImplementedError(shape)

    def nansum(self, dim=None):
        if dim == 1:
            return FakeTensor([f32(sum(x for x in row if not math.isnan(x))) for row in self.data])
        return FakeTensor(f32(sum(x for x in self.data if not math.isnan(x))))

    def _reduce(self, dim, fn, default):
        if dim == 1:
            vals = []
            for row in self.data:
                clean = [x for x in row if not math.isnan(x)]
                if any(isinstance(x, list) for x in clean):
                    raise TypeError(f"nested reduce input: {self.data!r}")
                vals.append(fn(clean, default=default))
            return FakeTensor(vals)
        vals = [x for x in self.data if not math.isnan(x)]
        return FakeTensor(fn(vals, default=default))

    def amax(self, dim=None):
        return self._reduce(dim, max, -math.inf)

    def amin(self, dim=None):
        return self._reduce(dim, min, math.inf)

    def masked_fill(self, mask, value):
        md = mask.data if isinstance(mask, FakeTensor) else mask

        def rec(a, m):
            if isinstance(a, list):
                return [rec(x, y) for x, y in zip(a, m)]
            return value if m else a

        return FakeTensor(rec(self.data, md))

    def repeat_interleave(self, repeats, dim=0):
        if dim != 0:
            raise NotImplementedError(dim)
        return FakeTensor([x for x in self.data for _ in range(repeats)])

    def expand_as(self, other):
        if self.ndim == 0:
            return FakeTensor([self.data for _ in other.data])
        return FakeTensor([self.data for _ in other.data]) if self.ndim == 1 and other.ndim == 2 else self

    def numel(self):
        if self.ndim == 2:
            return sum(len(x) for x in self.data)
        return len(self.data) if isinstance(self.data, list) else 1

    def all(self, dim=None):
        if dim == 1:
            return FakeTensor([all(row) for row in self.data], bools=True)
        return FakeTensor(all(self.data), bools=True)

    def isnan(self):
        return FakeTensor(_map2(self.data, lambda v: math.isnan(v)), bools=True)

    def __getitem__(self, key):
        if isinstance(key, FakeTensor):
            key = key.data
        if isinstance(key, list) and all(isinstance(x, bool) for x in key):
            return FakeTensor([x for x, keep in zip(self.data, key) if keep])
        return FakeTensor(self.data[key]) if isinstance(self.data[key], list) else self.data[key]

    def __setitem__(self, key, value):
        if isinstance(key, FakeTensor):
            key = key.data
        if isinstance(key, list) and all(isinstance(x, bool) for x in key):
            for i, keep in enumerate(key):
                if keep:
                    self.data[i] = value
        else:
            self.data[key] = value


class FakeTorch:
    nan = math.nan
    inf = math.inf

    @staticmethod
    def isnan(x):
        return FakeTensor(_map2(x.data, lambda v: math.isnan(v)), bools=True)

    @staticmethod
    def nanmean(x, dim=None, keepdim=False):
        def mean(vals, default=None):
            if not vals:
                return math.nan
            total = f32(0.0)
            for v in vals:
                total = f32(total + v)
            return f32(total / f32(len(vals)))

        out = x._reduce(dim, mean, math.nan)
        if keepdim and dim == 1:
            return FakeTensor([[v] for v in out.data])
        return out

    @staticmethod
    def where(cond, x, y):
        cd = cond.data
        xd = x.data if isinstance(x, FakeTensor) else x
        yd = y.data if isinstance(y, FakeTensor) else y
        return FakeTensor([a if c else b for c, a, b in zip(cd, xd, yd)])

    @staticmethod
    def isclose(x, y):
        xd = x.data if isinstance(x, FakeTensor) else x
        yd = y.data if isinstance(y, FakeTensor) else y
        if isinstance(xd, list):
            return FakeTensor([abs(a - b) <= 1e-5 for a, b in zip(xd, yd)], bools=True)
        return FakeTensor(abs(xd - yd) <= 1e-5, bools=True)

    @staticmethod
    def nan_to_num(x, nan=0.0):
        return FakeTensor(_map2(x.data, lambda v: nan if math.isnan(v) else v))

    @staticmethod
    def zeros_like(x):
        return FakeTensor(_map2(x.data, lambda _v: 0.0))


torch = FakeTorch()


def nanstd(tensor, dim=None, keepdim=False):
    """Pure-stdlib equivalent of the upstream helper used by the branch."""
    mean = torch.nanmean(tensor, dim=dim, keepdim=True)
    variance = torch.nanmean((tensor - mean) ** 2, dim=dim, keepdim=True)
    count = FakeTensor([sum(not math.isnan(v) for v in row) for row in tensor.data]) if dim == 1 else FakeTensor(tensor.numel())
    if dim == 1:
        vals = []
        for c, v in zip(count.data, variance.data):
            if isinstance(v, list):
                v = v[0]
            vals.append(f32(v * (c / (c - 1))) if c > 1 else math.nan)
        std = FakeTensor([f32(math.sqrt(v)) if not math.isnan(v) else math.nan for v in vals])
    else:
        c = count.data
        v = variance.data
        std = FakeTensor(f32(math.sqrt(v * (c / (c - 1)))) if c > 1 else math.nan)
    if keepdim and dim == 1:
        return FakeTensor([[v] for v in std.data])
    return std


def fetch_and_check(name):
    commit = COMMITS[name]["commit"]
    url = f"https://raw.githubusercontent.com/huggingface/trl/{commit}/trl/trainer/grpo_trainer.py"
    data = urllib.request.urlopen(url, timeout=30).read()
    got = hashlib.sha256(data).hexdigest()
    expected = COMMITS[name]["sha256"]
    if got != expected:
        raise SystemExit(f"SHA256 mismatch for {name}: {got} != {expected}")
    return data.decode("utf-8")


def extract_probe(source: str):
    module = ast.parse(source)
    trainer = next(n for n in module.body if isinstance(n, ast.ClassDef) and n.name == "GRPOTrainer")
    method = next(n for n in trainer.body if isinstance(n, ast.FunctionDef) and n.name == "_generate_and_score_completions")
    target = None
    for node in ast.walk(method):
        if isinstance(node, ast.If) and isinstance(node.test, ast.Compare):
            text = ast.unparse(node.test)
            if "self.multi_objective_aggregation == 'sum_then_normalize'" in text:
                target = node
                break
    if target is None:
        raise AssertionError("GRPO sum_then_normalize branch not found")
    body = []
    for stmt in target.body:
        if isinstance(stmt, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "is_std_zero" for t in stmt.targets):
            break
        body.append(stmt)
    fn = ast.FunctionDef(
        name="extracted_branch",
        args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=x) for x in ("self", "rewards_per_func", "num_generations", "device")], vararg=None, kwonlyargs=[], kw_defaults=[], kwarg=None, defaults=[]),
        body=[
            ast.Assign(targets=[ast.Name(id="unscorable_mask", ctx=ast.Store())], value=ast.Call(func=ast.Attribute(value=ast.Name(id="torch", ctx=ast.Load()), attr="isnan", ctx=ast.Load()), args=[ast.Name(id="rewards_per_func", ctx=ast.Load())], keywords=[])),
            ast.Assign(targets=[ast.Name(id="unscorable_mask", ctx=ast.Store())], value=ast.Call(func=ast.Attribute(value=ast.Name(id="unscorable_mask", ctx=ast.Load()), attr="all", ctx=ast.Load()), args=[], keywords=[ast.keyword(arg="dim", value=ast.Constant(value=1))])),
            *body,
            ast.Return(value=ast.Name(id="advantages", ctx=ast.Load())),
        ],
        decorator_list=[],
    )
    ast.fix_missing_locations(fn)
    ns = {"torch": torch, "nanstd": nanstd, "math": math}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "<upstream-ast>", "exec"), ns)
    return ns["extracted_branch"], ast.unparse(target)[:240]


class Args:
    multi_objective_aggregation = "sum_then_normalize"
    scale_rewards = "group"
    reward_weights = FakeTensor([1.0])


class TrainerStub:
    multi_objective_aggregation = "sum_then_normalize"
    scale_rewards = "group"
    reward_weights = FakeTensor([1.0])


def run_case(fn, values, num_generations=None):
    # Upstream ``rewards_per_func`` is (batch * generations, reward_functions).
    rewards = FakeTensor([[f32(v)] for v in values])
    groups = num_generations or len(values)
    out = fn(TrainerStub(), rewards, groups, None)
    return out.data


def main():
    before_source = fetch_and_check("before")
    after_source = fetch_and_check("after")
    before, before_branch = extract_probe(before_source)
    after, after_branch = extract_probe(after_source)
    # The reported residual is conditional on the implementation denominator.
    before_branch_text = ast.unparse(ast.parse(before_source))
    assert ("std_rewards + 1e-4" in before_branch_text or "std_rewards + 0.0001" in before_branch_text)
    assert "torch.nanmean" in before_branch_text

    normal = [1.0, 2.0, 3.0, 4.0]
    tied = [1.2, 1.2, 1.2, 1.2, 1.2, 1.2]
    mixed = tied + [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    result = {
        "before_commit": COMMITS["before"]["commit"],
        "after_commit": COMMITS["after"]["commit"],
        "before_sha256": COMMITS["before"]["sha256"],
        "after_sha256": COMMITS["after"]["sha256"],
        "ast_target": "GRPOTrainer._generate_and_score_completions.sum_then_normalize",
        "condition_checks": {
            "denominator_adds_1e-4": ("std_rewards + 1e-4" in before_branch_text or "std_rewards + 0.0001" in before_branch_text),
            "float32_sequential_mean_stub": True,
            "mixed_batch_group_size": 6,
        },
        "branch_before_prefix": before_branch,
        "branch_after_prefix": after_branch,
        "normal_before": run_case(before, normal),
        "normal_after": run_case(after, normal),
        "tied_before": run_case(before, tied),
        "tied_after": run_case(after, tied),
        "mixed_batch": {
            "group_size": 6,
            "groups": ["constant [1.2]*6", "nonconstant [1,2,3,4,5,6]"],
            "before": run_case(before, mixed, num_generations=6),
            "after": run_case(after, mixed, num_generations=6),
        },
    }
    assert result["condition_checks"]["denominator_adds_1e-4"]
    assert result["condition_checks"]["float32_sequential_mean_stub"]
    assert result["mixed_batch"]["group_size"] == 6
    assert result["normal_before"] == result["normal_after"]
    assert any(abs(x) > 0 for x in result["tied_before"]), result
    assert all(abs(x) == 0 for x in result["tied_after"]), result
    mixed_before = result["mixed_batch"]["before"]
    mixed_after = result["mixed_batch"]["after"]
    assert any(abs(x) > 0 for x in mixed_before[:6]), result
    assert all(abs(x) == 0 for x in mixed_after[:6]), result
    assert mixed_before[6:] == mixed_after[6:], result
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
