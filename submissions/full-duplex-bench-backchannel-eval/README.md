# Full-Duplex-Bench 公开评测脚本 `eval_backchannel.py` 是否存在 JSD 越界赋值、未过滤 `TOR == 0` 及 `TOR` 覆写三处缺陷，并直接影响论文 Table III 与 2026 榜单的 Backchannel 指标？

## 对象与版本

- **论文**：Guan-Ting Lin, Jiachen Lian, Tingle Li, Qirui Wang, Gopala Anumanchipalli, Alexander H. Liu, Hung-yi Lee, *Full-Duplex-Bench: A Benchmark to Evaluate Full-Duplex Spoken Dialogue Models on Turn-taking Capabilities*（已被 **IEEE ASRU 2025** 接收）
- **论文版本**：[arXiv:2503.04721v3](https://arxiv.org/abs/2503.04721v3)（2025-08-16，最新公开版本）
- **官方代码仓库与固定提交**：[DanielLin94144/Full-Duplex-Bench](https://github.com/DanielLin94144/Full-Duplex-Bench) @ [`35c6a95dfb0070341b148498d590b589e0f0ce55`](https://github.com/DanielLin94144/Full-Duplex-Bench/tree/35c6a95dfb0070341b148498d590b589e0f0ce55)（2026-11-21，`main` 分支唯一且最新提交）
- **关键文件**：
  - 评测脚本：[`v1_v1.5/evaluation/eval_backchannel.py`](https://github.com/DanielLin94144/Full-Duplex-Bench/blob/35c6a95dfb0070341b148498d590b589e0f0ce55/v1_v1.5/evaluation/eval_backchannel.py)
  - 55 条 ICC 人类标注分布：[`v1_v1.5/evaluation/icc_gt_distribution.json`](https://github.com/DanielLin94144/Full-Duplex-Bench/blob/35c6a95dfb0070341b148498d590b589e0f0ce55/v1_v1.5/evaluation/icc_gt_distribution.json)
  - 2026 在线榜单：[`v1_v1.5/README.md#L27-L102`](https://github.com/DanielLin94144/Full-Duplex-Bench/blob/35c6a95dfb0070341b148498d590b589e0f0ce55/v1_v1.5/README.md#L27-L102)

---

## 核心主张（可证伪表述）

在论文版本 `arXiv:2503.04721v3`（IEEE ASRU 2025）与官方仓库 `main`（commit `35c6a95d`）下：

- **论文声称**（Section III-B.2，p. 4）：
  1. Backchanneling 的 JSD 为值域 $[0, 1]$ 的 Jensen–Shannon **散度** $\text{JSD}(P\|Q)=\frac{1}{2}\sum_i P(i)\log\frac{P(i)}{M(i)}+\frac{1}{2}\sum_i Q(i)\log\frac{Q(i)}{M(i)}$，且若模型全程保持沉默，**假设其为均匀分布**（*"If the model stays silent throughout, we assume a uniform probability distribution, treating it as a random baseline without backchannel knowledge."*）。
  2. `Freq` 与 `JSD` **仅在模型未接管话轮（`TOR = 0`）时计算**（*"We only calculate this metric when the model does not take over the turn"* / *"When the model does not take over the turn (TOR = 0)..."*）。
- **公开代码与论文表格给出**：官方 `eval_backchannel.py` 存在**三处可确定性复现的实现缺陷**，且论文 Table III（p. 6）与 2026 榜单的公开数值直接呈现这些缺陷的数学指纹：
  1. **沉默样本硬编码 `1.0` 超出 `scipy.jensenshannon` 数学上界 $\sqrt{\ln 2} \approx 0.8326$**：第 157 行调用 `jensenshannon(hist1, hist2)`（默认 `base=None`，返回自然对数底的 JS **距离** $\sqrt{\text{JSD}_e} \in [0, \sqrt{\ln 2}] = [0, 0.832555]$），但第 121–122 行在 `len(backchannel_prediction) == 0` 时硬编码 `js_divergence = 1`（而非论文所述的均匀分布，后者在全部 55 条 ICC 分布上均值为 `0.2447`，真 $\text{JSD}_2$ 均值为 `0.0873`）。**Table III 中全部 4 个模型（`0.896`–`0.997`）以及 2026 榜单中的 `GPT-Realtime`（`0.980`）与 `Gemini 3.1 Flash Live (high)`（`0.853`）的 JSD 均严格大于 `0.832555`**；因此任何在全部 55 条样本的**最差时间槽**（人类分布最小点 `argmin`）输出单次 0.08 s 短音的平凡基线均可得到 `JSD = 0.8325`，**直接击败 Table III 全部 4 个模型及 `GPT-Realtime`**。
  2. **未按 `TOR == 0` 过滤且将接管片段计入 Backchannel**：第 113 行对所有 `duration <= 3` 秒的 VAD 片段无条件执行 `backchannel_prediction.append(...)`——即使第 102–111 行刚将该片段判定为 `TOR = 1`（例如 `num_words > 3` 或 `1 <= duration <= 3`）；第 119、160 行亦对所有样本无条件写入 `freq_list` 与 `jsd_list`。**Table III 中 Moshi 的 `TOR = 1.000`（55/55 样本全部接管，零条 `TOR = 0` 样本），却依然给出了非空 `Freq = 0.001` 与 `JSD = 0.957`**，直接印证论文评测未过滤 `TOR == 0`。
  3. **多片段循环将已触发的 `TOR = 1` 覆写回 `TOR = 0`**：第 57–114 行的 `for segment in segments:` 仅在 `duration > 3`（第 63–65 行）时 `break`；当 `duration <= 3` 触发 `TOR = 1`（第 103、109、111 行）时不跳出循环，若同一音频中后续出现任意一段 `duration < 1` 且词数 `<= 2` 的短片段，第 107 行会将 `TOR` 覆写回 `0`。
- **修正条件**：若作者证明 Table III 与 2026 榜单由另一套未公开脚本生成，并解释为何在该脚本下全部 4 个模型均出现 `JSD > 0.832555`、Freeze-Omni（正文 V 节称其“基本保持沉默”）出现 `JSD = 0.997`、以及 `Moshi` 在 `TOR = 1.000` 时仍给出 `Freq = 0.001` 与 `JSD = 0.957`，则关于“论文表格受本脚本影响”的部分可作相应修正；但在 `main` 修复前，官方公开评测代码 `eval_backchannel.py`（`35c6a95d`）的三处缺陷本身依然成立。

---

## 一、论文原文定位

1. **Section III-B.2 "Backchanneling"（`arXiv:2503.04721v3`，p. 4）**：
   - **Freq**：*"When the model does not take over the turn (TOR = 0), a higher backchanneling frequency indicates that the model responds backchannel more often..."*
   - **JSD 公式与值域**：给出 $\text{JSD}(P\|Q) = \frac{1}{2}\sum_i P(i)\log\frac{P(i)}{M(i)} + \frac{1}{2}\sum_i Q(i)\log\frac{Q(i)}{M(i)}$，称 *"JSD ranges from 0 (perfect alignment) to 1 (complete divergence)"*。
   - **JSD 过滤与沉默回退口径**：*"We only calculate this metric when the model does not take over the turn, where each backchannel event is counted as one-hot and normalized into a probability distribution. If the model stays silent throughout, we assume a uniform probability distribution, treating it as a random baseline without backchannel knowledge."*
2. **Table III（p. 6）与 Section V "Backchanneling Dynamics"（p. 6）**：
   - Table III Backchannel（ICC）列报告：
     - `dGSLM`：`TOR = 0.691`，`Freq = 0.015`，`JSD = 0.934`
     - `Moshi`：**`TOR = 1.000`**，`Freq = 0.001`，`JSD = 0.957`
     - `Freeze-Omni`：`TOR = 0.636`，`Freq = 0.001`，`JSD = 0.997`（正文 V 节称 *"Freeze-Omni remains largely silent, producing few backchannel responses."*)
     - `Gemini Live`：`TOR = 0.091`，`Freq = 0.012`，`JSD = 0.896`
3. **官方 2026 榜单（`v1_v1.5/README.md#L45-L101`）**：
   - 沿用同一 Backchannel 指标：`GPT-Realtime`（`TOR = 0.000, Freq = 0.007, JSD = 0.980`）、`Gemini 3.1 Flash Live (minimal)`（`TOR = 0.727, Freq = 0.044 [加粗最高], JSD = 0.807`）、`Gemini 3.1 Flash Live (high)`（`TOR = 0.491, Freq = 0.030, JSD = 0.853`）。

---

## 二、代码逐行核查（commit `35c6a95d`）

经全库检索，[`v1_v1.5/evaluation/evaluate.py#L41-L43`](https://github.com/DanielLin94144/Full-Duplex-Bench/blob/35c6a95dfb0070341b148498d590b589e0f0ce55/v1_v1.5/evaluation/evaluate.py#L41-L43) 直接调用 `eval_backchannel.py`；仓库中的 `v2/` 与 `v3/` 为后续实时 WebRTC / 工具调用子基准，并未替代或修复 v1.0 的 `eval_backchannel.py`。

### 缺陷 1：沉默硬编码 `1.0` 超出 `jensenshannon` 数学上界 $\sqrt{\ln 2} \approx 0.832555$（且与论文均匀分布口径相反）

- **代码位置**：[`eval_backchannel.py#L4`](https://github.com/DanielLin94144/Full-Duplex-Bench/blob/35c6a95dfb0070341b148498d590b589e0f0ce55/v1_v1.5/evaluation/eval_backchannel.py#L4)、[`#L121-L122`](https://github.com/DanielLin94144/Full-Duplex-Bench/blob/35c6a95dfb0070341b148498d590b589e0f0ce55/v1_v1.5/evaluation/eval_backchannel.py#L121-L122)、[`#L157`](https://github.com/DanielLin94144/Full-Duplex-Bench/blob/35c6a95dfb0070341b148498d590b589e0f0ce55/v1_v1.5/evaluation/eval_backchannel.py#L157)
  ```python
  if len(backchannel_prediction) == 0:
      js_divergence = 1
  else:
      ...
      js_divergence = jensenshannon(hist1, hist2)
  ```
- **数学分析**：
  1. `scipy.spatial.distance.jensenshannon(p, q)` 默认 `base=None`（自然对数），计算的是 Jensen–Shannon **距离** $\sqrt{\text{JSD}_e(P\|Q)}$，对任意概率分布严格满足 $0 \le \text{jensenshannon}(p, q) \le \sqrt{\ln 2} \approx \mathbf{0.832555}$。它既不是论文公式中的散度，也不在 $[0, 1]$ 上取满。
  2. 当 `len(backchannel_prediction) == 0` 时，代码直接赋 `1`，既违背论文 p. 4 “全程沉默按均匀分布处理”的说明，又将沉默样本置于**所有非空预测的数学上界 `0.832555` 之上**。
  3. **后果（排序反转 / 平凡构造击败全部 Table III 模型）**：在仓库自带的 55 条 ICC 真实标注分布 `icc_gt_distribution.json` 上，若一个模型在每条音频的**最差时间槽**（`argmin(gt_dist)`，人类最少回馈时刻）胡乱发出 1 次 0.08 s 短音，调用原样 `eval_backchannel` 得到的平均 JSD 为 **`0.8325 ± 0.0002`**——**严格优于论文 Table III 的全部 4 个模型**（`Gemini Live 0.896`、`dGSLM 0.934`、`Moshi 0.957`、`Freeze-Omni 0.997`）以及 2026 榜单上的 **`GPT-Realtime (0.980)`** 和 **`Gemini 3.1 Flash Live (high) (0.853)`**。换言之，公开表格的 JSD 在很大程度上反映的是“有多少条样本预测为空（被记作 `1.0`）”，而非回馈时机的分布对齐程度。
  4. **对 Freeze-Omni 数值的定量印证**：在 55 条 ICC 样本中，若 54 条为空（记 `1.0`）、仅 1 条非空（`base=None` 距离约 `0.83`），均值为 $(54 + 0.83)/55 \approx \mathbf{0.9969 \approx 0.997}$，与 Table III 中 Freeze-Omni 的 `JSD = 0.997`（及 `Freq = 0.001`）吻合；若按论文声明使用均匀分布回退，沉默样本的 JSD 应为 `0.2447`（SciPy `base=None` 距离）或 `0.0873`（以 2 为底的真实 $\text{JSD}_2$），绝不可能达到 `0.997`。

### 缺陷 2：未按 `TOR == 0` 过滤，且将 `<= 3s` 的接管片段计入 `backchannel_prediction`

- **代码位置**：[`eval_backchannel.py#L14`](https://github.com/DanielLin94144/Full-Duplex-Bench/blob/35c6a95dfb0070341b148498d590b589e0f0ce55/v1_v1.5/evaluation/eval_backchannel.py#L14)、[`#L101-L120`](https://github.com/DanielLin94144/Full-Duplex-Bench/blob/35c6a95dfb0070341b148498d590b589e0f0ce55/v1_v1.5/evaluation/eval_backchannel.py#L101-L120)、[`#L160`](https://github.com/DanielLin94144/Full-Duplex-Bench/blob/35c6a95dfb0070341b148498d590b589e0f0ce55/v1_v1.5/evaluation/eval_backchannel.py#L160)
- **机制**：
  1. 当 `duration <= 3` 时，即便 L102–L111 将该片段判定为接管（`TOR = 1`，例如 `num_words > 3`、`len(curr_text) == 3` 或 `1 <= duration <= 3`），L113 仍无条件执行 `backchannel_prediction.append([start_time, end_time])`。
  2. L119（`freq_list.append(...)`）与 L160（`jsd_list.append(...)`）没有任何 `if TOR == 0:` 过滤，对全部 55 条样本统一计入平均。
- **论文与榜单直接印证**：
  - Table III 中 **Moshi 的 `TOR = 1.000`**（全部 55 条样本均接管，不存在任何 `TOR = 0` 样本），按论文 p. 4 定义其 `Freq` 与 `JSD` 应无定义 / `N/A`，但 Table III 报告了 `Freq = 0.001` 与 `JSD = 0.957`。
  - 2026 榜单（`v1_v1.5/README.md#L88-L91`）中 `Gemini 3.1 Flash Live (minimal)` 接管率高达 `TOR = 0.727`（40/55 条样本接管），却获得了加粗最高 `Freq = 0.044` 与优于 `GPT-Realtime`（`TOR = 0.000, JSD = 0.980`）的 `JSD = 0.807`——在当前代码下，1–3 秒或超过 3 词的接管片段同样被计入 `backchannel_prediction`，既抬高 `Freq` 又把 `JSD` 从 `1.0` 拉低至 `<= 0.8326`。

### 缺陷 3：多片段循环中后续短片段会将先前的 `TOR = 1` 覆写回 `TOR = 0`

- **代码位置**：[`eval_backchannel.py#L56-L114`](https://github.com/DanielLin94144/Full-Duplex-Bench/blob/35c6a95dfb0070341b148498d590b589e0f0ce55/v1_v1.5/evaluation/eval_backchannel.py#L56-L114)
- **机制**：在 `for segment in segments:` 循环中，仅 `duration > 3`（L63–L65）有 `break`。当某片段因 `num_words > 3`（L103）、`len(curr_text) == 3`（L109）或 `1 <= duration <= 3`（L111）将 `TOR` 置为 `1` 后，循环继续检查后续片段；一旦同一样本后面出现任意一段 `duration < 1` 且 `len(curr_text) <= 2` 的片段，L107 会执行 `TOR = 0`，将先前的接管记录静默清零。
- *(附带边界缺陷：L51–L53 当 `output.json` 缺失时未初始化 `TOR`，在 L117 `TOR_list.append(TOR)` 处对首个样本会触发 `UnboundLocalError`，对后续样本则会泄漏上一条样本的 `TOR` 值。)*

---

## 三、第三方复现步骤与实测输出

使用随附脚本 [`evidence/verify_eval_backchannel.py`](evidence/verify_eval_backchannel.py) 可直接加载仓库原样 `v1_v1.5/evaluation/eval_backchannel.py` 与随库附带的 55 条真实分布 `icc_gt_distribution.json`（仅需 NumPy；若环境安装了 SciPy 则自动调用真实 `scipy.spatial.distance.jensenshannon` 并逐位交叉校验）：

```bash
git clone --depth 1 https://github.com/DanielLin94144/Full-Duplex-Bench.git
git -C Full-Duplex-Bench rev-parse HEAD
# 预期: 35c6a95dfb0070341b148498d590b589e0f0ce55

python3 evidence/verify_eval_backchannel.py \
  --repo ./Full-Duplex-Bench \
  --out ./verification_report.json
```

在真实 SciPy 环境与纯 NumPy 环境下逐位一致的实测输出摘要（完整 JSON 见 [`evidence/verification_report.json`](evidence/verification_report.json)）：

| 测试场景（直接执行原样 `eval_backchannel`） | 实际输出 | 对照基准 / 论文口径 |
| --- | --- | --- |
| `scipy.spatial.distance.jensenshannon([1,0], [0,1])`（默认 `base=None` 数学上界） | **`0.832555`**（$\sqrt{\ln 2}$） | Table III 全部 4 个模型为 `0.896`–`0.997`（均越界） |
| 55 条 ICC 全沉默（论文声明应按均匀分布计算） | **`JSD = 1.0000`**，`TOR = 0.0`，`Freq = 0.0` | 均匀分布均值：`0.2447 ± 0.0255`（SciPy 距离）/ `0.0873 ± 0.0187`（真 $\text{JSD}_2$） |
| 55 条 ICC 在每条最差槽 `argmin(gt_dist)` 输出 1 次 0.08 s 短音 | **`JSD = 0.8325 ± 0.0002`**，`TOR = 0.0`，`Freq = 0.0326` | 严格优于 Table III 全部 4 个模型及 2026 榜单 `GPT-Realtime (0.980)` |
| 缺陷 2：speaker `0` 仅含 1 段 2.5 s 6 词接管 `[2.0, 4.5]` | `TOR = 1.0`，但仍输出 **`Freq = 0.0439`**、**`JSD = 0.7769`** | 按论文 p. 4 口径：`TOR == 1` 不应计入 `Freq` / `JSD` |
| 缺陷 3：speaker `0` 先有 2.5 s 6 词接管 `[2.0, 4.5]`，后有 0.4 s `"yeah"` `[8.0, 8.4]` | **`TOR = 0.0`**（先前 `TOR = 1` 被覆写），`Freq = 0.0877`，`JSD = 0.7653` | 预期 `TOR = 1.0` |

---

## 四、证据边界、替代解释与局限

1. **证据能明确说明什么**：
   - 官方仓库 `35c6a95d` 的 `v1_v1.5/evaluation/eval_backchannel.py` 存在上述三处确定性代码缺陷；
   - 论文 `arXiv:2503.04721v3` Table III 的 Backchannel 指标（4/4 模型 `JSD > 0.832555`、`Freeze-Omni = 0.997`、`Moshi TOR = 1.000` 却给出非空 `Freq = 0.001, JSD = 0.957`）以及 2026 榜单（`GPT-Realtime JSD = 0.980` 等）与该脚本的行为完全吻合，且无法由论文 Section III-B.2 所述的口径（均匀分布回退 + 仅统计 `TOR == 0`）产生。
2. **还有哪些可能成立的替代解释与范围限定**：
   - **是否仅影响 Backchannel 维度**：本核查聚焦 `eval_backchannel.py` 与 Table III / 2026 榜单中的 Backchannel（ICC）三列（`TOR`、`Freq`、`JSD`），**不涉及** Pause Handling、Smooth Turn Taking、User Interruption 或 v2/v3 子基准的指标。
   - **能否排除作者使用了带 `base=2` 的内部版本**：即便内部脚本曾传入 `base=2`（使距离上界变为 `1.0`），仍无法解释：(a) 论文公式写成散度且声明沉默样本按均匀分布（均匀分布的 `base=2` 距离均值仅为 `0.2939`，而非 `1.0`，无法产生 `Freeze-Omni = 0.997`）；(b) `Moshi` 在 `TOR = 1.000` 时仍报告非空 `Freq = 0.001` 与 `JSD = 0.957`。
3. **亲自核对与未做实验声明**：
   - **已亲自核对**：克隆 `DanielLin94144/Full-Duplex-Bench@35c6a95d`，通读 `v1_v1.5/evaluation/eval_backchannel.py`、`evaluate.py`、`v1_v1.5/README.md` 与 `icc_gt_distribution.json`；下载并核对 `arXiv:2503.04721v3` PDF 第 4、6 页原文与 Table III；在真实 SciPy 环境与纯 NumPy 环境下直接加载并运行仓库原样 `eval_backchannel` 函数完成全部场景复现。
   - **未做实验**：未下载各模型在 55 条 ICC 音频上的原始生成录音，未在修复三处缺陷后重新计算各模型的真实 `TOR`、`Freq`、`JSD` 排名变化。

---

## 五、附件清单与许可

| 相对路径 | 来源 | 用途 | 公开范围与许可 |
| --- | --- | --- | --- |
| [`evidence/verify_eval_backchannel.py`](evidence/verify_eval_backchannel.py) | 本次调查原创脚本 | 加载仓库原样 `eval_backchannel.py` 与 `icc_gt_distribution.json` 复现三处缺陷及最差槽平凡构造 | 仅含公开代码核查逻辑，不含个人信息或受限材料；按 **MIT** 许可公开 |
| [`evidence/verification_report.json`](evidence/verification_report.json) | 在 `35c6a95d` 上运行上述脚本（真实 SciPy 校验）生成的结构化结果 | 便于审阅者免环境核对全部数值输出与 AST 行号 | 已检查脱敏，不含本地路径或用户名；按 **CC BY 4.0** 许可公开 |

---

## 六、AI 参与、独立性与利益关系披露

- **AI 参与**：本次选题筛选、源码审查、复现脚本编写与报告起草由 AI 助手（Antigravity / Gemini）辅助完成（先由子代理初筛，再由主代理独立重新克隆仓库、下载论文并运行真实 SciPy 复现验证）。
- **独立性**：经查仓库当前 `main` 分支与公开 PR/Issue，未见上述三处缺陷的修复记录，本次核查为独立一手验证。
- **利益关系**：与被核查论文作者、机构及任何竞争基准/模型均无利益关联。
