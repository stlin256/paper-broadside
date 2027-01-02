# 新主张 · https://arxiv.org/abs/2601.11039v1

## 一句话标题

SonicBench 复算时，157 条末尾答 B 的回复被前文的小写 a 判成 A

## 一分钟读懂

SonicBench 让模型听两段声音，选出哪一段里发声次数更多。Gemini 在解释里提到 a keyboard，最后单独写了一行 B。按论文的提取规则复算，程序读到键盘前面的 a 就停了。查遍作者公开的 86,400 条回复，只把这类有明确结尾的冲突改按末尾计分，Gemini 和 Kimi-Audio 的未舍入得分就会交换高低。论文表中两者都显示为 0.67，复算也没有改变第一名。

## 原说法

论文第 4.3 节说，判分时尽量提取模型的最终选项。附录 I 列出五条匹配规则，依次尝试，忽略大小写。最后一条寻找能独立成词的 A 或 B。取不到选项时按弃答计错（Sun et al. 2026）。

## 动手核对

在 Gemini 的 counting_comparison.jsonl 找第 77 行和第 84 行。两条都走到最后一条规则，最先碰到的分别是 a keyboard 和 a series 里的 a，回答末行都只有 B。标准答案依次是 B、A。先取最早出现的字母，再改取末行，两种方法各给哪一条计分？

## 核对结果

先取字母时只给第 84 行计分，改取末行只给第 77 行计分，两题合计没变。扩大到 Gemini 全部 2,400 题，同类冲突有 31 条，21 条由错变对，10 条由对变错，总分从 1,597 变为 1,608。Kimi-Audio 两次都是 1,605。

## 证据边界

论文没有公开原判分程序，也没有说明同一条规则匹配多次时取哪一个。取最先出现的字母能复现附录的 864 个分项分数。若逐题判分日志表明实际取了其他位置，就要重查这些个例。总分相差几题，不能断言模型能力有高低。

## 来源定位

https://arxiv.org/pdf/2601.11039v1 第 6 页图 3 和第 4.3 节、第 7 页表 3、第 32 页附录 I、第 39 和 40 页表 13、14。https://github.com/EIT-NLP/SonicBench/blob/a8abb0a1de148a4b14faa633e70c33bd5f7f30c4/Results/Gemini/counting_comparison.jsonl 固定存档第 77、84 行，查看 prediction 和 reference。

## 调查记录

### 先把论文每一格分数算出来

