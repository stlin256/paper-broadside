# 新主张 · https://arxiv.org/abs/2407.01392v4

## 一句话标题

前一帧越干净，低噪帧融合信噪比反降，v 预测权重离线复算最高升至 12.49 倍

## 一分钟读懂

这项研究训练视频与具身世界模型时给每帧随机加噪，避免长序列发散。它提出融合信噪比（合并当前帧与前帧清晰度调损失权重），要求先截到 0 至 1 再按概率公式合成。核对代码发现，它对超上限的原始信噪比（信号强于噪声 5 倍以上）也套用了该公式。离线复算中，第 100 步（信噪比 24）遇干净前帧，融合信噪比反从 24 降至 6.49，v 预测（预测噪声与画面混合目标）权重升至 3.34 倍。未重训，不能推翻原成绩，且不影响非视频任务。

## 原说法

Diffusion Forcing（arXiv:2407.01392v4）附录 D.1（第 23 页）将截断归一化信噪比 S_t（上限 C=5）与累计历史 S̄_t 均限定在 [0,1]，视作独立事件概率合成为 S'_t = 1−(1−S_t)(1−S̄_{t-1})。附录 D.3/D.4 说明视频默认用 v 预测和 sigmoid 调度。

## 动手核对

取 main 分支视频配置 sigmoid 调度第 100 步（SNR=24.00，上限 C=5），归一化 s = 24÷5 = 4.8，衰减 γ = 0.96² = 0.9216。公式为 fused = 1−(1−p)(1−s)，权重为 5÷(fused×5+1)。请分别代入前帧全噪（p=0）和前帧干净（p=0.9216），算出 fused×5 和权重各是多少？

## 核对结果

静态追踪与纯 Python 离线复算（未跑 GPU）：p=0 时 fused×5=24.00、权重 0.200；p=0.9216 时反降至 6.49、权重升至 0.668（3.34 倍）。sigmoid 1000 步中 267 步 SNR>5；第 0 步权重升 12.49 倍（paper 分支 Minecraft 3.57 倍）。

## 证据边界

仅完成代码静态追踪与离线数值复算，未重训模型，无法判断对 FVD 等成绩的净影响（论文视频结果即由 paper 分支代码产出，增大低噪帧权重可能中性甚至有益）。属公式适用域不符，非不端证据。pred_x0 分支与默认关闭 Fused SNR 的非视频配置不受影响。

## 来源定位

https://arxiv.org/abs/2407.01392v4 v4 附录 D.1/D.3/D.4（PDF 第 23–24 页）；https://github.com/buoyancy99/diffusion-forcing/blob/475e0bcab87545e48b24b39fb46a81fe59d80594/algorithms/diffusion_forcing/models/diffusion.py 第 233–269 行（paper 分支 dd65516 同逻辑）

## 调查记录

### 八项速查记录（按 INVESTIGATE.md）

