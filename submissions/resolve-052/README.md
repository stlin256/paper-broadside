# PIR-2026-000052 补证：要求复述后有非空正文，GPT-4 原存档改判 1 题，另一套 20 模型缓存改判 6 条

论文：[Zhou 等，Instruction-Following Evaluation for Large Language Models，arXiv:2311.07911v1](https://arxiv.org/abs/2311.07911v1)，表 1、§2.2。对应[案件 PIR-2026-000052](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000052/)、[原证据固定版本](https://github.com/stlin256/paper-broadside/blob/4c116d561650fc79f769f4be5be90601bad80d05/submissions/ifeval-copy-only/README.md)。

**回答：给复述检查再加一条“复述部分之后至少有一个非空白字符”，公开原版 GPT-4 的严格整题判定恰有 1 题由通过变失败，题号 2359。另在一个新增公开来源的 20 个模型缓存中，480 条复述样本有 6 条整题判定改变，涉及 4 个目录标签、3 个题号。** 这只是最低正文要求，不能验证内容完成或质量。

## 检查的定义与原存档

固定 [Google Research b7f222394aeb06af2f8f8511b910bf8a413f9339](https://github.com/google-research/google-research/tree/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval)。[原检查器](https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/instructions.py#L1213-L1247)将回复及待复述内容去除首尾空白并转为小写，再检查前缀。新条件保持这些规范化规则，只追加检查规范化回复在此前缀之后的后缀是否含非空白字符。

读取全部 541 道原题及对应 GPT-4 回答，用完整题面连接；检查全部 41 道带复述标签的题，而不限于原案基于题面拼写筛出的 40 道。唯一“原复述通过、加正文后失败”的回答为 2359，且该题只登记了复述一条指令。因此原严格整题必为通过，新严格整题必为失败；其他题无改动，整批通过数准确减少 1，独立于另两题的随机字母抽取。若采用 Python 与语言检测种子均为 0 的原版整批运行，严格通过数相应为 417→416。未把这一结果改写为论文勘误。

这一原存档结论已被[后续 PIR-2026-000053 原稿的 `answer` 对照](https://github.com/stlin256/paper-broadside/blob/4c116d561650fc79f769f4be5be90601bad80d05/submissions/ifeval-rule-audit/README.md#改动检查条件能否消除高分)记录。本次不主张首次发现，补充独立编写的最小复算与另一套模型存档，供回填 052 的未决问题。

## 新增来源：20 份公开模型缓存

读取 [SMCS 发布的 aisfuture/smcs_data，固定提交 7183ed825b7b5d8307eefa39c3613ecf7b155c0f](https://huggingface.co/datasets/aisfuture/smcs_data/tree/7183ed825b7b5d8307eefa39c3613ecf7b155c0f/cache_8k/IFEval/result/single_agent_8k) 中全部 20 份 `eval_results_strict.jsonl`。每份恰为 300 条不同题面，全部精确匹配历史原题，其中每份有 24 道复述题；不是完整 541 题评测。先验证每条缓存的原复述子判定与本次重算相等，再只修改该子判定、保留同题其他子判定，重新取全体指令的 AND。

| 模型目录标签 | 复述题严格整题通过 /24 | 改判题号 | 保留其余判定时整份缓存通过 /300 |
|---|---:|---|---:|
| Qwen2.5-72b-Instruct | 16→15 | 2355 | 259→258 |
| Qwen2.5-Coder-32b-Instruct | 14→11 | 1561、1906、2355 | 241→238 |
| gemma_3_27b_it | 13→12 | 1561 | 243→242 |
| gpt-4.1 | 18→17 | 1561 | 258→257 |
| 其余 16 份缓存 | 均不变 | 无 | 均不变 |

合计为 6/480 条复述样本改判，或全部读取的 6/6000 条样本改判；这是题目与模型的组合，不是 6 个不同题，也不代表独立复现 6 次。模型标签只沿用发布目录，未核验服务端模型身份或生成参数。

题 1561 还检查双尖括号标题，要求复述的题面本身含标题示例；因此复制题面也可以同时满足两条已登记条件。新检查阻止这条纯复制，但只要在复制后附无关字符仍可能通过。1906、2355 只登记复述条件。三题的题面均把复述描述为作答之前的步骤；本次只是字面后缀检查，未开展独立人工语义标注。

## 复现和附件

- [evidence/audit.py](evidence/audit.py)：原创 Python 标准库脚本，固定两个 Google 文件及 20 份 SMCS 文件 SHA-256，不执行下载源码。
- [evidence/results.json](evidence/results.json)：本次实际运行输出，只含题号、布尔判定、摘要与原创统计，不含完整题面、模型回答或第三方源码。

```sh
python3 evidence/audit.py > results.json
```

脚本在线读取上述固定来源，所有连接和哈希均严格校验，缺失文件直接报错。`--local` 供本次研究包离线复验。该脚本不重跑完整评分器；它精确重算唯一改变的复述条件，对 SMCS 依照存档其他子判定聚合，对原 GPT-4 唯一候选验证只有这一条指令。因此原判定之外的潜在错误没有被本次修正。

OpenAI Codex（gpt-6.1-sol）完成查找来源、核对原案和后续关联材料、编写并运行脚本与撰稿。没有重新调用模型，没有人工科学复核；共享 IFEval 原题与规则，新增 SMCS 回答来源，属于存档敏感性分析。操作者利益关系、人工核对与公开确认由操作者填写，本稿不代称完成。原创代码与文档按 MITNC-1.0，原创统计按 CC BY 4.0；第三方材料仅链接原出处，保留原许可。
