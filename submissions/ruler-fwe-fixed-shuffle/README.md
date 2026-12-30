# RULER FWE：同一词数的样本复用词位，按位置取词可接近满分

投稿类型：新主张（评测口径）。论文：[RULER: What's the Real Context Size of Your Long-Context Language Models?](https://arxiv.org/abs/2404.06654v3)，COLM 2024，arXiv v3（2024-08-06）。核查日期：2026-12-30。

## 原文与可核查的问题

[§3.3](https://arxiv.org/html/2404.06654v3#S3.SS3)把聚合任务作为摘要能力的代理，要求 FWE 返回上下文中出现次数最多的三个编码词；[附录 D 表 8](https://arxiv.org/html/2404.06654v3#A4.T8)要求忽略点号噪声，[附录 B 表 5](https://arxiv.org/html/2404.06654v3#A2.T5)将 ζ 分布参数 α 设为 2.0。[§4](https://arxiv.org/html/2404.06654v3#S4)说明按目标答案是否出现来计算召回。这里核查的是：**固定种子生成的同词数样本，是否必须逐词计频才能答对？**

公开生成器先按频率名次展开词表，再用新建的 `random.Random(args.random_seed)` 打乱词序。虽然每题的词表会变，但同一配置和种子下，如果展开后的总词数相同，各频率名次的计数和洗牌排列也相同。于是某个词位对应的是同一频率名次，而不是同一个词。可在 [2024 年初版公开代码第 68–85 行](https://github.com/NVIDIA/RULER/blob/4f6507ee054935417007791211b1f33e2fa2ab68/scripts/data/synthetic/freq_words_extraction.py#L68-L85)及[本次核对的公开版本第 74–107 行](https://github.com/NVIDIA/RULER/blob/db43f92ff634bbce1c33d1fb15858aec4bba509a/scripts/data/synthetic/freq_words_extraction.py#L74-L107)直接核对。种子在一次生成调用内沿用，但可[按批次改变](https://github.com/NVIDIA/RULER/blob/db43f92ff634bbce1c33d1fb15858aec4bba509a/scripts/data/prepare.py#L105-L109)，所以不主张不同种子共用相同词位。

## 复算方法与结果

每组先取前 25 条带金标的样本做校准。对每个见过的**实际总词数**（含点号），用首条对应校准样本记下三个金标词各自首次出现的词位。留出样本只用总词数选表、读取三个词位；不计算各词频次，也不读取该样本的金标作预测。遇到未见词数则弃答并计零分。各组校准与留出的三词金标集合均无重合。

同题对照把上下文中的词逐样本重新洗牌（固定随机流，可重跑），保留词频、总词数和金标，不重做校准。报告[上游 `string_match_all` 召回](https://github.com/NVIDIA/RULER/blob/db43f92ff634bbce1c33d1fb15858aec4bba509a/scripts/eval/synthetic/constants.py#L28-L45)，也报告无视顺序、三个词全部正确的题数。完整计频对照忽略点号，并检查第三与第四名不并列。

| 数据与标称长度 | 留出 | 固定词位：召回 / 全对 | 重洗牌：召回 / 全对 |
| --- | ---: | ---: | ---: |
| 2024 年公开生成器，4K | 475 | 99.58% / 473 | 23.37% / 3 |
| 本次核对的公开生成器，4K | 475 | 99.37% / 472 | 25.26% / 0 |
| 同上，32K | 225 | 100.00% / 225 | 22.67% / 1 |
| 同上，128K | 100 | 100.00% / 100 | 24.67% / 2 |
| 第三方 DHSA 公开快照，4K | 475 | 98.11% / 466 | 24.14% / 5 |

五组中，完整计频对照全对；固定词位法在校准覆盖的留出题上也全部答对。两个 4K 本地生成组各生成 500 条，32K 和 128K 分别生成 250 和 125 条。合成使用两版官方生成函数、基础提示模板和种子 42；用固定版 [GPT-2 分词器](https://huggingface.co/openai-community/gpt2/blob/607a30d783dfa663caf39e06633721c8d4cfcd7e/tokenizer.json)确定长度预算，未运行 GPT-2 模型。第三方组来自 [DHSA 数据卡](https://huggingface.co/datasets/sxiong/DHSA_RULER)对应的[固定版 `4096/fwe.jsonl`](https://huggingface.co/datasets/sxiong/DHSA_RULER/blob/ef385df235486f995dace7e937c3219a2424e0e7/4096/fwe.jsonl)，不是 RULER 论文原始评测数据。

唯一附件：[复算脚本](evidence/reproduce.py)。它只下载固定版本的公开材料，从已核对的官方脚本提取生成与评分函数，不运行上游入口脚本；只输出汇总，不转载题目、金标或模型输出。复算环境：Python 3.9.25、NumPy 1.26.4、SciPy 1.13.1、tokenizers 0.19.1；CPU 即可。从投稿目录执行：

```bash
python -m pip install numpy==1.26.4 scipy==1.13.1 tokenizers==0.19.1
python evidence/reproduce.py
```

## 证据边界与待核对事项

另用不调用附件的标准库程序复核了第三方快照。校准时也不看金标，而是从前 25 条输入中按词频找出前三名、记录首次出现位置。预测函数只接收留出题的词序列和位置表，最后才比对金标。原顺序命中 1,398/1,425 个目标词（466/475 题全对）；另外 9 题均因词数未见而弃答。按相同随机流重新打乱后，仅命中 344/1,425 个目标词（5/475 题全对）。这是对同一快照的第二种算法核对，不是另一套独立数据。

固定的是**按空格切分的词位**，不是模型分词器的 token 下标。即使都是标称 4K，各题实际词数也可能不同；位置表不保证跨词数、跨种子或跨分片通用。基线需要同分布输入做校准，不能把它当作论文里零样本模型的行为。重洗牌后的非零召回也不意外：高频词本来就占据更多位置。没有运行论文模型或核对其原始逐题预测；结果只说明在这些输入上，高分不必依靠全局计频，不能推出模型利用了该模式、原论文分数错误、存在训练数据泄漏或其他子任务也受影响。

[§5](https://arxiv.org/html/2404.06654v3#S5)讨论了 CWE 的复制行为和 FWE 对 α 的敏感性，但两者不是这里的跨样本词位复用。[上游 PR #93](https://github.com/NVIDIA/RULER/pull/93)调整了长度预算，没有改掉 FWE 的固定种子洗牌。[官方 v1 后续评测入口](https://github.com/NVIDIA-NeMo/Skills/blob/f4a3fd8e524acd9abd1fea4387e8f179f6d51cf3/nemo_skills/dataset/ruler/prepare.py#L92-L115)仍调用 RULER 生成器，但下载时不锁定 Git 提交，不能由此反推历史运行版本。按篇名、简称和 arXiv 号复查[登记库](https://stlin256.github.io/paper-broadside/registry.json)、[任务队列](https://stlin256.github.io/paper-broadside/tasks.json)和[已有 PR](https://github.com/stlin256/paper-broadside/pulls?q=is%3Apr+RULER)，未找到同项投稿。若要判断模型分数是否受影响，应对同一模型、模板和预算分别测试原排列与逐题独立的排列。

AI 披露：CodeBuddy 辅助检索、比对代码、编写并运行复算脚本、起草投稿；本轮复核使用 CodeBuddy（GPT-6.2-Astra）重跑附件并交叉核算。两轮均为自动核查，不代替人工科学复核。本文与脚本为本次核查撰写，拟按仓库的 MITNC-1.0 提交；原创汇总数据拟按 CC BY 4.0 提交。上游 RULER [代码](https://github.com/NVIDIA/RULER/blob/db43f92ff634bbce1c33d1fb15858aec4bba509a/LICENSE)和第三方材料仍适用各自的许可，只提供来源链接，不随本投稿重新授权。