- **论文与版本 / 访问日期 / 表格或代码位置**：*Diffusion Forcing: Next-token Prediction Meets Full-Sequence Diffusion*（NeurIPS 2024，Vol. 37，pp. 24081–24125），`arXiv:2407.01392v4`（2024-12-10 提交；已核对 v1 2024-07-01 含相同公式）。访问日期：2026-12-31。论文位置：PDF 第 23 页附录 D.1（Fused SNR reweighting）、第 24 页附录 D.3（Diffusion parameterization）与 D.4（Noise schedule）。代码位置见下表。
- **主张、适用条件与预期结果**：在启用 Fused SNR（`use_fused_snr=True` 或 `use_snr=True` + `use_cum_snr=True`）且目标为 `pred_v`（视频默认配置）的条件下，当当前帧噪声步满足 $\text{SNR}_t > C = 5$（即 `normalized_snr > 1`）时，代码对未截断的 `normalized_snr` 套用了仅对 $[0,1]$ 概率有效的公式 $1 - (1 - p)(1 - s)$。按公式单调性直觉，更干净的前帧应提高融合信噪比并保持低噪帧权重受 min-SNR 上限约束；但实际上 `fused_snr` 会下降、权重反升。
- **哪些结果会推翻质疑**：若论文新版或官方勘误明确说明“刻意利用 $s > 1$ 的反向效应放大干净历史后的低噪帧权重”，或仓库生效路径先对 `normalized_snr` 截断到 $[0,1]$，或真实视频配置下没有任何采样步满足 $\text{SNR}_t > 5$，则该质疑会被推翻或收窄。
- **公式编号与假设 / 固定提交、文件行号、入口与生效配置**：详见下文「固定版本与生效配置」和「独立推导」。
- **材料链接、检查范围、正常对照与最小反例 / 静态推断或实际运行**：静态追踪官方仓库 `main`、`paper` 两个分支及衍生仓库 `DFoT`（v2）；使用零依赖脚本 [evidence/audit.py](evidence/audit.py) 完成纯 Python 离线复算（IEEE-754 float64 与模拟 PyTorch `register_buffer` 的 float32 双精度核对），输出保存于 [evidence/results.json](evidence/results.json)。**未安装 PyTorch，未运行原仓库训练或 FVD 评测。**
- **预期与实测 / 复算过程 / 对主结论的影响**：正常对照（`k=500`, `SNR=0.9934 ≤ 5`）中干净前帧使 `fused_snr × 5` 从 `0.9934` 升至 `4.6859`（`main`）；最小反例（`k=100`, `SNR=24.0003 > 5`）中干净前帧使 `fused_snr × 5` 从 `24.0003` 降至 `6.4896`，`pred_v` 权重升至 `3.338×`，等效 $x_0$ 权重升至 `16.690`（超过 min-SNR 上限 5）。对论文公开 FVD 与排名的影响未知（未重训）。
- **最强替代解释 / 反向检查结果 / 更正和回应**：最强替代解释是“代码写作者将 min-SNR 概率公式直接推广到未截断 SNR 后，客观上给干净历史后的低噪帧提供了更多监督权重，在视频任务中可能中性甚至有利”。已查 `arXiv` v1–v4、`buoyancy99/diffusion-forcing` 全部 38 条 issue/PR、`kwsong0113/diffusion-forcing-transformer` 可见 issue，未见针对该反向现象的说明或勘误。
- **结论边界 / 未做项与原因 / 下一步 / AI 参与**：本稿仅确立公式定义域与代码实现之间的代数与数值不符，不构成对论文分数、排名或学术诚信的否定。未做项：未在 GPU 上用原数据集（TECO DMLab / Minecraft）配对重训比较 FVD。下一步：可在固定种子与预算下仅修正 `fused_snr` 截断或分母定义，做配对消融。AI 参与披露见文末。

### 固定版本与生效配置

| 仓库/分支 | 固定提交 | 关键文件与行号 | 生效配置与衰减因子 $\gamma$ |
| :--- | :--- | :--- | :--- |
| `buoyancy99/diffusion-forcing` (`main`, v1.5) | `475e0bcab87545e48b24b39fb46a81fe59d80594` | `algorithms/diffusion_forcing/models/diffusion.py:152-157, 233-269`；`algorithms/diffusion_forcing/df_base.py:41, 75, 172-186`；`algorithms/diffusion_forcing/models/utils.py` | `configurations/algorithm/df_video.yaml:13-19`：`objective: pred_v`、`beta_schedule: sigmoid`、`use_fused_snr: True`、`cum_snr_decay: 0.96`；`df_base.yaml:33,35`：`snr_clip: 5.0`、`timesteps: 1000`；`video_minecraft.yaml:10` / `video_dmlab.yaml:10`：`frame_skip: 2`、`frame_stack: 1` → 生效 $\gamma = 0.96^{1\times 2} = 0.9216$ |
| `buoyancy99/diffusion-forcing` (`paper`, 原论文复现分支) | `dd65516a470b0eda08dcc0f9cb55c87d6527eb9e` | `algorithms/diffusion_forcing/models/diffusion_transition.py:198, 234-253`；`algorithms/diffusion_forcing/df_base.py:30, 126-135`；`algorithms/diffusion_forcing/models/utils.py` | **Minecraft（README 命令）**：`frame_stack=8`, `beta_schedule=sigmoid`, `cum_snr_decay=0.96` → $\gamma = 0.96^8 \approx 0.72139$。**DMLab（`df_video.yaml:5,23-24`）**：`frame_stack=4`, `cum_snr_decay=0.8` → $\gamma = 0.8^4 = 0.4096$；注意该文件字面写 `beta_schedule: "sigmoid"` 而行尾注释写 `# cosine for dmlab, sigmoid for minecraft`，复算同时覆盖两种调度。 |
| `kwsong0113/diffusion-forcing-transformer` (DFoT v2 延续检查) | `530f8bf4db91a21964993f214fa4050dbd529591` | `algorithms/dfot/diffusion/discrete_diffusion.py:265-318`（核心行 300–306） | 在 `fused_min_snr` 分支中保留了完全相同的 `fused_snr = 1 - (1 - cum_snr * cum_snr_decay) * (1 - normalized_snr)` 写法（并扩展到双向平均）。 |

