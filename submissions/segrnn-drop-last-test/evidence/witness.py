#!/usr/bin/env python3
"""Standard-library witness for SegRNN's test-loader truncation."""
import ast
import contextlib
import io
import hashlib
import json
import urllib.request
from types import SimpleNamespace

BASE = "https://raw.githubusercontent.com/lss-1138/SegRNN"
SOURCES = {
    "original": {
        "url": f"{BASE}/5cbf01e4dc3292b6e86147c97e898bb2b3126ba3/data_provider/data_factory.py",
        "sha256": "98f83b72488ff2cb5364fca2267bc0ab786e5c7aeed5f9f4e625b11cd9bd4c45",
    },
    "fixed": {
        "url": f"{BASE}/d1302489e5234dce2085a356b56b934f14b1e338/data_provider/data_factory.py",
        "sha256": "97a0243956a7d0c80e27b1148a40383410ad7693403a92b8bd7e241081a76982",
    },
}

class FakeDataset:
    def __init__(self, n, **kwargs):
        self.kwargs = kwargs
        self.n = n
    def __len__(self):
        return self.n

class FakeDataLoader:
    def __init__(self, dataset, **kwargs):
        self.dataset = dataset
        self.kwargs = kwargs
        batch = kwargs["batch_size"]
        full, tail = divmod(len(dataset), batch)
        self.sizes = [batch] * full
        if tail and not kwargs["drop_last"]:
            self.sizes.append(tail)


def load_function(raw, n):
    tree = ast.parse(raw.decode("utf-8"))
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "data_provider")
    namespace = {
        "data_dict": {"custom": lambda **kw: FakeDataset(n, **kw)},
        "Dataset_Pred": FakeDataset,
        "DataLoader": FakeDataLoader,
    }
    exec(compile(ast.Module(body=[node], type_ignores=[]), "data_factory.py", "exec"), namespace)
    return namespace["data_provider"]


def run(label, spec):
    raw = urllib.request.urlopen(spec["url"], timeout=30).read()
    got = hashlib.sha256(raw).hexdigest()
    if got != spec["sha256"]:
        raise SystemExit(f"SHA-256 mismatch for {label}: {got}")
    args = SimpleNamespace(
        data="custom", embed="fixed", batch_size=4, freq="h", root_path=".",
        data_path="synthetic.csv", seq_len=3, label_len=1, pred_len=2,
        features="M", target="value", num_workers=0,
    )
    cases = []
    for n in (10, 3, 8):
        fn = load_function(raw, n)
        with contextlib.redirect_stdout(io.StringIO()):
            dataset, loader = fn(args, "test")
        assert loader.kwargs["batch_size"] == 4
        assert loader.kwargs["drop_last"] is (label == "original")
        expected = {10: [4, 4], 3: [], 8: [4, 4]} if label == "original" else {10: [4, 4, 2], 3: [3], 8: [4, 4]}
        assert loader.sizes == expected[n]
        cases.append({"dataset_samples": len(dataset), "batch_size": loader.kwargs["batch_size"],
                      "drop_last": loader.kwargs["drop_last"], "simulated_batches": loader.sizes,
                      "batch_count": len(loader.sizes), "effective_samples": sum(loader.sizes),
                      "discarded_samples": n - sum(loader.sizes)})
    return {"label": label, "source_url": spec["url"], "source_sha256": got, "test": cases}


if __name__ == "__main__":
    print(json.dumps({"witness": [run(label, spec) for label, spec in SOURCES.items()]}, ensure_ascii=False, sort_keys=True, indent=2))
