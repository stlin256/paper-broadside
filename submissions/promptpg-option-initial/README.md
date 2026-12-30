# 新主张 · PromptPG / TabMWP（ICLR 2023，arXiv:2209.14610v3）

## 一句话标题

PromptPG：一次测试中，75 个正确的选项名称没被判对

## 一分钟读懂

如果选项是 A：Blue、B：Red、C：Green，回答“答案是 Blue”指的是第一项，不是 B 项。PromptPG 用表格数学题评测模型；它的评分器有时先取英文名称的首字母，再把字母当编号。作者公开的一次测试里，按回答末尾逐字写出的完整选项重计，75 题从错变对。没有重新提问模型，也没有改变其他题的判分。

## 原说法

论文第 2.2 节把选择题答案定义为选项中的文本；第 4.1 节说，先用规则抽取回答，再选与生成答案最相似的选项。核查只看回答末尾完整写出唯一选项的情形，不判断解题思路。

## 动手核对

自造一题，选项按 A：Blue、B：Red、C：Green 排列。分别读三条回答：Blue；The answer is A.；The answer is Blue.。先按文字选，再试着只读最后一条中 Blue 的首字母，把它当作选项编号。两种读法指向同一项吗？

## 核对结果

实跑作者脚本，三条回答依次被读为 Blue、Blue、Red。PromptPG 种子 2 的存档中，116 条符合筛选，77 条被读成另一个选项。优先按完整名称重计，75 条由错变对，0 条由对变错；总正确数从 5,397 变为 5,472，分母都是 7,686。

## 证据边界

单独答字母本来就是合理格式。首字母恰好等于正确编号时也不会失分，错误答案有时反而会被判对。这里只重算一次公开运行；论文主表的 68.23% 是三次平均，不能据此修正它。对照的同种子基线也受影响，未发现这条规则制造了该次领先。

## 来源定位

https://github.com/lupantech/PromptPG/blob/5a1a52214521590b075f545b76a4f5ce666345e3/run_gpt3_rl/utilities.py#L33-L59 公开提取函数第 33–59 行；原论文 arXiv:2209.14610v3 第 3 页 §2.2、第 6 页 §4.1、第 7 页表 3；种子 2 存档题号 1935。

## 调查记录