两条训练路径都对每帧独立均匀采样噪声步（`main`：`torch.randint(0, self.timesteps, ...)`，`df_base.py:179`；`paper`：`torch.randint(0, self.num_timesteps, ...)`，`diffusion_transition.py:198`），因此低噪步 `k` 落入 `SNR > 5` 区间的概率约四分之一（`sigmoid`: 267/1000 = 26.7%；`cosine`: 261/1000 = 26.1%）。

### 独立数学推导

1. **论文假设（PDF 第 23 页附录 D.1）**：
   设 $C = 5$，截断后归一化信噪比 $S_t = \min(\text{SNR}_t, C)/C \in [0, 1]$，递归历史 $\bar{S}_t = \gamma \bar{S}_{t-1} + (1 - \gamma) S_t \in [0, 1]$。论文明确写道“Notice $S_t$ and $\bar{S}_t$ always falls in range $[0, 1]$, and therefore can be reinterpreted as probabilities...”，并据此定义：
   $$S'_t = 1 - (1 - S_t)(1 - \bar{S}_{t-1}).$$

2. **代码实现（`diffusion.py:237-268` 与 `diffusion_transition.py:234-253`）**：
   代码同时构造了截断量 `normalized_clipped_snr` ($S_t \in [0,1]$) 和**未截断**量 `normalized_snr` ($s_t = \text{SNR}_t / C \in (0, \infty)$)，并令 $p_t = \gamma \bar{S}_{t-1} \in [0, \gamma]$：
   $$\text{clipped\_fused\_snr}_t = 1 - (1 - p_t)(1 - S_t), \qquad \text{fused\_snr}_t = 1 - (1 - p_t)(1 - s_t).$$
   化简第二式：
   $$f(p, s) = 1 - (1 - p)(1 - s) = s - p(s - 1), \qquad \frac{\partial f}{\partial p} = 1 - s.$$
   - 当 $s \le 1$（即 $\text{SNR}_t \le 5$）时，$\partial f/\partial p \ge 0$：前帧越干净（$p$ 越大），`fused_snr` 越大，符合“历史提供额外信号”的直觉。
   - 当 $s > 1$（即 $\text{SNR}_t > 5$）时，$\partial f/\partial p < 0$：前帧越干净（$p$ 越大），`fused_snr` 反而向 $1$ 收缩，且越接近低噪端（$s$ 越大）缩水越剧烈。

