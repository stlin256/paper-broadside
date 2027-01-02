#!/usr/bin/env python3
"""Reproducible verification script for MMAudio's Greatest Hits onset evaluator.

Audits hkchengrex/MMAudio `eval_onsets.py`
(target commit 974010a026c731054592d8f777218bd9d85a6c24; script introduced in
6be48da6dc9ead0d3d37f5b545acee4c286d454f):
1. Performs AST verification of exact line numbers and bug patterns in
   `eval_onsets.py` (and optionally compares against upstream
   `XYPB/CondFoleyGen/predict_onset.py`).
2. Extracts the verbatim matching/scoring loop, `onset_nms`, and waveform
   normalization expression directly from `eval_onsets.py` via Python's `ast`
   module and executes them on deterministic synthetic test cases:
   - Defect 1: Early `break` drops remaining false negatives from both `y_gt`
     and `y_pred` (inflating F1 up to 1.0000 on 1/10 hits, directly refuting
     Appendix C's claim that F1 is immune to sparse predictions), while
     encoding missed GT onsets as `y_pred = 0` causes `average_precision_score`
     to award `AP = 1.0000` to total silence (and `0.9091` to 0 hits + 1 FP).
   - Defect 2: CLI `--delta` (default 0.3) is passed both to
     `librosa.onset.onset_detect(..., delta=delta)` (peak-picking threshold)
     and to `diff[idx] < delta * 22050` (temporal tolerance window), silently
     tripling the matching window from CondFoleyGen's ±0.1 s to ±0.3 s.
   - Defect 3: Transcription regressions relative to CondFoleyGen:
     (3a) dropped `np.abs(wav)` before min-max normalization, mapping silence
     to ~0.5 and negative impulses to ~0.0;
     (3b) stale `onsets[idx]` indexing with `idx_in_window` computed on mutated
     `onsets_onuse`, causing greedy matching to pick the wrong candidate.

Requires only Python 3 standard library + NumPy (uses scikit-learn if available,
otherwise falls back to an exact scikit-learn-equivalent pure-Python
implementation of `average_precision_score` and `f1_score`).

License: MIT (original verification script).
"""

from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

import numpy as np


EXPECTED_MMAUDIO_COMMIT = "974010a026c731054592d8f777218bd9d85a6c24"
EXPECTED_CONDFOLEYGEN_COMMIT = "c565db7a7c84c32e8bf53d3a33c095803f6165b9"
SAMPLE_RATE = 22050
CONF_INTERVAL = int(0.05 * SAMPLE_RATE)  # 1102 samples
DURATION = 8


# ---------------------------------------------------------------------------
# Metric backends (scikit-learn if installed, else exact pure-Python match)
# ---------------------------------------------------------------------------

def _pure_average_precision_score(y_true: list[int], y_score: list[float]) -> float:
    """Exact scikit-learn-equivalent binary average_precision_score.

    Matches `sklearn.metrics.average_precision_score`:
      AP = sum_n (R_n - R_{n-1}) * P_n
    evaluated at every distinct score threshold in descending order.
    """
    if len(y_true) != len(y_score) or len(y_true) == 0:
        raise ValueError("y_true and y_score must be non-empty and equal length")
    y_t = np.asarray(y_true, dtype=np.float64)
    y_s = np.asarray(y_score, dtype=np.float64)
    total_pos = float(np.sum(y_t == 1))
    if total_pos == 0.0:
        return 0.0

    desc_idx = np.argsort(y_s, kind="mergesort")[::-1]
    y_s_sorted = y_s[desc_idx]
    y_t_sorted = y_t[desc_idx]

    distinct_indices = np.where(np.diff(y_s_sorted))[0]
    threshold_idxs = np.r_[distinct_indices, y_t_sorted.size - 1]

    tps = np.cumsum(y_t_sorted)[threshold_idxs]
    fps = (1 + threshold_idxs) - tps
    precision = tps / (tps + fps)
    recall = tps / total_pos

    prev_recall = np.r_[0.0, recall[:-1]]
    return float(np.sum((recall - prev_recall) * precision))


def _pure_f1_score(y_true: list[int], y_pred: list[int]) -> float:
    """Exact scikit-learn-equivalent binary f1_score (zero_division=0)."""
    tp = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 1)
    fp = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 1)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 0)
    denom = 2 * tp + fp + fn
    return float(2 * tp / denom) if denom > 0 else 0.0


def _standard_event_detection_ap(
    n_gt: int,
    matched_scores: list[float],
    fp_scores: list[float],
) -> float:
    """Standard event-detection AP where unmatched GT events are never recalled.

    Each predicted event (TP or FP) is ranked by descending confidence; recall
    denominator is fixed at `n_gt`, and missed GT events have no prediction
    score (equivalent to score = -inf, unreachable at any finite threshold).
    """
    if n_gt == 0 or len(matched_scores) == 0:
        return 0.0
    events = [(s, 1) for s in matched_scores] + [(s, 0) for s in fp_scores]
    events.sort(key=lambda x: x[0], reverse=True)
    scores = np.array([e[0] for e in events], dtype=np.float64)
    labels = np.array([e[1] for e in events], dtype=np.float64)
    distinct = np.where(np.diff(scores))[0]
    thresh_idxs = np.r_[distinct, labels.size - 1]
    tps = np.cumsum(labels)[thresh_idxs]
    fps = (1 + thresh_idxs) - tps
    precision = tps / (tps + fps)
    recall = tps / float(n_gt)
    prev_recall = np.r_[0.0, recall[:-1]]
    return float(np.sum((recall - prev_recall) * precision))


