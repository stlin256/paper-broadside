#!/usr/bin/env python3
"""Pure-stdlib witness for the fixed Graph WaveNet source commit.

It fetches model.py, checks its digest, AST-extracts gwnet, then executes the
class with a small shape-and-channel stand-in for the PyTorch operators. No
weights, randomness, filesystem paths, or third-party modules are used.
"""
import ast
import hashlib
import json
import urllib.request

SOURCE_URL = (
    "https://raw.githubusercontent.com/nnzhan/Graph-WaveNet/"
    "6b162e80c59a1d494809252eca055cff93dc66b1/model.py"
)
EXPECTED_SHA256 = "f357319260657716c18916d691d31179e2380dcb882b9c41556c9a55912f1059"


class FakeTensor:
    def __init__(self, shape):
        self.shape = tuple(shape)

    def size(self, dim=None):
        return self.shape if dim is None else self.shape[dim]

    def __getitem__(self, key):
        if isinstance(key, tuple):
            shape = list(self.shape)
            for i, part in enumerate(key):
                if isinstance(part, int):
                    shape[i] = None
            shape = tuple(s for s in shape if s is not None)
            return FakeTensor(shape)
        return self

    def __add__(self, other):
        return self

    def __mul__(self, other):
        return self

    def __repr__(self):
        return "FakeTensor(shape=%r)" % (self.shape,)


class Module:
    def __init__(self):
        pass


class ModuleList(list):
    pass


class Parameter:
    def __init__(self, value, requires_grad=True):
        self.value = value
        self.requires_grad = requires_grad

    def to(self, device):
        return self


class Conv2d(Module):
    def __init__(self, in_channels, out_channels, kernel_size, dilation=1, **kwargs):
        self.in_channels = in_channels
        self.out_channels = out_channels
        self.kernel_size = tuple(kernel_size) if isinstance(kernel_size, (tuple, list)) else (kernel_size, kernel_size)
        self.dilation = dilation

    def __call__(self, x):
        if len(x.shape) != 4:
            raise RuntimeError("Conv2d expected rank 4 (N,C,H,W), got rank %d" % len(x.shape))
        b, c, nodes, length = x.shape
        if c != self.in_channels:
            raise RuntimeError(
                "Conv2d expected %d input channels, got %d" % (self.in_channels, c)
            )
        temporal = length - self.dilation * (self.kernel_size[1] - 1)
        if temporal <= 0:
            raise RuntimeError("Conv2d temporal output is non-positive")
        return FakeTensor((b, self.out_channels, nodes, temporal))


class Conv1d(Module):
    def __init__(self, in_channels, out_channels, kernel_size, dilation=1, **kwargs):
        self.in_channels = in_channels
        self.out_channels = out_channels
        self.kernel_size = (kernel_size,) if isinstance(kernel_size, int) else tuple(kernel_size)
        self.dilation = dilation

    def __call__(self, x):
        if len(x.shape) != 3:
            raise RuntimeError("Conv1d expected rank 3 (N,C,L), got rank %d" % len(x.shape))
        b, c, length = x.shape
        if c != self.in_channels:
            raise RuntimeError(
                "Conv1d expected %d input channels, got %d" % (self.in_channels, c)
            )
        out_len = length - self.dilation * (self.kernel_size[0] - 1)
        if out_len <= 0:
            raise RuntimeError("Conv1d temporal output is non-positive")
        return FakeTensor((b, self.out_channels, out_len))


class BatchNorm2d(Module):
    def __init__(self, channels):
        self.channels = channels


class Functional:
    @staticmethod
    def pad(x, padding, *args, **kwargs):
        left, right, top, bottom = padding
        return FakeTensor((x.shape[0], x.shape[1], x.shape[2] + top + bottom, x.shape[3] + left + right))

    @staticmethod
    def relu(x):
        return x

    @staticmethod
    def dropout(x, *args, **kwargs):
        return x


