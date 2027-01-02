#!/usr/bin/env python3
from pathlib import Path
import re

root = Path(__file__).parent.parent
text = (root / "README.md").read_text(encoding="utf-8")
sections = ["一句话标题", "一分钟读懂", "原说法", "动手核对", "核对结果", "证据边界", "来源定位", "调查记录", "证据摘抄"]
limits = [50, 240, 180, 200, 180, 180, 400, None, None]
found = list(re.finditer(r"^## +(.+?) *$", text, re.M))
assert [m.group(1) for m in found] == sections
for i, (name, limit) in enumerate(zip(sections, limits)):
    start = found[i].end()
    end = found[i + 1].start() if i + 1 < len(found) else len(text)
    value = text[start:end].strip()
    count = len(value)
    print(f"{name}: {count}" + (f" <= {limit}" if limit else ""))
    if limit:
        assert count <= limit, (name, count, limit)
assert "/" + "Users/" not in text
assert "Claude" in text and "GPT-6.3 Astra" in text
for p in sorted((root / "evidence").iterdir()):
    if p.is_file():
        assert p.name in text, p.name
print("PASS: section order, limits, sensitive path scan, disclosure, and attachment list")
