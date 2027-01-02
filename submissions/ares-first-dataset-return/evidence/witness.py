#!/usr/bin/env python3
"""AST witness for the ARES multi-dataset result-selection defect.
Only Python's standard library is used. Third-party source is fetched in memory.
"""
import ast
import hashlib
import json
import urllib.request
from pathlib import Path

OLD_COMMIT = "86f1c3d7d022de8fcaddb623bac758fb0c592507"
FIX_COMMIT = "8396a800cd67d193e32c1c5241bc37dab6cc800d"
PATH = "ares/RAG_Automatic_Evaluation/LLMJudge_RAG_Compared_Scoring.py"
BASE = "https://raw.githubusercontent.com/stanford-futuredata/ARES/{}/{}"
OLD_SHA256 = "b7df474283468d3d2234b46f7c9349ac02d189a7429dd6172486daedeea1d756"
FIX_SHA256 = "7e8d9a772a9a756fb675bd5575238e9b6212d3c12cfd75a2a30e616125e4d36e"
OUTER_PATH = "ares/rag_scoring.py"
OUTER_OLD_SHA256 = "ce55791a756afaba06d340ae61efc02f01c46b3b067ed9ac4012ae0e4682033d"
OUTER_FIX_SHA256 = "6a41881e65b67f7bb18a8cc4afdfb43956176035f8ba513d6a0f7af10f4a904b"


def fetch(commit, rel_path):
    url = BASE.format(commit, rel_path)
    request = urllib.request.Request(url, headers={"User-Agent": "paper-broadside-witness/1"})
    with urllib.request.urlopen(request, timeout=30) as response:
        data = response.read()
        status = response.status
    if status != 200:
        raise RuntimeError(f"HTTP {status}: {url}")
    return url, data


def inspect_outer(source):
    tree = ast.parse(source.decode("utf-8"), filename=OUTER_PATH)
    fn = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "rag_scoring_config")
    dataset_loop = next(
        node for node in ast.walk(fn)
        if isinstance(node, ast.For)
        and isinstance(node.iter, ast.Name)
        and node.iter.id == "evaluation_datasets"
    )
    inside = [node.lineno for node in ast.walk(dataset_loop) if isinstance(node, ast.Return)]
    all_returns = [node.lineno for node in ast.walk(fn) if isinstance(node, ast.Return)]
    return {
        "function": fn.name,
        "function_lines": [fn.lineno, fn.end_lineno],
        "evaluation_datasets_loop_lines": [dataset_loop.lineno, dataset_loop.end_lineno],
        "all_return_lines": sorted(all_returns),
        "returns_inside_evaluation_datasets_loop": sorted(inside),
    }


