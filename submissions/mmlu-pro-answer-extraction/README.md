# MMLU-Pro 论文 §A.1 的答案抽取流程与官方计分脚本不符，公开 GPT-4o 输出按两级抽取相差 1.65 个百分点

## 对象与论文说法

对象：MMLU-Pro（arXiv:2406.01574v6，§A.1「Answer Extraction」与 Table 2；官方仓库 [TIGER-AI-Lab/MMLU-Pro](https://github.com/TIGER-AI-Lab/MMLU-Pro/tree/f418b116db00b065c2aea046518d8fcf74d39872)，Hugging Face 数据集 [TIGER-Lab/MMLU-Pro](https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro)）。Table 2 报告 GPT-4o（5-shot CoT）总体准确率 72.6%，仓库 README 的 Mini-Leaderboard 列出 GPT-4o 72.55、Claude-3.5-Sonnet 76.12。

论文 §A.1 写明三步答案抽取：先用主正则 `answer is \(?([A-J])\)?` 匹配；失败则用次正则 `.*[aA]nswer:\s*\([A-J]\)` 再试；两者都失败时「a random option from the answer choices is selected」（从该题的选项中随机选一个）。README 还称不同答案抽取方式对结果影响很小（"minor impact"）。

## 发现了什么

官方 [compute_accuracy.py](https://github.com/TIGER-AI-Lab/MMLU-Pro/blob/dd30333537e6e38051ab13c101893474e5cb6c2c/compute_accuracy.py) 实际提供 `l1` 与 `l2` 两级抽取，且两者在抽取失败时都执行 `random.seed(12345)` 后的 `random.choice(["A", ..., "J"])`，即在 A–J 十个字母中均匀随机，**不按该题实际选项数限制范围**。当前公开测试集 12,032 题中，2,051 题（17.05%）少于 10 个选项（4 选项 606 题、3 选项 21 题等）；对这类题，随机回退有 (10−n)/10 的概率抽到根本不在选项中的字母，必然记错。论文所述的「从该题选项中随机选」不会抽到越界字母。数据集仓库的 `run_gpt4o.py` / `run_claude3.py` 同样只有主正则和 A–J 十字母随机回退，没有次正则。

用官方发布的 [model_outputs_gpt4o(2024-05-13)_5shots.zip](https://github.com/TIGER-AI-Lab/MMLU-Pro/blob/964a136e98ff17f81b0cd11c15c70784f6ee4378/eval_results/model_outputs_gpt4o(2024-05-13)_5shots.zip)（12,032 条，对应 Table 2 的 GPT-4o）在同一批输出、同一份答案上只切换 `compute_accuracy.py` 的抽取级别：

- `l1`（仅主正则 + 随机回退）：8,717/12,032 = **72.4485%**；571 条（4.75%）触发随机回退，其中 129 条实际选项少于 10 个；按种子 12345 有 34 次抽到越界字母（与按题目选项数计算的期望 35.6 次一致）。换种子 1/42/2024 时为 72.6064%/72.5814%/72.5233%，越界 36/36/34 次。
- `l2`（主正则失败后再试 `answer:` 与「最后一个独立 A–J 字母」）：8,915/12,032 = **74.0941%**；随机回退降至 79 条，越界 0 次。571 条 `l1` 回退中有 492 条在原文里有可恢复的最终答案字母（491 条来自 `extract_final`，1 条来自 `extract_again`），例如 `The answer is **(B) Triple-strand no. 50 chain**`（题号 11624）和 `The answer is **A. Parkinson's**`（题号 6017）：加粗标记使主正则失配，但明确给出了选项字母。
- 差值 **+1.6456 个百分点（198 题）**。其他官方公开输出同向但幅度较小：`model_outputs_opus_2shots_00_37_14.json` 67.8773% → 68.4924%（+74 题，153 条回退中 150 条可恢复）；`model_outputs_gpt-4o-2024-08-06_5shots.json` 74.6509% → 74.7091%（+7 题）；`model_outputs_gemini-1.5-pro-002_5shots.json` 70.2413% → 70.2579%（+2 题）；`model_outputs_claude-3.5-sonnet_5shots.json` 两级均为 76.1180%，但回退从 51 降到 9、越界抽签从 4 降到 0。

另有一处复现障碍：`compute_accuracy.py` 只读取 `e['model_outputs']`，而上述 2024-07-14 的 GPT-4o 输出字段名为 `response`、Opus 输出为 `rationale`，直接对该文件运行官方脚本会抛 `KeyError: 'model_outputs'`。

## 如何核对

1. 下载上述 ZIP 并解压出 JSON；用 [evidence/rescore_mmlu_pro.py](evidence/rescore_mmlu_pro.py)（只用标准库，逐字复刻 `compute_accuracy.py` 的 `l1`/`l2` 正则与 `random.seed(12345)` 回退，并兼容 `model_outputs`/`response`/`rationale` 三种字段名）对 JSON 运行。
2. 本次实测输出见 [evidence/rescore_results.txt](evidence/rescore_results.txt)，包含五个官方输出文件的两级准确率、回退数、越界抽签数与种子敏感性。
3. 选项数分布可直接从 [Hugging Face 测试集 parquet](https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/tree/main/data) 核对；§A.1 原文见 [arXiv v6 HTML](https://arxiv.org/html/2406.01574v6)。

## 证据能说明什么，还有什么解释

可以确认的是：论文 §A.1 的书面抽取规则与官方 `compute_accuracy.py`、`run_gpt4o.py`/`run_claude3.py` 的实现不一致；官方计分脚本自身两级抽取在已公开的 GPT-4o 输出上造成 1.65 个百分点的分数差，且 `l1` 的随机回退会抽到不存在的选项字母。这里测的是「抽取口径对已发布输出的影响」，不是对模型能力的重新排名。

替代解释与局限：论文 §A.1 的次正则要求括号 `([A-J])`，而 `compute_accuracy.py` 的 `l2` 主要增益来自论文未提及的第三级启发式 `extract_final`（取最后一个独立 A–J 字母），所以 74.0941% 不能称为「严格按 §A.1 复现的结果」；GPT-4o (2024-05-13) 输出发布于 2024-07-14，数据集此后多次更正答案（见 HF README 更新记录），因此 72.4485% 与 Table 2 的 72.6%、README 的 72.55% 之间的 0.10–0.15 个百分点差距不能仅归因于抽取；随机回退的具体命中数依赖种子与调用顺序，但 571 条回退、492 条可恢复、129 条少于 10 选项、期望 35.6 次越界均与种子无关。没有重新调用任何模型 API，也没有把这项差异推广到未公开输出或全部模型。

## 附件与授权

| 文件 | 来源 | 用途 | 可公开范围与许可 |
| --- | --- | --- | --- |
| `evidence/rescore_mmlu_pro.py` | 本次原创，按官方 `compute_accuracy.py` 的规则复刻 | 独立复算两级抽取、回退与越界统计 | 可公开；本次原创代码按 [MITNC-1.0](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 提供 |
| `evidence/rescore_results.txt` | 上述脚本在官方公开输出上的实跑输出 | 记录实测数字 | 可公开；原创输出按 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 提供 |

未转载论文全文、官方脚本或第三方模型输出，仅在正文引用短句并给出固定提交链接；第三方材料遵循其原许可（GitHub 仓库 Apache-2.0，HF 数据集 README 标注 MIT）。

## AI 参与与利益关系

选题、公开材料核对、复算脚本编写与本文起草由 AI 助手（WorkBuddy，Hunyuan Hy）辅助完成，所有数字均来自本机对官方公开文件的实际运行；操作者需在公开前逐项核对。与论文作者、MMLU-Pro 维护者及 Paper Broadside 维护者无利益关系。
