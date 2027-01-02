#!/usr/bin/env python3
"""Stdlib-only AST execution witness for OpenRLHF masked-NaN PolicyLoss bug."""
import ast
import hashlib
import json
import math
import io
from contextlib import redirect_stdout
from pathlib import Path
import types
import urllib.request
from typing import Optional, Tuple

BASE_LOSS_URL = (
    "https://raw.githubusercontent.com/OpenRLHF/OpenRLHF/"
    "c3188af37cec984614aaa38906e71fa2fc57b079/openrlhf/models/loss.py"
)
BASE_LOSS_SHA256 = "9fb33b3112233908bb66b89e8f8800ca97e80efdeeb86c3887f5ccfb22eddbe0"

BASE_UTILS_URL = (
    "https://raw.githubusercontent.com/OpenRLHF/OpenRLHF/"
    "c3188af37cec984614aaa38906e71fa2fc57b079/openrlhf/models/utils.py"
)
BASE_UTILS_SHA256 = "adb6d37458d7aeb6df0645acb632c175d47f2da6040136a597f52687f083be0b"

FIXED_LOSS_URL = (
    "https://raw.githubusercontent.com/OpenRLHF/OpenRLHF/"
    "483f582c9baffe35986b6f3c55ff91030e2a71ce/openrlhf/models/loss.py"
)
FIXED_LOSS_SHA256 = "1df94322283284273545fd083b0244fa771179cac6e459c6e7364b29e62536b3"


def fetch_verified(url: str, expected_sha256: str) -> Tuple[str, str]:
    with urllib.request.urlopen(url, timeout=30) as response:
        body = response.read()
        status = getattr(response, "status", 200)
    digest = hashlib.sha256(body).hexdigest()
    if status != 200:
        raise RuntimeError(f"HTTP status {status} for {url}")
    if digest != expected_sha256:
        raise RuntimeError(f"SHA-256 mismatch for {url}: got {digest}, expected {expected_sha256}")
    return body.decode("utf-8"), digest


def _as_list(val, n):
    if isinstance(val, _Tensor):
        return val.data
    return [val] * n


class _Tensor:
    """Minimal 1D tensor stub mirroring PyTorch IEEE-754 elementwise semantics."""

    def __init__(self, data):
        self.data = list(data)

    def _binop(self, other, fn):
        rhs = _as_list(other, len(self.data))
        return _Tensor([fn(a, b) for a, b in zip(self.data, rhs)])

    def __sub__(self, other):
        return self._binop(other, lambda a, b: a - b)

    def __mul__(self, other):
        return self._binop(other, lambda a, b: a * b)

    def __rmul__(self, other):
        return self.__mul__(other)

    def __truediv__(self, other):
        return self._binop(other, lambda a, b: a / b)

    def __neg__(self):
        return _Tensor([-x for x in self.data])

    def __invert__(self):
        return _Tensor([not x for x in self.data])

    def clamp(self, min=None, max=None):
        out = []
        for x in self.data:
            if math.isnan(x):
                out.append(x)
            else:
                v = x
                if min is not None and v < min:
                    v = min
                if max is not None and v > max:
                    v = max
                out.append(v)
        return _Tensor(out)

    def exp(self):
        return _Tensor([math.nan if math.isnan(x) else math.exp(x) for x in self.data])

    def sum(self, dim=None):
        return _Scalar(sum(self.data))

    def mean(self, dim=None):
        return _Scalar(sum(self.data) / len(self.data))

    def detach(self):
        return _Tensor(self.data)

    def float(self):
        return _Tensor([float(x) for x in self.data])

    def bool(self):
        return _Tensor([bool(x) for x in self.data])

    def masked_fill(self, mask, value):
        return _Tensor([value if m else x for x, m in zip(self.data, mask.data)])


class _Scalar:
    """Minimal 0D scalar tensor stub."""

    def __init__(self, value):
        self.value = float(value)

    def __truediv__(self, other):
        rhs = other.value if isinstance(other, _Scalar) else float(other)
        return _Scalar(self.value / rhs)

    def __mul__(self, other):
        rhs = other.value if isinstance(other, _Scalar) else float(other)
        return _Scalar(self.value * rhs)

    def item(self):
        return self.value


def _make_torch_stub():
    torch_mod = types.ModuleType("torch")
    nn_mod = types.ModuleType("torch.nn")

    class Module:
        def __init__(self):
            pass

    nn_mod.Module = Module
    torch_mod.nn = nn_mod
    torch_mod.Tensor = _Tensor

    def t_min(a: _Tensor, b: _Tensor) -> _Tensor:
        out = []
        for x, y in zip(a.data, b.data):
            if math.isnan(x) or math.isnan(y):
                out.append(math.nan)
            else:
                out.append(x if x < y else y)
        return _Tensor(out)

    def t_lt(a: _Tensor, b: _Tensor) -> _Tensor:
        return _Tensor([x < y for x, y in zip(a.data, b.data)])

    def t_ones_like(a: _Tensor) -> _Tensor:
        return _Tensor([1.0 for _ in a.data])

    torch_mod.min = t_min
    torch_mod.lt = t_lt
    torch_mod.ones_like = t_ones_like
    return torch_mod


