# 新主张 · https://aclanthology.org/2021.acl-long.254/

## 一句话标题

TAT-QA 一道税前收入题，把亏损答成盈利仍得满分

## 一分钟读懂

这道题的表中，境内和境外两项相加等于合计。境外收入已经超过合计，境内只能是负数。表里用括号表示负数。TAT-QA 论文说评分会保留正负号，但公开程序把带千分位逗号的括号金额读成正数。在这道题上，删去括号仍得满分，保留括号只删逗号却得零分。程序如何处理记数格式，影响了它能否区分盈利和亏损。

## 原说法

TAT-QA 用完全匹配率（EM）和重视数值的 F1 分数衡量回答质量。论文第 4.2 节说，两项指标都会保留数值的正负号，预测数值乘以单位倍率后若与参考值不同，F1 应为零（Zhu et al. 2021）。

## 动手核对

测试集第 17 张表第 1 题问 2019 年境内税前收入。单位均为千美元，境外为 87,791，合计为 67,194。请用合计减去境外，算出境内数额。表中写作 $(20,597)，把它改写为甲 $20,597 和乙 $(20597)，哪一个保留了原数的正负号？

## 核对结果

67,194 减去 87,791 得到负 20,597。乙只去掉了逗号，数值相同。固定单位后，公开程序实测甲的 EM 和 F1 均为 1，乙均为 0。程序将带逗号的参考值读成正数，连明确写出负号的 $-20,597 也得了两个 0。

## 证据边界

这个例子的符号可用同表合计核实。其他题有时问减少了多少，正的数量与负的变动额可能都说得通。对照实验测的是公开程序如何读数字，无法据此认定所有带括号的回答都判错，或还原原论文模型得分。

## 来源定位

https://aclanthology.org/2021.acl-long.254.pdf#page=6 ACL 2021 第 3282 页第 4.2 节（Zhu et al. 2021）。https://github.com/NExTplusplus/TAT-QA/blob/870accc41953dcde885aabeb963d94aabdc0fbc3/tatqa_utils.py#L57-L95 判负函数。同版 dataset_raw/tatqa_dataset_test_gold.json 第 5028 至 5081 行，题号 8672c940043ce90c4ab20460bcd7d856。

## 调查记录

### 由原表核实符号

本次在 2026 年 12 月 30 日核对公开资料。

