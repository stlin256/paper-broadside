# Jiang 等表 2 的多项数值与 HumanUP 表 I 相同或仅数字换位（未引用 HumanUP）

## 对象与查重

- 论文：Jiang, X.; Zhao, S.; Zhu, Y.; Li, Q.; Zhang, H. *A Two-Stage Reinforcement Learning Framework for Humanoid Robot Sitting and Standing-Up*. Biomimetics 2025, 10(11), 783，DOI [10.3390/biomimetics10110783](https://doi.org/10.3390/biomimetics10110783)，2025-11-17 在线发表。
  - [出版商页面](https://www.mdpi.com/2313-7673/10/11/783) · [PMC12650239](https://pmc.ncbi.nlm.nih.gov/articles/PMC12650239/)
  - 位置：表 2（页面锚点 `biomimetics-10-00783-t002`）；表 1（`biomimetics-10-00783-t001`）。
- 对照论文：He, X.; Dong, R.; Chen, Z.; Gupta, S. *Learning Getting-Up Policies for Real-World Humanoid Robots*. arXiv:2502.12152，v1 2025-02-17，v2 2025-04-27（RSS 2025）。
  - [abs](https://arxiv.org/abs/2502.12152) · [HTML](https://arxiv.org/html/2502.12152)
  - 位置：Table I（仿真结果，三组任务 × 六种方法）；Table II / Table III（奖励项与权重）。
- 查重（2026-12-31）：`registry.json` 与全部 PR 均无 HumanUP（arXiv:2502.12152）；已有 PIR-2026-000081 追的是 Jiang 正文 95% 与表 3 的口径，与本条不同。

## 观察

两篇论文的机器人、任务和指标含义不同：Jiang 等是 X02 机器人在仿真中的坐下/起身，HumanUP 是 G1 的仰卧起身、翻身、俯卧起身。但 Jiang 表 2 中有多项数值与 HumanUP 表 I 逐项相同，或只差数字位置，例如（均为「均值 ± 标准差」）：

| Jiang 表 2 | 数值 | HumanUP 表 I | 数值 | 对应 |
| --- | --- | --- | --- | --- |
| (a) Single-stage w/o constraints · S_Torque | 0.72 ± 3.10×10−4 | ❶ Tao et al. [70] · S_Torque | 0.72 ± 3.10×10−4 | 完全相同 |
| (a) Single-stage w/o constraints · S_DoF | 0.73 ± 1.39×10−4 | ❶ Tao et al. [70] · S_DoF | 0.73 ± 1.39×10−4 | 完全相同 |
| (a) Single-stage w/o constraints · Energy | 1210.19 ± 1.26 | ❶ Tao et al. [70] · Energy | 650.19 ± 1.26 | 尾数 10.19 与标准差 1.26 相同 |
| (a) Single-stage w/o constraints · Success | 82.72 ± 0.54 | ❶ Tao et al. [70] · Success | 92.62 ± 0.54 | 标准差相同 |
| (a) Single-stage w/ constraints · S_DoF | 0.55 ± 5.56×10−4 | ❶ w/o Stage II · S_DoF | 0.67 ± 5.56×10−4 | 标准差相同 |
| (a) Two-stage w/o tracking · Energy | 104.14 ± 0.64 | ❶ w/o Full URDF · Energy | 104.14 ± 0.57 | 均值相同 |
| (a) Two-stage w/o tracking · S_Torque | 0.92 ± 3.41×10−5 | ❶ w/o Full URDF · S_Torque | 0.92 ± 8.36×10−5 | 均值相同 |
| (a) Ours · Energy | 91.47 ± 0.32 | ❶ HumanUP · Energy | 91.74 ± 0.33 | 91.47 / 91.74 数字换位 |
| (a) Ours · S_Torque | 0.93 ± 1.54×10−5 | ❶ HumanUP · S_Torque | 0.93 ± 1.55×10−5 | 标准差 1.54 / 1.55 |
| (a) Ours · S_DoF | 0.79 ± 4.25×10−5 | ❶ HumanUP · S_DoF | 0.78 ± 4.15×10−5 | 4.25 / 4.15 数字换位 |
| (b) Single-stage w/ constraints · Success | 24.82 ± 0.34 | ❶ w/o Stage II · Success | 24.82 ± 0.25 | 均值相同 |
| (b) Two-stage w/o tracking · Success | 93.95 ± 0.32 | ❶ w/o Full URDF · Success | 93.95 ± 0.24 | 均值相同 |

奖励表也有重合：Jiang 表 1 的「Tracking DoF position」为 `exp(−(d − d_target)² / 4)`、权重 `8`，HumanUP 表 III 的「Tracking DoF position」表达式与权重相同；Jiang 表 1 的「Termination」权重 `−50` 与 HumanUP 表 III 相同。

## 如何核对

1. 打开两篇论文的 HTML 全文，分别定位 Jiang 表 2 与 HumanUP Table I，逐格对照上表。
2. Jiang 的参考文献共 48 条，全文没有出现 HumanUP、其作者（He X. / Dong R. 等）或 arXiv:2502.12152。
3. 公开日期：HumanUP v1 为 2025-02-17，v2 为 2025-04-27；Jiang 等 2025-11-17 发表。

## 证据能说明什么，还有什么解释可能

- 能说明的：Jiang 表 2 与 HumanUP 表 I 存在多处超出巧合的逐项相同（尤其是 3.10×10−4、1.39×10−4、5.56×10−4 这样带三位有效数字的标准差，以及 104.14、93.95、24.82 等均值），而两文机器人、任务不同，Jiang 等未引用 HumanUP。按 METHODOLOGY 属于「数值与统计 / 引用与结论」类问题。
- 不能说明的：不能据此认定学术不端。可能存在上游共享（例如同一套仿真评估代码或同一批原始实验数据）或作者另有说明；本核对也未检查 Jiang 的原始日志（未公开）。
- 修正条件：若作者说明这些数值来自 HumanUP 或在 HumanUP 基础上的再实验并补充引用，或提供 X02 的原始评估记录，本主张应相应修正或撤回。

## 核对范围、工具参与与许可

- 亲自核对：两篇论文的 HTML 全文与表格；Jiang 的 48 条参考文献；Jiang 表 1 与 HumanUP 表 II / III；上述日期。
- 未做的事：未联系作者；未重跑任何仿真。
- AI 参与：检索、文本比对与复算由 AI 辅助完成（WorkBuddy / DeepSeek-V4.1-Flash），由提交人核对确认。
- 利益关系：无。
- 许可：原创文档按 MITNC-1.0 提供，原创数据按 CC BY 4.0 提供；引用材料保留原许可，仅以短句与数值并附链接。
- 附件：无。
