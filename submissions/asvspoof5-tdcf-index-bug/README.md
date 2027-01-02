# ASVspoof 5 官方评测包 `calculate_metrics.py:119` 是否因索引错位将 $P_{\text{miss,spoof}}^{\text{asv}}$ 误作 $P_{\text{fa,spoof}}^{\text{asv}}$，从而破坏 Track 2 `min t-DCF` 计算并显著抬高已发表论文中的 Track 2 `min t-DCF` 数值？

## 对象与版本

- **核心发表论文（报告 Track 2 `min t-DCF` 数值）**：
  1. Xin Wang, Héctor Delgado, Hemlata Tak, Jee-weon Jung, Hye-jin Shim, Massimiliano Todisco, Ivan Kukanov, Xuechen Liu, Md Sahidullah, Tomi Kinnunen, Nicholas Evans, Kong Aik Lee, Junichi Yamagishi, *ASVspoof 5: Crowdsourced Speech Data, Deepfakes, and Adversarial Attacks at Scale*（ASVspoof 5 Workshop / Interspeech 2024 Satellite），版本 **[arXiv:2408.08739v1](https://arxiv.org/abs/2408.08739v1)**（2024-08-16，当前唯一版本；Table 5 第 6 页给出全部 13 组 Track 2 `min t-DCF` 精确数值及 `REF min a-DCF = 0.6869`）。
  2. Xin Wang, Héctor Delgado, Nicholas Evans, Xuechen Liu, Tomi Kinnunen, Hemlata Tak, Kong Aik Lee, Ivan Kukanov, Md Sahidullah, Massimiliano Todisco, Junichi Yamagishi, *ASVspoof 5: Evaluation of Spoofing, Deepfake, and Adversarial Attack Detection Using Crowdsourced Speech*（**已被 IEEE TASLP 接收**，DOI: [`10.1109/TASLPRO.2026.3682962`](https://doi.org/10.1109/TASLPRO.2026.3682962)），版本 **[arXiv:2601.03944v3](https://arxiv.org/abs/2601.03944v3)**（2026-04-11，最新修订版；Fig. 3 第 8 页矢量图逐位复绘了 Table 5 的全部 13 组 `min t-DCF` 数值，正文 Sec. IV-B-1 引述 `T47 t-DCF = 0.53`）。
- **配套数据库与基线验证论文（提供主办方 ASV 评测集 EER 参数）**：
  3. Xin Wang et al., *ASVspoof 5: Design, Collection and Validation of Resources for Spoofing, Deepfake, and Adversarial Attack Detection Using Crowdsourced Speech*，版本 **[arXiv:2502.08857v4](https://arxiv.org/abs/2502.08857v4)**（2025-04-24，最新修订版；该文正文未报告 `min t-DCF`，但在 Table 5 第 23 页与 Sec. 7.2 第 24 页给出主办方通用 ASV 在开发集与评测集上的非目标 EER 分别为 `1.88%` 与 `5.22%`，并在脚注 21 第 22 页指向官方 GitHub 评测包）。
- **官方评测计划**：*ASVspoof 5 Evaluation Plan (Phase 2)*（v0.6，[`ASVspoof5___Evaluation_Plan_Phase2.pdf`](https://www.asvspoof.org/file/ASVspoof5___Evaluation_Plan_Phase2.pdf)，第 4 页与第 14 页指向官方 `evaluation-package`）。
- **官方代码仓库与固定提交**：[asvspoof-challenge/asvspoof5](https://github.com/asvspoof-challenge/asvspoof5) @ [`fe23d3053a0889b305d98c9e4cadf418c213d972`](https://github.com/asvspoof-challenge/asvspoof5/tree/fe23d3053a0889b305d98c9e4cadf418c213d972)（2024-09-15，截至 2026-12-29 仍为 `main` 分支最新提交；该缺陷由 2024-07-19 提交 [`a24b52cd`](https://github.com/asvspoof-challenge/asvspoof5/commit/a24b52cd2d294b0fbee582265a42d63804edcf6b) 引入，并于 2024-08-11 经 [PR #8](https://github.com/asvspoof-challenge/asvspoof5/pull/8) 合并入 `main`）。
- **相关公开讨论查重**：截至 2026-12-29，已逐一核查该仓库全部公开与已关闭 Issues（[#4](https://github.com/asvspoof-challenge/asvspoof5/issues/4)、[#7](https://github.com/asvspoof-challenge/asvspoof5/issues/7)、[#9](https://github.com/asvspoof-challenge/asvspoof5/issues/9)、[#10](https://github.com/asvspoof-challenge/asvspoof5/issues/10)、[#11](https://github.com/asvspoof-challenge/asvspoof5/issues/11)、[#12](https://github.com/asvspoof-challenge/asvspoof5/issues/12)）与 PR（#1–#3、#5–#6、#8），均**未见关于 `calculate_metrics.py:119` 索引错误或 Track 2 `min t-DCF` 偏高的报告或修复**；`stlin256/paper-broadside` 登记库与既有 PR 中亦无重复记录。

---

## 核心主张（可证伪表述）

在官方代码仓库 `asvspoof-challenge/asvspoof5`（commit `fe23d30`）与三篇官方论文（`arXiv:2408.08739v1`、`arXiv:2601.03944v3`、`arXiv:2502.08857v4`）的公开材料条件下：

- **论文声称**：ASVspoof 5 Track 2 除主指标 `min a-DCF` 外，还为提供独立 CM 与 ASV 子系统分数的串联系统报告次要指标 **ASV-constrained `min t-DCF`**（采用主办方通用 ASV 子系统及 $\pi_{\text{tar}}=0.9405,\;\pi_{\text{non}}=0.0095,\;\pi_{\text{spf}}=0.05,\;C_{\text{miss}}=1,\;C_{\text{fa}}=C_{\text{fa,spoof}}=10$），并在 `arXiv:2408.08739v1` Table 5（p. 6）与 IEEE TASLP 录用版 `arXiv:2601.03944v3` Fig. 3（p. 8）中报告了 13 个参赛/基线系统的 Track 2 `min t-DCF`（例如 Open 条件下 `T36 = 0.4291`、`T23 = 0.4075`、`T06 = 0.4372`、`T29 = 0.4690`，Closed 条件下 `T47 = 0.5261`、`T24 = 0.6175`、`B03 = 0.9295`）。
- **公开材料给出**：
  1. **官方评测代码存在确定性索引错误**：[`evaluation-package/calculate_modules.py#L4-L34`](https://github.com/asvspoof-challenge/asvspoof5/blob/fe23d3053a0889b305d98c9e4cadf418c213d972/evaluation-package/calculate_modules.py#L4-L34) 中 `obtain_asv_error_rates` 返回四元组 `(Pfa_asv, Pmiss_asv, Pmiss_spoof_asv, Pfa_spoof_asv)`；但 [`evaluation-package/calculate_metrics.py#L115-L119`](https://github.com/asvspoof-challenge/asvspoof5/blob/fe23d3053a0889b305d98c9e4cadf418c213d972/evaluation-package/calculate_metrics.py#L115-L119) 在传入主办方 ASV 分数（即完整评测入口 [`evaluation_full.py`](https://github.com/asvspoof-challenge/asvspoof5/blob/fe23d3053a0889b305d98c9e4cadf418c213d972/evaluation-package/evaluation_full.py#L41-L50) / [`calculate_metrics_full.py#L223-L231`](https://github.com/asvspoof-challenge/asvspoof5/blob/fe23d3053a0889b305d98c9e4cadf418c213d972/evaluation-package/calculate_metrics_full.py#L223-L231)）时，将 `Pfa_spf_ASV_org` 赋值为 **`tmp[2]`（`Pmiss_spoof_asv = 1 - Pfa_spoof_asv`）** 而非 **`tmp[3]`（`Pfa_spoof_asv`）**，随后直接传入按 $C_2 = \pi_{\text{spf}} C_{\text{fa,spoof}} P_{\text{fa,spoof}}^{\text{asv}}$ 计算的 [`compute_tDCF`](https://github.com/asvspoof-challenge/asvspoof5/blob/fe23d3053a0889b305d98c9e4cadf418c213d972/evaluation-package/calculate_modules.py#L373-L389)。
  2. **随库附带真实分数文件上的原样复现**：在仓库自带的 [`Tool-score-fusion/dev_scores_label.csv`](https://github.com/asvspoof-challenge/asvspoof5/blob/fe23d3053a0889b305d98c9e4cadf418c213d972/Tool-score-fusion/dev_scores_label.csv)（29,548 条开发集试验）上直接运行原样 `evaluation-package`，ASV 伪造拒绝率 `tmp[2] = 0.582033`，而真实伪造误受率 `tmp[3] = 0.417967`，导致原样代码输出 `min t-DCF = 0.082833`，相对修正后真值 `0.108650` 偏差 **`-23.76%`**（`0.7624×`；因开发集 $P_{\text{fa,spoof}}^{\text{asv}} < 0.5$，置换为 $1 - P_{\text{fa,spoof}}^{\text{asv}}$ 反而压低了数值）。
  3. **对已发表评测集 Track 2 `min t-DCF` 的无分布假设数学上界矛盾**：在 ASVspoof 5 评测集上，由已发表的主办方纯 ASV 参考基线 `REF min a-DCF = 0.6869`（`arXiv:2408.08739v1` Table 5）与主办方 ASV 非目标 `EER = 5.22%`（`arXiv:2502.08857v4` Table 5），不依赖任何分数分布假设即可严格推出 $P_{\text{fa,spoof}}^{\text{asv}}(\tau_{\text{EER}}) \ge 0.709305$（此时错误读取 `tmp[2]` 会把 $P_{\text{fa,spoof}}^{\text{asv}}$ 骤降至 $\le 0.290695$，使无错 CM 下界从 $\le 0.1323$ 暴涨至 $\ge 0.2711$，并将 CM 漏检相对误受的斜率权重 $C_1/C_2$ 扭曲放大 $\ge 2.44\times$）。对在双赛道复用同一 `WavLM-Base + MLP` 五模型 CM 集成的 `T36`（Track 1 Open `minDCF = 0.0936`），其真实 Track 2 `min t-DCF` 数学上界仅为 **`≤ 0.2391`**（即便假设 Track 1 被排除的 4 类编解码器上 CM 误差为 0% 的最极端对抗子集情形，上界也仅为 **`≤ 0.2794`**），而两篇论文公开的 `T36 min t-DCF = 0.4291` 分别是上述上界的 **`1.79×`** 与 **`1.54×`**，且恰好落入 `tmp[2]` 缺陷公式预测区间 `[0.3393, 0.4901]` 之内；全部 4 个同时参加 Track 1 与 Track 2 Open 的队伍（`T36`、`T23`、`T06`、`T29`）均呈现相同量级违背（`1.52×–1.79×`）。此外，对 `arXiv:2601.03944v3` LaTeX 源码包内 Fig. 3 矢量图提取的全部 13 个 `min t-DCF` 散点与 `arXiv:2408.08739v1` Table 5 的最大绝对差仅为 `1e-5`，表明该批异常 `min t-DCF` 数值已被原封不动带入 IEEE TASLP 2026 正式录用版。
  4. **明确不受影响的范围**：`calculate_metrics.py:119` 仅影响 Track 2 次要指标 `min t-DCF`；Track 1 全部指标、Track 2 **主指标 `min a-DCF`**（以及据此排定的 Track 2 官方名次）与 Track 2 次要指标 **`t-EER`** 均不依赖 `Pfa_spf_ASV_org`，不受此缺陷影响。
- **修正条件**：如果作者公开官方评测集的主办方 ASV 原始分数与参赛队伍（尤其是 `T36`、`T23`、`T06`、`T29`）的 Track 2 CM 原始分数，并使用已修复为 `tmp[3]` 的 `compute_tDCF` 复算后仍得到与 Table 5 / Fig. 3 一致的 `min t-DCF`（例如证明参赛队伍在 Track 2 提交了显著弱于 Track 1 的 CM 分数，或主办方在论文制表时使用了另一套未公开且无该索引错误的脚本），本条关于“已发表论文中 Track 2 `min t-DCF` 受 `L119` 缺陷污染”的判断将相应修正；但在官方仓库 `main` 分支修复 `calculate_metrics.py:119` 之前，公开评测代码本身的确定性索引错误仍然成立。

---

## 一、论文原文定位

1. **ASVspoof 5 指标定义与代价参数**（`arXiv:2408.08739v1` Sec. 3.1–3.2，p. 3；`arXiv:2601.03944v3` Sec. III，pp. 4–5；`ASVspoof5___Evaluation_Plan_Phase2.pdf` Table 1 p. 4 & pp. 12–14）：
   - Track 1 归一化 `minDCF`：$\pi_{\text{spf}} = 0.05,\; C_{\text{miss}} = 1,\; C_{\text{fa}} = 10$，故 $\beta = \frac{C_{\text{miss}}(1-\pi_{\text{spf}})}{C_{\text{fa}}\pi_{\text{spf}}} = 1.90$，$\text{DCF}(\tau_{\text{cm}}) = 1.90\,P_{\text{miss}}^{\text{cm}}(\tau_{\text{cm}}) + P_{\text{fa}}^{\text{cm}}(\tau_{\text{cm}})$。
   - Track 2 归一化 `a-DCF`：$\pi_{\text{tar}} = (1-0.05)\times 0.99 = 0.9405,\; \pi_{\text{non}} = (1-0.05)\times 0.01 = 0.0095,\; \pi_{\text{spf}} = 0.05,\; C_{\text{miss}} = 1,\; C_{\text{fa,non}} = C_{\text{fa,spf}} = 10$，默认归一化分母为 $\min(C_{\text{fa,non}}\pi_{\text{non}} + C_{\text{fa,spf}}\pi_{\text{spf}},\; C_{\text{miss}}\pi_{\text{tar}}) = \min(0.595,\, 0.9405) = 0.595$，给出 $\alpha \approx 1.5807,\; \gamma \approx 0.8403$。
   - Track 2 次要指标 **ASV-constrained `min t-DCF`**（Kinnunen et al., IEEE/ACM TASLP 2020）：采用上述完全相同的先验与代价参数，将参赛者的 CM 分数与**主办方通用 ASV 子系统**（固定于其非目标 EER 阈值）串联评估。
2. **Track 1 与 Track 2 评测集规模差异**（`arXiv:2601.03944v3` Table II & Sec. II-C，p. 3；`arXiv:2408.08739v1` Table 3，p. 2）：
   - Track 1 评测集：138,688 条真实语音（bona fide）+ 542,086 条伪造语音（spoof）；
   - Track 2 评测集：100,708 条真实语音 + 395,924 条伪造语音，为 Track 1 评测集剔除 4 种非电话编解码条件（Encodec、MP3、M4a、Encodec+MP3）后的子集（注：`arXiv:2601.03944v3` Fig. 2(c) 第 7 页显示 `Encodec (or +MP3)` 为 Track 1 最难检测的编解码组）。
3. **主办方通用 ASV 评测集性能**：
   - `arXiv:2502.08857v4` Table 5（p. 23）与 Sec. 7.2（p. 24）：主办方通用 ECAPA-TDNN ASV 在开发集上非目标 `EER = 1.88%`，在评测集上非目标 **`EER = 5.22%`**（与 `arXiv:2408.08739v1` Sec. 4.1 p. 4 所述 “The EER (5%) is low” 一致），在全部攻击汇总上的目标-伪造 EER 为 `32.11%`；同表 `B03 min a-DCF = 0.6806`、`B04 min a-DCF = 0.5741` 与 `arXiv:2408.08739v1` Table 5 逐位一致，确认其对应同一 Track 2 评测集。
   - `arXiv:2408.08739v1` Table 5（p. 6）：不带 CM 的主办方纯 ASV 参考系统 `REF` 的 **`min a-DCF = 0.6869`**。
4. **已发表 Track 2 `min t-DCF` 数值与系统复用说明**：
   - `arXiv:2408.08739v1` Table 4（p. 5）与 Table 5（p. 6）分别列出 Track 1 与 Track 2 完整数值表；
   - `arXiv:2601.03944v3` Fig. 3（p. 8，源码矢量图 `fig_results_t2_closed.pdf`、`fig_results_t2_open.pdf`）复绘全部 13 个 Track 2 `min t-DCF` 数值，Sec. IV-B-1（p. 8）明文引述 `T47 t-DCF = 0.53`，Table III（p. 6）与 Sec. IV-B-2（p. 8）明文说明多数头部队伍在 Track 2 复用了其 Track 1 CM 架构（特别点名 `T36` 在两赛道均使用 `WavLM-Base + MLP` 的 5-CM 集成，且 Closed 条件的 `T47`、`T24` 亦复用相同 CM 集成）。

---

## 二、可核查的代码、数据与数学观察

所有代码行号均对应固定提交 [`fe23d3053a0889b305d98c9e4cadf418c213d972`](https://github.com/asvspoof-challenge/asvspoof5/tree/fe23d3053a0889b305d98c9e4cadf418c213d972)。

### 1. 代码缺陷机制与 Git 演进溯源

- **返回值定义**：[`evaluation-package/calculate_modules.py#L4-L34`](https://github.com/asvspoof-challenge/asvspoof5/blob/fe23d3053a0889b305d98c9e4cadf418c213d972/evaluation-package/calculate_modules.py#L4-L34) 中 `obtain_asv_error_rates` 明确按以下顺序返回 4 个标量：
  ```python
  Pmiss_spoof_asv = np.sum(spoof_asv < asv_threshold) / spoof_asv.size   # 索引 2: ASV 拒绝伪造样本的比例 = 1 - Pfa_spoof_asv
  Pfa_spoof_asv   = np.sum(spoof_asv >= asv_threshold) / spoof_asv.size  # 索引 3: ASV 误受伪造样本的比例
  return Pfa_asv, Pmiss_asv, Pmiss_spoof_asv, Pfa_spoof_asv
  ```
- **索引错位调用点**：[`evaluation-package/calculate_metrics.py#L105-L120`](https://github.com/asvspoof-challenge/asvspoof5/blob/fe23d3053a0889b305d98c9e4cadf418c213d972/evaluation-package/calculate_metrics.py#L105-L120) 与 [`#L185-L187`](https://github.com/asvspoof-challenge/asvspoof5/blob/fe23d3053a0889b305d98c9e4cadf418c213d972/evaluation-package/calculate_metrics.py#L185-L187)：
  ```python
  tmp = obtain_asv_error_rates(
      tar_asv_org, non_asv_org, spf_asv_org, asv_org_threshold)
  Pfa_non_ASV_org = tmp[0]
  Pmiss_ASV_org = tmp[1]
  Pfa_spf_ASV_org = tmp[2]   # <--- 错误！tmp[2] 是 Pmiss_spoof_asv，应为 tmp[3]
  ...
  tDCF_curve, _ = compute_tDCF(
      bona_cm, spoof_cm, Pfa_non_ASV_org, Pmiss_ASV_org, Pfa_spf_ASV_org,
      tdcf_cost_model, print_cost=False)
  ```
- **下游公式消费**：[`evaluation-package/calculate_modules.py#L261-L263`](https://github.com/asvspoof-challenge/asvspoof5/blob/fe23d3053a0889b305d98c9e4cadf418c213d972/evaluation-package/calculate_modules.py#L261-L263) 与 [`#L373-L389`](https://github.com/asvspoof-challenge/asvspoof5/blob/fe23d3053a0889b305d98c9e4cadf418c213d972/evaluation-package/calculate_modules.py#L373-L389) 中 `compute_tDCF` 直接将第 5 个参数 `Pfa_spoof_asv` 乘入伪造误受权重 $C_2$（不再做 `1 - ...`）：
  $$C_0 = \pi_{\text{tar}} C_{\text{miss}} P_{\text{miss}}^{\text{asv}} + \pi_{\text{non}} C_{\text{fa}} P_{\text{fa,non}}^{\text{asv}},\quad C_1 = \pi_{\text{tar}} C_{\text{miss}} - C_0,\quad C_2 = \pi_{\text{spf}} C_{\text{fa,spoof}} P_{\text{fa,spoof}}^{\text{asv}}$$
  $$\text{t-DCF}_{\text{norm}}(\tau_{\text{cm}}) = \frac{C_0 + C_1 P_{\text{miss}}^{\text{cm}}(\tau_{\text{cm}}) + C_2 P_{\text{fa}}^{\text{cm}}(\tau_{\text{cm}})}{C_0 + \min(C_1, C_2)}$$
- **触发路径与历史成因**：
  - 完整分条件/汇总评测脚本 [`evaluation_full.py#L41-L50`](https://github.com/asvspoof-challenge/asvspoof5/blob/fe23d3053a0889b305d98c9e4cadf418c213d972/evaluation-package/evaluation_full.py#L41-L50) 与 [`calculate_metrics_full.py#L209-L231`](https://github.com/asvspoof-challenge/asvspoof5/blob/fe23d3053a0889b305d98c9e4cadf418c213d972/evaluation-package/calculate_metrics_full.py#L209-L231) 在 `t2_tandem` 模式下强制传入 `--asv_org`，**100% 触发 L119 缺陷**。
  - Git 提交历史清晰展示了引入过程：在旧版 `compute_tDCF_legacy`（[`calculate_modules.py#L166-L205`](https://github.com/asvspoof-challenge/asvspoof5/blob/fe23d3053a0889b305d98c9e4cadf418c213d972/evaluation-package/calculate_modules.py#L166-L205)）中第 5 个参数确为 `Pmiss_spoof_asv` 且内部使用 `(1 - Pmiss_spoof_asv)`；2024-06-25 提交 [`cef1d92d`](https://github.com/asvspoof-challenge/asvspoof5/commit/cef1d92d0b57a68252866344702c766581f06bc4) 将 `compute_tDCF` 改为直接接收 `Pfa_spoof_asv`（但 docstring [`#L294`](https://github.com/asvspoof-challenge/asvspoof5/blob/fe23d3053a0889b305d98c9e4cadf418c213d972/evaluation-package/calculate_modules.py#L294) 仍残留旧注释 `Pmiss_spoof_asv`）；随后 2024-07-19 提交 [`a24b52cd`](https://github.com/asvspoof-challenge/asvspoof5/commit/a24b52cd2d294b0fbee582265a42d63804edcf6b)（距 `arXiv:2408.08739v1` 发布不足一月，并于 2024-08-11 经 PR #8 合并）新增动态计算主办方 ASV 误率分支时，误写了 `Pfa_spf_ASV_org = tmp[2]`。
  - **附带观察**：简易入口 [`evaluation.py#L30-L43`](https://github.com/asvspoof-challenge/asvspoof5/blob/fe23d3053a0889b305d98c9e4cadf418c213d972/evaluation-package/evaluation.py#L30-L43) 未暴露 `--asv_org` 参数，会落入 `asv_scores_org=None` 分支（[`calculate_metrics.py#L101-L103`](https://github.com/asvspoof-challenge/asvspoof5/blob/fe23d3053a0889b305d98c9e4cadf418c213d972/evaluation-package/calculate_metrics.py#L101-L103)），使用硬编码的**开发集** ASV 误差率（`Pfa_non = 0.018810`、`Pmiss = 0.018801`、`Pfa_spf = 0.460708`，对应开发集 1.88% EER 而非评测集 5.22% EER）。

### 2. 失真方向的数学机理与随库 `dev_scores_label.csv` 原样验证

由于 $\pi_{\text{spf}} C_{\text{fa,spoof}} = 0.50 < C_1$，归一化分母恒为 $C_0 + C_2$：
- 当真实 $P_{\text{fa,spoof}}^{\text{asv}} < 0.5$ 时，置换为 $1 - P_{\text{fa,spoof}}^{\text{asv}}$ 会**放大** $C_2$ 与分母 $C_0 + C_2$，从而**压低** `min t-DCF`；
- 当真实 $P_{\text{fa,spoof}}^{\text{asv}} > 0.5$ 时（如攻击更强的 ASVspoof 5 评测集），置换为 $1 - P_{\text{fa,spoof}}^{\text{asv}}$ 会**压缩** $C_2$ 与分母 $C_0 + C_2$，既大幅**抬高**无错 CM 下界 $C_0/(C_0+C_2)$，又大幅**抬高** $P_{\text{miss}}^{\text{cm}}$ 相对 $P_{\text{fa}}^{\text{cm}}$ 的斜率比 $C_1/C_2$，导致归一化 `min t-DCF` 严重虚高且最佳 CM 工作点偏移。

在仓库随附的 `Tool-score-fusion/dev_scores_label.csv`（29,548 条试验：1,484 目标、5,768 非目标、22,296 伪造；按 `score-fusion.py:41-49` 编码 `1=target, 2=nontarget, 0=spoof`）上调用原样 `evaluation-package`（完整输出见 [`evidence/verification_report.json`](evidence/verification_report.json)）：

| 核查项（`dev_scores_label.csv`） | 原样缺陷路径（`L119: tmp[2]`） | 修正路径（`tmp[3]`） | 硬编码回退（`asv_scores_org=None`） |
| --- | --- | --- | --- |
| 传入 `compute_tDCF` 的第 5 参数 | `0.582033`（实为 `Pmiss_spoof_asv`） | `0.417967`（真 `Pfa_spoof_asv`） | `0.460708`（硬编码开发集值） |
| $C_2$ / 归一化分母 $C_0+C_2$ | `0.291016` / `0.309890` | `0.208984` / `0.227858` | `0.230354` / `0.249824` |
| 无错 CM 下界 $C_0/(C_0+C_2)$ | `0.060905` | `0.082832` | `0.077934` |
| 实测 `min t-DCF` | **`0.082833`** | **`0.108650`** | `0.102424` |
| 相对修正值偏差 | **`-0.025817`（`-23.76%`，`0.7624×`）** | 基准 | `-0.006226` |
| `min a-DCF` / `t-EER (%)` | `0.333637` / `1.9897%` | 不变（`0.333637` / `1.9897%`） | 不变（`0.333637` / `1.9897%`） |

### 3. 已发表评测集 Track 2 `min t-DCF` 的无分布假设数学上界证伪

1. **推出评测集主办方 ASV 的 $P_{\text{fa,spoof}}^{\text{asv}}(\tau_{\text{EER}})$ 严格下界**：
   在主办方 ASV 的非目标 EER 阈值 $\tau_{\text{EER}}$ 处，$P_{\text{miss}}^{\text{asv}} \approx P_{\text{fa,non}}^{\text{asv}} = 0.0522$（`arXiv:2502.08857v4` Table 5），给出：
   $$C_0 = (0.9405\times 1 + 0.0095\times 10)\times 0.0522 = 0.0540531,\qquad C_1 = 0.9405 - C_0 = 0.8864469$$
   而 `REF`（无 CM 的主办方纯 ASV）的 `min a-DCF` 对所有阈值取最小，必满足 $\text{a-DCF}(\tau_{\text{EER}}) \ge \text{min a-DCF}_{\text{REF}} = 0.6869$（`arXiv:2408.08739v1` Table 5），即：
   $$\frac{C_0 + 0.50\,P_{\text{fa,spoof}}^{\text{asv}}(\tau_{\text{EER}})}{0.595} \ge 0.6869 \implies P_{\text{fa,spoof}}^{\text{asv}}(\tau_{\text{EER}}) \ge \mathbf{0.709305}$$
   因此，**若误用 `tmp[2]`（$1 - P_{\text{fa,spoof}}^{\text{asv}}$），输入 `compute_tDCF` 的值必 $\le \mathbf{0.290695}$**：
   - 真实无错 CM 下界 $\le 0.1323$；缺陷代码将下界暴抬至 **$\ge 0.2711$**（仅下界即翻倍以上）；
   - 真实斜率比 $C_1/C_2 \le 2.4995$；缺陷代码将斜率比扭曲至 **$\ge 6.0988$**（**$\ge 2.44\times$** 偏移）。

2. **推出任意已知 `minDCF` 的 CM 在评测集上的无分布假设真实 `min t-DCF` 上界**：
   设某 CM 在 Track 1 取得 $d = \text{minDCF}_{\text{cm}} = 1.90\,P_{\text{miss}}^{\text{cm}}(\tau^*) + P_{\text{fa}}^{\text{cm}}(\tau^*)$。在其同一最优阈值 $\tau^*$ 处评估真实 `t-DCF`，对任意满足 $P_{\text{miss}}, P_{\text{fa}} \ge 0$ 与 $1.90\,P_{\text{miss}} + P_{\text{fa}} = d$ 的点均有精确线性规划上界：
   $$\min\text{t-DCF}_{\text{true}} \le \min\!\left(1,\;\frac{C_0 + d\cdot \max(C_1/1.90,\; C_2)}{C_0 + \min(C_1, C_2)}\right)$$
   该上界在 $P_{\text{fa,spoof}}^{\text{asv}} \in [0.709305, 1]$ 上**单调递减**，故在 $P_{\text{fa,spoof}}^{\text{asv}} = 0.709305$ 处达到全局最大值。为进一步覆盖“Track 2 评测集剔除了 4 种非电话编解码器”的样本子集差异，我们额外给出**最极端对抗子集上界**（假设被剔除的 Encodec/MP3/M4a 上 CM 误差为 0%，全部误差集中于 Track 2 子集，误差率最多放大 $\max(138688/100708,\, 542086/395924) = 1.37713\times$——实际与 Fig. 2(c) 趋势相反）。

   对全部 8 个同时出现在 Track 1（`2408.08739v1` Table 4）与 Track 2 `min t-DCF`（Table 5）的系统核查结果如下：

| 系统 | 条件 | Track 1 `minDCF` | 已发表 Track 2 `min t-DCF` | 真实上界（同 CM） | 发表 / 真实上界 | 对抗子集上界（`1.377×`） | 发表 / 对抗上界 | `tmp[2]` 缺陷预测区间（@$P_{\text{fa,spf}}=0.7093$） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **`T36`** | Open | `0.0936` | **`0.4291`** | `≤ 0.2391` | **`1.79×`** | `≤ 0.2794` | **`1.54×`** | `[0.3393, 0.4901]`（命中） |
| **`T23`** | Open | `0.1124` | **`0.4075`** | `≤ 0.2606` | **`1.56×`** | `≤ 0.3090` | **`1.32×`** | `[0.3530, 0.5341]`（命中） |
| **`T06`** | Open | `0.1348` | **`0.4372`** | `≤ 0.2861` | **`1.53×`** | `≤ 0.3442` | **`1.27×`** | `[0.3693, 0.5865]`（命中） |
| **`T29`** | Open | `0.1549` | **`0.4690`** | `≤ 0.3091` | **`1.52×`** | `≤ 0.3758` | **`1.25×`** | `[0.3840, 0.6335]`（命中） |
| `T47` | Closed | `0.2660` | `0.5261` | `≤ 0.4359` | `1.21×` | `≤ 0.5504` | `0.96×` | `[0.4650, 0.8935]`（命中） |
| `T24` | Closed | `0.2975` | `0.6175` | `≤ 0.4719` | `1.31×` | `≤ 0.5999` | `1.03×` | `[0.4879, 0.9672]`（命中） |
| `T23` | Closed | `0.5312` | `0.8279` | `≤ 0.7386` | `1.12×` | `≤ 0.9673` | `0.86×` | `[0.6583, 1.0000]`（命中） |
| `B03` | Closed | `0.7106` | `0.9295` | `≤ 0.9434` | `0.99×` | `≤ 1.0000` | `0.93×` | `[0.7890, 1.0000]`（命中） |

   - **排除硬编码开发集回退分支**：若用 `evaluation.py` 硬编码开发集参数（`0.01881, 0.01880, 0.46071`）评估 `T36`，真实上界也仅为 `≤ 0.2596`，同样无法产生 `0.4291`。
   - **ASV EER 灵敏度检验**：即便假设主办方评测集 ASV EER 在 `4.50%–6.00%` 宽区间内变动，`T36` 的真实上界也仅在 `0.2218–0.2579`（对抗子集上界 `0.2624–0.2978`）之间，均远低于已发表的 `0.4291`（`1.66×–1.94×`）。

### 4. IEEE TASLP 2026 版（`arXiv:2601.03944v3`）Fig. 3 矢量坐标逐点对照

直接解析 `arXiv:2601.03944v3` LaTeX 源码包内 `fig_results_t2_closed.pdf`（7 个红色圆点）与 `fig_results_t2_open.pdf`（6 个红色圆点），全部 13 个 `min t-DCF` 坐标与 `arXiv:2408.08739v1` Table 5 **精确逐位一致**（最大绝对误差 `1e-5`；详情见 [`evidence/verification_report.json`](evidence/verification_report.json)），证实 2024 年 Workshop 论文中的该批 `min t-DCF` 数值已完整延续至 2026 年 IEEE TASLP 正式录用版。

---

## 三、第三方复现步骤

使用随附脚本 [`evidence/verify_asvspoof5_tdcf.py`](evidence/verify_asvspoof5_tdcf.py) 可在无 GPU 环境下（仅需 Python 3 + `numpy`，核查 Fig. 3 矢量图时可选 `pymupdf`）于 2 秒内复现全部代码、数据、数学上界与矢量图检验：

```bash
git clone --depth 1 https://github.com/asvspoof-challenge/asvspoof5.git
git -C asvspoof5 rev-parse HEAD
# 预期: fe23d3053a0889b305d98c9e4cadf418c213d972

# 1. 复现源码检查、dev_scores_label.csv 原样运行与评测集无分布假设数学上界（仅需 Python 3 + numpy）：
python3 evidence/verify_asvspoof5_tdcf.py --repo ./asvspoof5

# 2. 可选：同时核查 arXiv:2601.03944v3 源码包内 Fig. 3 矢量坐标（需 pymupdf）：
curl -sL https://arxiv.org/e-print/2601.03944v3 -o 2601.03944v3.tar.gz
mkdir -p src_2601 && tar -xzf 2601.03944v3.tar.gz -C src_2601 fig_results_t2_closed.pdf fig_results_t2_open.pdf
python3 evidence/verify_asvspoof5_tdcf.py \
  --repo ./asvspoof5 \
  --fig-dir ./src_2601 \
  --out ./verification_report.json
```

关键复现输出摘要（完整输出见 [`evidence/verification_report.json`](evidence/verification_report.json)）：

| 核查项 | 实际运行输出（`fe23d30`） | 预期正确值 / 上界 |
| --- | --- | --- |
| `calculate_metrics.py:119` 源码检查 | `Pfa_spf_ASV_org = tmp[2]`（`Pmiss_spoof_asv`） | `tmp[3]`（`Pfa_spoof_asv`） |
| `dev_scores_label.csv` 原样 `min t-DCF` | `0.082833`（偏差 `-23.76%`） | `0.108650` |
| 评测集 `Pfa_spoof_asv` 无分布下界（由 `REF=0.6869, EER=5.22%`） | 缺陷输入 `≤ 0.2907`（无错下界 `≥ 0.2711`） | 真实 `≥ 0.7093`（无错下界 `≤ 0.1323`） |
| `T36` Open 已发表 `min t-DCF` vs 真实上界 | 已发表 `0.4291`（命中缺陷区间 `[0.3393, 0.4901]`） | 真实 `≤ 0.2391`（对抗子集 `≤ 0.2794`） |
| `2601.03944v3` Fig. 3 全部 13 点 vs `2408.08739v1` Table 5 | `13/13` 精确一致（`max_abs_diff = 1e-5`） | — |

---

## 四、证据边界、替代解释与局限

1. **证据能明确说明什么**：
   - 官方仓库当前 `main`（`fe23d30`）的 `evaluation-package/calculate_metrics.py:119` 存在确定性索引错误（将 `obtain_asv_error_rates` 的 `tmp[2]` 误当作 `Pfa_spf_ASV_org`），任何使用 `evaluation_full.py --m t2_tandem --asv_org ...` 的第三方评测均会产出错误且工作点扭曲的 `min t-DCF`；
   - 在已发表的 `arXiv:2408.08739v1` Table 5 与 `arXiv:2601.03944v3` Fig. 3 中，全部 4 个同时参与 Track 1 与 Track 2 Open 的队伍（`T36`、`T23`、`T06`、`T29`）的已发表 `min t-DCF` 均远超其无分布假设真实上界（`1.52×–1.79×`，即便计入最极端对抗子集仍超 `1.25×–1.54×`），且全部恰好落在 `tmp[2]` 缺陷公式的预测区间内，与该缺陷在 2024-07-19 引入并合入 `develop-codalab`（PR #8）的时间线高度吻合。
2. **还有哪些可能成立的替代解释（区分观察与猜测）**：
   - **参赛队伍在 Track 2 提交了与 Track 1 不同的 CM 分数**：虽然 `arXiv:2601.03944v3` Table III 与 Sec. IV-B-2 明确记录 `T36` 等头部队伍在两赛道复用相同 CM 架构，但在原始评测分数未公开的前提下，无法绝对排除个别队伍在 Track 2 提交了不同权重、不同融合策略或更弱 CM 分数的可能。不过，单个队伍的偶然差异难以解释为何全部 4 个 Open 队伍（以及 Closed 的 `T24`）的 `min t-DCF` 统一跃升至 `0.41–0.47` 以上且全部落入 `tmp[2]` 缺陷区间。
   - **Track 2 试验级（trial-level）加权与 Track 1 语句级（utterance-level）统计的细微差异**：Track 2 以“目标说话人-测试语句”试验对为样本（同一条真实语句可能出现在多个目标/非目标试验中），因此 `bona_cm` 的经验分布与 Track 1 去重语句集可能存在轻微加权差异；但在正常说话人试验协议下，这种差异不足以使 CM 误差凭空扩大 2–3 倍。
   - **主办方制表是否使用了未公开的另一版脚本**：因官方评测集标签、主办方 ASV 分数与参赛队伍提交分数均未公开（见 [Issue #9](https://github.com/asvspoof-challenge/asvspoof5/issues/9)），我们无法直接重跑参赛者评测集分数文件来计算每支队伍修复后的精确 `min t-DCF` 数值；若作者公开这些分数文件或使用 `tmp[3]` 重跑官方评测脚本，即可立即最终确认精确修正值。
   - **影响范围边界**：该缺陷**仅影响 Track 2 次要指标 `min t-DCF`**，不影响 Track 1 全部指标，也不影响 Track 2 主指标 `min a-DCF`（官方排名依据）或 `t-EER`。
3. **亲自核对与未做实验声明**：
   - **已亲自核对**：克隆 `asvspoof-challenge/asvspoof5@fe23d30` 并检查完整 Git 历史；逐行核对 `evaluation-package/`（`calculate_metrics.py`、`calculate_modules.py`、`calculate_metrics_full.py`、`evaluation.py`、`evaluation_full.py`、`a_dcf.py`、`util.py`）、`Baseline-AASIST/eval/` 与 `Tool-score-fusion/`；在随库 `dev_scores_label.csv`（29,548 条试验）上运行原样评测模块；下载并核对 `arXiv:2408.08739v1`、`arXiv:2601.03944v3`（含 LaTeX 源码包内 Fig. 3 矢量图）、`arXiv:2502.08857v4` 与官方 Phase 2 评测计划 PDF；核查仓库全部 Issues/PRs 与 `paper-broadside` 登记库查重。
   - **未做实验**：因 ASVspoof 5 评测集主办方 ASV 分数及各参赛队伍 Track 2 原始提交分数未公开发布，未在评测集原始提交文件上直接重算各队伍修正后的精确 `min t-DCF` 数值，亦未重新训练任何 ASV/CM 基线模型。

---

## 五、附件清单与许可

| 相对路径 | 来源 | 用途 | 公开范围与许可 |
| --- | --- | --- | --- |
| [`evidence/verify_asvspoof5_tdcf.py`](evidence/verify_asvspoof5_tdcf.py) | 本次调查原创脚本 | 核查 `fe23d30` 源码关键行、在随库 `dev_scores_label.csv` 上运行原样评测包、计算评测集无分布假设数学上界，并可选提取 `arXiv:2601.03944v3` Fig. 3 矢量坐标 | 仅含公开仓库与论文核查逻辑，不含个人信息、本地路径或受限材料；按 **MIT** 许可公开 |
| [`evidence/verification_report.json`](evidence/verification_report.json) | 运行上述脚本在 `fe23d30` 与 `arXiv:2601.03944v3` 矢量图上生成的结构化结果 | 便于审阅者免环境直接核对源码行、实测输出、多系统数学上界、灵敏度检验与 Fig. 3 逐点比对 | 已检查脱敏，不含本地路径、用户名、密钥或论文原图；按 **CC BY 4.0** 许可公开 |

---

## 六、AI 参与、独立性与利益关系披露

- **AI 参与**：本次源码审计、Git 历史溯源、随库数据复现、无分布假设上界推导、矢量图坐标提取、复现脚本编写与报告起草由 AI 助手（Antigravity / Gemini）辅助完成，随后交由操作者亲自核对所有代码行号、论文原文、脚本运行输出与拟公开表述后决定是否提交。
- **独立性与上游关系**：经核查 `asvspoof-challenge/asvspoof5` 全部公开与已关闭 Issues/PRs 及 `stlin256/paper-broadside` 登记库，本次 `calculate_metrics.py:119` 索引错误定位、`dev_scores_label.csv` 实测对照、评测集无分布假设数学上界证明以及 `arXiv:2601.03944v3` Fig. 3 矢量复核均为基于公开源码与公开论文独立完成的核查结果。
- **利益关系**：与 ASVspoof 5 组织委员会、被核查论文作者、所属机构及任何参赛队伍或竞争基准均无利益关联。
