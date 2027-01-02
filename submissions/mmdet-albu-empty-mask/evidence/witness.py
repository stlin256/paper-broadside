"""Standard-library AST witness for the MMDetection Albu postprocessor."""
from __future__ import annotations

import ast
import hashlib
import urllib.request

PARENT_URL = "https://raw.githubusercontent.com/open-mmlab/mmdetection/dfffb992b5f9cd668f8b813c0e3aeb35e4374187/mmdet/datasets/transforms/transforms.py"
CURRENT_URL = "https://raw.githubusercontent.com/open-mmlab/mmdetection/cfd5d3a985b0249de009b67d04f37263e11cdf3d/mmdet/datasets/transforms/transforms.py"
PARENT_SHA256 = "05a0c893cc951b234ab4ad70eada85b7241ca22431aeae7a31d2f81e4890c7d2"
CURRENT_SHA256 = "ee346a579cc839a45a9d3c54be19237a25342f4dae4a02bb315172b390c85b94"


class FakeArray:
    def __init__(self, items, shape=None):
        self.items = list(items)
        self.shape = shape if shape is not None else (len(self.items),)

    def __getitem__(self, index):
        return self.items[index]

    def reshape(self, *_shape):
        return self


class FakeNumpy:
    int64 = object

    @staticmethod
    def array(items, **_kwargs):
        return FakeArray(items)


class FakeHorizontalBoxes:
    def __init__(self, value):
        self.value = value


class FakeMask:
    def __init__(self, shape):
        self.shape = shape


class FakeBitmapMasks:
    def __init__(self, masks, height, width):
        self.masks = masks
        self.height = height
        self.width = width


class FakeSelf:
    filter_lost_elements = True
    origin_label_fields = []
    skip_img_without_anno = True


def load_method(url, expected_sha256):
    source = urllib.request.urlopen(url, timeout=20).read()
    digest = hashlib.sha256(source).hexdigest()
    assert digest == expected_sha256, (digest, expected_sha256)
    tree = ast.parse(source)
    method = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "_postprocess_results"
    )
    # The witness executes the upstream method body without importing MMDetection.
    method.decorator_list = []
    method.returns = None
    for arg in (*method.args.posonlyargs, *method.args.args, *method.args.kwonlyargs):
        arg.annotation = None
    if method.args.vararg:
        method.args.vararg.annotation = None
    if method.args.kwarg:
        method.args.kwarg.annotation = None
    namespace = {
        "np": FakeNumpy,
        "HorizontalBoxes": FakeHorizontalBoxes,
    }
    exec(compile(ast.Module(body=[method], type_ignores=[]), "upstream", "exec"), namespace)
    return namespace["_postprocess_results"], method.lineno


def run_case(method, idx_mapper, include_masks=True):
    original_masks = FakeBitmapMasks([], 2, 3)
    original_masks.masks = [FakeMask((3, 2))]
    results = {
        "bboxes": FakeArray([[0, 0, 1, 1]] if idx_mapper else []),
        "masks": [FakeMask((3, 2))],
        "idx_mapper": idx_mapper,
    }
    if not include_masks:
        del results["masks"]
        original_masks = None
    try:
        output = method(FakeSelf(), results, original_masks)
    except Exception as exc:
        return f"raises {type(exc).__name__}: {exc}"
    if output is None:
        return "returns None"
    masks = output["masks"]
    return f"returns mask metadata height={masks.height}, width={masks.width}"


def main():
    parent, parent_line = load_method(PARENT_URL, PARENT_SHA256)
    current, current_line = load_method(CURRENT_URL, CURRENT_SHA256)
    print(f"parent _postprocess_results AST line={parent_line}")
    print(f"current _postprocess_results AST line={current_line}")
    cases = [
        ([0], True, "returns mask metadata height=2, width=3",
         "returns mask metadata height=3, width=2"),
        ([], True, "returns None", "raises IndexError: list index out of range"),
        ([], False, "returns None", "returns None"),
    ]
    for indices, masks, expected_parent, expected_current in cases:
        print(f"idx_mapper={indices}, masks={masks}, skip_img_without_anno=True")
        before = run_case(parent, indices, masks)
        after = run_case(current, indices, masks)
        print("parent:", before)
        print("current:", after)
        assert (before, after) == (expected_parent, expected_current)


if __name__ == "__main__":
    main()
