# PIR-2026-000050 补证：两套公开回答存档的 50 条覆盖样本均不因互斥检查改分

论文：[Zhou 等，Instruction-Following Evaluation for Large Language Models，arXiv:2311.07911v1](https://arxiv.org/abs/2311.07911v1)，§2.2、表 1 和表 3。对应[案件 PIR-2026-000050](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000050/)、[原投稿固定版本](https://github.com/stlin256/paper-broadside/blob/4c116d561650fc79f769f4be5be90601bad80d05/submissions/ifeval-exclusive/README.md)。

**固定两套新增公开回答存档，按原版规则与附加互斥规则配对重算，50 条覆盖样本的严格整题判定变化为 0/50。** SMCS 的 20 个模型存档各覆盖 3749；EEE 的 15 个模型存档各覆盖 3749、3754。这不否定原案的合成反例，不能推断全部模型一般没有该问题；不同来源可能使用同名模型，故只按 35 份存档计，不称 35 个独立模型。

## 新增数据与实际核算

使用 SMCS 作者公布的 [aisfuture/smcs_data，固定提交 7183ed825b7b5d8307eefa39c3613ecf7b155c0f](https://huggingface.co/datasets/aisfuture/smcs_data/tree/7183ed825b7b5d8307eefa39c3613ecf7b155c0f/cache_8k/IFEval/result/single_agent_8k)。[项目说明](https://github.com/magent4aci/SMCS#use-released-smcs-data)将该目录标为公开单模型参考缓存。本次读取其中全部 20 份 `eval_results_strict.jsonl`，每份 300 条；模型名仅沿用目录标签，不另行验证服务端模型身份。

脚本以**完整题面完全相等**连接 [IFEval 历史原题](https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/data/input_data.jsonl)，验证每份 300 个题面唯一且全部成功匹配，20 份覆盖相同题集。先从原题中选出同时具有 `constrained_response` 指令及 `exactly one` 字样的题目，确认恰为 3749、3754。两题都只有这一条指令，因此不需要运行语言检测或其他评分器，单条判定也就是严格整题判定。

| 量 | 复算结果 |
|---|---:|
| 读取的模型存档 | 20 |
| 题面匹配的模型与题目组合 | 6,000 |
| 覆盖 3749 / 未覆盖 3754 的存档 | 20 / 20 |
| 3749 原严格通过 | 20/20 |
| 3749 命中的不同选项均恰为一项 | 20/20 |
| 3749 加互斥检查后严格通过 | 20/20 |
| 改变的整题判定 | 0/20 |

20 个目录标签为 EXAONE-Deep-32B、GLM-Z1-32B-0414、HuatuoGPT-o1-72B、Llama-3_3-Nemotron-Super-49B-v1、Meta-Llama-3.3-70B-Instruct、QwQ-32B、Qwen2.5-32b-Instruct、Qwen2.5-72b-Instruct、Qwen2.5-Coder-32b-Instruct、Qwen3-32B、R1-distill-llama32b、R1-distill-llama70b、TeleChat2-35B-32K、claude-3.5、claude-3.7、gemma_3_27b_it、gpt-4.1、gpt-4o、internlm2_5-20b-chat、o3-mini。

互斥条件仅用于这两道明确题，不推广到其他 8 道同类题。沿用[原检查器](https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/instructions.py#L329-L363)对完整短语的大小写敏感子串命中方式，仅将“至少命中一种”改为“命中的不同短语数恰为一”。不额外要求全文只能有选项，避免把互斥性与禁止解释混在一起。每条本地计算的原判定均与 SMCS 存档布尔值相同。保留其余 299 题已存判定时，每个存档的 300 题通过数也均不变；没有重跑这 299 题的评分器。

## 补齐 3754：另一套完整公开预测

另读取 [evaleval/EEE_datastore，固定提交 d3b4e059df49c0e567c97ae649ae8e92c0624db2](https://huggingface.co/datasets/evaleval/EEE_datastore/tree/d3b4e059df49c0e567c97ae649ae8e92c0624db2/data/IFEval) 内全部 15 份 `_samples.jsonl`。其中 13 份含 541 题，deepseek-r1 和 o4-mini-2025-04-16 各含 540 题；每条题面均精确匹配原题，各存档都含两个目标题，目标覆盖合计 30 条。每条 `output.raw` 恰有一条文本，题号还与 `sample_id` 一致。

这 15 份的目录标签为 claude-3-7-sonnet-20250219、deepseek-chat、deepseek-r1、gemini-2.0-flash-001、gemini-2.0-flash-thinking-exp-01-21、grok-2-1212、llama-3.2-90b-vision-instruct、llama-3.3-70b-instruct、mistral-large-latest、mistral-small-latest、gpt-4o-2024-08-06、gpt-4o-mini-2024-07-18、o1-mini-2024-09-12、o3-mini-2025-01-31、o4-mini-2025-04-16。两题各 15/15 条只命中一个选项，原版与互斥规则均通过，变化各 0/15。

**重要口径：EEE 的标准化 `evaluation.is_correct` 在这 30 条均为 false，与本次原版规则重算为 true 不一致；本稿仅取其公开 `input.raw`、`output.raw` 文本，绝不把该字段当 IFEval 原版严格成绩。** 尚未查明其导出/计分口径，因此不报告 EEE 汇总成绩，也不将该不一致指认为 IFEval 原论文问题。SMCS 的 20 条原存判定则与本次重算逐条一致。以上 50 条只针对原案要求的互斥性，不核查回答实质或禁止附言。

## 复现与附件

原创标准库脚本 [evidence/audit.py](evidence/audit.py)固定原题、原检查器参数、20 份 SMCS 缓存和 15 份 EEE 样本的 SHA-256，仅从检查器语法树读取候选短语常量，不执行下载代码。在线运行：

```sh
python3 evidence/audit.py > results.json
```

实际输出附为 [evidence/results.json](evidence/results.json)，仅含原创统计、版本和摘要，可按 CC BY 4.0 公开。输出含逐模型分母、旧新整题通过数、覆盖与缺失题号、选项命中数、回答 SHA-256，并保留 EEE 原 `is_correct` 字段供核对口径差异。输出不包含题面或回答全文。网络临时不可用会直接报错，不跳过缺失模型。`--local` 仅用于本次研究包的离线复验，不是重现所必需。

## 边界、许可与 AI 参与

这些是后续项目公开的 300 题缓存及 540/541 题样本，不是原论文各模型的运行日志；模型标签、生成参数与独立性没有外部复验。50 条回答仅涉及两道题，不能当作 50 道独立题。零变化不表示评分器一般正确，也不能估计未见回答中的误判概率、修正原论文表 3 或解释模型排名。SMCS 缺少 3754 的覆盖已明确单列，EEE 的目标覆盖补齐这一缺口。原 Google Research 目录本身仍只列出 GPT-4 存档；另一个候选 HF leaderboard 明细因 `GatedRepo` 返回 401，未访问或绕过。

OpenAI Codex（gpt-6.1-sol）完成来源查找、原案和代码核对、原创脚本、实际复算与撰稿；未重新调用模型，未做人工科学复核。与原案共用 Google 原题和规则，新增 SMCS 与 EEE 发布的回答来源，不能称为独立模型实验。操作者人工核对及利益关系由操作者在投稿时确认，本稿不代填。原创文档、代码按目标库 MITNC-1.0，原创汇总按 CC BY 4.0 提供；第三方题库、回答、源码只链接原处，不随稿搬运，其原许可保持不变。
