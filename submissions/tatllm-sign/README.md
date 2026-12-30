# 新主张 · https://arxiv.org/abs/2401.13223v3

## 一句话标题

TAT-LLM 存档中有 67 条算式和回答都与参考值正负相反，仍得满分

## 一分钟读懂

一笔费用先增加 7,834，后减少 4,775，合起来应当增加 3,059。TAT-LLM 的一条公开回答把减法顺序写反，算式和结论都是负 3,059。判分时程序先比较绝对值，匹配后把参考数交给后面的评分器。复算六份存档，找到 67 条同单位、算式和最终回答都恰好与参考值正负相反的记录，全部得了满分。部分题问的是差额大小，仍需结合题意判断。

## 原说法

论文说外部执行器会用模型写出的算式重新计算答案。对 TAT-QA，预测数值若不等于参考值，F1 分数应为零。作者还区分了省略单位判断的零样本基线和需要核对单位的 TAT-LLM（Zhu et al. 2024，算法 1、第 4.1 节）。

## 动手核对

测试集第 98 张表第 4 题问 2017 至 2019 财年设施费用的变化，单位为千。2018 年比 2017 年增加 7,834，2019 年比 2018 年减少 4,775。先算两年净变化，再看 13B 的 LoRA 存档第 587 条，模型写了 4,775 减 7,834，最后回答负 3,059。两者方向相同吗？

## 核对结果

净增加 3,059，模型算的是净减少 3,059。复算时，程序把负 3,059 换成参考值正 3,059，完全匹配（EM）和 F1 都得 1。六份存档共 4,194 条算术回答，按上述同单位、精确反号条件筛出 67 条，全部得双满分。加入同号要求后，这 67 条均得双零。

## 证据边界

67 条对应 24 个不同题号。部分题可能容许用正数写下降幅度，不能把分数发生变化的记录都算作模型错误。本文只对筛中记录运行判分流程，公式仅允许数字和四则运算。未确认六份存档分别对应论文哪组实验，无法据此调整论文分数或排名。

## 来源定位

https://arxiv.org/pdf/2401.13223v3#page=6 第 4.1 节 Evaluation Metrics（Zhu et al. 2024）。https://github.com/fengbinzhu/TAT-LLM/blob/4d3fd213049ab87ecc6e725bc4a2cfd2421ba6fc/tat_llm_eval.py#L16-L156 第 25、104、132 至 135 行。同版 TAT-QA 的 13B LoRA 存档，题号 7645f09642d6f2db485e05ac58013f26。

## 调查记录

### 参考数何时进入预测

本次在 2026 年 12 月 30 日核对公开资料。

