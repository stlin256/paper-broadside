"""检查 13 篇论文的模型大小和速度，是不是写着同一套数。

python3 check.py           读同目录的 tables.csv 和 control.csv，不联网
python3 check.py --fetch   另从 PMC 开放数据下载 13 篇原文，核对 tables.csv 里的每一组数都在原文表格里

只需 Python 3 标准库。
"""
import csv
import html
import itertools
import re
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

NAMES = ["参数", "计算量", "推理时间", "训练时间"]
# 反复出现的两套数，依次是参数（百万）、计算量（十亿次）、推理（毫秒）、训练（秒）
SETS = {
    "第一套": ((335.5, 341), (3.48, 3.58), (5.28, 5.42), (323.5, 329.5)),
    "第二套": ((316, 321), (3.60, 3.69), (5.56, 5.68), (334, 339.5)),
}


def read(name):
    with open(Path(__file__).with_name(name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def four(r):
    """四个数。三篇论文的表头把计算量和推理时间换了位置，数字没有跟着换，这里还原成和另外十篇一样的次序。"""
    p, flops, infer, t = (float(r[k]) for k in ("parameters_M", "flops_G", "inference_ms", "training_s"))
    return (p, infer, flops, t) if r["header_order"] == "PIFT" else (p, flops, infer, t)


def fits(v, box):
    return all(lo <= x <= hi for x, (lo, hi) in zip(v, box))


def close(a, b, tolerance=0.02):
    return all(x > 0 and y > 0 and max(x, y) / min(x, y) <= 1 + tolerance for x, y in zip(a, b))


def report():
    rows = read("tables.csv")
    papers = defaultdict(list)
    for r in rows:
        papers[r["pmcid"]].append(r)
    print(f"{len(papers)} 篇论文，{len(rows)} 组成绩")
    for name, box in SETS.items():
        hit = [r for r in rows if fits(four(r), box)]
        spread = "，".join(f"{n} {min(four(r)[i] for r in hit)} 到 {max(four(r)[i] for r in hit)}" for i, n in enumerate(NAMES))
        print(f"\n{name}，{len(hit)} 组，来自 {len({r['pmcid'] for r in hit})} 篇\n  {spread}")
        print(f"  都在第几个数据集  {sorted({int(r['dataset_position']) for r in hit})}")
    print("\n每篇出现几组，以及表头次序")
    for k, v in papers.items():
        n = sum(any(fits(four(r), b) for b in SETS.values()) for r in v)
        print(f"  {v[0]['topic']:<10} {v[0]['doi']:<32} {n} 组  {'表头对调' if v[0]['header_order'] == 'PIFT' else ''}")
    print("\n不只一行像，整张表的骨架都一样。各篇同一行的参数和训练时间范围")
    for n in (1, 2, 5):
        v = [four(r) for r in rows if int(r["row"]) == n]
        print(f"  第 {n} 行  参数 {min(x[0] for x in v)} 到 {max(x[0] for x in v)}，训练 {min(x[3] for x in v)} 到 {max(x[3] for x in v)}")

    mine = {k: [four(r) for r in v] for k, v in papers.items()}
    others = defaultdict(list)
    for r in read("control.csv"):
        others[r["pmcid"]].append(tuple(float(r[k]) for k in ("parameters", "flops", "inference", "training")))
    print("\n两篇论文里，有没有一组成绩四个数都相差不到 2%")
    for title, group in (("这 13 篇", mine), (f"另外 {len(others)} 篇", others)):
        pairs = list(itertools.combinations(group, 2))
        same = [(a, b) for a, b in pairs if any(close(x, y) for x in group[a] for y in group[b])]
        print(f"  {title}，{len(pairs)} 对里有 {len(same)} 对", same if len(same) < 5 else "")
    return rows


def fetch(rows):
    papers = defaultdict(list)
    for r in rows:
        p, f, i, t = (float(r[k]) for k in ("parameters_M", "flops_G", "inference_ms", "training_s"))
        papers[r["pmcid"]].append((p, f, i, t))
    bad = 0
    for pmcid, cells in papers.items():
        url = f"https://pmc-oa-opendata.s3.amazonaws.com/{pmcid}.1/{pmcid}.1.xml"
        request = urllib.request.Request(url, headers={"User-Agent": "paper-check/1.0"})
        text = urllib.request.urlopen(request, timeout=60).read().decode("utf-8")
        found = set()
        for row in re.findall(r"<tr\b.*?</tr>", text, re.S):
            line = " ".join(html.unescape(re.sub(r"<[^>]+>", "", c)) for c in re.findall(r"<t[dh]\b.*?</t[dh]>", row, re.S))
            n = [float(x) for x in re.findall(r"(?<![\w.])\d+(?:\.\d+)?", line)]
            found |= {tuple(sorted(n[i:i + 4])) for i in range(len(n) - 3)}
        miss = [c for c in cells if tuple(sorted(c)) not in found]
        bad += len(miss)
        if miss:
            print(f"  {pmcid} 有 {len(miss)} 组没有在原文里找到", miss[:3])
    print(f"\n重新下载 {len(papers)} 篇原文核对 {len(rows)} 组，{'全部能在原文表格里找到' if not bad else f'{bad} 组有出入，请以原文为准'}")


if __name__ == "__main__":
    data = report()
    if "--fetch" in sys.argv:
        fetch(data)
