"""核对一篇旅游预测论文表 4 里 ARIMA 和 Prophet 的参数个数与训练时间。

python3 check.py           读同目录的 table4.csv，不联网
python3 check.py --fetch   另从 PMC 开放数据下载原文，核对表 4 和三句原话

只需 Python 3 标准库。真跑 ARIMA 和 Prophet 的代码在 real_run.py。
"""
import csv
import html
import re
import sys
import urllib.request
from pathlib import Path

URL = "https://pmc-oa-opendata.s3.amazonaws.com/PMC12016220.1/PMC12016220.1.xml"
KEYS = ["parameters_M", "flops_G", "inference_ms", "training_s"]
QUOTES = [
    "models like ARIMA and Prophet have lower parameter counts and FLOPs",
    "longer training times compared to simpler methods like ARIMA or Prophet",
    "2,000 data points per variable",
]

with open(Path(__file__).with_name("table4.csv"), encoding="utf-8", newline="") as f:
    rows = list(csv.DictReader(f))
get = {(r["model"], r["dataset"]): r for r in rows}

for d in ("Weather2K", "Tourism Forecasting"):
    ours = get["Ours", d]
    print(d)
    for m in ("ARIMA", "Prophet"):
        r = get[m, d]
        print(f"  {m:<8} 参数 {r['parameters_M']}M，训练 {r['training_s']} 秒。自家模型 {ours['parameters_M']}M，{ours['training_s']} 秒")
        less, faster = float(r["parameters_M"]) < float(ours["parameters_M"]), float(r["training_s"]) < float(ours["training_s"])
        print(f"           正文说它参数更少，表里{'确实更少' if less else '反而更多'}。正文说它训练更快，表里{'确实更快' if faster else '反而更慢'}")
p, q = 5, 5
n = p + q + 1
arima = float(get["ARIMA", "Weather2K"]["parameters_M"]) * 1e6
print(f"\nARIMA({p},1,{q}) 有 {p} + {q} + 1 = {n} 个参数，论文写 {arima:,.0f} 个，是它的 {arima / n:,.0f} 倍")
print(f"每个变量只有 2,000 个数据点，论文的参数是数据点的 {arima / 2000:,.0f} 倍")

if "--fetch" in sys.argv:
    request = urllib.request.Request(URL, headers={"User-Agent": "paper-check/1.0"})
    text = urllib.request.urlopen(request, timeout=60).read().decode("utf-8")
    plain = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", text)))
    lines = [re.findall(r"\d+\.\d+", html.unescape(re.sub(r"<[^>]+>", " ", r)))[::2] for r in re.findall(r"<tr\b.*?</tr>", text, re.S)]
    want = [[get[m, d][k] for d in ("Weather2K", "Tourism Forecasting") for k in KEYS] for m in dict.fromkeys(r["model"] for r in rows)]
    print("\n重新下载的原文与 table4.csv 核对，", "全部一致" if all(v in lines for v in want) else "有出入，请以原文为准", sep="")
    for s in QUOTES:
        print(f"  {'找到' if s in plain else '没找到'}  {s}")
