#!/usr/bin/env python3
"""
MIT License

Copyright (c) 2026 Paper Broadside Contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

Independent verification script for WavTokenizer (ICLR 2025, arXiv:2408.16532v3)
baseline bitrate and token-rate reporting across Tables 1-4 & 12 (and Figure 1).

Parses official configuration files from:
  1. descriptinc/descript-audio-codec (DAC)
  2. ZhangXInFD/SpeechTokenizer (plus optional HuggingFace config.json files)
  3. Optional: yangdongchao/AcademiCodec (HiFi-Codec)
  4. Optional: jishengpeng/WavTokenizer (WavTokenizer own configs)
  5. Optional: WavTokenizer arXiv:2408.16532v3 LaTeX source (iclr2025_conference.tex)

Runs with Python 3 standard library only (no GPU, PyTorch, or PyYAML required).
"""

from __future__ import annotations

import argparse
import ast
import json
import math
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def git_head_info(repo_dir: Path) -> Dict[str, Optional[str]]:
    """Return pinned commit SHA and commit date if repo_dir is a git repository."""
    try:
        sha = subprocess.check_output(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        date = subprocess.check_output(
            ["git", "-C", str(repo_dir), "log", "-1", "--format=%ci"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return {"commit": sha, "commit_date": date}
    except Exception:
        return {"commit": None, "commit_date": None}


def parse_flat_yaml_keys(path: Path) -> Dict[str, Tuple[Any, int]]:
    """
    Minimal stdlib parser for top-level scalar/list keys in DAC YAML configs.
    Returns mapping: key -> (parsed_value, 1-based line_number).
    """
    result: Dict[str, Tuple[Any, int]] = {}
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if raw[0].isspace():
            continue
        if ":" not in stripped:
            continue
        key, val_part = stripped.split(":", 1)
        key = key.strip()
        # Strip inline comment
        val_part = val_part.split("#", 1)[0].strip()
        if not val_part:
            continue
        try:
            parsed = ast.literal_eval(val_part)
        except Exception:
            if val_part.lower() == "true":
                parsed = True
            elif val_part.lower() == "false":
                parsed = False
            elif val_part.lower() in ("null", "none"):
                parsed = None
            else:
                parsed = val_part
        result[key] = (parsed, lineno)
    return result


def parse_wavtokenizer_yaml(path: Path) -> Dict[str, Any]:
    """Extract sample_rate, num_quantizers, dowmsamples, and vq_bins from WavTokenizer YAML."""
    keys = ["sample_rate", "num_quantizers", "dowmsamples", "vq_bins"]
    found: Dict[str, Tuple[Any, int]] = {}
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        k, v = stripped.split(":", 1)
        k = k.strip()
        if k in keys and k not in found:
            v = v.split("#", 1)[0].strip()
            try:
                found[k] = (ast.literal_eval(v), lineno)
            except Exception:
                found[k] = (v, lineno)
    sr, sr_ln = found["sample_rate"]
    nq, nq_ln = found["num_quantizers"]
    ds, ds_ln = found["dowmsamples"]
    cb, cb_ln = found["vq_bins"]
    hop = math.prod(ds)
    fps = sr / hop
    bits = math.log2(cb)
    tokens_per_sec = fps * nq
    bitrate_kbps = tokens_per_sec * bits / 1000.0
    return {
        "config_relpath": f"configs/{path.name}",
        "sample_rate_hz": sr,
        "downsamples": ds,
        "hop_length": hop,
        "frame_rate_hz": round(fps, 6),
        "n_quantizers": nq,
        "codebook_size": cb,
        "bits_per_token": round(bits, 6),
        "tokens_per_sec": round(tokens_per_sec, 6),
        "bitrate_kbps": round(bitrate_kbps, 6),
        "source_lines": {
            "sample_rate": sr_ln,
            "num_quantizers": nq_ln,
            "dowmsamples": ds_ln,
            "vq_bins": cb_ln,
        },
    }


def analyze_dac_repo(dac_repo: Path) -> Dict[str, Any]:
    """Parse all official DAC final YAML configs and verify hop_length computation."""
    configs_info: Dict[str, Any] = {}
    for cfg_name in ["44khz.yml", "44khz-16kbps.yml", "24khz.yml", "16khz.yml"]:
        cfg_path = dac_repo / "conf" / "final" / cfg_name
        if not cfg_path.exists():
            continue
        parsed = parse_flat_yaml_keys(cfg_path)
        sr, sr_ln = parsed["DAC.sample_rate"]
        rates, rates_ln = parsed["DAC.encoder_rates"]
        n_cb, n_cb_ln = parsed["DAC.n_codebooks"]
        cb_size, cb_ln = parsed["DAC.codebook_size"]
        hop = math.prod(rates)
        fps = sr / hop
        bits = math.log2(cb_size)
        nq_table: Dict[str, Any] = {}
        for nq in [1, 4, 9, n_cb]:
            if nq <= n_cb and str(nq) not in nq_table:
                tok_s = fps * nq
                kbps = tok_s * bits / 1000.0
                nq_table[str(nq)] = {
                    "n_quantizers": nq,
                    "tokens_per_sec": round(tok_s, 6),
                    "bitrate_kbps": round(kbps, 6),
                }
        configs_info[cfg_name] = {
            "config_relpath": f"conf/final/{cfg_name}",
            "sample_rate_hz": sr,
            "encoder_rates": rates,
            "hop_length": hop,
            "frame_rate_hz": round(fps, 6),
            "max_n_codebooks": n_cb,
            "codebook_size": cb_size,
            "bits_per_token": round(bits, 6),
            "source_lines": {
                "DAC.sample_rate": sr_ln,
                "DAC.encoder_rates": rates_ln,
                "DAC.n_codebooks": n_cb_ln,
                "DAC.codebook_size": cb_ln,
            },
            "operating_points": nq_table,
        }

    # Verify hop_length line in dac/model/dac.py
    dac_py = dac_repo / "dac" / "model" / "dac.py"
    hop_line = None
    if dac_py.exists():
        for idx, line in enumerate(dac_py.read_text(encoding="utf-8").splitlines(), 1):
            if "self.hop_length = np.prod(encoder_rates)" in line:
                hop_line = idx
                break

    # Verify default model_type in dac/utils/__init__.py (download and load_model)
    utils_py = dac_repo / "dac" / "utils" / "__init__.py"
    default_download_line = None
    default_load_model_line = None
    if utils_py.exists():
        in_fn = None
        for idx, line in enumerate(utils_py.read_text(encoding="utf-8").splitlines(), 1):
            if line.startswith("def download"):
                in_fn = "download"
            elif line.startswith("def load_model"):
                in_fn = "load_model"
            if 'model_type: str = "44khz"' in line:
                if in_fn == "download":
                    default_download_line = idx
                elif in_fn == "load_model":
                    default_load_model_line = idx

    any_100hz = any(
        abs(c["frame_rate_hz"] - 100.0) < 1e-3 for c in configs_info.values()
    )
    return {
        "repository": "descriptinc/descript-audio-codec",
        "git": git_head_info(dac_repo),
        "hop_length_definition_line": hop_line,
        "default_download_44khz_line": default_download_line,
        "default_load_model_44khz_line": default_load_model_line,
        "any_official_config_at_100hz": any_100hz,
        "configs": configs_info,
    }


def parse_speechtokenizer_config(cfg_path: Path, label: str) -> Dict[str, Any]:
    """Parse a SpeechTokenizer JSON config and compute exact frame/token/bit rates."""
    raw_lines = cfg_path.read_text(encoding="utf-8").splitlines()
    data = json.loads("\n".join(raw_lines))

    def find_line(key: str) -> Optional[int]:
        pat = re.compile(rf'"{re.escape(key)}"\s*:')
        for i, line in enumerate(raw_lines, 1):
            if pat.search(line):
                return i
        return None

    sr = data.get("sample_rate") or data.get("sampling_rate")
    strides = data["strides"]
    n_q = data["n_q"]
    cb_size = data["codebook_size"]
    hop = math.prod(strides)
    fps = sr / hop
    bits = math.log2(cb_size)

    operating_points: Dict[str, Any] = {}
    for nq in [1, 4, 8]:
        if nq <= n_q:
            tok_s = fps * nq
            kbps = tok_s * bits / 1000.0
            operating_points[str(nq)] = {
                "n_quantizers": nq,
                "tokens_per_sec": round(tok_s, 6),
                "bitrate_kbps": round(kbps, 6),
            }

    return {
        "source": label,
        "sample_rate_hz": sr,
        "strides": strides,
        "hop_length": hop,
        "frame_rate_hz": round(fps, 6),
        "max_n_q": n_q,
        "codebook_size": cb_size,
        "bits_per_token": round(bits, 6),
        "activation": data.get("activation"),
        "source_lines": {
            "strides": find_line("strides"),
            "sample_rate": find_line("sample_rate"),
            "codebook_size": find_line("codebook_size"),
            "n_q": find_line("n_q"),
        },
        "operating_points": operating_points,
    }


def analyze_speechtokenizer(
    spt_repo: Path, hf_configs: List[Tuple[str, Path]]
) -> Dict[str, Any]:
    """Verify SpeechTokenizer GitHub repo config, model.py, and optional HF configs."""
    base_cfg = spt_repo / "config" / "spt_base_cfg.json"
    configs = [
        parse_speechtokenizer_config(
            base_cfg, "ZhangXInFD/SpeechTokenizer:config/spt_base_cfg.json"
        )
    ]
    for label, path in hf_configs:
        if path.exists():
            configs.append(parse_speechtokenizer_config(path, label))

    model_py = spt_repo / "speechtokenizer" / "model.py"
    downsample_line = None
    if model_py.exists():
        for idx, line in enumerate(model_py.read_text(encoding="utf-8").splitlines(), 1):
            if "self.downsample_rate = np.prod(config.get('strides'))" in line:
                downsample_line = idx
                break

    all_50hz = all(abs(c["frame_rate_hz"] - 50.0) < 1e-6 for c in configs)
    return {
        "repository": "ZhangXInFD/SpeechTokenizer",
        "git": git_head_info(spt_repo),
        "downsample_rate_definition_line": downsample_line,
        "all_verified_configs_at_50hz": all_50hz,
        "configs": configs,
    }


def analyze_hificodec(academicodec_repo: Path) -> Dict[str, Any]:
    """Verify HiFi-Codec 24k-320d (3.0 kbps) and 24k-240d (4.0 kbps) official configs."""
    results: Dict[str, Any] = {}
    targets = [
        ("24k_320d", "egs/HiFi-Codec-24k-320d/config_24k_320d.json"),
        ("24k_240d", "egs/HiFi-Codec-24k-240d/config_24k_240d.json"),
        ("16k_320d", "egs/HiFi-Codec-16k-320d/config_16k_320d.json"),
    ]
    # Check residul_layer in academicodec/models/hificodec/models.py
    models_py = (
        academicodec_repo / "academicodec" / "models" / "hificodec" / "models.py"
    )
    residual_layers = 2
    residual_line = None
    if models_py.exists():
        for idx, line in enumerate(
            models_py.read_text(encoding="utf-8").splitlines(), 1
        ):
            m = re.search(r"self\.residul_layer\s*=\s*(\d+)", line)
            if m:
                residual_layers = int(m.group(1))
                residual_line = idx
                break

    for key, rel in targets:
        p = academicodec_repo / rel
        if not p.exists():
            continue
        raw_lines = p.read_text(encoding="utf-8").splitlines()
        data = json.loads("\n".join(raw_lines))
        sr = data["sampling_rate"]
        rates = data["upsample_rates"]
        hop = math.prod(rates)
        fps = sr / hop
        n_groups = data["n_code_groups"]
        n_q = n_groups * residual_layers
        cb = data["n_codes"]
        bits = math.log2(cb)
        tok_s = fps * n_q
        kbps = tok_s * bits / 1000.0
        results[key] = {
            "config_relpath": rel,
            "sample_rate_hz": sr,
            "upsample_rates": rates,
            "hop_length": hop,
            "frame_rate_hz": round(fps, 6),
            "n_code_groups": n_groups,
            "residual_layers": residual_layers,
            "n_quantizers": n_q,
            "codebook_size": cb,
            "bits_per_token": round(bits, 6),
            "tokens_per_sec": round(tok_s, 6),
            "bitrate_kbps": round(kbps, 6),
        }

    return {
        "repository": "yangdongchao/AcademiCodec",
        "git": git_head_info(academicodec_repo),
        "residual_layer_definition_line": residual_line,
        "configs": results,
    }


def _strip_tex_cell(cell: str) -> str:
    """Clean LaTeX formatting macros from a table cell."""
    s = re.sub(r"\\cellcolor\[[^\]]*\]\{[^}]*\}", "", cell)
    s = re.sub(r"\\rowcolor\[[^\]]*\]\{[^}]*\}", "", s)
    s = re.sub(r"\\textbf\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\textit\{([^}]*)\}", r"\1", s)
    s = s.replace("\\\\", "").strip()
    return s


def _parse_float_prefix(text: str) -> Optional[float]:
    m = re.search(r"[-+]?\d+(?:\.\d+)?", text)
    return float(m.group(0)) if m else None


def parse_wavtokenizer_tex(tex_path: Path) -> Dict[str, Any]:
    """
    Parse active (uncommented) tables and relevant prose in WavTokenizer's
    iclr2025_conference.tex (arXiv:2408.16532v3).
    """
    lines = tex_path.read_text(encoding="utf-8").splitlines()

    # Map rendered table number (counting ONLY active \caption{ inside table/table* environments)
    # and extract active rows for DAC, SpeechTokenizer, HiFi-Codec, WavTokenizer, Encodec, Vocos.
    active_tables: List[Dict[str, Any]] = []
    in_table = False
    cap_count = 0
    cur_table: Dict[str, Any] = {}
    current_dataset: Optional[str] = None
    row_buf: List[Tuple[int, str]] = []

    def flush_row(tbl: Dict[str, Any], buf: List[Tuple[int, str]], dataset: Optional[str]) -> None:
        if not buf:
            return
        start_ln = buf[0][0]
        joined = " ".join(part for _, part in buf)
        if "&" not in joined:
            return
        cells = [_strip_tex_cell(c) for c in joined.split("&")]
        model_idx = None
        for idx_c in (0, 1):
            if idx_c < len(cells) and cells[idx_c] in (
                "DAC",
                "SpeechTokenizer",
                "HiFi-Codec",
                "Encodec",
                "Vocos",
                "WavTokenizer",
            ):
                model_idx = idx_c
                break
        if model_idx is None:
            return
        model = cells[model_idx]
        rest = cells[model_idx + 1 :]
        tbl["rows"].append(
            {
                "line": start_ln,
                "dataset": dataset,
                "model": model,
                "raw_cells": rest,
            }
        )

    for lineno, raw in enumerate(lines, 1):
        stripped = raw.strip()
        if stripped.startswith("%"):
            continue
        code = re.sub(r"(?<!\\)%.*$", "", raw)

        if re.search(r"\\begin\{table\*?\}", code):
            in_table = True
            current_dataset = None
            row_buf = []
            cur_table = {
                "start_line": lineno,
                "end_line": None,
                "label": None,
                "rendered_table_numbers": [],
                "rows": [],
            }
            continue

        if in_table:
            if "\\caption{" in code:
                cap_count += 1
                cur_table["rendered_table_numbers"].append(cap_count)
            lbl = re.search(r"\\label\{([^}]+)\}", code)
            if lbl and cur_table["label"] is None:
                cur_table["label"] = lbl.group(1)

            if "LibriTTS" in code and "test-clean" in code and "multirow" in code:
                current_dataset = "LibriTTS test-clean"
            elif "LibriTTS" in code and "test-other" in code and "multirow" in code:
                current_dataset = "LibriTTS test-other"
            elif "LJSpeech" in code and "multirow" in code:
                current_dataset = "LJSpeech"

            if re.search(r"\\end\{table\*?\}", code):
                flush_row(cur_table, row_buf, current_dataset)
                row_buf = []
                cur_table["end_line"] = lineno
                if len(cur_table["rendered_table_numbers"]) == 1:
                    cur_table["rendered_table_number"] = cur_table["rendered_table_numbers"][0]
                active_tables.append(cur_table)
                in_table = False
                continue

            # Buffer table rows until '\\'
            if any(
                k in code
                for k in (
                    "\\toprule",
                    "\\midrule",
                    "\\bottomrule",
                    "\\begin{tabular",
                    "\\end{tabular",
                    "\\caption",
                    "\\label",
                    "\\centering",
                    "\\begin{adjustbox",
                    "\\end{adjustbox",
                )
            ):
                continue
            if code.strip():
                row_buf.append((lineno, code.strip()))
                if "\\\\" in code:
                    flush_row(cur_table, row_buf, current_dataset)
                    row_buf = []

    # Parse structured numeric columns using exact rendered table numbers
    for tbl in active_tables:
        tnum = tbl.get("rendered_table_number")
        for row in tbl["rows"]:
            rest = row["raw_cells"]
            if tnum in (1, 2):
                if len(rest) >= 3:
                    row["reported_bandwidth_raw"] = rest[0]
                    row["reported_bandwidth_kbps"] = _parse_float_prefix(rest[0])
                    row["reported_nq"] = int(_parse_float_prefix(rest[1]))
                    row["reported_tokens_per_sec"] = int(_parse_float_prefix(rest[2]))
                    if tnum == 1 and len(rest) >= 7:
                        row["utmos"] = _parse_float_prefix(rest[3])
                        row["pesq"] = _parse_float_prefix(rest[4])
                        row["stoi"] = _parse_float_prefix(rest[5])
                        row["vuv_f1"] = _parse_float_prefix(rest[6])
            elif tnum == 3:
                if len(rest) >= 2:
                    row["reported_nq"] = int(_parse_float_prefix(rest[0]))
                    row["reported_tokens_per_sec"] = int(_parse_float_prefix(rest[1]))
            elif tnum in (4, 12):
                if len(rest) >= 2 and ("kbps" in rest[0].lower() or "kpbs" in rest[0].lower()):
                    row["reported_bandwidth_raw"] = rest[0]
                    row["reported_bandwidth_kbps"] = _parse_float_prefix(rest[0])
                    row["reported_nq"] = int(_parse_float_prefix(rest[1]))

    # Scan prose mentions & commented-out 9-layer 44.1kHz DAC confirmation
    prose_mentions: List[Dict[str, Any]] = []
    commented_confirmations: List[Dict[str, Any]] = []
    for lineno, raw in enumerate(lines, 1):
        stripped = raw.strip()
        if stripped.startswith("%"):
            if "44.1kHz DAC" in raw or ("DAC" in raw and "&  8   &" in raw):
                commented_confirmations.append({"line": lineno, "text": stripped})
            elif "HiFi-Codec" in raw and "3.0kbps" in raw and "300" in raw and lineno < 400:
                commented_confirmations.append({"line": lineno, "text": stripped})
            continue
        if any(
            phrase in raw
            for phrase in [
                "900 tokens",
                "DAC model at 9 kbps",
                "DAC with 100 tokens",
                "DAC (9.0kbps)",
                "0.48 kpbs",
            ]
        ):
            prose_mentions.append({"line": lineno, "snippet": stripped[:240]})

    # Keep only tables relevant to baseline bitrate/token-rate reporting (Tables 1, 2, 3, 4, 12)
    target_tables = [
        {
            "rendered_table_number": t.get("rendered_table_number"),
            "label": t["label"],
            "start_line": t["start_line"],
            "end_line": t["end_line"],
            "rows": [
                {k: v for k, v in r.items() if k != "raw_cells"}
                for r in t["rows"]
                if r["model"] in ("DAC", "SpeechTokenizer", "HiFi-Codec", "WavTokenizer", "Encodec", "Vocos")
            ],
        }
        for t in active_tables
        if t.get("rendered_table_number") in (1, 2, 3, 4, 12)
    ]

    return {
        "total_lines": len(lines),
        "total_rendered_tables": cap_count,
        "target_tables": target_tables,
        "prose_mentions": prose_mentions,
        "commented_source_confirmations": commented_confirmations,
    }


def compute_discrepancies(
    dac_info: Dict[str, Any],
    spt_info: Dict[str, Any],
    hifi_info: Optional[Dict[str, Any]],
    wavtok_info: Optional[Dict[str, Any]],
    tex_info: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Compute exact quantitative discrepancies and single-quantizer bitrate reversal."""
    dac44 = dac_info["configs"]["44khz.yml"]
    spt = spt_info["configs"][0]

    dac_comparisons = []
    for nq, rep_tok, rep_kbps in [(1, 100, 1.0), (4, 400, 4.0), (9, 900, 9.0)]:
        op = dac44["operating_points"][str(nq)]
        true_tok = op["tokens_per_sec"]
        true_kbps = op["bitrate_kbps"]
        dac_comparisons.append(
            {
                "model": "DAC (44.1 kHz, 9-codebook default)",
                "n_quantizers": nq,
                "reported_frame_rate_hz": 100.0,
                "true_frame_rate_hz": dac44["frame_rate_hz"],
                "reported_tokens_per_sec": rep_tok,
                "true_tokens_per_sec": true_tok,
                "tokens_inflation_abs": round(rep_tok - true_tok, 6),
                "tokens_inflation_pct": round((rep_tok - true_tok) / true_tok * 100.0, 4),
                "reported_bitrate_kbps": rep_kbps,
                "true_bitrate_kbps": true_kbps,
                "bitrate_inflation_abs_kbps": round(rep_kbps - true_kbps, 6),
                "bitrate_inflation_pct": round((rep_kbps - true_kbps) / true_kbps * 100.0, 4),
            }
        )

    spt_comparisons = []
    for nq, rep_tok, rep_kbps in [(4, 300, 3.0), (8, 600, 6.0)]:
        op = spt["operating_points"][str(nq)]
        true_tok = op["tokens_per_sec"]
        true_kbps = op["bitrate_kbps"]
        spt_comparisons.append(
            {
                "model": "SpeechTokenizer (16 kHz)",
                "n_quantizers": nq,
                "reported_frame_rate_hz": 75.0,
                "true_frame_rate_hz": spt["frame_rate_hz"],
                "reported_tokens_per_sec": rep_tok,
                "true_tokens_per_sec": true_tok,
                "tokens_inflation_abs": round(rep_tok - true_tok, 6),
                "tokens_inflation_pct": round((rep_tok - true_tok) / true_tok * 100.0, 4),
                "reported_bitrate_kbps": rep_kbps,
                "true_bitrate_kbps": true_kbps,
                "bitrate_inflation_abs_kbps": round(rep_kbps - true_kbps, 6),
                "bitrate_inflation_pct": round((rep_kbps - true_kbps) / true_kbps * 100.0, 4),
            }
        )

    # Single-quantizer bitrate reversal analysis (DAC Nq=1 vs WavTokenizer-75)
    wt75_kbps = 75 * 12 / 1000.0
    wt40_kbps = 40 * 12 / 1000.0
    if wavtok_info and "frame75" in wavtok_info:
        wt75_kbps = wavtok_info["frame75"]["bitrate_kbps"]
    if wavtok_info and "frame40" in wavtok_info:
        wt40_kbps = wavtok_info["frame40"]["bitrate_kbps"]

    dac_nq1_true_kbps = dac44["operating_points"]["1"]["bitrate_kbps"]
    dac_nq1_true_tok = dac44["operating_points"]["1"]["tokens_per_sec"]
    single_quantizer_reversal = {
        "wavtokenizer_75_tokens_per_sec": 75.0,
        "wavtokenizer_75_bits_per_token": 12.0,
        "wavtokenizer_75_bitrate_kbps": round(wt75_kbps, 6),
        "wavtokenizer_40_tokens_per_sec": 40.0,
        "wavtokenizer_40_bits_per_token": 12.0,
        "wavtokenizer_40_bitrate_kbps": round(wt40_kbps, 6),
        "dac_nq1_reported_bitrate_kbps": 1.0,
        "dac_nq1_true_bitrate_kbps": dac_nq1_true_kbps,
        "dac_nq1_reported_tokens_per_sec": 100.0,
        "dac_nq1_true_tokens_per_sec": dac_nq1_true_tok,
        "reported_ordering_dac_higher_than_wt75": 1.0 > wt75_kbps,
        "true_ordering_dac_lower_than_wt75": dac_nq1_true_kbps < wt75_kbps,
        "bitrate_ordering_reversed": (1.0 > wt75_kbps) and (dac_nq1_true_kbps < wt75_kbps),
        "dac_nq1_vs_wt75_true_bitrate_diff_kbps": round(dac_nq1_true_kbps - wt75_kbps, 6),
        "dac_nq1_vs_wt75_true_bitrate_diff_pct": round(
            (dac_nq1_true_kbps - wt75_kbps) / wt75_kbps * 100.0, 4
        ),
        "wt75_vs_dac_nq1_token_reduction_reported_pct": round((100.0 - 75.0) / 100.0 * 100.0, 4),
        "wt75_vs_dac_nq1_token_reduction_true_pct": round(
            (dac_nq1_true_tok - 75.0) / dac_nq1_true_tok * 100.0, 4
        ),
    }

    # Check HiFi-Codec internal consistency in Table 1 if TeX was provided
    hifi_table1_checks = []
    if tex_info:
        for tbl in tex_info["target_tables"]:
            if tbl["rendered_table_number"] != 1:
                continue
            for row in tbl["rows"]:
                if row["model"] == "HiFi-Codec":
                    rep_bw = row.get("reported_bandwidth_kbps")
                    rep_tok = row.get("reported_tokens_per_sec")
                    expected_bw = round(rep_tok * 10.0 / 1000.0, 6) if rep_tok else None
                    hifi_table1_checks.append(
                        {
                            "line": row["line"],
                            "dataset": row["dataset"],
                            "reported_bandwidth_kbps": rep_bw,
                            "reported_tokens_per_sec": rep_tok,
                            "expected_bandwidth_from_tokens_kbps": expected_bw,
                            "consistent_with_10bit_codebook": (
                                rep_bw is not None
                                and expected_bw is not None
                                and abs(rep_bw - expected_bw) < 1e-6
                            ),
                            "utmos": row.get("utmos"),
                            "pesq": row.get("pesq"),
                            "stoi": row.get("stoi"),
                            "vuv_f1": row.get("vuv_f1"),
                        }
                    )

    # Count affected entries across Tables 1-4 & 12
    affected_table_rows = []
    if tex_info:
        for tbl in tex_info["target_tables"]:
            tnum = tbl["rendered_table_number"]
            for row in tbl["rows"]:
                m = row["model"]
                nq = row.get("reported_nq")
                if m == "DAC" and nq in (1, 4, 9):
                    op = dac44["operating_points"][str(nq)]
                    affected_table_rows.append(
                        {
                            "table": tnum,
                            "line": row["line"],
                            "dataset": row.get("dataset"),
                            "model": "DAC",
                            "nq": nq,
                            "reported_bandwidth_kbps": row.get("reported_bandwidth_kbps"),
                            "true_bandwidth_kbps": op["bitrate_kbps"],
                            "reported_tokens_per_sec": row.get("reported_tokens_per_sec"),
                            "true_tokens_per_sec": op["tokens_per_sec"],
                        }
                    )
                elif m == "SpeechTokenizer" and nq in (4, 8):
                    op = spt["operating_points"][str(nq)]
                    affected_table_rows.append(
                        {
                            "table": tnum,
                            "line": row["line"],
                            "dataset": row.get("dataset"),
                            "model": "SpeechTokenizer",
                            "nq": nq,
                            "reported_bandwidth_kbps": row.get("reported_bandwidth_kbps"),
                            "true_bandwidth_kbps": op["bitrate_kbps"],
                            "reported_tokens_per_sec": row.get("reported_tokens_per_sec"),
                            "true_tokens_per_sec": op["tokens_per_sec"],
                        }
                    )
                elif m == "HiFi-Codec":
                    rep_bw = row.get("reported_bandwidth_kbps")
                    rep_tok = row.get("reported_tokens_per_sec")
                    if rep_bw is not None and rep_tok is not None:
                        exp_bw = rep_tok * 10.0 / 1000.0
                        if abs(rep_bw - exp_bw) > 1e-6:
                            affected_table_rows.append(
                                {
                                    "table": tnum,
                                    "line": row["line"],
                                    "dataset": row.get("dataset"),
                                    "model": "HiFi-Codec",
                                    "nq": nq,
                                    "reported_bandwidth_kbps": rep_bw,
                                    "true_bandwidth_kbps": round(exp_bw, 6),
                                    "reported_tokens_per_sec": rep_tok,
                                    "note": "Bandwidth and token/s labels swapped relative to 10-bit codebook (300 tok/s=3.0 kbps, 400 tok/s=4.0 kbps)",
                                }
                            )

    return {
        "dac_44khz_discrepancies": dac_comparisons,
        "speechtokenizer_discrepancies": spt_comparisons,
        "single_quantizer_bitrate_reversal": single_quantizer_reversal,
        "hificodec_table1_consistency": hifi_table1_checks,
        "affected_table_rows_count": len(affected_table_rows),
        "affected_table_rows": affected_table_rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify baseline bitrate and token-rate reporting in WavTokenizer (arXiv:2408.16532v3)."
    )
    parser.add_argument("--dac-repo", type=Path, required=True, help="Path to cloned descriptinc/descript-audio-codec")
    parser.add_argument("--spt-repo", type=Path, required=True, help="Path to cloned ZhangXInFD/SpeechTokenizer")
    parser.add_argument(
        "--hf-spt-config",
        type=Path,
        default=None,
        help="Optional path to downloaded HF fnlp/SpeechTokenizer speechtokenizer_hubert_avg/config.json",
    )
    parser.add_argument(
        "--hf-spt-snake-config",
        type=Path,
        default=None,
        help="Optional path to downloaded HF fnlp/AnyGPT-speech-modules speechtokenizer/config.json",
    )
    parser.add_argument(
        "--academicodec-repo",
        type=Path,
        default=None,
        help="Optional path to cloned yangdongchao/AcademiCodec for HiFi-Codec verification",
    )
    parser.add_argument(
        "--wavtokenizer-repo",
        type=Path,
        default=None,
        help="Optional path to cloned jishengpeng/WavTokenizer",
    )
    parser.add_argument(
        "--wavtokenizer-tex",
        type=Path,
        default=None,
        help="Optional path to arXiv:2408.16532v3 iclr2025_conference.tex",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional path to write sanitized JSON report",
    )
    args = parser.parse_args()

    dac_info = analyze_dac_repo(args.dac_repo)

    hf_cfgs: List[Tuple[str, Path]] = []
    if args.hf_spt_config:
        hf_cfgs.append(
            ("HF:fnlp/SpeechTokenizer/speechtokenizer_hubert_avg/config.json", args.hf_spt_config)
        )
    if args.hf_spt_snake_config:
        hf_cfgs.append(
            ("HF:fnlp/AnyGPT-speech-modules/speechtokenizer/config.json", args.hf_spt_snake_config)
        )
    spt_info = analyze_speechtokenizer(args.spt_repo, hf_cfgs)

    hifi_info = analyze_hificodec(args.academicodec_repo) if args.academicodec_repo else None

    wavtok_info = None
    if args.wavtokenizer_repo:
        wt_cfgs: Dict[str, Any] = {}
        f40 = (
            args.wavtokenizer_repo
            / "configs"
            / "wavtokenizer_smalldata_frame40_3s_nq1_code4096_dim512_kmeans200_attn.yaml"
        )
        f75 = (
            args.wavtokenizer_repo
            / "configs"
            / "wavtokenizer_smalldata_frame75_3s_nq1_code4096_dim512_kmeans200_attn.yaml"
        )
        if f40.exists():
            wt_cfgs["frame40"] = parse_wavtokenizer_yaml(f40)
        if f75.exists():
            wt_cfgs["frame75"] = parse_wavtokenizer_yaml(f75)
        wavtok_info = {
            "repository": "jishengpeng/WavTokenizer",
            "git": git_head_info(args.wavtokenizer_repo),
            **wt_cfgs,
        }

    tex_info = parse_wavtokenizer_tex(args.wavtokenizer_tex) if args.wavtokenizer_tex else None
    discrepancies = compute_discrepancies(dac_info, spt_info, hifi_info, wavtok_info, tex_info)

    report = {
        "schema_version": "1.0",
        "license": "CC-BY-4.0",
        "target_paper": {
            "title": "WavTokenizer: an Efficient Acoustic Discrete Codec Tokenizer for Audio Language Modeling",
            "venue": "ICLR 2025 Poster",
            "arxiv_id": "2408.16532v3",
            "arxiv_v3_date": "2025-02-25",
            "openreview_forum": "https://openreview.net/forum?id=yBlVlS2Fd9",
        },
        "scope_disclaimer": (
            "This verification audits only reported baseline frame rates, token rates, bitrates, "
            "and comparative bitrate claims. WavTokenizer's own acoustic quality scores "
            "(UTMOS, PESQ, STOI, V/UV F1, MUSHRA, ARCH, TTS CMOS/WER/SPK) are not disputed."
        ),
        "upstream_configs": {
            "dac": dac_info,
            "speechtokenizer": spt_info,
            "hificodec": hifi_info,
            "wavtokenizer": wavtok_info,
        },
        "paper_tex_audit": tex_info,
        "discrepancies": discrepancies,
    }

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Print concise human-readable summary
    print("=== WavTokenizer Baseline Bitrate & Token-Rate Verification ===")
    print(f"DAC 44.1kHz frame rate: {dac_info['configs']['44khz.yml']['frame_rate_hz']:.4f} Hz (any official 100 Hz config: {dac_info['any_official_config_at_100hz']})")
    for row in discrepancies["dac_44khz_discrepancies"]:
        print(
            f"  DAC Nq={row['n_quantizers']}: reported {row['reported_bitrate_kbps']:.3f} kbps / {row['reported_tokens_per_sec']} tok/s "
            f"vs true {row['true_bitrate_kbps']:.4f} kbps / {row['true_tokens_per_sec']:.2f} tok/s "
            f"(+{row['bitrate_inflation_pct']:.2f}%)"
        )
    print(f"SpeechTokenizer frame rate: {spt_info['configs'][0]['frame_rate_hz']:.4f} Hz (all configs 50 Hz: {spt_info['all_verified_configs_at_50hz']})")
    for row in discrepancies["speechtokenizer_discrepancies"]:
        print(
            f"  SpeechTokenizer Nq={row['n_quantizers']}: reported {row['reported_bitrate_kbps']:.3f} kbps / {row['reported_tokens_per_sec']} tok/s "
            f"vs true {row['true_bitrate_kbps']:.4f} kbps / {row['true_tokens_per_sec']:.2f} tok/s "
            f"(+{row['bitrate_inflation_pct']:.2f}%)"
        )
    rev = discrepancies["single_quantizer_bitrate_reversal"]
    print(
        f"Single-quantizer bitrate reversal (Nq=1): DAC true {rev['dac_nq1_true_bitrate_kbps']:.4f} kbps "
        f"< WavTokenizer-75 {rev['wavtokenizer_75_bitrate_kbps']:.4f} kbps "
        f"({rev['dac_nq1_vs_wt75_true_bitrate_diff_pct']:+.2f}%), reversed={rev['bitrate_ordering_reversed']}"
    )
    if discrepancies["hificodec_table1_consistency"]:
        mismatches = [
            r for r in discrepancies["hificodec_table1_consistency"] if not r["consistent_with_10bit_codebook"]
        ]
        print(f"HiFi-Codec Table 1 rows checked: {len(discrepancies['hificodec_table1_consistency'])}, mismatched: {len(mismatches)}")
        for m in mismatches:
            print(
                f"  Line {m['line']} ({m['dataset']}): reported {m['reported_bandwidth_kbps']} kbps "
                f"with {m['reported_tokens_per_sec']} tok/s (expected {m['expected_bandwidth_from_tokens_kbps']} kbps)"
            )
    if tex_info:
        print(f"Total affected table rows across Tables 1-4 & 12: {discrepancies['affected_table_rows_count']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
