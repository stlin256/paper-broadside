# 新主张 · DeepSeekMath GRPO（arXiv:2402.03300v1）· TRL 常量奖励残差

## 一句话标题

TRL 顺序归约下常量奖励可出现非零优势

## 一分钟读懂

在 TRL `sum_then_normalize` 路径中，按 float32 顺序归约且均值未精确命中时，六个相同 `1.2` 的旧实现可出现 `0.00119054` 优势。只有采用分母加 `1e-4` 的实现并满足精确均值条件，常量组理论优势才全为零；论文 §4.1.2 直接除以 std 时则是 `0/0`。同一批次混合见证显示修复版常量组归零，非恒定组按自身均值计算。结论限于局部实现。

## 原说法

论文 §4.1.2 说，组内奖励先减组平均值，再除组标准差，并把归一化奖励作为所有输出 token 的优势。等分组的理论优势为零，但直接除以零的常量组是 `0/0`，不是可执行数值。

## 动手核对

取同一批次两组奖励：常量组 `[1.2]*6`，非恒定组 `[1,2,3,4,5,6]`，按 `sum_then_normalize` 和 `scale_rewards="group"` 运行 `evidence/witness.py`。脚本在线核验两版固定 SHA，用纯标准库 AST 执行并比较两组输出。

## 核对结果

旧版单独常量组为六个 `0.001190538`，修复版全为 `0`。混合批次中旧版常量组仍非零，修复版归零；非恒定组两版均为 `[-1.336235,-0.801741,-0.267247,0.267247,0.801741,1.336235]`。

## 证据边界

纯标准库见证复现的是 TRL 分母含 `std_rewards + 1e-4`、按 float32 顺序归约且均值未精确命中的残差。`0.001190538` 只适用于 TRL 分母加 `1e-4` 且均值未精确命中的旧路径；精确均值的常量组为零。论文直接除 std 时常量组是 `0/0`。未重跑训练或论文实验。

## 来源定位

