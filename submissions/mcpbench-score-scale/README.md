# 新主张 · MCP-Bench（arXiv:2508.20453v1）评测分数未归一化

## 一句话标题
MCP-Bench 1–10 分未归一化

## 一分钟读懂
论文要求六个子维度按 1–10 评分，再对三个轴求平均并归一到 [0,1]。固定代码抽出的两条路径都保留原始尺度。混合输入 `[2,4,6,8,10,2]` 得轴均值 3、7、6，均未除以 10。把 `/10` 写成示例假设只用于尺度检查，不主张唯一换算，也不据此判断真实五轮聚合顺序。

## 原说法
论文第 5.2 节写明每个子维度按 1–10 评分，轴平均后归一到 [0,1]。第 10 页表 3 以 0.261–0.749 等小数报告结果。

## 动手核对
用外部固定 `evaluator.py` 运行 `PYTHONDONTWRITEBYTECODE=1 python3 /path/to/witness.py --upstream /path/to/evaluator.py`。比较全 10 分、混合 `[2,4,6,8,10,2]` 和五次相同输入的两条聚合顺序，仅检查尺度。

## 核对结果
两条 AST 路径的全 10 分轴均为 10.0。混合输入轴均值为 3.0、7.0、6.0，按示例 `/10` 假设才是 0.3、0.7、0.6。五次相同输入时先子项均值与先轴均值结果相同，但这只是尺度对照。

## 证据边界
这证明固定评测器及汇总展示路径没有执行归一化。`/10` 是示例假设，不是本稿证明的唯一换算。五次相同输入的聚合顺序对照不等于真实评测顺序，仓库也未给出完整表 3 生成链。

## 来源定位
https://arxiv.org/pdf/2508.20453v1 PDF v1，第 8–10 页、§5.2、Table 3。 https://github.com/Accenture/mcp-bench/tree/124f2099ac29159b6000096676d7d4c8d8e4ef19 固定 commit。`benchmark/evaluator.py` 第 202、883–916、1020–1028 行，`results_aggregator.py` 第 177–299 行，`results_formatter.py` 第 127–134、165–168 行。

## 调查记录
### 固定材料
论文 PDF SHA-256 为 `2ed52fd3c98ac51effe3d120beb7004bfd818a3b54436dfbf69f7d187a8c5a55`。上游固定 commit 为 `124f2099ac29159b6000096676d7d4c8d8e4ef19`，三个源文件 SHA-256 与行号见 `evidence/source-file-hash.txt`。本次修订未改变上游固定 SHA，只改见证输入、尺度说明、对照输出、分享卡和记录。

### AST 见证与聚合对照
`evidence/witness.py` 只使用 Python 标准库，先校验外部文件 SHA-256，再抽取真实评分变量、轴平均和稳定性平均方法。见证覆盖满分、混合输入、零边界、异常分支，以及五次相同输入的先子项均值与先轴均值对照。后一个对照只回答尺度是否一致，不推断真实五轮的聚合顺序。输出中的 `/10` 明确标为示例假设。

### 查重、附件与披露
四重查重、链接状态、运行命令、固定文件哈希、页码、脚本、输出、错误哈希记录、分享卡、互动记录和字数统计均在 `evidence/`。调查未受论文作者、评测项目维护者或表格发布方委托，与论文作者、评测项目维护者和表格发布方无已知经济或其他利益关系。本人核对范围覆盖正文、全部 evidence 附件、互动卡和复制后的分享卡；附件来源是本次原创记录或公开固定链接，已检查公开权限、元数据与脱敏。

### 附件清单
- `evidence/LICENSE.txt`
- `evidence/dedup-proof.txt`
- `evidence/http-status.txt`
- `evidence/interactive-card-record.md`
- `evidence/paper-page-check.txt`
- `evidence/run-command.txt`
- `evidence/share-card.txt`
- `evidence/source-file-hash.txt`
- `evidence/sources.json`
- `evidence/witness-output.json`
- `evidence/witness-sha-failure.txt`
- `evidence/witness.py`
- `evidence/word-counts.json`
调查由 OpenAI Codex（GPT-6.3 Astra）完成，未调用 Claude。

### 许可
原创代码与文档采用 `MITNC-1.0 (No Claude)`，原创 JSON 元数据采用 `CC BY 4.0`。第三方论文、仓库代码和网页只保留固定 HTTPS 链接、版本和 SHA-256，不重新授权。上游摘抄保留原公开许可，仅作固定定位与核对语境引用，不重新授权。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/Accenture/mcp-bench/blob/124f2099ac29159b6000096676d7d4c8d8e4ef19/benchmark/evaluator.py#L898-L900
定位 124f209，evaluator.py 第 898–900 行
批注 三个轴只对两个子项求平均，代码没有把结果除以十归一到 [0,1]。
~~~
⟦            task_completion_score = sum(task_completion_scores) / len(task_completion_scores) if task_completion_scores else 0
            tool_selection_score = sum(tool_selection_scores) / len(tool_selection_scores) if tool_selection_scores else 0
            planning_effectiveness_and_efficiency_score = sum(planning_scores) / len(planning_scores) if planning_scores else 0⟧
~~~
