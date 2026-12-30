# 新主张 · https://arxiv.org/abs/2309.00071v3

## 一句话标题

YaRN 论文式 (11) 写按旋转圈数线性过渡，官方代码却按维度下标线性过渡

## 一分钟读懂

给长文本模型“拉长视野”时，就像调一把多档位吉他：高频弦负责看清相邻两个字，尽量不动；低频弦负责记住整篇文章的位置，整体拉长；中间的弦需要平滑过渡。YaRN 论文把过渡权重写成按“旋转圈数”均匀变化，但因为不同维度圈数是指数下降的，圈数线性与下标线性差得很远。实测代码（以及 Hugging Face 等主流库）实际按“维度下标”均匀过渡，中点权重一个是 0.15，一个是 0.50。这说明论文公式和实际运行实现不是同一个函数。

## 原说法

arXiv:2309.00071v3 第 5 页式 (10)–(13) 定义旋转圈数 r(d) = L / (2π b^(2d/|D|))，并将过渡权重 γ(r) 写为在 [α, β] 上对 r 线性插值：r < α 取 0，r > β 取 1，否则取 (r − α)/(β − α)。脚注仅提及波长调和平均替代写法，未提及更换 γ 的自变量。

## 动手核对

取论文为 Llama 推荐的 α = 1、β = 32。因 r(d) 随维度下标 d 指数下降，过渡区维度中点处的圈数不是算术平均 16.5，而是几何平均 √(1×32) ≈ 5.66。请分别计算：按式 (11) 的 (5.66 − 1) / (32 − 1) 等于多少？按维度下标中点直接取 0.5 又等于多少？两者差多少？

## 核对结果

静态推断与离线复算（未跑 PyTorch）：中点式 (11) 得 0.1502，下标线性得 0.5000，差 0.3498。Llama-2（L=4096, dim=128）64 对频率中两端一致，25 个过渡维里有 23 个差超 0.05，最大 |Δγ|=0.3672（i=30），频率比最高 3.04×（s=16）与 3.96×（s=32）。

## 证据边界

仅做静态追踪与离线复算，未跑 GPU 困惑度或 passkey 消融。论文分数由代码（下标线性过渡）产出，HF transformers 亦沿用该写法为事实标准，故不推翻公开分数或排名。匿名 GitHub API 403 限流致 issue 未全查；网页检索未见作者勘误。属公式与实现不符，非不端证据。

## 来源定位

https://arxiv.org/abs/2309.00071v3 arXiv v3（2026-02-06）p. 5 式 (10)–(13) 及脚注 ‡；https://github.com/jquesnelle/yarn 提交 995db5b575e75230b3384d658f8b944c9662f775 的 scaled_rope/LlamaYaRNScaledRotaryEmbedding.py:5-22,74-84 与 scaled_rope/modeling_llama_yarn.py:103-120,273-283

## 调查记录

### 论文与代码固定版本

- 论文：YaRN: Efficient Context Window Extension of Large Language Models，arXiv:2309.00071v3（提交日期 2026-02-06，ICLR 2024 正式版；已对比 v1 2023-08-31、v2 2023-11-01，无 v4）。访问日期：2026-12-30。
- 论文关键位置：第 5 页 Section 3.2，式 (10)–(13) 及页脚脚注 ‡（`main.tex` 第 208–231 行；已对照 `yarn_v3.pdf` 第 5 页渲染图人工核验公式编号）。
- 代码仓库：`https://github.com/jquesnelle/yarn`，固定提交 `995db5b575e75230b3384d658f8b944c9662f775`（2024-04-17）。
- 生效入口与配置：`train.sh` 调用 `finetune.py`（第 52、66–68、277 行）加载 `scaled_rope/modeling_llama_yarn.py`，默认 `scaling_type="yarn"`、`L=4096`（Llama-2）或 `2048`（LLaMA 消融）、`dim=128`、`base=10000`、`s ∈ {16, 32}`、`beta_slow = α = 1`、`beta_fast = β = 32`。

### 独立推导与实现路径核对

按论文式 (10)–(13)，对于第 d 对 RoPE 频率 $\theta_d = b^{-2d/|D|}$：

