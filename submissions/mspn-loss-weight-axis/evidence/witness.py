#!/usr/bin/env python3
"""Run MSPNHead.loss from two fixed upstream commits with tiny stdlib tensors.

The source is fetched by URL, parsed with ast, and the real loss function body
is executed.  The stand-in tensors carry shapes and per-sample weight markers, so no ML dependency or
third-party code is needed for this shape contract check.
"""

import ast
import hashlib
import json
import urllib.request


BEFORE_URL = (
    "https://raw.githubusercontent.com/open-mmlab/mmpose/"
    "de67839c2748bada18605ddfd283838f674acdc1/"
    "mmpose/models/heads/heatmap_heads/mspn_head.py"
)
AFTER_URL = (
    "https://raw.githubusercontent.com/open-mmlab/mmpose/"
    "e0eb5d4f4dd9844ad1bd1bc7caa3251f7c9eec60/"
    "mmpose/models/heads/heatmap_heads/mspn_head.py"
)


class Tensor:
    def __init__(self, shape, label="tensor", device="cpu", data=None):
        self.data = data
        self.shape = tuple(shape)
        self.label = label
        self.device = device

    def transpose(self, first, second):
        shape = list(self.shape)
        shape[first], shape[second] = shape[second], shape[first]
        data = None
        if self.data is not None:
            assert (first, second) == (0, 1)
            data = [list(row) for row in zip(*self.data)]
        return Tensor(shape, self.label + ".T", self.device, data)

    def __getitem__(self, item):
        if not isinstance(item, tuple):
            item = (item,)
        item = item + (slice(None),) * (len(self.shape) - len(item))
        out = []
        for size, selector in zip(self.shape, item):
            if isinstance(selector, int):
                if selector < 0:
                    selector += size
                if selector < 0 or selector >= size:
                    raise IndexError("tensor index out of range")
            else:
                out.append(size)
        data = None
        if self.data is not None:
            assert item[0] == item[2] == slice(None) and isinstance(item[1], int)
            data = [row[item[1]] for row in self.data]
        return Tensor(out, self.label + "[index]", self.device, data)

    def __gt__(self, _other):
        return Tensor(self.shape, self.label + ">", self.device)

    def __add__(self, other):
        if isinstance(other, Tensor):
            if self.shape != other.shape:
                raise ValueError("loss shapes differ")
            return Tensor(self.shape, self.label + "+" + other.label, self.device)
        return self

    def __repr__(self):
        return f"Tensor(shape={self.shape})"


class TorchStub:
    @staticmethod
    def cat(tensors, dim=0):
        tensors = list(tensors)
        if not tensors:
            raise ValueError("cat needs tensors")
        shape = list(tensors[0].shape)
        for tensor in tensors[1:]:
            if len(tensor.shape) != len(shape):
                raise ValueError("rank mismatch")
            for axis, size in enumerate(tensor.shape):
                if axis != dim and size != shape[axis]:
                    raise ValueError("cat shape mismatch")
            shape[dim] += tensor.shape[dim]
        assert dim in (0, 1)
        if dim == 0:
            data = [row for tensor in tensors for row in tensor.data]
        else:
            data = [[value for row in rows for value in row]
                    for rows in zip(*(tensor.data for tensor in tensors))]
        return Tensor(shape, "cat", data=data)

    @staticmethod
    def stack(tensors):
        tensors = list(tensors)
        if not tensors:
            raise ValueError("stack needs tensors")
        return Tensor((len(tensors),) + tensors[0].shape, "stack")

    @staticmethod
    def tensor(_value, device="cpu"):
        return Tensor((), "scalar", device)


class NNStub:
    class ModuleList(list):
        pass


def pose_pck_accuracy(**_kwargs):
    return None, 0.5, None


def to_numpy(value):
    return value


def extract_loss(source_text):
    tree = ast.parse(source_text)
    function = next(
        node for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "loss"
    )
    function = ast.FunctionDef(
        name="loss",
        args=function.args,
        body=function.body,
        decorator_list=[],
        returns=None,
        type_comment=None,
    )
    for arg in list(function.args.posonlyargs) + list(function.args.args) + list(function.args.kwonlyargs):
        arg.annotation = None
    function.args.vararg = None
    function.args.kwarg = None
    module = ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[]))
    namespace = {
        "torch": TorchStub,
        "nn": NNStub,
        "pose_pck_accuracy": pose_pck_accuracy,
        "to_numpy": to_numpy,
    }
    exec(compile(module, "mspn_head.py", "exec"), namespace)
    return namespace["loss"]


