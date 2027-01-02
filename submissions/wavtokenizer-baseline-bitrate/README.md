# WavTokenizer（ICLR 2025）是否在 Tables 1–4、Table 12 与 Figure 1 中系统性高估了 DAC（+16.1%）与 SpeechTokenizer（+50.0%）的比特率及 token 速率，并在单量化器对比中颠倒了与 DAC 的比特率大小关系？

## 对象与版本

- **论文**：Shengpeng Ji, Ziyue Jiang, Wen Wang, Yifu Chen, Minghui Fang, Jialong Zuo, Qian Yang, Xize Cheng, Zehan Wang, Ruiqi Li, Ziang Zhang, Xiaoda Yang, Rongjie Huang, Yidi Jiang, Qian Chen, Siqi Zheng, Zhou Zhao, *WavTokenizer: an Efficient Acoustic Discrete Codec Tokenizer for Audio Language Modeling*（ICLR 2025 Poster，[OpenReview 讨论页](https://openreview.net/forum?id=yBlVlS2Fd9)）
- **论文版本**：[arXiv:2408.16532v3](https://arxiv.org/abs/2408.16532v3)（2025-02-25，截至 2026-12-29 为 arXiv 最新版本；作者在官方仓库 README 第 30 行注明 `2025.02.25` 更新即为 ICLR 2025 camera-ready 版本；经与 [v1](https://arxiv.org/abs/2408.16532v1)（2024-08-29）及 [v2](https://arxiv.org/abs/2408.16532v2)（2024-10-22）LaTeX 源码核对，下述 DAC、SpeechTokenizer 与 HiFi-Codec 表格标注在 v1–v3 三个版本中均一致存在）
- **官方代码仓库与固定提交**：
  - WavTokenizer：[jishengpeng/WavTokenizer](https://github.com/jishengpeng/WavTokenizer) @ [`5cf440d91ac420ca338f117b7003a77450d64730`](https://github.com/jishengpeng/WavTokenizer/tree/5cf440d91ac420ca338f117b7003a77450d64730)（2025-03-02）
  - 上游基线 DAC：[descriptinc/descript-audio-codec](https://github.com/descriptinc/descript-audio-codec) @ [`c7cfc5d2647e26471dc394f95846a0830e7bec34`](https://github.com/descriptinc/descript-audio-codec/tree/c7cfc5d2647e26471dc394f95846a0830e7bec34)（2023-07-20；原论文 [arXiv:2306.06546](https://arxiv.org/abs/2306.06546)）
  - 上游基线 SpeechTokenizer：[ZhangXInFD/SpeechTokenizer](https://github.com/ZhangXInFD/SpeechTokenizer) @ [`30c96fb32a9fc06a2258c98119e237def051e46c`](https://github.com/ZhangXInFD/SpeechTokenizer/tree/30c96fb32a9fc06a2258c98119e237def051e46c)（2024-06-09；原论文 [arXiv:2308.16692](https://arxiv.org/abs/2308.16692)），及官方 HuggingFace 权重配置 [`fnlp/SpeechTokenizer`](https://huggingface.co/fnlp/SpeechTokenizer/blob/main/speechtokenizer_hubert_avg/config.json) 与 [`fnlp/AnyGPT-speech-modules`](https://huggingface.co/fnlp/AnyGPT-speech-modules/blob/main/speechtokenizer/config.json)
  - 上游基线 HiFi-Codec：[yangdongchao/AcademiCodec](https://github.com/yangdongchao/AcademiCodec) @ [`b6ac134735f6079543db959a60eb77a7bab4277b`](https://github.com/yangdongchao/AcademiCodec/tree/b6ac134735f6079543db959a60eb77a7bab4277b)（2023-12-27；原论文 [arXiv:2305.02765](https://arxiv.org/abs/2305.02765)）
- **相关公开讨论与查重**：检索 `stlin256/paper-broadside` 登记库与全部历史 PR 无重复案件；检索 `jishengpeng/WavTokenizer` 全部 90 条公开 GitHub Issues，未见针对上述基线比特率 / token 速率标注错误的公开讨论或勘误。

---

## 核心主张（可证伪表述）

在论文版本 `arXiv:2408.16532v3` 与论文 Sec. 4.1（p. 7）明确声明使用各基线官方预训练权重的条件下：

- **争议范围声明（重要）**：**本条记录不质疑 WavTokenizer 自身或任何基线模型的声学重建与下游评测指标数值**（包括 UTMOS、PESQ、STOI、V/UV F1、MUSHRA、ARCH 分类准确率及 TTS CMOS / WER / SPK）。本条记录**仅针对**论文中报告的基线比特率（Bandwidth）、每秒 token 数（`token/s`）及由此导出的比特率对比表述。
- **论文声称**：
  - 在 Sec. 4.1（p. 7）声明所有基线均采用其官方仓库发布的权重（脚注分别指向 `facebookresearch/encodec`、`yangdongchao/AcademiCodec`、`gemelo-ai/vocos`、`ZhangXInFD/SpeechTokenizer` 与 `descriptinc/descript-audio-codec`）。
  - 在 Figure 1（p. 1，亦作为官方 GitHub 仓库首页图 `result.png`）、正文 Sec. 1/2/4.2、Tables 1–4（pp. 8–9）与 Appendix Table 12（p. 18）中，将 9 层 DAC 报告为 **100 Hz** 帧率（`Nq = 1, 4, 9` 分别对应 `1.0 kbps / 100 token/s`、`4.0 kbps / 400 token/s`、`9.0 kbps / 900 token/s`），并在单量化器（`Nq = 1`）高亮对比中将 WavTokenizer-75（`0.9 kbps / 75 token/s`）置于低于 DAC（`1.0 kbps / 100 token/s`）的比特率位置；同时在 Table 1 与 Figure 1 中将 SpeechTokenizer 报告为 **75 Hz** 帧率（`Nq = 4, 8` 分别对应 `3.0 kbps / 300 token/s`、`6.0 kbps / 600 token/s`）。
- **公开材料给出**：按官方配置文件与源码中的精确采样率、下采样步长与码本大小（$\text{Bitrate} = (\text{sr} / \text{hop}) \times N_q \times \log_2(\text{codebook\_size}) / 1000\ \text{kbps}$）复算，论文跨 Tables 1–4 与 Table 12 共有 **24 个表格行**（外加 Figure 1 与多处正文表述）存在可确定性核查的参数偏差：
  1. **DAC（44.1 kHz，9 码本官方默认权重）系统性高估 +16.10%**：官方 `conf/final/44khz.yml` 的帧率为 $44100 / (2 \times 4 \times 8 \times 8) = 44100 / 512 = \mathbf{86.1328\text{ Hz}}$，码本大小为 `1024`（10 bits/token），对应真实值为 `Nq = 1`: **86.13 token/s、0.8613 kbps**；`Nq = 4`: **344.53 token/s、3.4453 kbps**；`Nq = 9`: **775.20 token/s、7.7520 kbps**（DAC 原论文与 README 亦标为 ~8 kbps）。官方仓库中**不存在任何 100 Hz 帧率的 DAC 配置**（其余官方权重 24 kHz 与 16 kHz 分别为 75.0 Hz 与 50.0 Hz）。
  2. **单量化器（`Nq = 1`）比特率排序颠倒**：由于 WavTokenizer 使用 `4096` 码本（12 bits/token），WavTokenizer-75 的精确比特率为 $75 \times 12 / 1000 = \mathbf{0.900\text{ kbps}}$；而 DAC 44.1 kHz 单量化器（`1024` 码本，10 bits/token）的精确比特率为 $\mathbf{0.8613\text{ kbps}}$，实际上比 WavTokenizer-75 **低 0.0387 kbps（-4.30%）**。将 DAC 帧率由 86.13 Hz 高估为 100 Hz（`1.0 kbps`）直接反转了二者在 Table 1、Table 2 与 Figure 1 横轴上的比特率高低顺序（注：就每秒 token 数而言，WavTokenizer-75 的 75 token/s 仍低于 DAC 的 86.13 token/s，但缩减幅度为 12.93% 而非 100 vs 75 所暗示的 25.00%；WavTokenizer-40 的 0.480 kbps / 40 token/s 在比特率与 token 速率上均低于 DAC `Nq=1`）。
  3. **SpeechTokenizer（16 kHz）系统性高估 +50.00%**：官方 GitHub 配置 `config/spt_base_cfg.json` 及 HuggingFace 发布的全部两个官方权重配置（`speechtokenizer_hubert_avg` 与 `speechtokenizer_snake`）均为 `sample_rate = 16000`、`strides = [8, 5, 4, 2]`（总下采样率 320）、`codebook_size = 1024`（10 bits/token），真实帧率为 $16000 / 320 = \mathbf{50.0\text{ Hz}}$。对应 `Nq = 4` 为 **200 token/s、2.000 kbps**，`Nq = 8` 为 **400 token/s、4.000 kbps**，而论文 Table 1（全部 3 个数据集共 6 行）与 Figure 1 均报告为 `3.0 kbps / 300 token/s` 与 `6.0 kbps / 600 token/s`（高估 +50.00%）。
  4. **HiFi-Codec 在 Table 1 `LibriTTS test-clean` 的 `3.0 kbps` / `4.0 kbps` 标签对调**：Table 1 `LibriTTS test-clean` 第 330–331 行分别将 `3.0kbps` 与 `400 token/s` 配对（UTMOS `3.7529`）、将 `4.0kbps` 与 `300 token/s` 配对（UTMOS `3.9035`），违反 HiFi-Codec 10-bit 码本的恒等式（`300 token/s = 3.0 kbps`、`400 token/s = 4.0 kbps`），且与同表 `test-other` / `LJSpeech` 以及 Figure 1 中 `3.9035` 落在 `(3 kbps, 300 token/s)`、`3.7529` 落在 `(4 kbps, 400 token/s)` 的坐标直接冲突。
- **修正条件**：如果作者说明论文实际评测并非使用官方 44.1 kHz DAC 与官方 16 kHz SpeechTokenizer 权重，而是使用了公开可核验的 100 Hz DAC 与 75 Hz SpeechTokenizer 自训/改版权重并提供对应配置与校验记录，则相应基线的比特率高估判断将按实际权重配置修正；但 Table 1 `LibriTTS test-clean` 中 HiFi-Codec 同一行 `Bandwidth` 与 `token/s` 的自相矛盾及与 Figure 1 的冲突仍构成确定性排版勘误项。

---

## 一、论文原文定位

以下页码对应 `arXiv:2408.16532v3` 编译 PDF，行号对应官方 arXiv LaTeX 源码包中的 `iclr2025_conference.tex`（共 1,077 行）：

1. **Sec. 4.1 "Baselines"（p. 7，`L308–L309`）**：
   - 原文：*"To ensure fair comparisons, we employ the official weights provided by Encodec, HiFi-Codec, Vocos, SpeechTokenizer, and DAC frameworks."* 脚注直接给出上述五个官方 GitHub 仓库链接。
2. **Figure 1（p. 1，`wavtokenizer_figure_utmos.pdf`，`L125–L132`；亦为官方仓库 [`result.png`](https://github.com/jishengpeng/WavTokenizer/blob/5cf440d91ac420ca338f117b7003a77450d64730/result.png)）**：
   - 横轴为 `Kbps`，纵轴为 `LibriTTS test-clean` 上的 `UTMOS`，圆圈面积与文字标注为 `token/s`。
   - 蓝色 DAC 圆圈绘于 `1 kbps (100 token/s)`、`4 kbps (400 token/s)`、`9 kbps (900 token/s)`；单量化器 DAC 位于 WavTokenizer `75 token/s`（`0.90 kbps`）红星**右侧**。
   - 青色 SpeechTokenizer 圆圈绘于 `3 kbps (300 token/s)` 与 `6 kbps (600 token/s)`。
   - 绿色 HiFi-Codec 圆圈将 UTMOS `3.9035` 绘于 `(3 kbps, 300 token/s)`、将 `3.7529` 绘于 `(4 kbps, 400 token/s)`。
3. **正文文字表述**：
   - **Sec. 1（p. 2，`L152`）**：*"Additionally, high temporal dimensions of codecs, such as DAC's requirement of 900 tokens per second..."*
   - **Sec. 2（p. 4，`L199`）**：*"In contrast, for one second of speech, DAC requires 900 tokens, with 9 quantizers."*
   - **Sec. 3（p. 4，`L205`）**：注明 WavTokenizer 40 token/s 的精确比特率为 `0.48 kpbs`（Table 1 中保留一位小数记作 `0.5kbps`）。
   - **Sec. 4.2（p. 8，`L393, L395`）**：*"WavTokenizer at 0.9 kbps surpassing the current SOTA DAC model at 9 kbps on all test sets"*、*"WavTokenizer with 40 and 75 tokens remarkably outperforms DAC with 100 tokens across all metrics"*、*"WavTokenizer at 0.9 kbps outperforms the SOTA DAC model at 9 kbps in reconstruction quality on the speech, music, and audio domains"*。
   - **Appendix I（p. 18，`L1008`）**：*"the TTS model trained on WavTokenizer (0.9kbps) yields substantially lower WER than the TTS model trained on SOTA acoustic codec model DAC (9.0kbps)"*。
   - **LaTeX 源码内被注释的 Rebuttal 附录（`L1031` 与 `L931`）**：`L1031` 明确写道 `In Section~\ref{subsec:main_results}, we primarily compare WavTokenizer against a 9-layer 44.1kHz DAC, which we consider to be one of the most widely adopted and effective acoustic codec models that are publicly available.`，直接印证论文所测基线即为官方 9 层 44.1 kHz DAC（且 `L931` 被注释的 Codec-Superb 表格中将 DAC 标为 `8` kbps）。
4. **受影响的 5 张主文与附录表格（共 24 行）**：
   - **Table 1（p. 8，`L314–L389`）**：LibriTTS `test-clean`、`test-other`、`LJSpeech` 三个数据集共含 **9 行 DAC**（`L324, L329, L337, L347, L352, L359, L367, L373, L380`）、**6 行 SpeechTokenizer**（`L327, L335, L350, L357, L370, L378`）以及 **2 行 HiFi-Codec 标签对调**（`test-clean` `L330–L331`，其下方 `L332` 还留有注释行 `% HiFi-Codec &3.0kbps &4 & 300 &3.7529 ...`），合计 17 行。
   - **Table 2（p. 9，MUSHRA 主观评测，`L418–L436`）**：**2 行 DAC**（`L427`: `9.0kpbs / Nq=9 / 900`；`L430`: `1.0kbps / Nq=1 / 100`）。
   - **Table 3（p. 9，ARCH 语义分类，`L533–L556`）**：**3 行 DAC**（`L543`: `Nq=9 / 900`；`L545`: `Nq=4 / 400`；`L550`: `Nq=1 / 100`）。
   - **Table 4（p. 9，下游 TTS 主观 CMOS，`L619–L634`）**：**1 行 DAC**（`L628`: `9.0kbps / Nq=9`）。
   - **Table 12（p. 18，Appendix I 下游 TTS WER/SPK，`L1010–L1025`）**：**1 行 DAC**（`L1019`: `9.0kbps / Nq=9`）。

---

## 二、可核查的配置与计算观察

对于任意固定帧率的多层（或单层）离散声学编解码器，其每秒 token 速率与无熵编码标称比特率由采样率 $f_s$、编码器总下采样倍率 $H = \prod_i r_i$、使用量化器层数 $N_q$ 以及每层码本大小 $V$ 唯一确定：

$$\text{Frame Rate} = \frac{f_s}{H}\ (\text{Hz}), \qquad \text{token/s} = N_q \cdot \frac{f_s}{H}, \qquad \text{Bitrate} = \frac{N_q \cdot (f_s / H) \cdot \log_2(V)}{1000}\ (\text{kbps})$$

### 1. DAC（`descriptinc/descript-audio-codec` @ `c7cfc5d`）

- **代码与配置定位**：
  - [`conf/final/44khz.yml#L2-L10`](https://github.com/descriptinc/descript-audio-codec/blob/c7cfc5d2647e26471dc394f95846a0830e7bec34/conf/final/44khz.yml#L2-L10)：`DAC.sample_rate: 44100`（L2）、`DAC.encoder_rates: [2, 4, 8, 8]`（L4）、`DAC.n_codebooks: 9`（L9）、`DAC.codebook_size: 1024`（L10）。
  - [`dac/model/dac.py#L151-L174`](https://github.com/descriptinc/descript-audio-codec/blob/c7cfc5d2647e26471dc394f95846a0830e7bec34/dac/model/dac.py#L151-L174)：`self.hop_length = np.prod(encoder_rates)`（L174），即 $2 \times 4 \times 8 \times 8 = 512$。
  - [`dac/utils/__init__.py#L11-L16`](https://github.com/descriptinc/descript-audio-codec/blob/c7cfc5d2647e26471dc394f95846a0830e7bec34/dac/utils/__init__.py#L11-L16) 与 [`#L112-L116`](https://github.com/descriptinc/descript-audio-codec/blob/c7cfc5d2647e26471dc394f95846a0830e7bec34/dac/utils/__init__.py#L112-L116)：默认下载与加载 `model_type="44khz", model_bitrate="8kbps"`（亦即唯一为 9 层码本的官方模型）。
  - [`README.md#L12`](https://github.com/descriptinc/descript-audio-codec/blob/c7cfc5d2647e26471dc394f95846a0830e7bec34/README.md#L12) 与原论文 `arXiv:2306.06546` Table 1 均明示：44.1 kHz、下采样 512、帧率 **86 Hz**、9 个 10-bit 码本、目标比特率 **8 kbps**（精确值 7.752 kbps）。
  - **其余官方 DAC 权重核对**：[`conf/final/44khz-16kbps.yml`](https://github.com/descriptinc/descript-audio-codec/blob/c7cfc5d2647e26471dc394f95846a0830e7bec34/conf/final/44khz-16kbps.yml)（86.13 Hz，18 码本）、[`conf/final/24khz.yml`](https://github.com/descriptinc/descript-audio-codec/blob/c7cfc5d2647e26471dc394f95846a0830e7bec34/conf/final/24khz.yml)（$24000 / 320 = 75.0\text{ Hz}$，32 码本）、[`conf/final/16khz.yml`](https://github.com/descriptinc/descript-audio-codec/blob/c7cfc5d2647e26471dc394f95846a0830e7bec34/conf/final/16khz.yml)（$16000 / 320 = 50.0\text{ Hz}$，12 码本）。**官方仓库不存在任何 100 Hz 的 DAC 配置**；且若取 24 kHz 或 16 kHz DAC，其对应比特率还会进一步低于 44.1 kHz 版本。

| 模型与配置 | $N_q$ | 论文报告 `token/s` | 官方真实 `token/s` | 论文报告比特率 | 官方真实比特率 | 相对高估幅度 | 论文出现位置 |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | --- |
| DAC 44.1 kHz | 1 | `100` | `86.13` | `1.0 kbps` | **`0.8613 kbps`** | **+16.10%** | Fig. 1, Tables 1–3 |
| DAC 44.1 kHz | 4 | `400` | `344.53` | `4.0 kbps` | **`3.4453 kbps`** | **+16.10%** | Fig. 1, Tables 1, 3 |
| DAC 44.1 kHz | 9 | `900` | `775.20` | `9.0 kbps` | **`7.7520 kbps`** | **+16.10%** | Fig. 1, Tables 1–4, 12, Sec. 1/2/4.2/App. I |

- **单量化器（`Nq = 1`）比特率对比反转**：
  - 经核对 WavTokenizer 官方配置 [`wavtokenizer_smalldata_frame75_3s_nq1_code4096_dim512_kmeans200_attn.yaml#L23,L45-L47`](https://github.com/jishengpeng/WavTokenizer/blob/5cf440d91ac420ca338f117b7003a77450d64730/configs/wavtokenizer_smalldata_frame75_3s_nq1_code4096_dim512_kmeans200_attn.yaml#L23)（`sample_rate=24000`, `dowmsamples=[8,5,4,2]`, `num_quantizers=1`, `vq_bins=4096`），WavTokenizer-75 为 75 Hz × 12 bits = **`0.9000 kbps`**；而 DAC 44.1 kHz `Nq=1` 为 86.1328 Hz × 10 bits = **`0.8613 kbps`**。
  - 在真实配置下，**DAC `Nq = 1` 的比特率比 WavTokenizer-75 低 0.0387 kbps（-4.30%）**，而非论文中呈现的“DAC 1.0 kbps 高于 WavTokenizer-75 的 0.9 kbps（+11.11%）”。
  - 公平说明：在 **token 速率**维度上，WavTokenizer-75（`75 token/s`）仍低于 DAC 44.1 kHz `Nq = 1`（`86.13 token/s`，减少 12.93%，而非 100 vs 75 暗示的 25.00%）；且 WavTokenizer-40（[`frame40` YAML](https://github.com/jishengpeng/WavTokenizer/blob/5cf440d91ac420ca338f117b7003a77450d64730/configs/wavtokenizer_smalldata_frame40_3s_nq1_code4096_dim512_kmeans200_attn.yaml#L23)，`40 token/s` × 12 bits = `0.4800 kbps`）在比特率与 token 速率上均低于 DAC `Nq = 1`。

### 2. SpeechTokenizer（`ZhangXInFD/SpeechTokenizer` @ `30c96fb` 与官方 HuggingFace 配置）

- **代码与配置定位**：
  - GitHub 仓库 [`config/spt_base_cfg.json#L3,L12-L13,L36`](https://github.com/ZhangXInFD/SpeechTokenizer/blob/30c96fb32a9fc06a2258c98119e237def051e46c/config/spt_base_cfg.json#L3)：`strides: [8, 5, 4, 2]`（L3）、`codebook_size: 1024`（L12）、`n_q: 8`（L13）、`sample_rate: 16000`（L36）。
  - GitHub 模型定义 [`speechtokenizer/model.py#L34-L36`](https://github.com/ZhangXInFD/SpeechTokenizer/blob/30c96fb32a9fc06a2258c98119e237def051e46c/speechtokenizer/model.py#L34-L36)：`self.downsample_rate = np.prod(config.get('strides'))`（即 $8 \times 5 \times 4 \times 2 = 320$）。
  - 官方 README 模型列表（[`README.md#L62-L66`](https://github.com/ZhangXInFD/SpeechTokenizer/blob/30c96fb32a9fc06a2258c98119e237def051e46c/README.md#L62-L66)）所列全部两个官方权重——[`fnlp/SpeechTokenizer/speechtokenizer_hubert_avg/config.json`](https://huggingface.co/fnlp/SpeechTokenizer/blob/main/speechtokenizer_hubert_avg/config.json)（ELU）与 [`fnlp/AnyGPT-speech-modules/speechtokenizer/config.json`](https://huggingface.co/fnlp/AnyGPT-speech-modules/blob/main/speechtokenizer/config.json)（Snake）——均配置为 `sample_rate: 16000`、`strides: [8, 5, 4, 2]`、`codebook_size: 1024`、`n_q: 8`，帧率严格为 $16000 / 320 = \mathbf{50.0\text{ Hz}}$（亦与原论文 `arXiv:2308.16692` Sec. 4.1 及 Appendix 一致）。

| 模型与配置 | $N_q$ | 论文报告 `token/s` | 官方真实 `token/s` | 论文报告比特率 | 官方真实比特率 | 相对高估幅度 | 论文出现位置 |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | --- |
| SpeechTokenizer 16 kHz | 4 | `300` | `200` | `3.0 kbps` | **`2.000 kbps`** | **+50.00%** | Fig. 1, Table 1（3 数据集） |
| SpeechTokenizer 16 kHz | 8 | `600` | `400` | `6.0 kbps` | **`4.000 kbps`** | **+50.00%** | Fig. 1, Table 1（3 数据集） |

### 3. HiFi-Codec（`yangdongchao/AcademiCodec` @ `b6ac134`）在 Table 1 中的 `3.0 kbps` / `4.0 kbps` 对调

- **官方配置定位**：
  - [`egs/HiFi-Codec-24k-320d/config_24k_320d.json#L11,L24,L26-L27`](https://github.com/yangdongchao/AcademiCodec/blob/b6ac134735f6079543db959a60eb77a7bab4277b/egs/HiFi-Codec-24k-320d/config_24k_320d.json#L11) 与 [`academicodec/models/hificodec/models.py#L460-L461`](https://github.com/yangdongchao/AcademiCodec/blob/b6ac134735f6079543db959a60eb77a7bab4277b/academicodec/models/hificodec/models.py#L460-L461)：`24000 / 320 = 75 Hz`，`n_code_groups = 2 × residul_layer = 2 → Nq = 4`，`n_codes = 1024`（10 bits）$\Rightarrow$ **`300 token/s`、`3.000 kbps`**。
  - [`egs/HiFi-Codec-24k-240d/config_24k_240d.json#L11,L24,L26-L27`](https://github.com/yangdongchao/AcademiCodec/blob/b6ac134735f6079543db959a60eb77a7bab4277b/egs/HiFi-Codec-24k-240d/config_24k_240d.json#L11)：`24000 / 240 = 100 Hz`，`Nq = 4`，`10 bits` $\Rightarrow$ **`400 token/s`、`4.000 kbps`**。
- **Table 1 内部矛盾与跨图对照**：
  - 在 `iclr2025_conference.tex` `L330–L331`（Table 1 `LibriTTS test-clean`）：
    - `L330`: `HiFi-Codec | 3.0kbps | Nq=4 | 400 token/s | UTMOS 3.7529 | PESQ 2.9611 | STOI 0.9405 | V/UV F1 0.9617`
    - `L331`: `HiFi-Codec | 4.0kbps | Nq=4 | 300 token/s | UTMOS 3.9035 | PESQ 3.0116 | STOI 0.9446 | V/UV F1 0.9576`
  - 对于 10-bit 码本，`400 token/s` 恒等于 `4.0 kbps`、`300 token/s` 恒等于 `3.0 kbps`，这两行的 `Bandwidth` 与 `token/s` 自相矛盾。而在同表 `test-other`（`L353–L354`）与 `LJSpeech`（`L374–L375`）中，`4.0kbps` 均正确对应 `400 token/s`、`3.0kbps` 正确对应 `300 token/s`；在 Figure 1 中，`3.9035` 绘于 `(3 kbps, 300 token/s)`、`3.7529` 绘于 `(4 kbps, 400 token/s)`，印证 Table 1 `test-clean` 这两行的 `3.0kbps` / `4.0kbps` 文本标签被对调。

### 4. 对照核查（报告准确的其余条目）

经同等口径核对，论文中 **EnCodec（24 kHz，75 Hz，10 bits）**（`1.5/3.0/6.0 kbps` 对应 `150/300/600 token/s`）、**Vocos（基于 24 kHz EnCodec tokens）**（`3.0/6.0 kbps` 对应 `300/600 token/s`）以及 **WavTokenizer 自身**（`40 token/s × 12 bits = 0.480 kbps`，表中四舍五入为 `0.5 kbps`；`75 token/s × 12 bits = 0.900 kbps`，记为 `0.9 kbps`）均与官方配置一致。

---

## 三、第三方复现步骤

使用随附脚本 [`evidence/verify_wavtokenizer_bitrates.py`](evidence/verify_wavtokenizer_bitrates.py) 仅需 **Python 3 标准库**（无需 GPU、PyTorch 或 PyYAML），即可在数秒内完成全部上游官方配置与论文 LaTeX 源码的逐行核验：

```bash
git clone --depth 1 https://github.com/descriptinc/descript-audio-codec.git
git clone --depth 1 https://github.com/ZhangXInFD/SpeechTokenizer.git
git clone --depth 1 https://github.com/yangdongchao/AcademiCodec.git
git clone --depth 1 https://github.com/jishengpeng/WavTokenizer.git

# 验证固定提交 SHA：
# descript-audio-codec: c7cfc5d2647e26471dc394f95846a0830e7bec34
# SpeechTokenizer:      30c96fb32a9fc06a2258c98119e237def051e46c
# AcademiCodec:         b6ac134735f6079543db959a60eb77a7bab4277b
# WavTokenizer:         5cf440d91ac420ca338f117b7003a77450d64730

# 下载 SpeechTokenizer 官方 HuggingFace 配置文件与 arXiv:2408.16532v3 LaTeX 源码：
curl -sL https://huggingface.co/fnlp/SpeechTokenizer/raw/main/speechtokenizer_hubert_avg/config.json \
  -o hf_spt_hubert_avg_config.json
curl -sL https://huggingface.co/fnlp/AnyGPT-speech-modules/raw/main/speechtokenizer/config.json \
  -o hf_spt_snake_config.json
curl -sL https://arxiv.org/e-print/2408.16532v3 -o 2408.16532v3.tar.gz
mkdir -p arxiv_src && tar -xf 2408.16532v3.tar.gz -C arxiv_src

# 运行核验脚本（若仅核查 DAC 与 SpeechTokenizer 官方配置，只需传入 --dac-repo 与 --spt-repo）：
python3 evidence/verify_wavtokenizer_bitrates.py \
  --dac-repo ./descript-audio-codec \
  --spt-repo ./SpeechTokenizer \
  --hf-spt-config ./hf_spt_hubert_avg_config.json \
  --hf-spt-snake-config ./hf_spt_snake_config.json \
  --academicodec-repo ./AcademiCodec \
  --wavtokenizer-repo ./WavTokenizer \
  --wavtokenizer-tex ./arxiv_src/iclr2025_conference.tex \
  --out ./verification_report.json
```

关键复现输出摘要（完整结构化输出见 [`evidence/verification_report.json`](evidence/verification_report.json)）：

| 核查项 | 脚本复算结果 | 论文报告值 | 结论 |
| --- | --- | --- | --- |
| DAC 44.1 kHz 帧率 / 是否存在 100 Hz 官方配置 | `86.1328 Hz` / `False` | `100 Hz` | 全部 4 个官方 DAC 配置均 $< 100\text{ Hz}$ |
| DAC `Nq = 1 / 4 / 9` 真实值 | `0.8613 / 3.4453 / 7.7520 kbps`（`86.13 / 344.53 / 775.20 tok/s`） | `1.0 / 4.0 / 9.0 kbps`（`100 / 400 / 900 tok/s`） | 系统性高估 **+16.10%**（跨 Tables 1–4, 12 共 16 行） |
| 单量化器 `Nq = 1` 比特率对比 | DAC `0.8613 kbps` < WavTokenizer-75 `0.9000 kbps`（`-4.30%`） | DAC `1.0 kbps` > WavTokenizer-75 `0.9 kbps` | **比特率高低顺序反转** |
| SpeechTokenizer 帧率（GitHub + 2 个 HF 配置） | 全部 `50.0000 Hz` | `75 Hz` | 全部 3 份官方配置一致为 16 kHz / 320 = 50 Hz |
| SpeechTokenizer `Nq = 4 / 8` 真实值 | `2.000 / 4.000 kbps`（`200 / 400 tok/s`） | `3.0 / 6.0 kbps`（`300 / 600 tok/s`） | 系统性高估 **+50.00%**（Table 1 共 6 行） |
| HiFi-Codec Table 1（6 行）一致检查 | `test-clean` 2 行不满足 `bw = tok/s × 0.01` | `3.0kbps ↔ 400`、`4.0kbps ↔ 300` | 与 10-bit 码本及 Fig. 1 冲突（`L330–L331`） |

---

## 四、证据边界、替代解释与局限

1. **证据能明确说明什么**：
   - 在 `arXiv:2408.16532v3` 与官方声明“使用基线官方权重”的前提下，DAC（44.1 kHz）的帧率/token 速率/比特率被高估 +16.10%，SpeechTokenizer（16 kHz）被高估 +50.00%，HiFi-Codec 在 Table 1 `test-clean` 的 `3.0/4.0 kbps` 标签与 `token/s` 对调，累计影响 5 张表格共 24 行、首页 Figure 1 及多处正文比较陈述；其中单量化器 DAC（0.8613 kbps）与 WavTokenizer-75（0.9000 kbps）的真实比特率大小关系与论文呈现相反。
2. **区分观察与推测（可能的成因与替代解释）**：
   - **非恶意笔误与参数套用（最合理的成因假设）**：
     - 对 SpeechTokenizer，其下采样倍率（320）与码本数（8 × 1024）与 24 kHz EnCodec 完全相同，作者在制表时很可能误将 EnCodec 的 24 kHz 帧率（75 Hz → 3.0/6.0 kbps）直接套用到了实际采样率为 16 kHz（50 Hz → 2.0/4.0 kbps）的 SpeechTokenizer 上。
     - 对 DAC，作者在制表时可能误将 86.13 Hz 粗略视作 100 Hz 以便按 `Nq × 1.0 kbps` 计算（尽管 DAC 原论文与仓库首页已明确写出 86 Hz 与 8 kbps，且 WavTokenizer 自身被注释的 `L931` 表格也曾将 DAC 记为 `8` kbps）。
     - 对 HiFi-Codec `test-clean` 的两行，鉴于同表另外两个数据集及 Figure 1 均未对调且源码 `L332` 留有编辑痕迹，更像是手工修改 LaTeX 表格时的录入失误。
   - **关于声学质量结论的影响边界**：即便更正上述基线比特率后，WavTokenizer-75（`0.90 kbps / 75 token/s`）在单量化器下取得的高 UTMOS（`4.0486` vs DAC `Nq=1` 的 `1.4940`）以及 WavTokenizer-40（`0.48 kbps / 40 token/s`，UTMOS `3.6016`）的极低比特率优势**依然客观存在**；本条观察不影响“WavTokenizer 单量化器声学重建表现优于 DAC 单量化器”的定性质量结论，但修正了精确的比特率/压缩倍率对比、单量化器比特率高低排序，以及 SpeechTokenizer 在 `2.0 / 4.0 kbps`（而非 `3.0 / 6.0 kbps`）档位上的位置。
   - **替代解释**：若作者实际评测了未公开的 100 Hz 重训 DAC 或 24 kHz 重训 SpeechTokenizer，则需补充相应权重与说明（但该解释与论文 Sec. 4.1 明确声称使用官方权重、以及源码 `L1031` 注明使用 `9-layer 44.1kHz DAC` 存在冲突）。
3. **亲自核对与未做实验声明**：
   - **已亲自核对**：下载并通读 `arXiv:2408.16532v3` 完整 PDF 与 1,077 行 `iclr2025_conference.tex`（含 Figure 1 矢量图 `wavtokenizer_figure_utmos.pdf`），并与 `v1`/`v2` LaTeX 源码比对；克隆并核查 `descriptinc/descript-audio-codec@c7cfc5d`、`ZhangXInFD/SpeechTokenizer@30c96fb`、`yangdongchao/AcademiCodec@b6ac134` 与 `jishengpeng/WavTokenizer@5cf440d` 的配置文件与核心源码；拉取验证 SpeechTokenizer 两个官方 HuggingFace `config.json`；核对 DAC（`arXiv:2306.06546`）与 SpeechTokenizer（`arXiv:2308.16692`）原论文参数；检索 `jishengpeng/WavTokenizer` 全部 90 条公开 Issues。
   - **未做实验与访问局限**：未下载音频数据集或预训练权重重新推理 UTMOS / PESQ / STOI / MUSHRA / ARCH / TTS 指标（因此不对任何声学或下游质量评分提出异议）；OpenReview 会议版 PDF 下载接口在当前环境下返回 HTTP 403，未能直接逐页比对 OpenReview 托管 PDF，但官方仓库 README 明确标注 `2025.02.25` 的 `arXiv:2408.16532v3` 即为 ICLR 2025 camera-ready 版本。

---

## 五、附件清单与许可

| 相对路径 | 来源 | 用途 | 公开范围与许可 |
| --- | --- | --- | --- |
| [`evidence/verify_wavtokenizer_bitrates.py`](evidence/verify_wavtokenizer_bitrates.py) | 本次调查原创脚本 | 纯 Python 3 标准库解析 DAC / SpeechTokenizer / HiFi-Codec / WavTokenizer 官方配置与 `iclr2025_conference.tex`，复算帧率、token 速率、比特率偏差及单量化器排序反转 | 仅含公开仓库与论文核查逻辑，不含个人信息或受限材料；按 **MIT** 许可公开 |
| [`evidence/verification_report.json`](evidence/verification_report.json) | 运行上述脚本在固定提交官方仓库、HF 配置与 `arXiv:2408.16532v3` LaTeX 上生成的结构化结果 | 便于审阅者免环境直接核对全部提交 SHA、配置行号、24 行受影响表格清单及精确误差 | 已检查脱敏，不含本地路径、用户名、密钥或论文原图；按 **CC BY 4.0** 许可公开 |

---

## 六、AI 参与、独立性与利益关系披露

- **AI 参与**：本次上游仓库配置核查、LaTeX 源码逐表解析、复现脚本编写与报告起草由 AI 助手（Antigravity / Gemini）辅助完成，随后交由操作者亲自核对所有提交 SHA、配置行号、论文原文、脚本运行输出与拟公开表述后决定是否提交。
- **独立性**：全部观察均直接基于公开论文 `arXiv:2408.16532v3` 及各官方开源仓库的原始配置文件与源码独立复算得出，未依赖第三方检测器或未经核实的二手转述。
- **利益关系**：与被核查论文及各基线模型作者、所属机构均无任何利益关联。