3. **对 `pred_v` 损失权重与等效 $x_0$ 权重的影响**：
   在 `pred_v` 分支中：
   $$w_v = \frac{\text{clipped\_fused\_snr}_t \cdot C}{\text{fused\_snr}_t \cdot C + 1}.$$
   当 $\text{SNR}_t \ge C$ 时恒有 $S_t = 1$，因此分子恒等于 $C = 5$。随着 $p_t$ 从 $0$ 升至 $\gamma$，分母由 $\text{SNR}_t + 1$ 缩小到 $(1-\gamma)\text{SNR}_t + \gamma C + 1$，权重放大比趋于上界：
   $$\lim_{\text{SNR}_t \to \infty} \frac{w_v(p = \gamma)}{w_v(p = 0)} = \frac{1}{1 - \gamma}.$$
   各配置理论渐近上界：`main` `df_video` ($\gamma=0.9216$) 为 **12.76×**；`paper` Minecraft ($\gamma=0.72139$) 为 **3.59×**；`paper` DMLab ($\gamma=0.4096$) 为 **1.69×**。

   此外，由于 $v = \sqrt{\bar\alpha}\epsilon - \sqrt{1-\bar\alpha}x_0$ 满足 $\|v - \hat v\|^2 = (\text{SNR}_t + 1)\|x_0 - \hat x_0\|^2$，标准 min-SNR-$\gamma$ 的等效 $x_0$ 权重 $w_{x_0}^{\text{eff}} = w_v(\text{SNR}_t + 1) = \min(\text{SNR}_t, C) \le 5$；而上述缩水导致 `main` `df_video` 在 $k=100$ 处 $w_{x_0}^{\text{eff}} = 16.69$、在 $k=0$ 处达 **$62.45$**（为截断上限 5 的 12.49 倍）。

4. **附带次要差异（不作为本稿主结论）**：
   - 代码在融合公式中多乘了一次 $\gamma$（`cum_snr * self.cum_snr_decay`），与附录 D.1 所写 $1 - (1 - S_t)(1 - \bar{S}_{t-1})$ 略有出入；该因子仅将 $p$ 上界从 $1$ 缩至 $\gamma$，若去掉它，反向放大上界反而会趋向无穷大。
   - `main` 分支 `diffusion.py:252-253` 在 `t=0` 处直接赋 `cum_snr[0] = normalized_clipped_snr[0]`（未乘 $1-\gamma$），与 `paper` 分支首帧逻辑（`diffusion_transition.py:238`）一致。
   - float32 精度下，`cosine` 调度第 999 步 `1 - norm_snr` 会舍入为 `1.0` 导致 `fused_snr = 0.0`（在 `pred_noise` 路径且 `t=0` 时触发 `0/0`；视频默认 `pred_v` 因分母加 `1` 不受影响）。

### 正常对照与最小反例（纯 Python 离线复算，float64 / float32 一致）

全部数据由 [evidence/audit.py](evidence/audit.py) 生成，完整原始记录见 [evidence/results.json](evidence/results.json)。下表对比同一两帧序列中，前帧为全噪（`k_0=999`）与前帧为干净（`k_0=0`）时，第 1 帧（`k_1`）的结果；所有配置在 `main` 与 `paper` 两条实现路径下计算值一致（float64 误差 `< 1e-12`，float32 误差 `< 1e-6`）。

| 配置（$\gamma$，调度） | 样例类型（`k_1`, `SNR`） | `fused_snr×5`（全噪→干净） | `pred_v` 权重（全噪→干净） | 权重比 | 干净时 $w_{x_0}^{\text{eff}}$ | `pred_x0` 权重比（对照） |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `main` `df_video` (0.9216, sigmoid) | 正常对照（500, 0.9934） | 0.9934 → 4.6859 ↑ | 0.49834 → 0.82413 | 1.654× | 1.643 | 4.717× |
| `main` `df_video` (0.9216, sigmoid) | **最小反例（100, 24.0003）** | **24.0003 → 6.4896 ↓** | **0.20000 → 0.66759** | **3.338×** | **16.690** | **1.000×** |
| `main` `df_video` (0.9216, sigmoid) | 低噪端点（0, 3329.2340） | 3329.2338 → 265.6199 ↓ | 0.00150 → 0.01875 | 12.491× | 62.453 | 1.000× |
| `paper` Minecraft (0.72139, sigmoid) | 正常对照（500, 0.9934） | 0.9934 → 3.8837 ↑ | 0.49834 → 0.79524 | 1.596× | 1.585 | 3.910× |
| `paper` Minecraft (0.72139, sigmoid) | **最小反例（100, 24.0003）** | **24.0003 → 10.2937 ↓** | **0.20000 → 0.44272** | **2.214×** | **11.068** | **1.000×** |
| `paper` Minecraft (0.72139, sigmoid) | 低噪端点（0, 3329.2340） | 3329.2339 → 931.1662 ↓ | 0.00150 → 0.00536 | 3.573× | 17.863 | 1.000× |
| `paper` DMLab (0.4096, sigmoid 字面) | **最小反例（100, 24.0003）** | **24.0003 → 16.2178 ↓** | **0.20000 → 0.29040** | **1.452×** | **7.260** | **1.000×** |
| `paper` DMLab (0.4096, sigmoid 字面) | 低噪端点（0, 3329.2340） | 3329.2339 → 1967.6278 ↓ | 0.00150 → 0.00254 | 1.692× | 8.458 | 1.000× |
| `paper` DMLab (0.4096, cosine 注释) | 最小反例（100, 34.1811） | 34.1811 → 22.2285 ↓ | 0.14212 → 0.21525 | 1.515× | 7.573 | 1.000× |
| `paper` DMLab (0.4096, cosine 注释) | 低噪端点（0, 24221.3272） | 24221.3272 → 14302.3196 ↓ | 0.00021 → 0.00035 | 1.693× | 8.467 | 1.000× |

