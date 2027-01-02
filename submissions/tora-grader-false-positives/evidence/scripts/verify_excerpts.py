"""Check that code/text excerpts in the submission are verbatim slices of the pinned source files.
Usage: python -I verify_excerpts.py <README.md> <tora_data_dir>
"""
import re
import sys

readme, ddir = sys.argv[1:3]
s = open(readme, encoding="utf-8").read()
sec = s[s.index("## 证据摘抄"): s.index("## 证据附件")]
blocks = re.findall(r"~~~\n(.*?)\n~~~", sec, re.S)
grader = open(ddir + "/src__eval__grader.py", encoding="utf-8").read().replace("\r", "").split("\n")
readme_src = open(ddir + "/README.md", encoding="utf-8").read().replace("\r", "").split("\n")
jsonl = open(ddir + "/src__outputs__llm-agents__tora-code-34b-v1.0__math__test_tora_-1_seed0_t0.0_s0_e5000.jsonl", encoding="utf-8").read().split("\n")


def clean(t):
    return t.replace("⟦", "").replace("⟧", "")


def contiguous_in(lines, text):
    """True if text (multi-line) is a contiguous run of lines."""
    t = text.split("\n")
    for i in range(len(lines) - len(t) + 1):
        if lines[i:i + len(t)] == t:
            return i + 1
    return None


for n, b in enumerate(blocks, 1):
    c = clean(b)
    where = contiguous_in(grader, c)
    if where:
        print(f"excerpt {n}: VERBATIM grader.py lines {where}-{where + c.count(chr(10))}")
        continue
    where = contiguous_in(readme_src, c)
    if where:
        print(f"excerpt {n}: VERBATIM README.md line {where}")
        continue
    # data excerpt with ellipses: each fragment must appear in order in the same JSONL line
    frags = [f.strip() for f in c.split("…")]
    line = jsonl[4596]
    pos, ok = 0, True
    for f in frags:
        k = line.find(f, pos)
        if k < 0:
            ok = False
            print(f"   fragment not found in order: {f[:60]!r}")
        else:
            pos = k + len(f)
    print(f"excerpt {n}: {'FRAGMENTS IN ORDER' if ok else 'MISMATCH'} in JSONL line 4597 ({len(frags)} fragments)")
