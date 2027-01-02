# LiveCodeBench 部分答案回显输入时，计分分母变小

## 一句话标题

LiveCodeBench 部分答案回显输入时，计分分母变小

## 一分钟读懂

LiveCodeBench 让模型预测程序输出。假设输入是 1，正确输出是 2。两次回答 2 和 1 时，评分器跳过回显输入的 1，只剩一次正确，得 1/1。若两次都回答 1，程序反而按原次数补两个失败，得 0/2。

## 原说法

论文第 6 页称，Code Execution 给出函数和测试输入，模型预测输出；只有 `assert f(input) == generated output` 通过才算正确。第 9 页把 Pass@1 说明为每题候选答案中正确结果的比例。

## 动手核对

分别给出两组回答 [2,1] 和 [1,1]。先去掉包含输入文本 1 的回答，若没有剩余，就按原回答数补失败。再试另一种算法，每次跳过都记一次失败。两组各有几次正确，分母是多少？

## 核对结果

部分回显时，公开程序得到 1/1，即 100%。每个跳过项都计失败的对照得到 1/2，即 50%。全部回显时两种口径都得到 0/2。

## 证据边界

把跳过项计失败是一种对照。输出也可能碰巧包含输入，逐条执行与直接记失败并不总相同。只运行了固定评分函数和合成样例，未重算 479 条样本或榜单。

## 来源定位

论文固定版 [arXiv:2403.07974v2](https://arxiv.org/pdf/2403.07974v2) 第 3、6、9 页。代码固定提交 [28fef95ea8c9f7a547c8329f2cd3d32b92c1fa24](https://github.com/LiveCodeBench/LiveCodeBench/tree/28fef95ea8c9f7a547c8329f2cd3d32b92c1fa24) 的 `lcb_runner/evaluation/compute_code_execution_metrics.py` 第 7–19、43–48 行。

## 调查记录

### 固定材料

- 论文为 *LiveCodeBench: Holistic and Contamination Free Evaluation of Large Language Models for Code*，arXiv:2403.07974v2。逐页使用 `pdftotext -f P -l P` 核对了第 3 页的 Code Execution 定义、第 6 页的执行断言口径、第 9 页的 Pass@1 说明，以及第 26 页附录 A.3 的 479 个样本与 85 个问题统计。
- 上游仓库固定提交为 `28fef95ea8c9f7a547c8329f2cd3d32b92c1fa24`。文件 `lcb_runner/evaluation/compute_code_execution_metrics.py` 的 SHA-256 为 `e63b6d29f12cc5206fd146b616312f305b8903b6459014d7bc6d51dfd6335980`。论文 PDF 的 SHA-256 与逐页摘录见 `evidence/source-hashes.txt`、`evidence/source-check.txt`。
- 评分路径在第 7–19 行构造 `execution_results`。第 12–13 行遇到 `i in g` 时不追加任何结果。第 43–48 行把剩余列表长度直接作为 Pass@1 的 `n`。`scenario_router.py` 第 206–215 行直接调用并打印该结果，没有下游补计。因此混合候选会缩小分母，错误回显不会计入失败数。

### 最小反例与对照

- 程序为 `def f(x): return x + 1`，输入为 `1`，真实输出为 `2`。
- 单独候选 `2` 走断言并通过，单独候选 `oops` 走断言并失败，二者是正常对照。
- 候选列表 `["2", "1"]` 中，`"1"` 包含输入文本。上游函数只返回 `[True]`。若将被跳过项计为失败，则得到 `[True, False]`。按同一 Pass@1 公式，前者为 1.0，后者为 0.5。
- 两次都回显输入，即 ["1","1"]，没有任何结果留下。第 17–18 行按原长度补两个失败，分母恢复为 2，得到 0/2。见证对照三种算法，分别是上游过滤、跳过计失败、逐候选检查等式。第 45–47 行的单题 Pass@1 按正确数除以返回长度独立复算，未运行整条评测流水线。空候选列表分母为零，复算值留空。
- 当输入为空字符串时，Python 的 `"" in g` 对任何答案都为真。见证脚本显示正确候选 `2` 被跳过并记为 `False`，对照逐候选检查预设输出与候选的等式则为 `True`。这属于边界异常，不代表公开数据一定含空输入。

复跑命令为 `python3 -S evidence/witness.py --upstream <compute_code_execution_metrics.py> --output evidence/witness-output.json`。

### 查重记录

写稿前完成四重实时查重，原始记录在 `evidence/dedup-proof.txt`。本地 `data/cases` 与 `submissions` 精确检索论文标题、arXiv 编号、上游仓库和评分文件名为零命中。根路径 `https://stlin256.github.io/paper-broadside/registry.json` 为零命中。命令 `gh api --paginate "repos/stlin256/paper-broadside/pulls?state=all&per_page=100" --jq '.[].title'` 读取 371 个标题，精确检索为零命中。一次宽泛关键词误命中其他投稿的通用短语，已在记录中更正，不属于同题重复。

### 附件清单

- `evidence/dedup-proof.txt`，四重查重原始记录。
- `evidence/witness.py`，仅标准库的 AST 见证脚本。通过 `--upstream` 读取外部固定上游文件，先核 SHA-256，再提取并执行真实 `evaluate_score`，不复制上游源码。
- `evidence/witness-output.json`，正常、反例和边界分支的机器可读结果。
- `evidence/witness-run.txt`，见证脚本实跑输出。
- `evidence/source-check.txt`，固定 PDF 页码、章节、代码行号和提交核对摘录。
- `evidence/source-hashes.txt`，论文 PDF 与上游评分文件的 SHA-256。
- `evidence/word-counts.json`，八段正文严格字数核验，CC BY 4.0。
- `evidence/LICENSE.txt`，分层许可声明，MITNC-1.0（No Claude）。
- `evidence/share-card.txt`，本版复制卡由仓库函数生成，浏览器复测待完成。
- `evidence/interactive-card-record.md`，复制卡校验及待复测说明。

### 许可与 AI 披露

上游短摘抄及分享卡中的对应引文保留原许可与语境，不重新授权。原创部分的许可不涵盖这些引文。本版由 Codex GPT-6.3 Astra 补充对照与摘抄，浏览器复测、本人利益关系和附件许可及脱敏确认均待完成。

本目录原创代码和文档按 [MITNC-1.0（No Claude）](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 提供，原创结构化元数据按 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 提供。第三方论文、仓库和数据未全文收录，列出固定链接、哈希与必要短摘抄，并遵守其原许可。选题、检索、逐页核对、AST 见证脚本、实跑和撰稿使用 Codex GPT-6.3 Astra，未使用 Claude。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/LiveCodeBench/LiveCodeBench/blob/28fef95ea8c9f7a547c8329f2cd3d32b92c1fa24/lcb_runner/evaluation/compute_code_execution_metrics.py#L17-L18
定位 28fef95，compute_code_execution_metrics.py 第 17–18 行
批注 只有结果列表为空才按原候选数补失败。第 46 行用补齐或过滤后的长度作分母。
~~~
    if ⟦len(execution_results) == 0⟧:
        execution_results = [False] * len(gs)
~~~
