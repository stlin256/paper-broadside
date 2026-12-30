#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OpenVLA (arXiv:2406.09246, v3 2024-09-05) 聚合口径复算脚本。

用途：
  1. 从论文 Table 4（BridgeData V2 WidowX, 17 任务 x 10 次）、
     Table 5（Google Robot, 12 任务 x 5 次）逐行计数，复算两种聚合口径：
       - task-mean：每个任务先算成功率，再对任务等权平均；
       - rollout-mean：把全部成功次数相加，除以全部 rollout 次数。
  2. 核对正文摘要的两处对比差值：
       - “OpenVLA 比 RT-2-X 高 16.5%（29 tasks）”；
       - “OpenVLA 比 Diffusion Policy 高 20.4%”。
  3. 复算 Table 7（Franka 微调，129 rollouts）各列在两种口径下的均值与差值。

本脚本只使用论文表格中印出的成功次数 / 试验次数，不重跑模型、不下载权重。
所有输入为论文公开表格的人工转写值；若转写与原文有出入，以原文表格为准。
Python 3.9+ 标准库，无第三方依赖。

运行：
    python verify_openvla_averaging.py
"""

from __future__ import annotations

# 每行: (任务, trials, RT1X, Octo, RT2X, OpenVLA)
# Table 4: BridgeData V2 WidowX，17 任务，每任务 10 次（v3 正文：170 rollouts）
TABLE4 = [
    ("Put Eggplant into Pot (Easy Version)", 10, 1.0, 5.0, 7.0, 10.0),
    ("Put Eggplant into Pot",                10, 0.0, 1.0, 5.0, 10.0),
    ("Put Cup from Counter into Sink",      10, 1.0, 1.0, 0.0,  7.0),
    ("Put Eggplant into Pot (w/ Clutter)",  10, 1.0, 3.5, 6.0,  7.5),
    ("Put Yellow Corn on Pink Plate",        10, 1.0, 4.0, 8.0,  9.0),
    ("Lift Eggplant",                        10, 3.0, 0.5, 6.5,  7.5),
    ("Put Carrot on Plate (w/ Height Change)", 10, 2.0, 1.0, 4.5, 4.5),
    ("Put Carrot on Plate",                  10, 1.0, 0.0, 1.0,  8.0),
    ("Flip Pot Upright",                     10, 2.0, 6.0, 5.0,  8.0),
    ("Lift AAA Battery",                     10, 0.0, 0.0, 2.0,  7.0),
    ("Move Skull into Drying Rack",          10, 1.0, 0.0, 5.0,  5.0),
    ("Lift White Tape",                      10, 3.0, 0.0, 0.0,  1.0),
    ("Take Purple Grapes out of Pot",       10, 6.0, 0.0, 5.0,  4.0),
    ("Stack Blue Cup on Pink Cup",          10, 0.5, 0.0, 5.5,  4.5),
    ("Put {Eggplant, Red Bottle} into Pot", 10, 2.5, 4.0, 8.5,  7.5),
    ("Lift {Cheese, Red Chili Pepper}",     10, 1.5, 2.5, 8.5, 10.0),
    ("Put {Blue Cup, Pink Cup} on Plate",   10, 5.0, 5.5, 8.5,  9.5),
]

# Table 5: Google Robot，12 任务，每任务 5 次（v3 正文：60 rollouts）
TABLE5 = [
    ("Pick Coke Can",                  5, 5.0, 1.0, 5.0, 5.0),
    ("Move Apple near Green Can",      5, 3.0, 3.0, 3.0, 5.0),
    ("Move Blue Chip Bag near Apple",  5, 0.0, 3.0, 4.0, 5.0),
    ("Place Coke Can Upright",         5, 0.0, 0.0, 4.0, 4.0),
    ("Open Middle Drawer",             5, 0.0, 4.0, 2.0, 3.0),
    ("Move Orange near Brown Chip Bag",5, 1.0, 2.0, 5.0, 5.0),
    ("Pick Pepsi Can",                 5, 3.0, 0.0, 5.0, 4.0),
    ("Pick Banana",                    5, 5.0, 3.0, 5.0, 5.0),
    ("Pick Green Cup",                 5, 1.0, 0.0, 5.0, 5.0),
    ("Place Apple on Plate",           5, 0.0, 0.0, 4.0, 4.0),
    ("Place Banana in Pan",            5, 0.0, 0.0, 2.0, 4.0),
    ("Move Coke Can near Taylor Swift",5, 2.0, 0.0, 3.0, 2.0),
]

# 每行: (任务, trials, DP, DP-matched, Octo, OVLA-scratch, OVLA-ours)
# Table 7: Franka 微调，99（Tabletop）+ 30（DROID）= 129 rollouts
TABLE7 = [
    ("Put Carrot in Bowl (ID)",        10, 90.0, 80.0, 40.0, 70.0, 70.0),
    ("Put Carrot in Bowl (OOD)",       5, 20.0,  0.0, 20.0,  0.0, 40.0),
    ("Pour Corn into Pot (ID)",       10,100.0, 90.0,  0.0, 10.0, 50.0),
    ("Pour Corn into Pot (OOD)",       5, 80.0, 60.0,  0.0, 20.0, 60.0),
    ("Flip Pot Upright (ID)",         10,100.0, 85.0, 40.0, 85.0,100.0),
    ("Flip Pot Upright (OOD)",          5, 50.0, 20.0,  0.0, 40.0, 80.0),
    ("Move <object> onto Plate (ID)", 12, 25.0, 25.0, 41.7,  8.3, 75.0),
    ("Move <object> onto Plate (OOD)", 6,  8.3, 33.3,  8.3, 33.3, 58.3),
    ("Knock <object> Over (ID)",      12, 33.3, 25.0, 83.3, 75.0, 75.0),
    ("Knock <object> Over (OOD)",       6, 16.7, 16.7, 33.3, 58.3, 83.3),
    ("Cover <object> with Towel (ID)",12, 16.7, 20.8, 91.7, 41.7, 50.0),
    ("Cover <object> with Towel (OOD)", 6, 16.7, 33.3, 91.7, 50.0, 50.0),
    ("Wipe Table (ID)",               18, 50.0, 27.8, 52.8, 25.0, 55.6),
    ("Wipe Table + Distractors (OOD)",12, 12.5, 25.0, 16.7, 16.7, 62.5),
]

# 论文印出的 Table 4 / Table 5 均值（%），顺序: RT1X, Octo, RT2X, OpenVLA
PRINTED_TABLE4 = (18.5, 20.0, 50.6, 70.6)
PRINTED_TABLE5 = (33.3, 26.7, 78.3, 85.0)
# 论文印出的 Table 7 均值（%），顺序: DP, DP-matched, Octo, OVLA-scratch, OVLA-ours
PRINTED_TABLE7 = (48.5, 43.4, 43.4, 43.4, 67.2)


def aggregate(rows, pct_rows=False):
    """返回 (任务数, rollout 总数, 任务等权均值列表, rollout 加权均值列表)。"""
    n = len(rows)
    total_trials = sum(r[1] for r in rows)
    ncol = len(rows[0]) - 2
    task_mean = [0.0] * ncol
    rollout = [0.0] * ncol
    for r in rows:
        trials = r[1]
        for j in range(ncol):
            success = r[2 + j]
            pct = success if pct_rows else success / trials * 100.0
            task_mean[j] += pct / n
            rollout[j] += pct * trials / total_trials
    return n, total_trials, task_mean, rollout


def show(label, rows, printed, pct_rows=False):
    n, tot, tm, wm = aggregate(rows, pct_rows)
    print(f"== {label}  任务数={n}  rollouts={tot}")
    if printed:
        print("  论文印出均值 :", " ".join(f"{x:5.1f}" for x in printed))
    print("  任务等权均值 :", " ".join(f"{x:5.2f}" for x in tm))
    print("  rollout 加权 :", " ".join(f"{x:5.2f}" for x in wm))
    return tm, wm


def main():
    print("### Table 4 BridgeData V2 WidowX (17 x 10)")
    tm4, wm4 = show("Table 4", TABLE4, PRINTED_TABLE4)
    print()
    print("### Table 5 Google Robot (12 x 5)")
    tm5, wm5 = show("Table 5", TABLE5, PRINTED_TABLE5)
    print()

    combined = TABLE4 + TABLE5
    print("### Table 4 + Table 5 合并（摘要称 29 tasks）")
    n, tot, tmc, wmc = aggregate(combined)
    print(f"  任务数={n}  rollouts={tot}")
    print("  任务等权均值 :", " ".join(f"{x:5.2f}" for x in tmc))
    print("  rollout 加权 :", " ".join(f"{x:5.2f}" for x in wmc))
    # 列顺序: RT1X=0, Octo=1, RT2X=2, OpenVLA=3
    print()
    print("  OpenVLA - RT-2-X 差值（百分点）:")
    print(f"    任务等权口径: {tmc[3] - tmc[2]:.2f}")
    print(f"    rollout 加权口径: {wmc[3] - wmc[2]:.2f}")
    print("  摘要声称: 16.5 个百分点（绝对成功率）")
    print()

    print("### Table 7 Franka 微调（129 rollouts）")
    tm7, wm7 = show("Table 7", TABLE7, PRINTED_TABLE7, pct_rows=True)
    # 列顺序: DP=0, DP-matched=1, Octo=2, scratch=3, ours=4
    print("  OpenVLA(ours) - 基线差值（百分点）:")
    for j, name in [(0, "Diffusion Policy"), (1, "DP (matched)")]:
        print(f"    对 {name}: 任务等权 {tm7[4] - tm7[j]:.2f} / rollout {wm7[4] - wm7[j]:.2f}")
    print("  摘要声称: 比 Diffusion Policy 高 20.4%")
    print()

    # 敏感性：把 Table 5 按任务成功率折算后，与 Table 4 合并时的任务等权口径已在上方；
    # 这里再单列每个环境内部 OpenVLA-RT2X 的差值，便于核对。
    print("### 各环境内部 OpenVLA - RT-2-X（百分点）")
    print(f"  Table 4: 任务等权 {tm4[3]-tm4[2]:.2f} / rollout {wm4[3]-wm4[2]:.2f}")
    print(f"  Table 5: 任务等权 {tm5[3]-tm5[2]:.2f} / rollout {wm5[3]-wm5[2]:.2f}")


if __name__ == "__main__":
    main()
