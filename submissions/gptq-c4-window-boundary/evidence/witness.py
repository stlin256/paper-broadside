#!/usr/bin/env python3
"""Standard-library witness for the fixed GPTQ C4-window boundary."""
import ast
import hashlib
import importlib
import json
import sys
import types
import urllib.request

SOURCE_URL = "https://raw.githubusercontent.com/IST-DASLab/gptq/2d65066eeb06a5c9ff5184d8cebdf33662c67faf/datautils.py"
EXPECTED_SHA256 = "e1e32aac037b0080aac946adb44a254f59692923ea514609ddad9242f1695a3b"


class FakeTensor:
    def __init__(self, length, start=0):
        self.length = int(length)
        self.start = int(start)
        self.shape = (1, self.length)

    def clone(self):
        return FakeTensor(self.length, self.start)

    def __getitem__(self, key):
        if not isinstance(key, tuple):
            return self
        col = key[1]
        if isinstance(col, slice):
            start = 0 if col.start is None else col.start
            stop = self.length if col.stop is None else col.stop
            if start < 0:
                start = max(self.length + start, 0)
            if stop < 0:
                stop = max(self.length + stop, 0)
            stop = min(stop, self.length)
            return FakeTensor(max(stop - start, 0), self.start + start)
        return self

    def __setitem__(self, key, value):
        return None


class FakeTorch(types.ModuleType):
    def __init__(self):
        super().__init__("torch")

    @staticmethod
    def hstack(values):
        return FakeTensor(sum(v.length for v in values), values[0].start if values else 0)


class FakeTokenizer:
    @classmethod
    def from_pretrained(cls, model, use_fast=False):
        return cls()

    def __call__(self, text, return_tensors=None):
        return types.SimpleNamespace(input_ids=FakeTensor(len(text)))


def make_dataset(length):
    return [{"text": "x" * length}]


def load_get_c4(source_bytes):
    tree = ast.parse(source_bytes.decode("utf-8"), filename="datautils.py")
    fn = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "get_c4"
    )
    module = ast.Module(body=[fn], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"torch": FakeTorch()}
    exec(compile(module, "datautils.py", "exec"), namespace)
    return namespace["get_c4"], fn.lineno, fn.end_lineno


def run_case(get_c4, length, seqlen, nsamples=1):
    # The upstream function itself calls random.seed(0). We use the real
    # standard-library random module, with no replacement of its semantics.
    random_mod = importlib.import_module("random")
    sys.modules["random"] = random_mod
    datasets_mod = types.ModuleType("datasets")
    datasets_mod.load_dataset = lambda *args, **kwargs: make_dataset(length)
    transformers_mod = types.ModuleType("transformers")
    transformers_mod.AutoTokenizer = FakeTokenizer
    sys.modules["torch"] = FakeTorch()
    sys.modules["datasets"] = datasets_mod
    sys.modules["transformers"] = transformers_mod
    try:
        trainloader, valenc = get_c4(nsamples, 0, seqlen, "witness-model")
    except Exception as exc:
        return {
            "status": "raised",
            "exception_type": type(exc).__name__,
            "exception": str(exc),
            "length": length,
            "seqlen": seqlen,
            "nsamples": nsamples,
            "random_seed": 0,
            "expected_valid_start_min": 0,
            "expected_valid_start_max": max(length - seqlen, 0),
        }
    starts = [item[0].start for item in trainloader]
    lengths = sorted({item[0].length for item in trainloader})
    return {
        "status": "ok",
        "observed_starts_unique": sorted(set(starts)),
        "observed_start_max": max(starts),
        "train_window_lengths_unique": lengths,
        "validation_length": valenc.input_ids.shape[1],
        "length": length,
        "seqlen": seqlen,
        "nsamples": nsamples,
        "random_seed": 0,
        "expected_valid_start_min": 0,
        "expected_valid_start_max": max(length - seqlen, 0),
    }


def main():
    with urllib.request.urlopen(SOURCE_URL) as response:
        source = response.read()
    digest = hashlib.sha256(source).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(f"SHA-256 mismatch: got {digest}, expected {EXPECTED_SHA256}")
    get_c4, first_line, last_line = load_get_c4(source)
    results = {
        "source_url": SOURCE_URL,
        "source_sha256": digest,
        "ast_target": "get_c4",
        "ast_source_lines": [first_line, last_line],
        "cases": [
            run_case(get_c4, length=5, seqlen=4, nsamples=8),
            run_case(get_c4, length=6, seqlen=4, nsamples=32),
            run_case(get_c4, length=4, seqlen=4, nsamples=1),
        ],
    }
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