try:
    from sklearn.metrics import (  # type: ignore
        average_precision_score as _sk_ap,
        f1_score as _sk_f1,
    )

    METRIC_BACKEND = "scikit-learn"
    average_precision_score = lambda yt, ys: float(_sk_ap(yt, ys))
    f1_score = lambda yt, yp: float(_sk_f1(yt, yp))
except Exception:
    METRIC_BACKEND = "pure_python_sklearn_equivalent"
    average_precision_score = _pure_average_precision_score
    f1_score = _pure_f1_score


# ---------------------------------------------------------------------------
# Git / file metadata helpers
# ---------------------------------------------------------------------------

def get_git_commit(repo_dir: Path) -> str | None:
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except Exception:
        return None


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# AST inspection & verbatim code extraction
# ---------------------------------------------------------------------------

def audit_eval_onsets_ast(eval_path: Path) -> dict[str, Any]:
    """Verify exact AST locations of all reported defects in eval_onsets.py."""
    source = eval_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename="eval_onsets.py")
    lines = source.splitlines()

    findings: dict[str, Any] = {
        "file_sha256": sha256_file(eval_path),
        "total_lines": len(lines),
        "header_line_1": lines[0] if lines else "",
    }

    # 1. CLI --delta default
    cli_delta_info = None
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "add_argument"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and node.args[0].value == "--delta"
        ):
            default_val = None
            for kw in node.keywords:
                if kw.arg == "default" and isinstance(kw.value, ast.Constant):
                    default_val = kw.value.value
            cli_delta_info = {
                "line": node.lineno,
                "default_value": default_val,
                "source": lines[node.lineno - 1].strip(),
            }
    findings["cli_delta_arg"] = cli_delta_info

    # 2. predict_audio: librosa onset_detect delta + wav_norm without np.abs
    predict_audio_fn = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "predict_audio"
    )
    onset_detect_call = None
    wav_norm_assign = None
    for node in ast.walk(predict_audio_fn):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "onset_detect"
        ):
            delta_kw = next((kw for kw in node.keywords if kw.arg == "delta"), None)
            onset_detect_call = {
                "line": node.lineno,
                "delta_arg_expr": ast.unparse(delta_kw.value) if delta_kw else None,
                "source": lines[node.lineno - 1].strip(),
            }
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == "wav_norm"
        ):
            uses_abs = any(
                (isinstance(sub, ast.Attribute) and sub.attr == "abs")
                or (isinstance(sub, ast.Name) and sub.id == "abs")
                for sub in ast.walk(node.value)
            )
            wav_norm_assign = {
                "line": node.lineno,
                "uses_np_abs": uses_abs,
                "expr": ast.unparse(node.value),
                "source": lines[node.lineno - 1].strip(),
            }
    findings["predict_audio_onset_detect"] = onset_detect_call
    findings["predict_audio_wav_norm"] = wav_norm_assign

    # 3. main(): window comparison, stale onsets[idx], early break, ap/f1 calls
    main_fn = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main"
    )
    window_cmp = None
    stale_index = None
    early_break = None
    ap_call = None
    f1_call = None

    for node in ast.walk(main_fn):
        # idx_in_window = [idx for idx in range(len(onsets_onuse)) if diff[idx] < delta * 22050]
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == "idx_in_window"
        ):
            window_cmp = {
                "line": node.lineno,
                "expr": ast.unparse(node.value),
                "source": lines[node.lineno - 1].strip(),
            }
        # conf_in_window = [wav_norm[onsets[idx]] for idx in idx_in_window]
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == "conf_in_window"
        ):
            indexed_array = None
            if (
                isinstance(node.value, ast.ListComp)
                and isinstance(node.value.elt, ast.Subscript)
                and isinstance(node.value.elt.slice, ast.Subscript)
                and isinstance(node.value.elt.slice.value, ast.Name)
            ):
                indexed_array = node.value.elt.slice.value.id
            stale_index = {
                "line": node.lineno,
                "indexed_array": indexed_array,
                "is_stale_onsets_not_onsets_onuse": indexed_array == "onsets",
                "expr": ast.unparse(node.value),
                "source": lines[node.lineno - 1].strip(),
            }
        # if len(onsets_onuse) == 0: break
        if isinstance(node, ast.If) and any(isinstance(s, ast.Break) for s in node.body):
            early_break = {
                "if_line": node.lineno,
                "break_line": next(s.lineno for s in node.body if isinstance(s, ast.Break)),
                "condition": ast.unparse(node.test),
                "source": "\n".join(
                    lines[node.lineno - 1 : node.end_lineno]
                ).strip(),
            }
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == "ap"
        ):
            ap_call = {"line": node.lineno, "source": lines[node.lineno - 1].strip()}
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == "f1"
        ):
            f1_call = {"line": node.lineno, "source": lines[node.lineno - 1].strip()}

    findings["matching_window_expr"] = window_cmp
    findings["conf_in_window_indexing"] = stale_index
    findings["early_break_in_gt_loop"] = early_break
    findings["ap_call"] = ap_call
    findings["f1_call"] = f1_call

    # 4. Secondary check: onset_nms list mutation during iteration
    nms_fn = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "onset_nms"
    )
    nms_mutation = None
    for node in ast.walk(nms_fn):
        if (
            isinstance(node, ast.For)
            and isinstance(node.iter, ast.Name)
            and node.iter.id == "onset_remain"
        ):
            mutates_iter = any(
                isinstance(sub, ast.Call)
                and isinstance(sub.func, ast.Attribute)
                and isinstance(sub.func.value, ast.Name)
                and sub.func.value.id == "onset_remain"
                and sub.func.attr == "remove"
                for sub in ast.walk(node)
            )
            nms_mutation = {
                "for_line": node.lineno,
                "end_line": node.end_lineno,
                "mutates_list_during_iteration": mutates_iter,
            }
    findings["onset_nms_list_mutation"] = nms_mutation

    return findings


