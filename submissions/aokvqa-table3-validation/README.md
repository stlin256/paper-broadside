# A-OKVQA 表 3 的 25 个验证分数无法由修正版脚本单次评测得到

Schwenk 等，[A-OKVQA: A Benchmark for Visual Question Answering using World Knowledge](https://doi.org/10.1007/978-3-031-20074-8_9)，ECCV 2022。核对对象为 [ECCV 版第 8 页 §5.1](https://www.ecva.net/papers/eccv_2022/papers_ECCV/papers/136680141.pdf#page=8) 和[第 10 页表 3](https://www.ecva.net/papers/eccv_2022/papers_ECCV/papers/136680141.pdf#page=10) 中 (a)–(p) 的两个 Val 列。以下判断限于公开 v1p0 验证集、一次运行官方评分函数、百分数四舍五入至两位小数的情形。

## 哪个版本能复现表 3？

表 3 的 (c) Most Common 不需要模型权重。按[官方基线](https://github.com/allenai/aokvqa/blob/83786de0b24c4fef0bfe39420684f6f73d9f3581/heuristics/most_common_answer.py#L18-L39)从训练集统计正确选项频率，生成一份选择题（MC）预测和一份直接作答（DA）预测。固定两份预测，分别交给修正前后的官方评分函数，得到下列结果。

| 任务 | 表 3 (c) | 修正前 | 修正后 |
| --- | ---: | ---: | ---: |
| MC 验证集 | 30.70% | 330/1075 = 30.70% | 345/1145 = 30.13% |
| DA 验证集 | 1.75% | 60/3435 = 1.75% | 59/3225 = 1.83% |

DA 行以三分之一分为单位，分母为题数的三倍。修正后两项分数一降一升。

差别来自 70 道题的去留。[公开 v1p0 数据](https://github.com/allenai/aokvqa/blob/83786de0b24c4fef0bfe39420684f6f73d9f3581/README.md#L39-L46)有 1,145 个不同的验证题号，其中 70 题标为 `difficult_direct_answer`。[旧版](https://github.com/allenai/aokvqa/blob/f186a15563c7b98800e449fa5b6d0dae6252438d/evaluation/eval_predictions.py#L9-L48)仅在 MC 排除这些题。[2022 年 8 月 11 日的修正](https://github.com/allenai/aokvqa/commit/42e8c44ff40d13cf272776a3197365f582137772)把过滤条件改为仅在 DA 排除，两个任务的分母因此互换。[复核时的主分支](https://github.com/allenai/aokvqa/blob/83786de0b24c4fef0bfe39420684f6f73d9f3581/evaluation/eval_predictions.py#L9-L48)与修正版一致。

对于没有任何训练集已知选项的 MC 题，基线回退到训练集中最高频的正确答案。验证集有 71 个预测不在备选项内。本次与[命令行入口](https://github.com/allenai/aokvqa/blob/83786de0b24c4fef0bfe39420684f6f73d9f3581/evaluation/eval_predictions.py#L64-L97)一致使用 `strict=False`，将这些预测按字符串比较计分，未另行剔除。

## 不依赖模型预测的检查

[评分函数](https://github.com/allenai/aokvqa/blob/42e8c44ff40d13cf272776a3197365f582137772/evaluation/eval_predictions.py#L25-L50)给每道 MC 题 0 或 1 分，给每道 DA 题的分数为参考答案中精确匹配次数除以 3，最高 1 分。因此，若计入 N 题，MC 百分数只能是 `100k/N`，DA 只能是 `100k/(3N)`，其中 k 为整数。

例如，按修正版计入 1,145 道 MC 题，答对 351 和 352 题分别得到 30.6550% 和 30.7424%，显示为 30.66% 和 30.74%。其间没有能显示为表中 30.70% 的整数答对数。

对表 3 两个 Val 列逐格枚举整数分子。将显示值写成百分之一百分点的整数 v，分母记为 D。只要存在 k 使 `2 × |10000k − vD| ≤ D`，就保留该格为可能值。边界两侧都算可能，避免舍入约定引入误判。

| 使用的题数 | MC 不相容的行 | DA 不相容的行 |
| --- | --- | --- |
| 修正前，MC 1075、DA 1145 | 0/16 | 0/16 |
| 修正后，MC 1145、DA 1075 | 15/16，除 (d) 外全部 | 10/16，(b)(c)(e)(f)(g)(h)(i)(k)(n)(p) |

因此，修正版的单次计分无法产生 32 格中的 25 格。旧版的分母与全部显示值相容，但仅 (c) 做了预测级复算，不能从整数条件倒推出其他模型的真实预测或所用代码。

## 已有更正和待确认问题

项目在 [Issue #2](https://github.com/allenai/aokvqa/issues/2) 已解释筛选意图并确认修正。另在 [Issue #7](https://github.com/allenai/aokvqa/issues/7) 中，维护者提到预印本与发表之间有数据调整，建议以 ECCV 版为准。这里核查的是该正式版表格与修正前后脚本的对应关系。其他数据快照、多次运行取平均或另用汇总程序都可能改变上述整数条件。

希望确认表 3 验证集实际使用的题号集合和评分版本。若原始预测仍在，可按两种筛选方式重算，并标注后续工作应采用的比较口径。本次未检查测试集成绩，也无法据此判断其他模型得分的变化方向、排名或研究者意图。

## 复核材料

唯一附件 [audit.py](evidence/audit.py) 为本次编写的公开复核脚本。表中两个 Val 列的数值取自上引 ECCV 表 3，用于整数检查。脚本通过网络获取[官方数据包](https://prior-datasets.s3.us-east-2.amazonaws.com/aokvqa/aokvqa_v1p0.tar.gz)和两版评分源码，校验 SHA-256，仅从压缩包读取训练、验证 JSON，仅从源码提取并运行 `eval_aokvqa`。未随附题目、预测文件、第三方源码或论文原图。第三方材料保留原有权利。

在仓库根目录用 Python 3.10 或更新版本运行，仅需标准库。

```bash
python3 submissions/aokvqa-table3-validation/evidence/audit.py
```

OpenAI Codex（GPT-6）辅助检索、核对论文和代码、录入数值、编写与运行脚本及撰稿。两版评分函数和数据来自同一项目，两种检查共用这份验证集。未训练模型，未复跑另外 15 个方法。
