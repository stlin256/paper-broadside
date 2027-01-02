# 纠错 · https://doi.org/10.1186/s13195-024-01638-x

## 一句话标题

摘要称三个因素与基底节铁沉积显著相关，表格里的 P 值却对不上

## 一分钟读懂

这项研究想知道哪些因素与脑小血管病患者基底节铁沉积有关。摘要说年龄、糖尿病、吸烟分别与苍白球、壳核、尾状核显著相关；但表格中年龄-苍白球是 P<0.001，不是摘要的 0.018；吸烟对应壳核而非尾状核。论文还写多重比较阈值为 P<0.0056，摘要三个 P 值都更大。表格中多数关联仍显著，但读者无法从摘要准确复述结果。

## 原说法

摘要 Results 写：年龄与苍白球（p=0.018）、糖尿病与壳核（p=0.011）、吸烟与尾状核（p=0.019）磁化率显著正相关。方法写多重比较用 Bonferroni 校正，显著性阈值 P<0.0056。

## 动手核对

打开 Table 3，找年龄-苍白球、糖尿病-壳核、吸烟-壳核三行的 P 值；再对照摘要的 0.018、0.011、0.019 和阈值 0.0056。先判断：哪些摘要 P 值低于阈值，哪些与表格不一致？

## 核对结果

Table 3 为年龄-苍白球 P<0.001、糖尿病-壳核 P=0.003、吸烟-壳核 P=0.003，且没有吸烟-尾状核行。摘要的 0.018、0.011、0.019 均大于 0.0056，却被写成显著；数值和吸烟对应部位均与表格不一致。

## 证据边界

摘要可能用了未校正或单因素模型，表格才是多因素校正结果；也可能摘要沿用了旧版分析。若作者给出摘要数值对应的模型、协变量和校正说明，应据此重判。现有材料不足以判断主结论错误，也不支持数据造假。

## 来源定位

https://alzres.biomedcentral.com/articles/10.1186/s13195-024-01638-x 2025-01-09 发表版，Abstract Results 段、Methods 的 Bonferroni 阈值段、Table 3 的 Globus pallidus / Putamen / Caudate nucleus 行。

## 调查记录

### 版本、主张与访问日期

- 论文：Gao Y, Liang C, Zhang Q, et al. *Brain iron deposition and cognitive decline in patients with cerebral small vessel disease: a quantitative susceptibility mapping study*. Alzheimer's Research & Therapy 17, 17 (2025). DOI 10.1186/s13195-024-01638-x，2025-01-09 发表。
- 访问日期：2026-12-31。核查对象为期刊网页版与 Table 3 页面；未取得个体数据或 SPSS 输出。
- 可证伪主张：论文摘要报告的三个回归 P 值（0.018、0.011、0.019）与同一论文 Table 3 的多因素回归 P 值、Bonferroni 阈值不一致，且吸烟对应的核团不同。
- 若摘要 P 值其实来自与 Table 3 不同的预先指定模型且文中明确说明，则本稿应改为“摘要与主表口径未交代清楚”，不能称为数值错误。

### 对照数据

摘要（Abstract → Results）：

- “Age had a significant positive impact on the susceptibility values of GP (p = 0.018), Put (p < 0.001), and CN (p < 0.001).”
- “A history of diabetes had a significant positive influence on the susceptibility values of Put (p = 0.011) and CN (p < 0.001).”
- “A smoking history had a significant positive association with the susceptibility values of CN (p = 0.019).”

Table 3（Determinants of the mean susceptibility values of altered brain regions: results of multiple linear regression analysis）：

| 核团 | 因素 | B | 标准化 B | T | P |
|---|---|---:|---:|---:|---:|
| Globus pallidus | Age | 1.446 | 0.242 | 3.822 | <0.001* |
| Putamen | Age | 1.562 | 0.409 | 7.122 | <0.001* |
| Putamen | Diabetes | 10.627 | 0.166 | 2.982 | 0.003* |
| Putamen | Smoke | 13.605 | 0.189 | 2.953 | 0.003* |
| Caudate nucleus | Age | 0.994 | 0.365 | 6.079 | <0.001* |
| Caudate nucleus | Diabetes | 10.182 | 0.223 | 3.834 | <0.001* |

Table 3 中没有“Caudate nucleus–Smoke”行。方法部分写：“Multiple comparison correction was applied using the Bonferroni correction, with a significance threshold set at P < 0.0056.”

### 复算与对照

1. 阈值比较：摘要给出的 0.018、0.011、0.019 均大于 0.0056；按论文自己声明的阈值，这三项都不应称为“significant”。
2. 数值对照：摘要年龄-GP 0.018 对应 Table 3 的 <0.001；糖尿病-Put 0.011 对应 0.003；吸烟在摘要中对应 CN、0.019，在 Table 3 中对应 Put、0.003。
3. 表格内部：Table 3 中 Put 的 Age、Diabetes、Smoke 三个 P 值均小于 0.0056，CN 的 Age、Diabetes 也小于 0.0056；因此表格支持“年龄、糖尿病、吸烟与部分基底节核团相关”的方向，但不支持摘要中的具体数值与吸烟部位。
4. 本稿的核对是文本/表格逐项对照，不是重新拟合回归；未使用原始 321 名受试者数据。

### 反向核查与替代解释

- 替代解释一：摘要 P 值来自单因素分析，Table 3 来自多因素分析。若如此，摘要应标明单因素口径，且不应在方法声明 Bonferroni 阈值后把大于阈值的 P 值写成显著；当前正文未说明。
- 替代解释二：摘要误贴了旧版分析或排版时串行。Table 3 的值与 Results 正文一致（年龄-GP <0.001、糖尿病-Put 0.003、吸烟-Put 0.003），说明主表与 Results 自洽，问题集中在摘要。
- 替代解释三：吸烟在 Table 3 只有 Put 行，可能是摘要把 Put 误写成 CN；无论哪种，摘要与主表至少有一处不匹配。
- 顺带观察到 Data availability 写 “No datasets were generated or analysed during the current study”，与论文分析 321 名受试者的事实不符，属另一处报告问题，未纳入本稿主结论。

### 未做项与影响边界

- 未取得原始数据、分析代码、Table 3 的完整模型输出或作者说明，无法确定摘要 P 值的真实来源。
- 未重跑回归，未评估该差异对论文其余结果（ANOVA、中介分析、结论）的影响。
- 不能据此推断研究结论错误、数据造假或作者动机；只能确认摘要与 Table 3/阈值声明不一致。

### AI 参与与利益关系

本稿由 AI 助手（WorkBuddy）检索期刊页面、摘录摘要与 Table 3、编写本地核对脚本并起草文字。操作者需在公开前逐项核对原文、表格与措辞。投稿人与论文作者无利益关系，未转载整篇论文或受版权保护的图表。

### 附件

- `evidence/check_pvalues.py`：把摘要与 Table 3 的转录值写入脚本并检查阈值/一致性，原创代码（MITNC-1.0）。
- `evidence/results.json`：脚本输出，原创数据（CC BY 4.0）。
- `evidence/commands.txt`：运行命令与输出。
- `evidence/SOURCE.md`：来源、版本、访问日期与摘录位置。
- `evidence/interactive_card_record.md`：互动卡三步核对记录。
- `evidence/share-card-preview.md`：可独立传播的证据卡复制文案。
