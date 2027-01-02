#!/usr/bin/env python3
"""Pure-stdlib AST witness for the OFT Conv2d input-folding defect."""
import ast
import hashlib
import math
import urllib.request

BEFORE_URL = (
    "https://raw.githubusercontent.com/huggingface/peft/"
    "2f01ee6681b164efa52d8be7d21831eb3e113cbe/src/peft/tuners/oft/layer.py"
)
AFTER_URL = (
    "https://raw.githubusercontent.com/huggingface/peft/"
    "3e8f605975c56dd0dba6c3ed85563458e8c4c5e0/src/peft/tuners/oft/layer.py"
)
EXPECTED_SHA256 = {
    BEFORE_URL: "fd8bc18ff72555430d3115cd963a121d523217461ae71b4356bf9f4e9c9f3c23",
    AFTER_URL: "c4adeb36346507b5307521a36c09836c05fb00aed3a2b478af6f5bf7871382ac",
}


class TinyTensor:
    """Small row-major tensor sufficient for the extracted upstream paths."""

    def __init__(self, data, shape=None, dtype="float64"):
        if shape is None:
            shape, flat = self._infer(data)
        else:
            flat = list(data)
        self.data = [float(value) for value in flat]
        self._shape = tuple(shape)
        self.dtype = dtype
        self.device = "cpu"

    @staticmethod
    def _infer(value):
        if isinstance(value, (int, float)):
            return (), [value]
        value = list(value)
        if not value:
            return (0,), []
        subshape, flat = TinyTensor._infer(value[0])
        output = []
        for item in value:
            item_shape, item_flat = TinyTensor._infer(item)
            if item_shape != subshape:
                raise ValueError("ragged tensor")
            output.extend(item_flat)
        return (len(value),) + subshape, output

    @property
    def shape(self):
        return self._shape

    @staticmethod
    def _unravel(index, shape):
        output = [0] * len(shape)
        for position in range(len(shape) - 1, -1, -1):
            output[position] = index % shape[position]
            index //= shape[position]
        return output

    @staticmethod
    def _ravel(index, shape):
        output = 0
        for position, value in enumerate(index):
            output = output * shape[position] + value
        return output

    def _at(self, index):
        return self.data[self._ravel(index, self._shape)]

    def _new_from_map(self, shape, function):
        return TinyTensor(
            [function(self._unravel(i, shape)) for i in range(math.prod(shape))],
            shape,
            self.dtype,
        )

    def to(self, dtype):
        return TinyTensor(self.data, self._shape, getattr(dtype, "dtype", dtype))

    def reshape(self, *shape):
        if len(shape) == 1 and isinstance(shape[0], (tuple, list)):
            shape = tuple(shape[0])
        shape = list(shape)
        negative = [i for i, value in enumerate(shape) if value == -1]
        if len(negative) > 1:
            raise ValueError("multiple inferred dimensions")
        if negative:
            known = math.prod(value for value in shape if value != -1)
            shape[negative[0]] = len(self.data) // known
        if math.prod(shape) != len(self.data):
            raise ValueError("reshape size mismatch")
        return TinyTensor(self.data, tuple(shape), self.dtype)

    view = reshape

    def permute(self, *axes):
        shape = tuple(self._shape[axis] for axis in axes)
        return self._new_from_map(
            shape,
            lambda output_index: self._at(
                tuple(output_index[axes.index(axis)] for axis in range(len(axes)))
            ),
        )

    def contiguous(self):
        return self

    def t(self):
        if len(self._shape) != 2:
            raise ValueError("transpose expects a matrix")
        return self.permute(1, 0)

    def unfold(self, dimension, size, step):
        if dimension < 0:
            dimension += len(self._shape)
        count = (self._shape[dimension] - size) // step + 1
        shape = self._shape[:dimension] + (count,) + self._shape[dimension + 1 :] + (size,)

        def value(output_index):
            source_index = [output_index[i] for i in range(len(self._shape))]
            source_index[dimension] = output_index[dimension] * step + output_index[-1]
            return self._at(tuple(source_index))

        return TinyTensor(
            [value(self._unravel(i, shape)) for i in range(math.prod(shape))],
            shape,
            self.dtype,
        )

    def expand(self, *shape):
        shape = tuple(shape)
        if len(shape) != len(self._shape):
            raise ValueError("expand rank mismatch")
        values = []
        for output_index in (self._unravel(i, shape) for i in range(math.prod(shape))):
            source_index = tuple(
                0 if old == 1 else output_index[i]
                for i, old in enumerate(self._shape)
            )
            values.append(self._at(source_index))
        return TinyTensor(values, shape, self.dtype)


