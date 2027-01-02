#!/usr/bin/env python3
"""Reproducible verification script for EmoBox unreset `self.error_metrics` bug.

Audits emo-box/EmoBox (target commit 39c306b37302e6696d4622e23da2d32418a30491)
using Python 3 standard library only (zero external dependencies):
1. AST-inspects `examples/sb/train.py` (`EmoIdBrain`) and
   `examples/sb/scoring_metric.py` to verify line ranges, checkpoint saving,
   and that `self.on_stage_start(sb.Stage.TEST, epoch=None)` (which resets
   `self.error_metrics = []`) is called once OUTSIDE `for checkpoint in checkpoints:`,
   while `self.error_metrics` is never reset inside the loop or `on_stage_end`.
2. Extracts the verbatim AST of `EmoIdBrain` methods (`compute_objectives`,
   `on_stage_start`, `on_stage_end`, `evaluate`) and `scoring_metric.py`
   functions (`go_through_error_metrics`, `scoring_all`, `scoring_ua_wa`,
   `ComputePerformance`, `output_score`, `WriteScore`) and executes minimal
   deterministic multi-epoch evaluation reproductions on URDU-scale (N=100,
   4x25 balanced) and TESS-scale (N=700, 7x100 balanced) test sets.
3. Reads the repository's actual `data/<dataset>/fold_*/...jsonl` and
   `data/track2/*_selected_balenced.jsonl` splits to verify exact test set
   sizes and class distributions, and checks single-pass grid feasibility
   against published Table 4 (URDU, TESS, and optionally all 32 datasets via
   `--tex`) and Table 5 (Cross-Corpus, N=240, 120 cells).

License: MIT (original verification script).
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import tempfile
import types
from collections import Counter
from pathlib import Path
from typing import Any


EXPECTED_COMMIT = "39c306b37302e6696d4622e23da2d32418a30491"

# Exact published values transcribed from arXiv:2406.07162v1 (template.tex) /
# INTERSPEECH 2024 (doi:10.21437/Interspeech.2024-788) for standalone checks.
# When `--tex` is supplied, the script parses template.tex directly and asserts
# exact agreement with these tables as well as auditing all 32 datasets.
PUBLISHED_TABLE4_URDU: list[tuple[str, float, float, float]] = [
    ("wav2vec 2.0 base", 87.50, 87.50, 87.57),
    ("HuBERT base", 88.41, 88.41, 88.40),
    ("HuBERT large", 81.75, 81.75, 81.66),
    ("WavLM base", 82.82, 82.82, 82.85),
    ("WavLM large", 86.61, 86.61, 86.64),
    ("data2vec base", 65.42, 65.42, 65.35),
    ("data2vec large", 64.81, 64.81, 64.93),
    ("data2vec 2.0 base", 69.97, 69.97, 69.91),
    ("data2vec 2.0 large", 78.10, 78.10, 78.10),
    ("Whisper large v3", 82.52, 82.52, 82.41),
]

PUBLISHED_TABLE4_TESS: list[tuple[str, float, float, float]] = [
    ("wav2vec 2.0 base", 97.92, 97.92, 97.92),
    ("HuBERT base", 99.62, 99.62, 99.62),
    ("HuBERT large", 99.86, 99.86, 99.86),
    ("WavLM base", 99.10, 99.10, 99.10),
    ("WavLM large", 99.78, 99.78, 99.78),
    ("data2vec base", 94.67, 94.67, 94.65),
    ("data2vec large", 96.89, 96.89, 96.89),
    ("data2vec 2.0 base", 98.55, 98.55, 98.55),
    ("data2vec 2.0 large", 99.54, 99.54, 99.54),
    ("Whisper large v3", 99.96, 99.96, 99.96),
]

# Published Table 5: dict[(model, test_corpus, train_corpus)] -> accuracy (%)
# Horizontal direction = training sets (I, M, R, S); vertical = test sets (I, M, R, S).
PUBLISHED_TABLE5_ROWS: list[tuple[str, dict[str, dict[str, float]]]] = [
    (
        "wav2vec 2.0 base",
        {
            "I": {"M": 29.78, "R": 18.25, "S": 28.84},
            "M": {"I": 22.50, "R": 31.39, "S": 35.24},
            "R": {"I": 27.15, "M": 23.20, "S": 33.77},
            "S": {"I": 31.34, "M": 29.19, "R": 21.36},
        },
    ),
    (
        "Whisper large v3",
        {
            "I": {"M": 46.14, "R": 38.24, "S": 46.12},
            "M": {"I": 51.42, "R": 47.00, "S": 36.44},
            "R": {"I": 48.12, "M": 40.68, "S": 66.91},
            "S": {"I": 49.30, "M": 42.18, "R": 49.63},
        },
    ),
    (
        "HuBERT base",
        {
            "I": {"M": 37.32, "R": 22.63, "S": 35.88},
            "M": {"I": 38.31, "R": 31.60, "S": 32.67},
            "R": {"I": 42.00, "M": 33.43, "S": 43.47},
            "S": {"I": 39.39, "M": 29.03, "R": 38.41},
        },
    ),
    (
        "HuBERT large",
        {
            "I": {"M": 44.60, "R": 15.03, "S": 39.99},
            "M": {"I": 44.69, "R": 38.22, "S": 43.74},
            "R": {"I": 36.18, "M": 25.02, "S": 56.96},
            "S": {"I": 42.81, "M": 31.54, "R": 31.92},
        },
    ),
    (
        "WavLM base",
        {
            "I": {"M": 38.25, "R": 27.80, "S": 39.40},
            "M": {"I": 46.30, "R": 21.38, "S": 35.75},
            "R": {"I": 30.78, "M": 29.58, "S": 43.24},
            "S": {"I": 34.00, "M": 27.40, "R": 27.38},
        },
    ),
    (
        "WavLM large",
        {
            "I": {"M": 48.59, "R": 34.16, "S": 35.53},
            "M": {"I": 39.06, "R": 23.06, "S": 25.74},
            "R": {"I": 44.03, "M": 33.90, "S": 63.35},
            "S": {"I": 43.69, "M": 34.10, "R": 36.69},
        },
    ),
    (
        "data2vec base",
        {
            "I": {"M": 43.86, "R": 40.46, "S": 32.53},
            "M": {"I": 42.57, "R": 24.16, "S": 24.33},
            "R": {"I": 22.28, "M": 20.32, "S": 27.02},
            "S": {"I": 29.41, "M": 31.96, "R": 34.68},
        },
    ),
    (
        "data2vec large",
        {
            "I": {"M": 44.99, "R": 39.03, "S": 36.88},
            "M": {"I": 40.62, "R": 29.10, "S": 31.57},
            "R": {"I": 26.50, "M": 26.73, "S": 32.54},
            "S": {"I": 26.82, "M": 24.05, "R": 16.96},
        },
    ),
    (
        "data2vec 2.0 base",
        {
            "I": {"M": 44.96, "R": 30.52, "S": 31.40},
            "M": {"I": 42.35, "R": 33.32, "S": 30.42},
            "R": {"I": 30.77, "M": 26.80, "S": 37.31},
            "S": {"I": 29.12, "M": 35.29, "R": 19.24},
        },
    ),
    (
        "data2vec 2.0 large",
        {
            "I": {"M": 47.43, "R": 17.80, "S": 29.67},
            "M": {"I": 41.75, "R": 31.80, "S": 29.66},
            "R": {"I": 38.79, "M": 34.21, "S": 35.43},
            "S": {"I": 36.39, "M": 37.79, "R": 23.58},
        },
    ),
]

DATASET_DIR_MAP: dict[str, str] = {
    "AESDD": "aesdd",
    "ASED": "ased",
    "ASVP-ESD": "asvpesd",
    "CaFE": "cafe",
    "CASIA": "casia",
    "CREMA-D": "cremad",
    "EMNS": "emns",
    "EmoDB": "emodb",
    "EmoV-DB": "emovdb",
    "EMOVO": "emovo",
    "Emozionalmente": "emozionalmente",
    "eNTERFACE": "enterface",
    "ESD": "esd",
    "IEMOCAP": "iemocap",
    "JL-Corpus": "jlcorpus",
    "M3ED": "m3ed",
    "MEAD": "mead",
    "MELD": "meld",
    "MER2023": "mer2023",
    "MESD": "mesd",
    "MSP-Podcast": "msppodcast",
    "Oreau": "oreau",
    "PAVOQUE": "pavoque",
    "Polish": "polish",
    "RAVDESS": "ravdess",
    "RESD": "resd",
    "SAVEE": "savee",
    "ShEMO": "shemo",
    "SUBESCO": "subesco",
    "TESS": "tess",
    "TurEV-DB": "turevdb",
    "URDU": "urdu",
}


def get_git_commit(repo_dir: Path) -> str | None:
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except Exception:
        return None


def _is_attr_call(node: ast.AST, attr_name: str, obj_name: str | None = None) -> bool:
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if not isinstance(func, ast.Attribute) or func.attr != attr_name:
        return False
    if obj_name is None:
        return True
    return isinstance(func.value, ast.Name) and func.value.id == obj_name


def _is_self_attr(node: ast.AST, attr_name: str) -> bool:
    return (
        isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "self"
        and node.attr == attr_name
    )


def ast_audit_code(repo_dir: Path) -> dict[str, Any]:
    """Statically inspect `examples/sb/train.py` and `examples/sb/scoring_metric.py`."""
    train_path = repo_dir / "examples" / "sb" / "train.py"
    metric_path = repo_dir / "examples" / "sb" / "scoring_metric.py"

    train_tree = ast.parse(train_path.read_text(encoding="utf-8"), filename="examples/sb/train.py")
    metric_tree = ast.parse(
        metric_path.read_text(encoding="utf-8"), filename="examples/sb/scoring_metric.py"
    )

    brain_cls = next(
        (n for n in train_tree.body if isinstance(n, ast.ClassDef) and n.name == "EmoIdBrain"),
        None,
    )
    if brain_cls is None:
        raise RuntimeError("EmoIdBrain class not found in examples/sb/train.py")

    methods: dict[str, ast.FunctionDef] = {
        n.name: n for n in brain_cls.body if isinstance(n, ast.FunctionDef)
    }
    method_lines = {
        name: [fn.lineno, fn.end_lineno or fn.lineno]
        for name, fn in methods.items()
        if name in ("compute_objectives", "on_stage_start", "on_stage_end", "evaluate")
    }

    # Check on_stage_start: sets self.error_metrics = []
    reset_lines_in_on_stage_start: list[int] = []
    for node in ast.walk(methods["on_stage_start"]):
        if isinstance(node, ast.Assign):
            if any(_is_self_attr(t, "error_metrics") for t in node.targets):
                reset_lines_in_on_stage_start.append(node.lineno)

    # Check compute_objectives: appends to self.error_metrics
    append_lines_in_compute_objectives: list[int] = []
    for node in ast.walk(methods["compute_objectives"]):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr == "append" and _is_self_attr(node.func.value, "error_metrics"):
                append_lines_in_compute_objectives.append(node.lineno)

    # Check on_stage_end: save_checkpoint vs save_and_keep_only, scoring calls, any error_metrics reset
    save_checkpoint_lines: list[int] = []
    save_and_keep_only_lines: list[int] = []
    scoring_calls_in_on_stage_end: list[dict[str, Any]] = []
    error_metrics_resets_in_on_stage_end: list[int] = []
    for node in ast.walk(methods["on_stage_end"]):
        if _is_attr_call(node, "save_checkpoint"):
            save_checkpoint_lines.append(node.lineno)
        if _is_attr_call(node, "save_and_keep_only"):
            save_and_keep_only_lines.append(node.lineno)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in ("scoring_ua_wa", "scoring_all"):
                scoring_calls_in_on_stage_end.append({"func": node.func.id, "line": node.lineno})
        if isinstance(node, ast.Assign) and any(
            _is_self_attr(t, "error_metrics") for t in node.targets
        ):
            error_metrics_resets_in_on_stage_end.append(node.lineno)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr == "clear" and _is_self_attr(node.func.value, "error_metrics"):
                error_metrics_resets_in_on_stage_end.append(node.lineno)

    # Check evaluate(): locate `for checkpoint in checkpoints:` and inspect calls inside vs outside
    eval_fn = methods["evaluate"]
    ckpt_loop = None
    for stmt in eval_fn.body:
        if (
            isinstance(stmt, ast.For)
            and isinstance(stmt.target, ast.Name)
            and stmt.target.id == "checkpoint"
            and isinstance(stmt.iter, ast.Name)
            and stmt.iter.id == "checkpoints"
        ):
            ckpt_loop = stmt
            break
    if ckpt_loop is None:
        raise RuntimeError("`for checkpoint in checkpoints:` loop not found in evaluate()")

    loop_range = [ckpt_loop.lineno, ckpt_loop.end_lineno or ckpt_loop.lineno]

    def _in_loop(lineno: int) -> bool:
        return loop_range[0] <= lineno <= loop_range[1]

    on_stage_start_calls: list[dict[str, Any]] = []
    on_stage_end_calls: list[dict[str, Any]] = []
    error_metrics_mutations_in_loop: list[int] = []
    avg_test_loss_resets_in_loop: list[int] = []
    step_resets_in_loop: list[int] = []

    for node in ast.walk(eval_fn):
        if _is_attr_call(node, "on_stage_start", "self"):
            on_stage_start_calls.append(
                {"line": node.lineno, "inside_checkpoint_loop": _in_loop(node.lineno)}
            )
        if _is_attr_call(node, "on_stage_end", "self"):
            on_stage_end_calls.append(
                {"line": node.lineno, "inside_checkpoint_loop": _in_loop(node.lineno)}
            )
        if _in_loop(getattr(node, "lineno", -1)):
            if isinstance(node, ast.Assign):
                if any(_is_self_attr(t, "error_metrics") for t in node.targets):
                    error_metrics_mutations_in_loop.append(node.lineno)
                if any(isinstance(t, ast.Name) and t.id == "avg_test_loss" for t in node.targets):
                    if isinstance(node.value, ast.Constant) and node.value.value == 0.0:
                        avg_test_loss_resets_in_loop.append(node.lineno)
                if any(_is_self_attr(t, "step") for t in node.targets):
                    if isinstance(node.value, ast.Constant) and node.value.value == 0:
                        step_resets_in_loop.append(node.lineno)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr == "clear" and _is_self_attr(node.func.value, "error_metrics"):
                    error_metrics_mutations_in_loop.append(node.lineno)

    # Check scoring_metric.py functions
    metric_funcs = {
        n.name: [n.lineno, n.end_lineno or n.lineno]
        for n in metric_tree.body
        if isinstance(n, ast.FunctionDef)
    }
    go_through_fn = next(
        n
        for n in metric_tree.body
        if isinstance(n, ast.FunctionDef) and n.name == "go_through_error_metrics"
    )
    concat_lines = [
        node.lineno
        for node in ast.walk(go_through_fn)
        if _is_attr_call(node, "concatenate", "np")
    ]

    return {
        "train_py_path": "examples/sb/train.py",
        "scoring_metric_py_path": "examples/sb/scoring_metric.py",
        "train_py_method_lines": method_lines,
        "scoring_metric_function_lines": metric_funcs,
        "on_stage_start_error_metrics_reset_lines": reset_lines_in_on_stage_start,
        "compute_objectives_error_metrics_append_lines": append_lines_in_compute_objectives,
        "on_stage_end_save_checkpoint_lines": save_checkpoint_lines,
        "on_stage_end_save_and_keep_only_lines": save_and_keep_only_lines,
        "on_stage_end_scoring_calls": scoring_calls_in_on_stage_end,
        "on_stage_end_error_metrics_reset_lines": error_metrics_resets_in_on_stage_end,
        "evaluate_checkpoint_loop_lines": loop_range,
        "evaluate_on_stage_start_calls": on_stage_start_calls,
        "evaluate_on_stage_end_calls": on_stage_end_calls,
        "evaluate_error_metrics_resets_inside_loop": error_metrics_mutations_in_loop,
        "evaluate_avg_test_loss_resets_inside_loop": avg_test_loss_resets_in_loop,
        "evaluate_self_step_resets_inside_loop": step_resets_in_loop,
        "go_through_error_metrics_concatenate_lines": concat_lines,
        "bug_confirmed_statically": (
            len(on_stage_start_calls) == 1
            and not on_stage_start_calls[0]["inside_checkpoint_loop"]
            and len(on_stage_end_calls) >= 1
            and all(c["inside_checkpoint_loop"] for c in on_stage_end_calls)
            and len(error_metrics_mutations_in_loop) == 0
            and len(error_metrics_resets_in_on_stage_end) == 0
        ),
    }


# ---------------------------------------------------------------------------
# Pure-stdlib exact implementations of numpy/sklearn primitives used by
# `scoring_metric.py` and `train.py` so verbatim AST execution needs zero
# external dependencies.
# ---------------------------------------------------------------------------

class _Array1D(list):
    """Minimal 1D array supporting `.shape`."""

    @property
    def shape(self) -> tuple[int]:
        return (len(self),)


class _MockNp:
    @staticmethod
    def argmax(matrix: list[list[float]], axis: int = 1) -> _Array1D:
        if axis != 1:
            raise ValueError("Only axis=1 supported in _MockNp.argmax")
        return _Array1D(max(range(len(row)), key=lambda i: row[i]) for row in matrix)

    @staticmethod
    def concatenate(arrays: list[Any], axis: int = 0) -> _Array1D:
        if axis != 0:
            raise ValueError("Only axis=0 supported in _MockNp.concatenate")
        out: list[Any] = []
        for arr in arrays:
            out.extend(arr)
        return _Array1D(out)


def _accuracy_score(y_true: list[int], y_pred: list[int]) -> float:
    return sum(a == b for a, b in zip(y_true, y_pred)) / len(y_true)


def _balanced_accuracy_score(y_true: list[int], y_pred: list[int]) -> float:
    classes = sorted(set(y_true))
    recalls = []
    for c in classes:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == c and p == c)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == c and p != c)
        recalls.append(tp / (tp + fn) if (tp + fn) > 0 else 0.0)
    return sum(recalls) / len(recalls)


def _f1_score(y_true: list[int], y_pred: list[int], average: str = "macro") -> float:
    classes = sorted(set(y_true) | set(y_pred))
    if average == "micro":
        # In single-label multiclass classification, micro-F1 == accuracy.
        return _accuracy_score(y_true, y_pred)
    if average == "macro":
        f1s = []
        for c in classes:
            tp = sum(1 for t, p in zip(y_true, y_pred) if t == c and p == c)
            fp = sum(1 for t, p in zip(y_true, y_pred) if t != c and p == c)
            fn = sum(1 for t, p in zip(y_true, y_pred) if t == c and p != c)
            denom = 2 * tp + fp + fn
            f1s.append((2 * tp / denom) if denom > 0 else 0.0)
        return sum(f1s) / len(f1s)
    raise ValueError(f"Unsupported average={average}")


def _confusion_matrix(y_true: list[int], y_pred: list[int]) -> list[list[int]]:
    classes = sorted(set(y_true) | set(y_pred))
    idx = {c: i for i, c in enumerate(classes)}
    mat = [[0] * len(classes) for _ in classes]
    for t, p in zip(y_true, y_pred):
        mat[idx[t]][idx[p]] += 1
    return mat


def _classification_report(y_true: list[int], y_pred: list[int]) -> str:
    return f"classes={sorted(set(y_true))}, n={len(y_true)}"


class _MockTensor:
    def __init__(self, values: Any):
        self._values = values

    @property
    def data(self) -> "_MockTensor":
        return self

    def cpu(self) -> "_MockTensor":
        return self

    def numpy(self) -> Any:
        return self._values

    def squeeze(self, _dim: int) -> "_MockTensor":
        return self


class _NoGrad:
    def __enter__(self) -> None:
        return None

    def __exit__(self, *_exc: Any) -> bool:
        return False


def _load_verbatim_pipeline(repo_dir: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Compile verbatim functions from scoring_metric.py and methods from train.py."""
    metric_path = repo_dir / "examples" / "sb" / "scoring_metric.py"
    metric_tree = ast.parse(
        metric_path.read_text(encoding="utf-8"), filename="examples/sb/scoring_metric.py"
    )
    metric_ns: dict[str, Any] = {
        "np": _MockNp,
        "accuracy_score": _accuracy_score,
        "balanced_accuracy_score": _balanced_accuracy_score,
        "f1_score": _f1_score,
        "confusion_matrix": _confusion_matrix,
        "classification_report": _classification_report,
    }
    wanted_metric_fns = {
        "go_through_error_metrics",
        "scoring_all",
        "scoring_ua_wa",
        "ComputePerformance",
        "output_score",
        "WriteScore",
    }
    for node in metric_tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted_metric_fns:
            mod = ast.Module(body=[node], type_ignores=[])
            ast.fix_missing_locations(mod)
            exec(compile(mod, "examples/sb/scoring_metric.py", "exec"), metric_ns)

    train_path = repo_dir / "examples" / "sb" / "train.py"
    train_tree = ast.parse(train_path.read_text(encoding="utf-8"), filename="examples/sb/train.py")
    brain_cls = next(
        n for n in train_tree.body if isinstance(n, ast.ClassDef) and n.name == "EmoIdBrain"
    )

    class _MockStage:
        TRAIN = "TRAIN"
        VALID = "VALID"
        TEST = "TEST"

    class _MockDataLoader(list):
        pass

    class _MockLoopedLoader:
        pass

    mock_sb = types.SimpleNamespace(
        Stage=_MockStage,
        utils=types.SimpleNamespace(
            metric_stats=types.SimpleNamespace(MetricStats=lambda metric: None)
        ),
        nnet=types.SimpleNamespace(
            losses=types.SimpleNamespace(nll_loss=lambda *a, **k: 0.0)
        ),
    )
    mock_torch = types.SimpleNamespace(no_grad=_NoGrad)

    train_ns: dict[str, Any] = {
        "os": os,
        "sb": mock_sb,
        "torch": mock_torch,
        "tqdm": lambda iterable, **_kw: iterable,
        "DataLoader": _MockDataLoader,
        "LoopedLoader": _MockLoopedLoader,
        "scoring_ua_wa": metric_ns["scoring_ua_wa"],
        "scoring_all": metric_ns["scoring_all"],
        "output_score": metric_ns["output_score"],
    }
    wanted_methods = {"compute_objectives", "on_stage_start", "on_stage_end", "evaluate"}
    for node in brain_cls.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted_methods:
            mod = ast.Module(body=[node], type_ignores=[])
            ast.fix_missing_locations(mod)
            exec(compile(mod, "examples/sb/train.py", "exec"), train_ns)

    return train_ns, metric_ns


