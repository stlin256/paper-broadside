#!/usr/bin/env python3
"""Run a standard-library witness against fixed NGCF source files.

The witness reads the upstream files supplied with --upstream.  It does not
reproduce either upstream file in this directory.  Only selected functions are
loaded from the verified files through AST compilation.
"""

import argparse
import ast
import hashlib
import heapq
import json
import math
from pathlib import Path
from types import SimpleNamespace


EXPECTED_SHA256 = {
    "metrics.py": "a17e1ba4cba0ce81467f56279452f1311c3637e0d6a63e9cb60bf1709bf983c5",
    "batch_test.py": "5ea186fb85fbabafb65f1da263d9556524b7c1ade31f26ec5c1890e326b78abc",
}


class MiniArray:
    def __init__(self, values):
        self.values = list(values)
        self.size = len(self.values)

    def __getitem__(self, index):
        value = self.values[index]
        return MiniArray(value) if isinstance(index, slice) else value

    def __truediv__(self, other):
        if isinstance(other, MiniArray):
            return MiniArray(a / b for a, b in zip(self.values, other.values))
        return MiniArray(a / other for a in self.values)

    def __rtruediv__(self, other):
        if isinstance(other, MiniArray):
            return MiniArray(a / b for a, b in zip(other.values, self.values))
        return MiniArray(other / a for a in self.values)

    def __iter__(self):
        return iter(self.values)


class MiniNumpy:
    @staticmethod
    def asfarray(values):
        return MiniArray(float(value) for value in values)

    @staticmethod
    def asarray(values):
        return MiniArray(values)

    @staticmethod
    def array(values):
        return MiniArray(values)

    @staticmethod
    def arange(start, stop):
        return MiniArray(range(start, stop))

    @staticmethod
    def log2(values):
        return MiniArray(math.log2(value) for value in values)

    @staticmethod
    def sum(values):
        return sum(values.values if isinstance(values, MiniArray) else values)

    @staticmethod
    def mean(values):
        values = values.values if isinstance(values, MiniArray) else list(values)
        return sum(values) / len(values)


def load_functions(path, names, namespace):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    missing = [name for name in names if name not in found]
    if missing:
        raise AssertionError("missing upstream functions: " + ",".join(missing))
    for name in names:
        node = ast.fix_missing_locations(ast.Module(body=[found[name]], type_ignores=[]))
        exec(compile(node, filename=path.name, mode="exec"), namespace)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def standard_dcg(values, k, method=1):
    values = [float(value) for value in values[:k]]
    if not values:
        return 0.0
    if method == 0:
        return values[0] + sum(value / math.log2(index + 2) for index, value in enumerate(values[1:]))
    if method == 1:
        return sum(value / math.log2(index + 2) for index, value in enumerate(values))
    raise ValueError("method must be 0 or 1.")


