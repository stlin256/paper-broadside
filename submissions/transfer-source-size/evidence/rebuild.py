"""正常对照：从作者公开的训练记录重建论文表 4 和表 2，确认 check.py 用的数字和算法都没问题。

先取回作者仓库的固定版本（MIT 许可，约 18 MB），再把目录传进来：
    git clone https://github.com/DovileDo/transferability-in-medical-imaging.git repo
    git -C repo checkout b9a0a7e0ffbf72da3d733100b07881877f324cf8
    python3 rebuild.py repo > rebuild.txt
只读 CSV，不执行作者的代码。只需 Python 3 标准库，约 10 秒。
"""
import contextlib
import csv
import io
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import check  # 复用同一份数据和同一个加权 Kendall 函数

root = sys.argv[1]
FLAG = {s.lower() + ("" if s in ("ImageNet", "RadImageNet", "MedMNIST") else "mnist"): s for s in check.TABLE4}


def number(text):
    try:
        return float(text)
    except ValueError:
        return math.nan


# 表 4：每个（源，目标）取验证损失最低的那次训练，看它的测试集 AUC（论文 4.2 节的选法）
auc, runs = {}, 0
for t in check.TARGETS:
    best = {}
    with open(os.path.join(root, "finetuned_AUCs", f"fined_{t.lower()}.csv"), newline="") as f:
        for r in csv.DictReader(f):
            runs += 1
            loss, src = number(r["val_loss"]), FLAG.get(r["source_flag"])
            if src and not math.isnan(loss) and (src not in best or loss < best[src][0]):
                best[src] = (loss, number(r["test_auc"]))
    for s, (_, v) in best.items():
        if s != t:
            auc[s, t] = v
print(f"读入训练记录 {runs:,} 条")
cells = [(s, t, check.TABLE4[s][j]) for s in check.TABLE4 for j, t in enumerate(check.TARGETS) if check.TABLE4[s][j] is not None]
bad = [(s, t, p, 100 * auc[s, t]) for s, t, p in cells if abs(p - 100 * auc[s, t]) > 0.005 + 1e-9]
print(f"表 4：对上 {len(cells) - len(bad)}/{len(cells)} 格", bad or "")


# 表 2：用作者公开的各方法得分和上面的 AUC 重算加权 Kendall 系数
def scores(name):
    with open(os.path.join(root, "results", f"{name}_dataset.csv"), newline="") as f:
        return {(FLAG[r["source"]], t): number(r[t.lower() + "mnist"]) for r in csv.DictReader(f) if r["source"] in FLAG for t in check.TARGETS}


def norm(sc):
    out = {}
    for t in check.TARGETS:
        v = {k: x for k, x in sc.items() if k[1] == t and not math.isnan(x)}
        lo, hi = min(v.values()), max(v.values())
        out.update({k: (x - lo) / (hi - lo) for k, x in v.items()})
    return out


method = {k: scores(k.lower()) for k in ("LogME", "PARC", "SFDA", "NCTI", "LEEP", "NLEEP")}
lp, fu = norm(scores("lp")), norm(scores("fu"))
method["论文新方法"] = {k: lp[k] * fu[k] for k in lp if k in fu}


def tau(sc, t):
    k = [s for s in check.TABLE4 if (s, t) in auc and not math.isnan(sc.get((s, t), math.nan))]
    x, y = [sc[s, t] for s in k], [auc[s, t] for s in k]
    return None if len(set(x)) == 1 else check.weighted_tau(x, y)


ok = n = 0
exact = {}
for m, printed in check.TABLE2.items():
    mine = exact[m] = [tau(method[m], t) for t in check.TARGETS]
    for t, p, v in zip(check.TARGETS, printed, mine):
        if p is None:
            continue
        n += 1
        ok += abs(p - v) <= 0.005 + 1e-9
        if abs(p - v) > 0.005 + 1e-9:
            print("   不符", m, t, "论文", p, "重算", round(v, 4))
print(f"表 2：对上 {ok}/{n} 格")

print("\n用未四舍五入的 AUC 再算平均系数")
size_tau = []
for t in check.TARGETS:
    k = [s for s in check.TABLE4 if (s, t) in auc]
    size_tau.append(check.weighted_tau([check.size(s, t) for s in k], [auc[s, t] for s in k]))
for m, v in sorted([(check.mean(v), m) for m, v in exact.items()] + [(check.mean(size_tau), "只看图片数")], reverse=True):
    print(f"   {m:.3f}  {v}")
print("   只看图片数，逐个目标：" + "，".join(f"{t} {v:+.3f}" for t, v in zip(check.TARGETS, size_tau)))
