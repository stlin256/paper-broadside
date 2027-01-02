"""只用论文印出来的数字，检查「源数据集大小」和「迁移效果」有没有关系。

对象：arXiv 2412.20172v1 表 4（第 10 页，测试集 AUC×100）和表 2（第 7 页，各方法的加权 Kendall 系数）。
运行：python3 check.py > check.txt    只需 Python 3 标准库，约 10 秒，不联网。
"""
import itertools
import random

TARGETS = "Blood Breast Derma OCT OrganA OrganC OrganS Path Pneumonia Retina Tissue".split()

# 训练图片数。12 个单一数据集取自 MedMNIST 官方 info.py（v3.0.2，提交 3bb56be）。
# ImageNet 为 ILSVRC-2012 训练集，RadImageNet 为其 README 所写的 135 万张。
# MedMNIST 一行是「去掉目标数据集后合并其余 11 个」，图片数随目标变化，见 size()。
SIZE = {
    "Breast": 546, "Retina": 1080, "Pneumonia": 4708, "Derma": 7007, "Blood": 11959, "OrganC": 12975,
    "OrganS": 13932, "OrganA": 34561, "Chest": 78468, "Path": 89996, "OCT": 97477, "Tissue": 165466,
    "ImageNet": 1281167, "RadImageNet": 1350000,
}
SINGLE = list(SIZE)[:12]

# 表 4，由论文 LaTeX 源文件自动转写。None 表示论文留空（源和目标相同）。
TABLE4 = {
    "ImageNet": [99.85, 88.51, 89.46, 92.58, 99.04, 98.09, 95.58, 98.97, 98.35, 86.41, 84.49],
    "RadImageNet": [99.56, 83.50, 87.35, 96.93, 98.84, 98.12, 95.38, 98.55, 98.24, 78.39, 82.94],
    "MedMNIST": [99.72, 85.28, 88.34, 95.19, 98.45, 98.34, 95.05, 98.28, 98.45, 80.04, 84.06],
    "Blood": [None, 76.42, 85.14, 89.63, 98.59, 98.06, 95.10, 96.66, 87.48, 69.15, 79.53],
    "Breast": [99.29, None, 86.25, 88.38, 98.62, 98.35, 95.46, 96.50, 93.23, 70.44, 80.10],
    "Chest": [99.38, 86.49, 87.57, 94.22, 98.35, 98.23, 95.65, 96.98, 93.25, 78.61, 80.93],
    "Derma": [99.18, 85.55, None, 87.25, 98.58, 98.20, 95.27, 97.66, 85.42, 71.12, 80.96],
    "OCT": [98.90, 83.21, 87.92, None, 98.32, 98.00, 94.40, 97.97, 93.89, 69.93, 80.42],
    "OrganA": [99.47, 79.89, 85.71, 95.91, None, 98.76, 95.72, 97.48, 93.25, 66.21, 80.57],
    "OrganC": [99.37, 84.54, 84.96, 93.28, 98.18, None, 96.18, 95.64, 88.49, 70.35, 79.99],
    "OrganS": [98.95, 80.47, 84.40, 86.91, 98.67, 98.09, None, 94.32, 88.73, 71.45, 76.52],
    "Path": [99.57, 86.70, 86.78, 91.79, 98.11, 97.32, 95.11, None, 93.07, 72.85, 79.98],
    "Pneumonia": [99.23, 79.80, 85.22, 89.42, 98.28, 97.80, 95.12, 94.98, None, 69.27, 77.76],
    "Retina": [99.19, 80.58, 86.03, 87.60, 98.51, 98.06, 95.71, 97.06, 89.90, None, 79.02],
    "Tissue": [99.44, 83.46, 88.07, 93.20, 98.80, 98.28, 96.21, 98.75, 92.94, 78.05, None],
}
# 表 2，论文自己报告的加权 Kendall 系数。SFDA 有两格论文没有给数（它在这两个二分类任务上给所有源打了同样的分）。
TABLE2 = {
    "LogME": [0.11, 0.22, 0.52, 0.26, 0.26, 0.47, 0.12, 0.51, 0.31, 0.33, 0.58],
    "PARC": [0.30, 0.20, 0.34, 0.34, 0.27, 0.50, 0.17, 0.54, 0.12, 0.50, -0.01],
    "SFDA": [0.30, None, -0.27, 0.19, -0.00, 0.43, 0.66, 0.38, None, 0.27, 0.46],
    "NCTI": [0.07, -0.15, 0.19, 0.27, -0.26, 0.46, 0.31, 0.40, -0.37, 0.47, 0.62],
    "LEEP": [0.48, 0.26, 0.23, 0.52, 0.18, 0.40, 0.24, 0.56, 0.22, 0.34, 0.42],
    "NLEEP": [0.75, 0.21, 0.44, 0.23, 0.32, 0.47, 0.10, 0.57, 0.31, 0.55, 0.58],
    "论文新方法": [0.78, 0.44, 0.70, 0.45, 0.57, 0.11, 0.22, 0.62, 0.61, 0.60, 0.65],
}


def size(source, target):
    return sum(SIZE[s] for s in SINGLE if s != target) if source == "MedMNIST" else SIZE[source]


def column(target, sources=None):
    """某个目标任务的 (图片数, AUC, 源名)，按图片数从少到多。"""
    j = TARGETS.index(target)
    rows = [(size(s, target), TABLE4[s][j], s) for s in (sources or TABLE4) if TABLE4[s][j] is not None]
    return sorted(rows)


def sign(v):
    return (v > 0) - (v < 0)


