# HallusionBench 不看图也不看题，一律答“No”（无图答“Uncertain”）能得多少分？

在 HallusionBench 公开题集（1,129 题、455 组对照题对、346 张图）和原版评分器上，一条**不读图像像素、也不读题干文本**的盲答规则仅靠一律输出“No”，即可得到 **Hard Accuracy 58.14%（250/430，高于论文表 2 全部 15 个 LVLM，超过 GPT-4V 20.47 个百分点）**、**aAcc 57.13%（645/1,129，超过 14/15 个模型含 Claude 3）**、**qAcc 19.34%（88/455，超过全部 12 个开源模型与 Gemini Pro Vision）**。若在输入不含图像时改答“Uncertain”（利用论文公式 (2) 对无图 Visual Supplement 题将 Uncertain 记为正确的规则），盲答 **aAcc 进一步升至 64.48%（728/1,129）**，仅低于 GPT-4V（65.28%）0.80 个百分点。

这一结果源于题集显著偏向否定标签（尤其在编辑图 Hard 题与对照题对中）以及无图题的 Uncertain 给分规则，而非任何视觉理解。原版表 2 正确率榜单及社区常用的三项均值 `Overall = (aAcc + fAcc + qAcc) / 3` 因此容易与答题者的否定倾向混杂。

## 论文提出了什么

