#!/usr/bin/env python3
"""Stdlib AST witness with an optional NumPy 2.1.2 control for Dataset_M4's ragged-array regression."""
import ast
import sys
import hashlib
import json
import urllib.request

BUGGY_URL = "https://raw.githubusercontent.com/thuml/Time-Series-Library/6e01110dba954b293e5864b9aef79194a5d780f3/data_provider/data_loader.py"
FIXED_URL = "https://raw.githubusercontent.com/thuml/Time-Series-Library/e32e4d6229d5a3a7aedd64d9669027b2cc788524/data_provider/data_loader.py"


class BoolMask(list):
    def __invert__(self):
        return BoolMask(not x for x in self)


class FakeSeries(list):
    def __getitem__(self, key):
        if isinstance(key, BoolMask):
            return FakeSeries(x for x, keep in zip(self, key) if keep)
        return super().__getitem__(key)


class FakeArray(list):
    def __getitem__(self, key):
        if isinstance(key, BoolMask):
            return FakeArray(x for x, keep in zip(self, key) if keep)
        return super().__getitem__(key)


class FakeGroups:
    def __init__(self, values):
        self.values = values

    def __eq__(self, other):
        return BoolMask(x == other for x in self.values)


class FakeNumpy:
    @staticmethod
    def isnan(series):
        return BoolMask(x != x for x in series)

    @staticmethod
    def array(values, dtype=None):
        values = list(values)
        lengths = [len(x) for x in values if isinstance(x, (list, tuple, FakeSeries))]
        if dtype is None and lengths and len(set(lengths)) > 1:
            raise ValueError("setting an array element with a sequence")
        return FakeArray(values)


class FakeDataset:
    values = FakeArray([FakeSeries([1.0, 2.0]), FakeSeries([3.0, 4.0, 5.0])])
    groups = FakeGroups(["Yearly", "Yearly"])
    ids = FakeArray(["Y1", "Y2"])


class FakeM4Dataset:
    @staticmethod
    def load(training, dataset_file):
        return FakeDataset()


def fetch(url):
    with urllib.request.urlopen(url, timeout=30) as response:
        data = response.read()
    return data.decode("utf-8"), hashlib.sha256(data).hexdigest()


def extract_method(source):
    tree = ast.parse(source)
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Dataset_M4")
    method = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == "__read_data__")
    return method


def run_method(source, np=FakeNumpy, dataset=FakeDataset):
    method = extract_method(source)
    module = ast.Module(body=[ast.ClassDef(name="Harness", bases=[], keywords=[], body=[method], decorator_list=[])], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"np": np, "M4Dataset": dataset}
    exec(compile(module, "<upstream Dataset_M4.__read_data__>", "exec"), namespace)
    obj = namespace["Harness"]()
    obj.flag = "train"
    obj.root_path = "synthetic-m4"
    obj.seasonal_patterns = "Yearly"
    try:
        obj.__read_data__()
    except ValueError as exc:
        return {"status": "raises", "exception": type(exc).__name__, "message": str(exc), "method_line": method.lineno}
    return {
        "status": "ok",
        "method_line": method.lineno,
        "series_count": len(obj.timeseries),
        "series_lengths": [len(x) for x in obj.timeseries],
        "ids": list(obj.ids),
    }


def inspect(source):
    method = extract_method(source)
    assignments = [node for node in ast.walk(method) if isinstance(node, ast.Assign)]
    target = next(node for node in assignments if any(isinstance(t, ast.Name) and t.id == "training_values" for t in node.targets))
    call = next(node for node in ast.walk(target.value) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "array")
    has_object_dtype = any(keyword.arg == "dtype" and isinstance(keyword.value, ast.Name) and keyword.value.id == "object" for keyword in call.keywords)
    return {"assignment_line": target.lineno, "assignment_end_line": target.end_lineno, "has_object_dtype": has_object_dtype}


def numpy_control():
    import numpy as np
    assert np.__version__ == "2.1.2"
    rows = [np.array(row) for row in FakeDataset.values]
    try:
        np.array(rows)
    except ValueError as exc:
        message = str(exc)
    else:
        raise AssertionError("expected ragged input to fail")
    kept = np.array(rows, dtype=object)
    assert kept.shape == (2,) and [len(row) for row in kept] == [2, 3]
    return {"version": np.__version__, "input": [row.tolist() for row in rows],
            "default_error": message, "object_shape": kept.shape,
            "object_lengths": [len(row) for row in kept],
            "equal_length_control": np.array([rows[0], rows[1][:2]]).shape}


def main():
    if sys.argv[1:] not in ([], ["--numpy-check"]):
        raise SystemExit("usage: witness.py [--numpy-check]")
    real = bool(sys.argv[1:])
    if real:
        import numpy as np
        output = {"direct_construction": numpy_control()}

        class Dataset:
            @staticmethod
            def load(training, dataset_file):
                return type("Rows", (), {
                    "values": np.array([[1., 2., np.nan], [3., 4., 5.]]),
                    "groups": np.array(["Yearly", "Yearly"]),
                    "ids": np.array(["Y1", "Y2"]),
                })
    else:
        np, Dataset = FakeNumpy, FakeM4Dataset
        output = {"simulation": "FakeNumpy.array explicitly raises ValueError for ragged rows without dtype. NumPy is not imported."}
    for label, url, expected in (
        ("base", BUGGY_URL, "3fcf59f01f1889a9d9436964ba0d1190e61453f82819049f85d2a58b4cae508f"),
        ("pr857", FIXED_URL, "e83331dfb8f0b87a08e198a87b4b44937bda73a1e44ef1823a9e519f03db7318"),
    ):
        source, digest = fetch(url)
        if digest != expected:
            raise ValueError("unexpected source digest")
        info = inspect(source)
        assert info["has_object_dtype"] == (label == "pr857")
        result = run_method(source, np, Dataset)
        if label == "base":
            assert result["exception"] == "ValueError"
            if real:
                assert result["message"] == output["direct_construction"]["default_error"]
        else:
            assert result["series_lengths"] == [2, 3] and result["ids"] == ["Y1", "Y2"]
        output[label] = {"url": url, "sha256": digest, "ast": info, "run": result}
    print(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
