#!/usr/bin/env python3
"""Fetch pinned Autoformer code and execute its real classes via AST.
The test double models shape arithmetic and PyTorch-compatible broadcasting with
Python's standard library only. Error text is explicitly simulator-generated.
"""
import ast
import hashlib
import json
import urllib.request

SOURCE_URL = "https://raw.githubusercontent.com/thuml/Autoformer/51c7d416ae120b805fd5beef2f4ccf7de496a6ff/layers/Autoformer_EncDec.py"
SOURCE_SHA256 = "512a01144804da2a64ade5c1e687b624a0257238da18ea02af0720479ea216e2"


class ShapeMismatch(RuntimeError):
    pass


class PoolOutputError(RuntimeError):
    pass


class BroadcastMismatch(RuntimeError):
    pass


def fetch_source():
    request = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "paper-broadside-witness/1"})
    with urllib.request.urlopen(request, timeout=30) as response:
        data = response.read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != SOURCE_SHA256:
        raise RuntimeError(f"source hash mismatch: {digest}")
    return data.decode("utf-8"), digest


def broadcast_shape(left, right):
    """Return the shape PyTorch broadcasting gives to two right-aligned shapes."""
    result = []
    for offset in range(1, max(len(left), len(right)) + 1):
        a = left[-offset] if offset <= len(left) else 1
        b = right[-offset] if offset <= len(right) else 1
        if a == b or a == 1 or b == 1:
            result.append(max(a, b))
        else:
            raise BroadcastMismatch(f"stdlib simulator cannot broadcast {left} and {right}")
    return tuple(reversed(result))


class FakeTensor:
    def __init__(self, shape, label="tensor"):
        self.shape = tuple(shape)
        self.label = label

    def __getitem__(self, key):
        if not isinstance(key, tuple):
            key = (key,)
        key = key + (slice(None),) * (len(self.shape) - len(key))
        out = []
        for size, item in zip(self.shape, key):
            if isinstance(item, int):
                continue
            if isinstance(item, slice):
                start, stop, step = item.indices(size)
                out.append(len(range(start, stop, step)))
            else:
                raise TypeError(item)
        return FakeTensor(out, f"{self.label}[slice]")

    def repeat(self, *repeats):
        if len(repeats) != len(self.shape):
            raise ValueError("repeat rank mismatch")
        return FakeTensor(tuple(a * b for a, b in zip(self.shape, repeats)), f"{self.label}.repeat")

    def cat(self, others, dim):
        shapes = [self.shape] + [item.shape for item in others]
        result = list(self.shape)
        for shape in shapes[1:]:
            for axis, (left, right) in enumerate(zip(result, shape)):
                if axis == dim:
                    continue
                if left != right:
                    raise ShapeMismatch(f"stdlib simulator cat mismatch: {self.shape} and {shape}")
            result[dim] += shape[dim]
        return FakeTensor(result, "cat")

    def permute(self, *order):
        return FakeTensor(tuple(self.shape[i] for i in order), "permute")

    def pool(self, kernel_size, stride):
        length = self.shape[-1]
        output_length = (length - kernel_size) // stride + 1
        if output_length <= 0:
            raise PoolOutputError(
                f"stdlib simulator AvgPool1d output length {output_length} <= 0"
            )
        return FakeTensor(self.shape[:-1] + (output_length,), "avgpool")

    def __sub__(self, other):
        out_shape = broadcast_shape(self.shape, other.shape)
        return FakeTensor(out_shape, "difference")


class FakeModule:
    def __init__(self, *args, **kwargs):
        pass

    def __call__(self, *args, **kwargs):
        return self.forward(*args, **kwargs)


class FakeAvgPool1d(FakeModule):
    def __init__(self, kernel_size, stride, padding=0):
        self.kernel_size = kernel_size
        self.stride = stride
        self.padding = padding

    def __call__(self, x):
        return x.pool(self.kernel_size, self.stride)


class FakeNN:
    Module = FakeModule
    AvgPool1d = FakeAvgPool1d


class FakeTorch:
    @staticmethod
    def cat(items, dim=0):
        return items[0].cat(items[1:], dim)


def execute_upstream_classes(source):
    tree = ast.parse(source, filename="Autoformer_EncDec.py")
    wanted = [
        node for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name in {"moving_avg", "series_decomp"}
    ]
    if [node.name for node in wanted] != ["moving_avg", "series_decomp"]:
        raise RuntimeError("pinned source no longer has the expected classes")
    module = ast.Module(body=wanted, type_ignores=[])
    namespace = {"torch": FakeTorch, "nn": FakeNN}
    exec(compile(module, "Autoformer_EncDec.py", "exec"), namespace)
    return namespace, {node.name: node.lineno for node in wanted}


def run_case(namespace, kernel_size, input_length):
    x = FakeTensor((1, input_length, 1), "input")
    model = namespace["series_decomp"](kernel_size)
    try:
        residual, trend = model.forward(x)
    except PoolOutputError as exc:
        return {
            "input_shape": list(x.shape),
            "kernel_size": kernel_size,
            "status": "pool_error",
            "error_source": "stdlib simulator",
            "error": str(exc),
        }
    except BroadcastMismatch as exc:
        return {
            "input_shape": list(x.shape),
            "kernel_size": kernel_size,
            "status": "shape_mismatch",
            "error_source": "stdlib simulator",
            "error": str(exc),
        }
    status = "ok"
    if trend.shape != x.shape:
        status = "broadcast_ok_length_mismatch"
    return {
        "input_shape": list(x.shape),
        "kernel_size": kernel_size,
        "status": status,
        "residual_shape": list(residual.shape),
        "trend_shape": list(trend.shape),
        "broadcast_rule": "right-aligned PyTorch-compatible dimensions",
    }


def main():
    source, digest = fetch_source()
    namespace, lines = execute_upstream_classes(source)
    cases = [
        run_case(namespace, 20, 1),
        run_case(namespace, 20, 2),
        run_case(namespace, 20, 3),
        run_case(namespace, 20, 96),
        run_case(namespace, 25, 96),
    ]
    report = {
        "source_url": SOURCE_URL,
        "source_sha256": digest,
        "ast_classes": lines,
        "cases": cases,
        "shape_reason": {
            "even_20": "p=floor((20-1)/2)=9; N=L+18; AvgPool1d output=N-20+1=L-1",
            "odd_25": "p=floor((25-1)/2)=12; N=L+24; AvgPool1d output=N-25+1=L",
            "boundary_interpretation": {
                "L=1": "pooling output length is 0, so the stdlib simulator rejects the pool stage",
                "L=2": "trend length is 1 and (1,2,1)-(1,1,1) broadcasts, but trend length is not L",
                "L>=3": "trend length is L-1 and subtraction is not broadcast-compatible",
            },
        },
        "simulator_scope": "Shape-only standard-library model. Error strings are simulator output, not captured PyTorch logs.",
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
