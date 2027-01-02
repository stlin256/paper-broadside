"""检查 29 篇论文的模型成绩，和 200 到 400 之间随机抽的数有没有区别。

python3 check.py           读同目录的 cells.csv 和 others.csv，不联网
python3 check.py --fetch   另从 PMC 开放数据下载 29 篇原文，核对 cells.csv 里的每一组数都在原文表格里

只需 Python 3 标准库。
"""
import csv
import html
import math
import random
import re
import statistics
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

NAMES = ["参数", "计算量", "推理时间", "训练时间"]
COLUMNS = ["parameters_M", "flops_G", "inference_ms", "training_s"]


def read(name):
    with open(Path(__file__).with_name(name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def ranks(x):
    order, out, i = sorted(range(len(x)), key=x.__getitem__), [0.0] * len(x), 0
    while i < len(x):
        j = i
        while j + 1 < len(x) and x[order[j + 1]] == x[order[i]]:
            j += 1
        for k in order[i:j + 1]:
            out[k] = (i + j) / 2
        i = j + 1
    return out


def spearman(x, y):
    """两列数的大小次序有多一致，1 是完全一致，0 是毫无关系。"""
    return statistics.correlation(ranks(x), ranks(y))


def even(x, lo=200, hi=400):
    """KS 检验，看 x 是不是在 lo 到 hi 之间均匀铺开。p 越小越不像，常用界线是 0.05。"""
    x, n = sorted((v - lo) / (hi - lo) for v in x), len(x)
    d = max(max((i + 1) / n - v, v - i / n) for i, v in enumerate(x))
    t = (math.sqrt(n) + 0.12 + 0.11 / math.sqrt(n)) * d
    return min(1.0, 2 * sum((-1) ** (k - 1) * math.exp(-2 * k * k * t * t) for k in range(1, 101)))


def bars(rows, i):
    return " ".join(f"{sum(lo <= r[i] < lo + 50 for r in rows):4d}" for lo in range(0, 600, 50))


def report():
    cells = read("cells.csv")
    seen, rows = set(), []
    for c in cells:
        v = tuple(float(c[k]) for k in COLUMNS)
        if c["own_model"] == "0" and v not in seen:
            seen.add(v)
            rows.append(v)
    own = {tuple(float(c[k]) for k in COLUMNS) for c in cells if c["own_model"] == "1"}
    print(f"{len({c['pmcid'] for c in cells})} 篇论文，共 {len(cells)} 组。去掉自家模型和重复的，对比模型有 {len(rows)} 组，{4 * len(rows)} 个数")
    inside = [r for r in rows if all(200 <= v <= 400 for v in r)]
    print(f"四个数全在 200 到 400 之间的有 {len(inside)} 组，占 {len(inside) / len(rows):.0%}")
    print("\n对比模型，每 50 一格各有多少组，从 0 到 600")
    print("  范围      " + " ".join(f"{lo:4d}" for lo in range(0, 600, 50)))
    for i, name in enumerate(NAMES):
        print(f"  {name:<6}" + "　" * (4 - len(name)) + bars(rows, i))
    rng = random.Random(20261231)
    fake = [tuple(rng.uniform(200, 400) for _ in range(4)) for _ in rows]
    print("  随机数　　" + bars(fake, 0) + "　（本脚本用 random.uniform(200, 400) 现抽的）")
    print("\n200 到 400 之间的那些组，和均匀随机数比，p 小于 0.05 才算看得出区别")
    for i, name in enumerate(NAMES):
        print(f"  {name}  p = {even([r[i] for r in inside]):.2f}")
    print("两两之间的次序一致程度，1 是完全一致，0 是毫无关系")
    for i, j in ((0, 1), (1, 2), (2, 3), (0, 3)):
        print(f"  {NAMES[i]} 和 {NAMES[j]}  {spearman([r[i] for r in inside], [r[j] for r in inside]):+.2f}")
    print(f"\n自家模型 {len(own)} 组，四个数都不到 250 的有 {sum(max(v) < 250 for v in own)} 组")

    others = defaultdict(list)
    for r in read("others.csv"):
        others[r["pmcid"]].append(tuple(float(r[k]) for k in ("parameters", "flops", "inference", "training")))
    print(f"\n对照，另外 {len(others)} 篇也列了这四项的论文，{sum(map(len, others.values()))} 组")
    share = {k: sum(all(95 <= x <= 400 for x in r) for r in v) / len(v) for k, v in others.items()}
    print(f"  四个数全在 95 到 400 之间的比例，最高的一篇是 {max(share.values()):.0%}，这 29 篇最低的是 {lowest(cells):.0%}")
    corr = [spearman([r[0] for r in v], [r[1] for r in v]) for v in others.values() if len(v) >= 10 and len({r[0] for r in v}) > 1 and len({r[1] for r in v}) > 1]
    print(f"  至少有 10 组的 {len(corr)} 篇里，参数和计算量的次序一致程度，中位数是 {statistics.median(corr):+.2f}")
    return cells


def lowest(cells):
    group = defaultdict(list)
    for c in cells:
        group[c["pmcid"]].append(all(95 <= float(c[k]) <= 400 for k in COLUMNS))
    return min(sum(v) / len(v) for v in group.values())


def fetch(cells):
    """逐篇下载原文，按表格里出现的先后，核对每组四个数。"""
    group = defaultdict(list)
    for c in cells:
        group[c["pmcid"]].append([float(c[k]) for k in COLUMNS])
    bad = 0
    for pmcid, rows in group.items():
        url = f"https://pmc-oa-opendata.s3.amazonaws.com/{pmcid}.1/{pmcid}.1.xml"
        request = urllib.request.Request(url, headers={"User-Agent": "paper-check/1.0"})
        text = urllib.request.urlopen(request, timeout=60).read().decode("utf-8")
        lines = []
        for row in re.findall(r"<tr\b.*?</tr>", text, re.S):
            found = (re.match(r"\s*(\d+(?:\.\d+)?)", html.unescape(re.sub(r"<[^>]+>", "", c))) for c in re.findall(r"<t[dh]\b.*?</t[dh]>", row, re.S))
            lines.append([float(m[1]) for m in found if m])
        four = {tuple(sorted(x[i:i + 4])) for x in lines for i in range(len(x) - 3)}
        miss = [r for r in rows if tuple(sorted(r)) not in four]
        bad += len(miss)
        if miss:
            print(f"  {pmcid} 有 {len(miss)} 组没有在原文里找到", miss[:3])
    print(f"\n重新下载 {len(group)} 篇原文核对 {len(cells)} 组，{'全部能在原文表格里找到' if not bad else f'{bad} 组有出入，请以原文为准'}")


if __name__ == "__main__":
    data = report()
    if "--fetch" in sys.argv:
        fetch(data)