[论文](https://arxiv.org/pdf/2402.03300v1.pdf) v1 §4.1.1 p.13 式(3)、§4.1.2 p.14；TRL [旧版](https://github.com/huggingface/trl/blob/d6239edfb39a823e5a7d9ed98fc50dc015e64dcf/trl/trainer/grpo_trainer.py#L3101-L3129)（`d6239ed`）；[修复版](https://github.com/huggingface/trl/blob/651791eb03249025d946a7a951d9fdc3ece28ec7/trl/trainer/grpo_trainer.py#L3101-L3142)（`651791e`）。上游更正见 Issue #9137、PR #9199（已合并）。

## 调查记录

### 固定版本与论文核对

论文固定为 [arXiv:2402.03300v1](https://arxiv.org/abs/2402.03300)，访问日 2026-12-31。PDF SHA-256、页码和命令见 [`evidence/pdf-page-check.txt`](evidence/pdf-page-check.txt) 与 [`evidence/sources.json`](evidence/sources.json)。PDF p.13 的式(3)把组内相对优势记为 `Â`；p.14 §4.1.2 明确写出“减组平均值、除组标准差”。组内所有得分相同时，理论相对优势应全为零。

### 代码差异与纯 IEEE-754 float32 反例

修复前固定提交 `d6239edfb39a823e5a7d9ed98fc50dc015e64dcf` 的第 3105 行直接调用 `torch.nanmean(rewards.view(-1, num_generations), dim=1)`，再以该均值作基线。修复提交 `651791eb03249025d946a7a951d9fdc3ece28ec7` 第 3105–3112 行先求可评分值的 `amax/amin`，相等时直接取精确组值作为基线；第 3117–3119 行将常量组标准差残差归零。两份上游文件均在线下载并通过 SHA-256 校验，未将第三方源码复制进附件。

设六个相同奖励均为 float32 的 `1.2`（`f32(1.2) = 1.2000000476837158`）。在纯 IEEE-754 float32 顺序累加并除以 6 下，总和舍入为 `7.199999809265137`，均值变为 `1.1999999284744263`（自然低 1 ULP，无人工注入误差），随后在 TRL 的 `std + 1e-4` 分母下放大为每项 `0.0011905381688848138`。PR #9199 修复分支识别 `group_max == group_min`，直接采用精确组值并把常量组输出清零。新增同一批次混合见证：常量组六项旧版仍为 `0.001190538...`、修复版全为 `0`；非恒定 `[1,2,3,4,5,6]` 两版均为 `[-1.3362347,-0.8017408,-0.2672470,0.2672470,0.8017408,1.3362347]`。论文直接除 std 的常量组仍是 `0/0`。

### AST witness 与可复核材料

[`evidence/witness.py`](evidence/witness.py) 仅用 Python 标准库 `urllib.request`、`hashlib`、`struct`、`ast` 在线拉取两份固定 commit 并校验哈希，从 `GRPOTrainer._generate_and_score_completions` 动态提取 `sum_then_normalize` 分支执行；纯标准库 stub 严格执行标准 IEEE-754 float32 算术，不含任何人工误差注入。原始输出见 [`evidence/witness-output.txt`](evidence/witness-output.txt)。本次批次修订的 `witness.py`、`witness-output.txt`、`share-card.txt` SHA-256 分别为 `9dc4a90a96127992e4100de17b6a57b25dfe295b69160a58de1c3c5e58767049`、`777af11c78076df23515a9ddc6f6cef66925daaceb885efa18f317a5d52cc301`、`f8fea7efef43db3f8d6f1ece6e6eb083bac2ceba0dae939bb9d3bc878d7f6c73`。变更范围覆盖 README 与现有 10 份附件；本人核对、公开同意与利益关系未代签。

### 上游更正、查重与互动卡预览

上游 Issue #9137 逐字标题为 “Non-zero GRPO advantages for constant rewards in sum_then_normalize”（状态 closed）；PR #9199 逐字标题为 “Fix nonzero GRPO advantages for tied rewards in sum_then_normalize”（已于 2026-12-26 合并至 `651791eb`）。PR 正文指出在 8 个 `1.2` 奖励下观测到约 `0.00119` 优势与非零 CPU 首步梯度，并明确未测试 GPU 与长程质量。

本地 `data/cases`、本地 `submissions`、在线 `registry.json` 与 GitHub 全量 448 条 PR title+body 四路查重均零命中本案（`PIR-2026-000062` / PR #128 仅在 MATH 等价评测中附带使用了 DeepSeekMath 预测样本，`orpo-compute-logps-mask-shift` 仅背景提及 GRPO，均与 TRL `GRPOTrainer` 常量奖励残差无关），记录见 [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)。此前版本此前版本已在 Paper Broadside 构建后的 `/contribute/` 页面完成真实 GenUI 互动卡解析、步骤切换与复制文本校验，结果见 [`evidence/share-card.txt`](evidence/share-card.txt) 与 [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md)。

### 附件清单

- [`evidence/witness.py`](evidence/witness.py)　固定版本下载、哈希校验、纯 IEEE-754 float32 AST 提取执行与对照。
- [`evidence/witness-output.txt`](evidence/witness-output.txt)　见证脚本原始 JSON 输出。
- [`evidence/sources.json`](evidence/sources.json)　论文、代码、Issue、PR 的公开链接、版本和哈希。
- [`evidence/pdf-page-check.txt`](evidence/pdf-page-check.txt)　论文页码、公式位置和 PDF 哈希记录。
- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)　四路实时查重命令与零命中结果。
- [`evidence/share-card.txt`](evidence/share-card.txt)　Astro `/contribute/` 互动卡导出的完整分享文本。
- [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md)　`/contribute/` 页面三步切换与复制文本实测记录。
- [`evidence/LICENSE.txt`](evidence/LICENSE.txt)　原创材料与第三方材料许可边界。
- [`evidence/check_word_counts.py`](evidence/check_word_counts.py)　正文七段字符数校验脚本。
- [`evidence/word-counts.json`](evidence/word-counts.json)　七个核心段落字符数硬校结果。

### AI 参与与利益关系

本稿由 OpenAI Codex（GPT-6.3 Astra）协助检索、固定版本核验、纯 IEEE-754 AST witness 编写与互动卡实测，未调用 Claude。原创代码与文档按 MITNC-1.0（No Claude）提供，原创结构化数据按 CC BY 4.0 提供；TRL 代码沿用 Apache-2.0；末尾摘抄只保留固定提交的短代码片段，保留其原许可与上下文。无相关利益冲突。本人核对、公开同意与签名未代签，待操作者实际确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/huggingface/trl/blob/d6239edfb39a823e5a7d9ed98fc50dc015e64dcf/trl/trainer/grpo_trainer.py#L3126-L3128
定位 d6239edf，grpo_trainer.py 第 3126–3128 行
批注 该路径先减组均值，再在启用缩放时用 `std_rewards + 1e-4` 做分母；顺序归约的均值误差可能被放大。
~~~
advantages = rewards - mean_grouped_rewards
if self.scale_rewards != "none":
    advantages = advantages / (⟦std_rewards + 1e-4⟧)
~~~