补充 6 帧序列核查（前 5 帧全干净 `[0,0,0,0,0]` 后接 `k=100` 对比前 5 帧全噪后接 `k=100`）：因为前帧均为 $S=1$，递归均值稳定在 $1$，结果与两帧反例一致（`main`: `3.338×`，`paper` Minecraft: `2.214×`，`paper` DMLab sigmoid: `1.452×`）。

### 反向核查、查重与未做项

- **论文版本核对**：已下载并检索 `arXiv:2407.01392v1`（2024-07-01，第 23 页）与 `v4`（2024-12-10，第 23–24 页），两者附录均使用相同的 $S'_t = 1 - (1 - S_t)(1 - \bar{S}_{t-1})$ 推导，未见针对 `normalized_snr > 1` 的修正或说明。
- **上游 issue/PR 核对**：已检索 `buoyancy99/diffusion-forcing` 全部 38 条 issue/PR 和 `kwsong0113/diffusion-forcing-transformer` 前 50 条 issue/PR，未见报告 Fused SNR 越界反向问题。
- **本仓库查重**：于 2026-12-31 检索 `stlin256/paper-broadside` 登记库 `registry.json`（207 个案件）以及全部 470 条 PR 和 100 条近期 issue（关键词 `diffusion forcing`、`2407.01392`），未发现同题记录。
- **未做项**：本地环境无 PyTorch/GPU，未直接执行上游 `Diffusion.compute_loss_weights` 张量函数，也未在 TECO Minecraft / DMLab 数据集上配对重训比较 FVD。本文所有数值均明确标注为“纯 Python 离线复算”。

### 如何复跑

在包含 `README.md` 的本投稿目录下执行（仅需 Python 3 标准库，无第三方依赖）：

```text
python3 -B evidence/audit.py --out rerun.json
```

脚本会打印 `PASS (...)` 并输出完整 JSON，可与 [evidence/results.json](evidence/results.json) 逐项比对。

### 附件清单、许可与 AI 披露

| 文件 | 来源 | 用途 | 许可与脱敏情况 |
| :--- | :--- | :--- | :--- |
| [evidence/audit.py](evidence/audit.py) | 本次投稿原创编写（复现公式源自 `buoyancy99/diffusion-forcing` 对应开源代码） | 零依赖纯 Python 复算双分支 Fused SNR 权重与 float64/float32 对照 | 原创代码拟按 MITNC-1.0 授权；不含密钥、本机路径或个人信息 |
| [evidence/results.json](evidence/results.json) | 由 `audit.py` 离线运行生成 | 记录全部数值、配置、提交 SHA 与断言结果 | 原创数据拟按 CC BY 4.0 授权；不含本机路径、用户名或敏感信息 |

**AI 参与披露**：本调查与草稿由 Antigravity（Google Gemini 系列模型：规划与执行模型）辅助完成论文检索、代码静态追踪、数学推导、编写与运行复算脚本及起草八段投稿正文。多次校验均基于同一份上游公开论文与仓库提交，不能视作独立团队复现。利益关系声明与最终公开授权待投稿人亲自核对后在 PR 中填写确认。
