# DROP 单个参考片段包含多个数字时，要求数字集合相同会改变 24 题的 F1

对应[案件 PIR-2026-000065](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000065/)及[原构造实验](https://github.com/stlin256/paper-broadside/blob/6386ca95763828b32cebc2efdb181840e0a0f399/submissions/drop-date-overlap/README.md)。论文为 Dua 等，[DROP: A Reading Comprehension Benchmark Requiring Discrete Reasoning Over Paragraphs](https://aclanthology.org/N19-1246/)，NAACL 2019，DOI `10.18653/v1/N19-1246`。

**将后续模型作者公开的 9,536 条真实预测与官方 dev 对齐，仅收紧“同一参考片段含至少两个不同数值”的匹配门槛，就有 24 题 F1 改变，整体平均由 83.5760277 降为 83.4626678，差 0.1133599 个百分点。EM 不变。** 这是评分口径敏感性分析，不能证明集合相等就是作者原规范，也不能据此修正 DROP 原论文成绩。

## 新增真实预测与对齐

使用 Segal 等 [A Simple and Effective Model for Answering Multi-span Questions](https://aclanthology.org/2020.emnlp-main.248/)（EMNLP 2020）作者仓库的[固定预测文件](https://github.com/eladsegal/tag-based-multi-span-extraction/blob/428dc35788a1c4cd9f6471c52b50927ed665964c/predictions/drop_predictions.jsonl)。该项目的[固定 README](https://github.com/eladsegal/tag-based-multi-span-extraction/blob/428dc35788a1c4cd9f6471c52b50927ed665964c/README.md)声明为论文官方实现并提供 DROP 预测/评测方法。本稿只称其为作者公开的 TASE 项目预测，不推断文件对应哪个具体 checkpoint 或论文表格行。

预测共 9,536 行，包括 9,004 个字符串答案与 532 个片段列表。与[官方 DROP 数据包](https://s3-us-west-2.amazonaws.com/allennlp/datasets/drop/drop_dataset.zip)的 dev 按 `(passage_id, query_id)` **多重集合完全相等**，没有缺项或额外项。官方 dev 和预测均只有 9,535 个唯一题号：`28553293-d719-441b-8f00-ce3dc6df5398` 各出现两次，其参考答案和公开预测答案一致。本次保留两次贡献，分母始终为 9,536，未用字典去重。

主答案及全部 `validated_answers` 均按官方转换、逐参考评分，再分别取最高 EM 与最高 F1。完整保留原归一化、浮点数规范化、片段一对一最优对齐、逐题两位小数 F1 和宏平均。原 [AllenNLP 2019 评分器](https://github.com/allenai/allennlp/blob/052353ed62e3a54fd7b39a660e65fc5dd2f91c7d/allennlp/tools/drop_eval.py)与[后续评分器](https://github.com/allenai/allennlp-models/blob/b1f372248c17ad12684d344955fbcd98e957e77e/allennlp_models/rc/tools/drop.py)对本次每条预测的每份非空参考答案，原 EM/F1 均逐项一致。

## 三种门槛，分开报告

对已归一化的某一金标片段和预测片段，记不同数字集合为 G、P。

- 原版：G 为空，或 G 与 P 有交集，即可继续计算词项 F1。
- **窄对照**：仅在 G 至少有两个不同数值时要求 G=P。其余情况完全沿用原版。这最接近原案关注的多数字参考片段。
- 扩展对照：只要 G 非空就要求 G=P。它还会排除“参考仅一个数，预测又带额外数”的情况，不能与窄对照混用。

这些门槛均逐片段用于原对齐矩阵，没有把整条多片段答案池化。相等是归一化后的**集合相等**，并非数字出现次数、原始写法或日期逐字段完全一致。

| 口径 | 9,536题 EM（百分制） | 平均 F1（百分制） | F1 改变题数 | 相对原版平均差（百分点） |
|---|---:|---:|---:|---:|
| 原版交集 | 80.6942114 | 83.5760277 | — | — |
| 仅多数字参考收紧 | 80.6942114 | 83.4626678 | 24 | -0.1133599 |
| 全部含数字参考要求集合相等 | 80.6942114 | 83.4464136 | 29 | -0.1296141 |

窄对照的逐题 F1 差之和为 10.81，除以全部 9,536 题再乘 100 得到 0.1133599 个百分点。这 24 题自身的平均差为 0.4504167（0–1 标度）。其中 23 题降为零，1 题仍可从另一参考或片段取得部分分。扩展对照增加 5 题，逐题差之和为 12.36。没有反向增分。

例如真实预测题号 `5d707eae-831c-4053-9cee-c75ddfa213e3`：预测数字集合为 `{24,44}`，两份金标均为 `{25,44}`，原 F1 为 0.22，两项收紧对照均为 0。附件列出全部 29 条变化记录、各参考数值集合与三种得分，不附题面或预测全文。

## 规范问题仍未解决

[DROP 论文 §5、印刷页2372](https://aclanthology.org/N19-1246.pdf#page=5)称数值不匹配时 F1 为零，并说明多参考取最高分。没有在该段进一步定义单个片段内多个数字的“不匹配”究竟指何种集合关系。

初次加入官方脚本的 [AllenNLP #2559](https://github.com/allenai/allennlp/pull/2559)，[合并提交 4d5eadee16aab2c972e022cdcf3aa7cc13d119c3](https://github.com/allenai/allennlp/commit/4d5eadee16aab2c972e022cdcf3aa7cc13d119c3)，已经采用交集条件。若目标是复现公开评分器的成绩，应保留交集规则。若另行要求数值集合完整匹配，建议为该口径单列结果。代码沿革可以确认实现行为，仍缺少规定单片段多数字如何给部分分的明确说明。

另检查固定[官方测试](https://github.com/allenai/allennlp-models/blob/b1f372248c17ad12684d344955fbcd98e957e77e/tests/rc/evaluations/drop_test.py)：可静态提取的 37 个直接 `get_metrics` 例子中，没有单个片段含两个以上不同数字的情况。现有“数字不符归零”的测试不足以区分这里两种解释。未发现能裁定此点的原作者明确回应。本稿不将测试覆盖缺口称为规范禁止部分得分。

## 数据版本差异与边界

公开预测内嵌的缓存分数有 1 题与未修改的官方 dev 重算不一致：`96de8779-c216-415a-8d63-b9cc8593108f` 的作者缓存使用 Unicode 姓名，官方一份金标仍为 HTML 实体，另一份没有重音。缓存为 EM/F1 1/1，本次官方标注重算为 0/0。该题不含本次数字门槛差异。始终保留，不修金标、不删除，也不将缓存评分用作比较基线。因此本表不是复制或纠正 TASE 论文报告分数。

本次只复算一份后续作者的公开预测，未取得 DROP 原始 NAQANet 日志或重新训练模型。24 条及 29 条变化均反映规则敏感性，严格门槛也可能丢掉合理的部分得分。本次新增可核验材料回答的是**两种口径在一个真实存档上影响多少**，未解决应采用何种规范、全部模型/隐藏测试集影响或排名问题。

## 复现与附件

- [evidence/audit.py](evidence/audit.py)：原创自包含脚本，固定数据包、预测、两版评分器及官方测试的 SHA-256。在线读取或用本地原文件重放。仅加载已审评分函数和导入，不执行第三方 CLI、文件写入函数、模型代码或测试套件。
- [evidence/results.json](evidence/results.json)：本次实际标准输出，含来源、环境、分母、对齐检查、全部变化题号及数值摘要。没有第三方源码、完整题面或模型回答。

在投稿目录运行：

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install numpy==2.3.5 scipy==1.18.1
.venv/bin/python evidence/audit.py > results.json
```

实测 Python 3.12.16、NumPy 2.3.5、SciPy 1.18.1。在线首次读取约16.3MB的官方压缩包与预测，以及三份小型代码/测试文件。不下载权重或运行推理。`--local` 可指向本次研究原文件目录，缺失或哈希变化直接报错，不跳过样本。

OpenAI Codex（gpt-6.1-sol）完成来源查找、论文/代码/测试核对、原创脚本、实际复算与撰稿。OpenAI Codex（GPT-6）重跑并复核附件，未做独立人工语义复核。沿用原 DROP 题库与评分规则，新增 TASE 作者的真实回答来源，应标明同源关系，不能计作多次独立复现。操作者的人工核对、利益关系及公开确认由本人填写，本稿不代称完成。原创代码/文档按 MITNC-1.0，原创汇总按 CC BY 4.0。第三方材料仅链接原处，保留原许可。