$$r(d) = \frac{L}{2\pi b^{2d/|D|}}, \qquad \gamma(r) = \operatorname{clip}\!\left(\frac{r - \alpha}{\beta - \alpha},\, 0,\, 1\right), \qquad h(\theta_d) = (1-\gamma(r(d)))\frac{\theta_d}{s} + \gamma(r(d))\theta_d.$$

若将 $r(d)$ 反解为连续维度下标 $d(\text{rot}) = \frac{|D| \ln(L / (2\pi \cdot \text{rot}))}{2 \ln b}$，则式 (11) 是对 $r(d)$ 的线性函数（关于 $d$ 呈指数衰减）。而仓库代码在所有 YaRN 实现中均构造了关于维度下标 $i \in \{0, \dots, |D|/2 - 1\}$ 的线性斜坡（等价于对 $\ln r(d)$ 线性插值），并对端点做 `floor` / `ceil` 取整：

- `scaled_rope/LlamaYaRNScaledRotaryEmbedding.py:5-22, 74-84`
- `scaled_rope/LlamaDynamicYaRNScaledRotaryEmbedding.py:5-22, 81-91`
- `scaled_rope/modeling_llama_yarn.py:103-120, 273-283, 338-348, 492-506`
- `scaled_rope/modeling_llama_together_yarn.py:92-114, 178-186, 455-463`（`inv_freq_mask` 在第 184 行）
- `scaled_rope/modeling_mistral_yarn.py:128-145, 299-308, 371`

由于 `inv_freq = inv_freq_interpolation * (1 - inv_freq_mask) + inv_freq_extrapolation * inv_freq_mask` 本身是频率空间上的线性混合，混合公式与式 (13) 一致；不一致严格位于斜坡权重 $\gamma$ 的自变量（$r(d)$ 对比 $d$ / $\ln r(d)$）。

### 正常对照、最小反例与舍入消融（纯 Python 离线复算）

使用附件脚本 `evidence/verify_yarn.py`（仅依赖 Python 3.9+ 标准库；未执行仓库 PyTorch 代码）：

- **解析中点（$\alpha=1, \beta=32$）：** 在 $d = (d_{\text{fast}} + d_{\text{slow}})/2$ 处，$r = \sqrt{32} = 5.656854$，式 (11) 得 $\gamma_{\text{paper}} = 0.150221$，连续下标（$\ln r$）斜坡得 $0.500000$，差值为 `0.349779`。
- **Llama-2-7B/13B（`dim=128, base=10000, L=4096`）：**
  - 正常对照（过渡带外）：`i=0..20`（21 维）两者均为 `γ = 1.0`；`i=46..63`（18 维）两者均为 `γ = 0.0`。
  - 反例（过渡带 25/64 维，其中 23/64 维 `|γ_code - γ_paper| > 0.05`）：最大差异在 `i=30`（`r=8.6932`），`γ_paper=0.248168`、`γ_log_cont=0.623978`、`γ_code=0.615385`（`|Δγ|=0.367217`）。频率比 `h_code/h_paper` 最大值在 `s=16` 时为 `3.0414`（`i=38, r=2.7490`），在 `s=32` 时为 `3.9553`（`i=40, r=2.0615`）。
  - 仅舍入误差（`floor`/`ceil`）：`max |γ_code - γ_log_cont| = 0.037345`，约为斜坡自变量差异的 1/10。
- **LLaMA-7B 32k 消融（`dim=128, base=10000, L=2048, s=16`）：**
  - 正常对照：`i=0..16`（17 维）均为 `1.0`；`i=41..63`（23 维）均为 `0.0`。
  - 反例（过渡带 24/64 维，23/64 维 `|Δγ| > 0.05`）：最大 `|Δγ| = 0.384327`（`i=25, r=8.9259`，`γ_paper=0.255673`、`γ_code=0.640000`、`γ_log_cont=0.631598`），最大 `h_code/h_paper = 3.0820`（`i=33, r=2.8226`）。舍入误差上限仅 `0.031263`。

### 反向核查、已排除疑点与次要注记