class FakeTorch:
    Tensor = TinyTensor

    @staticmethod
    def einsum(specification, left, right):
        if specification != "...rk,rkc->...rc":
            raise NotImplementedError(specification)
        batch_shape = left.shape[:-2]
        rank, width = left.shape[-2:]
        output_width = right.shape[-1]
        output_shape = batch_shape + (rank, output_width)
        values = []
        for index in range(math.prod(output_shape)):
            output_index = TinyTensor._unravel(index, output_shape)
            prefix = tuple(output_index[:-2])
            row, column = output_index[-2:]
            values.append(
                sum(
                    left._at(prefix + (row, inner)) * right._at((row, inner, column))
                    for inner in range(width)
                )
            )
        return TinyTensor(values, output_shape, left.dtype)

    @staticmethod
    def bmm(left, right):
        batches, rows, width = left.shape
        right_batches, right_width, columns = right.shape
        if (batches, width) != (right_batches, right_width):
            raise ValueError("batch matrix size mismatch")
        values = []
        for batch in range(batches):
            for row in range(rows):
                for column in range(columns):
                    values.append(
                        sum(
                            left._at((batch, row, inner))
                            * right._at((batch, inner, column))
                            for inner in range(width)
                        )
                    )
        return TinyTensor(values, (batches, rows, columns), left.dtype)


class FakeFunctional:
    @staticmethod
    def fold(values, output_size, kernel_size, stride):
        batches, channels_times_kernel, positions = values.shape
        kernel_height, kernel_width = kernel_size
        height, width = output_size
        channels = channels_times_kernel // (kernel_height * kernel_width)
        output = [0.0] * (batches * channels * height * width)

        def output_index(batch, channel, y, x):
            return ((batch * channels + channel) * height + y) * width + x

        patch_height = (height - kernel_height) // stride[0] + 1
        patch_width = (width - kernel_width) // stride[1] + 1
        for batch in range(batches):
            for position in range(positions):
                patch_y, patch_x = divmod(position, patch_width)
                for channel in range(channels):
                    for kernel_y in range(kernel_height):
                        for kernel_x in range(kernel_width):
                            source = (
                                (batch * channels_times_kernel
                                 + channel * kernel_height * kernel_width
                                 + kernel_y * kernel_width + kernel_x) * positions
                                + position
                            )
                            output[output_index(
                                batch, channel,
                                patch_y * stride[0] + kernel_y,
                                patch_x * stride[1] + kernel_x,
                            )] += values.data[source]
        return TinyTensor(output, (batches, channels, height, width), values.dtype)


def fetch(url):
    with urllib.request.urlopen(url, timeout=30) as response:
        source = response.read()
    actual = hashlib.sha256(source).hexdigest()
    expected = EXPECTED_SHA256[url]
    if actual != expected:
        raise AssertionError(f"SHA-256 mismatch for {url}: {actual} != {expected}")
    return source.decode("utf-8"), actual


def extract_method(source, class_name, method_name, url):
    tree = ast.parse(source, filename=url)
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            for method in node.body:
                if isinstance(method, ast.FunctionDef) and method.name == method_name:
                    module = ast.Module(body=[method], type_ignores=[])
                    ast.fix_missing_locations(module)
                    namespace = {"torch": FakeTorch, "F": FakeFunctional, "Any": object}
                    exec(compile(module, url, "exec"), namespace)
                    return namespace[method_name], (method.lineno, method.end_lineno)
    raise LookupError(f"missing {class_name}.{method_name}")


def bind(instance, function):
    return function.__get__(instance, instance.__class__)


class FakeRotation:
    def __init__(self, source, url, before):
        self.weight = TinyTensor([0.0] * 36, (1, 36))
        self.coft = False
        self.block_size = 9
        self.in_features = 9
        self.block_share = False
        self.r = 1
        self.kernel_size = (3, 3)
        self.use_cayley_neumann = True
        self.num_cayley_neumann_terms = 5
        self._cayley_batch = lambda *args, **kwargs: TinyTensor(
            [1.0 if row == column else 0.0 for row in range(9) for column in range(9)],
            (1, 9, 9),
        )
        if before:
            self._unfold = bind(self, extract_method(source, "OFTRotationModule", "_unfold", url)[0])
            self._fold = bind(self, extract_method(source, "OFTRotationModule", "_fold", url)[0])
            self.forward = bind(self, extract_method(source, "OFTRotationModule", "forward", url)[0])
        else:
            self.rotate = bind(self, extract_method(source, "OFTRotationModule", "rotate", url)[0])

    def __call__(self, x):
        return self.forward(x)


