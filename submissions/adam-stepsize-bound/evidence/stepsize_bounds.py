"""Adam §2.1 effective-stepsize 上界：闭式推导 + 数值复算 + 案例扫描。

推导（自写，未抄论文）：
  m̂_t = Σ_i w_i g_i ,  w_i = β1^{t-i}/S1 ,  S1 = Σ_i β1^{t-i}
  v̂_t = Σ_i z_i g_i²,  z_i = β2^{t-i}/S2 ,  S2 = Σ_i β2^{t-i}
  |Δ_t|/α = |Σ w_i g_i| / sqrt(Σ z_i g_i²) ≤ sqrt(Σ w_i²/z_i)   (柯西不等式，取等条件 g_i ∝ w_i/z_i)
  故 sup_{g} |Δ_t|/α = sqrt( Σ_{k=0}^{t-1} (β1²/β2)^k · S2/S1² )，
  t→∞ 时（β1²<β2）= sqrt( (1-β1)²β2 / ((1-β2)(β2-β1²)) )。
论文 §2.1 声称：Case A（(1-β1) > √(1-β2)）上界 α(1-β1)/√(1-β2)；否则上界 α。
"""
import json
import math
from fractions import Fraction as F

OUT = {}


def adam_ratios(grads, b1, b2, eps=0.0):
    m = v = 0.0
    out = []
    for t, g in enumerate(grads, start=1):
        m = b1 * m + (1 - b1) * g
        v = b2 * v + (1 - b2) * g * g
        mh = m / (1 - b1 ** t)
        vh = v / (1 - b2 ** t)
        if vh == 0.0:          # 梯度为 0：参数步长为 0（论文 ε=0 时的 0/0 约定）
            out.append(0.0)
        else:
            out.append(abs(mh) / (math.sqrt(vh) + eps))
    return out


def weights(t, b1, b2):
    S1 = sum(b1 ** (t - i) for i in range(1, t + 1))
    S2 = sum(b2 ** (t - i) for i in range(1, t + 1))
    w = [b1 ** (t - i) / S1 for i in range(1, t + 1)]
    z = [b2 ** (t - i) / S2 for i in range(1, t + 1)]
    return w, z


def sup_value(t, b1, b2):
    w, z = weights(t, b1, b2)
    return math.sqrt(sum(wi * wi / zi for wi, zi in zip(w, z)))


def optimal_grads(t, b1, b2):
    w, z = weights(t, b1, b2)
    return [wi / zi for wi, zi in zip(w, z)]


def asymptotic_sup(b1, b2):
    """t→∞ 的上确界（β1²<β2 时有限）。"""
    r = b1 * b1 / b2
    if r >= 1:
        return float("inf")
    return math.sqrt((1 - b1) ** 2 * b2 / ((1 - b2) * (b2 - b1 * b1)))


def paper_bound(b1, b2):
    if (1 - b1) > math.sqrt(1 - b2):
        return (1 - b1) / math.sqrt(1 - b2), "A"
    return 1.0, "B"


def case(name, b1, b2, t, grads=None, eps=0.0):
    bound, cse = paper_bound(b1, b2)
    g = grads if grads is not None else optimal_grads(t, b1, b2)
    ratios = adam_ratios([float(x) for x in g], b1, b2, eps)
    ratio = ratios[-1]
    sup = sup_value(t, b1, b2)
    rec = {
        "name": name,
        "beta1": b1,
        "beta2": b2,
        "steps": t,
        "paper_case": cse,
        "paper_bound_ratio": bound,
        "gradients": [float(x) for x in g][:6],
        "measured_ratio_at_t": ratio,
        "closed_form_sup_at_t": sup,
        "max_ratio_over_steps": max(ratios),
        "step_of_max": ratios.index(max(ratios)) + 1,
        "violates_paper_bound": ratio > bound * (1 + 1e-12),
        "excess_over_bound": ratio / bound - 1,
    }
    OUT["cases"].append(rec)
    return rec


