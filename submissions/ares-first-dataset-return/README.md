# 新主张 · ARES 多数据集评测返回值错位

## 一句话标题

ARES 汇总函数可能把后一个数据集结果取成第一个

## 一分钟读懂

ARES 按评测集生成 RAG 分数。固定旧版外层在首轮 L165 直接返回，不能自然进入第二轮；内层连续两轮复用列表时仍取 `[0]`。见证按 A→B 与 B→A 连续调用真实内层，旧版第二轮恒返回首轮；仅 `ground_truth_available` 为真时才追加并返回真值数值，修复改为 `[-1]`。

## 原说法

论文第 3.3 节说明 ARES 为每个 RAG 系统生成分数和置信区间，并据此比较系统；Table 1 按 NQ、HotpotQA、WoW、FEVER、MultiRC、ReCoRD 等评测集分别列出结果。多数据集结果应保持对应关系。

## 动手核对

先静态检查固定旧版 `rag_scoring.py` 的循环与 L165 返回位置，以及内层五个列表的取值表达式。随后从空列表起步，按 A→B 与 B→A 顺序连续两轮调用真实内层函数，并增设无标签对照，核对返回值与真值键。

## 核对结果

AST 确认旧版外层 L165 在循环内返回，修复版移至循环外。连续两轮内层见证中，A→B 旧版误返 A(0.2/4)，B→A 误返 B(0.8/5)，修复版均返当轮并带 `Evaluation_Set`；无标签时真值键为 `None`。

## 证据边界

主结论收窄为内层复用多轮列表时的条件性 `[0]` 缺陷；固定旧版外层不能自然进入第二轮。Issue #50 反映 PyPI 0.6.1 现象，不替代本次固定源码核对。无标签时仍返回两个真值键但值为 `None`。未重跑模型或论文表格。

## 来源定位

