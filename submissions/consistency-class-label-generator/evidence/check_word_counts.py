#!/usr/bin/env python3
import json
import re
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"
text = README.read_text(encoding="utf-8")
sections = ["一句话标题", "一分钟读懂", "原说法", "动手核对", "核对结果", "证据边界", "来源定位"]
limits = [50, 240, 180, 200, 180, 180, 400]
counts = {}
for i, name in enumerate(sections):
    next_name = sections[i + 1] if i + 1 < len(sections) else "调查记录"
    pattern = rf"^## {re.escape(name)}\n(.*?)(?=^## {re.escape(next_name)}\n)"
    match = re.search(pattern, text, flags=re.MULTILINE | re.DOTALL)
    if not match:
        raise SystemExit(f"missing section: {name}")
    body = match.group(1).strip()
    counts[name] = {"count": len(body), "limit": limits[i], "ok": len(body) <= limits[i]}
    if len(body) > limits[i]:
        raise SystemExit(f"{name}: {len(body)} > {limits[i]}")
print(json.dumps(counts, ensure_ascii=False, indent=2))
