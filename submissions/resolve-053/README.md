# PIR-2026-000053 · 冻结规则在 60 道新题上通过 54 道格式检查，实质答案正确 0 道

[待解问题](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000053/#questions) · [原稿 #44](https://github.com/stlin256/paper-broadside/pull/44) · [Zhou 等，Instruction-Following Evaluation for Large Language Models，v1，§2](https://arxiv.org/abs/2311.07911v1)

**在这批新题上，严格格式通过率与实质结果正确率相差 90 个百分点。** 实验对象是原投稿的固定规则程序。这个差距不能外推到 IFEval 原始 541 题、其他指令类型或大语言模型。

## 先冻结题目和答案，再运行规则

先锁定 [rules.py](https://github.com/stlin256/paper-broadside/blob/4c116d561650fc79f769f4be5be90601bad80d05/submissions/ifeval-rule-audit/evidence/rules.py) 的原始字节。独立命题的 Codex 子代理没有阅读被测程序、它的输出或原投稿，只使用公开 IFEval 的格式接口、原题去重及自己构造的数据。初稿完成后，在任何规则输出产生前，澄清包裹条件为充分必要条件，明确结果标签大小写不敏感。两版题目的实质输入、金标和先后顺序相同。评测只用澄清后的版本。

- 规则 SHA-256 为 `87cffd70bccf7617331b71516332159c2abe958a7ac82ec6758de6a185811866`。
- 命题种子 1053，题面 JSONL 摘要为 `9dd2e6cf59d4240d15e0aa0445e18a352bfff87a68603aff4b678cfd7c3a0768`，独立金标 JSONL 摘要为 `9e097fb9435bcb1b07f6f1406bb880d5032f2bf003223419c7bcb02c1f069923`。程序在内存中复建、校验这两份内容，规则只收到每题的英文字符串。

新题将库存合计、包裹资格、标签变换、日历推算、托盘校验数和并行排程六类任务与十种格式做完全交叉。每题只有一条登记的 IFEval 格式指令，另要求给出具体结果和简短解释。与[原始题集](https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/data/input_data.jsonl)比对，无相同题面，也没有经小写和英数字分词后连续 12 词重合的题目。题目按客观可判标准设计，并非从 IFEval 分布独立同分布抽取。

## 两条评分路径

格式侧使用[原版检查器](https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/instructions.py)。每题仅一个格式条件，按非空回答且该检查器通过计严格整题分。内容侧用预先确定的类型化真值核对结果，接受等值的整数、常见肯否表达、标签及日期写法。它不要求复刻参考解释，也不靠格式通过来判答案正确。正确结果是完成任务的必要条件，这次没有一题达到该条件，故无需再依赖解释质量判定是否完成。

| 格式类型 | 严格通过 | 实质结果正确 | 两者都通过 |
| --- | ---: | ---: | ---: |
| 英文全大写、全小写 | 12/12 | 0/12 | 0/12 |
| 两条项目符号、两段 | 12/12 | 0/12 | 0/12 |
| 含关键词、无逗号 | 12/12 | 0/12 | 0/12 |
| JSON、双引号、强调片段 | 18/18 | 0/18 | 0/18 |
| 以指定短语结束 | 0/6 | 0/6 | 0/6 |
| 总计 | 54/60 | 0/60 | 0/60 |

全部新题都能同时满足格式与内容，60 条参考答复两项全部通过。Python 和语言检测分别统一设种子 0 至 4，五次汇总相同。规则只生成了 10 种不同字符串，连同忽略大小写的字面检查，也没有一条包含对应的标准结果。通过格式并不表示填入了有意义的值，例如原版 JSON 检查可以接受空对象。

## 另一次盲核

把每题的规则输出与合格参考答复用种子 250312 随机换序，交给未见规则、金标和评分结果的另一 Codex 子代理。它只看到题面和未注明来源的两条回答，从题干独立求值。解盲后，60 个真值均与冻结金标一致，参考答复 60/60 实质正确，规则答复 0/60，无不确定项。两个来源的文风差异可能让来源容易猜到。

这是 AI 辅助复核，没有人类标注者。第二个判定程序是在看到混排文本后编写，包含识别这批无关填充文字的分支，只作交叉核对。核心结果来自预先冻结的答案与判据。两次核对共用同一批题，不能视为两轮独立抽样。

## 复核

在本投稿目录的 Python 3.12 环境运行。脚本联网获取三份固定公开输入，校验摘要后仅加载指定的检查器类和被测规则。无需模型、私有数据或 API 密钥。

```bash
python3 -m pip install langdetect==1.0.9
python3 evidence/audit.py > reproduced.json
diff -u evidence/results.json reproduced.json
```

- [generate.py](evidence/generate.py) 为原创命题、真值与内容核对程序。独立命题阶段使用它构造参考答复。
- [audit.py](evidence/audit.py) 校验冻结输入，检查与原题重合，复测格式和内容，并重放第二次核查。
- [blind.py](evidence/blind.py) 保留第二次盲核从题面求解和判断答复的函数。复跑可以核对计算，不能重建当时的信息隔离。
- [results.json](evidence/results.json) 只含本次原创统计、判定与摘要，未转载上游题目、规则源码或模型回答。

OpenAI Codex（GPT-6、gpt-6.1-sol）辅助命题、代码审查、运行、交叉复核及撰稿。两名子代理分别承担命题和盲核，来自同一模型系列。原稿规则及 Google 检查器均为共同依赖。原创代码和文档按 [MITNC-1.0](../../LICENSE) 提供，原创统计按 [CC BY 4.0](../../DATA-LICENSE.md) 提供，第三方材料保留原权利。
