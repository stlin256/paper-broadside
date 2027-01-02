#!/usr/bin/env python3
# SPDX-License-Identifier: MITNC-1.0
"""Original audit of TAP-Vid query-frame scoring, not a model reproduction.

Python 3 + NumPy. The official hash-pinned source is read into memory, and only
named functions are AST-extracted. No third-party source or dataset is bundled.
The integration check replaces neural inference and an unrelated loss with
explicit synthetic stubs; the official metric call and evaluation method run
unchanged. This does not identify the code used for the paper's original tables.
"""

from __future__ import annotations
import argparse
import ast
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import urllib.request
import numpy as np

SOURCES = {
    "evaluation-2022.py": {
        "url": "https://raw.githubusercontent.com/google-deepmind/tapnet/10ffedb1ca8ed752321b6e6691482e2e66e580f0/evaluation_datasets.py",
        "sha256": "c6f387354e52fc0575756df3fb55a482da3b22dcef879764751a21974ed35b60",
    },
    "evaluation-current.py": {
        "url": "https://raw.githubusercontent.com/google-deepmind/tapnet/ceedd60bb9f6c9f7c74796e4445aff6c6ddf7c9b/tapnet/tapvid/evaluation_datasets.py",
        "sha256": "90cd01e53e23f6d489d3a6cd840cfd93fed4c1a6f4a0dfd373933cc164f0e570",
    },
    "supervised-2022.py": {
        "url": "https://raw.githubusercontent.com/google-deepmind/tapnet/10ffedb1ca8ed752321b6e6691482e2e66e580f0/supervised_point_prediction.py",
        "sha256": "9ce9168bb799872954cc60f8a607e93482e2f06c9e947b63a8f5be7366b2a7b3",
    },
}


def read_source(name, source_dir):
    meta = SOURCES[name]
    data = (
        (source_dir / name).read_bytes()
        if source_dir
        else urllib.request.urlopen(meta["url"], timeout=60).read()
    )
    actual = hashlib.sha256(data).hexdigest()
    if actual != meta["sha256"]:
        raise ValueError(f"Source hash mismatch: {name}: {actual}")
    return data.decode("utf-8")


def extract_function(source, name, namespace, class_name=None):
    tree = ast.parse(source)
    body = tree.body
    if class_name:
        body = next(n for n in body if isinstance(n, ast.ClassDef) and n.name == class_name).body
    node = next(n for n in body if isinstance(n, ast.FunctionDef) and n.name == name)
    future = ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)
    module = ast.fix_missing_locations(ast.Module(body=[future, node], type_ignores=[]))
    exec(compile(module, "<hash-verified-official-source>", "exec"), namespace)
    return namespace[name], {"first_line": node.lineno, "last_line": node.end_lineno}


def independent_score(sample, include_query=False, remove_all_query_frames=False):
    """Direct TP/FP/FN counts, independently expressing the stated alternatives."""
    q, gt, occ, pred, pred_occ = [
        sample[k]
        for k in ["query_points", "gt_tracks", "gt_occluded", "pred_tracks", "pred_occluded"]
    ]
    count = {
        "tp": 0,
        "fp": 0,
        "fn": 0,
        "position_correct": 0,
        "visible": 0,
        "occ_correct": 0,
        "evaluated": 0,
    }
    totals = []
    for threshold in [1, 2, 4, 8, 16]:
        c = count.copy()
        all_query_times = set(int(x) for x in q[0, :, 0])
        for n in range(gt.shape[1]):
            for t in range(gt.shape[2]):
                if not include_query and t == int(q[0, n, 0]):
                    continue
                if remove_all_query_frames and t in all_query_times:
                    continue
                visible, pred_visible = not occ[0, n, t], not pred_occ[0, n, t]
                close = float(np.linalg.norm(pred[0, n, t] - gt[0, n, t])) < threshold
                c["evaluated"] += 1
                c["occ_correct"] += int(visible == pred_visible)
                c["visible"] += int(visible)
                c["position_correct"] += int(visible and close)
                c["tp"] += int(visible and pred_visible and close)
                c["fp"] += int(pred_visible and (not visible or not close))
                c["fn"] += int(visible and (not pred_visible or not close))
        totals.append(c)
    return {
        "average_pts_within_thresh": float(
            np.mean([c["position_correct"] / c["visible"] for c in totals])
        ),
        "average_jaccard": float(
            np.mean([c["tp"] / (c["tp"] + c["fp"] + c["fn"]) for c in totals])
        ),
        "occlusion_accuracy": totals[0]["occ_correct"] / totals[0]["evaluated"],
        "counts_at_each_threshold": totals,
    }


