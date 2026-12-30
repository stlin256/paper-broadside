# 新主张 · https://arxiv.org/abs/2403.07691v2

## 一句话标题

ORPO 官方实现 compute_logps 右填充掩码错位，多算一个 PAD/EOS

## 一分钟读懂

ORPO 是一种大模型偏好对齐方法，会比较“好回答”和“坏回答”的平均每词对数概率（可理解为给每个词打分再求平均），再算胜率比。在官方仓库中，短样本会在右侧补齐填充符，且填充符编号与结束符 EOS 相同。计算平均分时，代码将注意力掩码切错一位，把回答末尾后的第一个填充符也算进分子和分母——就像给两词作文多算一行空白分。在短回答或对双 EOS 打分差异大的样本上，这会压缩分差，甚至翻转好坏排序。

## 原说法

ORPO 论文（arXiv:2403.07691v2）第 4.1 节式 (1) 定义：给定提示词 x，长度为 m 的回答 y 的平均对数似然仅在回答词元 y_1 至 y_m 上求和并除以 m；第 4.2 节式 (4)–(5) 用该值构造优势比损失 L_OR。

## 动手核对

设提示词长 2、回答长 2、总长右补齐到 5：提示掩码 [1,1,0,0,0]，回答掩码 [1,1,1,1,0]，移位目标序列 chosen_ids[1:]=[11,20,2,2]（末位 2 是填充符）。请分别计算错误掩码 chosen_attn[:-1]-prompt_attn[1:] 与对齐掩码 chosen_attn[1:]-prompt_attn[1:]，数出 1 的个数及选中的目标词元。

## 核对结果

复算与 PyTorch 实测一致：无填充对照均得 [0,1,1]（-0.300000）。补 1 个填充符后，官方代码得 [0,1,1,1]，多选 PAD=2（分母 3 非 2）；反例 log_odds 由 +0.457546 翻为 -2.540754（L_OR 0.490318→2.616610），末位同为 -0.5 时分差近减半。未重训。

## 证据边界

HF TRL 的独立 ORPOTrainer 不受本处掩码影响；EMNLP 2024 正式版 PDF 未通读；已发布权重具体训练提交未核实。长回答仅稀释为 1/(R+1)，若好坏回答末尾概率接近会部分抵消。未经全量重训，不能断定排行榜分数或排名变化。

## 来源定位

https://arxiv.org/abs/2403.07691v2 v2（2024-03-14），Sec. 4.1 Eq. (1) 与 Sec. 4.2 Eq. (4)–(5) https://github.com/xfactlab/orpo/blob/208d2d648068e700cbb1ae0e8320b1dc99b014ec/src/orpo_trainer.py commit 208d2d64，src/orpo_trainer.py:32-36、main.py:30,34-35,108-122、scripts/run_mistral_orpo_beta.sh:16

## 调查记录

### 论文与代码版本

- 论文：ORPO: Monolithic Preference Optimization without Reference Model，`arXiv:2403.07691v2`（2024-03-14；v1 为 2024-03-12），访问日期 2026-12-30。核对 LaTeX 源码 `acl2023.tex:132`（Eq. 1）、`acl2023.tex:146-154`（Eq. 4–5）。EMNLP 2024 正式版（`2024.emnlp-main.626`）确认 HTTP 200，但下载停滞未通读全文。
- 官方代码：`https://github.com/xfactlab/orpo`，固定提交 `208d2d648068e700cbb1ae0e8320b1dc99b014ec`（2024-05-31，`main` 分支 HEAD，含 PR #29 `add-log1p`）。
- 查重：对照 `paper-broadside` 主分支 90 个案例及近期未合并 PR（#137–#166），无 ORPO 相关重复记录。

### 公式推导与实际调用链

因果语言模型中，`logits[:, :-1, :]` 的第 `j` 位预测 `chosen_inputs[:, j+1]`，即移位后的目标序列 `chosen_inputs[:, 1:]`（长度 `T - 1`）。

设提示词长度为 `P`、回答长度为 `R`（含 `EOS` 及模板末尾换行符）、补齐长度为 `T = response_max_length`。右填充条件下：

- `prompt_attention_mask = [1]*P + [0]*(T - P)`
- `chosen_attention_mask = [1]*(P + R) + [0]*(T - P - R)`
- `chosen_inputs[:, 1:]` 中索引 `j = 0..P-2` 为提示词，`j = P-1..P+R-2` 为 `R` 个回答词元，`j = P+R-1..T-2` 为填充符。

