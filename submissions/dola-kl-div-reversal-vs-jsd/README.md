# 新主张 · https://arxiv.org/abs/2309.03883v2

## 一句话标题

DoLa 选层把 PyTorch KL 参数写反，把有界的 JSD 算成了无上界的反向散度

## 一分钟读懂

DoLa 生成每个词时，会从中间层里挑出与最后一层预测分布差别最大的一层来对比。论文要求用延森-香农散度，好比一把对称且永远落在 0 到 0.693 之间的差距尺子，不会因某个冷门词概率极小就失控。但官方代码调用 PyTorch 的 KL 函数时把参数写反了，算出的尺子没有上界。候选层只要把某个最后一层看重的词压到极小，就可能被误判成差异最大，甚至突破 0.693 的理论上限。这处写法还被原样带进了 Hugging Face transformers 4.51.3。

## 原说法

论文 v2 第 2.2 节与附录 A 定义动态选层指标为最终层分布 qN 与候选早退层分布 qj 之间的延森-香农散度，取最大值对应的层作为早退层。标准定义是对均值分布 M=(P+Q)/2 计算 ½KL(P‖M)+½KL(Q‖M)，数值恒落在 0 到 ln(2)≈0.6931 之间。

## 动手核对

PyTorch 的 F.kl_div(input, target) 算 target×(log target−input)，即 KL(target‖input)。代码传入 (log P, M) 与 (log Q, M)。设 3 词，P=[0.7,0.2,0.1]；A=[0.75,0.25−1e-8,1e-8] 压低第 3 词，B=[0.1,0.45,0.45] 整体大改。猜哪层差异更大？

## 核对结果

离线复算与 PyTorch 2.5.1 实测一致：正常对照双方都选 B。最小反例中标准 JSD 选 B（0.211447 高于 0.036480），代码反选 A（均值 0.123375 高于 0.087576）。将 A 第 3 词压到 1e-14 时乘回词表数得 0.715512，突破 ln(2)=0.693147。未重跑 LLM 基准。

## 证据边界

代码所算的 ½(KL(M‖P)+KL(M‖Q)) 仍是合法的对称非负散度（仅当两分布相等时为 0），且论文报告的提升正是由这套代码产出的。未重跑任何大模型基准，对主表分数与排名的影响未知。代码中按均值归约只除以常数词表大小，不改变选层结果。匿名接口遇 403 限流未能拉全 Issue，网页检索未见勘误。属实现偏差，不指向不端行为。

## 来源定位

https://arxiv.org/abs/2309.03883v2 论文 v2 第 2.2 节（2_method.tex 第 20、25、65-72 行）与附录 A（8_apendix.tex 第 9 行）；https://github.com/voidism/DoLa/tree/805230e57e63ca561cb759994681b122ff6f81f0 dola.py 第 181-198 行、utils.py 第 2678-2695 及 3571-3588 行；Hugging Face transformers 4.51.3 transformers/generation/utils.py 第 5235-5238 行。

## 调查记录

### 论文与代码版本

