"""核对一篇论文表 1 里 GPT-4 等模型的大小和训练时间。

python3 check.py           读同目录的 table1.csv，不联网
python3 check.py --fetch   另从 PMC 开放数据下载原文，核对表 1 和“GPT-4 用的是官方接口”那句话

只需 Python 3 标准库。
"""
import csv
import html
import re
import sys
import urllib.request
from pathlib import Path

URL = "https://pmc-oa-opendata.s3.amazonaws.com/PMC12533026.1/PMC12533026.1.xml"
ALBERT = {"base": 12, "large": 18, "xlarge": 60, "xxlarge": 235}  # 百万个，ALBERT 原论文 arXiv:1909.11942v6 第 5 页表 1
KEYS = ["parameters_M", "flops_G", "inference_ms", "training_s"]

with open(Path(__file__).with_name("table1.csv"), encoding="utf-8", newline="") as f:
    rows = list(csv.DictReader(f))
size = {(r["model"], r["dataset"]): float(r["parameters_M"]) for r in rows}

print("同一个模型，换一份考题，参数从多少变成多少（百万个）")
for m in dict.fromkeys(r["model"] for r in rows):
    a, b = size[m, "HotpotQA"], size[m, "APPS"]
    print(f"  {m:<15} {a:>7} -> {b:>7}  差 {abs(a - b):6.2f}，{abs(a - b) / a:.0%}")
print(f"\nALBERT 官方最大款 {max(ALBERT.values())}M，论文写 {size['ALBERT', 'HotpotQA']}M 和 {size['ALBERT', 'APPS']}M")
print(f"论文里 ALBERT 比 BERT 大吗  {all(size['ALBERT', d] > size['BERT', d] for d in ('HotpotQA', 'APPS'))}")
other = [float(r[k]) for r in rows if r["model"] != "Ours" for k in KEYS]
print(f"\n六个对比模型的 {len(other)} 个数，最小 {min(other)}，最大 {max(other)}")

if "--fetch" in sys.argv:
    request = urllib.request.Request(URL, headers={"User-Agent": "paper-check/1.0"})
    text = urllib.request.urlopen(request, timeout=60).read().decode("utf-8")
    plain = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", text)))
    lines = [re.findall(r"\d+\.\d+", html.unescape(re.sub(r"<[^>]+>", " ", r)))[::2] for r in re.findall(r"<tr\b.*?</tr>", text, re.S)]
    want = {m: [r[k] for d in ("HotpotQA", "APPS") for r in rows if (r["model"], r["dataset"]) == (m, d) for k in KEYS] for m in dict.fromkeys(r["model"] for r in rows)}
    print("\n重新下载的原文与 table1.csv 核对，", "全部一致" if all(v in lines for v in want.values()) else "有出入，请以原文为准", sep="")
    print("原文有这句话", "For GPT-4, we utilized the official OpenAI API with default decoding parameters" in plain)
