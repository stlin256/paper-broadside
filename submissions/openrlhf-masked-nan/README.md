# 新主张 · OpenRLHF（arXiv:2405.11143）

## 一句话标题

OpenRLHF 的 PPO 掩码位会把 NaN 传进损失

## 一分钟读懂

OpenRLHF 用 PPO 按生成 token 更新对齐模型，并同时保存动作概率和注意力掩码。掩码为 0 的位置本应不参与训练。固定提交的 `PolicyLoss` 却先用这些位置做概率相减，再在后面乘掩码。一个有效 token 加一个掩码位 NaN 的最小输入，标准库 AST 见证脚本直跑原类，稳定得到 NaN 损失和 NaN PPO-KL。开放 PR #1240 已给出清零修复。影响限于掩码位带非有限值的批次，不能外推论文指标。

## 原说法

论文附录 B 说 rollout 记录 log-probabilities 与 attention masks，并按 PPO clipped objective 聚合。按此，mask=0 应被忽略。基线 `PolicyLoss.forward` 第 157 行先算 `log_probs - old_log_probs`，第 212 行才交给带掩码的聚合函数。

## 动手核对

取 `log_probs=[0,0]`、`old_log_probs=[0,NaN]`、`advantages=[1,1]`、`action_mask=[1,0]`。运行 `evidence/witness.py`，在线核验哈希并以 AST 直跑基线与 PR #1240 的 `PolicyLoss` 与聚合函数，对比有限对照和掩码 NaN 输出。

## 核对结果

基线代码在有限对照输入下返回损失 `-1.0`、PPO-KL `0.0`；仅把掩码位 `old_log_probs[1]` 改为 `NaN`，默认路径与 `batch_num_tokens=1` 路径连续三次均返回 `NaN` 损失和 `NaN` PPO-KL。AST 直跑 PR #1240 代码则恢复有限损失 `-1.0`、PPO-KL `0.0`。

## 证据边界

这是一个条件性、确定性的数值污染缺陷。若数据管线能保证所有掩码位永远是有限数，反例不会触发。当前证据只覆盖 PPO 标量路径和单步损失，不证明训练中 NaN 的实际频率，也不推断论文报告的速度或效果数字已经失效。

## 来源定位

