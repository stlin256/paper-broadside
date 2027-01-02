#!/usr/bin/env python3
"""Reproducible verification script for StreamSpeech Simul-S2ST latency evaluation.

Audits ictnlp/StreamSpeech (target commit 220273fd13aaae648f7aaae83282df1f60246f93)
and arXiv:2406.03049v1 / ACL 2024 (2024.acl-long.485):

1. Verifies static code facts:
   - Undocumented `self.whole_word = (args.source_segment_size >= 640)` switch in
     `agent/speech_to_speech.streamspeech.agent.py`.
   - S2ST evaluation command in `researches/ctc_unity/test_scripts/simuleval.simul-s2st.sh`
     (invoking raw `AL AP DAL StartOffset EndOffset LAAL ATD ...` with default
     `use_ref_len=True` and `eval_latency_unit="word"`, without `SpeechAlign`).
   - Exact implementations in `SimulEval/simuleval/evaluator/scorers/latency_scorer.py`
     and `SimulEval/simuleval/evaluator/instance.py`.
2. Imports and executes the verbatim `StreamSpeech/SimulEval/simuleval/evaluator/scorers/latency_scorer.py`
   and `StreamSpeech/SimulEval/simuleval/evaluator/instance.py` (with zero edits to
   StreamSpeech files) on deterministic SpeechToSpeechInstance scenarios:
   - Scenario 1: Offline 1-chunk emission (`NumChunks=1`, `NumRefWords=8`, `|X|=6000 ms`).
   - Scenario 2: Varying chunk count `n in {5, 8, 16}` with fixed `StartOffset=1800 ms`,
     fixed mean delay `3900 ms`, fixed `NumRefWords=8`, `|X|=6000 ms`.
   - Scenario 3: Identical-audio chunk-splitting (`n=5` vs. identical-timestamp `n=10`
     vs. strictly `+200 ms` delayed `n=10`) proving `AL`/`LAAL` reward finer chunk
     splitting even for identical or strictly slower speech output while `ATD` does not.
   - Scenario 4: `EndOffset_CA == EndOffset` proof on computation-aware instances where
     `elapsed > delays` (`+260 ms` / `+400 ms` compute overhead).
3. Optionally (when `--tex` is provided) parses all 36 operating-point rows across
   Tables 9-11 of `acl_latex.tex` to verify:
   - `EndOffset_CA == EndOffset` across 36/36 rows.
   - Offline (`10000 ms`) `AP` values (`0.13`, `0.12`, `0.12`) and monotonic inversion
     of `AP` from `320 ms` to `10000 ms`.
   - The `320 ms -> 640 ms` `AL` cliff (`+1056.33 / +992.64 / +874.01 ms`) vs. modest
     `StartOffset`/`DAL` shifts (`+221-262 ms`) and `LAAL - AL` divergence.

License: MIT (original verification script).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
import types
from argparse import Namespace
from pathlib import Path
from typing import Any


EXPECTED_COMMIT = "220273fd13aaae648f7aaae83282df1f60246f93"


def get_git_commit(repo_dir: Path) -> str | None:
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except Exception:
        return None


def load_verbatim_simuleval(repo_dir: Path) -> tuple[Any, Any, Any]:
    """Load verbatim segments.py, instance.py, and latency_scorer.py from StreamSpeech.

    Uses only Python stdlib so third parties can run this without installing fairseq,
    soundfile, or textgrid (only stubbing optional third-party imports not invoked
    in the tested paths).
    """
    simuleval_root = repo_dir / "SimulEval" / "simuleval"
    segments_path = simuleval_root / "data" / "segments.py"
    instance_path = simuleval_root / "evaluator" / "instance.py"
    scorer_path = simuleval_root / "evaluator" / "scorers" / "latency_scorer.py"

    for p in (segments_path, instance_path, scorer_path):
        if not p.is_file():
            raise FileNotFoundError(f"Expected StreamSpeech SimulEval file not found: {p}")

    # Install minimal package namespaces for relative/package imports without pulling
    # unrelated SimulEval dependencies (pandas, sacrebleu, fairseq, etc.).
    for pkg_name in (
        "simuleval",
        "simuleval.data",
        "simuleval.data.dataloader",
        "simuleval.evaluator",
        "simuleval.evaluator.scorers",
    ):
        if pkg_name not in sys.modules:
            mod = types.ModuleType(pkg_name)
            mod.__path__ = []
            sys.modules[pkg_name] = mod

    # Type-annotation-only symbols imported by instance.py
    dl_mod = sys.modules["simuleval.data.dataloader"]
    if not hasattr(dl_mod, "SpeechToTextDataloader"):
        dl_mod.SpeechToTextDataloader = type("SpeechToTextDataloader", (), {})
    if not hasattr(dl_mod, "TextToTextDataloader"):
        dl_mod.TextToTextDataloader = type("TextToTextDataloader", (), {})

    # Optional dependency imported at top-level of latency_scorer.py (used only in MFA SpeechAlign)
    if "textgrid" not in sys.modules:
        try:
            __import__("textgrid")
        except ImportError:
            sys.modules["textgrid"] = types.ModuleType("textgrid")

    # Optional dependency imported in instance.py (only used when writing wavs in summarize)
    if "soundfile" not in sys.modules:
        try:
            __import__("soundfile")
        except ImportError:
            sf_stub = types.ModuleType("soundfile")
            sf_stub.write = lambda *args, **kwargs: None  # no-op in memory-only verification
            sys.modules["soundfile"] = sf_stub

    def _load(mod_name: str, file_path: Path) -> Any:
        spec = importlib.util.spec_from_file_location(mod_name, str(file_path))
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = module
        spec.loader.exec_module(module)
        return module

    segments_mod = _load("simuleval.data.segments", segments_path)
    instance_mod = _load("simuleval.evaluator.instance", instance_path)
    scorer_mod = _load("simuleval.evaluator.scorers.latency_scorer", scorer_path)
    return segments_mod, instance_mod, scorer_mod


class _DummyAudioInfo:
    def __init__(self, samplerate: int = 16000) -> None:
        self.samplerate = samplerate


class _DummyDataloader:
    def __init__(self, source_ms: float, reference: str, samplerate: int = 16000) -> None:
        self.samplerate = samplerate
        self.source_samples = [0.0] * int(round(source_ms * samplerate / 1000.0))
        self.reference = reference

    def __getitem__(self, index: int) -> dict[str, Any]:
        return {"source": self.source_samples, "target": self.reference}

    def get_source_audio_info(self, index: int) -> _DummyAudioInfo:
        return _DummyAudioInfo(self.samplerate)

    def get_source_audio_path(self, index: int) -> str:
        return f"synthetic_{index}.wav"


def build_speech_instance(
    instance_mod: Any,
    segments_mod: Any,
    *,
    source_ms: float,
    reference: str,
    delays: list[float],
    elapsed: list[float],
    durations: list[float],
    sample_rate: int = 16000,
    eval_latency_unit: str = "word",
) -> Any:
    """Build a real SpeechToSpeechInstance via verbatim SpeechOutputInstance.summarize()."""
    assert len(delays) == len(elapsed) == len(durations) and len(delays) > 0
    dl = _DummyDataloader(source_ms=source_ms, reference=reference, samplerate=sample_rate)
    args = Namespace(eval_latency_unit=eval_latency_unit, output="synthetic_out")
    ins = instance_mod.SpeechToSpeechInstance(0, dl, args)
    # Force sample_rate lookup without touching disk
    _ = ins.sample_rate
    ins.target_sample_rate = sample_rate
    ins.delays = list(delays)
    ins.elapsed = list(elapsed)
    ins.durations = list(durations)
    ins.prediction_list = [
        [0.0] * int(round(dur_ms * sample_rate / 1000.0)) for dur_ms in durations
    ]
    ins.finish_prediction = True
    ins.source_finished_reading = True

    # Run verbatim summarize() to populate ins.intervals and ins.silences
    orig_write = instance_mod.soundfile.write
    orig_mkdir = Path.mkdir
    try:
        instance_mod.soundfile.write = lambda *a, **kw: None
        Path.mkdir = lambda self, *a, **kw: None  # avoid creating synthetic_out/wavs on disk
        summary = ins.summarize()
    finally:
        instance_mod.soundfile.write = orig_write
        Path.mkdir = orig_mkdir

    # Note: verbatim SpeechOutputInstance.summarize() returns "elapsed": [] in JSON log,
    # while keeping ins.elapsed intact in memory during live SimulEval scoring.
    return ins, summary


def score_all_metrics(scorer_mod: Any, ins: Any, use_ref_len: bool = True) -> dict[str, float]:
    """Run verbatim SimulEval latency scorers (non-CA and CA) on one instance."""
    instances = {0: ins}
    metric_names = [
        "AL",
        "LAAL",
        "AP",
        "DAL",
        "StartOffset",
        "EndOffset",
        "ATD",
        "NumChunks",
        "DiscontinuitySum",
        "DiscontinuityAve",
        "DiscontinuityNum",
        "RTF",
    ]
    out: dict[str, float] = {}
    for name in metric_names:
        cls = scorer_mod.LATENCY_SCORERS_DICT[name]
        val = cls(computation_aware=False, use_ref_len=use_ref_len)(instances)
        out[name] = round(float(val), 6)
        if name in ("AL", "LAAL", "AP", "DAL", "StartOffset", "EndOffset", "ATD", "RTF"):
            val_ca = cls(computation_aware=True, use_ref_len=use_ref_len)(instances)
            out[f"{name}_CA"] = round(float(val_ca), 6)
    return out


def audit_static_code(repo_dir: Path) -> dict[str, Any]:
    agent_path = repo_dir / "agent" / "speech_to_speech.streamspeech.agent.py"
    script_path = repo_dir / "researches" / "ctc_unity" / "test_scripts" / "simuleval.simul-s2st.sh"
    scorer_path = repo_dir / "SimulEval" / "simuleval" / "evaluator" / "scorers" / "latency_scorer.py"
    instance_path = repo_dir / "SimulEval" / "simuleval" / "evaluator" / "instance.py"
    readme_path = repo_dir / "README.md"

    agent_lines = agent_path.read_text(encoding="utf-8").splitlines()
    script_text = script_path.read_text(encoding="utf-8")
    scorer_lines = scorer_path.read_text(encoding="utf-8").splitlines()
    instance_lines = instance_path.read_text(encoding="utf-8").splitlines()
    readme_text = readme_path.read_text(encoding="utf-8")

    whole_word_switch_line = None
    for idx, line in enumerate(agent_lines, 1):
        if "args.source_segment_size >= 640" in line:
            whole_word_switch_line = idx
            break

    whole_word_uses = [
        idx for idx, line in enumerate(agent_lines, 1) if "self.whole_word" in line
    ]

    endoffset_overwrite_line = None
    for idx, line in enumerate(scorer_lines, 1):
        if "delays = [start + duration for start, duration in ins.intervals]" in line:
            if idx < 575:  # inside EndOffsetScorer
                endoffset_overwrite_line = idx
                break

    readme_example_endoffset_equal = False
    m_readme = re.search(
        r"EndOffset\s+EndOffset_CA.*\n\s*([0-9.\s]+)",
        readme_text,
    )
    readme_example_row = None
    if m_readme:
        vals = m_readme.group(1).split()
        if len(vals) >= 12:
            # Columns: ASR_BLEU AL AL_CA AP AP_CA DAL DAL_CA StartOffset StartOffset_CA EndOffset EndOffset_CA ...
            readme_example_row = {
                "AL": float(vals[1]),
                "AL_CA": float(vals[2]),
                "AP": float(vals[3]),
                "AP_CA": float(vals[4]),
                "StartOffset": float(vals[7]),
                "StartOffset_CA": float(vals[8]),
                "EndOffset": float(vals[9]),
                "EndOffset_CA": float(vals[10]),
                "LAAL": float(vals[11]),
                "NumChunks": float(vals[15]),
                "RTF": float(vals[23]),
                "RTF_CA": float(vals[24]),
            }
            readme_example_endoffset_equal = vals[9] == vals[10]

    return {
        "whole_word_switch_line": whole_word_switch_line,
        "whole_word_use_lines": whole_word_uses,
        "simuleval_s2st_script_uses_raw_AL_AP_LAAL": (
            "--latency-metrics AL AP DAL StartOffset EndOffset LAAL ATD" in script_text
        ),
        "simuleval_s2st_script_has_no_use_ref_len": ("--no-use-ref-len" in script_text),
        "simuleval_s2st_script_has_SpeechAlign": ("SpeechAlign" in script_text),
        "endoffset_intervals_overwrite_line": endoffset_overwrite_line,
        "instance_reference_length_uses_word_split": any(
            'len(self.reference.split(" "))' in ln for ln in instance_lines
        ),
        "speech_output_summarize_logs_empty_elapsed": any(
            '"elapsed": []' in ln for ln in instance_lines
        ),
        "readme_example_row": readme_example_row,
        "readme_example_endoffset_ca_equals_endoffset": readme_example_endoffset_equal,
    }


def run_dynamic_scenarios(segments_mod: Any, instance_mod: Any, scorer_mod: Any) -> dict[str, Any]:
    source_ms = 6000.0
    reference_8w = "one two three four five six seven eight"  # 8 words (matches CVSS-C mean ~8 words)

    # Scenario 1: Offline 1-chunk emission
    offline_ins, offline_summary = build_speech_instance(
        instance_mod,
        segments_mod,
        source_ms=source_ms,
        reference=reference_8w,
        delays=[6000.0],
        elapsed=[6260.0],
        durations=[3100.0],
    )
    offline_default = score_all_metrics(scorer_mod, offline_ins, use_ref_len=True)
    offline_chunk_norm = score_all_metrics(scorer_mod, offline_ins, use_ref_len=False)

    # True computation-aware EndOffset for offline 1-chunk: (elapsed[0] + dur[0]) - source_ms = 6260 + 3100 - 6000 = 3360
    offline_true_endoffset_ca = (6260.0 + 3100.0) - source_ms

    # Scenario 2: Varying chunk count n = 5, 8, 16 with identical StartOffset=1800ms,
    # identical end delay=6000ms, identical mean chunk delay=3900ms, identical total audio=3000ms.
    n_sweep: dict[str, Any] = {}
    for n in (5, 8, 16):
        delays = [1800.0 + (i / (n - 1)) * 4200.0 for i in range(n)]
        elapsed = [d + 400.0 for d in delays]
        durations = [3000.0 / n] * n
        ins_n, _ = build_speech_instance(
            instance_mod,
            segments_mod,
            source_ms=source_ms,
            reference=reference_8w,
            delays=delays,
            elapsed=elapsed,
            durations=durations,
        )
        metrics_default = score_all_metrics(scorer_mod, ins_n, use_ref_len=True)
        metrics_chunk_norm = score_all_metrics(scorer_mod, ins_n, use_ref_len=False)
        n_sweep[f"n={n}"] = {
            "num_chunks": n,
            "num_ref_words": ins_n.reference_length,
            "mean_delay_ms": round(sum(delays) / len(delays), 3),
            "default_use_ref_len_true": metrics_default,
            "no_use_ref_len": metrics_chunk_norm,
        }

    # Scenario 3: Identical-audio chunk splitting
    # System A: 5 chunks of 600 ms each at [1800, 2850, 3900, 4950, 6000]
    # System B_same_time: exact same audio split into 10 chunks of 300 ms at the EXACT SAME timestamps
    #   [1800, 1800, 2850, 2850, 3900, 3900, 4950, 4950, 6000, 6000]
    # System B_strictly_slower: exact same audio split into 10 chunks of 300 ms, EVERY pre-end chunk
    #   arriving strictly 200 ms LATER than System A:
    #   [2000, 2000, 3050, 3050, 4100, 4100, 5150, 5150, 6000, 6000]
    delays_a = [1800.0, 2850.0, 3900.0, 4950.0, 6000.0]
    ins_a, _ = build_speech_instance(
        instance_mod,
        segments_mod,
        source_ms=source_ms,
        reference=reference_8w,
        delays=delays_a,
        elapsed=[d + 400.0 for d in delays_a],
        durations=[600.0] * 5,
    )
    delays_b_same = [1800.0, 1800.0, 2850.0, 2850.0, 3900.0, 3900.0, 4950.0, 4950.0, 6000.0, 6000.0]
    ins_b_same, _ = build_speech_instance(
        instance_mod,
        segments_mod,
        source_ms=source_ms,
        reference=reference_8w,
        delays=delays_b_same,
        elapsed=[d + 400.0 for d in delays_b_same],
        durations=[300.0] * 10,
    )
    delays_b_slower = [2000.0, 2000.0, 3050.0, 3050.0, 4100.0, 4100.0, 5150.0, 5150.0, 6000.0, 6000.0]
    ins_b_slower, _ = build_speech_instance(
        instance_mod,
        segments_mod,
        source_ms=source_ms,
        reference=reference_8w,
        delays=delays_b_slower,
        elapsed=[d + 400.0 for d in delays_b_slower],
        durations=[300.0] * 10,
    )

    m_a = score_all_metrics(scorer_mod, ins_a, use_ref_len=True)
    m_b_same = score_all_metrics(scorer_mod, ins_b_same, use_ref_len=True)
    m_b_slower = score_all_metrics(scorer_mod, ins_b_slower, use_ref_len=True)

    return {
        "common_setup": {
            "source_length_ms": source_ms,
            "reference_text": reference_8w,
            "num_ref_words": 8,
            "eval_latency_unit": "word",
        },
        "scenario_1_offline_1_chunk": {
            "delays_ms": [6000.0],
            "elapsed_ms": [6260.0],
            "durations_ms": [3100.0],
            "summarize_logged_elapsed": offline_summary["elapsed"],
            "default_use_ref_len_true": offline_default,
            "no_use_ref_len": offline_chunk_norm,
            "true_offline_AP": 1.0,
            "reported_offline_AP": offline_default["AP"],
            "endoffset_equals_endoffset_ca": (
                offline_default["EndOffset"] == offline_default["EndOffset_CA"]
            ),
            "true_endoffset_ca_ms": offline_true_endoffset_ca,
            "missing_compute_overhead_in_endoffset_ca_ms": (
                offline_true_endoffset_ca - offline_default["EndOffset_CA"]
            ),
        },
        "scenario_2_chunk_count_sweep": {
            "results": n_sweep,
            "al_drop_n5_to_n8_ms": round(
                n_sweep["n=8"]["default_use_ref_len_true"]["AL"]
                - n_sweep["n=5"]["default_use_ref_len_true"]["AL"],
                6,
            ),
            "al_drop_n5_to_n16_ms": round(
                n_sweep["n=16"]["default_use_ref_len_true"]["AL"]
                - n_sweep["n=5"]["default_use_ref_len_true"]["AL"],
                6,
            ),
            "n16_al_is_negative": n_sweep["n=16"]["default_use_ref_len_true"]["AL"] < 0,
            "n16_ap_exceeds_one": n_sweep["n=16"]["default_use_ref_len_true"]["AP"] > 1.0,
            "all_endoffset_ca_equal_endoffset": all(
                v["default_use_ref_len_true"]["EndOffset"]
                == v["default_use_ref_len_true"]["EndOffset_CA"]
                for v in n_sweep.values()
            ),
        },
        "scenario_3_identical_audio_splitting": {
            "system_A_5_chunks_600ms": m_a,
            "system_B_same_timestamps_10_chunks_300ms": m_b_same,
            "system_B_strictly_slower_200ms_10_chunks_300ms": m_b_slower,
            "identical_audio_same_time_delta_AL_ms": round(m_b_same["AL"] - m_a["AL"], 6),
            "identical_audio_same_time_delta_LAAL_ms": round(m_b_same["LAAL"] - m_a["LAAL"], 6),
            "identical_audio_same_time_delta_ATD_ms": round(m_b_same["ATD"] - m_a["ATD"], 6),
            "strictly_slower_200ms_delta_AL_ms": round(m_b_slower["AL"] - m_a["AL"], 6),
            "strictly_slower_200ms_delta_LAAL_ms": round(m_b_slower["LAAL"] - m_a["LAAL"], 6),
            "strictly_slower_200ms_delta_ATD_ms": round(m_b_slower["ATD"] - m_a["ATD"], 6),
        },
    }


def audit_paper_tables(tex_path: Path) -> dict[str, Any]:
    tex = tex_path.read_text(encoding="utf-8")

    # Check if whole_word or 640ms granularity switch is disclosed anywhere in paper
    discloses_whole_word = bool(re.search(r"whole[_\s-]word", tex, re.IGNORECASE))

    table_specs = [
        ("Table 9 (CVSS-C Fr->En)", r"\textbf{CVSS-C Fr$\rightarrow$En}", r"\label{tab:numerical_fren}"),
        ("Table 10 (CVSS-C Es->En)", r"\textbf{CVSS-C Es$\rightarrow$En}", r"\label{tab:numerical_esen}"),
        ("Table 11 (CVSS-C De->En)", r"\textbf{CVSS-C De$\rightarrow$En}", r"\label{tab:numerical_deen}"),
    ]

    tables_out: dict[str, Any] = {}
    total_rows = 0
    endoffset_eq_rows = 0

    for label, start_tok, end_tok in table_specs:
        block = tex[tex.index(start_tok) : tex.index(end_tok)]
        rows = re.findall(r"^(\d+)\$\\;ms\$\s*&(.+?)\\\\", block, re.M)
        if len(rows) != 48:
            raise ValueError(f"Expected 48 sub-rows in {label}, found {len(rows)}")
        lat_rows, ca_rows, sd_rows = rows[0:12], rows[12:24], rows[24:36]

        parsed_rows = []
        ap_series = []
        for i in range(12):
            cs = int(lat_rows[i][0])
            l_cols = [c.strip() for c in lat_rows[i][1].split("&")]
            c_cols = [c.strip() for c in ca_rows[i][1].split("&")]
            s_cols = [c.strip() for c in sd_rows[i][1].split("&")]
            eo_str = l_cols[5]
            eo_ca_str = c_cols[5]
            eq = eo_str == eo_ca_str
            total_rows += 1
            if eq:
                endoffset_eq_rows += 1
            ap_val = float(l_cols[2])
            ap_series.append(ap_val)
            parsed_rows.append(
                {
                    "chunk_ms": cs,
                    "ASR_BLEU": float(l_cols[0]),
                    "AL": float(l_cols[1]),
                    "AP": ap_val,
                    "DAL": float(l_cols[3]),
                    "StartOffset": float(l_cols[4]),
                    "EndOffset": float(eo_str),
                    "LAAL": float(l_cols[6]),
                    "ATD": float(l_cols[7]),
                    "AL_CA": float(c_cols[1]),
                    "AP_CA": float(c_cols[2]),
                    "StartOffset_CA": float(c_cols[4]),
                    "EndOffset_CA": float(eo_ca_str),
                    "EndOffset_CA_equals_EndOffset": eq,
                    "NumChunks": float(s_cols[1]),
                }
            )

        r320, r640, r960, r10000 = parsed_rows[0], parsed_rows[1], parsed_rows[2], parsed_rows[-1]
        tables_out[label] = {
            "rows_count": len(parsed_rows),
            "endoffset_ca_equals_endoffset_count": sum(
                1 for r in parsed_rows if r["EndOffset_CA_equals_EndOffset"]
            ),
            "ap_non_increasing_320_to_10000": all(
                ap_series[i] >= ap_series[i + 1] for i in range(len(ap_series) - 1)
            ),
            "row_320ms": r320,
            "row_640ms": r640,
            "row_960ms": r960,
            "row_10000ms_offline": r10000,
            "jump_320_to_640": {
                "delta_AL_ms": round(r640["AL"] - r320["AL"], 2),
                "delta_LAAL_ms": round(r640["LAAL"] - r320["LAAL"], 2),
                "delta_DAL_ms": round(r640["DAL"] - r320["DAL"], 2),
                "delta_StartOffset_ms": round(r640["StartOffset"] - r320["StartOffset"], 2),
                "delta_ATD_ms": round(r640["ATD"] - r320["ATD"], 2),
                "delta_NumChunks": round(r640["NumChunks"] - r320["NumChunks"], 2),
                "LAAL_minus_AL_at_320ms": round(r320["LAAL"] - r320["AL"], 2),
                "LAAL_minus_AL_at_640ms": round(r640["LAAL"] - r640["AL"], 2),
            },
            "jump_640_to_960": {
                "delta_AL_ms": round(r960["AL"] - r640["AL"], 2),
                "delta_DAL_ms": round(r960["DAL"] - r640["DAL"], 2),
                "delta_StartOffset_ms": round(r960["StartOffset"] - r640["StartOffset"], 2),
                "delta_NumChunks": round(r960["NumChunks"] - r640["NumChunks"], 2),
            },
        }

    return {
        "discloses_whole_word_switch_in_tex": discloses_whole_word,
        "total_rows_audited": total_rows,
        "total_endoffset_ca_equals_endoffset": endoffset_eq_rows,
        "tables": tables_out,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Verify StreamSpeech Simul-S2ST latency scoring bugs."
    )
    parser.add_argument(
        "--repo",
        type=Path,
        required=True,
        help="Path to cloned ictnlp/StreamSpeech repository.",
    )
    parser.add_argument(
        "--tex",
        type=Path,
        default=None,
        help="Optional path to acl_latex.tex from arXiv:2406.03049v1 source.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional path to write sanitized JSON report.",
    )
    args = parser.parse_args()

    repo_dir = args.repo.resolve()
    commit = get_git_commit(repo_dir)

    segments_mod, instance_mod, scorer_mod = load_verbatim_simuleval(repo_dir)
    static_report = audit_static_code(repo_dir)
    dynamic_report = run_dynamic_scenarios(segments_mod, instance_mod, scorer_mod)

    report: dict[str, Any] = {
        "target_repo": "https://github.com/ictnlp/StreamSpeech",
        "expected_commit": EXPECTED_COMMIT,
        "verified_commit": commit,
        "commit_matches_expected": commit == EXPECTED_COMMIT,
        "static_code_audit": static_report,
        "dynamic_verbatim_simuleval_verification": dynamic_report,
    }

    if args.tex is not None:
        report["paper_tables_9_to_11_audit"] = audit_paper_tables(args.tex.resolve())

    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"Wrote verification report to {args.out}")
    else:
        print(text)


if __name__ == "__main__":
    main()