- 论文：Chuang 等，《DoLa: Decoding by Contrasting Layers Improves Factuality in Large Language Models》，[arXiv:2309.03883v2](https://arxiv.org/abs/2309.03883v2)（ICLR 2024，2024-03-11 提交，无 v3），访问日期 2026-12-30。
- 论文原文位置：`tex_files/2_method.tex` 第 20、25、65-72 行及 `tex_files/8_apendix.tex` 第 9 行。全文检索 `reversed`、`reverse kl`、`arithmetic-geometric`、`taneja`、`KL(M` 均零命中。
- 官方仓库：[`voidism/DoLa`](https://github.com/voidism/DoLa) 提交 `805230e57e63ca561cb759994681b122ff6f81f0`（`Update bibtex in README.md`）。三处动态选层代码完全一致：
  - `dola.py:181-198`（`lm_score`，`mode="dola"`，被 `factor_eval.py:215-216` 与 `tfqa_mc_eval.py:302,307,317` 调用）
  - `transformers-4.28.1/src/transformers/generation/utils.py:2678-2695`（`dola_greedy_decode`）
  - `transformers-4.28.1/src/transformers/generation/utils.py:3571-3588`（`dola_sample`）
- 模型加载精度：`dola.py:30` 默认在 CUDA 上使用 `torch.float16`。

### 公式推导与 PyTorch API 对照

论文第 2.2 节写明：

$$M_{\text{layer}} = \arg\max_{j \in \mathcal{J}} \mathrm{JSD}\bigl(q_N(\cdot \mid x_{<t}) \parallel q_j(\cdot \mid x_{<t})\bigr)$$

标准延森-香农散度定义为（$M = \frac{1}{2}(P + Q)$，词汇表大小 $V = |\mathcal{X}|$）：

$$\mathrm{JSD}(P \parallel Q) = \frac{1}{2} D_{\mathrm{KL}}(P \parallel M) + \frac{1}{2} D_{\mathrm{KL}}(Q \parallel M) \in [0, \ln 2]$$

三处官方实现（以及下游库中的同名函数）均执行：

```python
M = 0.5 * (softmax_mature_layer[None, :, :] + softmax_premature_layers)
log_softmax_mature_layer = F.log_softmax(..., dim=-1)
log_softmax_premature_layers = F.log_softmax(..., dim=-1)
kl1 = F.kl_div(log_softmax_mature_layer[None, :, :], M, reduction='none').mean(-1)
kl2 = F.kl_div(log_softmax_premature_layers, M, reduction='none').mean(-1)
js_divs = 0.5 * (kl1 + kl2)
```

按照 PyTorch 文档与实测，`F.kl_div(input, target, reduction='none')`（`log_target=False`）逐元素计算 `target * (log(target) - input)`。因此上述代码实际算出：

$$D_{\text{code}}(P, Q) = \frac{1}{2V}\Bigl(D_{\mathrm{KL}}(M \parallel P) + D_{\mathrm{KL}}(M \parallel Q)\Bigr) = \frac{1}{V}\sum_{w \in \mathcal{X}} M(w)\log\frac{M(w)}{\sqrt{P(w)Q(w)}}$$

差异拆解：
1. **参数方向反转（改变排序并失去上界）**：将 `KL(P‖M)`、`KL(Q‖M)` 错算成 `KL(M‖P)`、`KL(M‖Q)`。当成熟层在某词上有正概率 $P(w) > 0$ 而候选早退层给出极小概率 $Q(w) \to 0$ 时，$M(w) \approx \frac{1}{2}P(w)$，该词贡献 $-\frac{1}{2}P(w)\log Q(w) \to +\infty$，不再受 $\ln 2$ 约束。
2. **`.mean(-1)` vs `.sum(-1)`（不改变排序）**：`mean(-1)` 仅整体除以常数 $V = |\mathcal{X}|$，放大/缩小所有候选层同样倍数，不改变 `argmax` 结果。

### 正常对照、最小反例、上界突破与 fp16 实测

以下数字均由 [`evidence/verify_dola_jsd.py`](evidence/verify_dola_jsd.py)（零依赖 Python 3.9+）离线复算，并在本地 PyTorch 2.5.1 中交叉实测一致（`F.kl_div(log_p, M)` 与 `M * (log M - log P)` 最大绝对误差 `5.551e-17`）：

| 用例（$V=3$，$P=[0.7, 0.2, 0.1]$） | 标准 JSD（sum，A / B） | DoLa 代码（mean，A / B） | DoLa 代码（sum=V×mean，A / B） | 标准 / 代码选层 |
|---|---|---|---|---|
| 正常对照：`Q_A=[0.65,0.25,0.1]`, `Q_B=[0.1,0.45,0.45]` | `0.001855` / `0.211447` | `0.000620` / `0.087576` | `0.001861` / `0.262729` | B / B（一致） |
| 最小反例：`Q_A=[0.75,0.25-1e-8,1e-8]`, `Q_B=[0.1,0.45,0.45]` | `0.036480` / `0.211447` | `0.123375` / `0.087576` | `0.370124` / `0.262729` | **B / A（反转）** |
| 上界突破：`Q_A=[0.75,0.25-1e-14,1e-14]`, `Q_B=[0.1,0.45,0.45]` | `0.036480` / `0.211447` | `0.238504` / `0.087576` | **`0.715512`** / `0.262729` | **B / A（超 $\ln 2$）** |

- `fp16` 现实量级实测（对应 `dola.py:30` 的 `torch.float16` 加载）：成熟层 logits `[0.0, -1.2528, -1.9459]`，候选层 A logits `[0.0, -1.0986, -15.0]`（第 3 词概率 `2.384e-7`），候选层 B logits `[-1.5041, 0.0, 0.0]`。DoLa `fp16` 代码选 **A**（均值 `0.097107` > `0.087585`），而标准 JSD 选 **B**（纯 `fp16`：`0.211426` > `0.036621`；`fp32`：`0.211511` > `0.036470`）。

### 下游传播

核查 Python 包 **Hugging Face `transformers 4.51.3`** 的 `transformers/generation/utils.py:5203,5235-5238`（`_dola_select_contrast`，由同文件第 2856 行调用），发现完全相同的参数反转代码及注释 `# 5. Calculate the KL divergences and then the JS divergences`：

```python
kl1 = F.kl_div(log_softmax_mature_layer[None, :, :], avg_dist, reduction="none").mean(-1)
kl2 = F.kl_div(log_softmax_premature_layers, avg_dist, reduction="none").mean(-1)
js_divs = 0.5 * (kl1 + kl2)
```

这说明该实现偏差并未停留在论文参考仓库内，而是随官方代码原样进入了主流推理库。

### 反向核查与替代解释

- **是否有意设计？** 三处官方代码与 `transformers 4.51.3` 均在上方注释写明 “Calculate the KL divergences and then the JS divergences”，变量命名为 `js_divs`，且论文正文与附录均未提及反向 KL 或算术-几何均值散度（Taneja 型散度）。这一证据排除了“故意改换散度并在文中说明”的解释，符合典型的 PyTorch `F.kl_div` 参数顺序误用。
- **是否推翻主表结论？** 否。实际计算出的 $\frac{1}{2}(\mathrm{KL}(M \parallel P) + \mathrm{KL}(M \parallel Q))$ 本身是合法的对称非负散度（当且仅当 $P = Q$ 时取 0）。因为论文结果通常由官方代码直接产出，原实验报告的提升是在这套反向散度选层下取得的；它并不自动失效，只是与论文所声明的数学对象不一致。
- **Issue 与勘误核查**：网页检索未发现 `voidism/DoLa` Issue/PR 或论文勘误指出 `F.kl_div` 参数反转（多篇技术博客与 `transformers` 相关 Issue 反而沿用了 `# KL(P || M)` 的错误注释）。由于匿名访问 `api.github.com` 触发 403 速率限制，未能穷举仓库全部 Issue/PR。
- **已排除的其它疑点**：`tfqa_mc_eval.py:302` 设置 `post_softmax=False, relative_top=0.0`，经查已在论文附录 B（`tex_files/8_apendix.tex:81`）明确披露仅用于 TruthfulQA 选择题，故不作为异常。

### 结论边界与未做项

- **单一主张原则**：本稿仅主张 `F.kl_div` 参数反转导致 JSD 与代码实现不等价（另行记录但**不并入本主张**：`dola.py:153-157` 与 `210-215` 在 `factor_eval.py:215` 的默认 `post_softmax=True, relative_top=0.1` 路径下，先对 `diff_logits` 做 `log_softmax` 再执行 `relative_top_mask`，与第 2.3 节先置 $-\infty$ 再 softmax 的顺序不同）。
- **未做项**：未在 LLaMA-7B/13B/33B/65B 上重跑 TruthfulQA、FACTOR、GSM8K 或 StrategyQA 基准对比“标准 JSD vs 当前反向散度”，因此对主表分数与排名的实际影响**未知**。
- **定性边界**：此为常见的 API 参数顺序实现偏差，不构成任何学术不端指控。

### 附件清单

- [`evidence/verify_dola_jsd.py`](evidence/verify_dola_jsd.py)：纯 Python 3.9+ 零依赖离线复算脚本（若环境含 PyTorch 则自动执行 `fp64`/`fp16` 交叉实测）。来源：投稿人自写；用途：一键复现正常对照、最小反例与 $\ln 2$ 上界突破；许可：MITNC-1.0（No Claude）。

### AI 参与与利益关系声明

- 本调查、脚本编写与文稿起草由 Google Antigravity 与 Gemini 模型协助完成，未使用 Claude。
- 所有引用位置、行号、公式与脚本输出均经 AI 交叉自查（不计作人工独立复核）与本地运行核验。
- 投稿人与论文作者及仓库维护方无利益冲突。
- 原创代码和文档按 MITNC-1.0（No Claude）授权，原创数据按 CC BY 4.0 授权，第三方论文与代码片段保留原许可。