因此，与 `chosen_inputs[:, 1:]` 对齐的回答掩码应为 `chosen_attention_mask[:, 1:] - prompt_attention_mask[:, 1:]`（恰有 `R` 个 `1`）。

但在官方实现中：

- `main.py:30`：默认聊天模板在助手轮次末尾追加 `eos_token` 与 `\n`。
- `main.py:34-35`：`self.tokenizer.pad_token_id = self.tokenizer.eos_token_id` 且 `self.tokenizer.padding_side = 'right'`。
- `main.py:108-122`：分别对 `prompt`、`chosen`、`rejected` 使用 `padding='max_length', truncation=True, max_length=self.args.response_max_length` 编码。
- 生效脚本：`scripts/run_orpo.sh:14`、`scripts/run_mistral_orpo_beta.sh:16`、`scripts/run_mistral_orpo_capybara.sh:18` 均设 `--response_max_length 2048`（`src/args.py:24` 默认 `1024`）。
- `src/orpo_trainer.py:32-36`（`compute_logps`）：

```python
mask = chosen_attention_mask[:, :-1] - prompt_attention_mask[:, 1:]
per_token_logps = torch.gather(logits[:, :-1, :].log_softmax(-1), dim=2,
                               index=(mask * chosen_inputs[:, 1:]).unsqueeze(2)).squeeze(2)
return torch.mul(per_token_logps, mask.to(dtype=torch.bfloat16)).sum(dim=1).to(dtype=torch.float64) / mask.sum(dim=1).to(dtype=torch.float64)
```

只要存在右填充（`P + R < T`），`chosen_attention_mask[:, :-1]` 在 `j = P + R - 1` 处仍为 `1`，而 `prompt_attention_mask[:, 1:]` 该位为 `0`，因此 `mask` 多出一个 `1`，将首个填充符 `chosen_inputs[P + R] = PAD`（此处等于 `eos_token_id`）计入分子，并将分母从 `R` 增至 `R + 1`。

### 正常对照与最小反例

复算脚本见 [`evidence/repro_orpo_mask_shift.py`](evidence/repro_orpo_mask_shift.py)（纯标准库，离线可运行；另支持 `--torch-repo` 对源码 `compute_logps` 做 AST 提取实测）。

1. **正常对照（无填充，`P=2, R=2, T=4`，目标 `[11, 20, 2]`）**：
   - 论文对齐掩码：`[0, 1, 1]`，选中 `[20, 2]`，分母 `2`，`avg_logp = -0.300000`。
   - 官方代码掩码：`[0, 1, 1]`，选中 `[20, 2]`，分母 `2`，`avg_logp = -0.300000`（差值 `0.000000e+00`）。
2. **最小反例（仅补 1 个右填充符，`P=2, R=2, T=5, PAD=EOS=2`）**：
   - 假设好回答词元对数概率 `[-0.2, -0.2]`、末位 `PAD` 为 `-4.0`；坏回答词元 `[-0.3, -0.3]`、末位 `PAD` 为 `-0.1`。
   - 论文式 (1)/(5)：好回答掩码 `[0, 1, 1, 0]`、目标 `[20, 2]`、分母 `2`、`avg_logp = -0.200000`；坏回答 `-0.300000`；`log_odds = +0.457546`，`L_OR = 0.490318`（排序 `w > l`）。
   - 官方代码：好回答掩码 `[0, 1, 1, 1]`、目标 `[20, 2, 2]`、分母 `3`、`avg_logp = -1.466667`；坏回答 `-0.233333`；`log_odds = -2.540754`，`L_OR = 2.616610`（排序翻转为 `w < l`）。
3. **对称末位对照（双方末位 `PAD` 对数概率同为 `-0.5`）**：
   - 论文：`log_pw = -0.200000, log_pl = -0.300000, log_odds = +0.457546, L_OR = 0.490318`。
   - 官方代码：`log_pw = -0.300000, log_pl = -0.366667, log_odds = +0.235852, L_OR = 0.582158`（`L_OR` 增加 `+18.7%`，分差几乎减半）。
4. **不同 ID 对照（`PAD=99 != EOS=2`，`PAD` 对数概率 `-10.0`）**：
   - 官方代码仍将 `99` 选入目标（掩码 `[0, 1, 1, 1]`，分母 `3`，`avg_logp = -3.466667`），证实错位本身不依赖 `PAD == EOS`。
