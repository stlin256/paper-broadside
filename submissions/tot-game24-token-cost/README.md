# Tree of Thoughts 表 7 的 24 点成本能由同一行的 token 数算出吗？

Yao 等的 *Tree of Thoughts: Deliberate Problem Solving with Large Language Models*（NeurIPS 2023）在[附录 B.3 第 14 页表 7](https://proceedings.neurips.cc/paper_files/paper/2023/file/271db9922b8d1f4dd7aaef84ed5ac703-Paper-Conference.pdf#page=14)列出 24 点任务每题的生成量、输入量和费用。**按作者公开的 GPT-4 计价公式，ToT 行的 5.5k 个生成 token 和 1.4k 个输入 token 合计 0.372 美元，表中列的是 0.74 美元。** [arXiv v2](https://arxiv.org/pdf/2305.10601v2#page=14)（2023-12-03）同页也这样写。该节在汇总两项实验的费用时再次使用了 0.74 美元。

## 不知道单价也能检查

第 5 页 §4 交代了默认模型为 GPT-4，§4.1 说明使用 100 道题。表 7 的 CoT（100 次中取最佳）每题生成 6.7k、输入 2.2k，费用为 0.47 美元。ToT 的两项用量都更少，费用却高出 0.27 美元。只要两行按每题统计全部用量，且输入和生成各自适用相同的非负单价，费用就不可能这样排序。换一组统一单价也无法解释。

[作者在 2023 年 5 月公开的计费代码](https://github.com/princeton-nlp/tree-of-thought-llm/blob/4bc4c1b31774c8903d84c2edb62fcb2e0442bbc7/models.py#L23-L34)将 API 返回的两类用量分别累加。以千 token 为单位，每题美元成本为 `0.06 × 生成量 + 0.03 × 输入量`。下表按这个公式复算。区间允许表中两项用量各有 ±0.05k 的四舍五入误差，费用各有 ±0.005 美元的误差，保留端点以放宽检验。

| 方法 | 按印出的用量计算（美元） | 用量允许的费用范围（美元） | 表列费用允许的范围（美元） |
| --- | ---: | ---: | ---: |
| IO（100 次取最佳） | 0.138 | 0.1335–0.1425 | 0.125–0.135 |
| CoT（100 次取最佳） | 0.468 | 0.4635–0.4725 | 0.465–0.475 |
| ToT | 0.372 | 0.3675–0.3765 | 0.735–0.745 |

只有 ToT 的两个区间没有交集。即便两项用量都向下截断，费用也低于 `0.06 × 5.6 + 0.03 × 1.5 = 0.381` 美元。若保留 5.5k 的生成量和 0.74 美元的费用，按上述四舍五入口径反推，输入量需约为 **13.40k 至 13.93k**。这是条件推算，不能确定原实验应填的精确数字。

## 公开日志能说明什么

[作者的说明](https://github.com/princeton-nlp/tree-of-thought-llm/blob/8050e67d0e3a0fddc424d7fa5801538722a4c4cc/README.md#L81-L83)特别指出，公开的 ToT 日志来自论文之后的重跑，成功率为 69%，原先在 notebook 里运行的实验为 74%。两者必须分开。下表从三份日志的 `usage_so_far` 复算，每份各 100 题。首列链接指向与计价代码同一提交的原文件。

| 公开日志 | 每题生成 token | 每题输入 token | 每题美元成本 | 至少有一个成功答案的题数 |
| --- | ---: | ---: | ---: | ---: |
| [IO](https://github.com/princeton-nlp/tree-of-thought-llm/blob/4bc4c1b31774c8903d84c2edb62fcb2e0442bbc7/logs/game24/gpt-4_0.7_naive_standard_sample_100_start900_end1000.json) | 1,800.08 | 1,000 | 0.1380048 | 33 |
| [CoT](https://github.com/princeton-nlp/tree-of-thought-llm/blob/4bc4c1b31774c8903d84c2edb62fcb2e0442bbc7/logs/game24/gpt-4_0.7_naive_cot_sample_100_start900_end1000.json) | 6,748.62 | 2,185 | 0.4704672 | 49 |
| [ToT 重跑](https://github.com/princeton-nlp/tree-of-thought-llm/blob/4bc4c1b31774c8903d84c2edb62fcb2e0442bbc7/logs/game24/gpt-4_0.7_propose1_value3_greedy5_start900_end1000.json) | 5,478.59 | 13,879.36 | 0.7450962 | 69 |

[运行代码](https://github.com/princeton-nlp/tree-of-thought-llm/blob/4bc4c1b31774c8903d84c2edb62fcb2e0442bbc7/run.py#L108-L126)记录累计用量。CoT 日志从索引 931 到 932 时两项计数同时回落，故把 931 和 999 两段末值相加，得到生成 674,862、输入 218,500。其余两份取各自末值。三份日志共 300 行的累计费用均与公式相符，绝对误差小于十亿分之一美元。成功题数仅按日志中已有的通过标记统计，用于区分运行批次。

在这组公开数据里，ToT 相对 CoT 每题节省了约 0.0762 美元的生成费用，却多花了约 0.3508 美元的输入费用，合计多花约 0.2746 美元。重跑的 100 题中，输入最少的一题也用了 4,824 个 token。这样的输入量可以解释费用排序。重跑费用按美分四舍五入为 0.75 美元，IO 同理为 0.14 美元，均比表列高一美分，不能据此声称已逐项还原表 7。

## 待澄清之处

[Intuitive Papers 的解读](https://intuitivepapers.ai/tree-of-thoughts-deliberate-problem-solving/)也已指出这处差异，并提出输入量漏写一位的解释。本次补充了不依赖单价的比较、舍入范围和三份日志的逐行核算。解读和本稿都依赖同一组公开材料。截至本次核查，在会议版、arXiv v2 和作者仓库的相关讨论中未找到对这个单元格的正式更正。

输入量排印有误是一种可能。另一种可能是用量列仅统计部分调用，费用列却涵盖了额外的候选评估等调用，或两列来自不同运行。若能提供原 74% 那次运行的两类累计用量、计价规则和各列涵盖的调用范围，就能核对哪个字段需要更正，或说明为何不能直接比较。这里不判断实际账单、解题成功率或作者意图。

## 复核与附件

唯一附件为本次编写的 [check_cost.py](evidence/check_cost.py)，仅使用 Python 3.9+ 标准库。从本文所在目录执行下列命令。第一条离线复算表中数字，第二条读取上面三个固定版本的公开 JSON，核对 SHA-256 后再算日志。也可将三个文件按原名放入同一目录，改用 `--logs 目录路径`。

```sh
python3 evidence/check_cost.py
python3 evidence/check_cost.py --fetch
```

OpenAI Codex（GPT-6）参与选题、查重、核对 PDF 和代码、编写与运行脚本及起草。实际运行了离线计算和本地日志模式，未调用 GPT-4 重做实验，未取得原 notebook 或账单。论文、代码和日志均来自作者，按同源材料处理。附件可全文公开，只输出汇总结果。原创文档与脚本按 MITNC-1.0（No Claude）授权，原创数据按 CC BY 4.0 授权。第三方材料只链接或引用必要事实，保留原许可。
