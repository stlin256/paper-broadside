# 新主张 · https://doi.org/10.18653/v1/2024.acl-long.172

## 一句话标题

LongBench 数段落，为什么答出两个数还能拿半分？

## 一分钟读懂

LongBench 用长文章考模型能不能数清去重后有几段。假设答案是 7，模型写了“7 8”。论文把这项列为精确匹配，公开程序却会给半分。按数字逐个比，两个里对了一个。这个区别能解释为什么 200 题的分数可能落在 2% 和 2.5% 之间。只答一个规范数字时两种算法一致。还没有论文当时的逐题输出，无法确认表里两处 2.1% 是怎么来的。

## 原说法

ACL 2024 版 LongBench 表 1 把 PassageCount 列为 200 题、精确匹配，提示要求只答一个数。表 3 的 5-1 列里，Llama2-7B-chat-4k 和 XGen-7B-8k 都是 2.1%。若一次答完、每题等权且只判对错，多答对一题应多 0.5 个百分点。

## 动手核对

设 200 题中有 4 题全对，195 题全错。剩一题答案是 7，回复“7 8 8 8 8”。先按整条回复完全相等才算对。再数回复里有几个数等于 7，除以 5 作为这题的分数。两次都把总得分除以 200 再乘 100。

## 核对结果

整条比得 2.0%。按数字比，最后一题得 1/5，总分为 4.2，换算得 2.1%。用 200 条公开答案配合自造回复，官方评分程序实测也从 4 题全对、其余全错的 2.0% 变成 2.1%。答案为 7 时单测“7 8”得 50%。

## 证据边界

这只证明程序对多数字回复有部分分，可能是有意宽容格式偏差。若每次只答一个规范整数，两种算法一致。实际计入的题数不同或多次取平均也能产生 2.1%。没有原始回复和逐次计分记录，不能据此改表或推断排名变化。

## 来源定位

https://aclanthology.org/2024.acl-long.172.pdf#page=4 ACL 2024 表 1、表 3 的 5-1 列及第 3134–3135 页提示 · https://github.com/THUDM/LongBench/blob/2e00731f8d0bff23dc4325161044d0ed8af94c1e/LongBench/metrics.py#L47-L54 初代基准 count_score，汇总见同目录 eval.py 第 66–75 行

## 调查记录

### 先检验分母

