# PIR-2026-000061 · 只排除 GSM8K 第 750 题后，六组准确率差距如何变化？

[待解问题](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000061/#questions) · [原证据 EVID-000065](https://github.com/stlin256/paper-broadside/blob/d0c69430cb6b40216348d83dcf4d64ce0f960c40/submissions/gsm8k-two-labels/README.md) · [Cobbe 等，Training Verifiers to Solve Math Word Problems，v2，§4.2 与图 5](https://arxiv.org/pdf/2110.14168v2#page=8)

只排除第 750 题，保留第 455 题原标签，四组公开示例的顺序不变。**6B 的验证相对微调优势从 17.3616 增至 17.3748 个百分点，175B 的优势从 21.5315 降至 21.4719 个百分点。** 原稿最后一列同时修改了第 455 题，本次将两个操作拆开，并比较同一题上两组回答的得失。

## 分开看分子、分母

用 F 表示微调，V 表示验证筛选。下表是答对题数，题号从 1 开始。

| 条件 | 计入题数 | 6B F | 6B V | 175B F | 175B V |
| --- | ---: | ---: | ---: | ---: | ---: |
| 保留原标签 | 1,319 | 286 | 515 | 458 | 742 |
| 只排除 750 | 1,318 | 286 | 515 | 458 | 741 |
| 排除 750，再把 455 改为 240 | 1,318 | 287 | 516 | 459 | 742 |

第 750 题只有 175B V 与原标签一致。删题后，涉及它的三组比较各减少一次单方答对，其他三组的答对数差不变。第 455 题四组同错，按原案改判后四组同对，任一配对的答对数差都不变。

## 六组逐题比较

差距取甲的准确率减乙的准确率，单位是百分点。两列单方答对数均在只排除 750 后统计。差距等于二者之差除以计入题数再乘 100，变化量用未舍入值相减。

| 甲 − 乙 | 仅甲对 | 仅乙对 | 原差距 | 删题后 | 变化 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 6B V − 6B F | 293 | 64 | 17.3616 | 17.3748 | +0.0132 |
| 175B F − 6B F | 260 | 88 | 13.0402 | 13.0501 | +0.0099 |
| 175B V − 6B F | 498 | 43 | 34.5716 | 34.5220 | −0.0496 |
| 175B F − 6B V | 152 | 209 | −4.3215 | −4.3247 | −0.0033 |
| 175B V − 6B V | 305 | 79 | 17.2100 | 17.1472 | −0.0628 |
| 175B V − 175B F | 359 | 76 | 21.5315 | 21.4719 | −0.0595 |

## 如何复核

在本目录运行 `python3 evidence/audit.py`（Python 3.9+，仅标准库）。唯一附件 [audit.py](evidence/audit.py) 是本次编写、可公开的脚本。它下载固定版本的[测试集](https://github.com/openai/grade-school-math/blob/3101c7d5072418e28b9008a6636bde82a006892c/grade_school_math/data/test.jsonl#L750)与[四组逐题存档](https://raw.githubusercontent.com/openai/grade-school-math/3101c7d5072418e28b9008a6636bde82a006892c/grade_school_math/data/example_model_solutions.jsonl)，校验文件摘要、题干和参考末答，先确认 5,276 个末答判定均与存档一致，再按配对统计。也可将两个同名原文件放在同一目录，把目录作为唯一参数传入。未附题目、输出或上游源码。

与原案共用数据和末答规则，取测试解答最后的 `#### ` 和存档最后的 `A: ` 后的文本，去掉首尾空白及逗号。[题意争议](https://github.com/openai/grade-school-math/issues/12)在此通过排除处理，不指定新答案。[维护者说明](https://github.com/openai/grade-school-math/pull/9#issuecomment-1542645132)强调历史可比性，本次不改原数据。

本次回答待解问题中的排除分支。[作者明确注明](https://github.com/openai/grade-school-math/blob/3101c7d5072418e28b9008a6636bde82a006892c/README.md#L56-L68)公开示例使用较早版本的计算器。未获得可逐条对应图 5 某次运行的日志，不能把上述差值直接移到论文图中。论文和本次工具均与 OpenAI 有关。本次调查由 OpenAI Codex（GPT-6）辅助检索、编写脚本、复算和起草，未作独立人工复核。原创文档与代码按 [MITNC-1.0](../../LICENSE) 提供，原创数据按 [CC BY 4.0](../../DATA-LICENSE.md) 提供。第三方材料保留原许可。