1. **论文 v1→v2→v3 修订对比：** `v1`（2023-08-31）曾写 `λ_d' = (1-γ_d)sλ_d + γ_dλ_d` 并直接改写为频率线性混合 `h(θ_d)`；`v2`（2023-11-01）与 `v3`（2026-02-06）删除了 `λ_d'` 并新增脚注 ‡ 说明调和平均替代写法，说明作者曾修订过式 (11)–(13)，但仍保留了按 `r` 线性的 `γ(r)`，未说明代码采用维度下标（`ln r`）斜坡。直接写 `torch.clamp((r - α)/(β - α), 0, 1)` 在代码里反而更简洁，因此不太可能是为了绕过实现困难而默认采用的隐含等价写法。
2. **生态采纳（最强反证）：** Hugging Face `transformers`（`modeling_rope_utils.py` 中 `_compute_yarn_parameters` 与 `linear_ramp_factor`）及其他开源实现沿用了相同的维度下标斜坡，已成为事实标准。论文主表分数来自仓库代码本身，故本发现不改变已报告分数或排名。
3. **已排除的疑点：**
   - `find_correction_range` 上界裁剪 `min(high, dim-1)`（127 而非 63）：在 LLaMA/Llama-2 论文配置下 `high=41`（`L=2048`）与 `high=46`（`L=4096`），均 ≤ 63，**不触发**。
   - 温度缩放 `mscale`（式 14–15）：Llama 实现 `0.1 * math.log(scale) + 1.0` 与论文完全一致（Mistral 分支 `modeling_mistral_yarn.py:150` 使用 `0.07`，超出论文“面向 LLaMA / Llama 2”声明范围）。
   - `0`-索引与 `1`-索引：Section 2.1 写 `d=1..|D|/2`，但 Appendix A.2 明确末维为 `|D|-2`，与代码 `arange(0, dim, 2)/dim` 一致。
   - `eval/perplexity.py:36-39` 中 `truncate=True` 覆盖 `sliding_window=max_tokenized_len`：对已截断为等长 `max_tokenized_len` 的序列在数学上与滑动窗口等价。
4. **未并入主主张的次要注记（仅记录备查）：**
   - `scaled_rope/modeling_llama_yarn.py:324`（`LlamaDynamicYaRNScaledRotaryEmbedding.forward`）使用 `seq_len / self.max_position_embeddings` 而非 `seq_len / self.original_max_position_embeddings`（对照独立文件 `scaled_rope/LlamaDynamicYaRNScaledRotaryEmbedding.py:67`）。微调后若 `max_pos=65536 > orig_L=4096` 且 `seq_len=65537`，`scale` 会从 `16.000244` 退化到 `1.000015`。但 `_init_rope`（第 500–506 行）未透传 `finetuned`，仅在直接实例化或 `max_pos > orig_L` 时触发，故不作为本稿主主张。
   - 论文第 3 页 Section 2.3 式 (9) 将位置插值误写为 `g(m) = s · m`（与 Appendix A.1 式 (18) `mL/L'` 矛盾），属背景节笔误。
5. **未做项与检索局限：** 未在 GPU 上重跑对比 `γ(r)` 与维度下标斜坡的困惑度/passkey 差异；匿名 `api.github.com` 触发 403 限流，未能遍历 `jquesnelle/yarn` 全部历史 issue，网页检索亦未发现讨论 `r` 与 `ln r` 斜坡差异的作者勘误。

### 附件清单

- [evidence/verify_yarn.py](evidence/verify_yarn.py)：投稿人编写的零依赖 Python 3.9+ 离线复算脚本（无外部下载、无本地私有路径依赖），用于复现上列解析中点、正常对照、过渡带反例、舍入消融及 `mscale` 数值核对。原创代码按 MITNC-1.0（No Claude）提供，可公开。

### AI 参与与利益关系声明

- AI 参与：本调查由 Google Antigravity（Gemini 模型）协助完成文献核对、源码追踪、离线复算脚本编写与文案起草；未使用 Claude。
- 独立性与利益冲突：投稿人与论文作者及仓库维护者无利益冲突。
- 许可：原创代码与文档按 MITNC-1.0（No Claude）提供，原创数据按 CC BY 4.0 提供；所引论文与仓库代码保留各自原许可。
