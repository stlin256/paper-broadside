# MMAudio 公开的 Greatest Hits 起音评测脚本 `eval_onsets.py` 是否存在提前 `break` 遗漏漏检（反驳附录 C 对 F1 的断言）、3 倍时间窗口混淆及重写引入的波形归一化与悬空索引缺陷？

## 对象与版本

- **论文**：Ho Kei Cheng, Masato Ishii, Akio Hayakawa, Takashi Shibuya, Alexander Schwing, Yuki Mitsufuji, *MMAudio: Taming Multimodal Joint Training for High-Quality Video-to-Audio Synthesis*（CVPR 2025）
- **论文版本**：[arXiv:2412.15322v2](https://arxiv.org/abs/2412.15322v2)（2025-04-07；经与 [v1](https://arxiv.org/abs/2412.15322v1)（2024-12-19）LaTeX 源码比对，正文 **Table 2** 与 **Appendix C** 均为 `v2` 新增内容）
- **官方代码仓库与固定提交**：[hkchengrex/MMAudio](https://github.com/hkchengrex/MMAudio) @ [`974010a026c731054592d8f777218bd9d85a6c24`](https://github.com/hkchengrex/MMAudio/tree/974010a026c731054592d8f777218bd9d85a6c24)（2026-02-23，截至 2026-12-29 仍为 `main` 分支最新提交）；目标脚本 [`eval_onsets.py`](https://github.com/hkchengrex/MMAudio/blob/974010a026c731054592d8f777218bd9d85a6c24/eval_onsets.py) 由提交 [`6be48da6dc9ead0d3d37f5b545acee4c286d454f`](https://github.com/hkchengrex/MMAudio/commit/6be48da6dc9ead0d3d37f5b545acee4c286d454f)（2025-09-24，提交说明 *"Added our onset evaluation script on Greatest Hits"*）加入且此后未修改
- **上游参考脚本与论文**：[XYPB/CondFoleyGen](https://github.com/XYPB/CondFoleyGen) [`predict_onset.py`](https://github.com/XYPB/CondFoleyGen/blob/c565db7a7c84c32e8bf53d3a33c095803f6165b9/predict_onset.py) @ `c565db7a7c84c32e8bf53d3a33c095803f6165b9`（即论文引文 `[6]`，Du et al., CVPR 2023, [arXiv:2304.08490](https://arxiv.org/abs/2304.08490)；`eval_onsets.py` 第 1 行明确标注 `# Modified from https://github.com/XYPB/CondFoleyGen/blob/main/predict_onset.py`）
- **已有公开讨论检索**：检索 `hkchengrex/MMAudio` 全部 104 条公开 Issues/PRs 及 `XYPB/CondFoleyGen` 全部 13 条公开 Issues（截至 2026-12-29），均未见针对 `eval_onsets.py` 上述缺陷的公开报告
- **影响范围限定**：本核查**仅涉及论文 Table 2（p. 6）与 Appendix C（p. 14）中 Greatest Hits 数据集上的无模型（model-free）起音同步评测**；**不涉及**论文主表 Table 1（VGGSound 上的 $\text{FD}_{\text{PANNs}}$、$\text{FD}_{\text{VGG}}$、IS、IB-score、DeSync，由独立仓库 `hkchengrex/av-benchmark` 计算）、Table 3（AudioCaps 文本生音频）、Movie Gen Audio 评测或用户研究。

---

## 核心主张（可证伪表述）

在论文版本 `arXiv:2412.15322v2` 与官方仓库 `main`（commit `974010a`）公开代码 `eval_onsets.py` 条件下：

- **论文声称**：为消除基于模型的 DeSync 指标可能存在的偏差，论文在 Table 2（p. 6）与 Appendix C（p. 14）中补充了 Greatest Hits 测试集（244 段视频，前 8 秒）上的无模型起音同步评测，称 *"we extract onsets from the generated audio following [6] and compare them with the labeled sound events. We assess performance using accuracy, average precision (AP), and F1-score"*，并特别说明 *"Note that a high AP (not accuracy or F1) can be achieved by generating very few onsets (e.g., silent/noise), which is the case in Seeing&Hearing"*。所引论文 `[6]`（CondFoleyGen, `arXiv:2304.08490` Sec. 4.3 p. 7 & Appendix A.6 p. 14）明确规定起音匹配时间容差窗口为 **$\pm 0.1\text{ s}$**（依据 `mir_eval` 标准），其公开代码 `predict_onset.py` 亦以 `--delta` 默认值 `0.1` 秒作为匹配窗口、另以硬编码 `delta=0.3` 作为 `librosa.onset.onset_detect` 的峰值拾取阈值。
- **公开材料给出**：在官方公开的 [`eval_onsets.py`](https://github.com/hkchengrex/MMAudio/blob/974010a026c731054592d8f777218bd9d85a6c24/eval_onsets.py) 中存在**三类可确定性复现的实现缺陷**：
  1. **提前 `break` 丢弃剩余漏检（FN）且 `y_pred=0` 编码使静音获得 `AP = 1.0000`（直接反驳附录 C 对 F1 不受稀疏预测虚高影响的断言）**：
     - 匹配循环内 `L109–L110` 的 `if len(onsets_onuse) == 0: break`（继承自 CondFoleyGen `L103–L104`，但上游脚本未计算 F1，F1 与附录 C 断言均为 MMAudio 新增）会在所有预测起音均被匹配完毕后立即跳出 `for gt_onset in gt_times` 循环，将剩余全部未匹配真值起音（$\text{FN}_{\text{after}}$）从 `y_gt` 与 `y_pred` 中静默丢弃；当仅预测 1 个起音并命中 10 个真值中的第 1 个时（$\text{Acc}=0.1000$），脚本计算出的 **`F1 = 1.0000`**（无提前 `break` 时真实 $\text{F1} = 2/11 \approx 0.1818$，虚高 **5.50 倍**；单命中遍历第 1–10 位平均 F1 为 `0.4040`，虚高 **2.22 倍**）。
     - 同时，`L92–L94` 将未匹配真值编码为 `(y_gt=1, y_pred=0)` 并送入 `sklearn.metrics.average_precision_score`（继承自 CondFoleyGen `L87–L89, L109`）：对于**完全静音**（0 个预测起音、10 个真值起音），`y_gt` 全为 `1`、无任何负样本，`average_precision_score` 给出 **`AP = 1.0000`**（标准事件检测 AP 为 `0.0000`）；即使 0 命中 + 1 个误检（FP），脚本仍给出 **`AP = 10/11 = 0.9091`**（标准事件检测 AP 为 `0.0000`）。
  2. **将 `librosa` 峰值拾取阈值（`delta=0.3`）与时间匹配窗口（`delta=0.1`）混用为同一参数（窗口被静默放宽 3 倍）**：
     - `eval_onsets.py` 将命令行参数 `--delta` 的默认值设为 `0.3`（`L61`），既传入 `librosa.onset.onset_detect(..., delta=delta)` 作为无量纲峰值拾取偏移阈值（`L39`），又在 `L91` 直接作为秒级时间容差 `diff[idx] < delta * 22050` 使用，导致默认匹配窗口由 CondFoleyGen `[6]` 的 **$\pm 0.1\text{ s}$（2,205 采样点）** 静默放宽 3 倍至 **$\pm 0.3\text{ s}$（6,615 采样点，总跨度 0.6 秒）**，且无法通过命令行参数同时复现 `[6]` 的设定（若传 `--delta 0.1`，会同步把 `librosa` 峰值阈值压低至 `0.1`）。实测偏差 $+0.25\text{ s}$（250 ms）的 5 个预测起音在默认 `delta=0.3` 下被判为全中（`Acc=1.0, AP=1.0, F1=1.0`），而在 `[6]` 的 `0.1 s` 窗口下为全漏（`Acc=0.0, F1=0.0`）。
  3. **从 `CondFoleyGen/predict_onset.py` 改写时引入的两处代码回归**：
     - **遗漏 `np.abs(wav)`（`L40`）**：直接对带正负号的双极性波形做 min-max 归一化 `(wav - wav.min()) / (wav.max() - wav.min() + 1e-6)`，在对称双极性波形上将静音 `0.0` 映射到 **`0.5000`**、将强负向脉冲 `-1.0` 映射到 **`0.0000`**（甚至低于微弱正向纹波 `+0.1` 的 `0.5500`），破坏 `onset_nms`（`L19`）、候选选择（`L96`）及置信度排序（`L99–L100, L114`）。
     - **悬空数组索引 `onsets[idx]`（`L96`）**：`idx_in_window` 是针对动态缩减列表 `onsets_onuse` 计算的下标（`L91`），但 `L96` 错误地用该下标去索引未删减的原数组 `onsets[idx]`（上游 `predict_onset.py#L91` 正确写为 `onset2_onuse[idx]`）。一旦此前至少删除过 1 个已匹配起音，后续所有窗口内多候选比较均读取错位时间点的幅值，可触发错误的贪心匹配并级联抢占后续真值起音的候选（确定性用例下命中数由 `3/3` 降至 `2/3`，`Acc`/`F1` 由 `1.0000` 降至 `0.6667`，`AP` 由 `1.0000` 降至 `0.6389`）。
- **修正条件**：如果作者说明并公开生成 `arXiv:2412.15322v2` Table 2 所实际使用的另一份不含上述缺陷的脚本与逐样本评测日志，或者提供在修复上述三类缺陷（移除 `L109–L110` 提前 `break`、采用标准事件检测 AP、分离 `librosa` `delta=0.3` 与时间容差 `0.1 s`、恢复 `np.abs(wav)` 与 `onsets_onuse[idx]`）后于 Greatest Hits 244 条测试视频上重跑得到的 Table 2 修正数值，本条关于“Table 2 已报告数值受上述公开脚本缺陷影响”的判断范围将相应更新或收窄；但在 `main` 分支修复前，公开评测脚本 `eval_onsets.py` 本身的三类缺陷以及与附录 C 表述的矛盾依然成立。

---

## 一、论文与上游协议原文定位

1. **MMAudio 正文 Sec. 4.1 与 Table 2（`arXiv:2412.15322v2`, p. 6，`sec/04-expr.tex#L45-L73`）**：
   - 正文说明：*"To address any potential bias introduced by using the model-based DeSync metric, we additionally assess synchronization via model-free metrics on Greatest Hits [48] in Table 2, detailed in Appendix C."*
   - Table 2 报告数值（`Onset accuracy, average precision (AP), and F1-score on Greatest Hits, with DeSync on VGGSound for reference`）：

   | Method | Acc. $\uparrow$ | AP $\uparrow$ | F1 $\uparrow$ | DeSync (VGGSound) $\downarrow$ |
   | --- | --- | --- | --- | --- |
   | Frieren | 0.6949 | 0.7846 | 0.6550 | 0.851 |
   | V-AURA | 0.5852 | 0.8567 | 0.6441 | 0.654 |
   | FoleyCrafter | 0.4533 | 0.6939 | 0.4319 | 1.225 |
   | Seeing&Hearing | 0.1156 | 0.8342 | 0.1591 | 1.204 |
   | MMAudio-S-16kHz | **0.7637** | 0.9010 | **0.7928** | 0.483 |
   | MMAudio-S-44.1kHz | 0.7150 | **0.9097** | 0.7666 | 0.444 |
   | MMAudio-M-44.1kHz | 0.7226 | 0.9054 | 0.7620 | 0.443 |
   | MMAudio-L-44.1kHz | 0.7158 | 0.9064 | 0.7535 | **0.442** |

2. **MMAudio 附录 Appendix C（`arXiv:2412.15322v2`, p. 14，`sec/10-appendix.tex#L123-L135`）**：
   - *"Concretely, we use the Greatest Hits [48] test set (244 videos) which contains videos with distinct and labeled sound events (a drumstick hitting `<object>`). Notably, neither our models nor the baselines have been trained on this dataset. We test both our method and baselines (using available code) on each video's first 8 seconds (due to the models' constraints): we extract onsets from the generated audio following [6] and compare them with the labeled sound events. We assess performance using accuracy, average precision (AP), and F1-score. We provide the results in Table 2 and visualize the spectrograms in Figure A8. MMAudio achieves significantly better performance in these model-free metrics. **Note that a high AP (not accuracy or F1) can be achieved by generating very few onsets (e.g., silent/noise), which is the case in Seeing&Hearing.**"*
3. **所引上游论文 CondFoleyGen `[6]`（Du et al., CVPR 2023, `arXiv:2304.08490`）及官方代码 `XYPB/CondFoleyGen/predict_onset.py`**：
   - 论文 Sec. 4.3（p. 7）：*"A detection is correct if it lies within a **0.1-second** window of the ground truth."*
   - 论文 Appendix A.6（p. 14）：*"We chose **0.1 seconds** as the size of the detection window for the onset detection experiment following the standard value used for audio onset detection per `mir_eval` [46]"*。
   - 仓库 `README.md`（L268）：*"You may use `--delta` option the control the size of detection window when calculating the AP. The default value is **0.1s**."*

---

## 二、可核查的代码对照与机制分析

所有 MMAudio 代码行号均对应 [`hkchengrex/MMAudio@974010a/eval_onsets.py`](https://github.com/hkchengrex/MMAudio/blob/974010a026c731054592d8f777218bd9d85a6c24/eval_onsets.py)，上游对照行号均对应 [`XYPB/CondFoleyGen@c565db7/predict_onset.py`](https://github.com/XYPB/CondFoleyGen/blob/c565db7a7c84c32e8bf53d3a33c095803f6165b9/predict_onset.py)。

### 缺陷 1：提前 `break` 丢弃剩余漏检（使稀疏预测获得虚高 F1，反驳附录 C 断言）及 `y_pred=0` 编码导致静音获得 `AP = 1.0000`

- **代码位置**：[`eval_onsets.py#L86-L119`](https://github.com/hkchengrex/MMAudio/blob/974010a026c731054592d8f777218bd9d85a6c24/eval_onsets.py#L86-L119)
  ```python
  for gt_onset in gt_times:
      diff = [abs(pred_onset - gt_onset) for pred_onset in onsets_onuse]
      idx_in_window = [idx for idx in range(len(onsets_onuse)) if diff[idx] < delta * 22050]
      if len(idx_in_window) == 0:
          y_gt.append(1)
          y_pred.append(0)
      else:
          ...
          hit_cnt += 1
          y_gt.append(1)
          y_pred.append(conf)
          ...
          onsets_onuse.remove(onsets_onuse[match_idx])
          if len(onsets_onuse) == 0:
              break

  for o in onsets_onuse:
      y_gt.append(0)
      y_pred.append(np.max(wav_norm[o - conf_interval:o + conf_interval]))

  acc = hit_cnt / len(gt_times) if len(gt_times) != 0 else 0
  ap = average_precision_score(y_gt, y_pred)
  f1 = f1_score(y_gt, [1 if p > 0 else 0 for p in y_pred])
  ```
- **机制拆分（区分两种独立但叠加的失效模式）**：
  1. **提前 `break` 静默丢弃后续漏检（直接推翻附录 C 关于 F1 的断言）**：
     - 设真值起音数为 $N_{\text{gt}}$，预测起音数为 $N_{\text{pred}}$，命中数为 $H$。当某段音频满足 $\text{FP} = 0$ 且 $0 < H = N_{\text{pred}} < N_{\text{gt}}$（即“生成极少起音”且刚好命中较早的真值事件）时，最后一个预测起音在第 $k$ 个真值处被移除后，`len(onsets_onuse)` 立即归零，`L109–L110` 触发 `break`。
     - 排在最后一次命中之后的全部 $\text{FN}_{\text{after}}$ 个未匹配真值起音**从未被追加**到共享数组 `y_gt` 与 `y_pred` 中（导致传入 `average_precision_score` 与 `f1_score` 的样本均丢失了这些 FN）。
     - `acc` 在 `L117` 使用 `len(gt_times)` 作分母，不受 `break` 影响；但 `f1` 在 `L119` 仅根据截断后的 `y_gt`/`y_pred` 计算：
       $$\text{F1}_{\text{true}} = \frac{2H}{2H + \text{FN}_{\text{before}} + \text{FN}_{\text{after}}} = \frac{2H}{H + N_{\text{gt}}}, \qquad \text{F1}_{\text{bug}} = \frac{2H}{2H + \text{FN}_{\text{before}}}$$
     - 当 1 个预测起音命中 10 个真值中的第 1 个时（$\text{FN}_{\text{before}}=0, \text{FN}_{\text{after}}=9$），`Acc = 0.1000`，真实 F1 仅为 $2/11 = \mathbf{0.1818}$，而脚本返回 **`F1 = 1.0000`**（虚高 $+0.8182$，**5.50 倍**）。即使单次命中均匀随机落在第 1–10 个真值位置，脚本平均 F1 仍高达 **`0.4040`**（相对真实 `0.1818` 虚高 **2.22 倍**）。这直接反驳了附录 C（p. 14）关于“生成极少起音只能获得高 AP，而不能获得高 F1”的表述。
  2. **`y_pred = 0` 漏检编码使静音与零命中输出获得极高 AP**：
     - 当模型输出**完全静音**（$N_{\text{pred}}=0, N_{\text{gt}}=10$）时，虽然不触发 `break`，循环会构造 `y_gt = [1]*10`、`y_pred = [0]*10`。由于 `y_gt` 中不存在任何负样本（`0`），`sklearn.metrics.average_precision_score` 在阈值 `0` 处测得 $\text{Precision}=10/10=1.0$、$\text{Recall}=10/10=1.0$，返回 **`AP = 1.0000`**（而标准事件检测 AP 应为 `0.0000`）。
     - 即使模型 **0 命中且产生 1 个误检（FP）**（$H=0, \text{FP}=1, N_{\text{gt}}=10$），`y_gt = [1]*10 + [0]`、`y_pred = [0]*10 + [0.5]`，在阈值 `0` 处全部 10 个漏检真值被计为“召回”，`average_precision_score` 返回 **`10/11 = 0.9091`**（标准事件检测 AP 为 `0.0000`）。
     - 这意味着 Table 2 中 Seeing&Hearing 出现 `Acc = 0.1156, F1 = 0.1591` 却有 `AP = 0.8342` 并非 AP 指标本身的一般性质，而是 `y_pred = 0` 漏检编码叠加 `sklearn.metrics.average_precision_score` 的实现缺陷所致。
- **上游依赖归因**：`L92–L94`（`y_pred = 0`）与 `L109–L110`（提前 `break`）均继承自 `XYPB/CondFoleyGen/predict_onset.py#L87-L89,L103-L104`；但 CondFoleyGen 并未计算 `f1_score`（无 `L119`），MMAudio 新增了 `f1_score` 并在附录 C 中作出了关于 F1 免疫稀疏预测的明确论断。

### 缺陷 2：单一 `--delta` 参数混用峰值拾取阈值（`0.3`）与时间匹配容差窗口（`0.1 s`），窗口静默放宽 3 倍

- **代码对照**：

  | 位置与语义 | 上游 `CondFoleyGen/predict_onset.py` (`c565db7`) | `MMAudio/eval_onsets.py` (`974010a`) |
  | --- | --- | --- |
  | CLI 参数 `--delta` 默认值 | `L16`: `default=0.1`（匹配时间窗口，秒） | `L61`: `default=0.3`（与峰值阈值混用） |
  | `librosa.onset.onset_detect` 峰值阈值 | `L45–L47`: 硬编码 `delta=0.3`（无量纲幅值偏移） | `L39`: 传入 CLI `delta=delta`（默认 `0.3`） |
  | 真值-预测时间匹配容差 | `L86`: `diff[idx] < delta * 22050`（**$\pm 0.1\text{ s}$** = 2,205 采样点） | `L91`: `diff[idx] < delta * 22050`（默认 **$\pm 0.3\text{ s}$** = 6,615 采样点） |

- **机制与后果**：
  - `librosa.onset.onset_detect(..., delta=...)` 中的 `delta` 透传给 `librosa.util.peak_pick`，表示峰值高出局部均值的无量纲强度阈值；而 `diff[idx] < delta * 22050` 中的 `delta` 表示秒级时间同步容差。
  - `eval_onsets.py` 将二者绑定为同一变量且默认取 `0.3`，导致：(a) 默认运行时时间容差窗口达到 **$\pm 0.3\text{ s}$（总宽 0.6 秒）**，是所引论文 `[6]` 规定的 $\pm 0.1\text{ s}$ 的 **3 倍**；(b) 若调用者尝试传入 `--delta 0.1` 恢复 0.1 秒窗口，会同步将 `librosa` 的峰值拾取阈值从 `0.3` 降到 `0.1`，改变起音检测器本身行为——因此**无法通过任何命令行参数组合复现 CondFoleyGen `[6]` 的评测协议**。
  - 在 Greatest Hits 敲击视频中，0.6 秒跨度已远超人耳可明显感知的音画不同步阈值，确定性测试显示：全部整体偏移 $+0.25\text{ s}$（250 ms）的 5 个预测起音在默认 `delta=0.3` 下获得满分（`Acc = 1.0000, AP = 1.0000, F1 = 1.0000`），而在 `[6]` 的 `0.1 s` 窗口下实际 0 命中（`Acc = 0.0000, F1 = 0.0000`）。

### 缺陷 3：改写引入的两处回归——遗漏 `np.abs(wav)` 与悬空索引 `onsets[idx]`

1. **缺陷 3a：遗漏 `np.abs(wav)`（[`eval_onsets.py#L40`](https://github.com/hkchengrex/MMAudio/blob/974010a026c731054592d8f777218bd9d85a6c24/eval_onsets.py#L40)）**：
   - 上游 `CondFoleyGen/predict_onset.py#L72-L73` 先取绝对值 `wav2 = np.abs(wav2)` 再做 min-max 归一化；`eval_onsets.py#L40` 直接写为 `wav_norm = (wav - wav.min()) / (wav.max() - wav.min() + 1e-6)`。
   - 对于正负对称的双极性音频波形（如范围 `[-1.0, +1.0]`），静音 `0.0` 被映射到 **`0.5000`** 而非 `0.0000`，等能量的负向峰值 `-1.0` 被映射到 **`0.0000`**（甚至低于微弱正向纹波 `+0.1` 映射后的 `0.5500`）。若某起音的 $\pm 0.05\text{ s}$ 局部窗内仅含负向半波（例如 `-0.2` 至 `-1.0`），窗口最大置信度会被压低至 `0.4000`（加 `np.abs` 时应为 `1.0000`），从而扭曲 `onset_nms`（`L19`）、候选打分（`L96`）与 AP 排序置信度（`L99–L100, L114`）。
2. **缺陷 3b：悬空索引 `onsets[idx]`（[`eval_onsets.py#L96`](https://github.com/hkchengrex/MMAudio/blob/974010a026c731054592d8f777218bd9d85a6c24/eval_onsets.py#L96)）**：
   - 上游 `CondFoleyGen/predict_onset.py#L91` 写为 `conf_in_window = [wav2[onset2_onuse[idx]] for idx in idx_in_window]`；`eval_onsets.py#L96` 误改为 `conf_in_window = [wav_norm[onsets[idx]] for idx in idx_in_window]`。
   - `idx_in_window` 是相对可变列表 `onsets_onuse` 的下标，而 `onsets_onuse` 在每次命中后都会通过 `L108` 删除元素。只要此前已匹配并删除过至少 1 个预测起音，后续所有多候选窗口比较都会错读原始数组 `onsets` 中较早时间点的幅值。
   - 该错误与缺陷 2 叠加时尤易触发（更宽的 $\pm 0.3\text{ s}$ 窗口使多候选并存更频繁），但即使在标准的 `delta=0.1 s` 窗口下也独立可触发：如 `gt = [1.0, 2.0, 2.45]` s（或 `0.1 s` 窗口下 `[1.0, 2.0, 2.15]` s）、`pred = [1.0, 2.0, 2.25]` s（或 `[1.0, 2.0, 2.08]` s），第 1 个起音匹配并删除后，第 2 个真值处 `onsets[0], onsets[1]` 错读了原第 1、第 2 个起音的幅值 `[0.10, 0.90]`（而非当前候选 `[0.90, 0.20]`），导致贪心匹配错误消耗了本应匹配第 3 个真值的候选，最终命中数从 `3/3` 跌至 `2/3`（`Acc` 与 `F1` 从 `1.0000` 降至 `0.6667`，`AP` 从 `1.0000` 降至 `0.6389`）。
3. **次生实现观察**：`onset_nms`（[`eval_onsets.py#L30-L32`](https://github.com/hkchengrex/MMAudio/blob/974010a026c731054592d8f777218bd9d85a6c24/eval_onsets.py#L30-L32)，继承自 CondFoleyGen `L65–L67`）在遍历 `for o in onset_remain:` 期间原地执行 `onset_remain.remove(o)`，会跳过紧随被删元素之后的下一个元素；实测 `[1.00, 1.02, 1.04]` s（均在 `0.05 s` 抑制窗内）仅抑制了 `1.02 s` 而漏保留了 `1.04 s`。

---

## 三、第三方复现步骤

使用随附脚本 [`evidence/verify_mmaudio_onsets.py`](evidence/verify_mmaudio_onsets.py)（仅需 Python 3 标准库 + NumPy；若环境安装了 `scikit-learn` 则直接调用，否则自动启用与 `scikit-learn` 逐公式等价的纯 Python 实现，无需 GPU、`librosa` 或 Greatest Hits 数据集），可通过 Python `ast` 核查全部精确行号并直接提取运行 `eval_onsets.py` 中的原样逻辑：

```bash
git clone --depth 1 https://github.com/hkchengrex/MMAudio.git
git -C MMAudio rev-parse HEAD
# 预期: 974010a026c731054592d8f777218bd9d85a6c24

# 可选：同时下载上游 CondFoleyGen/predict_onset.py 做自动对照
curl -sL https://raw.githubusercontent.com/XYPB/CondFoleyGen/c565db7a7c84c32e8bf53d3a33c095803f6165b9/predict_onset.py \
  -o condfoleygen_predict_onset.py

python3 evidence/verify_mmaudio_onsets.py \
  --repo ./MMAudio \
  --condfoleygen ./condfoleygen_predict_onset.py \
  --out ./verification_report.json
```

关键确定性验证输出摘要（完整 JSON 见 [`evidence/verification_report.json`](evidence/verification_report.json)）：

| 核查用例 | `eval_onsets.py` (`974010a`) 原样运行输出 | 修复后 / 标准协议预期输出 |
| --- | --- | --- |
| 用例 1a：完全静音（0 预测 vs 10 真值） | `Acc=0.0000`, **`AP=1.0000`**, `F1=0.0000` | `Acc=0.0000`, 标准检测 `AP=0.0000`, `F1=0.0000` |
| 用例 1b：0 命中 + 1 误检（vs 10 真值） | `Acc=0.0000`, **`AP=0.9091`**, `F1=0.0000` | `Acc=0.0000`, 标准检测 `AP=0.0000`, `F1=0.0000` |
| 用例 1c：1 预测命中第 1/10 真值（0 误检） | `Acc=0.1000`, `AP=1.0000`, **`F1=1.0000`**（丢失 9 个 FN） | `Acc=0.1000`, 无 `break` **`F1=0.1818`**（标准检测 `AP=0.1000`） |
| 用例 1c 遍历：1 命中遍历第 1–10 真值均值 | 平均 **`F1=0.4040`**（虚高 **2.22×**） | 真实平均 **`F1=0.1818`** |
| 用例 2：5 个起音整体偏移 $+0.25\text{ s}$ | 默认 `delta=0.3`: **`Acc=1.0000, AP=1.0000, F1=1.0000`** | `[6]` `delta=0.1`: **`Acc=0.0000, F1=0.0000`**（标准检测 `AP=0.0000`） |
| 用例 3a：双极性波形归一化（静音 `0.0` / 负峰 `-1.0` / 正纹波 `+0.1`） | 分别映射为 `0.5000` / **`0.0000`** / `0.5500`（小正纹波反超强负峰） | 含 `np.abs` 映射为 `0.0000` / `1.0000` / `0.1000` |
| 用例 3b：先删 1 匹配后多候选竞争（`delta=0.3` 与 `0.1` 均同） | 悬空 `onsets[idx]`: 命中 `2/3`, `Acc=0.6667`, `AP=0.6389`, `F1=0.6667` | 修复 `onsets_onuse[idx]`: 命中 `3/3`, `Acc=1.0000`, `AP=1.0000`, `F1=1.0000` |
| 次生检查：`onset_nms` 对 `[1.00, 1.02, 1.04]` s 抑制 | 输出 `[1.00, 1.04]` s（`1.04 s` 漏抑制） | 应输出 `[1.00]` s |

---

## 四、证据边界、替代解释与局限

1. **证据能明确说明什么**：
   - 在官方仓库 `hkchengrex/MMAudio@974010a` 公开的 `eval_onsets.py` 中，上述三类实现缺陷均为确定性代码逻辑错误，任何第三方按该脚本复现或评测 Greatest Hits 起音同步指标时，都会面临：(a) 提前 `break` 导致稀疏预测 F1 虚高（直接与附录 C 原文断言冲突）；(b) `y_pred=0` 编码使静音获得 `AP=1.0000`；(c) 匹配窗口较所引 CondFoleyGen `[6]` 放宽 3 倍且与峰值拾取阈值耦合；(d) 波形归一化缺少 `np.abs` 与悬空索引 `onsets[idx]` 扭曲置信度与贪心匹配。
2. **还有哪些可能成立的替代解释（区分观察与猜测）**：
   - **提交时间晚于论文发布**：`eval_onsets.py` 于 2025-09-24 才合入仓库（晚于 `arXiv:2412.15322v2` 2025-04-07 约 5 个月）。虽然其提交说明为 *"Added our onset evaluation script on Greatest Hits"*，且 Table 2 中 Seeing&Hearing 的 `Acc=0.1156, AP=0.8342, F1=0.1591` 与 `eval_onsets.py` 中 `y_pred=0` 导致高 AP 的特征高度吻合，但仍不能完全排除作者在 2025-04 跑表时使用过另一版未公开脚本、随后在 2025-09 整理上传时才引入部分回归（例如 `np.abs` 遗漏或 `onsets[idx]` 笔误）的可能性。
   - **方法间相对排名未必反转**：由于 Table 2 中 MMAudio 与全部基线（Frieren、V-AURA、FoleyCrafter、Seeing&Hearing）应均由同一套脚本评测，且 MMAudio 在不受提前 `break` 影响的 `Acc`（0.7150–0.7637 vs 次优 Frieren 0.6949）及独立指标 VGGSound `DeSync`（0.442–0.483 vs 0.654–1.225）上仍保持领先，**本证据不能推出“修复上述缺陷后 MMAudio 在 Greatest Hits 上不再领先基线”**；真正受损的是 Table 2 中 `Acc`/`AP`/`F1` 的绝对数值有效性、与 `[6]` 协议的一致性以及附录 C 对 F1 鲁棒性的解释。
   - **与主实验（Table 1 / VGGSound）无关**：本核查明确不质疑论文在 VGGSound、AudioCaps、Movie Gen Audio 或用户研究中的结论。
3. **亲自核对与未做实验声明**：
   - **已亲自核对**：新鲜克隆 `hkchengrex/MMAudio@974010a` 并核查 `eval_onsets.py` 提交历史（`6be48da`）及全部 104 条 Issues/PRs；获取 `XYPB/CondFoleyGen@c565db7` 的 `predict_onset.py`、`README.md`、`arXiv:2304.08490` 原文及全部 13 条 Issues；下载并核对 `arXiv:2412.15322v1` 与 `v2` 的 LaTeX 源码及 `v2` PDF（确认 Table 2 与 Appendix C 精确页码、数值与引文编号 `[6]`、`[48]`）；通过 AST 抽取并执行 `eval_onsets.py` 原样逻辑生成确定性报告。
   - **未做实验**：未下载 Greatest Hits 244 条测试视频及标注文件，未在本地运行 MMAudio 或基线模型推理生成音频，因此**未量化**修复全部缺陷后 Table 2 各模型绝对指标的具体变化幅度。

---

## 五、附件清单与许可

| 相对路径 | 来源 | 用途 | 公开范围与许可 |
| --- | --- | --- | --- |
| [`evidence/verify_mmaudio_onsets.py`](evidence/verify_mmaudio_onsets.py) | 本次核查原创脚本 | 通过 AST 核验 `eval_onsets.py` 与上游 `predict_onset.py` 精确行号，并抽取原样逻辑运行全部确定性用例 | 仅含公开仓库代码核查与合成测试，不含个人信息或受限材料；按 **MIT** 许可公开 |
| [`evidence/verification_report.json`](evidence/verification_report.json) | 运行上述脚本在 `hkchengrex/MMAudio@974010a` 与 `XYPB/CondFoleyGen@c565db7` 上生成的结构化结果 | 便于审阅者免环境直接核对 AST 行号审计、原样执行指标与上游对照表 | 已脱敏检查，不含本地路径、用户名或密钥；按 **CC BY 4.0** 许可公开 |

---

## 六、AI 参与、独立性与利益关系披露

- **AI 参与**：本次代码通读、上游源码比对、LaTeX/PDF 定位、AST 复现脚本编写与报告起草由 AI 助手（Antigravity / Gemini）辅助完成，并经操作者亲自核对所有代码行号、论文原文、确定性输出与拟公开表述后决定是否提交。
- **独立性与上游关系**：缺陷 1 中的提前 `break` 与 `y_pred=0` 编码、以及次生观察 `onset_nms` 遍历删元素均共享上游依赖 `XYPB/CondFoleyGen/predict_onset.py@c565db7`（已明确标出共同来源）；MMAudio 新增的 `f1_score` 与附录 C 关于 F1 的断言、缺陷 2（`--delta=0.3` 混用导致窗口扩大 3 倍）及缺陷 3（遗漏 `np.abs(wav)` 与悬空索引 `onsets[idx]`）均为 `hkchengrex/MMAudio/eval_onsets.py` 独立引入。截至 2026-12-29，尚未在两仓库 Issues/PRs 或 Paper Broadside 登记库中发现相同记录。
- **利益关系**：与被核查论文作者、机构及任何竞争视频生音频模型均无利益关联。
