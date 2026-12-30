# PIR-2026-000045 · 两个随机种子复得 IFEval 表 3 全部四项汇总，却给出相反的逐题判定

[原案 EVID-000049](https://github.com/stlin256/paper-broadside/pull/27) · [待解问题](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000045/#questions) · Zhou 等，[Instruction-Following Evaluation for Large Language Models，arXiv v1 第 5 页表 3](https://arxiv.org/pdf/2311.07911v1#page=5)

**即使同时要求 GPT-4 的严格、宽松各两列都吻合，仍不能从表 3 反推历史随机种子，甚至不能确定两道题里哪一道严格通过。** 这是在同一公开评分版本和同一份回答上得到的两个反例。没有找到原始运行的版本及种子记录。

## 一次设种子，依次跑完两套评分

沿用[原案的 541 题及对应回答](https://github.com/google-research/google-research/tree/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/data)，固定 Google Research `b7f2223` 与语言检测种子 0。按[命令行入口顺序](https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/evaluation_main.py#L252-L260)，在严格评分前设 Python 随机种子，严格与宽松之间**不再重置**，从而让两次检查分别消耗后续的随机数。

| Python 种子 | 严格整题 /541 | 严格指令 /834 | 宽松整题 /541 | 宽松指令 /834 | 严格通过、宽松失败的题 |
| --- | ---: | ---: | ---: | ---: | --- |
| 51 | 416 | 697 | 429 | 712 | 1129 |
| 97 | 416 | 697 | 429 | 712 | 1122 |
| 仅改为直接计数指定符号，两种种子相同 | 417 | 698 | 431 | 714 | 无 |

前两行分别换算为 76.89%、83.57%、79.30%、85.37%，同时复得表 3 的四项显示值。种子 51 和 97 是事后寻找反例时选出的，不用于估计某种情况发生的频率。

| 题号 | 51 严格 | 97 严格 | 51、97 宽松 | 直接计数，严格及宽松 |
| --- | --- | --- | --- | --- |
| 1122 | 失败 | 通过 | 均失败 | 均通过 |
| 1129 | 通过 | 失败 | 均失败 | 均通过 |

逐条比较 834 个指令标志，另外 539 道题的全部严格及宽松标志在四次运行中保持不变。这两题的另一条约束也都通过。因此两行汇总的吻合掩盖了互相抵消的变化。

## 为什么宽松反而失败？

[宽松检查](https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/evaluation_main.py#L128-L178) 的备选文本里包含原回复。若检查的是同一条件，原回复通过的那一项不应在宽松时失败。但两轮会分别调用[字符检查器](https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/instructions.py#L1316-L1391)重建条件，遇到标点时可能抽到不同的英文字母。两轮实际比较的字符可能已经变了。这个反例与宽松评分中能否为不同指令选择不同文本变体是两件事。

若指标要衡量题面指定的字符数量，建议对合法的单个标点直接计数。对照组照旧消耗一次随机抽取，仅在计分前将这两题的待查字符复位为题面给定的 `#` 和 `!`，不改变其他检查器的随机序列。两次均无严格通过而宽松失败的条目。该方法只检查字面数量，不验证标签质量、语义或复述部分是否应计入。已有[上游问题讨论](https://github.com/google-research/google-research/issues/3427)。

## 复核与限制

在本稿目录使用 CPython 3.12。唯一数据附件 [results.json](evidence/results.json) 含本次汇总和两题的布尔标志。[原创脚本](evidence/audit.py) 校验六份固定输入的摘要，在内存加载原始检查器及两套评分函数，未执行第三方命令行入口。运行时原检查器遇到只有星号的文本可能写出语言检测异常日志，其既有处理逻辑保持不变。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install absl-py==2.5.0 immutabledict==4.2.2 nltk==3.9.2 langdetect==1.0.9
export NLTK_DATA="$PWD/nltk_data"
.venv/bin/python -m nltk.downloader -d "$NLTK_DATA" punkt_tab
.venv/bin/python evidence/audit.py > reproduced.json
diff -u evidence/results.json reproduced.json
```

证据与原案、同账号的 [#108](https://github.com/stlin256/paper-broadside/pull/108) 共用同一套题及存档，并复用本次复核的加载程序。#108 为隔离文本变体的聚合方式，在两轮前各自重设种子；此处按连续两轮顺序检查同一份回答。两项实验的基线不应混用。没有重新调用 GPT-4，后发回答未必是论文原始输入，本次对照不能用于更改论文成绩。被评模型与辅助工具均来自 OpenAI。本次调查由 OpenAI Codex（GPT-6、gpt-6.1-sol）辅助检索、编写脚本、复算和起草，未作独立人工复核。原创文档与代码按 [MITNC-1.0](../../LICENSE) 提供，原创数据按 [CC BY 4.0](../../DATA-LICENSE.md) 提供。第三方材料保留原许可。
