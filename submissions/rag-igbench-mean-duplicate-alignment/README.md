# 新主张 · [RAG-IGBench](https://arxiv.org/abs/2512.05119v1)

## 一句话标题

RAG-IGBench 五项均值把 Alignment 算了两次

## 一分钟读懂

RAG-IGBench 用五项分数评估多模态 RAG 回答，并在表 3 给出它们的 Mean。论文中的 GPT-4o 五项是 57.42、51.28、46.50、38.81、36.04，算术平均为 46.01。固定提交中的聚合脚本把 Alignment 加了两次，漏掉 ROUGE-1，实跑得到 42.288。这个反例证明脚本不能复现表中均值，但暂不能判断表 3 是否由另一份脚本生成。

## 原说法

论文第 3.4 节把 ROUGE-1、Edit Distance、Kendall Score、Alignment Score 和 CLIP Score 列为三类评估指标，表 3 的 Mean 汇总这五项。GPT-4o 行报告的 Mean 是 46.01。

## 动手核对

按表 3 的顺序，先算 57.42、51.28、46.50、38.81、36.04 的平均值，再按脚本第 25 行计算。只交换 ROUGE-1 的 57.42 与 Alignment 的 38.81，重复两次计算。哪一种结果会变？

## 核对结果

两行的五项均值都是 46.01。脚本在原行算出 42.288，低 3.722，交换两列后算出 49.732，高 3.722。偏差等于 (Alignment − ROUGE-1) / 5，两列相等时偏差为零。

## 证据边界

证据确认当前固定提交的聚合函数存在确定的指标遗漏和重复。它不单独证明论文表 3 的数字由这份脚本生成，也不估计完整模型排名会改变多少。需要作者提供生成表 3 时使用的脚本或原始逐样本结果，才能判断影响范围。

## 来源定位

论文 [arXiv 2512.05119v1](https://arxiv.org/abs/2512.05119v1)，第 3.4 节 PDF p.5 说明五项指标，第 3 表 PDF p.7 报告 GPT-4o 的五项与 Mean。源码固定提交 [10b39ee](https://github.com/USTC-StarTeam/RAG-IGBench/tree/10b39ee502de515b437d52c05b06fd3dd0078aa9)，文件 [`score/scores.py`](https://github.com/USTC-StarTeam/RAG-IGBench/blob/10b39ee502de515b437d52c05b06fd3dd0078aa9/score/scores.py) 第 11–25 行。论文 PDF 与源码 SHA-256、逐页定位见附件。

## 调查记录

### 补充对照

五项和中若用 Alignment 替代 ROUGE-1，分子净增两项之差，除以 5 就是偏差。仅交换这两列的合成对照保持五项和不变，偏差由 −3.722 变为 +3.722。原行来自论文，交换行只用于测试。另测仅 ROUGE-1 为 1 时脚本给出 0，等权均值应为 0.2。

### 版本与静态核对

- 代码固定在 `USTC-StarTeam/RAG-IGBench@10b39ee502de515b437d52c05b06fd3dd0078aa9`。第 11–17 行分别累加五个字段，第 25 行计算综合分时重复使用 Alignment，未计入 ROUGE-1。
- 论文固定为 arXiv `2512.05119v1`。用 `pdftotext -f 5 -l 5` 和 `pdftotext -f 7 -l 7` 逐页核对第 3.4 节和表 3。GPT-4o 的五项之和为 230.05，除以 5 为 46.01。

### AST 直跑见证

`evidence/witness.py` 只用 Python 标准库。它从固定 URL 下载源码，先校验 SHA-256，再用 `ast` 提取真实的 `main` 函数执行。见证覆盖表 3 数值、交换两列的合成对照、只含 ROUGE-1 的最小反例以及五项全为 1.0 的正常对照。原始输出见 `evidence/witness-output.txt`。

### 查重、替代解释与未做项

原查重摘要报告本地、在线登记库及 404 条 PR 零命中。登记库原始记录只列四个检索词，无法独立核实第五项，详见 `evidence/dedup-proof.txt`。未运行需要模型、图像或外部 API 的完整 RAG 评测，也未声称当前聚合脚本一定是论文表 3 的唯一生产路径。若另一份发布脚本正确平均五项，当前发现的影响仅限仓库中的这条聚合入口。

### 附件清单

- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt) 四重查重结论与查询范围，公开摘要。
- [`evidence/local-dedup-raw.txt`](evidence/local-dedup-raw.txt) 本地 cases 与 submissions 的逐关键词计数。
- [`evidence/registry-dedup-raw.txt`](evidence/registry-dedup-raw.txt) 原登记库检索词记录（仅四项，未列计数）。
- [`evidence/github-dedup-raw.txt`](evidence/github-dedup-raw.txt) 全量 PR 的逐关键词命中统计。
- [`evidence/dedup-input-sha256.txt`](evidence/dedup-input-sha256.txt) 查重摘要输入的 SHA-256。
- [`evidence/source-pdf-sha256.txt`](evidence/source-pdf-sha256.txt) 固定源码与论文 PDF 的 SHA-256、版本和位置。
- [`evidence/witness.py`](evidence/witness.py) 标准库 AST 见证脚本，不含上游源码副本。
- [`evidence/witness-output.txt`](evidence/witness-output.txt) 见证脚本原始输出。
- [`evidence/share-card.txt`](evidence/share-card.txt) 站点函数生成的分享卡原文。
- [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md) 分享卡校验与互动复测状态。

未附上游源码全文、整页 PDF 文本、题目原文或私人信息。原创正文、脚本与核验记录按 MITNC-1.0（No Claude）提供，原创结构化输出按 CC BY 4.0 提供。本调查仅使用 Codex（GPT-6.3 Astra）辅助核查与文字整理，未调用 Claude；本版分享卡由站点函数生成。

### 摘抄许可与人工核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅用于定位和核查，不重新授权。本版正文、摘抄、全部 10 份附件、互动步骤及分享卡的本人核对范围和利益关系声明均待投稿人确认。浏览器三步切换与复制回读待主代理复测。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/USTC-StarTeam/RAG-IGBench/blob/10b39ee502de515b437d52c05b06fd3dd0078aa9/score/scores.py#L25
定位 10b39ee5，scores.py 第 25 行
批注 分子第二次使用 Alignment，没有加入 ROUGE-1。
~~~
    print(f'integrated_score: {(total_align + total_ed + total_kendall + ⟦total_align⟧ + total_clip) / 5 / num}')
~~~