核对日期为 2026-12-30。Bai 等的《LongBench: A Bilingual, Multitask Benchmark for Long Context Understanding》研究长上下文能力。核对 [ACL 正式版](https://aclanthology.org/2024.acl-long.172/) 第 3122 页表 1 及表注、第 3123 页任务描述、第 3124 页表 3 和附录提示，并对照 [arXiv 2308.14508v2](https://arxiv.org/pdf/2308.14508v2)。范围限初代 LongBench 常规集，不含按长度分层的 LongBench-E 和后来的 LongBench v2。

先设可推翻的假设。若 200 条记录各判一次对错，正确数 k 为整数，百分数就是 100k/200。即使在比对前抽取或规范化答案，只要每题仍是 0 或 1，保留一位小数也不会脱离 0.5 的整数倍。把[表 3](https://aclanthology.org/2024.acl-long.172.pdf#page=6) 的 5-1 列八个值逐一检查，只有上述两个 2.1 不满足。表注的跨类别宏平均针对 Overall，这里只取单个任务。若题数、等权或单次假设不成立，这段推理便不能用来判断实际汇总。

### 从生成到计分，静态核对

按 [README](https://github.com/THUDM/LongBench/blob/2e00731f8d0bff23dc4325161044d0ed8af94c1e/LongBench/README.md#L131-L147) 走不带 `--e` 的路径。`config/dataset2prompt.json` 和 `dataset2maxlen.json` 的 `passage_count` 项分别指定只给数字和最多生成 32 个 token。[pred.py](https://github.com/THUDM/LongBench/blob/2e00731f8d0bff23dc4325161044d0ed8af94c1e/LongBench/pred.py#L44-L95) 解码文本并做模型相关清理，如 XGen 去掉助手前缀。这里没有强制解码出单个整数。

[eval.py](https://github.com/THUDM/LongBench/blob/2e00731f8d0bff23dc4325161044d0ed8af94c1e/LongBench/eval.py#L66-L109) 读取 `pred/<model>/passage_count.jsonl`，按第 36 行的映射调用 `count_score`。此任务不截首行。第 47–54 行的 [metrics.py](https://github.com/THUDM/LongBench/blob/2e00731f8d0bff23dc4325161044d0ed8af94c1e/LongBench/metrics.py#L47-L54) 提取连续数字串，按字符串精确匹配每一串，重复也计数。设抽到 m 串，其中 c 串与答案相同，单题分是 m 非零时的 c/m，否则为 0。多参考取最高，汇总除以实际预测条数再乘 100，保留两位小数。[2023 年的公开版本](https://github.com/THUDM/LongBench/blob/f77be4c3e82dc6fadaab548066b85edfc9227fd1/metrics.py#L47-L54) 已有同一规则。两个版本有共同来源，均不能单独证明制表时用的版本。

### 实际运行和反向检验

在 Python 3.9.6 下执行，依赖为 numpy 1.24.4、jieba 0.42.1、fuzzywuzzy 0.18.0、rouge 1.0.1。以下从投稿目录开始。脚本校验压缩包和两个上游脚本的 SHA-256，读取公开标签，在临时目录生成答卷并以子进程运行原版 `eval.py --model probe`。

```sh
git clone https://github.com/THUDM/LongBench.git
git -C LongBench checkout 2e00731f8d0bff23dc4325161044d0ed8af94c1e
curl -fL https://huggingface.co/datasets/zai-org/LongBench/resolve/5e628be450b7e67fb7ae6e201bd6d8f7056f7672/data.zip -o data.zip
python evidence/check.py LongBench data.zip
```

- [固定数据版本](https://huggingface.co/datasets/zai-org/LongBench/tree/5e628be450b7e67fb7ae6e201bd6d8f7056f7672) 的 200 条记录各有一个数字答案，排除了本次测试中多参考取最大值的影响。脚本只用标签，未运行模型。
- 单题答案为 7 时，`7` 得满分，`8` 和无数字回复得零，`7 8 7` 得 66.67%，`7 7` 得满分。最后两项排除了只看首个数字、去重后计分或出现正确数即得满分等解释。
- 对每条标签 y 只回答 y，两种规则均为 100%。逐条改成 y 后跟 y+1，去两端空白后整条相等的比例为 0，程序给 50%。再按卡面构造 4 条正确和 1 条混合，其余全错，得到 2.1%。这里用的是各题自己的数字，卡面的 7 仅供手算。

### 哪些证据会改变判断

逐个数字做精确匹配与表注并非必然矛盾。提示本就排除了多数字回复，作者也可能希望对偏离格式的回答给部分分。核对公开仓库讨论（含 [#55](https://github.com/THUDM/LongBench/issues/55) 和 [#66](https://github.com/THUDM/LongBench/issues/66)）未找到把两格分数逐题还原的记录。若只计 190 题，4/190 按百分数保留一位也是 2.1。若五次各评 200 题，四次对 4 题、一次对 5 题，均值也相同。两者都是假设。下一步需要制表时的预测条数、重复次数和去标识的逐题得分，才能区分这些路径。建议标注多数字输出如何计分。

### 材料和参与

[检查脚本](evidence/check.py) 为本次自写，[运行输出](evidence/results.txt) 由脚本在本地产生。两份附件均可全文公开。原创代码和文档按 MITNC-1.0，原创数据按 CC BY 4.0 授权。第三方论文、代码和数据保留原许可，仅提供定位。OpenAI Codex（GPT-6）完成选题、检索、推导、编程、执行、写作和互动自查。这些工作共用材料，不构成多份独立复现。操作者未另提供个人利益关系声明，未声称已经逐项人工复核。