def official_score(fn, sample):
    out = fn(**sample, query_mode="strided")
    return {
        k: float(out[k][0])
        for k in ["average_pts_within_thresh", "average_jaccard", "occlusion_accuracy"]
    }


def assert_close(actual, expected):
    for key in ["average_pts_within_thresh", "average_jaccard", "occlusion_accuracy"]:
        if not np.isclose(actual[key], expected[key], rtol=0, atol=1e-12):
            raise AssertionError((key, actual[key], expected[key]))


def make_sample(sampler, length):
    # A single source track yields one query at t=0 or two at t=0 and t=5.
    target = np.full((1, length, 2), [32.0, 64.0])
    occluded = np.zeros((1, length), dtype=bool)
    obs = sampler(occluded, target, np.zeros((length, 256, 256, 3), dtype=np.float32))
    assert obs["query_points"][0, :, 0].tolist() == list(range(0, length, 5))
    assert not np.any(obs["trackgroup"])
    return {
        "query_points": obs["query_points"],
        "gt_tracks": obs["target_points"],
        "gt_occluded": obs["occluded"],
        "pred_tracks": obs["target_points"].copy(),
        "pred_occluded": obs["occluded"].copy(),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--source-dir",
        type=Path,
        help="Optional directory of the three hash-pinned source files; otherwise fetch HTTPS into memory.",
    )
    ap.add_argument("--output", type=Path, default=Path(__file__).with_name("results.json"))
    args = ap.parse_args()
    sources = {name: read_source(name, args.source_dir) for name in SOURCES}
    fns, locations = {}, {}
    for name in ["evaluation-2022.py", "evaluation-current.py"]:
        fns[name], locations[name] = extract_function(
            sources[name], "compute_tapvid_metrics", {"np": np}
        )
    sampler, locations["2022_strided_sampler"] = extract_function(
        sources["evaluation-2022.py"], "sample_queries_strided", {"np": np}
    )
    cases = {}
    normal = make_sample(sampler, 3)
    cases["normal_all_correct"] = normal
    example = make_sample(sampler, 3)
    example["pred_tracks"][0, 0, 2, 0] += 32
    cases["example_one_later_error"] = example
    altered = {k: v.copy() for k, v in example.items()}
    altered["pred_tracks"][0, 0, 0, 0] += 32
    cases["negative_control_only_query_prediction_changed"] = altered
    two = make_sample(sampler, 6)
    two["pred_tracks"][0, 0, 5, 0] += 32
    two["pred_tracks"][0, 1, 0, 0] += 32
    cases["two_queries_distinguish_point_from_entire_frame"] = two
    results = {}
    for label, sample in cases.items():
        excluded = independent_score(sample)
        included = independent_score(sample, include_query=True)
        actual = {name: official_score(fn, sample) for name, fn in fns.items()}
        for value in actual.values():
            assert_close(value, excluded)
        results[label] = {
            "input": {k: v.tolist() for k, v in sample.items()},
            "independent_exclude_own_query_frame": excluded,
            "independent_include_own_query_frame": included,
            "official": actual,
        }
    results["two_queries_distinguish_point_from_entire_frame"][
        "independent_exclude_entire_set_of_query_frames"
    ] = independent_score(two, remove_all_query_frames=True)
    assert (
        results["two_queries_distinguish_point_from_entire_frame"][
            "independent_exclude_entire_set_of_query_frames"
        ]["average_pts_within_thresh"]
        == 1.0
    )
    assert np.isclose(
        results["two_queries_distinguish_point_from_entire_frame"]["official"][
            "evaluation-2022.py"
        ]["average_pts_within_thresh"],
        0.8,
    )
    # Run the real 2022 caller with an explicit synthetic inference stub. This
    # exercises its unchanged metric call; it is not neural model inference.
    ns = {
        "np": np,
        "evaluation_datasets": SimpleNamespace(compute_tapvid_metrics=fns["evaluation-2022.py"]),
        "huber_loss": lambda *a: 0.0,
        "tapnet_model": SimpleNamespace(TRAIN_SIZE=(3, 256, 256, 3)),
    }
    method, locations["supervised-2022.py"] = extract_function(
        sources["supervised-2022.py"], "_eval_batch", ns, "SupervisedPointPrediction"
    )

    class SyntheticInference:
        prediction_algo = "cost_volume_cycle_consistency"

        def _infer_batch(self, *args, **kwargs):
            return np.where(example["pred_occluded"], 1.0, -1.0), example["pred_tracks"], {}

    inp = {
        "synthetic": {
            "occluded": example["gt_occluded"],
            "target_points": example["gt_tracks"],
            "query_points": example["query_points"],
        }
    }
    metrics, _ = method(
        SyntheticInference(),
        None,
        None,
        inp,
        None,
        None,
        mode="eval_davis_points",
        input_key="synthetic",
    )
    integration = {
        k: float(metrics[k][0])
        for k in ["average_pts_within_thresh", "average_jaccard", "occlusion_accuracy"]
    }
    assert_close(integration, results["example_one_later_error"]["official"]["evaluation-2022.py"])
    for name in SOURCES:
        SOURCES[name]["function_location"] = locations[name]
    out = {
        "claim": "The public 2022 evaluation path and the pinned current metric exclude each query point at its own query frame. TAP-Vid arXiv v2 Appendix I p29 and NeurIPS 2022 supplement section 10 p14 state that the Kubric-VFS-Like baseline includes query points in evaluation.",
        "evidence_level": "Document-to-public-code mismatch plus executed synthetic controls; original table runtime/configuration not established.",
        "sources": SOURCES,
        "paper": {
            "url": "https://arxiv.org/abs/2211.03726v2",
            "pdf_sha256": "fa9e9e81d0736850f868829f7bf5217719841b56e20ded6d3ce2d0cfaaf4528b",
            "page": 29,
            "appendix": "I, Kubric-VFS-Like",
        },
        "formal_supplement": {
            "url": "https://papers.nips.cc/paper_files/paper/2022/file/58168e8a92994655d6da3939e7cc0918-Supplemental-Datasets_and_Benchmarks.zip",
            "zip_sha256": "a547e84339fe17808fb319d10be464e782f4de65c63542e827e2dd2c23689743",
            "pdf_sha256": "be20a4f6ead22ed68891e8e113b629dc2d1a82fb9fe187eaab54b9d44a9ba62c",
            "page": 14,
            "section": "10",
        },
        "author_context": "https://github.com/google-deepmind/tapnet/issues/113#issuecomment-2278651978",
        "cases": results,
        "integration_with_synthetic_inference": integration,
        "not_tested": [
            "No trained tracker, checkpoint, raw original predictions, table score recomputation, or ranking change.",
            "No claim that original internal experiments used the public open-source evaluator.",
            "Synthetic examples are illustrative metric checks, not benchmark performance.",
        ],
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__},
        "validation": {"all_assertions_passed": True, "tolerance": 1e-12},
        "license": {"original_script_and_text": "MITNC-1.0", "original_results": "CC BY 4.0"},
    }
    args.output.write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    print(
        json.dumps(
            {
                "output": str(args.output),
                "case_count": len(cases),
                "integration": integration,
                "all_assertions_passed": True,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main()