def load_function(source, ppi_interval_box):
    tree = ast.parse(source.decode("utf-8"), filename=PATH)
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "evaluate_and_scoring_data")
    module = ast.Module(body=[node], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {
        "dict": dict,
        "len": len,
        "sum": sum,
        "str": str,
        "int": int,
        "sys": __import__("sys"),
        "tqdm": DummyTqdm,
        "print": lambda *args, **kwargs: None,
        "calculate_ppi": lambda *args: (list(ppi_interval_box[0]), [0.0, 0.0], [0.0, 0.0]),
    }
    exec(compile(module, PATH, "exec"), namespace)
    return namespace["evaluate_and_scoring_data"], node.lineno, node.end_lineno


class DummyTqdm:
    def __init__(self, iterable, **kwargs):
        self.iterable = iterable
    def __enter__(self):
        return self
    def __exit__(self, exc_type, exc, tb):
        return False
    def __iter__(self):
        return iter(self.iterable)
    def update(self, amount):
        pass


class FakeValues(list):
    def astype(self, _kind):
        return self


class NullMask:
    def __init__(self, is_all_null):
        self._is_all_null = is_all_null
    def all(self):
        return self._is_all_null


class FakeColumn:
    def __init__(self, values, all_null=False):
        self.values = FakeValues(values)
        self._all_null = all_null
    def isnull(self):
        return NullMask(self._all_null)
    def tolist(self):
        return list(self.values)


class FakeFrame:
    def __init__(self, label_values, all_null_labels=False):
        n = len(label_values)
        self.columns = {"Context_Relevance_Label", "prediction"}
        self._data = {
            "Context_Relevance_Label": FakeColumn(label_values, all_null=all_null_labels),
            "prediction": FakeColumn([1] * n),
        }
    def __len__(self):
        return len(self._data["prediction"].values)
    def __getitem__(self, key):
        return self._data[key]
    def __setitem__(self, key, values):
        self._data[key] = FakeColumn(list(values))
        self.columns.add(key)


class FakeTensor:
    def detach(self):
        return self
    def cpu(self):
        return self
    def numpy(self):
        return self
    def tolist(self):
        return [1, 0]


class FakeModel:
    def eval(self):
        pass


# Internally consistent synthetic datasets:
# A: CI=[0.1, 0.3] -> midpoint 0.2; 4 binary labels [1,0,0,0] -> ratio 0.25; accuracy 0.25
# B: CI=[0.7, 0.9] -> midpoint 0.8; 5 binary labels [1,1,1,1,0] -> ratio 0.80; accuracy 0.8
DATASET_A = {
    "name": "first.tsv",
    "ci": [0.1, 0.3],
    "expected_prediction": 0.2,
    "labels": [1, 0, 0, 0],
    "expected_ratio": 0.25,
    "accuracy": 0.25,
    "all_null_labels": False,
}
DATASET_B = {
    "name": "second.tsv",
    "ci": [0.7, 0.9],
    "expected_prediction": 0.8,
    "labels": [1, 1, 1, 1, 0],
    "expected_ratio": 0.8,
    "accuracy": 0.8,
    "all_null_labels": False,
}
DATASET_NO_GT = {
    "name": "unlabeled_only.tsv",
    "ci": [0.4, 0.6],
    "expected_prediction": 0.5,
    "labels": [None, None, None],
    "expected_ratio": None,
    "accuracy": 0.6,
    "all_null_labels": True,
}


def summarize_result(result):
    return {
        "ARES_Prediction": round(result["ARES_Prediction"], 12),
        "ARES_Confidence_Interval": result["ARES_Confidence_Interval"],
        "Number_of_Examples_in_Evaluation_Set": result["Number_of_Examples_in_Evaluation_Set"],
        "Ground_Truth_Performance": result["Ground_Truth_Performance"],
        "ARES_LLM_Judge_Accuracy_on_Ground_Truth_Labels": result["ARES_LLM_Judge_Accuracy_on_Ground_Truth_Labels"],
        "Evaluation_Set": result.get("Evaluation_Set"),
        "has_ground_truth_keys": (
            "Ground_Truth_Performance" in result
            and "ARES_LLM_Judge_Accuracy_on_Ground_Truth_Labels" in result
        ),
    }


def run_sequence(source, datasets):
    ppi_box = [[0.0, 0.0]]
    fn, start, end = load_function(source, ppi_box)
    labeled = FakeFrame([1, 0])
    # Shared accumulator lists start empty, matching a multi-dataset caller loop.
    shared_lists = {
        "LLM_judge_ratio_predictions": [],
        "validation_set_lengths": [],
        "validation_set_ratios": [],
        "ppi_confidence_intervals": [],
        "accuracy_scores": [],
    }
    rounds = []
    for ds in datasets:
        ppi_box[0] = list(ds["ci"])
        unlabeled = FakeFrame(ds["labels"], all_null_labels=ds["all_null_labels"])
        params = {
            "test_set": unlabeled,
            "Y_labeled_predictions": FakeTensor(),
            "Y_labeled_dataset": labeled,
            "Y_labeled_dataloader": [],
            "Yhat_unlabeled_dataset": unlabeled,
            "alpha": 0.05,
            "num_trials": 1,
            "model": FakeModel(),
            "device": "cpu",
            "model_choice": "stub",
            "context_relevance_system_prompt": None,
            "answer_faithfulness_system_prompt": None,
            "answer_relevance_system_prompt": None,
            "few_shot_examples": None,
            "metric": None,
            "prediction_column": "prediction",
            "label_column": "Context_Relevance_Label",
            "test_set_selection": ds["name"],
            "results": {"accuracy": ds["accuracy"]},
            "checkpoint": "checkpoint-stub",
            "llm_judge": "gpt-stub",
            "vllm": False,
            "host_url": None,
            "request_delay": 0,
            "debug_mode": False,
            "prediction_filepath": "None",
            **shared_lists,
        }
        res = fn(params)
        rounds.append({
            "called_dataset": ds["name"],
            "expected_current": {
                "ARES_Prediction": ds["expected_prediction"],
                "ARES_Confidence_Interval": ds["ci"],
                "Number_of_Examples_in_Evaluation_Set": len(ds["labels"]),
                "Ground_Truth_Performance": ds["expected_ratio"],
                "ARES_LLM_Judge_Accuracy_on_Ground_Truth_Labels": None if ds["all_null_labels"] else ds["accuracy"],
            },
            "returned": summarize_result(res),
        })
    return rounds, [start, end]


def main():
    old_url, old_source = fetch(OLD_COMMIT, PATH)
    fix_url, fix_source = fetch(FIX_COMMIT, PATH)
    outer_old_url, outer_old_source = fetch(OLD_COMMIT, OUTER_PATH)
    outer_fix_url, outer_fix_source = fetch(FIX_COMMIT, OUTER_PATH)
    old_hash = hashlib.sha256(old_source).hexdigest()
    fix_hash = hashlib.sha256(fix_source).hexdigest()
    outer_old_hash = hashlib.sha256(outer_old_source).hexdigest()
    outer_fix_hash = hashlib.sha256(outer_fix_source).hexdigest()
    assert old_hash == OLD_SHA256, (old_hash, OLD_SHA256)
    assert fix_hash == FIX_SHA256, (fix_hash, FIX_SHA256)
    assert outer_old_hash == OUTER_OLD_SHA256, (outer_old_hash, OUTER_OLD_SHA256)
    assert outer_fix_hash == OUTER_FIX_SHA256, (outer_fix_hash, OUTER_FIX_SHA256)

    outer_old = inspect_outer(outer_old_source)
    outer_fix = inspect_outer(outer_fix_source)
    assert outer_old["returns_inside_evaluation_datasets_loop"] == [165], outer_old
    assert outer_fix["returns_inside_evaluation_datasets_loop"] == [], outer_fix

    old_ab, old_lines = run_sequence(old_source, [DATASET_A, DATASET_B])
    fix_ab, fix_lines = run_sequence(fix_source, [DATASET_A, DATASET_B])
    old_ba, _ = run_sequence(old_source, [DATASET_B, DATASET_A])
    fix_ba, _ = run_sequence(fix_source, [DATASET_B, DATASET_A])
    old_no_gt, _ = run_sequence(old_source, [DATASET_NO_GT])
    fix_no_gt, _ = run_sequence(fix_source, [DATASET_NO_GT])

    assertions = {
        "order_AB_round1_both_match_A": (
            old_ab[0]["returned"]["ARES_Prediction"] == 0.2
            and fix_ab[0]["returned"]["ARES_Prediction"] == 0.2
        ),
        "order_AB_round2_old_returns_A": (
            old_ab[1]["returned"]["ARES_Prediction"] == 0.2
            and old_ab[1]["returned"]["Number_of_Examples_in_Evaluation_Set"] == 4
            and old_ab[1]["returned"]["Ground_Truth_Performance"] == 0.25
        ),
        "order_AB_round2_fixed_returns_B": (
            fix_ab[1]["returned"]["ARES_Prediction"] == 0.8
            and fix_ab[1]["returned"]["Number_of_Examples_in_Evaluation_Set"] == 5
            and fix_ab[1]["returned"]["Ground_Truth_Performance"] == 0.8
            and fix_ab[1]["returned"]["Evaluation_Set"] == "second.tsv"
        ),
        "order_BA_round2_old_returns_B": (
            old_ba[1]["returned"]["ARES_Prediction"] == 0.8
            and old_ba[1]["returned"]["Number_of_Examples_in_Evaluation_Set"] == 5
            and old_ba[1]["returned"]["Ground_Truth_Performance"] == 0.8
        ),
        "order_BA_round2_fixed_returns_A": (
            fix_ba[1]["returned"]["ARES_Prediction"] == 0.2
            and fix_ba[1]["returned"]["Number_of_Examples_in_Evaluation_Set"] == 4
            and fix_ba[1]["returned"]["Ground_Truth_Performance"] == 0.25
            and fix_ba[1]["returned"]["Evaluation_Set"] == "first.tsv"
        ),
        "no_ground_truth_keeps_keys_with_None": (
            old_no_gt[0]["returned"]["has_ground_truth_keys"]
            and old_no_gt[0]["returned"]["Ground_Truth_Performance"] is None
            and old_no_gt[0]["returned"]["ARES_LLM_Judge_Accuracy_on_Ground_Truth_Labels"] is None
            and fix_no_gt[0]["returned"]["has_ground_truth_keys"]
            and fix_no_gt[0]["returned"]["Ground_Truth_Performance"] is None
            and fix_no_gt[0]["returned"]["ARES_LLM_Judge_Accuracy_on_Ground_Truth_Labels"] is None
        ),
    }
    assert all(assertions.values()), assertions

    output = {
        "outer_call_chain": {
            "old": {"url": outer_old_url, "sha256": outer_old_hash, **outer_old},
            "fixed": {"url": outer_fix_url, "sha256": outer_fix_hash, **outer_fix},
            "interpretation": "The pinned old outer function returns at line 165 inside the evaluation_datasets loop, so it cannot naturally reach a second dataset. The inner [0] witness is conditional on a caller reusing the five accumulator lists across multiple datasets.",
        },
        "inner_sources": {
            "old": {"url": old_url, "sha256": old_hash, "function_lines": old_lines},
            "fixed": {"url": fix_url, "sha256": fix_hash, "function_lines": fix_lines},
        },
        "two_round_order_AB": {"old": old_ab, "fixed": fix_ab},
        "two_round_order_BA": {"old": old_ba, "fixed": fix_ba},
        "ground_truth_false_control": {"old": old_no_gt[0], "fixed": fix_no_gt[0]},
        "assertions": assertions,
    }
    rendered = json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    Path(__file__).with_name("witness-output.txt").write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