def load_upstream_symbols(loss_src: str, utils_src: str, symbol_names):
    torch_mod = _make_torch_stub()
    ns = {
        "torch": torch_mod,
        "nn": torch_mod.nn,
        "Optional": Optional,
        "Tuple": Tuple,
    }
    utils_tree = ast.parse(utils_src, filename="utils.py")
    mm_node = next(
        n for n in utils_tree.body if isinstance(n, ast.FunctionDef) and n.name == "masked_mean"
    )
    exec(compile(ast.Module(body=[mm_node], type_ignores=[]), "utils.py", "exec"), ns)

    loss_tree = ast.parse(loss_src, filename="loss.py")
    extracted = []
    locators = {"masked_mean_lines": [mm_node.lineno, mm_node.end_lineno]}
    for node in loss_tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in symbol_names:
            extracted.append(node)
            locators[f"{node.name}_lines"] = [node.lineno, node.end_lineno]
            if isinstance(node, ast.ClassDef) and node.name == "PolicyLoss":
                fwd = next(c for c in node.body if isinstance(c, ast.FunctionDef) and c.name == "forward")
                locators["PolicyLoss.forward_lines"] = [fwd.lineno, fwd.end_lineno]
                ratio_assign = next(
                    a for a in ast.walk(fwd)
                    if isinstance(a, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == "raw_policy_log_ratio" for t in a.targets)
                )
                locators["raw_policy_log_ratio_line"] = ratio_assign.lineno
    exec(compile(ast.Module(body=extracted, type_ignores=[]), "loss.py", "exec"), ns)
    return ns, locators


def run_case(policy_loss_cls, old_log_probs_vals, batch_num_tokens=None):
    loss_fn = policy_loss_cls()
    loss, clip_ratio, ppo_kl, vllm_kl = loss_fn.forward(
        log_probs=_Tensor([0.0, 0.0]),
        old_log_probs=_Tensor(old_log_probs_vals),
        advantages=_Tensor([1.0, 1.0]),
        action_mask=_Tensor([1.0, 0.0]),
        batch_num_tokens=batch_num_tokens,
    )
    lv = loss.item()
    cv = clip_ratio.item()
    kv = ppo_kl.item()
    return {
        "loss": "nan" if math.isnan(lv) else lv,
        "loss_isfinite": math.isfinite(lv),
        "clip_ratio": "nan" if math.isnan(cv) else cv,
        "ppo_kl": "nan" if math.isnan(kv) else kv,
        "ppo_kl_isfinite": math.isfinite(kv),
        "vllm_kl": vllm_kl,
    }


def main():
    base_loss_src, base_loss_sha = fetch_verified(BASE_LOSS_URL, BASE_LOSS_SHA256)
    base_utils_src, base_utils_sha = fetch_verified(BASE_UTILS_URL, BASE_UTILS_SHA256)
    fixed_loss_src, fixed_loss_sha = fetch_verified(FIXED_LOSS_URL, FIXED_LOSS_SHA256)

    base_ns, base_loc = load_upstream_symbols(
        base_loss_src, base_utils_src, {"aggregate_loss", "PolicyLoss"}
    )
    fixed_ns, fixed_loc = load_upstream_symbols(
        fixed_loss_src, base_utils_src, {"_zero_masked_values", "aggregate_loss", "PolicyLoss"}
    )

    unpatched_control = run_case(base_ns["PolicyLoss"], [0.0, 0.0])
    unpatched_default = run_case(base_ns["PolicyLoss"], [0.0, math.nan], batch_num_tokens=None)
    unpatched_batch_tokens = run_case(base_ns["PolicyLoss"], [0.0, math.nan], batch_num_tokens=1.0)
    fixed_default = run_case(fixed_ns["PolicyLoss"], [0.0, math.nan], batch_num_tokens=None)
    fixed_batch_tokens = run_case(fixed_ns["PolicyLoss"], [0.0, math.nan], batch_num_tokens=1.0)
    repeats = [
        run_case(base_ns["PolicyLoss"], [0.0, math.nan], batch_num_tokens=None)
        for _ in range(3)
    ]

    assert unpatched_control["loss_isfinite"] and unpatched_control["loss"] == -1.0
    assert not unpatched_default["loss_isfinite"] and not unpatched_default["ppo_kl_isfinite"]
    assert not unpatched_batch_tokens["loss_isfinite"] and not unpatched_batch_tokens["ppo_kl_isfinite"]
    assert fixed_default["loss_isfinite"] and fixed_default["loss"] == -1.0 and fixed_default["ppo_kl"] == 0.0
    assert fixed_batch_tokens["loss_isfinite"] and fixed_batch_tokens["loss"] == -1.0

    output = {
        "sources": {
            "baseline_loss_url": BASE_LOSS_URL,
            "baseline_loss_sha256": base_loss_sha,
            "baseline_utils_url": BASE_UTILS_URL,
            "baseline_utils_sha256": base_utils_sha,
            "pr1240_loss_url": FIXED_LOSS_URL,
            "pr1240_loss_sha256": fixed_loss_sha,
        },
        "ast_locators": {
            "baseline": base_loc,
            "pr1240_fix": fixed_loc,
        },
        "input": {
            "log_probs": [0.0, 0.0],
            "old_log_probs_control": [0.0, 0.0],
            "old_log_probs_counterexample": [0.0, "nan"],
            "advantages": [1.0, 1.0],
            "action_mask": [1.0, 0.0],
        },
        "baseline_finite_control": unpatched_control,
        "baseline_masked_nan_default": unpatched_default,
        "baseline_masked_nan_batch_num_tokens": unpatched_batch_tokens,
        "pr1240_masked_nan_default": fixed_default,
        "pr1240_masked_nan_batch_num_tokens": fixed_batch_tokens,
        "baseline_repeat_runs": [
            {"loss_isfinite": r["loss_isfinite"], "ppo_kl_isfinite": r["ppo_kl_isfinite"]}
            for r in repeats
        ],
    }
    print(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        main()
    rendered = buffer.getvalue()
    Path(__file__).with_name("witness-output.txt").write_text(rendered, encoding="utf-8")
    print(rendered, end="")
