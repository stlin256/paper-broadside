#!/usr/bin/env python3
"""Standard-library AST witness for COCOeval's exact-float IoU lookup.

Reads --upstream cocoeval.py, verifies its SHA-256, extracts the upstream
Params class and nested _summarize function with AST, then runs those exact
functions against a tiny list-backed NumPy shim. No third-party package is
imported and the upstream source is never copied into this directory.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path

EXPECTED_SHA256 = "e514af401848d5a4cc5d3512bd93d2c317f92272c6d30f218e0f00b7b4110534"
COMMIT = "8c9bcc3cf640524c4c20a9c40e89cb6a2f2fa0e9"


class MiniArray:
    def __init__(self, data):
        self.data = list(data)

    def __len__(self):
        return len(self.data)

    def __iter__(self):
        return iter(self.data)

    def __getitem__(self, index):
        if isinstance(index, MiniArray):
            return MiniArray([self.data[i] for i in index.data])
        return self.data[index]

    def __eq__(self, other):
        if isinstance(other, MiniArray):
            return MiniArray([a == b for a, b in zip(self.data, other.data)])
        return MiniArray([a == other for a in self.data])

    def __repr__(self):
        return repr(self.data)


class MiniTensor:
    """Enough tensor behavior for the upstream _summarize body.

    The first dimension represents IoU thresholds.  Keeping that dimension lets
    the witness distinguish a ten-threshold mean from a single selected bin.
    """

    def __init__(self, values):
        self.values = list(values)

    def __getitem__(self, index):
        if isinstance(index, MiniArray):
            if all(isinstance(flag, bool) for flag in index.data):
                return MiniTensor([value for value, flag in zip(self.values, index.data) if flag])
            return MiniTensor([self.values[i] for i in index.data])
        if isinstance(index, tuple):
            first = index[0]
            if isinstance(first, MiniArray):
                values = [self.values[i] for i in first.data]
            elif isinstance(first, slice):
                values = self.values[first]
            elif isinstance(first, int):
                values = [self.values[first]]
            else:
                values = self.values
            return MiniTensor(values)
        if isinstance(index, slice):
            return MiniTensor(self.values[index])
        if isinstance(index, int):
            return MiniTensor([self.values[index]])
        return MiniTensor(self.values)

    def __gt__(self, other):
        return MiniArray([value > other for value in self.values])

    def __len__(self):
        return len(self.values)


class MiniNumpy:
    @staticmethod
    def round(value):
        return round(value)

    @staticmethod
    def linspace(start, stop, count, endpoint=True):
        if not endpoint:
            raise AssertionError("witness only expects endpoint=True")
        if count == 1:
            return MiniArray([start])
        step = (stop - start) / (count - 1)
        return MiniArray([start + step * i for i in range(count)])

    @staticmethod
    def where(condition):
        return (MiniArray([i for i, flag in enumerate(condition.data) if flag]),)

    @staticmethod
    def mean(value):
        if isinstance(value, MiniTensor):
            if not value.values:
                raise ValueError("mean of empty tensor")
            return sum(value.values) / len(value.values)
        raise TypeError("unexpected mean input")


def load_upstream(path: Path):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(f"SHA-256 mismatch: expected {EXPECTED_SHA256}, got {digest}")
    tree = ast.parse(raw.decode("utf-8"), filename="<upstream cocoeval.py>")
    params_node = next(
        n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Params"
    )
    coco_node = next(
        n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "COCOeval"
    )
    summarize_node = next(
        n for n in coco_node.body
        if isinstance(n, ast.FunctionDef) and n.name == "summarize"
    )
    inner_node = next(
        n for n in summarize_node.body
        if isinstance(n, ast.FunctionDef) and n.name == "_summarize"
    )
    params_mod = ast.Module(body=[params_node], type_ignores=[])
    inner_mod = ast.Module(body=[inner_node], type_ignores=[])
    ast.fix_missing_locations(params_mod)
    ast.fix_missing_locations(inner_mod)
    ns = {"np": MiniNumpy}
    exec(compile(params_mod, "<upstream Params AST>", "exec"), ns)
    exec(compile(inner_mod, "<upstream _summarize AST>", "exec"), ns)
    return ns["Params"], ns["_summarize"], digest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()

    Params, summarize_one, digest = load_upstream(args.upstream)
    params = Params("bbox")
    thresholds = params.iouThrs.data

    def run_one(values, *, ap, threshold):
        precision = MiniTensor(values)
        recall = MiniTensor(values)
        probe = type(
            "Probe",
            (),
            {"params": params, "eval": {"precision": precision, "recall": recall}},
        )()
        summarize_one.__globals__["self"] = probe
        return summarize_one(ap=ap, iouThr=threshold, areaRng="all", maxDets=100)

    uniform = [0.5] * len(thresholds)
    ninth_zero = list(uniform)
    ninth_zero[8] = 0.0
    cases = [
        ("all_thresholds_none", uniform, 1, None, 0.5),
        ("first_endpoint_050", uniform, 1, 0.50, 0.5),
        ("middle_075", uniform, 1, 0.75, 0.5),
        ("affected_literal_090", uniform, 1, 0.90, -1),
        ("stored_threshold_index_8", uniform, 1, thresholds[8], 0.5),
        ("last_endpoint_095", uniform, 1, 0.95, 0.5),
        ("default_mean_with_ninth_zero", ninth_zero, 1, None, 0.45),
        ("ap50_with_ninth_zero", ninth_zero, 1, 0.50, 0.5),
        ("ap75_with_ninth_zero", ninth_zero, 1, 0.75, 0.5),
    ]
    rows = []
    for name, values, ap, threshold, expected in cases:
        value = run_one(values, ap=ap, threshold=threshold)
        rows.append({
            "case": name,
            "iouThr": threshold,
            "threshold_repr": repr(threshold),
            "upstream_value": value,
            "expected_value": expected,
            "matches_expected": value == expected,
        })

    # Cover the parallel AR branch with both the literal and stored threshold.
    ar90_literal = run_one(uniform, ap=0, threshold=0.90)
    ar90_stored = run_one(uniform, ap=0, threshold=thresholds[8])
    checks = {
        "literal_090_ap_is_minus_one": rows[3]["upstream_value"] == -1,
        "literal_090_ar_is_minus_one": ar90_literal == -1,
        "stored_threshold_ap_is_half": rows[4]["upstream_value"] == 0.5,
        "stored_threshold_ar_is_half": ar90_stored == 0.5,
        "default_mean_with_ninth_zero_is_045": rows[6]["upstream_value"] == 0.45,
        "ap50_with_ninth_zero_stays_050": rows[7]["upstream_value"] == 0.5,
        "ap75_with_ninth_zero_stays_050": rows[8]["upstream_value"] == 0.5,
        "all_case_expectations_match": all(row["matches_expected"] for row in rows),
    }
    result = {
        "upstream_repo": "cocodataset/cocoapi",
        "upstream_commit": COMMIT,
        "upstream_sha256": digest,
        "execution_mode": "pure_python_stdlib_shim",
        "real_numpy_used": False,
        "iou_thresholds_repr": [repr(x) for x in thresholds],
        "threshold_090_exact_matches": [i for i, x in enumerate(thresholds) if x == 0.90],
        "threshold_090_tolerance_matches": [i for i, x in enumerate(thresholds) if abs(x - 0.90) <= 1e-12],
        "cases": rows,
        "ar_branch_literal_090": ar90_literal,
        "ar_branch_stored_threshold_index_8": ar90_stored,
        "checks": checks,
        "verdict": {
            "status": "verified" if all(checks.values()) else "failed",
            "message": "The extracted internal _summarize distinguishes literal 0.90 from p.iouThrs[8], and the default mean includes the ninth bin.",
        },
    }
    encoded = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.json_out:
        args.json_out.write_text(encoded, encoding="utf-8")
    print(encoded, end="")


if __name__ == "__main__":
    main()
