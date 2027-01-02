#!/usr/bin/env python3
"""Pure-stdlib witness for FEDformer Fourier head mismatch.

The script downloads the pinned upstream file, checks its SHA-256, extracts the
upstream helper and classes with ``ast``, then executes the original class
methods against a shape-only torch/nn stub.  The stub has no model logic and
only records the tensor shapes needed to reach the upstream einsum.
"""
from __future__ import annotations

import ast
import hashlib
import io
import json
import urllib.request


SOURCE_URL = (
    "https://raw.githubusercontent.com/MAZiqing/FEDformer/"
    "c0f6b972def125691434d62be1ecadf710ae921a/layers/FourierCorrelation.py"
)
EXPECTED_SHA256 = "049283552e58413685a90867a3d67428434248238b0e1fc41f46380b68d43102"


class ShapeTensor:
    """A minimal tensor-shaped value used only by the executed upstream code."""

    def __init__(self, shape, name="tensor"):
        self._shape = tuple(int(x) for x in shape)
        self.name = name

    @property
    def shape(self):
        return self._shape

    @property
    def device(self):
        return "cpu"

    def size(self, dim=None):
        return self._shape if dim is None else self._shape[dim]

    def permute(self, *dims):
        return ShapeTensor(tuple(self._shape[i] for i in dims), "permute")

    def tanh(self):
        return self

    def contiguous(self):
        return self

    def __mul__(self, other):
        return self

    def __rmul__(self, other):
        return self

    def __truediv__(self, other):
        return self

    def __getitem__(self, key):
        if not isinstance(key, tuple):
            key = (key,)
        dims = list(self._shape)
        out = []
        for i, dim in enumerate(dims):
            item = key[i] if i < len(key) else slice(None)
            if isinstance(item, int):
                continue
            if isinstance(item, slice):
                start, stop, step = item.indices(dim)
                out.append(max(0, (stop - start + (step - 1)) // step))
            else:
                out.append(dim)
        return ShapeTensor(out, "slice")

    def __setitem__(self, key, value):
        # Assignment is irrelevant to the shape witness.  The upstream loop
        # still reaches this operation after the critical einsum succeeds.
        return None


class FakeParameter:
    def __init__(self, value):
        self.value = value

    @property
    def shape(self):
        return self.value.shape

    def __getitem__(self, key):
        return self.value[key]


class FakeModule:
    def __init__(self):
        pass


class FakeNN:
    Module = FakeModule

    @staticmethod
    def Parameter(value):
        return FakeParameter(value)


class FakeFFT:
    @staticmethod
    def rfft(x, dim=-1):
        shape = list(x.shape)
        n = shape[dim]
        shape[dim] = n // 2 + 1
        return ShapeTensor(shape, "rfft")

    @staticmethod
    def irfft(x, n):
        shape = list(x.shape)
        shape[-1] = n
        return ShapeTensor(shape, "irfft")


class FakeTorch:
    cfloat = "complex64"
    fft = FakeFFT()

    @staticmethod
    def rand(*args, **kwargs):
        return ShapeTensor(args, "rand")

    @staticmethod
    def zeros(*args, **kwargs):
        shape = args[0] if len(args) == 1 and isinstance(args[0], (tuple, list)) else args
        return ShapeTensor(shape, "zeros")

    @staticmethod
    def einsum(spec, left, right):
        if spec == "bhi,hio->bho":
            if left.shape[1] != right.shape[0]:
                raise ValueError(
                    "einsum head mismatch: q has H={} but weights have H={}"
                    .format(left.shape[1], right.shape[0])
                )
            if left.shape[2] != right.shape[1]:
                raise ValueError(
                    "einsum channel mismatch: q has E={} but weights expect E={}"
                    .format(left.shape[2], right.shape[1])
                )
            return ShapeTensor((left.shape[0], left.shape[1], right.shape[2]), "einsum")
        raise AssertionError("unexpected einsum in witness: " + spec)


class FakeRandom:
    @staticmethod
    def shuffle(values):
        return None


class FakeNP:
    random = FakeRandom()


def fetch_source():
    with urllib.request.urlopen(SOURCE_URL, timeout=30) as response:
        data = response.read()
    actual = hashlib.sha256(data).hexdigest()
    if actual != EXPECTED_SHA256:
        raise RuntimeError("pinned source hash mismatch: {}".format(actual))
    return data.decode("utf-8")


def extract_upstream(source):
    tree = ast.parse(source, filename="FourierCorrelation.py")
    wanted = {"get_frequency_modes", "FourierBlock", "FourierCrossAttention"}
    nodes = [n for n in tree.body if getattr(n, "name", None) in wanted]
    if {getattr(n, "name", None) for n in nodes} != wanted:
        raise AssertionError("failed to extract all pinned upstream targets")
    namespace = {"torch": FakeTorch, "nn": FakeNN, "np": FakeNP}
    code = compile(ast.Module(body=nodes, type_ignores=[]), "FourierCorrelation.py", "exec")
    exec(code, namespace, namespace)
    return namespace


def run_case(namespace, d_model, n_heads, seq_len=8, modes=2):
    block = namespace["FourierBlock"](
        in_channels=d_model,
        out_channels=d_model,
        seq_len=seq_len,
        modes=modes,
        mode_select_method="lowest",
    )
    q = ShapeTensor((1, seq_len, n_heads, d_model // n_heads), "q")
    record = {
        "d_model": d_model,
        "n_heads": n_heads,
        "q_shape": q.shape,
        "weights_shape": block.weights1.shape,
        "expected_weights_shape": (n_heads, d_model // n_heads, d_model // n_heads, modes),
    }
    try:
        block.forward(q, q, q, None)
        record["forward"] = "ok"
    except Exception as exc:  # the trigger is an expected shape error
        record["forward"] = type(exc).__name__ + ": " + str(exc)
    return record


def main():
    source = fetch_source()
    namespace = extract_upstream(source)
    normal = run_case(namespace, d_model=16, n_heads=8)
    trigger = run_case(namespace, d_model=12, n_heads=6)
    cross = namespace["FourierCrossAttention"](12, 12, 8, 8, modes=2, mode_select_method="lowest")
    result = {
        "source_url": SOURCE_URL,
        "source_sha256": EXPECTED_SHA256,
        "ast_targets_executed": ["get_frequency_modes", "FourierBlock", "FourierCrossAttention"],
        "normal_8_head": normal,
        "trigger_6_head": trigger,
        "cross_attention_weights_shape_for_d_model_12": cross.weights1.shape,
        "cross_attention_expected_shape_if_6_heads": (6, 2, 2, 2),
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
