# ciFAIR（arXiv:1902.00423v2 / Journal of Imaging 2020）摘要声称分类准确率相对下降 9%–14%，按表 2 重算实为 0.31%–4.88%

对 Björn Barz 与 Joachim Denzler 的论文 *Do We Train on Test Data? Purging CIFAR of Near-Duplicates*（[arXiv:1902.00423v2](https://arxiv.org/abs/1902.00423v2)，2020-06-02；期刊正式版 *Journal of Imaging* 2020, 6(6):41，[DOI: 10.3390/jimaging6060041](https://doi.org/10.3390/jimaging6060041)，2020-06-02）摘要、第 5 节与表 2 的全部 12 组实验重算显示：**摘要声称的“分类准确率相对原性能下降 9%–14%”与表 2 数值不符**。按表 2 重算，12 组实验的**分类准确率相对降幅为 0.31%–4.88%**（CIFAR-10 为 0.31%–0.55%，CIFAR-100 为 2.81%–4.88%）；表 2 中 `Rel. Gap` 列（**7.69%–13.67%**）实际是以**原分类错误率**为分母计算的**错误率相对增幅**。该措辞偏差仅支持修正摘要的指标表述，不推翻论文关于 CIFAR 测试集重复图像会高估模型泛化表现的核心结论。

## 论文具体说了什么

以下摘录核对自 [arXiv:1902.00423v2 HTML](https://arxiv.org/html/1902.00423v2)（2020-06-02），并与同期发表的 MDPI 正式版 [Journal of Imaging 2020, 6(6):41](https://www.mdpi.com/2313-433x/6/6/41) 交叉比对确认一致：

- **摘要（Abstract）**：
  > "We find a significant drop in classification accuracy of between 9% and 14% relative to the original performance on the duplicate-free test set."
- **第 5 节（Re-evaluation of the State of the Art）**：
  > "The results are given in Table 2. Besides the absolute error rate on both test sets, we also report their difference (“gap”) in terms of absolute percent points, on the one hand, and relative to the original performance, on the other hand. On average, the error rate increases by 0.41 percent points on CIFAR-10 and by 2.73 percent points on CIFAR-100. The relative difference, however, can be up to 12%."
  （MDPI 正式版末句措辞为 *"The relative difference, however, can be as high as 12%."*，表 2 全部 12 组数值与 arXiv v2 完全一致。）
- **表 2 标题（Table 2）**：
  > "Table 2: Classification error rate of various CNN architectures on the original CIFAR test sets and the modified ciFAIR test sets."

## 指标公式与全部 12 组实验重算

设某模型在原 CIFAR 测试集上的分类错误率为 $e_0$，在去重后的 ciFAIR 测试集上的分类错误率为 $e_1$（单位均为百分数），则对应分类准确率分别为 $a_0 = 100\% - e_0$ 与 $a_1 = 100\% - e_1$：

- **绝对差（Gap，百分点）**：
  $$\Delta = e_1 - e_0 = a_0 - a_1$$
- **表 2 `Rel. Gap` 所用公式（错误率相对增幅，以原错误率 $e_0$ 为分母）**：
  $$\delta_{\mathrm{err}} = \frac{e_1 - e_0}{e_0} \times 100\%$$
- **分类准确率相对降幅（以原准确率 $a_0$ 为分母）**：
  $$\delta_{\mathrm{acc}} = \frac{a_0 - a_1}{a_0} \times 100\% = \frac{e_1 - e_0}{100\% - e_0} \times 100\%$$

对表 2 全部 6 个 CNN 架构 × 2 个数据集（共 12 组实验）逐行重算结果如下：

| 数据集 | 模型 | 原错误率 $e_0$ | ciFAIR 错误率 $e_1$ | 绝对差 $\Delta$ (pp) | 表 2 `Rel. Gap` | 重算错误率相对增幅 $\delta_{\mathrm{err}}$ | 原准确率 $a_0$ | ciFAIR 准确率 $a_1$ | 重算准确率相对降幅 $\delta_{\mathrm{acc}}$ |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CIFAR-10 | Plain-11 | 5.91% | 6.43% | 0.52 | 8.80% | 8.80% | 94.09% | 93.57% | **0.55%** |
| CIFAR-10 | ResNet-110 | 5.26% | 5.77% | 0.51 | 9.70% | 9.70% | 94.74% | 94.23% | **0.54%** |
| CIFAR-10 | WRN-28-10 | 3.89% | 4.25% | 0.36 | 9.25% | 9.25% | 96.11% | 95.75% | **0.37%** |
| CIFAR-10 | DenseNet-BC (L=190, k=40) | 3.90% | 4.20% | 0.30 | 7.69% | 7.69% | 96.10% | 95.80% | **0.31%** |
| CIFAR-10 | ResNeXt-29 (8x64d) | 3.56% | 3.95% | 0.39 | 10.96% | 10.96% | 96.44% | 96.05% | **0.40%** |
| CIFAR-10 | PyramidNet-272-200 | 3.58% | 4.00% | 0.42 | 11.73% | 11.73% | 96.42% | 96.00% | **0.44%** |
| CIFAR-100 | Plain-11 | 27.82% | 31.34% | 3.52 | 12.65% | 12.65% | 72.18% | 68.66% | **4.88%** |
| CIFAR-100 | ResNet-110 | 26.05% | 29.24% | 3.19 | 12.25% | 12.25% | 73.95% | 70.76% | **4.31%** |
| CIFAR-100 | WRN-28-10 | 18.95% | 21.48% | 2.53 | 13.35% | 13.35% | 81.05% | 78.52% | **3.12%** |
| CIFAR-100 | DenseNet-BC (L=190, k=40) | 18.62% | 21.02% | 2.40 | 12.89% | 12.89% | 81.38% | 78.98% | **2.95%** |
| CIFAR-100 | ResNeXt-29 (8x64d) | 18.38% | 20.84% | 2.46 | 13.38% | 13.38% | 81.62% | 79.16% | **3.01%** |
| CIFAR-100 | PyramidNet-272-200 | 17.05% | 19.38% | 2.33 | 13.67% | 13.67% | 82.95% | 80.62% | **2.81%** |

### 核查结论汇总

1. **指标口径混淆（核心问题）**：全部 12 组实验中，表 2 的 `Rel. Gap` 列与 $(e_1 - e_0)/e_0$ 精确一致（四舍五入至两位小数后无一例外），说明表 2 计算的是**分类错误率的相对增幅**（7.69%–13.67%），而非摘要所说的“分类准确率相对降幅（drop in classification accuracy ... relative to the original performance）”。由于原模型在 CIFAR-10 上准确率已高达 94.09%–96.44%、在 CIFAR-100 上为 72.18%–82.95%，分母由错误率（3.56%–27.82%）换为准确率后，真实的准确率相对降幅仅为 **0.31%–4.88%**（CIFAR-10 上为 0.31%–0.55%，相差约 16–27 倍）。
2. **区间边界与正文小幅不一致（次要观察）**：
   - 摘要所写区间为 **9%–14%**，即使按错误率相对增幅口径，CIFAR-10 上仍有 2 个模型低于 9%（DenseNet-BC 为 7.69%、Plain-11 为 8.80%）。
   - 第 5 节正文称平均错误率分别增加 0.41 与 2.73 个百分点（6 模型算术均值分别为 0.4167 pp 与 2.7383 pp，符合截断至两位小数），但紧接着称相对差异“最高可达 12%（can be up to 12% / can be as high as 12%）”，而表 2 中 CIFAR-100 全部 6 个模型的 `Rel. Gap` 均高于 12%（12.25%–13.67%，仅 CIFAR-10 最高为 11.73%）。

## 可重复复核脚本

无需任何外部依赖，使用 Python 3 直接运行以下代码即可复现上表全部数值与校验断言：

```python
rows = [
    ("Plain-11", 5.91, 6.43, 0.52, 8.80, 27.82, 31.34, 3.52, 12.65),
    ("ResNet-110", 5.26, 5.77, 0.51, 9.70, 26.05, 29.24, 3.19, 12.25),
    ("WRN-28-10", 3.89, 4.25, 0.36, 9.25, 18.95, 21.48, 2.53, 13.35),
    ("DenseNet-BC (L=190, k=40)", 3.90, 4.20, 0.30, 7.69, 18.62, 21.02, 2.40, 12.89),
    ("ResNeXt-29 (8x64d)", 3.56, 3.95, 0.39, 10.96, 18.38, 20.84, 2.46, 13.38),
    ("PyramidNet-272-200", 3.58, 4.00, 0.42, 11.73, 17.05, 19.38, 2.33, 13.67),
]

acc_rel_drops = []
err_rel_incs = []

for model, e10, f10, g10, r10, e100, f100, g100, r100 in rows:
    for ds, e0, e1, tab_gap, tab_rel in [
        ("CIFAR-10", e10, f10, g10, r10),
        ("CIFAR-100", e100, f100, g100, r100),
    ]:
        gap = round(e1 - e0, 2)
        rel_err = round((e1 - e0) / e0 * 100, 2)
        rel_acc = round((e1 - e0) / (100.0 - e0) * 100, 2)
        assert gap == tab_gap, (ds, model, gap, tab_gap)
        assert rel_err == tab_rel, (ds, model, rel_err, tab_rel)
        err_rel_incs.append((rel_err, ds, model))
        acc_rel_drops.append((rel_acc, ds, model))
        print(f"{ds:9s} | {model:26s} | err_rel={rel_err:5.2f}% | acc_rel={rel_acc:4.2f}%")

print("Error rate rel. increase range:", min(err_rel_incs), "to", max(err_rel_incs))
print("Accuracy rel. drop range:      ", min(acc_rel_drops), "to", max(acc_rel_drops))
```

## 替代解释与证据边界

- **最可能的成因**：摘要写作时将“分类性能下降（drop in classification performance）”口语化写成了“分类准确率下降（drop in classification accuracy）”，同时沿用了表 2 中以**错误率**为基准计算的相对增幅范围（并粗略取整为 9%–14%）。
- **不推翻的结论**：在错误率视角下，去重确实使 6 个主流 CNN 在 CIFAR-10 与 CIFAR-100 上的错误率相对上升 7.69%–13.67%（CIFAR-100 绝对降幅达 2.33–3.52 个百分点），且论文第 3.3 节指出 ResNet-110 在含训练重复的测试子集上错误率显著低于全集。因此本核查仅支持将摘要措辞更正为“错误率相对上升约 7.7%–13.7%（对应准确率相对下降 0.31%–4.88%）”，**不构成对原论文核心实验结论或学术诚信的否定**。
- **已核对与未做事项**：已核对 arXiv:1902.00423v2 原文与 MDPI *Journal of Imaging* 2020 正式版全文及表 2 数值，未见已发布的更正勘误；本次未重新训练 6 个 CNN 模型或独立复跑 ciFAIR 评测脚本。

## 查重、AI 参与与许可披露

- **查重**：已检索 `stlin256/paper-broadside` 登记库（`data/cases/`）与全部 135 条历史及开放 PR，未发现针对 `arXiv:1902.00423` / `ciFAIR` 的同题投稿。
- **AI 参与说明**：初步选题、重算与摘要起草由 OpenAI Codex（GPT-6）完成；随后由 Antigravity（Google Gemini）独立核对 `arXiv:1902.00423v2`、*Journal of Imaging* 2020 正式版原文与表 2 全部 12 组数据，并补全可复核正文与 Python 验证脚本。未做独立模型训练复现。
- **利益关系与许可**：投稿人与论文作者无相关利益冲突，已核对并同意公开。同意原创文档与代码按 [MITNC-1.0（No Claude）](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 授权，原创整理数据按 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 授权；第三方论文摘录保留原许可。
