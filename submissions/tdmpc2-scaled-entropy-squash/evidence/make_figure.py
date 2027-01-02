#!/usr/bin/env python3
"""Generate clean comparison chart for TD-MPC2 scaled_entropy vs squashed entropy.

Outputs evidence/entropy_cancellation.png (original data & chart, CC BY 4.0)
and prints exact figure-percentage bounding box coordinates for excerpt markup.

License: MITNC-1.0 (No Claude)
"""

from __future__ import annotations

import math as pymath
import pathlib
import sys
import numpy as np
import torch
import torch.nn.functional as F
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def setup_fonts():
    plt.rcParams["font.sans-serif"] = [
        "Microsoft YaHei",
        "SimHei",
        "Noto Sans CJK SC",
        "DejaVu Sans",
    ]
    plt.rcParams["axes.unicode_minus"] = False


def eval_curve(mu_grid: np.ndarray):
    """Run exact tdmpc2/common/math.py + world_model.py:168-184 in float32."""
    ent_vals, code_vals, ent_grads, code_grads = [], [], [], []
    for mv in mu_grid:
        mu = torch.tensor([[float(mv)]], dtype=torch.float32, requires_grad=True)
        ls = torch.tensor([[0.0]], dtype=torch.float32)
        ep = torch.tensor([[0.0]], dtype=torch.float32)

        l0 = (-0.5 * ep.pow(2) - ls - 0.9189385175704956).sum(-1, keepdim=True)
        scaled_lp = l0 * 1
        act = mu + ep * ls.exp()
        pi = torch.tanh(act)
        l1 = l0 - torch.log(F.relu(1 - pi.pow(2)) + 1e-6).sum(-1, keepdim=True)

        ent = -l1
        ent_scale = scaled_lp / (l1 + 1e-8)
        scaled_ent = -l1 * ent_scale

        (g_ent,) = torch.autograd.grad(ent, (mu,), retain_graph=True)
        (g_code,) = torch.autograd.grad(scaled_ent, (mu,), retain_graph=True)

        ent_vals.append(ent.item())
        code_vals.append(scaled_ent.item())
        ent_grads.append(g_ent.item())
        code_grads.append(g_code.item())
    return (
        np.array(ent_vals),
        np.array(code_vals),
        np.array(ent_grads),
        np.array(code_grads),
    )