OUT = {"cases": []}

# 反例 1：Case B 边界 (1-β1)=√(1-β2)=0.1，两步精确有理反例 g=[10/11, 1]
r1 = case("counterexample-1-caseB-boundary", 0.9, 0.99, 2,
          grads=[F(10, 11), F(1)])
r1["exact_ratio"] = "sqrt(3980/3971)"
r1["exact_ratio_value"] = math.sqrt(float(F(3980, 3971)))

# 反例 2：Case A（β2=0.999），论文上界 3.1623α，找首次越界步数
b1, b2 = 0.9, 0.999
bound, _ = paper_bound(b1, b2)
first = None
for t in range(2, 4000):
    g = optimal_grads(t, b1, b2)
    val = adam_ratios([float(x) for x in g], b1, b2)[-1]
    if val > bound:
        first = (t, val)
        break
r2 = case("counterexample-2-caseA", b1, b2, first[0])
r2["first_violating_step"] = {"steps": first[0], "ratio": first[1]}

# 反例 3：Case B 内部（β2=0.98），越界幅度大
r3 = case("counterexample-3-caseB-interior", 0.9, 0.98, 300)

# 对照 A：论文描述的最稀疏情形（除当前步外梯度全为 0）——论文第一个上界在此成立
sparse = [0.0] * 49 + [1.0]
case("control-sparse", 0.9, 0.999, 50, grads=sparse)

# 对照 B：常数梯度 —— |Δt|/α = 1，落在论文上界上
case("control-constant-gradient", 0.9, 0.999, 5, grads=[1.0] * 5)

# 对照 C：随机梯度（固定种子）——多数情形下不越界
import random
random.seed(0)
case("control-random", 0.9, 0.999, 200, grads=[random.gauss(0, 1) for _ in range(200)])

# 渐近上确界扫描
scan = []
for b2 in [0.9, 0.95, 0.98, 0.99, 0.999, 0.9999]:
    for b1 in [0.9, 0.95, 0.99]:
        bound, cse = paper_bound(b1, b2)
        a = asymptotic_sup(b1, b2)
        scan.append({
            "beta1": b1, "beta2": b2, "paper_case": cse,
            "paper_bound_ratio": bound,
            "asymptotic_sup_ratio": a,
            "asymptotic_violates": (a > bound * (1 + 1e-12)) if math.isfinite(a) else True,
        })
OUT["asymptotic_scan"] = scan

# ε>0 敏感性：反例 3 在不同 eps 下的比值（梯度尺度归一为 1）
eps_scan = []
g = [float(x) / max(float(x) for x in optimal_grads(300, 0.9, 0.98)) for x in optimal_grads(300, 0.9, 0.98)]
for eps in [0.0, 1e-8, 1e-6, 1e-4, 1e-3, 1e-2]:
    ratios = adam_ratios(g, 0.9, 0.98, eps)
    eps_scan.append({"eps": eps, "ratio_at_t300": ratios[-1], "violates": ratios[-1] > 1})
OUT["eps_sensitivity"] = eps_scan

with open("bounds-results.json", "w") as f:
    json.dump(OUT, f, indent=2, ensure_ascii=False)

for c in OUT["cases"]:
    print(f"{c['name']:36s} β1={c['beta1']} β2={c['beta2']} t={c['steps']:5d} "
          f"case={c['paper_case']} 上界={c['paper_bound_ratio']:.6f} 实测={c['measured_ratio_at_t']:.8f} "
          f"越界={c['violates_paper_bound']}")
print()
for s in OUT["asymptotic_scan"]:
    print(f"β1={s['beta1']} β2={s['beta2']} case {s['paper_case']} 论文上界={s['paper_bound_ratio']:.6f} "
          f"渐近sup={s['asymptotic_sup_ratio']:.6f} 越界={s['asymptotic_violates']}")
print()
print("eps 敏感性:", json.dumps(OUT["eps_sensitivity"], ensure_ascii=False))
