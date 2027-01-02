#!/usr/bin/env python3
"""Runtime check of HLE's calib_err bin loop at a pinned commit.

Downloads centerforaisafety/hle/hle_eval/run_judge_results.py at commit
22ed3074b1e7b134bcbc09028d0ba320839b0655, verifies its SHA-256, extracts the
original calib_err function by AST, and compares it with an otherwise identical
variant that includes the last bin. Only NumPy is required.
"""

from __future__ import annotations

import ast
import hashlib
import json
import urllib.request
import warnings

import numpy as np

COMMIT = "22ed3074b1e7b134bcbc09028d0ba320839b0655"
URL = f"https://raw.githubusercontent.com/centerforaisafety/hle/{COMMIT}/hle_eval/run_judge_results.py"
SHA256 = "a796e74d6e58beab3bd88f46182f599443a102308b2d1c7e0b4b22f578468446"


def full_calib_err(confidence, correct, p="2", beta=100):
    """Same bin construction as the pinned function, but loops over every bin."""
    idxs = np.argsort(confidence)
    confidence = confidence[idxs]
    correct = correct[idxs]
    bins = [[i * beta, (i + 1) * beta] for i in range(len(confidence) // beta)]
    bins[-1] = [bins[-1][0], len(confidence)]
    cerr = 0
    total_examples = len(confidence)
    for i in range(len(bins)):
        bin_confidence = confidence[bins[i][0]:bins[i][1]]
        bin_correct = correct[bins[i][0]:bins[i][1]]
        n = len(bin_confidence)
        if n > 0:
            difference = np.abs(np.nanmean(bin_confidence) - np.nanmean(bin_correct))
            if p == "2":
                cerr += n / total_examples * np.square(difference)
            elif p == "1":
                cerr += n / total_examples * difference
            elif p in ("infty", "infinity", "max"):
                cerr = np.maximum(cerr, difference)
    if p == "2":
        cerr = np.sqrt(cerr)
    return cerr


def main():
    with urllib.request.urlopen(URL, timeout=60) as response:
        source_bytes = response.read()
    actual_sha = hashlib.sha256(source_bytes).hexdigest()
    if actual_sha != SHA256:
        raise SystemExit(f"SHA-256 mismatch: {actual_sha} != {SHA256}")
    source = source_bytes.decode("utf-8")
    lines = source.splitlines()

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        tree = ast.parse(source)
    fn = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "calib_err"
    )
    segment = ast.get_source_segment(source, fn)
    namespace = {"np": np}
    exec(segment, namespace)
    original = namespace["calib_err"]

    cases = {}

    # A. Last bin is miscalibrated; all earlier bins are perfect.
    n = 2500
    conf = np.zeros(n)
    correct = np.zeros(n)
    conf[-100:] = 0.9  # top-100-confidence samples; all wrong
    cases["top_bin_n2500"] = {
        "n": n,
        "original": float(original(conf, correct, p="2", beta=100)),
        "full_last_bin_included": float(full_calib_err(conf, correct, p="2", beta=100)),
        "expected_full": float(np.sqrt(100 / 2500 * 0.9 ** 2)),
    }

    # B. All bins perfectly calibrated.
    conf = np.zeros(n)
    correct = np.zeros(n)
    conf[-100:] = 1.0
    correct[-100:] = 1.0
    cases["perfect_n2500"] = {
        "n": n,
        "original": float(original(conf, correct, p="2", beta=100)),
        "full_last_bin_included": float(full_calib_err(conf, correct, p="2", beta=100)),
        "expected_full": 0.0,
    }

    # C. Miscalibration in an included middle bin, perfect top bin.
    conf = np.zeros(2500)
    correct = np.zeros(2500)
    conf[1000:1100] = 0.9  # sorted bin 10, all wrong
    conf[-1400:] = 1.0
    correct[-1400:] = 1.0
    cases["middle_bin_n2500"] = {
        "n": 2500,
        "original": float(original(conf, correct, p="2", beta=100)),
        "full_last_bin_included": float(full_calib_err(conf, correct, p="2", beta=100)),
        "expected_full": float(np.sqrt(100 / 2500 * 0.9 ** 2)),
    }

    # D. Non-multiple length: last partial bin is larger than beta.
    conf = np.zeros(2158)
    correct = np.zeros(2158)
    conf[-158:] = 0.9
    cases["top_bin_n2158"] = {
        "n": 2158,
        "original": float(original(conf, correct, p="2", beta=100)),
        "full_last_bin_included": float(full_calib_err(conf, correct, p="2", beta=100)),
        "expected_full": float(np.sqrt(158 / 2158 * 0.9 ** 2)),
    }

    line_checks = {
        "line_96_to_107": [line.strip() for line in lines[95:107]],
        "line_151": lines[150].strip(),
    }
    if (
        lines[102].strip() != "bins[-1] = [bins[-1][0], len(confidence)]"
        or lines[106].strip() != "for i in range(len(bins) - 1):"
        or line_checks["line_151"] != "calibration_error = 100 * round(calib_err(confidence, correct, p='2', beta=100), 2)"
    ):
        raise SystemExit("Pinned line assertions changed; inspect source")

    out = {
        "commit": COMMIT,
        "url": URL,
        "sha256": actual_sha,
        "line_checks": line_checks,
        "cases": cases,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))

    if not (
        abs(cases["top_bin_n2500"]["original"] - 0.0) < 1e-12
        and abs(cases["top_bin_n2500"]["full_last_bin_included"] - 0.18) < 1e-12
        and abs(cases["perfect_n2500"]["original"]) < 1e-12
        and abs(cases["perfect_n2500"]["full_last_bin_included"]) < 1e-12
        and abs(cases["middle_bin_n2500"]["original"] - 0.18) < 1e-12
        and abs(cases["middle_bin_n2500"]["full_last_bin_included"] - 0.18) < 1e-12
        and abs(cases["top_bin_n2158"]["original"]) < 1e-12
        and abs(cases["top_bin_n2158"]["full_last_bin_included"] - cases["top_bin_n2158"]["expected_full"]) < 1e-12
    ):
        raise SystemExit("Unexpected result; see JSON above")


if __name__ == "__main__":
    main()