def standard_ndcg(full_ranked_relevance, k):
    actual = standard_dcg(full_ranked_relevance, k)
    ideal = standard_dcg(sorted(full_ranked_relevance, reverse=True), k)
    return 0.0 if ideal == 0.0 else actual / ideal


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, type=Path)
    args = parser.parse_args()

    upstream = args.upstream
    metrics_path = upstream / "NGCF" / "utility" / "metrics.py"
    batch_path = upstream / "NGCF" / "utility" / "batch_test.py"
    paths = {"metrics.py": metrics_path, "batch_test.py": batch_path}
    actual_hashes = {name: sha256(path) for name, path in paths.items()}
    if actual_hashes != EXPECTED_SHA256:
        raise SystemExit(json.dumps({"error": "upstream SHA-256 mismatch", "actual": actual_hashes}, sort_keys=True))

    metrics_ns = {"np": MiniNumpy}
    load_functions(
        metrics_path,
        ["dcg_at_k", "ndcg_at_k", "precision_at_k", "recall_at_k", "hit_at_k"],
        metrics_ns,
    )
    batch_ns = {
        "heapq": heapq,
        "get_auc": lambda item_score, user_pos_test: 0.0,
        "metrics": SimpleNamespace(
            precision_at_k=metrics_ns["precision_at_k"],
            recall_at_k=metrics_ns["recall_at_k"],
            ndcg_at_k=metrics_ns["ndcg_at_k"],
            hit_at_k=metrics_ns["hit_at_k"],
        ),
        "np": MiniNumpy,
    }
    load_functions(batch_path, ["ranklist_by_heapq", "ranklist_by_sorted", "get_performance"], batch_ns)

    ranklist_by_heapq = batch_ns["ranklist_by_heapq"]
    ranklist_by_sorted = batch_ns["ranklist_by_sorted"]
    get_performance = batch_ns["get_performance"]
    upstream_ndcg = metrics_ns["ndcg_at_k"]
    upstream_dcg = metrics_ns["dcg_at_k"]

    user_pos_test = {1, 2}
    test_items = [1, 2, 3, 4]
    rankings = {
        "normal_all_positive_in_top_k": {1: 0.9, 2: 0.8, 3: 0.7, 4: 0.1},
        "counterexample_one_positive_below_cutoff": {1: 0.9, 3: 0.8, 2: 0.7, 4: 0.1},
        "zero_relevance_in_top_k": {3: 0.9, 4: 0.8, 1: 0.7, 2: 0.6},
    }
    cases = {}
    for name, rating in rankings.items():
        relevance, _ = ranklist_by_sorted(user_pos_test, test_items, rating, [2])
        full_relevance = [1 if item in user_pos_test else 0 for item, _ in sorted(rating.items(), key=lambda pair: pair[1], reverse=True)]
        official_result = get_performance(user_pos_test, relevance, 0.0, [2])["ndcg"][0]
        expected_result = standard_ndcg(full_relevance, 2)
        cases[name] = {
            "relevance_from_ranklist_by_sorted": relevance,
            "full_relevance_in_score_order": full_relevance,
            "upstream_ndcg_at_2": official_result,
            "standard_ndcg_at_2": expected_result,
            "difference": official_result - expected_result,
        }

    boundary = {
        "empty_dcg": upstream_dcg([], 2),
        "method_zero_dcg": upstream_dcg([1, 0], 2, method=0),
        "zero_denominator_ndcg": upstream_ndcg([0, 0], 2),
        "zero_length_dcg": upstream_dcg([1, 0], 0),
    }
    try:
        upstream_dcg([1], 1, method=2)
    except ValueError as exc:
        boundary["invalid_method_error"] = str(exc)
    else:
        raise AssertionError("invalid method did not raise")

    counterexample = cases["counterexample_one_positive_below_cutoff"]
    if not math.isclose(counterexample["upstream_ndcg_at_2"], 1.0, rel_tol=0.0, abs_tol=1e-12):
        raise AssertionError(counterexample)
    expected = 1.0 / (1.0 + 1.0 / math.log2(3.0))
    if not math.isclose(counterexample["standard_ndcg_at_2"], expected, rel_tol=0.0, abs_tol=1e-12):
        raise AssertionError(counterexample)
    if not math.isclose(cases["normal_all_positive_in_top_k"]["upstream_ndcg_at_2"], 1.0, rel_tol=0.0, abs_tol=1e-12):
        raise AssertionError(cases)
    if boundary != {
        "empty_dcg": 0.0,
        "method_zero_dcg": 1.0,
        "zero_denominator_ndcg": 0.0,
        "zero_length_dcg": 0.0,
        "invalid_method_error": "method must be 0 or 1.",
    }:
        raise AssertionError(boundary)

    def extended_case(name, positive_positions):
        # Positions are one-based in score order among 101 candidates.
        rating = {item: float(101 - item) for item in range(1, 102)}
        user_pos = set(positive_positions)
        test_items = list(range(1, 102))
        branch_results = {}
        for branch_name, ranklist in {
            "ranklist_by_heapq": ranklist_by_heapq,
            "ranklist_by_sorted": ranklist_by_sorted,
        }.items():
            relevance, auc = ranklist(user_pos, test_items, rating, [100])
            official = get_performance(user_pos, relevance, 0.0, [20])["ndcg"][0]
            full_relevance = [1 if item in user_pos else 0 for item, _ in sorted(rating.items(), key=lambda pair: pair[1], reverse=True)]
            standard = standard_ndcg(full_relevance, 20)
            branch_results[branch_name] = {
                "truncated_relevance_length": len(relevance),
                "truncated_positive_positions": [index + 1 for index, value in enumerate(relevance) if value],
                "upstream_ndcg_at_20": official,
                "full_candidate_standard_ndcg_at_20": standard,
                "difference": official - standard,
            }
        return branch_results

    extended_cases = {
        "positives_at_1_and_100": extended_case("positives_at_1_and_100", [1, 100]),
        "positives_at_1_and_101": extended_case("positives_at_1_and_101", [1, 101]),
    }
    # Contrast changing only Ks=[2] -> Ks=[2,4] on the identical 4-item ranking (positives at ranks 1 and 3).
    same_rating = {1: 4.0, 2: 3.0, 3: 2.0, 4: 1.0}
    same_pos = {1, 3}
    same_items = [1, 2, 3, 4]
    rel_k2, _ = ranklist_by_sorted(same_pos, same_items, same_rating, [2])
    rel_k24, _ = ranklist_by_sorted(same_pos, same_items, same_rating, [2, 4])
    ndcg2_from_k2 = get_performance(same_pos, rel_k2, 0.0, [2])["ndcg"][0]
    ndcg2_from_k24 = get_performance(same_pos, rel_k24, 0.0, [2, 4])["ndcg"][0]
    expected_0613 = 1.0 / (1.0 + 1.0 / math.log2(3.0))
    if not math.isclose(ndcg2_from_k2, 1.0, rel_tol=0.0, abs_tol=1e-12):
        raise AssertionError(("ks_2", ndcg2_from_k2))
    if not math.isclose(ndcg2_from_k24, expected_0613, rel_tol=0.0, abs_tol=1e-12):
        raise AssertionError(("ks_2_4", ndcg2_from_k24))
    ks_sensitivity_case = {
        "ranking_positive_positions": [1, 3],
        "Ks_2_truncated_relevance": rel_k2,
        "Ks_2_upstream_ndcg_at_2": ndcg2_from_k2,
        "Ks_2_4_truncated_relevance": rel_k24,
        "Ks_2_4_upstream_ndcg_at_2": ndcg2_from_k24,
        "full_candidate_standard_ndcg_at_2": expected_0613,
    }
    for case_name, branch_results in extended_cases.items():
        for branch_name, values in branch_results.items():
            if case_name == "positives_at_1_and_100":
                if not math.isclose(values["upstream_ndcg_at_20"], expected_0613, rel_tol=0.0, abs_tol=1e-12):
                    raise AssertionError((case_name, branch_name, values))
                if not math.isclose(values["full_candidate_standard_ndcg_at_20"], expected_0613, rel_tol=0.0, abs_tol=1e-12):
                    raise AssertionError((case_name, branch_name, values))
            else:
                if not math.isclose(values["upstream_ndcg_at_20"], 1.0, rel_tol=0.0, abs_tol=1e-12):
                    raise AssertionError((case_name, branch_name, values))
                if not math.isclose(values["full_candidate_standard_ndcg_at_20"], expected_0613, rel_tol=0.0, abs_tol=1e-12):
                    raise AssertionError((case_name, branch_name, values))

    output = {
        "upstream_sha256": actual_hashes,
        "default_configuration": {
            "Ks": [20, 40, 60, 80, 100],
            "test_flag": "part",
            "default_branch": "ranklist_by_heapq",
            "both_ranklist_branches_truncate_at": 100,
        },
        "cases": cases,
        "ks_2_vs_ks_2_4_contrast": ks_sensitivity_case,
        "extended_101_candidate_cases": extended_cases,
        "boundary_branches": boundary,
        "assertions": {
            "normal_matches_standard": True,
            "counterexample_exposes_dynamic_denominator": True,
            "all_boundary_branches_checked": True,
        },
    }
    print(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