def audit_condfoleygen_comparison(cfg_path: Path) -> dict[str, Any]:
    """Verify upstream CondFoleyGen predict_onset.py for exact side-by-side diff."""
    source = cfg_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename="predict_onset.py")
    lines = source.splitlines()

    result: dict[str, Any] = {
        "file_sha256": sha256_file(cfg_path),
        "total_lines": len(lines),
        "computes_f1_score": "f1_score" in source,
    }

    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "add_argument"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and node.args[0].value == "--delta"
        ):
            default_val = next(
                (kw.value.value for kw in node.keywords if kw.arg == "default" and isinstance(kw.value, ast.Constant)),
                None,
            )
            result["cli_delta_default"] = {
                "line": node.lineno,
                "default_value": default_val,
                "source": lines[node.lineno - 1].strip(),
            }
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "onset_detect"
        ):
            delta_kw = next((kw for kw in node.keywords if kw.arg == "delta"), None)
            result["librosa_onset_detect_delta"] = {
                "line": node.lineno,
                "delta_value": delta_kw.value.value if (delta_kw and isinstance(delta_kw.value, ast.Constant)) else None,
                "source": lines[node.lineno - 1].strip(),
            }

    eval_fn = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "eval_osnets"
    )
    uses_abs = False
    abs_line = None
    conf_line = None
    conf_expr = None
    break_line = None
    window_line = None
    for node in ast.walk(eval_fn):
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == "wav2"
            and any(isinstance(sub, ast.Attribute) and sub.attr == "abs" for sub in ast.walk(node.value))
        ):
            uses_abs = True
            abs_line = node.lineno
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == "idx_in_window"
        ):
            window_line = node.lineno
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == "conf_in_window"
        ):
            conf_line = node.lineno
            conf_expr = ast.unparse(node.value)
        if isinstance(node, ast.Break):
            break_line = node.lineno

    result["eval_osnets_uses_np_abs"] = {"uses_np_abs": uses_abs, "line": abs_line}
    result["eval_osnets_window_line"] = window_line
    result["eval_osnets_conf_in_window"] = {"line": conf_line, "expr": conf_expr}
    result["eval_osnets_has_early_break"] = {"has_break": break_line is not None, "line": break_line}
    return result


def build_verbatim_evaluators(eval_path: Path) -> tuple[Any, Any, Any]:
    """Extract verbatim functions/blocks from eval_onsets.py via AST and compile.

    Returns:
      - verbatim_wav_norm(wav): exact normalization expression from `predict_audio`
      - verbatim_onset_nms(onsets, wav_norm, window=0.05): exact `onset_nms`
      - verbatim_score_clip(gt_times, onsets, wav_norm, delta): exact matching
        and scoring block extracted verbatim from `main()` (L83-L119).
    """
    source = eval_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename="eval_onsets.py")

    # Extract onset_nms verbatim
    nms_fn = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "onset_nms"
    )
    nms_mod = ast.Module(body=[nms_fn], type_ignores=[])
    ast.fix_missing_locations(nms_mod)
    ns: dict[str, Any] = {
        "np": np,
        "copy": copy,
        "sample_rate": SAMPLE_RATE,
        "conf_interval": CONF_INTERVAL,
        "average_precision_score": average_precision_score,
        "f1_score": f1_score,
    }
    exec(compile(nms_mod, "eval_onsets.py::onset_nms", "exec"), ns)
    verbatim_onset_nms = ns["onset_nms"]

    # Extract wav_norm assignment expression verbatim from predict_audio
    predict_fn = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "predict_audio"
    )
    wav_norm_stmt = next(
        s
        for s in predict_fn.body
        if isinstance(s, ast.Assign)
        and len(s.targets) == 1
        and isinstance(s.targets[0], ast.Name)
        and s.targets[0].id == "wav_norm"
    )
    norm_wrapper = ast.FunctionDef(
        name="_verbatim_wav_norm",
        args=ast.arguments(
            posonlyargs=[],
            args=[ast.arg(arg="wav")],
            kwonlyargs=[],
            kw_defaults=[],
            defaults=[],
        ),
        body=[
            copy.deepcopy(wav_norm_stmt),
            ast.Return(value=ast.Name(id="wav_norm", ctx=ast.Load())),
        ],
        decorator_list=[],
    )
    norm_mod = ast.Module(body=[norm_wrapper], type_ignores=[])
    ast.fix_missing_locations(norm_mod)
    exec(compile(norm_mod, "eval_onsets.py::predict_audio.wav_norm", "exec"), ns)
    verbatim_wav_norm = ns["_verbatim_wav_norm"]

    # Extract matching & scoring statements verbatim from main()'s audio_file loop
    main_fn = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main"
    )
    audio_loop = next(
        s
        for s in main_fn.body
        if isinstance(s, ast.For)
        and isinstance(s.target, ast.Name)
        and s.target.id == "audio_file"
    )
    # Slice statements from `onsets_onuse = ...` through `f1 = f1_score(...)`
    start_idx = next(
        i
        for i, s in enumerate(audio_loop.body)
        if isinstance(s, ast.Assign)
        and isinstance(s.targets[0], ast.Name)
        and s.targets[0].id == "onsets_onuse"
    )
    end_idx = next(
        i
        for i, s in enumerate(audio_loop.body)
        if isinstance(s, ast.Assign)
        and isinstance(s.targets[0], ast.Name)
        and s.targets[0].id == "f1"
    )
    scoring_stmts = copy.deepcopy(audio_loop.body[start_idx : end_idx + 1])

    # Return a dict of all intermediate and final quantities for inspection
    return_dict = ast.Dict(
        keys=[
            ast.Constant("acc"),
            ast.Constant("ap"),
            ast.Constant("f1"),
            ast.Constant("hit_cnt"),
            ast.Constant("y_gt"),
            ast.Constant("y_pred"),
            ast.Constant("onsets_res"),
        ],
        values=[
            ast.Name(id="acc", ctx=ast.Load()),
            ast.Name(id="ap", ctx=ast.Load()),
            ast.Name(id="f1", ctx=ast.Load()),
            ast.Name(id="hit_cnt", ctx=ast.Load()),
            ast.Name(id="y_gt", ctx=ast.Load()),
            ast.Name(id="y_pred", ctx=ast.Load()),
            ast.Name(id="onsets_res", ctx=ast.Load()),
        ],
    )
    score_wrapper = ast.FunctionDef(
        name="_verbatim_score_clip",
        args=ast.arguments(
            posonlyargs=[],
            args=[
                ast.arg(arg="gt_times"),
                ast.arg(arg="onsets"),
                ast.arg(arg="wav_norm"),
                ast.arg(arg="delta"),
            ],
            kwonlyargs=[],
            kw_defaults=[],
            defaults=[],
        ),
        body=scoring_stmts + [ast.Return(value=return_dict)],
        decorator_list=[],
    )
    score_mod = ast.Module(body=[score_wrapper], type_ignores=[])
    ast.fix_missing_locations(score_mod)
    exec(compile(score_mod, "eval_onsets.py::main.score_clip", "exec"), ns)
    verbatim_score_clip = ns["_verbatim_score_clip"]

    return verbatim_wav_norm, verbatim_onset_nms, verbatim_score_clip


