#!/usr/bin/env python3
"""Audit the public artifact release of sksoumik/judging-the-judges at fixed commit.

Read-only GitHub API queries; no credentials required.
Usage: python3 release_audit.py
"""

import base64
import json
import urllib.request

COMMIT = "6ff578c28366964af8e0558dba35930b1bd8a622"
REPO = "sksoumik/judging-the-judges"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "paper-broadside-audit"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def get_text(path):
    data = get(f"https://api.github.com/repos/{REPO}/contents/{path}?ref={COMMIT}")
    return base64.b64decode(data["content"]).decode("utf-8")


if __name__ == "__main__":
    tree = get(f"https://api.github.com/repos/{REPO}/git/trees/{COMMIT}?recursive=1")
    paths = [entry["path"] for entry in tree["tree"] if entry["type"] == "blob"]
    raw = [p for p in paths if p.startswith("results/raw/")]
    agg = [p for p in paths if p.startswith("results/aggregated/")]
    s6_s7 = [p for p in paths if "/S6_" in p or "/S7_" in p]
    print(f"commit: {COMMIT}")
    print(f"total blobs: {len(paths)}")
    print(f"results/raw/ blobs: {len(raw)}")
    print(f"results/aggregated/ blobs: {len(agg)}")
    print(f"S6/S7 result blobs anywhere: {len(s6_s7)}")

    for line in get_text(".gitignore").splitlines():
        if "results/raw" in line:
            print(f".gitignore: {line}")

    for i, line in enumerate(get_text("analysis/analyze_results.py").splitlines(), 1):
        if 'raw_dir = RESULTS_DIR / "raw"' in line or 'return {"chi2": 0, "p_value": 1.0, "n_discordant": 0}' in line:
            print(f"analysis/analyze_results.py:{i}: {line.strip()}")