[论文](https://arxiv.org/abs/2311.09476v2)；[缺陷提交](https://github.com/stanford-futuredata/ARES/commit/86f1c3d7d022de8fcaddb623bac758fb0c592507) 内层 L1240–1246、外层 `rag_scoring.py` L70–165；[修复提交](https://github.com/stanford-futuredata/ARES/commit/8396a800cd67d193e32c1c5241bc37dab6cc800d)；[Issue #50](https://github.com/stanford-futuredata/ARES/issues/50)（PyPI 0.6.1 双数据集错误）。

## 调查记录

### 固定版本与调用链

论文固定为 arXiv:2311.09476v2。代码固定为 `stanford-futuredata/ARES` 的 `86f1c3d7d022de8fcaddb623bac758fb0c592507`。`rag_scoring.py` 的旧版 `rag_scoring_config` 在 `evaluation_datasets` 循环首轮末 L165 直接 `return`，因此固定旧版不能自然进入第二轮。内层 `evaluate_and_scoring_data` 在本轮把新值追加到五个共享列表，随后对前三个字段固定取 `[0]`；当 `ground_truth_available` 为真时才追加并返回 `Ground_Truth_Performance` 与 `ARES_LLM_Judge_Accuracy_on_Ground_Truth_Labels` 两个真值指标的数值（为假时仍返回这两个键且值为 `None`）。因此 `[0]` 构成条件性内层缺陷，不应描述为固定旧版外层自然多轮重复返回。上游 Issue #50 记录了 PyPI `ares-ai==0.6.1` 双数据集重复输出，提交 `8396a800cd67d193e32c1c5241bc37dab6cc800d` 改为取 `[-1]` 并加入 `Evaluation_Set`，已合入主干。

### 最小对照与实测

见证脚本通过 `urllib` 在线拉取两个固定提交的内层文件和 `rag_scoring.py`，先做 SHA-256 校验，再用 `ast` 静态核对外层返回位置，随后从五个空列表起步连续两轮调用真实 `evaluate_and_scoring_data`：数据集 A（`first.tsv`，区间 `[0.1,0.3]` 对应均值 `0.2`，4 条二元标签 `[1,0,0,0]` 对应比例 `0.25`，预测固定为 1 时准确率 `0.25`）与数据集 B（`second.tsv`，区间 `[0.7,0.9]` 对应均值 `0.8`，5 条二元标签 `[1,1,1,1,0]` 对应比例 `0.8`，预测固定为 1 时准确率 `0.8`）。在 A→B 顺序中，旧版第二轮返回 A（`0.2/4/0.25/0.25`），修复版返回 B（`0.8/5/0.8/0.8` 与 `Evaluation_Set=second.tsv`）；在 B→A 顺序中，旧版第二轮返回 B（`0.8/5/0.8/0.8`），修复版返回 A（`0.2/4/0.25/0.25` 与 `Evaluation_Set=first.tsv`）。无标签对照中，两版均保留两个真值键且返回 `None`。输入为内部一致的原创桩数据，不是论文实验成绩。

### 论文与反向核查

已下载并逐页核对论文 PDF。p.1 和 §3.3 说明 ARES 需要为每个 RAG 系统生成评分与置信区间，Table 1 分开列出多个评测集。该口径要求多数据集结果保持对应。Issue #50 的 PyPI 0.6.1 运行记录与该口径冲突，但固定旧版外层提前返回和内层条件性 `[0]` 必须分开陈述。单数据集路径、修复提交、顺序交换对照、无标签对照与上游 Issue 均已反查。未把本缺陷外推为论文表格数值变化，也未声称作者造假。

### AI 与许可披露

全程仅使用 Codex（GPT-6.3 Astra）协助检索、源码追踪、PDF 核对、AST 见证和起草，未使用 Claude。无与 ARES 作者团队的已知利益关系。原创代码与文档按 MITNC-1.0（No Claude）提供，原创数据按 CC BY 4.0 提供，第三方论文和代码保留原许可并仅以公开链接、行号与哈希定位；末尾摘抄只保留固定提交的短代码片段，保留其原许可与上下文，不替代上游许可。

本次修订的 `share-card.txt` UTF-8 字节 SHA-256 为 `076ff6151411341c5bbd662b91f03f6ee67d5408af51a457764958c184d996a1`，文件无末尾换行。

### 附件清单

- [witness.py](evidence/witness.py)　原创标准库见证脚本。在线拉取并校验缺陷、修复两个提交及外层调用链，按 A→B、B→A 连续两轮及无标签对照 AST 直跑真实函数。按 MITNC-1.0（No Claude）提供。
- [witness-output.txt](evidence/witness-output.txt)　`witness.py` 原始输出，含哈希、外层返回行号与三组对照结果。按 CC BY 4.0 提供原创数据。
- [dedup-proof.txt](evidence/dedup-proof.txt)　四重实时查重结果，含本地目录、登记库根路径和 GitHub 全量 PR 的零命中记录。按 MITNC-1.0（No Claude）提供原创文档。
- [source-hashes.txt](evidence/source-hashes.txt)　固定提交、公开链接、行号与 SHA-256 定位，不含上游源码副本。按 MITNC-1.0（No Claude）提供原创文档。
- [pdf-check.txt](evidence/pdf-check.txt)　论文版本、PDF SHA-256、逐页核对方法和原创摘要，不含 PDF 或整页文本。按 MITNC-1.0（No Claude）提供原创文档。
- [share-card.txt](evidence/share-card.txt)　本地 Astro `/contribute/` 复制证据卡原文。按 MITNC-1.0（No Claude）提供原创记录。
- [interactive-card-record.md](evidence/interactive-card-record.md)　本地 Astro `/contribute/` 三步互动核验记录。按 MITNC-1.0（No Claude）提供原创记录。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/stanford-futuredata/ARES/blob/86f1c3d7d022de8fcaddb623bac758fb0c592507/ares/RAG_Automatic_Evaluation/LLMJudge_RAG_Compared_Scoring.py#L1241-L1244
定位 86f1c3d7，LLMJudge_RAG_Compared_Scoring.py 第 1241–1244 行
批注 旧版从共享列表固定取首项，且真值指标只有在标签可用时才取数值；交换数据集顺序可检验首项是否随顺序移动。
~~~
        "ARES_Prediction": LLM_judge_ratio_predictions⟦[0]⟧ if LLM_judge_ratio_predictions else None,
        "ARES_Confidence_Interval": ppi_confidence_intervals[0] if ppi_confidence_intervals else None,
        "Number_of_Examples_in_Evaluation_Set": validation_set_lengths[0] if validation_set_lengths else None,
        "Ground_Truth_Performance": validation_set_ratios[0] if ground_truth_available and validation_set_ratios else None,
~~~