[论文 v3](https://arxiv.org/pdf/2401.13223v3#page=6)描述了执行算式后再评分的流程（Zhu et al. 2024，算法 1 与第 4.1 节）。因此，单看模型末句有误并不能说明实际计分有问题。本次要求算式执行结果和模型末句同时与参考数恰好反号，另核对模型写在表内的第四步结果和单位。

固定[作者仓库 4d3fd21](https://github.com/fengbinzhu/TAT-LLM/tree/4d3fd213049ab87ecc6e725bc4a2cfd2421ba6fc)。[原题](https://raw.githubusercontent.com/fengbinzhu/TAT-LLM/4d3fd213049ab87ecc6e725bc4a2cfd2421ba6fc/data/original/tatqa/tatqa_dataset_test.json)的下标为 97，问题下标为 3。表中 Facilities 行按时间倒序给出两段变化。两段相加等于正 3,059，题库数值和推导也一致。这里不必从公司原始年报推测参考数的含义。

[13B LoRA 存档](https://raw.githubusercontent.com/fengbinzhu/TAT-LLM/4d3fd213049ab87ecc6e725bc4a2cfd2421ba6fc/data/prediction/tat-llm-13b/lora/tatqa_tat_llm_13b_pred.json)下标 586 的算式为 4775 减 7834。第三步算式、第四步答案和末句都给出负数，第五步和末句的单位均为 thousand。使用这条原始存档回答，不改写输入。

[解析路径](https://github.com/fengbinzhu/TAT-LLM/blob/4d3fd213049ab87ecc6e725bc4a2cfd2421ba6fc/tat_llm_eval.py#L65-L156)第 104 行执行算式后保留四位小数。第 132 行调用 [measure_match](https://github.com/fengbinzhu/TAT-LLM/blob/4d3fd213049ab87ecc6e725bc4a2cfd2421ba6fc/tat_llm_eval.py#L16-L43)。第 25 行比较双方绝对值，也考虑一百倍换算。该题直接比较的差已经是零，无需借助百分比换算或近似容差。

第 135 行在匹配时把参考数放入预测列表。本题传给 [TATEmAndF1](https://github.com/fengbinzhu/TAT-LLM/blob/4d3fd213049ab87ecc6e725bc4a2cfd2421ba6fc/tatqa_metric.py#L253-L306) 的数值因此已变成正 3,059。算术题的 F1 被设为 EM，两项各为 1。本题传入的预测数带明确负号，没有经过括号金额的判负过程。

### 六份真实存档的配对复算

按[作者说明](https://github.com/fengbinzhu/TAT-LLM/blob/4d3fd213049ab87ecc6e725bc4a2cfd2421ba6fc/README.md#L165-L184)，取 [prediction 目录](https://github.com/fengbinzhu/TAT-LLM/tree/4d3fd213049ab87ecc6e725bc4a2cfd2421ba6fc/data/prediction)中 7B、13B、70B 各自 fft 与 lora 下的 TAT-QA 文件，排除 debug 副本。每份 1,663 个题号与测试集一一对应，其中 699 道是算术题。

筛选非零参考值且模型也选择算术的记录。要求第三步算式在四位小数舍入前后、第四步数值与末句数值均恰好等于参考值的相反数。单位必须在第五步、末句和标准标注间一致。只筛能按脚本直接读到上述字段且公式通过算术白名单的回答。这个条件会漏掉只在近似容差内反号的预测。

对筛中记录逐条沿用 parse_pred_answer 和 TATEmAndF1。第二次只给 measure_match 增加同号要求，双方乘积小于零就返回不匹配。保留其余容差、单位处理和评分代码。下表的通过数仅针对筛中记录。

| 作者存档 | 算术回答 | 同单位且精确反号 | 公开判分双满分 | 增加同号要求后双满分 |
| --- | ---: | ---: | ---: | ---: |
| 7B fft | 699 | 7 | 7 | 0 |
| 7B lora | 699 | 12 | 12 | 0 |
| 13B fft | 699 | 11 | 11 | 0 |
| 13B lora | 699 | 12 | 12 | 0 |
| 70B fft | 699 | 10 | 10 | 0 |
| 70B lora | 699 | 15 | 15 | 0 |
| 合计 | 4,194 | 67 | 67 | 0 |

在设施费用题上另做两条合成对照，只改第三步。改为 7834 减 4775，两个版本都得双满分。改为 7834 减 4773，结果为 3,061，两个版本都得双零。合成对照未计入上表。

### 其他解释和反证

绝对值匹配可能是为了兼容下降幅度和带符号的变化量。实际筛中的题号 be5db57 开头的题目就询问收入下降了多少，正的幅度和负的变化量可以描述同一件事。因此本文主张限于程序会把与参考数反号的结果计为完全匹配。六份存档共享同一批测试题，不能当成六次独立抽样。

对照论文全文，未见以绝对值作为这组算术题相等条件的说明。若有适用于这些题的符号等价规则，应重新讨论它与论文数值相等要求的关系。若同一版本把例题的负 3,059 原样传给评分器，则需重新检查上述调用路径。未重跑模型训练和推理。

### 复算与附件

使用 Python 3.12.16、NumPy 2.3.5、pandas 2.2.3、SciPy 1.17.0、dateparser 1.2.1、tqdm 4.67.1。在本地解压上述提交，保留仓库相对路径。从本稿目录执行以下命令。标准输出为汇总，标准错误列出每条入选的文件、下标、题号、参考值、两次传入的数值和得分，另列合成对照。

```sh
python evidence/audit.py /path/to/TAT-LLM
```

脚本先检查三个代码文件及七个数据文件的 SHA-256。上游用 eval 计算公式。复算以抽象语法树白名单替代这一步，只接受数字、正负号、括号和加减乘除，按 Python 对应算术运算求值。原有清理、舍入和判分逻辑保留。原代码可能提示正则表达式转义警告。

[audit.py](evidence/audit.py) 为本次编写的复算脚本，按 MITNC-1.0 提供。[results.csv](evidence/results.csv) 为脚本生成的分组汇总，按 CC BY 4.0 提供。第三方程序、题库和整份输出仅链接。原始 TAT-QA 题表（Zhu et al. 2021）沿用[数据许可 CC BY 4.0](https://github.com/NExTplusplus/TAT-QA/blob/870accc41953dcde885aabeb963d94aabdc0fbc3/README.md#L103-L105)，程序沿用 [MIT 许可](https://github.com/fengbinzhu/TAT-LLM/blob/4d3fd213049ab87ecc6e725bc4a2cfd2421ba6fc/LICENSE)。

### 查重与披露

检索登记库和截至第 211 号的投稿，检查[上游讨论](https://github.com/fengbinzhu/TAT-LLM/issues?q=is%3Aissue)与[评分文件提交记录](https://github.com/fengbinzhu/TAT-LLM/commits/main/tat_llm_eval.py)，以 TAT-LLM、measure_match、absolute value、sign 等词检索英文网页及论文，未见同一项存档对照。检索不足以确认首发。

OpenAI Codex（GPT-6）参与选题、查重、编程、执行及撰稿。与 TAT-QA 的千分位逗号核查共享测试题库。此处考察另一篇论文的预测匹配程序，两项复算不能互作独立验证。操作者的利益关系与授权见 PR 确认项。
