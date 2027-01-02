"""复算 Kingma & Ba (2015) §2.1 的 effective-stepsize 上界。

只用论文算法 1 的定义（ε=0、含 bias correction），不改任何一步。
输出：给定 (β1, β2, 梯度序列) 的 |Δt|/α 序列，与论文声称的上界对比。
"""
from fractions import Fraction as F
import math


def adam_stepsize_ratios(grads, b1, b2, eps=0.0):
    """返回 (|Δt|/α) 列表。grads 为标量梯度序列。"""
    m = v = 0.0
    out = []
    for t, g in enumerate(grads, start=1):
        m = b1 * m + (1 - b1) * g
        v = b2 * v + (1 - b2) * g * g
        mh = m / (1 - b1 ** t)
        vh = v / (1 - b2 ** t)
        out.append(abs(mh) / (math.sqrt(vh) + eps))
    return out


def optimal_grads(t, b1, b2):
    """t 步内最大化 |Δt|/α 的梯度序列（由柯西不等式取等给出）：g_i ∝ w_i/z_i。"""
    S1 = sum(b1 ** (t - i) for i in range(1, t + 1))
    S2 = sum(b2 ** (t - i) for i in range(1, t + 1))
    g = []
    for i in range(1, t + 1):
        w = b1 ** (t - i) / S1
        z = b2 ** (t - i) / S2
        g.append(w / z)
    return g


def sup_formula(t, b1, b2):
    """sup over g of |Δt|/α = sqrt( Σ_i w_i²/z_i )，w_i=β1^{t-i}/S1, z_i=β2^{t-i}/S2。"""
    S1 = sum(b1 ** (t - i) for i in range(1, t + 1))
    S2 = sum(b2 ** (t - i) for i in range(1, t + 1))
    tot = sum((b1 ** (t - i) / S1) ** 2 / (b2 ** (t - i) / S2) for i in range(1, t + 1))
    return math.sqrt(tot)


def paper_bound(b1, b2):
    """论文 §2.1：Case A (1-β1) > √(1-β2) → α(1-β1)/√(1-β2)；否则 → α。"""
    if (1 - b1) > math.sqrt(1 - b2):
        return (1 - b1) / math.sqrt(1 - b2), "A"
    return 1.0, "B"


def report(name, b1, b2, t):
    bound, case = paper_bound(b1, b2)
    g = optimal_grads(t, b1, b2)
    ratios = adam_stepsize_ratios(g, b1, b2)
    ratio = ratios[-1]
    print(f"\n== {name}: β1={b1} β2={b2} t={t} → 论文 Case {case}, 上界 |Δt|/α ≤ {bound:.6f}")
    print(f"   最优梯度序列 g = {[round(x,6) for x in g]}")
    print(f"   实测 |Δt|/α = {ratio:.8f}   (解析 sup 公式 = {sup_formula(t,b1,b2):.8f})")
    print(f"   是否越界: {'是 ✔ 反例' if ratio > bound + 1e-12 else '否'}"
          f"  超出幅度 {ratio/bound - 1:+.4%}")
    return ratio, bound


if __name__ == "__main__":
    print("Python 复算：Adam §2.1 effective stepsize 上界")
    # 反例 1：Case B 边界 (1-β1)=√(1-β2)=0.1，两步精确有理反例
    b1, b2 = 0.9, 0.99
    g = [F(10, 11), F(1)]
    ratios = adam_stepsize_ratios([float(x) for x in g], b1, b2)
    exact = math.sqrt(float(F(3980, 3971)))
    print(f"\n== 反例1（精确有理）: β1=0.9 β2=0.99, g=[10/11, 1]")
    print(f"   精确 |Δ2|/α = sqrt(3980/3971) = {exact:.10f}")
    print(f"   浮点复算 |Δ2|/α = {ratios[-1]:.10f}")
    print(f"   论文 Case B 上界 = 1 → 越界 {(ratios[-1]-1)*100:+.4f}%")

    report("反例2 Case A", 0.9, 0.999, 200)
    report("反例3 Case B 内部", 0.9, 0.98, 300)
    report("对照1 常数梯度", 0.9, 0.999, 5)
