# StreamSpeech 的 Simul-S2ST 延迟评测是否将语音分块数（`NumChunks`）与目标文本词数（`NumRefWords`）混用，导致离线 `AP` 降至 `0.12–0.13`、`320 ms` 处因 `whole_word` 切换产生约 `1000 ms` 伪降，且 36/36 行 `EndOffset_CA == EndOffset`？

## 对象与版本

- **论文**：Shaolei Zhang, Qingkai Fang, Shoutao Guo, Zhengrui Ma, Min Zhang, Yang Feng, *StreamSpeech: Simultaneous Speech-to-Speech Translation with Multi-task Learning*（发表于 **ACL 2024** 主会）
- **论文版本**：
  - 预印本：[arXiv:2406.03049v1](https://arxiv.org/abs/2406.03049v1)（2024-06-05，arXiv 唯一公开版本）
  - 会议正式版：[ACL Anthology `2024.acl-long.485`](https://aclanthology.org/2024.acl-long.485/)（pp. 8964–8986，DOI: [`10.18653/v1/2024.acl-long.485`](https://doi.org/10.18653/v1/2024.acl-long.485)；经逐页比对，Appendix I 与 Tables 9–11 正文与数值和 `arXiv:2406.03049v1` 完全一致，仅会议页码不同）
- **官方代码仓库与固定提交**：[ictnlp/StreamSpeech](https://github.com/ictnlp/StreamSpeech) @ [`220273fd13aaae648f7aaae83282df1f60246f93`](https://github.com/ictnlp/StreamSpeech/tree/220273fd13aaae648f7aaae83282df1f60246f93)（2025-06-29，截至 2026-12-29 仍为默认分支最新提交）
- **关键文件**：
  - 随库评测器：[`SimulEval/simuleval/evaluator/scorers/latency_scorer.py`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/scorers/latency_scorer.py)、[`SimulEval/simuleval/evaluator/instance.py`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/instance.py)、[`SimulEval/simuleval/evaluator/evaluator.py`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/evaluator.py)
  - 同传推理代理：[`agent/speech_to_speech.streamspeech.agent.py`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/agent/speech_to_speech.streamspeech.agent.py)
  - 同传评测脚本：[`researches/ctc_unity/test_scripts/simuleval.simul-s2st.sh`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/researches/ctc_unity/test_scripts/simuleval.simul-s2st.sh) 与 [`README.md#L130-L213`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/README.md#L130-L213)
- **相关公开讨论**：已检索 [ictnlp/StreamSpeech Issues](https://github.com/ictnlp/StreamSpeech/issues)（共 17 条可见议题，含 #1–#19），截至 2026-12-29 尚未发现关于 Simul-S2ST `AL`/`LAAL`/`AP` 粒度失配、`whole_word` 切换或 `EndOffset_CA == EndOffset` 的讨论或修复。

---

## 核心主张（可证伪表述）

在论文版本 `arXiv:2406.03049v1`（与 ACL 2024 正式版 `2024.acl-long.485` 内容一致）及官方仓库 commit `220273fd` 条件下：

- **论文声称**：
  1. 正文 Sec. 4.3（p. 6）与 Appendix I（pp. 17–18 / ACL pp. 8980–8981，Eqs. 14–19）将 Simul-S2ST 的 `AL`、`AP`、`LAAL` 等延迟指标定义为基于源语音 $X$ 与目标语音 $S$ 的帧级公式（*"we record the moment when the $i^{th}$ frame of the target speech is generated as $t_i$ ... and $X$ and $S$ are the source speech and target speech, respectively"*），并称计算感知（computation-aware）指标 `AL_CA`、`AP_CA`、`EndOffset_CA` 等均计入了模型实际推理耗时；
  2. 正文 Fig. 4–7 以 `AL` 为主横轴展示 StreamSpeech 相比 Wait-k 与级联系统的低延迟优势，附录 Tables 9–11（pp. 21–23 / ACL pp. 8984–8986）报告了 Fr→En、Es→En、De→En 三个语向共 12 个输入块大小（`320 ms` 至 `10000 ms`）的完整延迟与质量数值。
- **公开代码与论文表格给出**：官方 Simul-S2ST 评测流程（`simuleval.simul-s2st.sh` 调用随库 `SimulEval` v1.1.0，未启用 MFA 词对齐 `*_SpeechAlign_*` 亦未传 `--no-use-ref-len`）存在**三处相互耦合的可确定性复现问题**（其中问题 1 与问题 3 源自上游 `facebookresearch/SimulEval`，问题 2 为 StreamSpeech 代理代码特有实现）：
  1. **`AL` / `LAAL` / `AP` 混用语音输出块数（`NumChunks`）与目标参考文本词数（`NumRefWords`）**：`SpeechOutputInstance.receive_prediction` 每次输出语音块仅向 `delays` 追加 1 个时间戳（`len(delays) == NumChunks`），而 `LatencyScorer.get_delays_lengths` 在默认 `use_ref_len=True` 与 `eval_latency_unit="word"` 下返回 `tgt_len = len(reference.split(" "))`（`NumRefWords`）。由此导致：
     - **离线 `AP` 坍塌且单调性反转**：在 Tables 9–11 的 `10000 ms` 离线行中，`NumChunks = 1.00`、`AL = LAAL = DAL = StartOffset = |X|`（整句读完才输出），按定义真实 `AP = 1.00`，但代码计算 $\mathrm{AP} = |X| / (|X| \cdot W) = 1/W$，使三语向离线 `AP` 分别降至 **`0.13`（Fr→En）、`0.12`（Es→En）、`0.12`（De→En）**；更甚者，从最流式的 `320 ms` 到完全离线的 `10000 ms`，三语向 `AP` 均**单调下降**（`0.52 → 0.13`、`0.52 → 0.12`、`0.46 → 0.12`），令离线系统在 `AP` 上反倒比流式系统“快 4 倍”。
     - **`AL` / `LAAL` 强烈依赖输出切块数量而非真实语音到达时间**：在保持**完全相同的音频波形与到达时刻**（甚至将音频严格推迟 `+200 ms`）的对照下，仅将 5 个 600 ms 语音块拆分为 10 个 300 ms 块，原样 `ALScorer` 即给出 **`-1733.33 ms`**（同时间）或 **`-1555.56 ms`**（严格慢 200 ms）的 `AL` 伪降（`LAAL` 同步伪降 `-1133.33 ms` / `-955.56 ms`），而基于时长的 `ATD` 保持不变（`0.0 ms`）或正确上升（`+185.0 ms`）；当块数超过参考词数（如 `n=16, W=8`），原样 `AL` 甚至跌为负值（`-1725.0 ms`），`AP` 超过 1（`1.30`）。
  2. **论文未披露的 `whole_word` 阈值切换在 `320 ms` 处触发约 `1000 ms` 的 `AL` 断崖伪降**：[`speech_to_speech.streamspeech.agent.py#L207-L210`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/agent/speech_to_speech.streamspeech.agent.py#L207-L210) 硬编码 `if args.source_segment_size >= 640: self.whole_word = True else: self.whole_word = False`（`acl_latex.tex` 全文未提及该切换）。当块长从 `640 ms` 降至 `320 ms` 时，输出粒度由整词切为子词，三语向 `NumChunks` 骤增 `+1.92` 至 `+2.42` 块（是 `960 → 640 ms` 增幅的 `2.3–2.5` 倍）；此时不受词数失配影响的 `StartOffset` 仅降 `221–246 ms`、`DAL` 仅降 `230–262 ms`、`ATD` 仅降 `306–379 ms`，而 `AL` 却断崖暴跌 **`1056.33 ms`（Fr→En）、`992.64 ms`（Es→En）、`874.01 ms`（De→En）**，同时 `LAAL - AL` 差值在 `320 ms` 突增至 `53.85–89.89 ms`（直接印证大量句子出现 `NumChunks > NumRefWords`）。
  3. **`EndOffset_CA` 恒等于 `EndOffset`（Tables 9–11 全部 36/36 行逐位一致）**：[`latency_scorer.py#L565-L571`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/scorers/latency_scorer.py#L565-L571) 中 `EndOffsetScorer.compute()` 在读取 `elapsed` 后立刻用 `ins.intervals` 覆盖 `delays`，而 `ins.intervals` 仅在 [`instance.py#L349-L366`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/instance.py#L349-L366) 由非计算感知的 `self.delays` 计算得出。因此 `EndOffset_CA` 完全丢弃了推理计算时间（Tables 9–11 全部 **36/36 行** 以及 `README.md#L212` 示例日志均满足 `EndOffset_CA == EndOffset`）。
- **明确不受影响的范围**：本文不质疑 StreamSpeech 的**离线 S2ST 质量与加速比**（Tables 1–4、6–7，由 `pred.offline-s2st.sh` 经 `fairseq-generate` 与 `asr_bleu` 评测，与 SimulEval 延迟器无关）、**Simul-S2ST 翻译质量指标**（`ASR-BLEU` 与 `BLASER 2.0`）、**文本输出辅助任务**（Table 5 Streaming ASR 与 Fig. 8 Simul-S2TT，使用 `TextOutputInstance` 逐词记录 `delays`），以及 Tables 9–11 中不混用词数与块数的 `StartOffset`、`StartOffset_CA`、`EndOffset`（非 CA）、`DAL`、`ATD`、`Discontinuity*`。
- **修正条件**：若作者在 CVSS-C 测试集上以词对齐语音延迟（如 `AL_SpeechAlign_{BOW,COW,EOW}`）或时长一致延迟（`ATD`/`StartOffset`）对 StreamSpeech 与全部基线（Wait-k、级联系统）重新评测并公开结果，且确认统一去掉或统一启用 `whole_word` 切换后 Fig. 4–5 的相对帕累托前沿排序未发生实质改变，则本条对“Fig. 4–5 曲线相对位置受影响”的担忧可收窄；但在上游/仓库代码修复前，Tables 9–11 中离线 `AP = 0.12–0.13`、`320 ms` `AL` 断崖及 36/36 行 `EndOffset_CA == EndOffset` 的客观评测失真依然成立。

---

## 一、论文原文定位

1. **Sec. 4.3 "Evaluation — Latency"（`arXiv:2406.03049v1`，p. 6 / ACL p. 8969，`acl_latex.tex#L282,L298`）**：
   - 使用 SimulEval 工具包评估 Simul-S2ST，主文以 **Average Lagging (AL)** 作为主要延迟指标（*"AL measures the average duration ($ms$) that outputs lag behind inputs"*），并声称同时测量包含模型计算耗时的 computation-aware latency。
2. **Sec. 4.4 "Main Results — Simul-S2ST" 与 Figs. 4–7（pp. 7–8，`acl_latex.tex#L305-L376`）**：
   - Fig. 4（`main_fr_en_s2st.ASR_BLEU.AL.pdf`、`main_es_en_s2st.ASR_BLEU.AL.pdf`、`main_de_en_s2st.ASR_BLEU.AL.pdf`）以 `Average Lagging (AL, ms)` 为横轴、`ASR-BLEU` 为纵轴对比 StreamSpeech 与 Wait-k，称 *"StreamSpeech outperforms Wait-k under all latency, particularly exhibiting a roughly 10 BLEU improvement under low latency"*；Fig. 5–7 均沿用该 `AL` 横轴。
3. **Appendix I "Latency Metrics"（pp. 17–18 / ACL pp. 8980–8981，`acl_latex.tex#L673-L746`，Eqs. 14–20）**：
   - 定义前提（L676）：*"To compute the latency metrics, we record the moment when the $i^{th}$ frame of the target speech is generated as $t_i$ (the starting point of the source speech considered as moment 0), and $X$ and $S$ are the source speech and target speech, respectively. Note that all metrics are automatically calculated via SimulEval toolkit."*
   - Eq. (14) `AL`：$\mathrm{AL} = \frac{1}{\tau}\sum_{i=1}^{\tau}\left(t_i - \frac{i-1}{|S|/|X|}\right)$，$\tau = \arg\min_i (t_i = |X|)$。
   - Eq. (15) `AP`：$\mathrm{AP} = \frac{1}{|X||S|}\sum_{i=1}^{|S|} t_i$。
   - Eq. (16) `DAL`、Eq. (17) `StartOffset` $= t_1$、Eq. (18) `EndOffset` $= t_{|S|} - |X|$。
   - Eq. (19) `LAAL`：$\mathrm{LAAL} = \frac{1}{\tau}\sum_{i=1}^{\tau}\left(t_i - \frac{i-1}{\max(|S|,|S^*|)/|X|}\right)$。
   - L732：称计算感知延迟包含 `AL_CA`、`AP_CA`、`DAL_CA`、`StartOffset_CA`、`EndOffset_CA`、`LAAL_CA` 与 `ATD_CA`。
4. **Appendix J "Numerical Results" Tables 9–11（pp. 21–23 / ACL pp. 8984–8986，`acl_latex.tex#L754-L962`）**：
   - 分别列出 CVSS-C Fr→En（Table 9）、Es→En（Table 10）、De→En（Table 11）在 `320, 640, 960, 1280, 1600, 1920, 2240, 2560, 2880, 3200, 4800, 10000 ms` 共 12 档（合计 36 行）的全部延迟、计算感知延迟、流式度与质量指标。

---

## 二、可核查的代码与数据观察

所有代码行号对应固定提交 [`220273fd13aaae648f7aaae83282df1f60246f93`](https://github.com/ictnlp/StreamSpeech/tree/220273fd13aaae648f7aaae83282df1f60246f93)。与上游 [`facebookresearch/SimulEval`](https://github.com/facebookresearch/SimulEval) 主分支逐行比对确认：随库 [`SimulEval/simuleval/evaluator/scorers/latency_scorer.py`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/scorers/latency_scorer.py)（686 行）仅在第 109 行与上游相差一行（`computation_aware=args.computation_aware`，且在 [`evaluator.py#L248-L255`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/evaluator.py#L248-L255) 中重新覆盖），核心延迟计算逻辑完全沿用上游 SimulEval v1.1.0。

### 问题 A：语音输出块数（`NumChunks`）与目标参考词数（`NumRefWords`）的跨模态失配

- **代码位置**：
  - 评测调用：[`researches/ctc_unity/test_scripts/simuleval.simul-s2st.sh#L15-L24`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/researches/ctc_unity/test_scripts/simuleval.simul-s2st.sh#L15-L24) 与 [`README.md#L131-L142`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/README.md#L131-L142) 直接传入 `--latency-metrics AL AP DAL StartOffset EndOffset LAAL ATD NumChunks ...`，**未使用** SimulEval 面向语音输出提供的 MFA 词对齐指标 `*_SpeechAlign_{BOW,COW,EOW}`（[`latency_scorer.py#L590-L686`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/scorers/latency_scorer.py#L590-L686)），亦未传 `--no-use-ref-len`（[`options.py#L52-L65`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/options.py#L52-L65) 默认 `use_ref_len=True`、`eval_latency_unit="word"`）。值得一提的是，上游 SimulEval 自身的 S2ST 示例脚本 [`SimulEval/examples/speech_to_speech/eval.sh#L6`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/examples/speech_to_speech/eval.sh#L6) 仅启用了 `--latency-metrics StartOffset EndOffset ATD`，并未启用未对齐的 `AL`/`LAAL`/`AP`。
  - 延迟记录与参考长度：[`instance.py#L413-L416`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/instance.py#L413-L416) 中 `SpeechOutputInstance.receive_prediction` 每收到一个非空 `SpeechSegment` 仅向 `self.delays` 追加 **1 个**毫秒时间戳，因此 `len(delays) == NumChunks`（见 [`latency_scorer.py#L493-L495`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/scorers/latency_scorer.py#L493-L495)）；而 [`instance.py#L114-L121`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/instance.py#L114-L121) 中 `reference_length` 返回的是参考英文译文的**词数** `len(self.reference.split(" "))`（记为 $W = \text{NumRefWords}$）。
  - 实际计分公式（[`latency_scorer.py#L59-L78`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/scorers/latency_scorer.py#L59-L78)、[`#L138-L163`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/scorers/latency_scorer.py#L138-L163)、[`#L198-L222`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/scorers/latency_scorer.py#L198-L222)、[`#L242-L253`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/scorers/latency_scorer.py#L242-L253)）：
    $$\mathrm{AP}_{\text{code}} = \frac{1}{|X| \cdot W}\sum_{t=1}^{n} d_t, \qquad \mathrm{AL}_{\text{code}} = \frac{1}{\tau}\sum_{t=1}^{\tau}\left(d_t - \frac{t-1}{W}|X|\right), \qquad \mathrm{LAAL}_{\text{code}} = \frac{1}{\tau}\sum_{t=1}^{\tau}\left(d_t - \frac{t-1}{\max(n, W)}|X|\right)$$
    其中 $n = \text{NumChunks}$、$W = \text{NumRefWords}$、$\tau = \min\{t \le n : d_t \ge |X|\}$。对比可见，[`DALScorer.compute`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/scorers/latency_scorer.py#L280) 在 L280 显式覆写了 `target_length = len(delays)`，因此 `DAL` 不受此词数失配影响；`ATDScorer`（L373–401）按每 300 ms 虚拟 token 切分 `ins.durations`，也不受该失配影响。
- **在论文 Tables 9–11 中的直接数值指纹**：
  - **离线行（`10000 ms`）`AP` 坍塌为 $\mathbb{E}[1/W] \approx 0.12\text{–}0.13$**：当块长设为 `10000 ms` 时，`NumChunks = 1.00`、`DiscontinuityNum = 0.00`，且 `AL == LAAL == DAL == StartOffset == |X|`（Fr→En `5683.92 ms`、Es→En `6185.38 ms`、De→En `5741.25 ms`），完全满足单块离线等待条件，真实 `AP` 必为 **`1.00`**。然而代码计算的是 $d_1 / (|X|\cdot W) = 1/W$，导致三表报告的离线 `AP` 仅为 **`0.13`、`0.12`、`0.12`**（`AP_CA` 亦仅为 `0.13`、`0.12`、`0.13`）。
  - **全表 `AP` 单调方向反转**：在 Tables 9–11 的全部 12 档块长中，随着真实等待时间从 `320 ms` 增至 `10000 ms`（离线），`NumChunks` 单调递减（`7.85 → 1.00`、`8.02 → 1.00`、`6.85 → 1.00`），导致 `AP` 在三个语向上全部**非增单调下降**（Fr→En `0.52 → 0.13`、Es→En `0.52 → 0.12`、De→En `0.46 → 0.12`）——延迟越高的配置反而获得越“低”（表面越好）的 `AP`。
  - **少块配置 `AL` 被人为抬高、多块配置 `AL` 被人为压低**：由于 $\mathrm{AL}_{\text{code}} = \bar{d}_{1:\tau} - \frac{\tau-1}{2W}|X|$，每增加 1 个输出块，即使平均到达时间 $\bar{d}$ 不变，理想对角线扣减项也会多减 $\frac{|X|}{2W}$（按 CVSS-C $|X| \approx 5700\text{–}6200\text{ ms}$、$W \approx 8$ 词估算，每多切 1 块约多扣 **`355–385 ms`**）。在 `640–4800 ms` 区间（`NumChunks` 仅 `1.69–5.74 < W`），`AL` 被抬高至大幅超过 `DAL` 与 `StartOffset`（如 Fr→En `1920 ms`：`AL = 3450.24` 远高于 `DAL = 2477.95` 与 `StartOffset = 2296.93`）；一旦块数增加至接近或超过 $W$，`AL` 则急剧下坠至远低于 `StartOffset`（如 Fr→En `320 ms`：`AL = 1269.84` 低于 `StartOffset = 1667.11` 达 `397 ms`）。

### 问题 B：论文未披露的 `whole_word` 切换在 `320 ms` 制造约 `1000 ms` 的 `AL` 断崖伪降

- **代码位置**：[`agent/speech_to_speech.streamspeech.agent.py#L207-L210`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/agent/speech_to_speech.streamspeech.agent.py#L207-L210)（及 L500、L540–552、L577）：
  ```python
  if args.source_segment_size >= 640:
      self.whole_word = True
  else:
      self.whole_word = False
  ```
- **机制**：全文检索 `arXiv:2406.03049v1` 的 `acl_latex.tex` 确认，论文正文、Algorithm 1 与全部附录**均未提及** `whole_word` 开关或在 `640 ms` 处改变输出粒度。在 `source_segment_size >= 640 ms`（即 Tables 9–11 除第一行外的全部 11 档）中，代理回退缓存未闭合的 SentencePiece 子词直至遇到词首符号 `▁`，按整词/多词粒度输出语音块；唯独在 `320 ms`（Fig. 4 最左侧低延迟端点）关闭 `whole_word`，改为按子词粒度即时切块输出（官方 [`README.md#L166`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/README.md#L166) 的 `320 ms` 运行日志即可见到半词输出 `i would like to sub`）。
- **与问题 A 叠加后的论文实测断崖（Tables 9–11 逐行对照）**：

| 语向（论文表号） | 对比区间 | $\Delta\text{NumChunks}$ | $\Delta\text{StartOffset}$ | $\Delta\text{DAL}$ | $\Delta\text{ATD}$ | $\Delta\text{AL}$ | $\Delta\text{LAAL}$ | `320 ms` vs `640 ms` 的 `LAAL - AL` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Fr→En（Table 9） | `640 → 960 ms`（均 `whole_word=True`） | `-0.97`（`5.43 → 4.46`） | `+187.79 ms` | `+177.99 ms` | `+193.08 ms` | `+476.96 ms` | `+473.93 ms` | — |
| **Fr→En（Table 9）** | **`320 → 640 ms`（`False → True`）** | **`-2.42`（`7.85 → 5.43`）** | **`+221.47 ms`** | **`+244.20 ms`** | **`+378.65 ms`** | **`+1056.33 ms`** | **`+974.19 ms`** | **`88.31 ms` vs `6.17 ms`** |
| **Es→En（Table 10）** | **`320 → 640 ms`（`False → True`）** | **`-2.28`（`8.02 → 5.74`）** | **`+220.97 ms`** | **`+230.00 ms`** | **`+353.09 ms`** | **`+992.64 ms`** | **`+910.70 ms`** | **`89.89 ms` vs `7.95 ms`** |
| **De→En（Table 11）** | **`320 → 640 ms`（`False → True`）** | **`-1.92`（`6.85 → 4.93`）** | **`+246.26 ms`** | **`+262.23 ms`** | **`+305.80 ms`** | **`+874.01 ms`** | **`+825.37 ms`** | **`53.85 ms` vs `5.21 ms`** |

  - 同为增加 `320 ms` 输入块长，`320 → 640 ms` 的 `StartOffset` 与 `DAL` 仅上升 `221–262 ms`，而 `AL` 却跃升 **`874–1056 ms`**（约为 `DAL`/`StartOffset` 增幅的 **3.3–4.8 倍**）。
  - 在 `ALScorer` 与 `LAALScorer` 中，只要 `NumChunks <= NumRefWords`，两式数学恒等；仅当句子出现 `NumChunks > NumRefWords` 时才有 `LAAL > AL`。三表在 `320 ms` 处 `LAAL - AL` 均突然放大 10–14 倍（`53.85–89.89 ms` 对比 `640 ms` 的 `5.21–7.95 ms`），进一步证实关闭 `whole_word` 引发的细粒度切块直接触发了 `NumChunks > NumRefWords` 的 `AL` 过度扣减。

### 问题 C：`EndOffset_CA` 丢弃 `elapsed`，在 Tables 9–11 全部 36/36 行恒等于 `EndOffset`

- **代码位置**：[`latency_scorer.py#L565-L571`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/scorers/latency_scorer.py#L565-L571) 与 [`instance.py#L349-L384`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/SimulEval/simuleval/evaluator/instance.py#L349-L384)：
  ```python
  def compute(self, ins: Instance):
      delays, source_length, _ = self.get_delays_lengths(ins)
      if isinstance(ins, SpeechOutputInstance) or (
          isinstance(ins, LogInstance) and len(ins.intervals) > 0
      ):
          delays = [start + duration for start, duration in ins.intervals]
      return delays[-1] - source_length
  ```
- **机制**：尽管 `EndOffset_CA` 传入 `computation_aware=True` 使 `get_delays_lengths(ins)` 读取到含推理耗时的 `ins.elapsed`，但第 570 行随即以 `ins.intervals` 覆盖 `delays`。而 `ins.intervals` 仅在 `SpeechOutputInstance.summarize()`（`instance.py#L351-L366`）中依据**非计算感知**的 `self.delays` 构建（顺带一提，L378 写入 `instances.log` 时甚至固定写入 `"elapsed": []`）。因此对任意 `SpeechOutputInstance`，`EndOffset_CA` 恒等于 `EndOffset`（同理 `RTF_CA == RTF`，见 `latency_scorer.py#L583-L587` 及 `README.md#L212` 示例中的 `EndOffset = 1366.0 == EndOffset_CA`、`RTF = 1.326 == RTF_CA`）。
- **论文逐行核验**：解析 `acl_latex.tex` 确认，Table 9（12/12）、Table 10（12/12）、Table 11（12/12）共 **36/36 行**的 `EndOffset_CA` 与 `EndOffset` 均精确逐位相等（例如 Fr→En `320 ms` 两侧均为 `699.22`，`10000 ms` 两侧均为 `3096.54`，尽管同期 `StartOffset_CA - StartOffset` 高达 `+263` 至 `+385 ms`）。

---

## 三、第三方复现步骤与实测输出

使用随附脚本 [`evidence/verify_streamspeech_latency.py`](evidence/verify_streamspeech_latency.py)（仅依赖 Python 3 标准库，无需 GPU、fairseq、soundfile 或模型权重），可直接导入并运行 `ictnlp/StreamSpeech` 仓内原样 `SimulEval/simuleval/evaluator/scorers/latency_scorer.py` 与 `instance.py`，并在 1 秒内同时核查 `arXiv:2406.03049v1` 源码 `acl_latex.tex` 的全部 36 行表格数据：

```bash
git clone --depth 1 https://github.com/ictnlp/StreamSpeech.git
git -C StreamSpeech rev-parse HEAD
# 预期: 220273fd13aaae648f7aaae83282df1f60246f93

# 仅运行原样 SimulEval 延迟器与静态代码核查（仅需 Python 3 标准库）：
python3 evidence/verify_streamspeech_latency.py --repo ./StreamSpeech

# 可选：同时解析 arXiv:2406.03049v1 源码中的 acl_latex.tex 核对 Tables 9-11：
curl -sL https://arxiv.org/e-print/2406.03049v1 -o 2406.03049v1.tar.gz
tar -xzf 2406.03049v1.tar.gz acl_latex.tex
python3 evidence/verify_streamspeech_latency.py \
  --repo ./StreamSpeech \
  --tex ./acl_latex.tex \
  --out ./verification_report.json
```

关键复现输出摘要（统一测试条件：`|X| = 6000 ms`，8 词参考译文 `NumRefWords = 8`，完整输出见 [`evidence/verification_report.json`](evidence/verification_report.json)）：

| 测试场景（原样 `latency_scorer.py`） | `NumChunks` | `AL` (ms) | `LAAL` (ms) | `AP` | `DAL` (ms) | `StartOffset` (ms) | `EndOffset` / `EndOffset_CA` (ms) | `ATD` (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **场景 1**：离线单块（`delays=[6000]`，`elapsed=[6260]`，`dur=[3100]`） | 1 | `6000.00` | `6000.00` | **`0.125`**（真值 `1.000`） | `6000.00` | `6000.00` | **`3100.00` / `3100.00`**（真 CA `3360.00`） | `5981.82` |
| **场景 2a**：`n=5` 均匀分块（首块 `1800`，末块 `6000`，均值 `3900`） | 5 | `2400.00` | `2400.00` | `0.406` | `1800.00` | `1800.00` | `600.00` / `600.00` | `2715.00` |
| **场景 2b**：`n=8` 均匀分块（同首块 `1800`、同末块 `6000`、同均值 `3900`） | 8 | **`1275.00`**（较 `n=5` 降 **`-1125.00`**） | `1275.00` | `0.650` | `1800.00` | `1800.00` | `375.00` / `375.00` | `1687.50` |
| **场景 2c**：`n=16` 均匀分块（同首块 `1800`、同末块 `6000`、同均值 `3900`） | 16 | **`-1725.00`**（负值！） | `1087.50` | **`1.300`**（`>1`！） | `1800.00` | `1800.00` | `187.50` / `187.50` | `1606.25` |
| **场景 3A**：基准系统 A（5 块 × 600 ms，时刻 `[1800,2850,3900,4950,6000]`） | 5 | `2400.00` | `2400.00` | `0.406` | `1800.00` | `1800.00` | `600.00` / `600.00` | `2715.00` |
| **场景 3B**：相同音频同时间拆半（10 块 × 300 ms，零提速！） | 10 | **`666.67`**（伪降 **`-1733.33`**） | **`1266.67`**（伪降 **`-1133.33`**） | `0.813` | `1800.00` | `1800.00` | `600.00` / `600.00` | **`2715.00`**（`Δ=0`） |
| **场景 3B'**：相同音频**每块慢 `+200 ms`** 拆半（10 块 × 300 ms） | 10 | **`844.44`**（反称“快” **`1555.56`**！） | **`1444.44`**（反称“快” **`955.56`**！） | `0.846` | `2000.00` | `2000.00` | `600.00` / `600.00` | **`2900.00`**（`+185.0`） |

---

## 四、证据边界、上游归属、替代解释与局限

1. **上游归属与客观定性**：
   - 本报告明确指出，问题 A（`ALScorer`/`LAALScorer`/`APScorer` 在未对齐语音输出上混用 `len(delays)` 与 `reference_length`）与问题 C（`EndOffsetScorer` 用非 CA 的 `ins.intervals` 覆盖 `elapsed`）均**直接继承自上游 `facebookresearch/SimulEval` v1.1.0**，属于评测工具链的默认接口陷阱，**不能据此推断作者存在主观操控意图**。
   - 然而，StreamSpeech 一方面未采用上游提供的 `*_SpeechAlign_*` 词对齐指标或 `eval.sh` 推荐的 `StartOffset`/`EndOffset`/`ATD` 组合，另一方面在其自身代理代码 `speech_to_speech.streamspeech.agent.py#L207-L210` 中引入了论文未披露的 `whole_word` 阈值切换（`< 640 ms` 关闭整词缓存），客观上放大了上游失配并在主文 Fig. 4 最左侧端点制造了约 `1000 ms` 的 `AL` 断崖。
2. **明确不受影响的部分**：
   - 论文的**离线 S2ST 全部结果**（Tables 1–4、6–7 的 ASR-BLEU、BLASER 2.0 与相对于 UnitY 的 3.6×–4.5× 推理加速比）由 `fairseq-generate` 独立评测，完全不受本问题影响。
   - **Simul-S2ST 翻译质量**（`ASR-BLEU`、`ASR-BLEU (with silence)`、`BLASER 2.0`）与**文本输出辅助任务**（Table 5 Streaming ASR、Fig. 8 Simul-S2TT）亦不受本问题影响。
   - 论文在 Tables 9–11 中已诚实完整披露了 `NumChunks`、`StartOffset`、`DAL`、`ATD` 与 `Discontinuity*`，这恰恰使第三方能够仅凭公开表格即交叉印证上述失配机制。
3. **替代解释与尚待验证之处**：
   - **基线同步受影响的程度未知**：在 Fig. 4–5 中，Wait-k（[`agent/speech_to_speech.wait-k-stride-n.agent.py`](https://github.com/ictnlp/StreamSpeech/blob/220273fd13aaae648f7aaae83282df1f60246f93/agent/speech_to_speech.wait-k-stride-n.agent.py)，不含 `whole_word` 开关）与级联基线（ASR+HMT+TTS、DiSeg+TTS）同样使用 SimulEval 计算 `AL`。由于论文未公开各基线的 `NumChunks`、`StartOffset`、`ATD` 或原始 `instances.log`，无法仅凭静态分析判定改用 `AL_SpeechAlign_*` 或 `ATD` 后 StreamSpeech 相对各基线的具体 BLEU 优势会扩大还是缩小。
   - **`whole_word` 开关的工程动机**：作者在 `>= 640 ms` 启用 `whole_word` 很可能是为了减少较大块长下的半词发音不连贯（改善合成音质），而非刻意针对 `AL` 调参；但该切换未写入论文实验设置，且在当前 `AL` 计算下对 `320 ms` 处曲线横坐标产生了约 `800 ms` 级的额外位移。
4. **亲自核对与未做实验声明**：
   - **已亲自核对**：克隆 `ictnlp/StreamSpeech@220273fd`，通读 `agent/speech_to_speech.streamspeech.agent.py`、`agent/speech_to_speech.wait-k-stride-n.agent.py`、`researches/ctc_unity/test_scripts/*.sh`、`SimulEval/simuleval/evaluator/{scorers/latency_scorer.py,instance.py,evaluator.py}`、`SimulEval/simuleval/options.py` 及 `SimulEval/examples/speech_to_speech/eval.sh`；与上游 `facebookresearch/SimulEval` 主分支逐行 diff；下载并核对 `arXiv:2406.03049v1`（PDF 与 LaTeX 源码 `acl_latex.tex`）及 ACL 2024 正式版 `2024.acl-long.485.pdf` 的 Appendix I（Eqs. 14–20）与 Tables 9–11 全部 36 行；检索仓库 GitHub Issues；运行随附脚本实测原样 SimulEval 延迟器。
   - **未做实验**：未下载 CVSS-C 音频数据集、StreamSpeech/UnitY 权重或 HiFi-GAN 声码器，未在 GPU 上重跑模型推理或 MFA 强制对齐，因此**无法给出** CVSS-C 测试集在 `AL_SpeechAlign_*` 下的重算曲线。

---

## 五、附件清单与许可

| 相对路径 | 来源 | 用途 | 公开范围与许可 |
| --- | --- | --- | --- |
| [`evidence/verify_streamspeech_latency.py`](evidence/verify_streamspeech_latency.py) | 本次调查原创脚本 | 静态核查仓库代码，直接导入并执行原样 `StreamSpeech/SimulEval` 的 `latency_scorer.py` / `instance.py`（离线单块、`n=5/8/16`、同音频拆块、`EndOffset_CA`），可选解析 `acl_latex.tex` 全部 36 行 | 仅含公开仓库/论文核查逻辑，不含个人信息或受限材料；按 **MIT** 许可公开 |
| [`evidence/verification_report.json`](evidence/verification_report.json) | 运行上述脚本在 `220273fd` 与 `arXiv:2406.03049v1` `acl_latex.tex` 上生成的结构化输出 | 便于审阅者免环境直接核对静态定位、原样计分器输出与 Tables 9–11 全部 36 行核验结果 | 已检查脱敏，不含本地路径、用户名或论文原文复制；按 **CC BY 4.0** 许可公开 |

---

## 六、AI 参与、独立性与利益关系披露

- **AI 参与**：本次源码通读、上游 SimulEval 逐行比对、LaTeX 表格解析、复现脚本编写与报告起草由 AI 助手（Antigravity / Gemini）辅助完成，随后交由操作者亲自核对所有代码行号、论文原文、脚本运行输出与拟公开表述后决定是否提交。
- **独立性与上游关系**：问题 A 与问题 C 属于上游 `facebookresearch/SimulEval` 工具链在未对齐语音输出场景下的已知设计/实现缺陷在 StreamSpeech 评测中的具体体现，本文已明确披露上游归属；将上述机制与 StreamSpeech 公开表格（Tables 9–11 离线 `AP = 0.12–0.13`、全表 `AP` 单调反转、36/36 行 `EndOffset_CA == EndOffset`）及未披露的 `whole_word` 切换（`320 → 640 ms` `AL` 约 `1000 ms` 断崖）建立定量复现对应，为本次直接审计官方仓库与论文源码所得的独立核查结果。
- **利益关系**：与被核查论文作者、所属机构（ICT/CAS、UCAS、苏州大学）及任何相关语音翻译模型/基准均无利益关联。
