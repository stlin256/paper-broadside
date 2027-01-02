"""核对一篇新冠预测论文的准确率公式和误差表。

python3 check.py    读同目录的 table1.csv，不联网

原文不是开放许可，这里只保存表 1 的数字，请对照出版社网页或 PMC9663291 的第 6 页和第 15 页。
只需 Python 3 标准库。
"""
import csv
from pathlib import Path


def paper_accuracy(actual, predicted):
    """公式 9。相差的总数除以真实值的总数，再乘 100。"""
    return abs(actual - predicted) / actual * 100


print("假设实际 100 人感染，照公式 9 打分")
for predicted in (100, 98, 50, 0):
    print(f"  预测 {predicted:>3} 人，得 {paper_accuracy(100, predicted):.0f} 分")

with open(Path(__file__).with_name("table1.csv"), encoding="utf-8", newline="") as f:
    rows = list(csv.DictReader(f))
half = 0.000005  # 表里保留五位小数，舍入最多差这么多
square = below = equal = 0
print("\n论文表 1")
for r in rows:
    mse, mae, rmse = (float(r[k]) for k in ("MSE", "MAE", "RMSE"))
    ok = (rmse - half) ** 2 <= mse + half and (rmse + half) ** 2 >= mse - half
    square += ok
    below += rmse < mae
    equal += rmse == mae
    ratio = max(mse / rmse ** 2, rmse ** 2 / mse)
    print(f"  {r['model']:<8} {r['country']}  RMSE 的平方 {rmse ** 2:.7f}，MSE {mse:.5f}，相差 {ratio:,.1f} 倍，MAE {mae:.5f}，RMSE {rmse:.5f}")
print(f"\n{len(rows)} 行里，RMSE 的平方等于 MSE 的 {square} 行，RMSE 小于 MAE 的 {below} 行，两者相等的 {equal} 行")