[会议版论文第 4.2 节](https://aclanthology.org/2021.acl-long.254.pdf#page=6)说明了作者为什么要保留正负号（Zhu et al. 2021）。本次检查[作者仓库 870accc](https://github.com/NExTplusplus/TAT-QA/tree/870accc41953dcde885aabeb963d94aabdc0fbc3)公开的评分程序和数据文件。

[测试集含答案文件](https://raw.githubusercontent.com/NExTplusplus/TAT-QA/870accc41953dcde885aabeb963d94aabdc0fbc3/dataset_raw/tatqa_dataset_test_gold.json)的下标 16、第 1 题对应 2019 年 Domestic 一格。表中 Domestic 加 Foreign 等于 Total。若把境内记成正 20,597，加上境外 87,791 就是 108,388，和表中合计 67,194 冲突。取负值才能对上。

[评分入口](https://github.com/NExTplusplus/TAT-QA/blob/870accc41953dcde885aabeb963d94aabdc0fbc3/tatqa_eval.py#L8-L17)逐题传入预测与单位。本文直接调用相同的 TaTQAEmAndF1。[参考和预测逐一换算](https://github.com/NExTplusplus/TAT-QA/blob/870accc41953dcde885aabeb963d94aabdc0fbc3/tatqa_metric.py#L261-L272)时，都走 [get_answer_str](https://github.com/NExTplusplus/TAT-QA/blob/870accc41953dcde885aabeb963d94aabdc0fbc3/tatqa_metric.py#L145-L172)。原题 scale 设为 thousand，带逗号的括号数和正数都换算成正 20,597,000，去逗号的括号数及显式负数都换算成负 20,597,000。

[数值转换](https://github.com/NExTplusplus/TAT-QA/blob/870accc41953dcde885aabeb963d94aabdc0fbc3/tatqa_utils.py#L20-L95)分两步。取数字时先清除逗号和括号，判断正负时却用原字符串。第 57 至 65 行的函数说明把括号里的 134 当作负 134。正则表达式只允许括号内出现数字、小数点和空白，逗号会让括号匹配失败。显式负号能保留，这也限定了问题范围。

### 按格式选题的配对实验

遍历[开发集](https://raw.githubusercontent.com/NExTplusplus/TAT-QA/870accc41953dcde885aabeb963d94aabdc0fbc3/dataset_raw/tatqa_dataset_dev.json)的 1,668 题和含答案测试集的 1,663 题。只取 answer_type 为 span 且答案列表仅一项的题。金额或数量须为首组一至三位、其后每组三位的非零整数，用逗号分组。允许前置美元符号，数字可带整对括号。共选中 284 题。

固定每题原单位与美元符号，把参考数值写成四种形式逐题计分。表中各列是 EM 和 F1 均为 1 的题数，余下均为双零。

| 数据及参考写法 | 题数 | 无括号有逗号 | 有括号有逗号 | 有括号无逗号 | 明写负号有逗号 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 开发集，无括号 | 145 | 145 | 145 | 0 | 0 |
| 开发集，有括号 | 4 | 4 | 4 | 0 | 0 |
| 测试集，无括号 | 127 | 127 | 127 | 0 | 0 |
| 测试集，有括号 | 8 | 8 | 8 | 0 | 0 |

由此能确认 284 题在这四种写法下的判分规律。仅税前收入示例在本文中用合计式单独核实了语义。284 是格式筛选数，不能用作误判题数。

### 作者存档回答的对照

[样例预测文件](https://github.com/NExTplusplus/TAT-QA/blob/870accc41953dcde885aabeb963d94aabdc0fbc3/sample_prediction.json)与开发集的 1,668 个题号完全一致。直接计分有 766 题完全匹配。遍历所有样例列表，找到 8 题含上述带括号及千分位逗号的整数。只删除这些项的逗号，完全匹配数降至 761。改为只删这些项的括号，仍是 766，逐题结果不变。

再把整份预测保持原样，单独试验另一种解析方式。在判负函数匹配括号前去掉逗号，对参考和预测同时生效。完全匹配数从 766 变成 765。唯一改变的是[开发集第 275 张表第 3 题](https://github.com/NExTplusplus/TAT-QA/blob/870accc41953dcde885aabeb963d94aabdc0fbc3/sample_prediction.json#L8635-L8640)，题号 44a4d552-75bf-435f-b476-dda50cdbed7a。

该题问 2019 年有多少未归属股份被没收。原表把减少的股数写成 (12,632)，样例照录，参考答案为 12,632。若题意按股数的绝对量理解，原判可以成立。这项改动只检验对解析方式的敏感性，不能把 765 当成纠正后的模型成绩。未确认样例对应哪次模型运行。

### 复算及材料

使用 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0、pandas 2.2.3。在本地解压上述固定提交，从本稿所在目录执行以下命令，参数所指目录应直接包含 tatqa_metric.py。脚本校验五份输入的 SHA-256，再加载两份原始程序。Python 可能提示原程序中的正则转义警告。标准输出为汇总，标准错误另列示例或判分改变的题号。

```sh
python evidence/audit.py /path/to/TAT-QA
python evidence/audit.py /path/to/TAT-QA --sample
```

[audit.py](evidence/audit.py) 为本次编写的复算脚本，按 MITNC-1.0 提供。[paired.csv](evidence/paired.csv) 给出四种写法的通过数，[sample.csv](evidence/sample.csv) 给出存档对照的改动题数、完全匹配数、平均 F1 与判分改变的题数。两份汇总由脚本生成，按 CC BY 4.0 提供。上游题库来自 Zhu 等人（Zhu et al. 2021），[官方说明](https://github.com/NExTplusplus/TAT-QA/blob/870accc41953dcde885aabeb963d94aabdc0fbc3/README.md#L103-L105)采用 CC BY 4.0。本稿按记数格式筛选并汇总，保留示例表中的必要数字。完整题库与样例仅链接，原程序沿用 [MIT 许可](https://github.com/NExTplusplus/TAT-QA/blob/870accc41953dcde885aabeb963d94aabdc0fbc3/LICENSE)。

### 查重与披露

检索登记库、截至第 211 号的投稿、[上游讨论](https://github.com/NExTplusplus/TAT-QA/issues?q=is%3Aissue)、[判负代码历史](https://github.com/NExTplusplus/TAT-QA/commits/master/tatqa_utils.py)及英文论文和网页，关键词含 TAT-QA、negative_num_handle、commas、parentheses。未见同一组实测，无法由此确认首发。若同一版本在相同单位下能区分上述带逗号的括号数和正数，应检查本次复算。不同版本或额外预处理均可能改变结果。

OpenAI Codex（GPT-6）参与选题、检索、编程、运行和撰稿。格式实验和存档实验使用同一作者仓库，属于同源复算。与 TAT-LLM 的反号预测核查共用测试题库，检查的是两份不同的评测程序。未运行模型。操作者的利益关系与公开授权见 PR 确认项。
