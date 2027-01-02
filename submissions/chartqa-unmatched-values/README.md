# ChartQA 表格多余数值可零惩罚得满分

## 一句话标题
ChartQA 未匹配值按单位惩罚时才是 0.6667

## 一分钟读懂
ChartQA 固定代码对长方形成本矩阵做线性分配，只累加已匹配项再除以 K=max(N,M)。当仍有非空且完全匹配的子集时，额外或缺失值可不产生成本而得 1.0。`0.6667` 是把每个未匹配值按单位成本补入 K×K 方阵的明确假设，不是论文明示的单独罚值。过滤后预测全空时，固定入口第 56 行直接得 0，不进入 `compute_score`。

## 原说法
论文附录 A.3 规定每张图的数值匹配使用 K=max(N,M) 的方阵指派，Overall Score 对每张图的最小成本除以 K 后取平均，覆盖预测值比真值多或少的情况。

## 动手核对
取真值 `[10,20]` 和预测 `[10,20,999]`，用外部固定文件运行 `PYTHONDONTWRITEBYTECODE=1 python3 /path/to/witness.py --upstream /path/to/evaluate_data_extraction.py`，比较上游分数与单位未匹配惩罚假设，再换成缺一个预测值；另看空预测在入口第 56 行的 0 分分支。

## 核对结果
非空完全匹配子集加一项或缺一项时，固定 `compute_score` 都返回 1.0。按单位未匹配惩罚假设，两个对三个的对照为 0.6667，差值 0.3333。过滤后预测全空则由第 56 行直接返回 0。

## 证据边界
`0.6667` 依赖每个未匹配值成本为 1 的示例假设，论文未单列该罚值。结论只观察固定代码的匹配项累计和空预测入口，不能把假设写成论文唯一口径。

## 来源定位
https://arxiv.org/pdf/2203.10244v1 论文 v1，附录 A.3，PDF 第 14 页。 https://github.com/vis-nlp/ChartQA/tree/044eabfc306abfe9340c5741f0093aefc5973d06 固定提交，`Data Extraction/evaluate_data_extraction.py` 第 13–18、21–26、56–61 行，SHA-256 为 `778d2fa8c5a3824501c0e4e05f35252ca4e1e77e8b60d60bc5cc6fb2fdfca94d`。

## 调查记录
### 静态核对
固定代码建立 `(len(gt), len(pred))` 长方形成本矩阵，调用长方形线性分配，只返回 `min(N,M)` 对索引，再用 `max(N,M)` 作分母。第 56 行在过滤后预测为空时先返回 0。见证脚本从固定文件提取 `distance`、`compute_cost_matrix` 和 `compute_score`，未复制上游源码。

### 最小实跑
`evidence/witness.py` 只用 Python 标准库和小型矩阵、穷举指派桩。输出记录等长正常、等长错值、额外预测、缺失预测和单位未匹配惩罚假设。`empty_prediction_guard` 明确记录第 56 行的 0 分路径及未调用 `compute_score`。

### 查重与附件
`evidence/dedup-proof.txt` 记录本地 cases/submissions、在线 registry、全部 PR 标题和隐私扫描。未随包放入第三方 PDF 或源码。互动记录、分享卡、运行输出、来源检查和字数统计均已更新。与论文作者、ChartQA 项目维护者和结果发布方无已知利益关系。本人核对范围覆盖正文、全部 evidence 附件、互动卡和复制后的分享卡；附件来源是本次原创记录或公开固定链接，已检查公开权限、元数据与脱敏。

### 附件清单
- `evidence/LICENSE-MITNC-1.0.txt`
- `evidence/dedup-proof.txt`
- `evidence/interactive-card-record.md`
- `evidence/metadata.json`
- `evidence/paper-check.txt`
- `evidence/share-card.txt`
- `evidence/source-check.txt`
- `evidence/witness-results.json`
- `evidence/witness-run.txt`
- `evidence/witness.py`
- `evidence/word-counts.json`


### 许可与披露
原创代码与文档采用 `MITNC-1.0 (No Claude)`，原创 JSON 元数据采用 `CC BY 4.0`。第三方材料只保留固定 HTTPS 链接、页码、行号、短摘要和 SHA-256。上游摘抄保留原公开许可，仅作固定定位与核对语境引用，不重新授权。调查由 OpenAI Codex（GPT-6.3 Astra）完成，未调用 Claude，未代替投稿人填写本人确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/vis-nlp/ChartQA/blob/044eabfc306abfe9340c5741f0093aefc5973d06/Data%20Extraction/evaluate_data_extraction.py#L23-L25
定位 044eabf，evaluate_data_extraction.py 第 23–25 行
批注 指派结果只累加已匹配行列的成本，再除以较长列表长度，未给未匹配值补成本。
~~~
⟦    row_ind, col_ind = linear_sum_assignment(cost_matrix)
    cost = cost_matrix[row_ind, col_ind].sum()
    score = 1 - cost / max(len(lst1), len(lst2))⟧
~~~