class FakeBaseConv:
    def __init__(self):
        self.weight = TinyTensor([0, 0, 0, 0, 1, 0, 0, 0, 0], (1, 1, 3, 3))
        self.bias = None
        self.kernel_size = (3, 3)
        self.stride = (1, 1)
        self.padding = (0, 0)
        self.dilation = (1, 1)
        self.padding_mode = "zeros"
        self.groups = 1

    def _conv_forward(self, x, weight, bias=None):
        batches, channels, height, width = x.shape
        outputs, input_channels, kernel_height, kernel_width = weight.shape
        out_height = height - kernel_height + 1
        out_width = width - kernel_width + 1
        result = []
        for batch in range(batches):
            for output in range(outputs):
                for y in range(out_height):
                    for z in range(out_width):
                        total = 0.0
                        for channel in range(input_channels):
                            for ky in range(kernel_height):
                                for kx in range(kernel_width):
                                    total += x._at((batch, channel, y + ky, z + kx)) * weight._at(
                                        (output, channel, ky, kx)
                                    )
                        result.append(total)
        return TinyTensor(result, (batches, outputs, out_height, out_width), x.dtype)

    def __call__(self, x, *args, **kwargs):
        return self._conv_forward(x, self.weight, self.bias)


def run_case(source, url, before, side):
    rotation = FakeRotation(source, url, before)
    base = FakeBaseConv()

    class Layer:
        pass

    layer = Layer()
    layer.out_features = 1
    layer.disable_adapters = False
    layer.merged = False
    layer.active_adapters = ["adapter"]
    layer.oft_R = {"adapter": rotation}
    layer.base_layer = base
    layer.get_base_layer = lambda: base
    layer.get_base_weight = lambda: base.weight
    layer._cast_input_dtype = lambda value, dtype: value
    forward, lines = extract_method(source, "Conv2d", "forward", url)
    layer.forward = bind(layer, forward)
    input_tensor = TinyTensor(list(range(1, side * side + 1)), (1, 1, side, side))
    return layer.forward(input_tensor), lines


def describe(tensor):
    return {"shape": tensor.shape, "data": tensor.data}


def direct_rotated_weight_result(side):
    """The direct-rotation/standard-convolution route for the toy kernel."""
    if side != 4:
        return [5.0]
    values = [[row * side + column + 1 for column in range(side)] for row in range(side)]
    return [
        values[top + 1][left + 1]
        for top in range(side - 2)
        for left in range(side - 2)
    ]


def correctly_arranged_overlap_sum(side):
    """Sum each input pixel over correctly arranged overlapping windows."""
    if side != 4:
        return [5.0]
    values = [[row * side + column + 1 for column in range(side)] for row in range(side)]
    accumulated = [[0.0] * side for _ in range(side)]
    for top in range(side - 2):
        for left in range(side - 2):
            for kernel_y in range(3):
                for kernel_x in range(3):
                    accumulated[top + kernel_y][left + kernel_x] += values[top + kernel_y][left + kernel_x]
    # The centre of each correctly positioned window is covered four times.
    return [
        accumulated[top + 1][left + 1]
        for top in range(side - 2)
        for left in range(side - 2)
    ]


def main():
    before_source, before_sha = fetch(BEFORE_URL)
    after_source, after_sha = fetch(AFTER_URL)
    print(f"before_sha256={before_sha}")
    print(f"after_sha256={after_sha}")
    for side, label in ((3, "normal_no_overlap"), (4, "trigger_overlap")):
        before, before_lines = run_case(before_source, BEFORE_URL, True, side)
        after, after_lines = run_case(after_source, AFTER_URL, False, side)
        maximum = max(abs(left - right) for left, right in zip(before.data, after.data))
        print(f"case={label} side={side}")
        print(f"  before_Conv2d_forward_lines={before_lines}")
        print(f"  after_Conv2d_forward_lines={after_lines}")
        print(f"  before={describe(before)}")
        print(f"  after={describe(after)}")
        print(f"  max_abs_difference={maximum}")
        if side == 3:
            assert maximum == 0.0
        else:
            direct = direct_rotated_weight_result(side)
            overlap_sum = correctly_arranged_overlap_sum(side)
            assert before.data == [32.0, 32.0, 36.0, 36.0]
            assert overlap_sum == [24.0, 28.0, 40.0, 44.0]
            assert direct == [6.0, 7.0, 10.0, 11.0]
            assert after.data == direct
            print(f"  correctly_arranged_overlap_sum={overlap_sum}")
            print("  overlap_hand_check=6*4=24")
            misordered_first_term = sum((11.0, 7.0, 9.0, 5.0))
            assert misordered_first_term == 32.0
            print("  misordered_first_term=11+7+9+5=32")
            print(f"  direct_rotated_weight={direct}")
            assert maximum > 0.0
    print("status=PASS")


if __name__ == "__main__":
    main()
