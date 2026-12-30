"""最小样例：按 π0 论文 v1–v3 的文字实现流匹配采样，与按 v4 文字及 openpi 约定的实现对比。

取一维动作 A = 1.0，噪声 ε = 0.0，步长 |δ| = 0.1，共 10 步，假设模型完美拟合目标向量场。
所有轨迹都从噪声出发连续更新 x（每步 x ← x + δ·u），末值取自连续更新结果，
不使用解析式回填；analytic 列只作为对照参考。
"""
import csv

A, EPS, DELTA, STEPS = 1.0, 0.0, 0.1, 10


def paper_path(u_sign):
    """论文约定：路径 A^τ = τA + (1−τ)ε，τ=0 是噪声、τ=1 是动作；前向 Euler δ=+0.1。

    u_sign = +1 → 目标 u = A − ε（v4 文字）；u_sign = −1 → 目标 u = ε − A（v1–v3 文字）。
    """
    x, tau, path = EPS, 0.0, []
    for _ in range(STEPS):
        path.append((tau, x, tau * A + (1 - tau) * EPS))
        u = u_sign * (A - EPS)
        x = x + DELTA * u
        tau += DELTA
    path.append((tau, x, tau * A + (1 - tau) * EPS))
    return path


def openpi_path(u_sign):
    """openpi 约定：x_t = t·ε + (1−t)A，t=1 是噪声、t=0 是动作；dt = −1/num_steps。

    从 x_1 = ε 出发连续更新 x ← x + dt·u_t；u_sign = +1 → u_t = ε − A（官方实现），
    u_sign = −1 → u_t = A − ε（把更新方向取反的对照）。
    """
    dt = -DELTA
    x, t, path = EPS, 1.0, []
    for _ in range(STEPS):
        path.append((t, x, t * EPS + (1 - t) * A))
        u = u_sign * (EPS - A)
        x = x + dt * u
        t = t + dt
    path.append((t, x, t * EPS + (1 - t) * A))
    return path


CASES = [
    ("论文 v1–v3 文字", lambda: paper_path(-1)),
    ("论文 v4 文字", lambda: paper_path(+1)),
    ("openpi 约定", lambda: openpi_path(+1)),
    ("openpi 约定·更新取反", lambda: openpi_path(-1)),
]

rows = []
for name, fn in CASES:
    p = fn()
    for i, (t, x, analytic) in enumerate(p):
        rows.append(dict(impl=name, step=i, t=round(t, 4), value=round(x, 6), analytic=round(analytic, 6)))
    print(f"{name}: 末值 {p[-1][1]:.4f}  (目标动作 A = {A})")

with open("pi0_sign_check.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["impl", "step", "t", "value", "analytic"])
    w.writeheader()
    w.writerows(rows)
print("wrote pi0_sign_check.csv")