class Labels:
    def __init__(self, weights):
        self.keypoint_weights = weights


class Field:
    def __init__(self, heatmaps):
        self.heatmaps = heatmaps


class Sample:
    def __init__(self, weights, levels):
        self.gt_instance_labels = Labels(weights)
        self.gt_fields = levels


class LossModule:
    def __call__(self, _prediction, target, target_weights):
        expected = (target.shape[0], target.shape[1])
        observed = target_weights.shape
        self.selected = target_weights.data
        if observed != expected:
            raise ValueError(
                f"target_weights shape {observed} != expected {expected}"
            )
        return Tensor((), "loss")


class Head:
    def __init__(self, loss_function):
        self.loss_function = loss_function
        self.num_stages = 1
        self.num_units = 1
        self.level_indices = [0]
        self.loss_module = LossModule()

    def forward(self, _feats):
        return [Tensor((self.batch, 3, 2, 2), "prediction")]


def source(url):
    with urllib.request.urlopen(url, timeout=30) as response:
        data = response.read()
    return data.decode("utf-8"), hashlib.sha256(data).hexdigest()


def run_case(label, function, levels, level_count, batch=2):
    # Each sample has L supervision levels, N=1 instance and K=3 joints.
    def weights(sample):
        data = [[[10 * (level + 1) + sample] * 3] for level in range(level_count)]
        return Tensor((level_count, 1, 3), "weights", data=data)
    fields = [
        Field(Tensor((3, 2, 2), f"gt-level-{i}"))
        for i in range(level_count)
    ]
    samples = [Sample(weights(i), fields) for i in range(1, batch + 1)]
    head = Head(function)
    head.batch = batch
    head.level_indices = levels
    try:
        result = function(head, None, samples, {})
    except (IndexError, ValueError) as exc:  # the exception is the observed contract result
        return {"label": label, "selected": getattr(head.loss_module, "selected", None), "status": "error", "error": type(exc).__name__ + ": " + str(exc)}
    return {
        "label": label,
        "status": "ok",
        "selected": head.loss_module.selected,
        "loss_shape": result["loss_kpt"].shape,
        "acc_shape": result["acc_pose"].shape,
    }


def main():
    before_text, before_sha = source(BEFORE_URL)
    after_text, after_sha = source(AFTER_URL)
    assert before_sha == "a7d51bd36f55a367d712d5538c55e85aca4c6f50ad4cec953e44799fd05d59ec"
    assert after_sha == "e0d0aeadba81d61ffc7bbaf6763127344ac9aed15478872220546ef8c73b2600"
    before = extract_loss(before_text)
    after = extract_loss(after_text)
    output = {
        "before_sha256": before_sha,
        "after_sha256": after_sha,
        "normal_single_level_control": run_case(
            "before L=1 control", before, [0], 1
        ),
        "minimal_multilevel_counterexample_before": run_case(
            "before L=2", before, [0], 2
        ),
        "minimal_multilevel_counterexample_after": run_case(
            "after L=2", after, [0], 2
        ),
        "ast": "parsed and executed MSPNHead.loss from both URLs",
    }
    assert output["normal_single_level_control"]["status"] == "ok"
    assert "(4, 3) != expected (2, 3)" in output["minimal_multilevel_counterexample_before"]["error"]
    assert output["minimal_multilevel_counterexample_after"]["status"] == "ok"
    for level in (0, 1):
        old = run_case("before", before, [level], 2, batch=3)
        new = run_case("after", after, [level], 2, batch=3)
        assert new["status"] == "ok"
        assert new["selected"] == [[10 * (level + 1) + i] * 3 for i in (1, 2, 3)]
        if level == 0:
            assert old["selected"] == [[i] * 3 for i in (11, 21, 12, 22, 13, 23)]
            assert "(6, 3) != expected (3, 3)" in old["error"]
        else:
            assert old["error"].startswith("IndexError:") and old["selected"] is None
        output[f"batch_3_level_{level}"] = [old, new]
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
