# 纠错 · https://doi.org/10.1186/s13244-024-01809-2

## 一句话标题

正文把 N-DLs 的 95% 区间写成 0.67–0.69，0.81 不在里面

## 一分钟读懂

这项研究用多期 CT 的影像组学和深度学习区分胃异位胰腺与胃间质瘤。正文 Results 说 N-DLs 的 AUROC 为 0.81（95% CI 0.67–0.69），但 0.81 不在这个区间里；同一论文 Table 2 写的是 0.81（0.67–0.96）。这属于正文误报，Table 2 的数值和模型比较不受影响；读者若只看正文会引用错误区间。

## 原说法

Results 的 DLs performance 段写：“In the DL analysis, the non-contrast phase ... achieving an AUROC of 0.81 (0.67–0.69) and an accuracy of 0.77.” Table 2 的 N-DLs 行写 0.81 (0.67–0.96)。

## 动手核对

打开 Results 的 DLs performance 段，找 N-DLs 的 0.81 与括号；再打开 Table 2 的 N-DLs 行。比较两个上限，判断 0.81 是否落在 0.67–0.69 与 0.67–0.96 内。

## 核对结果

复算：0.67–0.69 不包含 0.81；0.67–0.96 包含 0.81。两处点估计和准确率 0.77 相同，只有上限 0.69/0.96 不同，说明正文或表格至少一处误报；表 2 的 AUROC、敏感度、特异度与 F1 不受影响。

## 证据边界

可能正文把 0.96 误排成 0.69，或表格在发表后修正；未联系作者，未取得原始输出。只能确认正文与 Table 2 对同一模型的区间不一致，不能据此判断 N-DLs 的真实 CI 或模型优劣；主结论未受此笔误影响。

## 来源定位

https://insightsimaging.springeropen.com/articles/10.1186/s13244-024-01809-2 2024-09-19 发表版，Results 的 DLs performance 段与 Table 2 的 Deep learning / N-DLs 行。

## 调查记录

### 版本、主张与访问日期

- 论文：Sun K, Wang Y, Shi R, Wu S, Wang X. *An ensemble machine learning model assists in the diagnosis of gastric ectopic pancreas and gastric stromal tumors*. Insights into Imaging 15, 225 (2024), 2024-09-19 发表，DOI 10.1186/s13244-024-01809-2。
- 访问日期：2026-12-31。核查对象为 SpringerOpen 网页版 Results、Table 2、Table 3；未取得补充材料、代码或原始预测。
- 可证伪主张：正文 N-DLs 的 AUROC 95% CI 0.67–0.69 与其点估计 0.81 不相容，且与 Table 2 的 0.67–0.96 不一致。

### 原文对照

- Results → DLs performance：“In the DL analysis, the non-contrast phase exhibited superior generalization and robustness, achieving an AUROC of 0.81 (0.67–0.69) and an accuracy of 0.77.”
- Table 2（Comparison of performance between different diagnostic models）Deep learning 部分：
  - N-DLs: AUROC 0.81 (0.67–0.96), Acc 0.77, Sen 0.80, Spe 0.76, F1 0.71。
  - A-DLs: 0.74 (0.56–0.92), Acc 0.84, Sen 0.60, Spe 0.97, F1 0.72。
  - V-DLs: 0.78 (0.62–0.95), Acc 0.80, Sen 0.67, Spe 0.86, F1 0.69。
  - D-DLs: 0.69 (0.51–0.87), Acc 0.80, Sen 0.40, Spe 1.00, F1 0.57。
- 融合模型 Rs-DLs-M 在 Table 2 为 AUROC 0.90 (0.79–1.00)，Acc 0.89，Sen 0.87，Spe 0.90，F1 0.84；正文与 Discussion 均以此作为最佳模型，且与 V-Rs、N-DLs 的 DeLong 检验 p=0.56、0.37（无显著差异）。

### 复算

附件 `evidence/check_ci.py` 把两个区间与点估计 0.81 作包含检查：

- `0.67 <= 0.81 <= 0.69` 为 False；区间宽度仅 0.02，且上限低于点估计；
- `0.67 <= 0.81 <= 0.96` 为 True；与 Table 2 的准确率 0.77、敏感度 0.80、特异度 0.76 一并核对无内部矛盾；
- 因此这是正文与表格之间的单点不一致，Table 2 的数值看起来自洽，正文的 0.67–0.69 是可疑文本。

### 反向核查与替代解释

- 替代解释一：网页抓取把 0.96 转成了 0.69。已对 SpringerOpen 网页正文和 Table 2 页面分别核对，正文确为 0.67–0.69、表格确为 0.67–0.96；但未取得 PDF，不能排除 HTML 与 PDF 不同。
- 替代解释二：Table 2 是后来修正版，正文未同步更新。若如此，应以更正/版本记录为准；论文未提供勘误说明。
- 替代解释三：正文的 0.67–0.69 可能对应另一个模型或另一个指标（例如准确率 0.77），但句子明确写的是 N-DLs 的 AUROC，不能直接对应。
- 该差异不影响 Table 2 的融合模型与单模态比较、DeLong 检验或论文主要结论；也不能证明 N-DLs 的真实 CI 是 0.67–0.96（需作者原始输出确认）。

### 未做项与影响边界

- 未取得原始预测、代码或作者说明，未重算 AUROC/CI；
- 未核对 PDF 与出版商更正，未检查 Table 3 的全部数值；
- 未联系作者，未评估读者引用错误区间后的实际影响。

### AI 参与与利益关系

本稿由 AI 助手（WorkBuddy）读取 SpringerOpen 网页正文与 Table 2、编写区间检查脚本并起草。操作者需核对原文与 PDF 后再决定公开。投稿人与论文作者无利益关系，未转载论文图片或整表。

### 附件

- `evidence/check_ci.py`：区间包含检查脚本，原创代码（MITNC-1.0）。
- `evidence/results.json`：脚本输出（CC BY 4.0）。
- `evidence/commands.txt`：运行命令与输出。
- `evidence/SOURCE.md`：来源与版本。
- `evidence/interactive_card_record.md`：互动卡三步核对记录。
- `evidence/share-card-preview.md`：可独立传播的证据卡复制文案。
