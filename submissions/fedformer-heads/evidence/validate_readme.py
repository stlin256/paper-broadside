#!/usr/bin/env python3
"""Hard-check the reader-facing submission contract with Python stdlib only."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
TEXT = (ROOT / "README.md").read_text(encoding="utf-8")
LIMITS = {
    "一句话标题": 50,
    "一分钟读懂": 240,
    "原说法": 180,
    "动手核对": 200,
    "核对结果": 180,
    "证据边界": 180,
    "来源定位": 400,
}
ORDER = list(LIMITS) + ["调查记录"]
assert TEXT.startswith("# 新主张 · FEDformer（ICML 2022）\n")
for i, heading in enumerate(ORDER):
    marker = "## " + heading
    assert TEXT.count(marker + "\n") == 1, heading
    start = TEXT.index(marker + "\n") + len(marker) + 1
    end = min((TEXT.find("\n## ", start), len(TEXT)))
    body = TEXT[start:end].strip()
    if heading in LIMITS:
        assert len(body) <= LIMITS[heading], (heading, len(body), LIMITS[heading])
for heading, limit in LIMITS.items():
    assert heading in TEXT
assert "https://" in TEXT
assert "/" + "Users/" not in TEXT and "@" not in TEXT
listed = set(re.findall(r"\]\((evidence/[^)]+)\)", TEXT))
actual = {str(p.relative_to(ROOT)) for p in (ROOT / "evidence").iterdir() if p.is_file() and p.name != Path(__file__).name}
# This script is listed too, so check it after adding its own link below.
assert actual <= listed, (actual - listed)
print("README validation passed")
for heading, limit in LIMITS.items():
    start = TEXT.index("## " + heading + "\n") + len(heading) + 4
    end = TEXT.find("\n## ", start)
    end = len(TEXT) if end < 0 else end
    print(heading, len(TEXT[start:end].strip()), "/", limit)