# ---------------------------------------------------------------------------
# Reference (fixed) clip scorer for direct numerical comparison
# ---------------------------------------------------------------------------

def reference_score_clip(
    gt_times: np.ndarray,
    onsets: np.ndarray,
    wav_norm: np.ndarray,
    delta_window: float,
    *,
    fix_early_break: bool = True,
    fix_stale_index: bool = True,
) -> dict[str, Any]:
    """Reference matching/scoring with selectable bug fixes."""
    onsets_onuse = copy.deepcopy(onsets.tolist())
    y_gt: list[int] = []
    y_pred: list[float] = []
    matched_scores: list[float] = []
    fp_scores: list[float] = []
    hit_cnt = 0

    for gt_onset in gt_times:
        diff = [abs(pred_onset - gt_onset) for pred_onset in onsets_onuse]
        idx_in_window = [
            idx for idx in range(len(onsets_onuse)) if diff[idx] < delta_window * SAMPLE_RATE
        ]
        if len(idx_in_window) == 0:
            y_gt.append(1)
            y_pred.append(0.0)
        else:
            if fix_stale_index:
                conf_in_window = [wav_norm[onsets_onuse[idx]] for idx in idx_in_window]
            else:
                conf_in_window = [wav_norm[onsets[idx]] for idx in idx_in_window]
            max_conf_idx = int(np.argsort(conf_in_window)[-1])
            match_idx = idx_in_window[max_conf_idx]
            matched_pos = int(onsets_onuse[match_idx])
            conf = float(
                np.max(wav_norm[matched_pos - CONF_INTERVAL : matched_pos + CONF_INTERVAL])
            )
            hit_cnt += 1
            y_gt.append(1)
            y_pred.append(conf)
            matched_scores.append(conf)
            onsets_onuse.remove(matched_pos)
            if (not fix_early_break) and len(onsets_onuse) == 0:
                break

    for o in onsets_onuse:
        o_int = int(o)
        fp_conf = float(np.max(wav_norm[o_int - CONF_INTERVAL : o_int + CONF_INTERVAL]))
        y_gt.append(0)
        y_pred.append(fp_conf)
        fp_scores.append(fp_conf)

    acc = hit_cnt / len(gt_times) if len(gt_times) != 0 else 0.0
    ap_sklearn_formulation = average_precision_score(y_gt, y_pred)
    ap_standard_detection = _standard_event_detection_ap(
        len(gt_times), matched_scores, fp_scores
    )
    f1 = f1_score(y_gt, [1 if p > 0 else 0 for p in y_pred])
    return {
        "acc": round(float(acc), 6),
        "ap_sklearn_y_pred_zero": round(float(ap_sklearn_formulation), 6),
        "ap_standard_event_detection": round(float(ap_standard_detection), 6),
        "f1": round(float(f1), 6),
        "hit_cnt": hit_cnt,
        "fp_cnt": len(fp_scores),
        "fn_recorded_in_y_gt": sum(1 for t, p in zip(y_gt, y_pred) if t == 1 and p == 0),
        "fn_true": len(gt_times) - hit_cnt,
        "len_y_gt": len(y_gt),
    }


