#!/usr/bin/env python3
"""标准库见证：固定源码中的投影矩阵与离中心主点反例。"""
import ast
import hashlib
from functools import lru_cache
import json
import math
import urllib.request

BASE_COMMIT = "54c035f7834b564019656c3e3fcc3646292f727d"
PR_COMMIT = "7e3c8a77855d466ec33708d44eba11c7a4097786"
SOURCES = {
    "base_graphics": {
        "url": f"https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/{BASE_COMMIT}/utils/graphics_utils.py",
        "sha256": "d6e75de8161e98b72c2691e8a944a842e1b6625d2306035d079c868ac632edfc",
        "functions": ["getProjectionMatrix", "focal2fov"],
    },
    "pr_graphics": {
        "url": f"https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/{PR_COMMIT}/utils/graphics_utils.py",
        "sha256": "6f64e0d52e8d99f60c64c2b1755118145c6668af3648786a99357c14fd31dbf9",
        "functions": ["getProjectionMatrix", "focal2fov"],
    },
    "base_dataset": {
        "url": f"https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/{BASE_COMMIT}/scene/dataset_readers.py",
        "sha256": "b06f01648fee893c4785ed38eeb934f91b79817b9dcbb694291c9162b0b6ba94",
        "functions": ["readColmapCameras"],
    },
    "pr_dataset": {
        "url": f"https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/{PR_COMMIT}/scene/dataset_readers.py",
        "sha256": "5d850dbc5c86864985e02909928ead117a6be982f3bb13d09a0f323c848afd0d",
        "functions": ["readColmapCameras"],
    },
}

class Matrix:
    def __init__(self, rows, cols):
        self.data = [[0.0 for _ in range(cols)] for _ in range(rows)]
    def __getitem__(self, key):
        if isinstance(key, tuple):
            r, c = key
            return self.data[r][c]
        return self.data[key]
    def __setitem__(self, key, value):
        if isinstance(key, tuple):
            r, c = key
            self.data[r][c] = value
        else:
            self.data[key] = value
    def __repr__(self):
        return repr(self.data)

class TorchStub:
    @staticmethod
    def zeros(rows, cols):
        return Matrix(rows, cols)

@lru_cache(maxsize=4)
def fetch_tree(source_name):
    spec = SOURCES[source_name]
    raw = urllib.request.urlopen(spec["url"], timeout=30).read()
    got = hashlib.sha256(raw).hexdigest()
    if got != spec["sha256"]:
        raise RuntimeError(f"SHA-256 mismatch for {source_name}: {got} != {spec['sha256']}")
    return ast.parse(raw.decode("utf-8"), filename=spec["url"])


def fetch_and_extract(source_name, function_name):
    spec = SOURCES[source_name]
    tree = fetch_tree(source_name)
    node = next(n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == function_name)
    module = ast.Module(body=[node], type_ignores=[])
    ast.fix_missing_locations(module)
    ns = {"math": math, "torch": TorchStub()}
    exec(compile(module, spec["url"], "exec"), ns)
    return ns[function_name]

def rounded(x):
    return round(float(x), 10)

def main():
    base_fov2fov = fetch_and_extract("base_graphics", "focal2fov")
    base_proj = fetch_and_extract("base_graphics", "getProjectionMatrix")
    pr_fov2fov = fetch_and_extract("pr_graphics", "focal2fov")
    pr_proj = fetch_and_extract("pr_graphics", "getProjectionMatrix")
    # Force the dataset-side target functions through AST parsing too. They are
    # not executed because their image/COLMAP dependencies are outside the stub.
    fetch_and_extract("base_dataset", "readColmapCameras")
    fetch_and_extract("pr_dataset", "readColmapCameras")

    W, H = 1000, 800
    fx, fy = 500, 600
    znear, zfar = 0.1, 100.0
    fov_x = base_fov2fov(fx, W)
    fov_y = base_fov2fov(fy, H)
    assert (fov_x, fov_y) == (pr_fov2fov(fx, W), pr_fov2fov(fy, H))

    def compare(cx, cy):
        dx, dy = 2 * cx / W - 1, 2 * cy / H - 1
        base = base_proj(znear, zfar, fov_x, fov_y)
        proposal = pr_proj(znear, zfar, fov_x, fov_y, dx, dy)
        expect = [rounded(dx), rounded(dy)]
        actual = [rounded(base[i, 2]) for i in (0, 1)]
        proposed = [rounded(proposal[i, 2]) for i in (0, 1)]
        assert actual == [0, 0] and proposed == expect
        return {
            "input": {"W": W, "H": H, "fx": fx, "fy": fy, "cx": cx, "cy": cy},
            "expected_P02_P12": expect, "base_P02_P12": actual, "pr568_P02_P12": proposed,
            "base_mismatch": [rounded(a - b) for a, b in zip(actual, expect)],
        }

    normal = compare(500, 400)
    horizontal = compare(600, 400)
    counterexample = compare(600, 350)
    assert normal["expected_P02_P12"] == [0, 0]
    assert horizontal["expected_P02_P12"] == [0.2, 0]
    assert counterexample["expected_P02_P12"] == [0.2, -0.125]
    result = {
        "method": "AST extraction and execution with stdlib Matrix/TorchStub",
        "source_sha256_verified": True,
        "base_commit": BASE_COMMIT,
        "pr568_head_commit": PR_COMMIT,
        "normal_control": normal,
        "horizontal_only": horizontal,
        "counterexample": counterexample,
        "conclusion": "base centered projection is correct only for cx=W/2, cy=H/2; off-center principal point is dropped, while PR #568's projection change reproduces the expected shift",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
