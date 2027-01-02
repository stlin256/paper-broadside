#!/usr/bin/env python3
"""Check the eight reader-facing sections and write word-counts.json."""
import argparse
import json
import re
from pathlib import Path

LIMITS = {
    "一句话标题": 50,
    "一分钟读懂": 240,
    "原说法": 180,
    "动手核对": 200,
    "核对结果": 180,
    "证据边界": 180,
    "来源定位": 400,
    "调查记录": None,
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--readme", default="README.md")
    parser.add_argument("--output", default="evidence/word-counts.json")
    args = parser.parse_args()
    text = Path(args.readme).read_text(encoding="utf-8").replace("\r", "")
    clean = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    matches = list(re.finditer(r"^## +(.*?) *$", clean, flags=re.M))
    headings = [m.group(1) for m in matches]
    expected = list(LIMITS)
    if headings != expected + ["证据摘抄"]:
        raise SystemExit(f"H2 headings/order mismatch: {headings!r}")
    sections = {}
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(clean)
        sections[match.group(1)] = clean[match.end():end].strip()
    counts = {key: len(list(value)) for key, value in sections.items()}
    for key, limit in LIMITS.items():
        if limit is not None and counts[key] > limit:
            raise SystemExit(f"{key} exceeds {limit}: {counts[key]}")
    result = {
        "method": "Python standard-library Unicode code-point count after HTML-comment removal",
        "h2_count": len(headings),
        "sections": {
            key: {"count": counts[key], "limit": LIMITS[key], "pass": LIMITS[key] is None or counts[key] <= LIMITS[key]}
            for key in expected
        },
    }
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
