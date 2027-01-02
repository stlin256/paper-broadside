"""检查一篇信用评分论文的 44 组误差是否符合它自己写的公式。

论文  10.1371/journal.pone.0322225  PMC12112401  表 1、表 2、表 5、表 6

由公式 14、16、17 可以推出两条关系。三个指标只要来自同一批预测，两条都必须成立。
  甲  RMSE 的平方等于 MSE
  乙  RMSE 不小于 MAE

python3 check.py           读同目录的 numbers.csv 和 control.csv，不联网
python3 check.py --fetch   另从 PMC 开放数据下载原文，重新取数，再与 numbers.csv 逐格核对

只需 Python 3 标准库。
"""
import csv
import itertools
import re
import statistics
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

URL = "https://pmc-oa-opendata.s3.amazonaws.com/PMC12112401.1/PMC12112401.1.xml"
COLUMNS = ["table", "dataset", "model", "MAE", "MAPE_percent", "RMSE", "MSE"]
HALF = 0.005  # 表里的数最多两位小数，舍入最多差 0.005


def read(name):
    with open(Path(__file__).with_name(name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def equal_after_rounding(rmse, mse):
    return (rmse - HALF) ** 2 <= mse + HALF and (rmse + HALF) ** 2 >= mse - HALF


def reversed_pairs(rows):
    """同一张表、同一个数据集里，按 RMSE 和按 MSE 比较，有几对方法的先后相反。"""
    pairs = list(itertools.combinations(rows, 2))
    return sum((a[1] - b[1]) * (a[2] - b[2]) < 0 for a, b in pairs), len(pairs)


def report(saved):
    rows = [tuple(float(r[k]) for k in ("MAE", "RMSE", "MSE")) for r in saved]
    ratio = [q / s ** 2 for _, s, q in rows]
    print(f"论文里的 {len(rows)} 组成绩")
    print(f"  甲 RMSE 的平方等于 MSE，成立 {sum(equal_after_rounding(s, q) for _, s, q in rows)} 组（已计入两位小数的舍入）")
    print(f"     相差 5% 以内 {sum(abs(x - 1) <= .05 for x in ratio)} 组，10% 以内 {sum(abs(x - 1) <= .10 for x in ratio)} 组")
    print(f"     RMSE 的平方大于 MSE 的 {sum(x < 1 for x in ratio)} 组，大于全文最大 MSE {max(q for *_, q in rows)} 的 {sum(s ** 2 > max(q for *_, q in rows) for _, s, _ in rows)} 组")
    print(f"  乙 RMSE 不小于 MAE，成立 {sum(s >= a for a, s, _ in rows)} 组，MAE 是 RMSE 的 {min(a / s for a, s, _ in rows):.2f} 到 {max(a / s for a, s, _ in rows):.2f} 倍")
    print("\n逐个数据集，MSE 除以 RMSE 的平方，按公式应当全是 1")
    groups, total = {}, [0, 0]
    for r, row in zip(saved, rows):
        groups.setdefault((r["table"], r["dataset"]), []).append(row)
    for (table, dataset), part in groups.items():
        x = [q / s ** 2 for _, s, q in part]
        n, m = reversed_pairs(part)
        total = [total[0] + n, total[1] + m]
        print(f"  {table} {dataset}，{len(part)} 组，{min(x):.2f} 到 {max(x):.2f}，排名相反 {n}/{m} 对")
    print(f"  合计排名相反 {total[0]}/{total[1]} 对，按公式应当是 0")


def control():
    rows = [{k: v if k == "pmcid" else int(v) for k, v in r.items()} for r in read("control.csv")]
    n, near = sum(r["rows"] for r in rows), "mse_within_5pct_of_rmse_squared"
    many = [r for r in rows if r["rows"] >= 10]
    print(f"\n对照，另外 {len(rows)} 篇论文 {n} 行，程序自动取数，没有逐篇人工核对")
    print(f"  RMSE 不小于 MAE {sum(r['rmse_ge_mae'] for r in rows) / n:.1%}")
    print(f"  MSE 与 RMSE 的平方相差 5% 以内 {sum(r[near] for r in rows) / n:.1%}")
    print(f"  至少有 10 行的 {len(many)} 篇，这个比例的中位数是 {statistics.median(r[near] / r['rows'] for r in many):.0%}")
    print(f"  其中没有一行满足甲、也没有一行满足乙的 {sum(r[near] == 0 and r['rmse_ge_mae'] == 0 for r in many)} 篇")


def tag(e):
    return e.tag.rsplit("}", 1)[-1] if isinstance(e.tag, str) else ""


def text(e):
    return re.sub(r"\s+", " ", "".join(e.itertext())).strip()


def fetch():
    """下载原文，取出四张表。每行左边四个数属于第一个数据集，右边四个属于第二个。"""
    request = urllib.request.Request(URL, headers={"User-Agent": "paper-check/1.0"})
    root = ET.fromstring(urllib.request.urlopen(request, timeout=60).read())
    out = []
    for wrap in root.iter():
        if tag(wrap) != "table-wrap":
            continue
        label = next((text(x) for x in wrap if tag(x) == "label"), "")
        if label not in ("Table 1", "Table 2", "Table 5", "Table 6"):
            continue
        rows = [[text(c) for c in tr if tag(c) in ("td", "th")] for tr in wrap.iter() if tag(tr) == "tr"]
        datasets = [c for c in rows[0][1:] if c]
        for i, dataset in enumerate(datasets):
            for r in rows[2:]:
                out.append([label, dataset, re.sub(r" \[\d+\]", "", r[0]), *r[1 + 4 * i:5 + 4 * i]])
    return out


def main():
    saved = read("numbers.csv")
    report(saved)
    control()
    if "--fetch" in sys.argv:
        same = fetch() == [[r[k] for k in COLUMNS] for r in saved]
        print(f"\n重新下载的原文与 numbers.csv 逐格核对，{'全部一致' if same else '有出入，请以原文为准'}")


main()