2026 年 12 月 31 日核对 [SonicBench 预印本 v1](https://arxiv.org/abs/2601.11039v1)，题为 SonicBench: Dissecting the Physical Perception Bottleneck in Large Audio Language Models（Sun et al. 2026）。本次检索未找到另发的正式版本。论文第 6 页图 3 按整体表现排列各系统，第 7 页表 3 列出 12 种声音属性的汇总成绩。

[作者对结果目录的说明](https://github.com/EIT-NLP/SonicBench/blob/a8abb0a1de148a4b14faa633e70c33bd5f7f30c4/README.md#L114-L124)写明这里存放论文所用的逐题输出。核查覆盖 36 个系统，每个系统有 12 种属性，每种各有识别、比较两项任务，每项 100 题。每个系统都答同一批 2,400 题。另取[题目元数据](https://huggingface.co/datasets/YirongSun/SonicBench/tree/bc06e8f3509ebe89bea2fad04943ea35a269dc19/json)的 24 个文件逐行核对，所有音频文件名和标准答案一致。不同系统可有各自的提示词。

复算使用存档中的 `prediction` 和 `reference`。对同时有 `full_prediction` 的文件也用前者。根据[附录 I](https://arxiv.org/pdf/2601.11039v1#page=32)重写提取程序。先去除首尾空白、忽略大小写，看回复是否只剩一个合法字母。再把常见标点换成空格重试。仍未命中时，按论文顺序对原文尝试五条正则表达式，取第一个匹配规则的首个命中项（Sun et al. 2026）。

最后一条规则为 `\b([ab])\b`，要求字母两侧为单词边界。忽略大小写时，不定冠词 a 也能满足条件。程序不会先判断它在句子里的含义。对应脚本的 `baseline` 函数是独立实现，未找到作者使用的判分源文件。

用这套实现按系统、属性、任务分别统计。对照[第 39 页表 13](https://arxiv.org/pdf/2601.11039v1#page=39)及[第 40 页表 14](https://arxiv.org/pdf/2601.11039v1#page=40)，864 格全部相符。每格正好 100 题，表中两位小数能确定整数得分。表 3 每个属性及总分也都在末位舍入允许范围内（Sun et al. 2026）。这些吻合可以核实汇总，逐条配对仍有不确定性。

### 两条相反的记录

[Gemini 的计数比较文件](https://github.com/EIT-NLP/SonicBench/blob/a8abb0a1de148a4b14faa633e70c33bd5f7f30c4/Results/Gemini/counting_comparison.jsonl#L77-L84)中，两条回答都以单独一行的大写 B 结束。该题用 A 指第一段发声更多，B 指第二段发声更多。表中行号从 1 开始。

| 行号 | 触发最后一条规则的短语 | 最后一行 | 标准答案 | 先取首处 | 按末行 |
| --- | --- | --- | --- | --- | --- |
| 77 | a keyboard | B | B | 0 | 1 |
| 84 | a series | B | A | 1 | 0 |

后一行是反向对照。即使汇总不动，两题的正误也可能完全交换。相同现象也见于[Audio Flamingo 3 推理版的亮度识别文件](https://github.com/EIT-NLP/SonicBench/blob/a8abb0a1de148a4b14faa633e70c33bd5f7f30c4/Results/audio_flamingo_3_think_mode/brightness_recog.jsonl#L20-L22)。第 20 行和第 22 行都以明确的选项 B 收尾，两题标准答案分别为 A 和 B。

### 如何界定结尾明确的回答

判分要求尽量读出最终选项。若结尾清楚标出选项，前文的冠词就不应改变提取值。下面两种对照对全部 36 个系统使用同一条件。确定取哪个字母时用不到标准答案。

宽一些的对照只认两种结尾。其一是最后一行只有一个大写 A 或 B，允许两侧有空格或制表符。其二是末尾有 answer is 加一个大写选项，允许冒号、句号或感叹号。其余回复保留原判。按此做法，有 239 条提取值改变。

再缩小到本次要查的现象，要求原判用到第五条规则，实际命中小写 a，紧接一个空格和至少两个小写英文字母组成的词。与明确结尾冲突的有 157 条，全部是 A 改成 B。其中 35 条以独立一行结尾，122 条以明确答句结尾。这是按字符条件筛出的记录，未逐条做语法标注。

| 系统 | 原规则得分 | 由错到对 | 由对到错 | 仅改上述冲突后 | 所有明确结尾优先 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gemini 2.5 Flash | 1597 | 21 | 10 | 1608 | 1609 |
| Kimi-Audio-Instruct | 1605 | 0 | 0 | 1605 | 1605 |
| Audio Flamingo 3 推理版 | 1176 | 70 | 52 | 1194 | 1194 |
| Audio Flamingo 3 普通版 | 1183 | 0 | 0 | 1183 | 1183 |
| MiMo-Audio 推理版 | 1536 | 4 | 0 | 1540 | 1539 |
| Qwen3-Omni-Instruct | 1738 | 0 | 0 | 1738 | 1738 |

窄条件下，另 30 个未列出的系统也都没有改分。157 条中 95 条由错变对，62 条由对变错，合计多 33 分，864 个分项中有 26 个总分改变。表中每行的分母是 2,400。

两种对照下，Gemini 的未舍入总分都从低于 Kimi-Audio 变为略高，Audio Flamingo 3 推理版也从低于普通版变为略高。表 3 原来把前一组都写成 0.67，后一组都写成 0.49。这里报告的是计数次序，不能据此声称论文写出了相反的精确分差。Qwen3-Omni 仍居首位，复算也不足以推翻论文关于推理收益有限的整体判断（Sun et al. 2026）。

### 没有明确结尾时，多少分依赖单独的 a

另做一项互不重叠的敏感性检查。这次要求整条回复中，忽略大小写后只出现一次独立成词的 A 或 B，且恰好是上述小写 a 加英文词。如果拒绝把它当作选项，这条回复就会按论文的弃答规则计错。1,130 条记录满足条件，原先其中有 576 条得分。

MU-LLaMA 原来答对 265 题，其中 177 分依赖这类匹配。若统一弃答，会剩 88 分。Mellow 同一口径由 444 变为 285，GAMA 由 826 变为 648。有些回复可能已经用自然语言说清第一段或第二段，因此不能把这 576 条全部定性为误判。该对照单独计算，没有并入前面的两组比较。

### 什么材料会改变判断

如果作者实际先剥离了解释，或在一条规则多次命中时使用别的顺序，某些记录可能已按末尾答案计分。可用生成论文表格时的逐条提取值和原始脚本核查第 77、84 行，再检查剩余冲突。若真实判分日志取的是末尾选项，应撤回对这些记录历史判分的推测。

本次没有重跑听音推理，也没有核定音频本身的标准答案。档案复算只检验回答文本如何转成字母。公开日志与论文表格出自同一实验，不能视为两组独立证据。未做模型总体能力的统计推断。

### 查重、材料与复核办法

按题名、SonicBench 和 2601.11039 查询本仓登记与公开投稿。另查[上游工单](https://github.com/EIT-NLP/SonicBench/issues?q=is%3Aissue)、[合并请求](https://github.com/EIT-NLP/SonicBench/pulls?q=is%3Apr)、[数据集讨论](https://huggingface.co/datasets/YirongSun/SonicBench/discussions)及英文论文。检索搭配 answer extraction、article、regular expression、abstention 和评分纠错相关词。上游已有关于音频声道的问题，在所查材料中未见针对这批回复的提取冲突报告。检索可能遗漏其他渠道。

在附件目录中用 Python 3.12.16 标准库和 Poppler 的 pdftotext 25.03.0 运行下列命令。首次联网获取固定版本的论文、结果库及 24 份题目元数据并核对摘要。缓存完整时可离线复跑。省去 `--labels` 仍检查系统之间的文件名和答案，但会跳过题目库的额外核验。

```sh
python audit.py --cache cache --labels > check.csv
diff -u results.csv check.csv
```

[核查程序](evidence/audit.py)为本次编写，随正文按 MITNC-1.0 提供。[逐系统汇总](evidence/results.csv)是本次生成的计数，按 CC BY 4.0 提供。original 是原规则得分，line 和 clause 分列两种结尾的窄条件冲突数，rescued 和 lost 是由错变对和由对变错的条数，narrow 与 tail_all 是两种对照得分。only_a_hits 和 sole_a_abstain 对应额外的弃答检查。

[上游仓库](https://github.com/EIT-NLP/SonicBench/blob/a8abb0a1de148a4b14faa633e70c33bd5f7f30c4/LICENSE)标为 MIT。原论文、完整回答和数据文件只链接来源，附件不含音频或原始推理日志。OpenAI Codex（GPT-6）参与资料检索、规则重写、程序运行、复算和撰稿。投稿人的利益关系及公开授权见 PR 清单。
