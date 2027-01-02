#!/usr/bin/env python3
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
}


def body_count(text):
    """Count exactly len(body.strip()), retaining spaces, URLs and newlines."""
    return len(text.strip())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("readme", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    text = args.readme.read_text(encoding="utf-8")
    matches = list(re.finditer(r"^## (.+)$", text, flags=re.MULTILINE))
    sections = {}
    for index, match in enumerate(matches):
        title = match.group(1).strip()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        sections[title] = text[match.end() : end].strip()
    result = {"method": "Python len(body.strip()) between consecutive H2 headings", "sections": {}}
    all_pass = True
    for title, limit in LIMITS.items():
        count = body_count(sections.get(title, ""))
        passed = count <= limit
        all_pass = all_pass and passed
        result["sections"][title] = {"count": count, "limit": limit, "passed": passed}
    result["all_pass"] = all_pass
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if all_pass else 1)


if __name__ == "__main__":
    main()