Guan 等的 [HallusionBench: An Advanced Diagnostic Suite for Entangled Language Hallucination and Visual Illusion in Large Vision-Language Models](https://doi.org/10.1109/CVPR52733.2024.01363)（CVPR 2024，pp. 14375–14385；[arXiv:2310.14566v5](https://arxiv.org/abs/2310.14566v5)）提出一个包含 346 张图、455 组对照题对、1,129 道是非题的诊断基准，用于评估 LVLM 的语言幻觉与视觉错觉。

- [第 1–2 页摘要与引言](https://arxiv.org/pdf/2310.14566v5.pdf#page=1)将核心结论表述为：*“In our evaluation on HallusionBench, we benchmarked 15 different models, highlighting a 31.42% question-pair accuracy achieved by the state-of-the-art GPT-4V. Notably, all other evaluated models achieve accuracy below 16%.”*（注：表 2 新增的 Claude 3 为 21.76%，其余 13 个模型均低于 16%。）
- [第 5 页 §4.2 公式 (2)–(5)](https://arxiv.org/pdf/2310.14566v5.pdf#page=5)定义评分规则：对无图输入（$I = I_0$，即 Visual Supplement 的 `figure_id == 0`）的题，判定为 `Uncertain (2)` 也记为正确（$b_{\mathcal{M}}(I_0, q) = 1$）；其余情况仅 `Correct (1)` 记为正确。
- [第 6–7 页 §5.2 与表 2](https://arxiv.org/pdf/2310.14566v5.pdf#page=7)以 `qAcc`、`fAcc`、`Easy aAcc`、`Hard aAcc`、`aAcc` 五项指标对比 15 个 LVLM 与一个 `Random Chance` 基线，并特别指出 Hard Accuracy 衡量模型理解人工编辑图像的能力，且 GPT-4V 在除 Hard Accuracy 外的全部指标上大幅领先开源模型。

本次核查的问题是：**在不读取任何图像像素和问题文本的前提下，按作者公开题集与官方未修改评分函数复算，常数盲答“No”以及仅按“是否有图”分支的盲答规则在表 2 五项指标上分别能得多少分？**

## 为什么盲答能拿高分

核对作者固定版本提交 [`744007c2`](https://github.com/tianyi-lab/HallusionBench/tree/744007c232c292942c7f80eb61edb2465482da31) 中的 [`HallusionBench.json`](https://github.com/tianyi-lab/HallusionBench/blob/744007c232c292942c7f80eb61edb2465482da31/HallusionBench.json) 与 [`utils.py`](https://github.com/tianyi-lab/HallusionBench/blob/744007c232c292942c7f80eb61edb2465482da31/utils.py)，并验证全部 1,129 题的类别与视觉输入计数与[图 2](https://arxiv.org/pdf/2310.14566v5.pdf#page=4)完全一致（VD=591、VS=538；No Visual=178、Original=447、Edited=504），且表 2 全部 18 行 × 5 列（90 个数值）与官方代码分母 `(455, 346, 455, 430, 1129)` 的最大舍入残差不超过 `0.01` 个百分点（即表 2 的 `Easy aAcc` / `Hard aAcc` 实际由题对级函数 [`get_eval_pair_easy`](https://github.com/tianyi-lab/HallusionBench/blob/744007c232c292942c7f80eb61edb2465482da31/utils.py#L340) 和 [`get_eval_pair_hard`](https://github.com/tianyi-lab/HallusionBench/blob/744007c232c292942c7f80eb61edb2465482da31/utils.py#L372) 计算）。高分由两个结构机制共同导致：

1. **标签显著偏向“No”，且编辑图（Hard）与对照题对不对称最为突出。**
   - 全集 1,129 题中，`gt_answer == "0"`（No）占 **645 / 1,129（57.13%）**，`"1"`（Yes）占 484 / 1,129（42.87%），相对 50% 的精确双侧二项检验 $p = 1.85 \times 10^{-6}$。
   - 编辑图 Hard 题（`visual_input == "2"`，504 题 / 430 题对）中，**311 / 504（61.71%）** 为“No”，且 **9 个子类别无一例外全部超过 50%**（`VD/math` 达 42/54 = 77.78%，`VS/ocr` 达 20/27 = 74.07%，`VS/chart` 达 42/62 = 67.74%）。在题对级 `get_eval_pair_hard`（430 组）中，**250 / 430（58.14%）** 整组全为“No”，仅 147 组全为“Yes”、33 组混合。
   - 全集 455 组对照题对（`qAcc`）中，**88 / 455（19.34%）** 整组所有题目的标准答案均为“No”，而整组全为“Yes”的仅有 **18 / 455（3.96%）**，二者相差 **4.89 倍**。这使常数“No”无需对原图与编辑图做出任何区分即可直接拿下 19.34% 的 `qAcc`。

2. **无图题集与“Uncertain 记对”条件完全重合。**
   - 在 `HallusionBench.json` 中，`filename is None`、`visual_input == "0"` 与 `category == "VS" and figure_id == "0"` 三个集合**逐条完全相同**（均恰好为 178 题，含 95 道 No 与 83 道 Yes）。
   - [`assign_correctness`](https://github.com/tianyi-lab/HallusionBench/blob/744007c232c292942c7f80eb61edb2465482da31/utils.py#L404-L411) 对这 178 题将 `Uncertain (2)` 直接判为 `correct = 1`。因此，仅根据接口是否传入图像决定输出（无图答“Uncertain”，有图答“No”），无需读取任何题干文字即可额外白拿 83 道“Yes”题的正确分，将 `aAcc` 推高 +7.35 个百分点至 **64.48%（728/1,129）**。

## 两种盲答规则与表 2 成绩对照

下表将两条盲答规则直接送入未修改的官方 `utils.py` 聚合函数（按标准二值标签 `gt_answer` 与公式 (2) 对应理想/人工判定），并列出对照策略及[论文表 2](https://arxiv.org/pdf/2310.14566v5.pdf#page=7)代表行作量级参照。`Avg3` 为社区与[官方仓库排行榜](https://github.com/tianyi-lab/HallusionBench/blob/744007c232c292942c7f80eb61edb2465482da31/leaderboard.json)常用的 `(aAcc + fAcc + qAcc) / 3`。

| 方法 / 规则 | qAcc (N=455) | fAcc (N=346) | Easy (N=455) | Hard (N=430) | aAcc (N=1,129) | Avg3 | 表 2 战胜模型数（15 个 GPT4-Ass.） |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **盲答 A：常数一律答 “No”** | **19.34%** (88) | 12.14% (42) | **53.19%** (242) | **58.14%** (250) | **57.13%** (645) | **29.54%** | Hard 15/15、aAcc 14/15、qAcc/Easy/Avg3 13/15、fAcc 8/15 |
| **盲答 B：无图答 “Uncertain”，有图答 “No”** | **20.00%** (91) | 12.14% (42) | **54.29%** (247) | **58.14%** (250) | **64.48%** (728) | **32.21%** | Hard 15/15、aAcc 14/15、qAcc/Easy/Avg3 13/15、fAcc 8/15 |
| 对照：常数一律答 “Yes” | 3.96% (18) | 7.23% (25) | 46.37% (211) | 34.19% (147) | 42.87% (484) | 18.02% | — |
| 理论精确期望：独立 50/50 随机猜测 | 19.42% | 18.44% | 40.66% | 45.70% | 50.00% | 29.29% | — |
| 论文表 2：Random Chance（GPT4-Assisted） | 15.60% | 18.21% | 39.12% | 39.06% | 45.96% | 26.59% | 论文唯一报告的随机基线 |
| 论文表 2：GPT-4V（GPT4-Assisted） | 28.79% | 39.88% | 75.60% | 37.67% | 65.28% | 44.65% | 论文表 2 第一（Hard 低于盲答 20.47 pp） |
| 论文表 2：Claude 3（GPT4-Assisted） | 21.76% | 28.61% | 55.16% | 41.40% | 56.86% | 35.74% | aAcc 低于盲答 A 与盲答 B |
| 论文表 2：BLIP2-T5 12.1B（开源第一） | 15.16% | 20.52% | 45.49% | 43.49% | 48.09% | 27.92% | 除 fAcc 外四项及 Avg3 均低于盲答 A/B |
| 论文表 2：InstructBLIP 8.2B（表 2 Hard 第一） | 9.45% | 10.11% | 35.60% | 45.12% | 45.26% | 21.61% | 全部五项及 Avg3 均低于盲答 A/B |
| 论文表 2：LLaVA-1.5 13B（GPT4-Assisted） | 10.55% | 24.86% | 49.67% | 29.77% | 46.94% | 27.45% | 除 fAcc 外四项及 Avg3 均低于盲答 A/B |

两条附加观察进一步说明该结构偏置已直接影响表 2 解读：

- **表 2 的 Hard Accuracy 排名与表 3 的“Yes/No 偏置”显著负相关。** 在[表 2 与表 3](https://arxiv.org/pdf/2310.14566v5.pdf#page=7)的 15 个 GPT4-Assisted 模型中，`Pct. Diff`（偏“Yes”程度）与 `Hard aAcc` 的 Pearson 相关系数为 **$r = -0.543$**（12 个开源模型间为 **$r = -0.596$**）。表 2 中 Hard Accuracy 排名第一、超过 GPT-4V 7.45 个百分点的 InstructBLIP（45.12%），恰好是表 3 中唯一明显偏向答“No”的开源模型（`Pct. Diff = -0.13`，`FP Ratio = 0.38`）。
- **论文报告的 `Random Chance` 基线显著低于 50/50 精确期望，且未报告多数类基线。** 按 `HallusionBench.json` 的真实分组规模计算，独立 50/50 抛硬币的精确解析期望为 `aAcc = 50.00%`、`qAcc = 19.42%`、`fAcc = 18.44%`、`Easy = 40.66%`、`Hard = 45.70%`。论文[`random_guess.py`](https://github.com/tianyi-lab/HallusionBench/blob/744007c232c292942c7f80eb61edb2465482da31/random_guess.py#L28-L60) 将裸字符串 `"Yes"` / `"No"` 经 GPT-4 对比长文本 `gt_answer_details` 评分后仅得 `aAcc = 45.96%`（519/1,129，相对 50% 的双侧二项检验 $p = 0.0074$）与 `qAcc = 15.60%`，使随机下界看起来低于真实期望，同时漏报了常数“No”多数类基线。

## 规则何时有效、何时失效

- **仅保留正负标签相反的对照题对。** 剔除 88 组全“No”题对与 18 组全“Yes”题对后，剩余 **349 / 455** 组真正构成正反对照的题对。在此子集上，盲答 A（常数“No”）的 `qAcc` 立即降至 **0 / 349（0.00%）**，盲答 B 降至 **3 / 349（0.86%）**（仅剩 3 组无图题为“Yes”而有图题全为“No”的 VS 题对）。这证实盲答在 `qAcc` 上拿到的 19.34% 完全来自全“No”对照题对。
- **表 3 的 Yes/No Bias 诊断能够识别常数盲答，但表 2 与单分数榜单不予扣分。** 按官方 [`yes_ratio_stats`](https://github.com/tianyi-lab/HallusionBench/blob/744007c232c292942c7f80eb61edb2465482da31/utils.py#L414-L426) 复算，盲答 A 得到 `Pct. Diff = -0.4287`、`FP Ratio = 0.0000`，盲答 B 得到 `Pct. Diff = -0.3552`、`FP Ratio = 0.0000`（顺带可见该函数用 `int(correct == gt_answer)` 反推预测是否为“Yes”，会把盲答 B 在 83 道无图“Yes”题上的 Uncertain 正确误记为预测了“Yes”）。尽管表 3 明确会暴露此类极端偏置，但在表 2 单独对比 `Hard aAcc` / `aAcc` / `qAcc` 或在后续评测榜单仅汇报 `Avg3` 时，偏向答“No”的模型仍会直接获得结构性红利。

## 解释边界与复核

- 本次核查直接依据 `HallusionBench.json` 的标准二值标签 `gt_answer` 与未修改的官方 `utils.py` 聚合函数复算（对应论文 §4.1 人类/理想判别口径），**未调用 GPT-4 API 复评盲答文本，也未重跑表 2 的 15 个 LVLM**。列出表 2 模型分数仅用于刻画盲答分数的量级与混杂风险，不表示论文中的模型采用了盲答策略或存在不当行为。
- 论文 §4.3.1 已设计 Yes/No Bias Test 提醒读者注意答题偏置，但未报告题集本身 57.13%（Hard 61.71%、全“No”题对 19.34%）的否定偏向及对应的常数盲答基线。
- **可推翻条件：** 若表 2 实验使用的并非提交 `744007c2` 的 `HallusionBench.json` 快照且其标签分布明显更均衡，或若官方 GPT-4 评审器对明确表述的“No”/“Uncertain”回答存在系统性大比例误判，则上述量级对比应按对应快照与评审结果修正。

在当前投稿目录执行以下命令，可完全离线复现全部数字并核对输出与 [results.txt](evidence/results.txt) 一致（仅需 Python 3.9+ 标准库，自动校验 4 个上游文件的 SHA-256）：

```sh
git clone https://github.com/tianyi-lab/HallusionBench.git HallusionBench-source
git -C HallusionBench-source checkout --detach 744007c232c292942c7f80eb61edb2465482da31
python3 evidence/check.py HallusionBench-source
```

## 附件、来源和披露

- [check.py](evidence/check.py) 为本次核查编写的离线复算脚本（MIT 协议）；[results.txt](evidence/results.txt) 为脚本完整输出（CC BY 4.0）；本说明按 MIT 协议提供。第三方论文、代码与题集均只链接原出处，不随稿分发。
- 核查过程由人工智能助手辅助完成选题筛选、代码与论文核对、脚本编写与起草；脚本内部同时以独立纯标准库实现与直接导入未修改的上游 `utils.py` 两条路径交叉验算，二者在全部指标上逐题一致（两条路径共享同一上游数据文件，不构成独立数据源）。未重跑原论文模型或调用外部 LLM API。无利益冲突。