def _make_logits(targets: list[int], n_classes: int, num_correct: int) -> list[list[float]]:
    """Construct deterministic log-prob rows with exact `num_correct` hits."""
    logits: list[list[float]] = []
    for i, t in enumerate(targets):
        row = [-10.0] * n_classes
        if i < num_correct:
            row[t] = -0.01
        else:
            row[(t + 1) % n_classes] = -0.01
        logits.append(row)
    return logits


def _run_verbatim_scenario(
    train_ns: dict[str, Any],
    n_classes: int,
    per_class: int,
    epoch_correct_counts: list[int],
    batch_size: int = 32,
) -> dict[str, Any]:
    """Execute verbatim `EmoIdBrain.evaluate()` across checkpoints and compare to true per-epoch metrics."""
    n_total = n_classes * per_class
    # Interleave classes so slicing into batches hits all classes cleanly
    targets = [c for _ in range(per_class) for c in range(n_classes)]
    epoch_logits = {
        ep: _make_logits(targets, n_classes, corr)
        for ep, corr in enumerate(epoch_correct_counts, start=1)
    }

    # Build DataLoader batches matching train.py's expectations
    DataLoaderCls = train_ns["DataLoader"]
    batches = DataLoaderCls()
    for start in range(0, n_total, batch_size):
        end = min(start + batch_size, n_total)
        batch = types.SimpleNamespace(
            id=[f"utt_{i}" for i in range(start, end)],
            indices=list(range(start, end)),
            emo_encoded=(_MockTensor(targets[start:end]), None),
        )
        batches.append(batch)

    class _Harness:
        pass

    for mname in ("compute_objectives", "on_stage_start", "on_stage_end", "evaluate"):
        setattr(_Harness, mname, train_ns[mname])

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        train_log_path = tmp / "train_log.txt"
        train_log_path.write_text("", encoding="utf-8")
        test_scores_dir = tmp / "test_scores"

        logged_records: list[dict[str, Any]] = []

        class _Logger:
            def log_stats(self, stats_meta: dict[str, Any], test_stats: dict[str, Any]) -> None:
                logged_records.append(
                    {
                        "epoch": stats_meta["Epoch loaded"],
                        "wa_pct": round(100.0 * test_stats["wa"], 4),
                        "ua_pct": round(100.0 * test_stats["ua"], 4),
                        "macro_f1_pct": round(100.0 * test_stats["macro_f1"], 4),
                    }
                )

        epoch_counter = types.SimpleNamespace(current=0)

        class _Checkpointer:
            def list_checkpoints(self) -> list[str]:
                return [f"CKPT+epoch_{ep:03d}" for ep in range(1, len(epoch_correct_counts) + 1)]

            def load_checkpoint(self, ckpt: str) -> None:
                epoch_counter.current = int(ckpt.split("_")[-1])

        h = _Harness()
        h.noprogressbar = True
        h.tqdm_barcolor = {"test": "green"}
        h.step = 0
        h.profiler = None
        h.debug = False
        h.debug_batches = 0
        h.modules = types.SimpleNamespace(eval=lambda: None)
        h.checkpointer = _Checkpointer()
        h.hparams = types.SimpleNamespace(
            train_log=str(train_log_path),
            epoch_counter=epoch_counter,
            train_logger=_Logger(),
            test_scores_dir=str(test_scores_dir),
            compute_cost=lambda _pred, _emo: 0.1,
        )

        def _evaluate_batch(batch: Any, stage: Any) -> float:
            ep = h.hparams.epoch_counter.current
            preds = _MockTensor([epoch_logits[ep][idx] for idx in batch.indices])
            return h.compute_objectives(preds, batch, stage)

        h.evaluate_batch = _evaluate_batch
        h.update_average = lambda loss, _avg: loss

        h.evaluate(test_set=batches, progressbar=False)

        # Read `Sample [K]` written by verbatim `WriteScore` for each epoch
        file_sample_counts: dict[int, int] = {}
        for ep in range(1, len(epoch_correct_counts) + 1):
            txt = (test_scores_dir / f"epoch_{ep}.txt").read_text(encoding="utf-8")
            m = re.search(r"Sample \[(\d+)\]", txt)
            file_sample_counts[ep] = int(m.group(1)) if m else -1

    # Compute true per-epoch ground truth & attach logged buggy values
    per_epoch_comparison = []
    for rec, corr in zip(logged_records, epoch_correct_counts):
        ep = rec["epoch"]
        true_preds = _MockNp.argmax(epoch_logits[ep], axis=1)
        true_wa = round(100.0 * _accuracy_score(targets, true_preds), 4)
        true_ua = round(100.0 * _balanced_accuracy_score(targets, true_preds), 4)
        true_f1 = round(100.0 * _f1_score(targets, true_preds, average="macro"), 4)
        per_epoch_comparison.append(
            {
                "epoch": ep,
                "true_single_epoch_num_samples": n_total,
                "true_single_epoch_correct": corr,
                "true_single_epoch_wa_pct": true_wa,
                "true_single_epoch_ua_pct": true_ua,
                "true_single_epoch_macro_f1_pct": true_f1,
                "verbatim_logged_num_samples": file_sample_counts[ep],
                "verbatim_logged_wa_pct": rec["wa_pct"],
                "verbatim_logged_ua_pct": rec["ua_pct"],
                "verbatim_logged_macro_f1_pct": rec["macro_f1_pct"],
                "verbatim_logged_wa_rounded_2dp": round(rec["wa_pct"], 2),
                "wa_error_pct_points": round(rec["wa_pct"] - true_wa, 4),
            }
        )

    return {
        "n_test_samples": n_total,
        "n_classes": n_classes,
        "per_class_samples": per_class,
        "num_checkpoints": len(epoch_correct_counts),
        "per_epoch": per_epoch_comparison,
    }


