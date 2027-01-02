#!/usr/bin/env python3
"""Standard-library witness for the Lion PyTorch API defect.

Fetches the two fixed upstream revisions, verifies SHA-256, parses the actual
source with AST, and executes Lion.step with a tiny torch API double.  The
runtime double models the documented Tensor.add_ signature: ``other`` and
keyword-only ``alpha``.  It raises the same TypeError class that a real
PyTorch call raises when an unsupported ``inplace`` keyword is supplied.
"""
from __future__ import annotations

import argparse
import ast
import collections
import hashlib
import sys
import types
import urllib.request
from pathlib import Path

BAD_COMMIT = "c7392f2bab3165244d1c565b66409fa11fa82367"
GOOD_COMMIT = "b21d6ced9bc9b748e1c8ab9fdebf2c44c57e63ae"
BAD_SHA256 = "4a318e83db53703a9dfd2a446b931c3eba6eee7561d98d48e6b1901909aa5bde"
GOOD_SHA256 = "5ea5d205df80a0cf5f4794e50e3ffe27628e036c4d37664554a424f7b186f9fb"
BASE_URL = "https://raw.githubusercontent.com/google/automl/{}/lion/lion_pytorch.py"


class FakeTensor:
    def __init__(self, value=0.0, grad=None):
        self.value = float(value)
        self.grad = grad
        self.data = self

    def __mul__(self, other):
        return FakeTensor(self.value * float(other))

    def __rmul__(self, other):
        return self.__mul__(other)

    def __add__(self, other):
        other_value = other.value if isinstance(other, FakeTensor) else other
        return FakeTensor(self.value + float(other_value))

    def __radd__(self, other):
        return self.__add__(other)

    def mul_(self, factor):
        self.value *= float(factor)
        return self

    def add_(self, other, *, alpha=1):
        other_value = other.value if isinstance(other, FakeTensor) else other
        self.value += float(alpha) * float(other_value)
        return self

    def sign_(self):
        self.value = 1.0 if self.value > 0 else (-1.0 if self.value < 0 else 0.0)
        return self


class FakeParameter(FakeTensor):
    def __init__(self, value=1.0, grad_value=1.0):
        super().__init__(value)
        self.grad = FakeTensor(grad_value)


class FakeOptimizer:
    def __init__(self, params, defaults):
        self.param_groups = [{**defaults, "params": list(params)}]
        self.state = collections.defaultdict(dict)


class _NoGrad:
    def __call__(self, function):
        return function

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def install_torch_double():
    torch_module = types.ModuleType("torch")
    optim_module = types.ModuleType("torch.optim")
    optimizer_module = types.ModuleType("torch.optim.optimizer")
    torch_module.no_grad = lambda: _NoGrad()
    torch_module.enable_grad = lambda: _NoGrad()
    torch_module.sign = lambda tensor: FakeTensor(
        1.0 if tensor.value > 0 else (-1.0 if tensor.value < 0 else 0.0))
    torch_module.zeros_like = lambda parameter: FakeTensor(0.0)
    optimizer_module.Optimizer = FakeOptimizer
    optim_module.optimizer = optimizer_module
    torch_module.optim = optim_module
    sys.modules["torch"] = torch_module
    sys.modules["torch.optim"] = optim_module
    sys.modules["torch.optim.optimizer"] = optimizer_module


def fetch_source(commit: str, expected_sha: str, local_path: Path | None) -> tuple[str, str]:
    if local_path is not None and commit == BAD_COMMIT:
        path = local_path
        if path.is_dir():
            path = path / "lion" / "lion_pytorch.py"
        raw = path.read_bytes()
        origin = "local"
    else:
        with urllib.request.urlopen(BASE_URL.format(commit), timeout=30) as response:
            raw = response.read()
        origin = "online"
    digest = hashlib.sha256(raw).hexdigest()
    if digest != expected_sha:
        raise SystemExit(f"SHA-256 mismatch for {commit}: {digest}")
    return raw.decode("utf-8"), origin


def add_call_info(source: str) -> tuple[int, bool]:
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr != "add_":
                continue
            inplace = any(
                kw.arg == "inplace"
                and isinstance(kw.value, ast.Constant)
                and kw.value.value is True
                for kw in node.keywords
            )
            return node.lineno, inplace
    raise AssertionError("Lion.step add_ call not found")


def keyword_control(source):
    tree = ast.parse(source)
    call, = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
             and n.lineno == 81 and isinstance(n.func, ast.Attribute) and n.func.attr == "add_"]
    assert ast.unparse(call.args[0]) == "torch.sign(update)"
    keyword, = [kw for kw in call.keywords if kw.arg == "inplace"]
    assert ast.literal_eval(keyword.value) is True
    call.keywords.remove(keyword)
    return tree


def run_step(source: str | ast.Module) -> str:
    install_torch_double()
    namespace = {"__name__": "lion_pytorch_witness"}
    exec(compile(source, "lion_pytorch.py", "exec"), namespace, namespace)
    optimizer_class = namespace["Lion"]
    parameter = FakeParameter()
    optimizer = optimizer_class([parameter], lr=0.1, weight_decay=0.0)
    try:
        optimizer.step()
    except TypeError as exc:
        return f"TypeError: {exc}"
    assert parameter.value == 0.9
    return "ok"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--repo-path",
        help="Optional checkout or lion_pytorch.py path for the bad revision.",
    )
    args = parser.parse_args()
    local_path = Path(args.repo_path) if args.repo_path else None
    bad, bad_origin = fetch_source(BAD_COMMIT, BAD_SHA256, local_path)
    good, good_origin = fetch_source(GOOD_COMMIT, GOOD_SHA256, None)
    bad_line, bad_inplace = add_call_info(bad)
    good_line, good_inplace = add_call_info(good)
    if not bad_inplace:
        raise SystemExit("bad revision no longer contains inplace=True")
    if good_inplace:
        raise SystemExit("fix revision still contains inplace=True")
    bad_runtime = run_step(bad)
    good_runtime = run_step(good)
    control = run_step(keyword_control(bad))
    assert control == "ok" and bad_line == good_line == 81
    if not (bad_runtime.startswith("TypeError: FakeTensor.add_") and "inplace" in bad_runtime):
        raise SystemExit(f"bad revision did not fail: {bad_runtime}")
    if good_runtime != "ok":
        raise SystemExit(f"fix revision failed: {good_runtime}")
    print("Lion.step with FakeTensor (no PyTorch runtime)")
    print(f"bad revision={BAD_COMMIT} source={bad_origin} sha256={BAD_SHA256}")
    print(f"bad AST line={bad_line} inplace=True")
    print(f"bad runtime={bad_runtime}")
    print(f"control: remove only inplace=True, retain torch.sign(update), runtime={control}, parameter=0.9")
    print(f"fix revision={GOOD_COMMIT} source={good_origin} sha256={GOOD_SHA256}")
    print(f"fix AST line={good_line} inplace={good_inplace}")
    print(f"fix runtime={good_runtime}")
    print("paper algorithm check=Program 1 uses sign(update), then adds weight decay and scales by lr")
    print("verdict=with FakeTensor and a gradient, first Lion.step call is blocked by an unsupported Tensor.add_ keyword in bad revision")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