def weighted_tau(x, y):
    """加权 Kendall 系数，与 scipy.stats.weightedtau 默认设置相同（双曲权重，按 x 和按 y 排名各算一次取平均）。"""
    n = len(x)

    def one(p, q):
        order = sorted(range(n), key=lambda i: (p[i], q[i]), reverse=True)
        rank = {i: k for k, i in enumerate(order)}
        num = dx = dy = 0.0
        for i, j in itertools.combinations(range(n), 2):
            w = 1 / (1 + rank[i]) + 1 / (1 + rank[j])
            a, b = sign(x[i] - x[j]), sign(y[i] - y[j])
            num, dx, dy = num + w * a * b, dx + w * a * a, dy + w * b * b
        return num / (dx * dy) ** 0.5

    return (one(x, y) + one(y, x)) / 2


def taus(sources=None):
    return [weighted_tau([r[0] for r in c], [r[1] for r in c]) for c in (column(t, sources) for t in TARGETS)]


def mean(v):
    v = [x for x in v if x is not None]
    return sum(v) / len(v)


def permutation(sources, draws, seed=20261230):
    """把「数据集大小」随机重新分给各个源（所有目标共用同一次打乱），看平均系数能有多大。"""
    rng, names = random.Random(seed), list(sources)
    cols = [[(names.index(r[2]), r[1]) for r in column(t, names)] for t in TARGETS]
    base = sorted(names, key=lambda s: size(s, None))
    level = [base.index(s) for s in names]
    score = lambda lv: mean([weighted_tau([lv[i] for i, _ in c], [y for _, y in c]) for c in cols])
    real, null = score(level), []
    for _ in range(draws):
        rng.shuffle(level)
        null.append(score(level))
    null.sort()
    hits = sum(v >= real - 1e-12 for v in null)
    return real, null[int(draws * 0.025)], null[int(draws * 0.975)], (hits + 1) / (draws + 1)


print("一、读者动手核对的那一列：Tissue（11 个系数从小到大排，它正好在中间）")
c = column("Tissue")
for n, y, s in c:
    print(f"   {s:12s} {n:>9,d} 张   {y:.2f}")
print(f"   图少的 7 个平均 {mean([r[1] for r in c[:7]]):.2f}，图多的 7 个平均 {mean([r[1] for r in c[7:]]):.2f}\n")

print("二、11 个目标全部照做")
T = taus()
print(f"   {'目标':10s} 图少的7个  图多的7个  谁高    加权Kendall   两两比较时图多的一方赢")
halves = wins = ties = pairs = 0
for t, tau in zip(TARGETS, T):
    c = column(t)
    a, b = mean([r[1] for r in c[:7]]), mean([r[1] for r in c[7:]])
    w = sum(q[1] > p[1] for p, q in itertools.combinations(c, 2))
    e = sum(q[1] == p[1] for p, q in itertools.combinations(c, 2))
    halves, wins, ties, pairs = halves + (b > a), wins + w, ties + e, pairs + 91
    print(f"   {t:10s}  {a:7.2f}   {b:7.2f}   {'图多' if b > a else '图少'}     {tau:+.3f}        {w}/91" + (f"（平 {e}）" if e else ""))
print(f"   图多的一半更高：{halves}/11。系数为正：{sum(v > 0 for v in T)}/11。平均系数 {mean(T):.3f}")
print(f"   任取两个源来比，图多的一方赢 {wins}/{pairs}（{100 * wins / pairs:.1f}%），平 {ties}\n")

print("三、和论文表 2 的各方法比平均系数（同一个指标、同一批目标）")
rows = [(mean(v), k, sum(1 for x in v if x is not None)) for k, v in TABLE2.items()] + [(mean(T), "只看图片数", 11)]
for m, k, n in sorted(rows, reverse=True):
    print(f"   {m:.3f}  {k}" + ("" if n == 11 else f"（只有 {n} 格有数；缺的两格按 0 算则为 {m * n / 11:.3f}）"))
print(f"   逐个目标看，论文新方法高于只看图片数：{sum(a > b for a, b in zip(TABLE2['论文新方法'], T))}/11\n")

print("四、换条件再算")
big = ["ImageNet", "RadImageNet", "MedMNIST"]
S = taus(SINGLE)
print(f"   只留 12 个单一 MedMNIST 数据集：平均 {mean(S):.3f}，为正 {sum(v > 0 for v in S)}/11")
for drop in (["ImageNet"], ["RadImageNet"], ["MedMNIST"], big[:2]):
    v = taus([s for s in TABLE4 if s not in drop])
    print(f"   去掉 {'、'.join(drop)}：平均 {mean(v):.3f}，为正 {sum(x > 0 for x in v)}/11")
loo = [mean(taus([s for s in TABLE4 if s != d])) for d in TABLE4]
print(f"   逐个去掉一个源：平均系数在 {min(loo):.3f} 到 {max(loo):.3f} 之间")
SIZE["RadImageNet"], keep = 1200000, SIZE["RadImageNet"]
print(f"   若 RadImageNet 实际用图少于 ImageNet（两者对调）：平均 {mean(taus()):.3f}")
SIZE["RadImageNet"] = keep
for label, names in (("全部 15 个源", list(TABLE4)), ("12 个单一数据集", SINGLE)):
    r, lo, hi, p = permutation(names, 5000)
    print(f"   随机打乱大小 5000 次，{label}：实际 {r:.3f}，打乱后 95% 落在 {lo:.3f} 到 {hi:.3f}，单侧 p={p:.4f}")
print()

print("五、论文举的例子（Breast 546 张，OrganS 13,932 张）")
w = [t for t, a, b in zip(TARGETS, TABLE4["Breast"], TABLE4["OrganS"]) if a is not None and b is not None and a > b]
print(f"   Breast 高于 OrganS 的目标：{len(w)}/9（{'、'.join(w)}）。论文写 7/9，属实。")
