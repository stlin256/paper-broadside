#!/usr/bin/env python3
import json
import re
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"
text = README.read_text(encoding="utf-8")
sections = ["一句话标题", "一分钟读懂", "原说法", "动手核对", "核对结果", "证据边界", "来源定位", "调查记录"]
limits = {
    "一句话标题": 50,
    "一分钟读懂": 240,
    "原说法": 180,
    "动手核对": 200,
    "核对结果": 180,
    "证据边界": 180,
    "来源定位": 400,
}
counts = {}
for i, heading in enumerate(sections):
    marker = rf"^## {re.escape(heading)}\s*$"
    match = re.search(marker, text, flags=re.M)
    if not match:
        raise SystemExit(f"missing heading: {heading}")
    start = match.end()
    next_match = re.search(r"^## \S.*$", text[start:], flags=re.M)
    end = start + next_match.start() if next_match else len(text)
    body = text[start:end]
    counts[heading] = {"length": len(body.strip()), "limit": limits.get(heading), "passed": heading not in limits or len(body.strip()) <= limits[heading]}
result = {"counts": counts, "all_limited_sections_pass": all(v["passed"] for v in counts.values()), "count_rule": "len(body.strip()) in Python"}
out = Path(__file__).with_name("word-counts.json")
out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
if not result["all_limited_sections_pass"]:
    raise SystemExit(1)