5. **PyTorch AST 实测（`torch 2.5.1`，直接提取 `src/orpo_trainer.py:32-36`）**：
   - 无填充对照（fp32）：`-0.300000`（一致）。
   - 最小反例（fp32 logits）：`pos = -1.466667, neg = -0.233333, log_odds = -2.540754, L_OR = 2.616610`。
   - 最小反例（bf16 logits，对应 `main.py:42`）：`pos = -1.468750, neg = -0.233073, log_odds = -2.544714, L_OR = 2.620281`。
   - 注：数值差异无法由全局常数超参吸收，因为稀释比 `1/(R+1)` 随回答长度变化，且经过非线性 `log(1 - exp(log_p))`。

### 反向核查与替代解释

- **是否等价写法或刻意为之？** 否。`main.py:30` 的默认模板已在回答末尾包含 `eos_token` 与 `\n`；`chosen_inputs[P + R]` 是 `attention_mask == 0` 的填充符，且独立于 `PAD == EOS` 依然被选中。
- **是否已有其他修复版本？** `README.md:4-6`（2024-03-25 更新）同时推荐了 Hugging Face TRL 的 `ORPOTrainer` 集成（见 `trl/test_orpo_trainer_demo.py`）。TRL 为独立实现，不受 `xfactlab/orpo/src/orpo_trainer.py:33` 影响；未核查 TRL 代码，也未确认公开权重 `kaist-ai/mistral-orpo-alpha`/`beta` 实际由哪一提交训练而成（仓库脚本 `scripts/run_mistral_orpo_beta.sh` 直接调用 `main.py`）。
- **已排除的其他候选（本案不合并）**：同轮审计中，DPO（`f8b8c0f4`）、SimPO（`1b3e8f35`）、KTO（`HALOs` `48319886`）主损失代码均与各自论文一致；GRPO（`2402.03300v3`）无官方训练仓，其 `k3` KL 估计值无偏而停梯度方向为前向 KL，属文献已知性质。

### 结论边界与未做项

- 本案仅主张 `xfactlab/orpo` `compute_logps` 在右填充序列上多计入一个 `PAD` 词元（分母 `R + 1` 而非 `R`），与论文式 (1) 不一致。
- **未合并的相邻观察**（单独备注，不作为本案主张）：(a) `src/orpo_trainer.py:55-56` 将 `pos_labels == self.pad` 置为 `-100`，因 `pad_token_id == eos_token_id`，会同时在 `L_SFT` 中屏蔽真实 `EOS`；(b) 论文 `arXiv:2403.07691v2` Sec. 4.3 Eq. (6)–(7) 及 `appendix/apdx.tex:16-39` 遗漏 `∇L_OR` 前置负号（`repro_orpo_mask_shift.py` 第 3 节中心差分核对：`h=1e-4/1e-6/1e-8` 下 `fd_w=-0.69654377`、`fd_l=+0.43357017`，而论文公式符号相反），但代码 `src/orpo_trainer.py:86` 的 `pos_loss - self.alpha * ratio` 符号正确。
- **未做项**：未在真实数据集（如 UltraFeedback）上统计短回答占比，未重训大模型，因此对 AlpacaEval 2.0、MT-Bench、IFEval 等榜单分数和排名的影响未知；未通读 EMNLP 2024 正式版 PDF。

### 附件清单

| 文件 | 来源 | 用途 | 许可 |
|---|---|---|---|
| [`evidence/repro_orpo_mask_shift.py`](evidence/repro_orpo_mask_shift.py) | 投稿人自写（零依赖 Python 3.9+） | 复算正常对照、最小反例、对称 PAD、不同 ID 对照及可选 PyTorch AST 实测（含相邻梯度符号差分核对） | MITNC-1.0（No Claude） |

### AI 参与与利益关系声明

- 本调查由 Google Antigravity（Gemini 模型）协助完成公式推导、仓库追踪、脚本编写与文案起草，并经另一 AI 会话交叉自查（不计作人工独立复核）；**未使用 Claude**。
- 原创代码和文档按 MITNC-1.0（No Claude）提供，原创数值对照记录按 CC BY 4.0 提供；所引用论文与仓库代码保留原许可。
- 独立投稿人，与 ORPO 作者及所属机构无利益冲突。
