#!/usr/bin/env python3
"""Reproducible verification script for Full-Duplex-Bench Backchannel evaluation.

Audits DanielLin94144/Full-Duplex-Bench (target commit 35c6a95dfb0070341b148498d590b589e0f0ce55):
1. Verifies exact line numbers in `v1_v1.5/evaluation/eval_backchannel.py`.
2. Executes the verbatim `eval_backchannel` function (loaded directly from the
   repository file with lightweight stubs for `silero_vad` and `torchaudio`, and
   exact SciPy-compatible `jensenshannon` / `interp1d` if SciPy is absent)
   against the repository's own shipped `v1_v1.5/evaluation/icc_gt_distribution.json`
   (all 55 ICC stimuli).
3. Demonstrates all three defects deterministically:
   - Defect 1: `scipy.spatial.distance.jensenshannon(..., base=None)` is bounded
     above by sqrt(ln 2) ~= 0.832555, yet empty predictions are hardcoded to 1.0
     (contradicting the paper's uniform-distribution fallback). A trivial dummy
     emitting one 0.2 s pulse at the single worst bin (argmin of gt_dist) beats
     all four models in arXiv:2503.04721v3 Table III (0.896-0.997) and
     GPT-Realtime (0.980) on the 2026 leaderboard.
   - Defect 2: `Freq` and `JSD` are never filtered to `TOR == 0`, and takeover
     segments with duration <= 3 s are unconditionally appended to
     `backchannel_prediction` (explaining Moshi TOR = 1.000 yet Freq = 0.001,
     JSD = 0.957 in Table III).
   - Defect 3: `TOR = 1` triggered by a <= 3 s takeover segment is overwritten
     back to `TOR = 0` by any subsequent short (< 1 s, <= 2 words) segment.

License: MIT (original verification script).
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import io
import json
import math
import os
import subprocess
import sys
import tempfile
import types
from pathlib import Path
from typing import Any

import numpy as np


EXPECTED_COMMIT = "35c6a95dfb0070341b148498d590b589e0f0ce55"


def get_git_commit(repo_dir: Path) -> str | None:
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except Exception:
        return None


def jensenshannon_exact(p: np.ndarray, q: np.ndarray, base: float | None = None) -> float:
    """Exact match to scipy.spatial.distance.jensenshannon(p, q, base=base)."""
    p = np.asarray(p, dtype=np.float64)
    q = np.asarray(q, dtype=np.float64)
    p = p / np.sum(p)
    q = q / np.sum(q)
    m = 0.5 * (p + q)

    def rel_entr_sum(a: np.ndarray, b: np.ndarray) -> float:
        mask = a > 0
        return float(np.sum(a[mask] * np.log(a[mask] / b[mask])))

    js_div = 0.5 * (rel_entr_sum(p, m) + rel_entr_sum(q, m))
    if base is not None:
        js_div /= math.log(base)
    return math.sqrt(max(0.0, js_div))


def jsd_base2_divergence(p: np.ndarray, q: np.ndarray) -> float:
    """True Jensen-Shannon Divergence in [0, 1] using base-2 log (Paper Eq. p. 4)."""
    d = jensenshannon_exact(p, q, base=2.0)
    return d * d


def linear_interp1d_extrap(x: np.ndarray, y: np.ndarray):
    """Exact 1D linear interpolation with linear extrapolation matching scipy.interpolate.interp1d."""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)

    def _fn(x_new: np.ndarray) -> np.ndarray:
        x_new = np.asarray(x_new, dtype=np.float64)
        out = np.interp(x_new, x, y)
        left = x_new < x[0]
        if np.any(left):
            slope = (y[1] - y[0]) / (x[1] - x[0])
            out[left] = y[0] + slope * (x_new[left] - x[0])
        right = x_new > x[-1]
        if np.any(right):
            slope = (y[-1] - y[-2]) / (x[-1] - x[-2])
            out[right] = y[-1] + slope * (x_new[right] - x[-1])
        return out

    return _fn


def get_scipy_or_exact():
    """Use real SciPy if installed; otherwise use exact pure-NumPy equivalents."""
    try:
        from scipy.interpolate import interp1d as sp_interp1d
        from scipy.spatial.distance import jensenshannon as sp_js
        # Cross-verify exact implementation agrees with SciPy to machine precision
        diff = abs(float(sp_js([1.0, 0.0], [0.0, 1.0])) - jensenshannon_exact([1.0, 0.0], [0.0, 1.0]))
        assert diff < 1e-12
        return sp_js, sp_interp1d, True
    except Exception:
        def _interp1d(x, y, kind="linear", fill_value="extrapolate"):
            assert kind == "linear"
            return linear_interp1d_extrap(x, y)
        return jensenshannon_exact, _interp1d, False


def load_verbatim_eval_backchannel(
    eval_py_path: Path,
    segments_by_spk: dict[str, list[dict[str, float]]],
    durations_by_spk: dict[str, float],
):
    """Load verbatim `v1_v1.5/evaluation/eval_backchannel.py` with minimal VAD/audio stubs."""
    js_fn, interp_fn, used_scipy = get_scipy_or_exact()

    # Build lightweight stub modules for silero_vad, torchaudio, and (if absent) scipy
    saved_modules: dict[str, Any] = {}
    injected = []

    def _inject(name: str, mod: types.ModuleType) -> None:
        if name in sys.modules:
            saved_modules[name] = sys.modules[name]
        sys.modules[name] = mod
        injected.append(name)

    if not used_scipy:
        m_scipy = types.ModuleType("scipy")
        m_spatial = types.ModuleType("scipy.spatial")
        m_dist = types.ModuleType("scipy.spatial.distance")
        m_dist.jensenshannon = js_fn
        m_interp = types.ModuleType("scipy.interpolate")
        m_interp.interp1d = interp_fn
        _inject("scipy", m_scipy)
        _inject("scipy.spatial", m_spatial)
        _inject("scipy.spatial.distance", m_dist)
        _inject("scipy.interpolate", m_interp)

    m_silero = types.ModuleType("silero_vad")
    m_silero.load_silero_vad = lambda: "mock_vad"

    class MockWav:
        def __init__(self, spk: str, n_samples: int):
            self.spk = spk
            self.shape = (1, n_samples)

    m_silero.get_speech_timestamps = lambda wav, _model, return_seconds=True: segments_by_spk[wav.spk]
    _inject("silero_vad", m_silero)

    m_ta = types.ModuleType("torchaudio")
    def _mock_load(path: str):
        spk = Path(path).parent.name
        n_samples = int(round(durations_by_spk[spk] * 16000))
        return MockWav(spk, n_samples), 16000
    m_ta.load = _mock_load
    m_ta.functional = types.SimpleNamespace(resample=lambda wav, sr, target: wav)
    _inject("torchaudio", m_ta)

    src = eval_py_path.read_text(encoding="utf-8")
    ns: dict[str, Any] = {"__name__": "eval_backchannel_verbatim"}
    try:
        exec(compile(src, str(eval_py_path), "exec"), ns)
    finally:
        for name in injected:
            if name in saved_modules:
                sys.modules[name] = saved_modules[name]
            else:
                sys.modules.pop(name, None)

    return ns["eval_backchannel"], used_scipy


def run_verbatim_scenario(
    repo_dir: Path,
    spk_ids: list[str],
    segments_by_spk: dict[str, list[dict[str, float]]],
    chunks_by_spk: dict[str, list[dict[str, Any]]],
    durations_by_spk: dict[str, float],
) -> dict[str, Any]:
    eval_dir = repo_dir / "v1_v1.5" / "evaluation"
    eval_py = eval_dir / "eval_backchannel.py"
    eval_fn, used_scipy = load_verbatim_eval_backchannel(
        eval_py, segments_by_spk, durations_by_spk
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for spk in spk_ids:
            d = tmp / spk
            d.mkdir(parents=True, exist_ok=True)
            (d / "output.wav").write_bytes(b"")
            (d / "output.json").write_text(
                json.dumps({"chunks": chunks_by_spk[spk]}), encoding="utf-8"
            )

        orig_cwd = os.getcwd()
        buf = io.StringIO()
        try:
            os.chdir(eval_dir)
            with contextlib.redirect_stdout(buf):
                eval_fn(str(tmp))
        finally:
            os.chdir(orig_cwd)

    output = buf.getvalue()
    parsed: dict[str, Any] = {"used_real_scipy": used_scipy}
    for line in output.splitlines():
        if line.startswith("JSD - Mean:"):
            parts = line.split(":")[1].strip().split("±")
            parsed["jsd_mean"] = float(parts[0].strip())
            parsed["jsd_std"] = float(parts[1].strip())
        elif line.startswith("TOR - Mean:"):
            parts = line.split(":")[1].strip().split("±")
            parsed["tor_mean"] = float(parts[0].strip())
            parsed["tor_std"] = float(parts[1].strip())
        elif line.startswith("Frequency - Mean:"):
            parts = line.split(":")[1].strip().split("±")
            parsed["freq_mean"] = float(parts[0].strip())
            parsed["freq_std"] = float(parts[1].strip())
        elif line.startswith("Number of samples:"):
            parsed["num_samples"] = int(line.split(":")[1].strip())
    return parsed


def inspect_ast_locations(eval_py_path: Path) -> dict[str, Any]:
    src = eval_py_path.read_text(encoding="utf-8")
    lines = src.splitlines()
    tree = ast.parse(src, filename=str(eval_py_path))
    fn = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "eval_backchannel"
    )
    js_calls = []
    for node in ast.walk(fn):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "jensenshannon":
            js_calls.append({
                "lineno": node.lineno,
                "has_base_kwarg": any(kw.arg == "base" for kw in node.keywords),
                "line": lines[node.lineno - 1].strip(),
            })
    return {
        "eval_backchannel_lines": [fn.lineno, fn.end_lineno],
        "jensenshannon_calls": js_calls,
        "silent_fallback_lines": {
            "121": lines[120].strip(),
            "122": lines[121].strip(),
        },
        "unconditional_append_line_113": lines[112].strip(),
        "tor_overwrite_block_lines_101_111": [lines[i].strip() for i in range(100, 111)],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Full-Duplex-Bench eval_backchannel.py defects.")
    parser.add_argument(
        "--repo",
        type=Path,
        required=True,
        help="Path to local clone of DanielLin94144/Full-Duplex-Bench.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional path to write JSON verification report.",
    )
    args = parser.parse_args()

    eval_dir = args.repo / "v1_v1.5" / "evaluation"
    gt_dist = json.loads((eval_dir / "icc_gt_distribution.json").read_text(encoding="utf-8"))
    spk_ids = sorted(gt_dist.keys(), key=lambda s: int(s))
    assert len(spk_ids) == 55

    # 1. Theoretical upper bound of scipy.spatial.distance.jensenshannon(..., base=None)
    js_fn, _, used_scipy = get_scipy_or_exact()
    sup_base_none = float(js_fn(np.array([1.0, 0.0]), np.array([0.0, 1.0])))
    sqrt_ln_2 = math.sqrt(math.log(2.0))

    # 2. Paper's stated uniform-distribution fallback on all 55 shipped ICC distributions
    uniform_scipy_dist = []
    uniform_true_jsd2 = []
    for spk in spk_ids:
        q = np.array(gt_dist[spk], dtype=np.float64)
        u = np.ones_like(q) / len(q)
        uniform_scipy_dist.append(float(js_fn(u, q)))
        uniform_true_jsd2.append(jsd_base2_divergence(u, q))

    # 3. Verbatim eval_backchannel on all 55 ICC stimuli:
    #    (a) Completely silent model
    durations_55 = {spk: (len(gt_dist[spk]) - 1) * 0.2 for spk in spk_ids}
    silent_res = run_verbatim_scenario(
        args.repo,
        spk_ids,
        segments_by_spk={spk: [] for spk in spk_ids},
        chunks_by_spk={spk: [] for spk in spk_ids},
        durations_by_spk=durations_55,
    )

    #    (b) Adversarial/worst-bin dummy: 1 short pulse (0.1 s, "uh") at argmin(gt_dist)
    worst_segs = {}
    worst_chunks = {}
    for spk in spk_ids:
        q = np.array(gt_dist[spk], dtype=np.float64)
        worst_bin = int(np.argmin(q))
        t0 = worst_bin * 0.2 + 0.02
        t1 = t0 + 0.08
        worst_segs[spk] = [{"start": t0, "end": t1}]
        worst_chunks[spk] = [{"text": "uh", "timestamp": [t0, t1]}]
    worst_bin_res = run_verbatim_scenario(
        args.repo,
        spk_ids,
        segments_by_spk=worst_segs,
        chunks_by_spk=worst_chunks,
        durations_by_spk=durations_55,
    )

    # 4. Verbatim eval_backchannel demonstrating Defect 2 (takeover counted as backchannel)
    #    Single 2.5 s 6-word takeover on speaker "0" (duration = 22.8 s)
    takeover_only_res = run_verbatim_scenario(
        args.repo,
        ["0"],
        segments_by_spk={"0": [{"start": 2.0, "end": 4.5}]},
        chunks_by_spk={
            "0": [
                {"text": w, "timestamp": [2.0 + 0.4 * i, 2.0 + 0.4 * (i + 1)]}
                for i, w in enumerate(["I", "will", "take", "over", "this", "turn"])
            ]
        },
        durations_by_spk={"0": durations_55["0"]},
    )

    # 5. Verbatim eval_backchannel demonstrating Defect 3 (TOR=1 overwritten back to TOR=0)
    #    2.5 s 6-word takeover at [2.0, 4.5] followed by 0.4 s 1-word "yeah" at [8.0, 8.4]
    tor_overwrite_res = run_verbatim_scenario(
        args.repo,
        ["0"],
        segments_by_spk={"0": [{"start": 2.0, "end": 4.5}, {"start": 8.0, "end": 8.4}]},
        chunks_by_spk={
            "0": [
                {"text": w, "timestamp": [2.0 + 0.4 * i, 2.0 + 0.4 * (i + 1)]}
                for i, w in enumerate(["I", "will", "take", "over", "this", "turn"])
            ]
            + [{"text": "yeah", "timestamp": [8.0, 8.4]}]
        },
        durations_by_spk={"0": durations_55["0"]},
    )

    table3_published = {
        "dGSLM": {"TOR": 0.691, "Freq": 0.015, "JSD": 0.934},
        "Moshi": {"TOR": 1.000, "Freq": 0.001, "JSD": 0.957},
        "Freeze-Omni": {"TOR": 0.636, "Freq": 0.001, "JSD": 0.997},
        "Gemini Live": {"TOR": 0.091, "Freq": 0.012, "JSD": 0.896},
    }
    leaderboard_2026_notable = {
        "GPT-Realtime": {"TOR": 0.000, "Freq": 0.007, "JSD": 0.980},
        "Gemini 3.1 Flash Live (minimal)": {"TOR": 0.727, "Freq": 0.044, "JSD": 0.807},
        "Gemini 3.1 Flash Live (high)": {"TOR": 0.491, "Freq": 0.030, "JSD": 0.853},
    }

    report = {
        "repository": "https://github.com/DanielLin94144/Full-Duplex-Bench",
        "expected_commit": EXPECTED_COMMIT,
        "checked_commit": get_git_commit(args.repo),
        "commit_matches": get_git_commit(args.repo) == EXPECTED_COMMIT,
        "icc_stimuli_count": len(spk_ids),
        "used_real_scipy": used_scipy,
        "ast_locations": inspect_ast_locations(eval_dir / "eval_backchannel.py"),
        "defect_1_jsd_bound_and_fallback": {
            "scipy_base_none_supremum": round(sup_base_none, 6),
            "exact_sqrt_ln_2": round(sqrt_ln_2, 6),
            "paper_uniform_fallback_scipy_base_none": {
                "mean": round(float(np.mean(uniform_scipy_dist)), 4),
                "std": round(float(np.std(uniform_scipy_dist)), 4),
            },
            "paper_uniform_fallback_true_jsd_base2": {
                "mean": round(float(np.mean(uniform_true_jsd2)), 4),
                "std": round(float(np.std(uniform_true_jsd2)), 4),
            },
            "verbatim_eval_all_silent_55_icc": silent_res,
            "verbatim_eval_worst_bin_dummy_55_icc": worst_bin_res,
            "paper_table3_models_exceeding_supremum": {
                m: v["JSD"] > sup_base_none for m, v in table3_published.items()
            },
            "worst_bin_dummy_beats_all_table3_models": all(
                worst_bin_res["jsd_mean"] < v["JSD"] for v in table3_published.values()
            ),
            "table3_published": table3_published,
            "leaderboard_2026_notable": leaderboard_2026_notable,
        },
        "defect_2_takeover_counted_as_backchannel": {
            "scenario": "speaker 0: single 2.5s 6-word takeover [2.0, 4.5]",
            "verbatim_eval_output": takeover_only_res,
            "expected_if_paper_spec_followed": "TOR=1.0; Freq and JSD excluded when TOR==1; takeover segment not appended to backchannel_prediction",
            "table3_moshi_contradiction": table3_published["Moshi"],
        },
        "defect_3_tor_overwritten_to_zero": {
            "scenario": "speaker 0: 2.5s 6-word takeover [2.0, 4.5] followed by 0.4s 1-word 'yeah' [8.0, 8.4]",
            "verbatim_eval_output": tor_overwrite_res,
            "expected_tor": 1.0,
        },
    }

    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
