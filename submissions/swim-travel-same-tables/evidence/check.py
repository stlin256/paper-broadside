"""数一数两篇论文表 1 到表 4 有多少个数字相同。

A  10.3389/fnbot.2024.1439188  游泳教练论文  PMC11349712
B  10.3389/fnbot.2024.1439195  旅游推荐论文  PMC11628496

python3 check.py           读同目录的 numbers.csv 计数，不联网
python3 check.py --fetch   另从 PMC 开放数据下载两篇原文，重新取数计数，再与 numbers.csv 逐格核对

只需 Python 3 标准库。对齐方式是同一张表里第几个方法、第几个数据集、哪个指标。
"""
import csv
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

URL = "https://pmc-oa-opendata.s3.amazonaws.com/{0}.1/{0}.1.xml"
TABLES = ["Table 1", "Table 2", "Table 3", "Table 4"]


def report(rows):
    """rows 为 (表, 方法 A, 数据集 A, 指标, 数字 A, 方法 B, 数据集 B, 数字 B)。"""
    for t in TABLES:
        part = [r for r in rows if r[0] == t]
        print(f"  {t}  共 {len(part)} 格，相同 {sum(float(r[4]) == float(r[7]) for r in part)} 格")
    differ = [r for r in rows if float(r[4]) != float(r[7])]
    print(f"  合计 {len(rows)} 格，相同 {len(rows) - len(differ)} 格，不同 {len(differ)} 格")
    for t, ma, da, metric, a, mb, db, b in differ:
        print(f"    {t} {metric}  A {ma} / {da} = {a}  B {mb} / {db} = {b}  相差 {abs(float(a) - float(b)):.2f}")


def from_csv():
    with open(Path(__file__).with_name("numbers.csv"), encoding="utf-8", newline="") as f:
        return [(r["table_a"], r["model_a"], r["dataset_a"], r["metric"], r["value_a"], r["model_b"], r["dataset_b"], r["value_b"])
                for r in csv.DictReader(f)]


def tag(e):
    return e.tag.rsplit("}", 1)[-1] if isinstance(e.tag, str) else ""


def text(e):
    return re.sub(r"\s+", " ", "".join(e.itertext())).strip()


def grids(pmcid):
    """下载一篇原文，返回 {表名: [[每行的数字]]}，只留至少有 8 个数字的行。"""
    request = urllib.request.Request(URL.format(pmcid), headers={"User-Agent": "paper-check/1.0"})
    root = ET.fromstring(urllib.request.urlopen(request, timeout=60).read())
    out = {}
    for wrap in root.iter():
        if tag(wrap) != "table-wrap":
            continue
        label = next((text(x) for x in wrap if tag(x) == "label"), "")
        rows = [[text(c) for c in tr if tag(c) in ("td", "th")] for tr in wrap.iter() if tag(tr) == "tr"]
        rows = [[c for c in r if re.fullmatch(r"\d+(\.\d+)?", c)] for r in rows]
        out[label] = [r for r in rows if len(r) >= 8]
    return out


def cells(rows):
    """统一成 {(第几个方法, 第几个数据集, 第几个指标): 数字}。

    A 每行 16 个数，四个数据集横排。B 每行 8 个数，前两个数据集在上半张表，后两个在下半张。
    """
    out = {}
    if len(rows[0]) == 16:
        for m, r in enumerate(rows):
            for k, v in enumerate(r):
                out[m, k // 4, k % 4] = v
    else:
        half = len(rows) // 2
        for i, r in enumerate(rows):
            for k, v in enumerate(r):
                out[i % half, 2 * (i // half) + k // 4, k % 4] = v
    return out


def main():
    saved = from_csv()
    print("numbers.csv")
    report(saved)
    if "--fetch" not in sys.argv:
        return
    a, b = grids("PMC11349712"), grids("PMC11628496")
    fresh = []
    for t in TABLES:
        ca, cb = cells(a[t]), cells(b[t])
        assert ca.keys() == cb.keys(), t
        fresh += [(t, ca[k], cb[k]) for k in sorted(ca)]
    print("\n重新下载的原文")
    same = sum(float(x) == float(y) for _, x, y in fresh)
    print(f"  合计 {len(fresh)} 格，相同 {same} 格，不同 {len(fresh) - same} 格")
    match = [(r[0], r[4], r[7]) for r in saved] == fresh
    print(f"  与 numbers.csv 逐格核对，{'全部一致' if match else '有出入，请以原文为准'}")


main()