def run_verbatim_repros(repo_dir: Path) -> dict[str, Any]:
    train_ns, _ = _load_verbatim_pipeline(repo_dir)
    # Scenario 1: URDU-like balanced N=100 (4 x 25), 4 checkpoints with integer true WAs (60, 80, 90, 95)
    urdu_repro = _run_verbatim_scenario(
        train_ns, n_classes=4, per_class=25, epoch_correct_counts=[60, 80, 90, 95]
    )
    # Scenario 2: TESS-like balanced N=700 (7 x 100), 4 checkpoints: 699/700, 700/700, 700/700, 700/700 -> 99.96%
    tess_repro = _run_verbatim_scenario(
        train_ns, n_classes=7, per_class=100, epoch_correct_counts=[699, 700, 700, 700]
    )
    return {
        "urdu_scale_n100_4epochs": urdu_repro,
        "tess_scale_n700_99_96_repro": tess_repro,
    }


def on_grid(val_pct: float, denom: int) -> tuple[bool, int, float]:
    """Return (feasible, closest_k, closest_pct) for 2-decimal rounding of 100*k/denom."""
    k_est = round(val_pct * denom / 100.0)
    best_k = max(0, min(denom, k_est))
    best_pct = 100.0 * best_k / denom
    best_diff = abs(best_pct - val_pct)
    for k in range(max(0, k_est - 2), min(denom, k_est + 2) + 1):
        pct = 100.0 * k / denom
        diff = abs(pct - val_pct)
        if diff < best_diff:
            best_diff = diff
            best_k = k
            best_pct = pct
        if diff <= 0.005 + 1e-9:
            return True, k, pct
    return False, best_k, best_pct