核查日期：2026-12-30。对象为 [Dynamic Prompt Learning via Policy Gradient for Semi-structured Mathematical Reasoning](https://arxiv.org/abs/2209.14610v3)（ICLR 2023，v3 发布于 2023-03-02）。[§2.2](https://arxiv.org/pdf/2209.14610v3#page=3) 声明选择题答案是选项文本；[§4.1](https://arxiv.org/pdf/2209.14610v3#page=6)同时说明用正则抽取、按相似度选项，并对 few-shot 实验重复三次。合理预期是：完整选项逐字相等且唯一时，应能与单独字母区别。若代码不触发该分支、存档未出现这种输出、或重计不改任何判分，就不能以此说明该次运行失分。

### 代码路径与证据

固定作者仓库 `5a1a522`。在[推理代码第 220–248 行](https://github.com/lupantech/PromptPG/blob/5a1a52214521590b075f545b76a4f5ce666345e3/run_gpt3_rl/run_gpt3.py#L220-L248)，原始输出先抽取预测，再归一化、比较并保存。识别到 `The answer is ` 后紧接大写字母时，抽取函数不检查字母后是否还有文字。首字母在 A–F 且在本题选项范围内时，直接按字母取选项；若在 A–F 但超出本题选项数，则随机取一个已有选项。两条路径都在文本相似度比较之前返回。[随机示例基线](https://github.com/lupantech/PromptPG/blob/5a1a52214521590b075f545b76a4f5ce666345e3/run_gpt3/utilities.py#L32-L58)有同样的分支。[汇总脚本](https://github.com/lupantech/PromptPG/blob/5a1a52214521590b075f545b76a4f5ce666345e3/evaluate_acc.py#L27-L54)只读取预存的逐题判分。两份抽取文件与 [2022 年首次公开提交](https://github.com/lupantech/PromptPG/commit/869bae8ffb8288ccc3102293b3090ec2aa17f618)一致，两份结果文件的路径历史也追溯至该提交。

例子可核对 [PromptPG 存档题 1935 的输出、抽取及判分](https://github.com/lupantech/PromptPG/blob/5a1a52214521590b075f545b76a4f5ce666345e3/results/gpt3_rl/exp1_test_TQ-SA_2_seed_2.json#L4968-L4973)和[参考选项顺序](https://github.com/lupantech/PromptPG/blob/5a1a52214521590b075f545b76a4f5ce666345e3/data/tabmwp/problems_test.json#L12500-L12506)。输出明写第 4 项，且为参考答案；名称首字母 B 让脚本改取第 2 项。这不是越界随机分支。反例是[同份存档题 3688](https://github.com/lupantech/PromptPG/blob/5a1a52214521590b075f545b76a4f5ce666345e3/results/gpt3_rl/exp1_test_TQ-SA_2_seed_2.json#L9466-L9471)，首字母 A 恰好指向模型写出的第 1 项，原判不变。

### 筛选和计数

两份存档都是种子 2、两示例、带推理的同一批 7,686 题，其中 1,992 题是选择题。按公开程序还原初始抽样、题序和抽取器的随机流；逐题断言重放的预测和对错均等于存档，然后才做对照。筛选不用参考答案：回答结尾须为大小写一致的 `The answer is X`，X 逐字等于唯一的、超过一个字符且以 A–F 开头的选项，只允许多一个句号。开头、普通分句或换行、以及存档中的字面 `\n` 分隔均可；排除其他优先规则抢先匹配的情况。不是同义词判分，也不从推理中猜答案。只对命中记录改用完整选项，仍用同一归一化和参考判分，其他题一律保留原判。

| 公布的单次存档 | 符合筛选 | 抽到另一选项 | 错→对 / 对→错 | 原正确数 → 重计正确数 |
| --- | ---: | ---: | ---: | ---: |
| [PromptPG](https://github.com/lupantech/PromptPG/blob/5a1a52214521590b075f545b76a4f5ce666345e3/results/gpt3_rl/exp1_test_TQ-SA_2_seed_2.json) | 116 | 77 | 75 / 0 | 5,397 → 5,472 |
| [随机示例 CoT GPT-3](https://github.com/lupantech/PromptPG/blob/5a1a52214521590b075f545b76a4f5ce666345e3/results/gpt3/exp4_test_TQ-SA_2_seed_2.json) | 78 | 57 | 51 / 2 | 4,882 → 4,931 |

PromptPG 的 77 条中，两条即使按完整名称读仍然答错。仅保留首字母在本题编号范围内的 56 条，仍有 36 条抽到别的选项、34 条错→对；排除字面 `\n` 分隔后，另一个敏感性检查留下 91 条、55 条错→对。两种检查是重叠子集，不能相加。按全部题计，PromptPG 从 70.21858% 到 71.19438%，变化为 75/7,686，即 0.97580 个百分点；基线从 63.51808% 到 64.15561%。[作者复现说明](https://github.com/lupantech/PromptPG/blob/5a1a52214521590b075f545b76a4f5ce666345e3/README.md#L190-L215)区分单次存档与三次汇总。未重训、未调用模型 API、未复现另外两个种子，也未审阅不符合筛选条件的歧义回答。

### 重做与查重

唯一附件：[复算脚本](evidence/reproduce.py)。只需要 Python 3.9 和 NumPy（实测 1.26.4），不需要 GPU 或 API 密钥。以下命令只取所需上游文件，不取题图；在投稿目录运行：

```bash
python -m pip install numpy==1.26.4
git clone --filter=blob:none --no-checkout https://github.com/lupantech/PromptPG.git PromptPG
git -C PromptPG sparse-checkout set --no-cone '/run_gpt3/*.py' '/run_gpt3_rl/*.py' '/data/tabmwp/problems_train.json' '/data/tabmwp/problems_test.json' '/results/gpt3/exp4_test_TQ-SA_2_seed_2.json' '/results/gpt3_rl/exp1_test_TQ-SA_2_seed_2.json'
git -C PromptPG checkout --detach 5a1a52214521590b075f545b76a4f5ce666345e3
python evidence/reproduce.py PromptPG
```

按 PromptPG、TabMWP、正式题名和 arXiv 号查 Paper Broadside 的登记、任务、投稿目录和全状态 PR，未见这篇论文。检索了作者[公开 issue/PR](https://github.com/lupantech/PromptPG/issues?q=is%3Aissue)、论文名与 `answer extraction`、`first letter` 等组合；未找到针对该分支和这批归档的相同复算。这不是全网首报证明；其他基准的[答案抽取问题](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000070/)早已有讨论。

CodeBuddy（GPT-6.2-Astra）辅助检索、编写并运行复算和起草；重复使用同一上游数据不是独立模型复现。正文、脚本、颜色算例为本次核查撰写，按 MITNC-1.0 授权，原创汇总数据按 CC BY 4.0 授权。上游[代码许可](https://github.com/lupantech/PromptPG/blob/5a1a52214521590b075f545b76a4f5ce666345e3/LICENSE.md)及其他第三方权利不变；不附原题、表格、推理全文或预测文件。投稿人已亲自核对本篇正文、附件及互动证据卡，同意公开，并声明无相关利益关系。