def main():
    setup_fonts()
    # Grid avoiding exact pole while sampling densely near mu=1.033443
    mu_dense = np.unique(
        np.concatenate(
            [
                np.linspace(0.0, 0.98, 100),
                np.linspace(0.98, 1.08, 60),
                np.array([1.033443, 2.0, 3.0, 4.0]),
                np.linspace(1.08, 4.0, 140),
            ]
        )
    )
    ent_v, code_v, ent_g, code_g = eval_curve(mu_dense)

    target_sech2 = pymath.exp(-0.9189385175704956 + 1e-8) - 1e-6
    u_pole = pymath.atanh(pymath.sqrt(1.0 - target_sech2))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.5), dpi=180)
    fig.patch.set_facecolor("#ffffff")

    c_true = "#1d4ed8"  # blue: squashed entropy info["entropy"] / pre-refactor
    c_code = "#ea580c"  # orange-red: info["scaled_entropy"] @ 332f19e4
    c_pole = "#6b7280"  # slate gray

    # Left panel: entropy values
    ax1.plot(mu_dense, ent_v, color=c_true, lw=2.3, label='真实压缩熵 info["entropy"]（旧版 fb07cda 同）')
    ax1.plot(mu_dense, code_v, color=c_code, lw=2.3, ls="--", label='实际优化项 info["scaled_entropy"]（332f19e）')
    ax1.axvline(u_pole, color=c_pole, ls=":", lw=1.2)
    ax1.text(u_pole + 0.06, -3.55, f"极点 μ*≈{u_pole:.3f}\n(L1+1e-8=0)", fontsize=8.3, color="#374151")

    # Control and counterexample markers
    ax1.scatter([0.0], [0.918939], color="#059669", s=46, zorder=5)
    ax1.annotate("正常对照 μ=0\n两者均为 +0.919", xy=(0.0, 0.919), xytext=(0.18, 1.58),
                 fontsize=8.3, color="#065f46",
                 arrowprops=dict(arrowstyle="->", color="#059669", lw=1.0))

    ax1.scatter([2.0, 2.0], [-1.731053, 0.918939], color=[c_true, c_code], s=50, zorder=5)
    ax1.vlines(2.0, -1.731053, 0.918939, color="#dc2626", lw=1.5, ls="-.")
    ax1.annotate("反例 μ=2 (tanh=0.964)\n真实 -1.731 vs 代码 +0.919\n(差 2.650，雅可比项抵消)",
                 xy=(2.0, -0.4), xytext=(2.20, -2.55),
                 fontsize=8.3, color="#991b1b",
                 bbox=dict(boxstyle="round,pad=0.3", fc="#fff7ed", ec="#fb923c", lw=0.9),
                 arrowprops=dict(arrowstyle="->", color="#dc2626", lw=1.0))

    ax1.set_title("A. 策略熵值随均值 μ 的变化（d=1, σ=1, ε=0）", fontsize=10.5, fontweight="bold", pad=8)
    ax1.set_xlabel("压缩前高斯均值 μ（动作 a = tanh(μ)）", fontsize=9.5)
    ax1.set_ylabel("熵估计值（nats）", fontsize=9.5)
    ax1.set_xlim(-0.15, 4.1)
    ax1.set_ylim(-6.4, 2.6)
    ax1.grid(True, alpha=0.25, ls="-")
    ax1.legend(loc="lower left", fontsize=7.9, frameon=True, facecolor="#ffffff", framealpha=0.95)

    # Right panel: gradient dH/dmu in float32 (clipped visually at +-10 to show both 0-gradient and pole spike)
    code_g_clip = np.clip(code_g, -10, 10)
    ax2.plot(mu_dense, ent_g, color=c_true, lw=2.3, label='真实梯度 ∂info["entropy"]/∂μ')
    ax2.plot(mu_dense, code_g_clip, color=c_code, lw=2.1, ls="--", label='实际梯度 ∂info["scaled_entropy"]/∂μ (float32)')
    ax2.axvline(u_pole, color=c_pole, ls=":", lw=1.2)
    ax2.axhline(0.0, color="#9ca3af", lw=0.8)

    ax2.scatter([2.0, 2.0], [-1.928028, 0.0], color=[c_true, c_code], s=50, zorder=5)
    ax2.vlines(2.0, -1.928028, 0.0, color="#dc2626", lw=1.5, ls="-.")
    ax2.annotate("μ=2 处：真实梯度 -1.928\n实际代码梯度精确为 0.0",
                 xy=(2.0, 0.0), xytext=(2.15, 2.7),
                 fontsize=8.3, color="#991b1b",
                 bbox=dict(boxstyle="round,pad=0.3", fc="#fff7ed", ec="#fb923c", lw=0.9),
                 arrowprops=dict(arrowstyle="->", color="#dc2626", lw=1.0))

    ax2.annotate("μ=1.033443 极点附近\n实际梯度尖峰 +28.35（截断显示）\n且与真实梯度 -1.55 反向",
                 xy=(1.033443, 9.8), xytext=(1.55, 6.8),
                 fontsize=8.2, color="#7c2d12",
                 arrowprops=dict(arrowstyle="->", color=c_code, lw=1.0))

    ax2.set_title("B. 对均值 μ 的梯度 ∂H/∂μ（PyTorch float32 实测）", fontsize=10.5, fontweight="bold", pad=8)
    ax2.set_xlabel("压缩前高斯均值 μ", fontsize=9.5)
    ax2.set_ylabel("梯度 ∂H/∂μ（y 轴限幅于 [-5.2, 10.5]）", fontsize=9.5)
    ax2.set_xlim(-0.15, 4.1)
    ax2.set_ylim(-5.2, 10.5)
    ax2.grid(True, alpha=0.25, ls="-")
    ax2.legend(loc="lower right", fontsize=7.9, frameon=True, facecolor="#ffffff", framealpha=0.95)

    fig.suptitle(
        "TD-MPC2 官方代码（332f19e）中 scaled_entropy 抵消 tanh 雅可比修正项并在 L1≈-1e-8 处出现极点",
        fontsize=11.2,
        fontweight="bold",
        y=0.98,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.94])

    out_path = pathlib.Path(__file__).resolve().parent / "entropy_cancellation.png"
    fig.savefig(out_path, dpi=180, metadata={"Title": "", "Author": "", "Software": ""})

    # Compute exact figure percentage coordinates (left, top, width, height) for a highlight box
    # around the mu=2 divergence & annotation on Panel A (data coords x in [1.75, 4.02], y in [-3.4, 1.35])
    p0 = fig.transFigure.inverted().transform(ax1.transData.transform((1.72, -3.5)))
    p1 = fig.transFigure.inverted().transform(ax1.transData.transform((4.05, 1.35)))
    left = p0[0] * 100
    top = (1.0 - p1[1]) * 100
    width = (p1[0] - p0[0]) * 100
    height = (p1[1] - p0[1]) * 100
    print(f"Saved {out_path}")
    print(f"Suggested box (Panel A mu>=1.72 divergence): {left:.1f} {top:.1f} {width:.1f} {height:.1f}")


if __name__ == "__main__":
    main()