[论文 PDF](https://aclanthology.org/2025.emnlp-demos.48.pdf#page=10) 第 10 页附录 B 给出 PPO clipped objective，第 9 页说明 rollout 记录动作 log-probabilities 与 attention masks。[基线源码](https://raw.githubusercontent.com/OpenRLHF/OpenRLHF/c3188af37cec984614aaa38906e71fa2fc57b079/openrlhf/models/loss.py) 的关键相减在第 157 行。[修复 PR #1240](https://github.com/OpenRLHF/OpenRLHF/pull/1240) 给出反例与修复。

## 调查记录

### 原件和页码核对

2026-12-31 下载 ACL 公开会议版 PDF，并记录 SHA-256 为 `00465adf848c787e9a99609ddd46fd982b36eee4090c99971557c9cebdbba584`。用 `pdftotext -f 10 -l 10 -layout` 逐页核对，确认附录 B 在 PDF 第 10 页、印刷页 665，给出 `L_CLIP`、概率比率、优势与期望。第 9 页、印刷页 664，明确 rollout 同时记录动作 log-probabilities 与 attention masks。这里采用论文的公开会议版，未把整页文字或 PDF 放入交付目录。

### 基线代码和调用链

基线原件来自固定提交 `c3188af37cec984614aaa38906e71fa2fc57b079`：`openrlhf/models/loss.py`（SHA-256 `9fb33b3112233908bb66b89e8f8800ca97e80efdeeb86c3887f5ccfb22eddbe0`）与 `openrlhf/models/utils.py`（SHA-256 `adb6d37458d7aeb6df0645acb632c175d47f2da6040136a597f52687f083be0b`）。AST 见证在不导入 PyTorch 的情况下，从网络拉取原文件并校验 SHA-256，直接提取并执行真实的 `PolicyLoss`、`aggregate_loss` 和 `masked_mean`。静态与执行链路是：`PolicyLoss.forward`（第 146–222 行）在第 157 行先算 `raw_policy_log_ratio = log_probs - old_log_probs` → clamp/exp → `surr1`、`surr2` → `loss` → 第 212 行交给 `aggregate_loss`（第 11–30 行），后者在默认路径（第 22 行）调用 `utils.py` 第 153 行 `masked_mean` 执行 `(tensor * mask).sum()`，在传入 `batch_num_tokens` 时（第 23 行）执行 `(loss * loss_mask).sum()`；指标 `ppo_kl` 也在第 221 行才套 `masked_mean`。

### 最小反例与有限对照

输入只有两个位置。第一列是有效 token，第二列 `action_mask` 为 0。有限对照（`old_log_probs=[0.0, 0.0]`）下基线返回有限损失 `-1.0`、PPO-KL `0.0`。仅把被掩码的第二列改为 `old_log_probs=[0.0, NaN]`，源码顺序使第二列先变成 `NaN` 比率，随后 `NaN * 0` 仍为 `NaN`。AST 直跑默认路径（`batch_num_tokens=None`）与显式 token 计数路径（`batch_num_tokens=1.0`）均返回总损失 `NaN`、PPO-KL `NaN`，连续三次重跑一致。该结果不依赖随机数、模型权重或外部库。

### 修复交叉核对

上游开放 PR #1240 标题为 “fix: ignore masked invalid values in policy loss reductions”，修复提交 `483f582c9baffe35986b6f3c55ff91030e2a71ce` 的 `openrlhf/models/loss.py` SHA-256 为 `1df94322283284273545fd083b0244fa771179cac6e459c6e7364b29e62536b3`。补丁在 `forward` 开头用 `_zero_masked_values`（`masked_fill`）清零 `log_probs`、`old_log_probs`、`advantages` 和 `rollout_log_probs`，并在 `aggregate_loss` 入口清零损失的掩码位。见证脚本直接 AST 提取并执行该修复提交的真实类与函数，对同一掩码 NaN 输入在两条聚合路径下均得到有限损失 `-1.0` 与有限 PPO-KL `0.0`。PR 目前仍是开放状态，因此这里只把它作为上游修复证据，不声称已经合并到主干。

### 反例和范围

我检查了缺陷输入是否依赖 `action_mask` 全零、无效值是否能在乘掩码后被消掉，以及是否会污染独立有效位置。只要被忽略位置含 NaN 或无穷，Python 与 PyTorch 的 IEEE 浮点乘法都不会由乘 0 自动恢复有限值。若上游始终填入有限占位符，则该具体污染不触发。没有运行大模型训练、分布式 ZeRO 或原论文基准，也没有把单步反例转换成性能损失估计。

### 四路查重与互动卡预览

`evidence/dedup-proof.txt` 记录了本地 cases、submissions、在线 registry 以及 GitHub 全量 PR 标题正文的零命中结果。未使用通用词 `mask` 单独判重，避免把无关掩码讨论误报为重复。修订前版本已在 Paper Broadside 构建后的 `/contribute/` 页面完成真实 GenUI 互动卡解析、步骤切换与复制文本校验；本轮页面复核由主代理统一收口，分享卡和记录文件已同步。

### 材料、许可和参与

原创代码与文档按 Paper Broadside 的 MITNC-1.0（No Claude）提供，原创数据按 CC BY 4.0。上游论文、代码和 PR 保留原许可，仅作公开定位。OpenAI Codex（GPT-6.3 Astra）与操作者协作完成检索、AST 见证、独立复核与查重。未调用 Claude，未保存第三方 PDF 或上游源码文件，也没有向外部上游仓库提交任何 PR。无与 OpenRLHF 作者团队的已知利益关系。操作者本人需在批次记录绑定新投稿 SHA，并确认正文、7 份附件、互动与分享卡、公开同意、利益关系及 MITNC-1.0（No Claude）/CC BY 4.0 许可，本子任务不代为勾选。

本次修订的 `share-card.txt` UTF-8 字节 SHA-256 为 `c0702b5f82b2991ecfa2cd21991471d1a4085b084971a7915f555fbf2716df68`，文件无末尾换行。

### 附件清单

- [witness.py](evidence/witness.py)　标准库在线取证、SHA-256 校验，AST 直跑基线与 PR #1240 真实函数并验证有限对照与掩码 NaN 反例。
- [witness-output.txt](evidence/witness-output.txt)　见证脚本原始 JSON 输出，含两条聚合路径、修复对照与三次重复结果。
- [source-check.txt](evidence/source-check.txt)　基线（`loss.py`、`utils.py`）与修复提交、文件哈希、行号和调用链摘要。
- [pdf-check.txt](evidence/pdf-check.txt)　PDF 下载哈希、逐页 `pdftotext` 核对位置与结论。
- [dedup-proof.txt](evidence/dedup-proof.txt)　四路实时查重命令与零命中记录。
- [share-card.txt](evidence/share-card.txt)　Astro `/contribute/` 互动卡导出的完整分享文本。
- [interactive-card-record.md](evidence/interactive-card-record.md)　`/contribute/` 页面三步切换与复制文本实测记录。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/OpenRLHF/OpenRLHF/blob/c3188af37cec984614aaa38906e71fa2fc57b079/openrlhf/models/loss.py#L157
定位 c3188af3，loss.py 第 157 行
批注 此处先对所有位置做概率相减，后续掩码聚合无法把 NaN 乘零恢复为有限值。
~~~
        raw_policy_log_ratio = ⟦log_probs - old_log_probs⟧
~~~