def audit_repo_splits(repo_dir: Path) -> dict[str, Any]:
    """Read actual data/<dataset>/fold_*/...jsonl and data/track2/*.jsonl from the repo."""
    data_root = repo_dir / "data"
    intra_splits: dict[str, Any] = {}
    for ds_label, ds_dir in sorted(DATASET_DIR_MAP.items()):
        p = data_root / ds_dir
        lm_path = p / "label_map.json"
        lm = json.loads(lm_path.read_text(encoding="utf-8")) if lm_path.exists() else {}
        folds = sorted(p.glob("fold_*"), key=lambda x: int(x.name.split("_")[1]))
        fold_sizes: list[int] = []
        fold_class_counts: list[dict[str, int]] = []
        json_matches_jsonl = True
        for f in folds:
            jl_path = f / f"{ds_dir}_test_{f.name}.jsonl"
            js_path = f / f"{ds_dir}_test_{f.name}.json"
            rows = [
                json.loads(line)
                for line in jl_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            fold_sizes.append(len(rows))
            mapped = Counter(lm.get(r["emo"], r["emo"]) for r in rows)
            fold_class_counts.append(dict(sorted(mapped.items())))
            if js_path.exists():
                n_js = len(json.loads(js_path.read_text(encoding="utf-8")))
                if n_js != len(rows):
                    json_matches_jsonl = False
        all_balanced = all(len(set(cc.values())) == 1 for cc in fold_class_counts)
        intra_splits[ds_label] = {
            "dir": f"data/{ds_dir}",
            "num_folds": len(folds),
            "test_sizes_per_fold": fold_sizes,
            "total_test_samples": sum(fold_sizes),
            "all_folds_class_balanced": all_balanced,
            "json_matches_jsonl": json_matches_jsonl,
            "fold_1_class_distribution": fold_class_counts[0] if fold_class_counts else {},
        }

    track2_splits: dict[str, Any] = {}
    for name in ("IEMOCAP", "MELD", "RAVDESS", "SAVEE"):
        fp = data_root / "track2" / f"{name}_selected_balenced.jsonl"
        rows = [
            json.loads(line)
            for line in fp.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        dist = Counter(r["label"] for r in rows)
        track2_splits[name] = {
            "file": f"data/track2/{fp.name}",
            "n_test_samples": len(rows),
            "class_distribution": dict(sorted(dist.items())),
            "is_balanced": len(set(dist.values())) == 1,
        }

    return {"intra_corpus_32_datasets": intra_splits, "cross_corpus_track2": track2_splits}


def parse_tex_tables(tex_path: Path) -> tuple[dict[str, list[tuple[str, float, float, float]]], list[tuple[str, str, str, float]]]:
    """Parse Table 4 (32 datasets x 10 models) and Table 5 (120 cells) from arXiv template.tex."""
    tex = tex_path.read_text(encoding="utf-8")

    t4_block = tex[
        tex.index("Intra-corpus SER results of 10") : tex.index(r"\label{tab:intra-corpus}")
    ]
    clean4 = re.sub(r"\\textcolor\{[^}]+\}\{([^}]+)\}", r"\1", t4_block)
    datasets_t4: dict[str, list[tuple[str, float, float, float]]] = {}
    current_ds: list[str] | None = None
    for line in clean4.splitlines():
        s = line.strip()
        m_ds = re.findall(r"\\multicolumn\{3\}\{c\|?\}\{\\textbf\{([^}]+)\}\}", s)
        if m_ds:
            current_ds = [re.sub(r"\s*\([^)]+\)", "", d).strip() for d in m_ds]
            for d in current_ds:
                datasets_t4[d] = []
            continue
        if (
            current_ds
            and "&" in s
            and not s.startswith(r"\multirow")
            and not s.startswith(r"\textbf{Model}")
        ):
            parts = [p.strip().strip("{}") for p in s.split(r"\\")[0].split("&")]
            if len(parts) == 13:
                model = parts[0]
                nums = [float(x) for x in parts[1:]]
                for i, d in enumerate(current_ds):
                    datasets_t4[d].append((model, nums[3 * i], nums[3 * i + 1], nums[3 * i + 2]))

    t5_start = tex.index(r"\label{tab:cross_corpus_each}")
    t5_end = tex.index(r"\end{table}", t5_start)
    t5_block = tex[t5_start:t5_end]
    clean5 = re.sub(r"\\textbf\{([^}]+)\}", r"\1", t5_block)
    corpora = ["I", "M", "R", "S"]
    model_pairs = [
        ("wav2vec 2.0 base", "Whisper large v3"),
        ("HuBERT base", "HuBERT large"),
        ("WavLM base", "WavLM large"),
        ("data2vec base", "data2vec large"),
        ("data2vec 2.0 base", "data2vec 2.0 large"),
    ]
    diag_lines = [l for l in clean5.splitlines() if "diagbox" in l]
    if len(diag_lines) != 20:
        raise RuntimeError(f"Expected 20 data rows in Table 5, got {len(diag_lines)}")
    cells_t5: list[tuple[str, str, str, float]] = []
    for idx, line in enumerate(diag_lines):
        pair = model_pairs[idx // 4]
        test_c = corpora[idx % 4]
        parts = [p.strip() for p in line.split(r"\\")[0].split("&")][1:]
        for half_idx, model in enumerate(pair):
            for j, train_c in enumerate(corpora):
                cell = parts[4 * half_idx + j]
                if "diagbox" in cell:
                    continue
                val = float(re.search(r"\d+\.\d+", cell).group())
                cells_t5.append((model, test_c, train_c, val))

    return datasets_t4, cells_t5


def audit_grid_feasibility(
    splits: dict[str, Any], tex_path: Path | None
) -> dict[str, Any]:
    """Check URDU (N=100), TESS (N=700), Table 5 (N=240), and optional full Table 4."""
    intra_splits = splits["intra_corpus_32_datasets"]
    track2_splits = splits["cross_corpus_track2"]

    urdu_n = intra_splits["URDU"]["total_test_samples"]
    tess_n = intra_splits["TESS"]["total_test_samples"]
    track2_n_set = {v["n_test_samples"] for v in track2_splits.values()}
    if track2_n_set != {240}:
        raise RuntimeError(f"Unexpected track2 test sizes: {track2_n_set}")

    urdu_rows = PUBLISHED_TABLE4_URDU
    tess_rows = PUBLISHED_TABLE4_TESS
    t5_cells: list[tuple[str, str, str, float]] = [
        (model, test_c, train_c, val)
        for model, row_map in PUBLISHED_TABLE5_ROWS
        for test_c, col_map in row_map.items()
        for train_c, val in col_map.items()
    ]
    all_t4_summary: dict[str, Any] | None = None
    tex_cross_checked = False

    if tex_path is not None:
        tex_t4, tex_t5 = parse_tex_tables(tex_path)
        if tex_t4["URDU"] != PUBLISHED_TABLE4_URDU:
            raise RuntimeError("Parsed template.tex URDU rows differ from embedded table")
        if tex_t4["TESS"] != PUBLISHED_TABLE4_TESS:
            raise RuntimeError("Parsed template.tex TESS rows differ from embedded table")
        if sorted(tex_t5) != sorted(t5_cells):
            raise RuntimeError("Parsed template.tex Table 5 cells differ from embedded table")
        tex_cross_checked = True

        small_1f: dict[str, Any] = {}
        small_1f_off_total = 0
        small_1f_cells_total = 0
        for ds_label, info in sorted(intra_splits.items()):
            if info["num_folds"] == 1 and info["total_test_samples"] < 1000:
                n_test = info["total_test_samples"]
                rows = tex_t4[ds_label]
                off_cnt = sum(not on_grid(wa, n_test)[0] for _, _, wa, _ in rows)
                ua_eq_wa_cnt = sum(ua == wa for _, ua, wa, _ in rows)
                small_1f_off_total += off_cnt
                small_1f_cells_total += len(rows)
                small_1f[ds_label] = {
                    "n_test_samples": n_test,
                    "grid_step_pct": round(100.0 / n_test, 4),
                    "ua_equals_wa_count": f"{ua_eq_wa_cnt}/{len(rows)}",
                    "off_grid_wa_count": f"{off_cnt}/{len(rows)}",
                }
        all_t4_summary = {
            "single_fold_datasets_n_lt_1000_count": len(small_1f),
            "single_fold_datasets_n_lt_1000_off_grid_wa": f"{small_1f_off_total}/{small_1f_cells_total}",
            "single_fold_datasets_n_lt_1000_off_grid_pct": round(
                100.0 * small_1f_off_total / small_1f_cells_total, 2
            ),
            "by_dataset": small_1f,
        }

    # Detailed URDU analysis
    urdu_details = []
    for model, ua, wa, f1 in urdu_rows:
        ok, k, cl = on_grid(wa, urdu_n)
        min_mult = next(m for m in range(1, 101) if on_grid(wa, urdu_n * m)[0])
        urdu_details.append(
            {
                "model": model,
                "ua": ua,
                "wa": wa,
                "macro_f1": f1,
                "ua_equals_wa": ua == wa,
                "on_n100_integer_grid": ok,
                "min_epoch_or_seed_multiplier_for_100M": min_mult,
            }
        )
    urdu_mult_feasibility = {
        str(m): f"{sum(on_grid(wa, urdu_n * m)[0] for _, _, wa, _ in urdu_rows)}/10"
        for m in (1, 2, 3, 4, 5, 10, 20, 50, 100)
    }
    urdu_best_balanced_subset = max(
        (sum(on_grid(wa, 4 * m)[0] for _, _, wa, _ in urdu_rows), 4 * m)
        for m in range(1, 26)
    )

    # Detailed TESS analysis
    tess_details = []
    for model, ua, wa, f1 in tess_rows:
        ok, k, cl = on_grid(wa, tess_n)
        tess_details.append(
            {
                "model": model,
                "ua": ua,
                "wa": wa,
                "macro_f1": f1,
                "ua_equals_wa": ua == wa,
                "on_n700_grid": ok,
                "closest_k_over_700": f"{k}/{tess_n}",
                "closest_grid_pct": round(cl, 4),
                "implied_errors_at_n700": round(tess_n * (100.0 - wa) / 100.0, 2),
            }
        )
    min_denom_for_99_96 = next(
        d
        for d in range(1, 5000)
        if any(abs(100.0 * k / d - 99.96) <= 0.005 + 1e-9 for k in range(d))
    )

    # Detailed Table 5 (N=240) analysis
    t5_on = []
    t5_off = []
    by_train: dict[str, list[bool]] = {c: [] for c in ("I", "M", "R", "S")}
    by_test: dict[str, list[bool]] = {c: [] for c in ("I", "M", "R", "S")}
    for model, test_c, train_c, val in t5_cells:
        ok, k, cl = on_grid(val, 240)
        by_train[train_c].append(ok)
        by_test[test_c].append(ok)
        entry = {
            "model": model,
            "train": train_c,
            "test": test_c,
            "reported_acc": val,
            "closest_k_over_240": f"{k}/240",
            "closest_grid_pct": round(cl, 4),
        }
        if ok:
            t5_on.append(entry)
        else:
            t5_off.append(entry)

    t5_mult_feasibility = {
        str(m): f"{sum(on_grid(val, 240 * m)[0] for _, _, _, val in t5_cells)}/120"
        for m in (1, 2, 3, 4, 5, 10, 20, 40, 50, 100)
    }

    result: dict[str, Any] = {
        "tex_source_cross_checked": tex_cross_checked,
        "urdu_table4": {
            "n_test_samples": urdu_n,
            "num_folds": intra_splits["URDU"]["num_folds"],
            "class_distribution": intra_splits["URDU"]["fold_1_class_distribution"],
            "ua_equals_wa_count": f"{sum(x['ua_equals_wa'] for x in urdu_details)}/10",
            "off_grid_wa_count": f"{sum(not x['on_n100_integer_grid'] for x in urdu_details)}/10",
            "feasible_count_by_multiplier_100M": urdu_mult_feasibility,
            "best_balanced_subset_fit_le_100": {
                "max_feasible_models": urdu_best_balanced_subset[0],
                "subset_size": urdu_best_balanced_subset[1],
            },
            "models": urdu_details,
        },
        "tess_table4": {
            "n_test_samples": tess_n,
            "num_folds": intra_splits["TESS"]["num_folds"],
            "class_distribution": intra_splits["TESS"]["fold_1_class_distribution"],
            "ua_equals_wa_count": f"{sum(x['ua_equals_wa'] for x in tess_details)}/10",
            "off_grid_wa_count": f"{sum(not x['on_n700_grid'] for x in tess_details)}/10",
            "whisper_large_v3_99_96_min_denominator_with_at_least_1_error": min_denom_for_99_96,
            "whisper_large_v3_99_96_min_passes_of_700": (min_denom_for_99_96 + tess_n - 1) // tess_n,
            "models": tess_details,
        },
        "cross_corpus_table5": {
            "n_test_samples_each": 240,
            "grid_step_pct": round(100.0 / 240.0, 4),
            "total_cells": len(t5_cells),
            "on_grid_count": len(t5_on),
            "off_grid_count": len(t5_off),
            "off_grid_pct": round(100.0 * len(t5_off) / len(t5_cells), 2),
            "expected_random_on_grid_hits_out_of_120": round(120.0 * 240.0 / 10000.0, 2),
            "on_grid_cells": t5_on,
            "off_grid_by_train_corpus": {
                c: f"{sum(not x for x in vals)}/{len(vals)}" for c, vals in by_train.items()
            },
            "off_grid_by_test_corpus": {
                c: f"{sum(not x for x in vals)}/{len(vals)}" for c, vals in by_test.items()
            },
            "feasible_count_by_multiplier_240M": t5_mult_feasibility,
        },
    }
    if all_t4_summary is not None:
        result["table4_all_small_single_fold_datasets"] = all_t4_summary
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Verify EmoBox unreset self.error_metrics bug and Table 4/5 grid feasibility."
    )
    parser.add_argument(
        "--repo",
        type=Path,
        required=True,
        help="Path to local clone of emo-box/EmoBox.",
    )
    parser.add_argument(
        "--tex",
        type=Path,
        default=None,
        help="Optional path to template.tex extracted from arXiv:2406.07162v1 source.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional path to write sanitized JSON report.",
    )
    args = parser.parse_args()

    commit = get_git_commit(args.repo)
    splits = audit_repo_splits(args.repo)
    report: dict[str, Any] = {
        "repository": "https://github.com/emo-box/EmoBox",
        "paper_arxiv": "https://arxiv.org/abs/2406.07162v1",
        "paper_doi": "10.21437/Interspeech.2024-788",
        "expected_commit": EXPECTED_COMMIT,
        "checked_commit": commit,
        "commit_matches": commit == EXPECTED_COMMIT,
        "ast_audit": ast_audit_code(args.repo),
        "verbatim_multi_epoch_repro": run_verbatim_repros(args.repo),
        "repo_split_audit_summary": {
            "total_intra_datasets": len(splits["intra_corpus_32_datasets"]),
            "all_json_match_jsonl": all(
                v["json_matches_jsonl"] for v in splits["intra_corpus_32_datasets"].values()
            ),
            "urdu": splits["intra_corpus_32_datasets"]["URDU"],
            "tess": splits["intra_corpus_32_datasets"]["TESS"],
            "track2": splits["cross_corpus_track2"],
        },
        "published_tables_grid_audit": audit_grid_feasibility(splits, args.tex),
    }

    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