class NN:
    Module = Module
    ModuleList = ModuleList
    Parameter = Parameter
    Conv1d = Conv1d
    Conv2d = Conv2d
    BatchNorm2d = BatchNorm2d
    functional = Functional


class Torch:
    @staticmethod
    def tanh(x):
        return x

    @staticmethod
    def sigmoid(x):
        return x

    @staticmethod
    def randn(*shape):
        return FakeTensor(shape)


class F:
    @staticmethod
    def relu(x):
        return x

    @staticmethod
    def softmax(x, *args, **kwargs):
        return x


def extract_gwnet(source):
    tree = ast.parse(source, filename="model.py")
    target = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "gwnet")
    module = ast.Module(body=[target], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"nn": NN(), "torch": Torch(), "F": F()}
    exec(compile(module, "model.py", "exec"), namespace)
    return namespace["gwnet"]


def main():
    with urllib.request.urlopen(SOURCE_URL, timeout=30) as response:
        raw = response.read()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise RuntimeError(f"source SHA-256 mismatch: {digest}")
    gwnet = extract_gwnet(raw.decode("utf-8"))

    model = gwnet(
        device="cpu",
        num_nodes=3,
        dropout=0.0,
        supports=None,
        gcn_bool=False,
        addaptadj=False,
        in_dim=2,
        out_dim=12,
        residual_channels=4,
        dilation_channels=4,
        skip_channels=4,
        end_channels=4,
        kernel_size=2,
        blocks=1,
        layers=1,
    )
    x4 = FakeTensor((1, 2, 3, 8))

    # Channel check sanity: filter_convs[0] expects 4 channels, so direct x4 (2 channels) must fail.
    try:
        model.filter_convs[0](x4)
    except RuntimeError as exc:
        direct_x4_check = {"status": "rejected_channel_mismatch", "exception": type(exc).__name__, "message": str(exc)}
    else:
        raise AssertionError("filter_convs[0](x4) should fail channel check")

    # Follow model.py L147-L175: project x4 via start_conv to z=(1,4,3,8), then test filter vs gate.
    z = model.start_conv(x4)
    assert z.shape == (1, 4, 3, 8), z.shape
    filter_on_z = model.filter_convs[0](z)
    assert filter_on_z.shape == (1, 4, 3, 7), filter_on_z.shape

    try:
        model.gate_convs[0](z)
    except RuntimeError as exc:
        gate_on_z = {"status": "triggered_counterexample", "exception": type(exc).__name__, "message": str(exc)}
    else:
        raise AssertionError("gate_convs[0](z) should reject 4D tensor")

    # Standalone API controls matching documented contracts.
    conv1d_control = Conv1d(2, 4, 2)(FakeTensor((1, 2, 8)))
    conv2d_control = Conv2d(2, 4, (1, 2))(x4)
    assert conv1d_control.shape == (1, 4, 7)
    assert conv2d_control.shape == (1, 4, 3, 7)

    result = {
        "source_url": SOURCE_URL,
        "source_sha256": digest,
        "ast_target": "gwnet",
        "input_shape": list(x4.shape),
        "start_conv_z_shape": list(z.shape),
        "direct_filter_on_raw_x4_channel_check": direct_x4_check,
        "filter_conv2d_on_z_control": {"status": "ok", "shape": list(filter_on_z.shape)},
        "gate_conv1d_on_z": gate_on_z,
        "conv1d_rank3_control": {"status": "ok", "shape": list(conv1d_control.shape)},
        "conv2d_rank4_control": {"status": "ok", "shape": list(conv2d_control.shape)},
    }
    try:
        model.forward(x4)
    except Exception as exc:
        result["upstream_forward"] = {
            "status": "triggered_counterexample",
            "exception": type(exc).__name__,
            "message": str(exc),
        }
    else:
        raise AssertionError("model.forward(x4) unexpectedly succeeded")
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