def make_pulse_wav_norm(
    onset_samples: list[int],
    amplitudes: list[float] | None = None,
    length: int = DURATION * SAMPLE_RATE,
) -> np.ndarray:
    """Create a normalized [0, 1] envelope with pulses at specified samples."""
    wav_norm = np.zeros(length, dtype=np.float64)
    if amplitudes is None:
        amplitudes = [1.0] * len(onset_samples)
    for pos, amp in zip(onset_samples, amplitudes):
        wav_norm[pos] = amp
    return wav_norm


# ---------------------------------------------------------------------------
# Deterministic test suite
# ---------------------------------------------------------------------------

def run_verification_tests(
    verbatim_wav_norm: Any,
    verbatim_onset_nms: Any,
    verbatim_score_clip: Any,
) -> dict[str, Any]:
    results: dict[str, Any] = {}

    # --- Test 1a: Total silence (0 predicted onsets, 10 GT onsets) ---
    gt_10 = np.array([int((0.5 + 0.7 * i) * SAMPLE_RATE) for i in range(10)])
    onsets_empty = np.array([], dtype=int)
    wav_silent_norm = np.zeros(DURATION * SAMPLE_RATE, dtype=np.float64)
    res_silence_verbatim = verbatim_score_clip(gt_10, onsets_empty, wav_silent_norm, 0.3)
    res_silence_ref = reference_score_clip(gt_10, onsets_empty, wav_silent_norm, 0.3)
    results["test_1a_silence_10gt"] = {
        "description": "Total silence (0 predicted onsets) vs 10 ground-truth onsets",
        "n_gt": 10,
        "n_pred": 0,
        "verbatim_eval_onsets": {
            "acc": round(float(res_silence_verbatim["acc"]), 6),
            "ap": round(float(res_silence_verbatim["ap"]), 6),
            "f1": round(float(res_silence_verbatim["f1"]), 6),
            "len_y_gt": len(res_silence_verbatim["y_gt"]),
            "y_gt": res_silence_verbatim["y_gt"],
            "y_pred": [float(x) for x in res_silence_verbatim["y_pred"]],
        },
        "standard_event_detection_ap": res_silence_ref["ap_standard_event_detection"],
    }

    # --- Test 1b: 0 hits + 1 false positive vs 10 GT onsets ---
    fp_pos = int(7.5 * SAMPLE_RATE)  # >0.3s away from last GT at 6.8s
    onsets_1fp = np.array([fp_pos], dtype=int)
    wav_1fp_norm = make_pulse_wav_norm([fp_pos], [0.5])
    res_1fp_verbatim = verbatim_score_clip(gt_10, onsets_1fp, wav_1fp_norm, 0.3)
    res_1fp_ref = reference_score_clip(gt_10, onsets_1fp, wav_1fp_norm, 0.3)
    results["test_1b_zero_hits_1fp_10gt"] = {
        "description": "0 true positives + 1 false positive vs 10 ground-truth onsets",
        "n_gt": 10,
        "n_pred": 1,
        "verbatim_eval_onsets": {
            "acc": round(float(res_1fp_verbatim["acc"]), 6),
            "ap": round(float(res_1fp_verbatim["ap"]), 6),
            "f1": round(float(res_1fp_verbatim["f1"]), 6),
            "hit_cnt": int(res_1fp_verbatim["hit_cnt"]),
            "len_y_gt": len(res_1fp_verbatim["y_gt"]),
        },
        "standard_event_detection_ap": res_1fp_ref["ap_standard_event_detection"],
    }

    # --- Test 1c: 1 hit matching 1st of 10 GT onsets (early break drops 9 FNs) ---
    onsets_1hit_first = np.array([int(gt_10[0])], dtype=int)
    wav_1hit_first = make_pulse_wav_norm([int(gt_10[0])], [1.0])
    res_1hit_verbatim = verbatim_score_clip(gt_10, onsets_1hit_first, wav_1hit_first, 0.3)
    res_1hit_fixed = reference_score_clip(gt_10, onsets_1hit_first, wav_1hit_first, 0.3)

    # Sweep single-hit match position k = 1..10
    position_sweep = []
    for k in range(10):
        pos = int(gt_10[k])
        ons = np.array([pos], dtype=int)
        wn = make_pulse_wav_norm([pos], [1.0])
        vb = verbatim_score_clip(gt_10, ons, wn, 0.3)
        fx = reference_score_clip(gt_10, ons, wn, 0.3)
        position_sweep.append(
            {
                "matched_gt_index_1based": k + 1,
                "fn_dropped_by_break": 9 - k,
                "verbatim_len_y_gt": len(vb["y_gt"]),
                "verbatim_acc": round(float(vb["acc"]), 6),
                "verbatim_ap": round(float(vb["ap"]), 6),
                "verbatim_f1": round(float(vb["f1"]), 6),
                "true_f1_without_break": fx["f1"],
                "standard_detection_ap": fx["ap_standard_event_detection"],
            }
        )

    mean_verbatim_f1 = float(np.mean([r["verbatim_f1"] for r in position_sweep]))
    true_f1_exact = 2.0 / 11.0

    results["test_1c_one_hit_10gt_early_break"] = {
        "description": "1 predicted onset matching 1st of 10 GT onsets (0 FPs) triggers early break",
        "n_gt": 10,
        "n_pred": 1,
        "verbatim_eval_onsets": {
            "acc": round(float(res_1hit_verbatim["acc"]), 6),
            "ap": round(float(res_1hit_verbatim["ap"]), 6),
            "f1": round(float(res_1hit_verbatim["f1"]), 6),
            "hit_cnt": int(res_1hit_verbatim["hit_cnt"]),
            "len_y_gt": len(res_1hit_verbatim["y_gt"]),
            "fn_dropped": 10 - len(res_1hit_verbatim["y_gt"]),
        },
        "fixed_without_break": {
            "acc": res_1hit_fixed["acc"],
            "f1": res_1hit_fixed["f1"],
            "ap_sklearn_y_pred_zero": res_1hit_fixed["ap_sklearn_y_pred_zero"],
            "ap_standard_event_detection": res_1hit_fixed["ap_standard_event_detection"],
            "len_y_gt": res_1hit_fixed["len_y_gt"],
        },
        "f1_inflation_first_hit": {
            "delta_f1": round(float(res_1hit_verbatim["f1"]) - true_f1_exact, 6),
            "ratio": round(float(res_1hit_verbatim["f1"]) / true_f1_exact, 6),
        },
        "single_hit_position_sweep_summary": {
            "mean_verbatim_f1_across_k1_to_10": round(mean_verbatim_f1, 6),
            "mean_true_f1_across_k1_to_10": round(true_f1_exact, 6),
            "mean_inflation_ratio": round(mean_verbatim_f1 / true_f1_exact, 6),
            "per_position": position_sweep,
        },
    }

    # --- Test 2: 0.25s temporal offset (delta=0.3 default vs CondFoleyGen delta=0.1) ---
    gt_5 = np.array([int(t * SAMPLE_RATE) for t in [1.0, 2.5, 4.0, 5.5, 7.0]])
    pred_offset_250ms = np.array([int((t + 0.25) * SAMPLE_RATE) for t in [1.0, 2.5, 4.0, 5.5, 7.0]])
    wav_offset_norm = make_pulse_wav_norm(pred_offset_250ms.tolist(), [1.0] * 5)

    res_delta03 = verbatim_score_clip(gt_5, pred_offset_250ms, wav_offset_norm, 0.3)
    res_delta01_verbatim = verbatim_score_clip(gt_5, pred_offset_250ms, wav_offset_norm, 0.1)
    res_delta01_ref = reference_score_clip(gt_5, pred_offset_250ms, wav_offset_norm, 0.1)

    results["test_2_temporal_window_0p25s_offset"] = {
        "description": "5 predicted onsets all shifted by +0.25 s (250 ms) from 5 GT onsets",
        "offset_seconds": 0.25,
        "offset_samples": int(0.25 * SAMPLE_RATE),
        "mmaudio_default_delta_0p3_window_samples": int(0.3 * SAMPLE_RATE),
        "condfoleygen_delta_0p1_window_samples": int(0.1 * SAMPLE_RATE),
        "verbatim_with_default_delta_0p3": {
            "acc": round(float(res_delta03["acc"]), 6),
            "ap": round(float(res_delta03["ap"]), 6),
            "f1": round(float(res_delta03["f1"]), 6),
            "hit_cnt": int(res_delta03["hit_cnt"]),
        },
        "with_condfoleygen_window_delta_0p1": {
            "acc": round(float(res_delta01_verbatim["acc"]), 6),
            "f1": round(float(res_delta01_verbatim["f1"]), 6),
            "hit_cnt": int(res_delta01_verbatim["hit_cnt"]),
            "ap_verbatim_sklearn_y_pred_zero": round(float(res_delta01_verbatim["ap"]), 6),
            "ap_standard_event_detection": res_delta01_ref["ap_standard_event_detection"],
        },
    }

    # --- Test 3a: Dropped np.abs(wav) on bipolar waveform ---
    wav_bipolar = np.zeros(DURATION * SAMPLE_RATE, dtype=np.float64)
    pos_peak_idx = int(1.5 * SAMPLE_RATE)
    neg_peak_idx = int(3.5 * SAMPLE_RATE)
    small_pos_idx = int(5.5 * SAMPLE_RATE)
    silence_idx = int(6.5 * SAMPLE_RATE)

    wav_bipolar[pos_peak_idx] = 1.0
    wav_bipolar[neg_peak_idx] = -1.0
    wav_bipolar[small_pos_idx] = 0.1  # 10x smaller amplitude than -1.0!

    wav_norm_bug = verbatim_wav_norm(wav_bipolar)
    wav_abs = np.abs(wav_bipolar)
    wav_norm_abs = (wav_abs - wav_abs.min()) / (wav_abs.max() - wav_abs.min() + 1e-6)

    # Also test a pure negative-only local pulse (surrounded by -0.2 .. -1.0, no positive swing)
    wav_neg_only_window = np.zeros(DURATION * SAMPLE_RATE, dtype=np.float64)
    wav_neg_only_window[int(1.0 * SAMPLE_RATE)] = 1.0  # distant positive spike
    neg_win_center = int(4.0 * SAMPLE_RATE)
    wav_neg_only_window[neg_win_center - CONF_INTERVAL : neg_win_center + CONF_INTERVAL] = -0.2
    wav_neg_only_window[neg_win_center] = -1.0
    wn_neg_bug = verbatim_wav_norm(wav_neg_only_window)
    wa_neg = np.abs(wav_neg_only_window)
    wn_neg_abs = (wa_neg - wa_neg.min()) / (wa_neg.max() - wa_neg.min() + 1e-6)

    results["test_3a_dropped_np_abs_bipolar"] = {
        "description": "Bipolar waveform with +1.0 peak, -1.0 peak, +0.1 ripple, and 0.0 silence",
        "verbatim_without_np_abs": {
            "silence_0p0_maps_to": round(float(wav_norm_bug[silence_idx]), 6),
            "positive_peak_plus1p0_maps_to": round(float(wav_norm_bug[pos_peak_idx]), 6),
            "negative_peak_minus1p0_maps_to": round(float(wav_norm_bug[neg_peak_idx]), 6),
            "small_ripple_plus0p1_maps_to": round(float(wav_norm_bug[small_pos_idx]), 6),
            "ranks_small_plus0p1_above_strong_minus1p0": bool(
                wav_norm_bug[small_pos_idx] > wav_norm_bug[neg_peak_idx]
            ),
        },
        "condfoleygen_with_np_abs": {
            "silence_0p0_maps_to": round(float(wav_norm_abs[silence_idx]), 6),
            "positive_peak_plus1p0_maps_to": round(float(wav_norm_abs[pos_peak_idx]), 6),
            "negative_peak_minus1p0_maps_to": round(float(wav_norm_abs[neg_peak_idx]), 6),
            "small_ripple_plus0p1_maps_to": round(float(wav_norm_abs[small_pos_idx]), 6),
        },
        "negative_only_local_window_conf": {
            "verbatim_window_max_conf": round(
                float(np.max(wn_neg_bug[neg_win_center - CONF_INTERVAL : neg_win_center + CONF_INTERVAL])),
                6,
            ),
            "condfoleygen_with_abs_window_max_conf": round(
                float(np.max(wn_neg_abs[neg_win_center - CONF_INTERVAL : neg_win_center + CONF_INTERVAL])),
                6,
            ),
        },
    }

    # --- Test 3b: Stale onsets[idx] indexing after prior match removal ---
    # Scenario A: default delta=0.3s
    gt_stale_03 = np.array([int(t * SAMPLE_RATE) for t in [1.0, 2.0, 2.45]])
    pred_stale_03 = np.array([int(t * SAMPLE_RATE) for t in [1.0, 2.0, 2.25]])
    wav_stale_03 = np.zeros(DURATION * SAMPLE_RATE, dtype=np.float64)
    # Give s0 a low sample value (0.10) at exact index, but non-zero nearby (0.60) so conf > 0
    wav_stale_03[pred_stale_03[0]] = 0.10
    wav_stale_03[pred_stale_03[0] + 10] = 0.60
    # s1 has high amplitude (0.90), belongs to gt_1=2.0s
    wav_stale_03[pred_stale_03[1]] = 0.90
    # s2 has lower amplitude (0.20), belongs to gt_2=2.45s
    wav_stale_03[pred_stale_03[2]] = 0.20

    res_stale_03_verbatim = verbatim_score_clip(gt_stale_03, pred_stale_03, wav_stale_03, 0.3)
    res_stale_03_fixed = reference_score_clip(
        gt_stale_03, pred_stale_03, wav_stale_03, 0.3, fix_early_break=False, fix_stale_index=True
    )

    # Scenario B: standard delta=0.1s (proving Bug 3b is independent of Bug 2)
    gt_stale_01 = np.array([int(t * SAMPLE_RATE) for t in [1.0, 2.0, 2.15]])
    pred_stale_01 = np.array([int(t * SAMPLE_RATE) for t in [1.0, 2.0, 2.08]])
    wav_stale_01 = np.zeros(DURATION * SAMPLE_RATE, dtype=np.float64)
    wav_stale_01[pred_stale_01[0]] = 0.10
    wav_stale_01[pred_stale_01[0] + 10] = 0.60
    wav_stale_01[pred_stale_01[1]] = 0.90
    wav_stale_01[pred_stale_01[2]] = 0.20

    res_stale_01_verbatim = verbatim_score_clip(gt_stale_01, pred_stale_01, wav_stale_01, 0.1)
    res_stale_01_fixed = reference_score_clip(
        gt_stale_01, pred_stale_01, wav_stale_01, 0.1, fix_early_break=False, fix_stale_index=True
    )

    results["test_3b_stale_onsets_idx_indexing"] = {
        "description": "Stale `wav_norm[onsets[idx]]` reads shifted indices after prior match removal, stealing a candidate needed by the next GT onset",
        "under_default_delta_0p3": {
            "gt_times_sec": [1.0, 2.0, 2.45],
            "pred_times_sec": [1.0, 2.0, 2.25],
            "wav_norm_at_pred_samples": [0.10, 0.90, 0.20],
            "verbatim_stale_onsets_idx": {
                "hit_cnt": int(res_stale_03_verbatim["hit_cnt"]),
                "acc": round(float(res_stale_03_verbatim["acc"]), 6),
                "ap": round(float(res_stale_03_verbatim["ap"]), 6),
                "f1": round(float(res_stale_03_verbatim["f1"]), 6),
                "onsets_res": res_stale_03_verbatim["onsets_res"],
            },
            "fixed_onsets_onuse_idx": {
                "hit_cnt": res_stale_03_fixed["hit_cnt"],
                "acc": res_stale_03_fixed["acc"],
                "ap": res_stale_03_fixed["ap_sklearn_y_pred_zero"],
                "f1": res_stale_03_fixed["f1"],
            },
        },
        "under_condfoleygen_delta_0p1": {
            "gt_times_sec": [1.0, 2.0, 2.15],
            "pred_times_sec": [1.0, 2.0, 2.08],
            "wav_norm_at_pred_samples": [0.10, 0.90, 0.20],
            "verbatim_stale_onsets_idx": {
                "hit_cnt": int(res_stale_01_verbatim["hit_cnt"]),
                "acc": round(float(res_stale_01_verbatim["acc"]), 6),
                "ap": round(float(res_stale_01_verbatim["ap"]), 6),
                "f1": round(float(res_stale_01_verbatim["f1"]), 6),
                "onsets_res": res_stale_01_verbatim["onsets_res"],
            },
            "fixed_onsets_onuse_idx": {
                "hit_cnt": res_stale_01_fixed["hit_cnt"],
                "acc": res_stale_01_fixed["acc"],
                "ap": res_stale_01_fixed["ap_sklearn_y_pred_zero"],
                "f1": res_stale_01_fixed["f1"],
            },
        },
    }

    # --- Secondary test: onset_nms mutating list during iteration ---
    # Three closely spaced onsets within 0.05s (1102 samples): s0, s1, s2 where s0 has highest conf.
    # Removing s1 shifts s2 into s1's slot, causing the `for o in onset_remain` iterator to skip s2!
    nms_onsets = np.array([int(1.00 * SAMPLE_RATE), int(1.02 * SAMPLE_RATE), int(1.04 * SAMPLE_RATE)])
    nms_wav = np.zeros(DURATION * SAMPLE_RATE, dtype=np.float64)
    # Give s0 highest local peak (1.0), s1=0.5, s2=0.4 outside each other's peak?
    # Note conf_interval is 0.05s so all 3 share s0's peak -> equal confidence -> argsort[::-1] picks s2 first!
    # Wait: make s2's window exclude s0 by spacing: s0=1.00, s1=1.03, s2=1.045; put peak at 0.955 (only in s0's +-0.05s window!)
    nms_onsets = np.array([int(1.00 * SAMPLE_RATE), int(1.02 * SAMPLE_RATE), int(1.04 * SAMPLE_RATE)])
    nms_wav[int(0.96 * SAMPLE_RATE)] = 1.0  # within +-0.05s of 1.00s only (1.00-0.96=0.04<0.05; 1.02-0.96=0.06>0.05)
    nms_wav[int(1.02 * SAMPLE_RATE)] = 0.5
    nms_wav[int(1.04 * SAMPLE_RATE)] = 0.4
    nms_out = verbatim_onset_nms(nms_onsets, nms_wav, window=0.05)
    results["secondary_onset_nms_list_mutation"] = {
        "description": "3 onsets at 1.00s, 1.02s, 1.04s (all within 0.05s of 1.00s); removing 1.02s mid-iteration skips 1.04s",
        "input_onsets_sec": [1.00, 1.02, 1.04],
        "verbatim_onset_nms_output_sec": [round(float(x) / SAMPLE_RATE, 4) for x in nms_out.tolist()],
        "expected_nms_output_sec": [1.00],
        "failed_to_suppress_within_window": len(nms_out) > 1,
    }

    return results


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Verify eval_onsets.py defects in hkchengrex/MMAudio."
    )
    parser.add_argument(
        "--repo",
        type=Path,
        required=True,
        help="Path to cloned hkchengrex/MMAudio repository.",
    )
    parser.add_argument(
        "--condfoleygen",
        type=Path,
        default=None,
        help="Optional path to upstream XYPB/CondFoleyGen/predict_onset.py.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional path to write JSON verification report.",
    )
    args = parser.parse_args()

    eval_path = args.repo / "eval_onsets.py"
    if not eval_path.is_file():
        raise FileNotFoundError(f"eval_onsets.py not found under {args.repo}")

    checked_commit = get_git_commit(args.repo)
    ast_audit = audit_eval_onsets_ast(eval_path)
    verbatim_wav_norm, verbatim_onset_nms, verbatim_score_clip = build_verbatim_evaluators(
        eval_path
    )
    tests = run_verification_tests(
        verbatim_wav_norm, verbatim_onset_nms, verbatim_score_clip
    )

    report: dict[str, Any] = {
        "repository": "https://github.com/hkchengrex/MMAudio",
        "target_file": "eval_onsets.py",
        "expected_commit": EXPECTED_MMAUDIO_COMMIT,
        "checked_commit": checked_commit,
        "commit_matches": checked_commit == EXPECTED_MMAUDIO_COMMIT,
        "metric_backend": METRIC_BACKEND,
        "ast_audit": ast_audit,
        "deterministic_tests": tests,
    }

    if args.condfoleygen is not None and args.condfoleygen.is_file():
        report["upstream_condfoleygen_comparison"] = {
            "upstream_url": "https://github.com/XYPB/CondFoleyGen/blob/main/predict_onset.py",
            "reference_commit": EXPECTED_CONDFOLEYGEN_COMMIT,
            **audit_condfoleygen_comparison(args.condfoleygen),
        }

    formatted = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(formatted + "\n", encoding="utf-8")
        print(f"Wrote verification report to {args.out}")
    else:
        print(formatted)


if __name__ == "__main__":
    main()
