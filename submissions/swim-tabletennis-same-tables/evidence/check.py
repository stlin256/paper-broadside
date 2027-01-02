"""数一数两篇动作识别论文有多少个实验数字相同，方法名又对不对得上。

A  10.3389/fnbot.2024.1452019  游泳论文    PMC11458561  表 2 到表 5
B  10.3389/fnbot.2024.1443177  乒乓球论文  PMC11532032  表 1 到表 4

python3 check.py           读同目录的 numbers.csv 计数，不联网
python3 check.py --fetch   另从 PMC 开放数据下载两篇原文，重新取数计数，再与 numbers.csv 逐格核对

只需 Python 3 标准库。对齐方式是第几个方法、第几个数据集、哪个指标。按数值比较，89.40 和 89.4 算相同。
"""
import csv
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

URL = "https://pmc-oa-opendata.s3.amazonaws.com/{0}.1/{0}.1.xml"
# (A 的表, B 的表, A 表的排法)。A 的表 3、表 5 每个方法占四行，表 3 一行一个数据集，表 5 一行一个指标。
PAIRS = [("Table 2", "Table 1", "一行一个方法"), ("Table 3", "Table 2", "一行一个数据集"),
         ("Table 4", "Table 3", "一行一个方法"), ("Table 5", "Table 4", "一行一个指标")]


def report(rows):
    for ta, tb, _ in PAIRS:
        part = [r for r in rows if r["table_a"] == ta]
        print(f"  A {ta} 对 B {tb}  共 {len(part)} 格，相同 {sum(same(r) for r in part)} 格")
    print(f"  合计 {len(rows)} 格，相同 {sum(same(r) for r in rows)} 格")


def same(r):
    return float(r["value_a"]) == float(r["value_b"])


def names(rows):
    print("\n同一批数字在两篇里各记在谁名下（A 表 4、表 5，B 表 3、表 4）")
    seen = []
    for r in rows:
        key = (r["table_a"], r["model_a"], r["model_b"])
        if r["table_a"] in ("Table 4", "Table 5") and key not in seen:
            seen.append(key)
            part = [x for x in rows if (x["table_a"], x["model_a"], x["model_b"]) == key]
            print(f"  {r['table_a']}  A 记为 {r['model_a']:<5} B 记为 {r['model_b']:<5} {sum(map(same, part))}/{len(part)} 格相同，例如 {r['dataset_a']} 上的 {part[0]['value_a']}")
    print("\nPKU-MMD 数据集上，两篇写给 ViT 的四个数（准确率、召回率、F1、AUC）")
    pick = [r for r in rows if r["table_a"] == "Table 4" and r["dataset_a"] == "PKU-MMD"]
    print("  A", [r["value_a"] for r in pick if r["model_a"] == "ViT"])
    print("  B", [r["value_b"] for r in pick if r["model_b"] == "ViT"])


def tag(e):
    return e.tag.rsplit("}", 1)[-1] if isinstance(e.tag, str) else ""


def text(e):
    return re.sub(r"\s+", " ", "".join(e.itertext())).strip()


def grids(pmcid):
    """下载一篇原文，返回 {表名: [[每行的数字]]}，只留至少有 4 个数字的行。"""
    request = urllib.request.Request(URL.format(pmcid), headers={"User-Agent": "paper-check/1.0"})
    root = ET.fromstring(urllib.request.urlopen(request, timeout=60).read())
    number = re.compile(r"(?:[A-Za-z ]+\((?:M|G|ms|s)\): )?(\d+(?:\.\d+)?)")
    out = {}
    for wrap in root.iter():
        if tag(wrap) != "table-wrap":
            continue
        label = next((text(x) for x in wrap if tag(x) == "label"), "")
        rows = [[m.group(1) for m in (number.fullmatch(text(c)) for c in tr if tag(c) in ("td", "th")) if m]
                for tr in wrap.iter() if tag(tr) == "tr"]
        out[label] = [r for r in rows if len(r) >= 4]
    return out


def cells(rows, layout):
    """统一成 {(第几个方法, 第几个数据集, 第几个指标): 数字}。"""
    out = {}
    for i, r in enumerate(rows):
        for k, v in enumerate(r):
            key = {"一行一个方法": (i, k // 4, k % 4), "一行一个数据集": (i // 4, i % 4, k), "一行一个指标": (i // 4, k, i % 4)}[layout]
            out[key] = v
    return out


def main():
    with open(Path(__file__).with_name("numbers.csv"), encoding="utf-8", newline="") as f:
        saved = list(csv.DictReader(f))
    print("numbers.csv")
    report(saved)
    names(saved)
    if "--fetch" not in sys.argv:
        return
    a, b = grids("PMC11458561"), grids("PMC11532032")
    fresh = []
    for ta, tb, layout in PAIRS:
        ca, cb = cells(a[ta], layout), cells(b[tb], "一行一个方法")
        shared = sorted(ca.keys() & cb.keys())
        if len(ca) != len(cb):
            print(f"\n  说明：A {ta} 有 {len(ca)} 个数，B {tb} 有 {len(cb)} 个数，只比两边都有的 {len(shared)} 格")
        fresh += [(ta, ca[k], cb[k]) for k in shared]
    print("\n重新下载的原文")
    print(f"  合计 {len(fresh)} 格，相同 {sum(float(x) == float(y) for _, x, y in fresh)} 格")
    match = [(r["table_a"], r["value_a"], r["value_b"]) for r in saved] == fresh
    print(f"  与 numbers.csv 逐格核对，{'全部一致' if match else '有出入，请以原文为准'}")


main()
