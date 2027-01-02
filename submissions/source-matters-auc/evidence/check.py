"""普通 AUC 和「两列混算」差在哪里，作者存下来的结果用的是哪一种。

对象：arXiv 2403.04484v2 与作者仓库 DovileDo/source-matters（提交 d0f7547，MIT 许可）。
取回固定版本后运行（只需 Python 3 标准库，只读 notebook 里存好的输出，不执行其中代码）：
    git clone https://github.com/DovileDo/source-matters.git repo
    git -C repo checkout d0f7547afbd0573a8e6c37c82a16ee47ab30f09c
    python3 check.py repo/statistical_tests.ipynb > check.txt
"""
import json
import re
import sys


def auc(pos, neg):
    """正例得分高于负例的比例，持平算半个。这就是 ROC 曲线下面积。"""
    s = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return s / (len(pos) * len(neg))


def both(no, yes):
    """no、yes 是没病、有病图片的「有病概率」。返回（普通 AUC，按公开代码把两列混在一起的 AUC）。"""
    r = lambda v: round(v, 9)
    right = [r(1 - p) for p in no] + [r(p) for p in yes]  # 正确类别那一列
    wrong = [r(p) for p in no] + [r(1 - p) for p in yes]  # 错误类别那一列
    return auc(yes, no), auc(right, wrong)


print("一、最小例子：2 张没病（有病概率 0.1、0.2），2 张有病（0.3、0.4）")
a, b = both([0.1, 0.2], [0.3, 0.4])
print(f"   普通 AUC {a:.2f}；两列混算 {b:.2f}（16 对里赢 {16 * b:.0f} 对）\n")

print("二、按论文肺部肿块测试集的张数（52 张没病，31 张有病）构造的例子")
for name, no, yes in (
    ("对照：每张都判得又对又有把握", [0.02] * 52, [0.98] * 31),
    ("所有图打同一个分，等于没有判断力", [0.27] * 52, [0.27] * 31),
    ("排序全对，但所有图的有病概率都低于 0.5", [0.10] * 52, [0.40] * 31),
    ("排序全反，且所有图的有病概率都低于 0.5", [0.40] * 52, [0.10] * 31),
):
    a, b = both(no, yes)
    print(f"   普通 {a:.4f}   混算 {b:.4f}   {name}")
print("   两类各 200 张时：")
for name, no, yes in (("所有图打同一个分", [0.4] * 200, [0.4] * 200), ("排序全对，但都低于 0.5", [0.1] * 200, [0.4] * 200)):
    a, b = both(no, yes)
    print(f"   普通 {a:.4f}   混算 {b:.4f}   {name}")
print()

if len(sys.argv) > 1:
    print("三、作者 notebook 里存下的逐次结果用的是哪一种")
    print("   AUC 总等于「赢的对数（持平算半对）÷ 总对数」，所以乘以 2×总对数必为整数。")
    mass, gender = [], []
    for cell in json.load(open(sys.argv[1], encoding="utf-8"))["cells"]:
        src = "".join(cell["source"]).strip()
        for out in cell.get("outputs", []):
            text = "".join(out.get("text", []) or out.get("data", {}).get("text/plain", []))
            if src == "new_df":
                mass += [float(v) for v in re.findall(r"^\d+\s+\S+\s+\d\s+images\S*\s+([\d.]+)$", text, re.M)]
            elif src.startswith("stat_test"):
                (gender if "'F_" in src else mass).extend(float(v) for v in re.findall(r"^\d+\s+([\d.]+)$", text, re.M))
    mass, gender = list(dict.fromkeys(mass)), list(dict.fromkeys(gender))  # 同一个值在两处输出里出现时只算一次
    for name, vals, std, mix in (("肺部肿块", mass, (31, 52), (83, 83)), ("性别实验", gender, (200, 200), (400, 400))):
        for label, (p, n) in (("普通", std), ("混算", mix)):
            k = 2 * p * n
            off = [abs(v / 100 * k - round(v / 100 * k)) for v in vals]
            tol = k * 1.3e-7  # 结果按单精度浮点算出，相对误差约 1e-7；百分数印到小数点后 6 位
            print(f"   {name} {len(vals)} 个不同的值，{label}：乘以 2×{p}×{n}={k}，{sum(o <= tol for o in off)} 个是整数（容差 {tol:.4f}，最大偏离 {max(off):.4f}；随便一个数碰巧落进容差的机会 {200 * tol:.1f}%）")
    v = mass[0]
    print(f"   例：{v:.6f}% × 3224 = {v * 32.24:.4f}；× 13778 = {v * 137.78:.4f}")
    print("   性别实验的 2×400×400 是 2×200×200 的 4 倍，混算的结果碰巧也对上普通算法的机会约四分之一。")
