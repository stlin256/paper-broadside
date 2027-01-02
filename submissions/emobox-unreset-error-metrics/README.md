# EmoBox 公开评估代码 `examples/sb/train.py` 未在 checkpoint 循环内重置 `self.error_metrics` 是否导致跨 epoch 累积计算指标，并反映在论文 Table 4 / Table 5 的网格不可达数值中？

## 对象与版本

- **论文**：Ziyang Ma, Mingjie Chen, Hezhao Zhang, Zhisheng Zheng, Wenxi Chen, Xiquan Li, Jiaxin Ye, Xie Chen, Thomas Hain, *EmoBox: Multilingual Multi-corpus Speech Emotion Recognition Toolkit and Benchmark*（INTERSPEECH 2024, pp. 1580–1584, DOI: [`10.21437/Interspeech.2024-788`](https://doi.org/10.21437/Interspeech.2024-788)）
- **论文版本**：
  - [arXiv:2406.07162v1](https://arxiv.org/abs/2406.07162v1)（2024-06-11；截至 2026-12-29 无更新的 arXiv 版本）
  - 正式出版版 ISCA Archive PDF（[`ma24b_interspeech.pdf`](https://www.isca-archive.org/interspeech_2024/ma24b_interspeech.pdf)）：经与 `arXiv:2406.07162v1` 逐项比对，全文全部 1,077 个两位小数数值（含 Table 4 与 Table 5）均逐位一致；官方在线榜单（[`leaderboard1.html`](https://emo-box.github.io/leaderboard1.html)、[`leaderboard2.html`](https://emo-box.github.io/leaderboard2.html)）亦呈现相同数值。
- **官方代码仓库与固定提交**：[emo-box/EmoBox](https://github.com/emo-box/EmoBox) @ [`39c306b37302e6696d4622e23da2d32418a30491`](https://github.com/emo-box/EmoBox/tree/39c306b37302e6696d4622e23da2d32418a30491)（2026-03-18，截至 2026-12-29 仍为 `main` 分支最新提交；其中 `examples/sb/train.py` 自 2024-06-08 首次提交 [`fdc57b0`](https://github.com/emo-box/EmoBox/commit/fdc57b07574ee03ac9e6e952d51ce0df374e0303) 以来从未修改）
- **相关公开讨论与查重**：截至 2026-12-29，已逐条核查官方仓库全部 3 个 Issue（#6、#11、#12）与全部 11 个 PR（#1–#5、#7–#10、#13–#14），**均未报告或修复** `examples/sb/train.py` 中 `self.error_metrics` 跨 epoch 累积问题；已在 `paper-broadside` 登记库（`registry.json`）与 PR 列表查重，无既有记录。

---

## 核心主张（可证伪表述）

在论文版本 `arXiv:2406.07162v1` / `doi:10.21437/Interspeech.2024-788` 与官方仓库 `main`（commit `39c306b`）的公开代码与数据划分条件下：

- **论文声称**：
  - Sec. 2.2–2.3 与 Table 3（p. 2）定义了 32 个语料库的语料内（intra-corpus）测试集划分与 4 个语料库（IEMOCAP、MELD、RAVDESS、SAVEE）各含 240 条样本的完全均衡跨语料（cross-corpus）测试集；
  - Sec. 3.1（pp. 2, 4）规定所有实验训练 100 个 epoch，在学习率 $\{1\text{e-}3, 1\text{e-}4\}$ 与隐藏层维度 $\{128, 256\}$ 上网格搜索并**选取最优配置**报告测试集上的 UA、WA 与 Macro-F1（Table 4，p. 3；Table 5，p. 4）。
- **公开材料给出**：
  1. **确定性代码缺陷（`examples/sb/train.py`）**：在仓库唯一提供的官方训练/评测脚本 [`examples/sb/train.py`](https://github.com/emo-box/EmoBox/blob/39c306b37302e6696d4622e23da2d32418a30491/examples/sb/train.py) 中，验证阶段每轮调用 `self.checkpointer.save_checkpoint(meta=stats)`（L127–L129，在 `environment.yml#L251` 锁定的 `speechbrain==0.5.16` 中不会删除历史 checkpoint，从而保留全部 epoch 的 checkpoint）；随后测试方法 `EmoIdBrain.evaluate()`（L151–L238）将 `self.on_stage_start(sb.Stage.TEST, epoch=None)`（唯一执行 `self.error_metrics = []` 的位置，L83）放在 `for checkpoint in checkpoints:` 循环**之外**（L197 vs L207），且在循环内和 `on_stage_end` 中从未清空 `self.error_metrics`。由此，第 $t$ 个 checkpoint 的测试指标实际基于**第 $1$ 至第 $t$ 个 checkpoint 全部预测结果的拼接**（$t \times N$ 条样本而非单轮 $N$ 条样本）计算，使得日志与分数文件记录的 WA/UA 变为前 $t$ 个 epoch 的累积均值，Macro-F1 基于前 $t$ 个 epoch 累加混淆矩阵计算。
  2. **与论文 Table 4 / Table 5 发表数值的数学交叉印证**：核对仓库 `data/` 下实际划分文件（`.json` 与 `.jsonl` 条数在全部 32 个语料库上完全一致）后，论文发表的多处测试结果在单次完整测试集评估下**数学上不可达**，且精准符合跨 epoch 累积预测列表的数值特征：
     - **URDU（Table 4，单折 $N=100$，4 类严格各 25 条）**：10/10 个模型均满足 `UA == WA`（至小数点后两位），但 **10/10 个 WA 均为非整数百分比**（0/10 落在 $k/100$ 整数网格上，如 `88.41%`、`81.75%`、`69.97%`、`82.52%`）。
     - **TESS（Table 4，单折 $N=700$，7 类严格各 100 条）**：10/10 个模型满足 `UA == WA`，**9/10** 个 WA 落在 $k/700$ 网格（步长 $0.1429\%$）之外；其中 `Whisper large v3` 报告 **`99.96%`**（`UA = WA = F1 = 99.96%`），对应 700 条样本上仅 $0.28$ 个错误——在 $N=700$ 的单次测试中不可能产生（$699/700 = 99.86\%$，$700/700 = 100.00\%$），任何包含至少 1 个错误且四舍五入至 `99.96%` 的分数在数学上要求分母 **$D \ge 2{,}223$**（至少 4 轮 700 样本累积）。
     - **Table 4 全部 12 个 $N < 1000$ 的单折数据集**：共计 **114/120（95.0%）** 个 WA 单元格落在各自单次评估 $k/N$ 网格之外。
     - **Table 5 跨语料测试（`data/track2/*_selected_balenced.jsonl`，每集严格 $N=240$，4 类各 60 条）**：全部 120 个准确率单元格中 **117/120（97.5%）** 落在 $k/240$ 网格（步长 $0.4167\%$）之外，仅 3/120 偶然落入（与均匀两位小数的随机期望 $120 \times 240 / 10000 \approx 2.88$ 吻合）；即使仅看单折训练集 MELD（`Train=M`），仍有 **29/30** 单元格不在 $k/240$ 网格上。
- **修正条件**：如果作者公开生成 Table 4 与 Table 5 的完整评测日志（包括 `train_log.txt` 与 `test_scores/epoch_*.txt` 中的 `Sample [K]` 记录）以及实际汇总脚本，证明发表表格并非由存在上述缺陷的 `examples/sb/train.py` 评估循环产生，而是来自明确记录的多次重复实验或其他经说明的统计口径（且能同时解释 URDU 10/10 非整数且 `UA == WA`、TESS `99.96%` 与 Table 5 的 117/120 离网值），则本条关于“论文 Table 4 / Table 5 数值受该缺陷影响”的推断范围将相应收窄；但在 `main` 分支修复前，官方示例脚本 `examples/sb/train.py` 本身未重置 `self.error_metrics` 的代码缺陷依然成立。

---

## 一、论文原文定位

1. **Sec. 2.2 "Intra-corpus SER"（p. 2）**：规定对说话人数 $<4$ 或情感分布不均的语料采用单折划分（每类抽取 25% 作测试集），对有官方划分者保留官方划分，对其余语料采用留一说话人或 4 折交叉验证；据此在仓库 `data/` 中发布了全部 32 个语料库的固定折划分文件。
2. **Sec. 2.3 "Cross-corpus SER" 与 Table 3（p. 2）**：明确说明跨语料测试集对 IEMOCAP、MELD、RAVDESS、SAVEE 四个语料库各选取 **240** 条测试样本（angry、happy、neutral、sad 4 类严格各 **60** 条）：*"Each corpus contains 240 pieces of test data, with 4 identical emotions including angry, happy, neutral, and sad."*
3. **Sec. 3.1 "Experiments Setup"（pp. 2, 4）**：
   - 评估 10 个预训练语音模型，提取最后一层特征并接简单隐藏层 + ReLU + 池化 + 分类头；
   - 超参数与训练轮数（p. 4）：*"For each dataset and each model, we sweep the learning rate $\in \{1e-3, 1e-4\}$ and hidden layer dimensions $\in \{128, 256\}$. The optimal settings, determined by the best performance outcomes, are then selected for presentation. In each training, 20% of data from the training set is selected as the validation set. All experiments are trained for 100 epochs, with the first 10 epochs to warm up to the maximum learning rate."*（全文未提及多种子平均或跨 epoch 预测集成。）
   - 指标（p. 4）：Unweighted Average Accuracy（UA）、Weighted Average Accuracy（WA）与 Macro F1 Score。
4. **Table 4（p. 3）与 Table 5（p. 4）**：
   - Table 4 报告 10 模型 × 32 语料库的 UA、WA、F1（均保留两位小数），其中 URDU 10 个模型 WA 为 `87.50, 88.41, 81.75, 82.82, 86.61, 65.42, 64.81, 69.97, 78.10, 82.52`（且 10/10 有 `UA == WA`），TESS 的 `Whisper large v3` 为 `UA = 99.96, WA = 99.96, F1 = 99.96`；
   - Table 5 报告 10 模型 × 12 组有向跨语料训练→测试对（共 120 格）的准确率（%）。

---

## 二、可核查的代码与数据观察

所有代码行号均对应固定提交 [`39c306b37302e6696d4622e23da2d32418a30491`](https://github.com/emo-box/EmoBox/tree/39c306b37302e6696d4622e23da2d32418a30491)。`examples/sb/train.py` 由论文共同第一作者编写（文件头 L5 注明 `Author: Mingjie Chen, University of Sheffield, 2024`），也是仓库中唯一完整的训练/评测实现脚本（`EmoBox/EmoEval.py` 仅为独立封装的单次指标计算工具类）。

### 观察 1：`examples/sb/train.py` 在多 checkpoint 测试循环外一次性初始化 `self.error_metrics`

1. **训练期保留全部 epoch checkpoint**（[`examples/sb/train.py#L126-L129`](https://github.com/emo-box/EmoBox/blob/39c306b37302e6696d4622e23da2d32418a30491/examples/sb/train.py#L126-L129)）：
   ```python
   # Save the current checkpoint and delete previous checkpoints,
   self.checkpointer.save_checkpoint(
       meta=stats
   )
   ```
   尽管注释保留了 SpeechBrain 模板原话，但此处调用的是 `save_checkpoint()` 而非 `save_and_keep_only()`。在 [`examples/sb/environment.yml#L251`](https://github.com/emo-box/EmoBox/blob/39c306b37302e6696d4622e23da2d32418a30491/examples/sb/environment.yml#L251) 锁定的 `speechbrain==0.5.16`（[`speechbrain/utils/checkpoints.py#L529`](https://github.com/speechbrain/speechbrain/blob/v0.5.16/speechbrain/utils/checkpoints.py#L529)）中，`save_checkpoint()` 每次调用都会创建一个新的 `CKPT+...` 目录而不删除历史文件。因此训练 100 个 epoch 后，`self.checkpointer.list_checkpoints()` 返回全部 100 个 checkpoint。
2. **评测循环未重置 `self.error_metrics`**（[`examples/sb/train.py#L45-L48`](https://github.com/emo-box/EmoBox/blob/39c306b37302e6696d4622e23da2d32418a30491/examples/sb/train.py#L45-L48)、[`#L81-L83`](https://github.com/emo-box/EmoBox/blob/39c306b37302e6696d4622e23da2d32418a30491/examples/sb/train.py#L81-L83)、[`#L196-L238`](https://github.com/emo-box/EmoBox/blob/39c306b37302e6696d4622e23da2d32418a30491/examples/sb/train.py#L196-L238)）：
   ```python
   #self.on_evaluate_start(max_key=max_key, min_key=min_key)   # L196: 注释掉最优 checkpoint 选择
   self.on_stage_start(sb.Stage.TEST, epoch=None)               # L197: 循环外仅调用一次 -> self.error_metrics = []
   avg_test_loss_list = []
   checkpoints = self.checkpointer.list_checkpoints()           # L199: 列出全部已保存 checkpoint
   checkpoints.sort()                                           # L200: 按时间/轮次排序
   ...
   for checkpoint in checkpoints:                               # L207: 逐轮评测每个 checkpoint
       self.checkpointer.load_checkpoint(checkpoint)            # L208
       ...
       self.modules.eval()
       avg_test_loss = 0.0                                      # L214: loss 正常在循环内清零
       with torch.no_grad():
           for batch in tqdm(test_set, ...):
               self.step += 1
               loss = self.evaluate_batch(batch, stage=sb.Stage.TEST)  # L223 -> 追加到 self.error_metrics
               avg_test_loss = self.update_average(loss, avg_test_loss)
               ...
           self.on_stage_end(sb.Stage.TEST, avg_test_loss, None)       # L235: 对整个 self.error_metrics 算分
           avg_test_loss_list.append(avg_test_loss)
       self.step = 0                                            # L237: step 正常在循环内清零
   ```
   对比 SpeechBrain `v0.5.16` 父类 [`Brain.evaluate()`](https://github.com/speechbrain/speechbrain/blob/v0.5.16/speechbrain/core.py#L1531-L1541) 可明确看到错误来源：SpeechBrain 原版仅评估单个最佳 checkpoint，因此 `on_stage_start(Stage.TEST)` 位于测试前一行；EmoBox 改写为遍历全部 checkpoint 的循环时，将 `avg_test_loss = 0.0` 与 `self.step = 0` 放进了 `for checkpoint in checkpoints:` 内，却把 `self.on_stage_start(sb.Stage.TEST, epoch=None)` 遗留在循环外（L197），且 `on_stage_end`（L85–L146）仅读取而不清空 `self.error_metrics`。
3. **累积机制的数学后果**（[`examples/sb/scoring_metric.py#L11-L34`](https://github.com/emo-box/EmoBox/blob/39c306b37302e6696d4622e23da2d32418a30491/examples/sb/scoring_metric.py#L11-L34)）：
   `go_through_error_metrics(error_metrics)` 无去重地沿 `axis=0` 拼接 `self.error_metrics` 中的所有 batch 预测与标签。因此当依次评测第 $1, 2, \dots, t$ 个 checkpoint 时（每次遍历同一份含 $N$ 条样本的测试集）：
   - 实际送入 `sklearn.metrics` 的样本数线性增长为 $t \cdot N$（并被 `WriteScore` 原样写入 `test_scores/epoch_{t}.txt` 的 `Sample [K]` 字段）；
   - 记录的准确率 $\text{WA}_{\text{logged}}(t) = \frac{1}{t}\sum_{j=1}^t \text{WA}_{\text{true}}(j)$ 与 $\text{UA}_{\text{logged}}(t) = \frac{1}{t}\sum_{j=1}^t \text{UA}_{\text{true}}(j)$ 是前 $t$ 个 epoch 的**累积平均**（包含前期未收敛/warmup 轮次）；
   - 即使原始测试集样本数很小（如 $N=100$ 或 $N=240$），累积 $t$ 轮后有效分母变为 $tN$（100 轮时可达 $10{,}000$ 或 $24{,}000$），分辨率细化至 $\le 0.01\%$；同时对类别严格均衡的测试集，每类样本数按同比例变为 $t \cdot (N/C)$，因此 **`UA == WA` 恒等式在累积后依然严格成立**。

### 观察 2：仓库真实测试集划分与 Table 4 / Table 5 的网格不可达核查

以下测试集规模均直接读取自仓库 `data/` 目录（全部 32 个语料库的 `.json` 与 `.jsonl` 测试集条目数完全一致，见 [`evidence/verification_report.json`](evidence/verification_report.json)）：

1. **Table 4 · URDU（`data/urdu/fold_1/urdu_test_fold_1.jsonl`：单折，$N = 100$，Angry/Happy/Neutral/Sad 严格各 25 条）**：
   - 单次评估下，任意 WA 必为 $k/100 \times 100\% = k.00\%$（**精确整数百分比**），且因四类等量必有 `UA == WA`。
   - 论文 Table 4 报告的 10 个模型结果中，**10/10 均严格满足 `UA == WA`**，但 **10/10 均为非整数百分比**（0/10 落在整数网格上）：
     `wav2vec 2.0 base: 87.50`, `HuBERT base: 88.41`, `HuBERT large: 81.75`, `WavLM base: 82.82`, `WavLM large: 86.61`, `data2vec base: 65.42`, `data2vec large: 64.81`, `data2vec 2.0 base: 69.97`, `data2vec 2.0 large: 78.10`, `Whisper large v3: 82.52`。
   - 即使假设对少量重复运行取平均（分母 $100M$），$M=2, 3, 4, 5, 10$ 分别最多仅能容纳 `1/10, 0/10, 2/10, 0/10, 2/10` 个模型；仅单个模型 `data2vec 2.0 base`（`69.97%`）就至少要求 $M \ge 29$。而在 `train.py` 100 个 epoch 累积下（$M \le 100$），全部 10/10 均自然可达且自动保持 `UA == WA`。
2. **Table 4 · TESS（`data/tess/fold_1/tess_test_fold_1.jsonl`：单折，$N = 700$，7 类严格各 100 条）**：
   - 10/10 模型满足 `UA == WA`，但 **9/10** 个 WA 落在 $k/700$ 网格（步长 $0.1429\%$）之外（仅 `HuBERT large` 的 `99.86%` 对应 $699/700 = 99.8571\%$）。
   - 最突出的是 **`Whisper large v3` 报告 `UA = 99.96%`、`WA = 99.96%`、`F1 = 99.96%`**：在 700 条样本上，高于 `99.86%` 的唯一单次合法值是 `100.00%`（0 错），`99.96%` 隐含 $700 \times 0.04\% = 0.28$ 个错误。数学上，任何含至少 1 个错误且四舍五入至 `99.96%`（$\ge 99.955\%$）的比率都要求 $1/D \le 0.00045 \implies D \ge 2{,}223$，即**至少需要 4 轮 700 样本的累积**（例如 1 轮错 1 条 + 后 3 轮全对可得 $2799/2800 = 99.9643\% \to 99.96\%$，或 100 轮累计错 28 条可得 $69972/70000 = 99.9600\%$）。
3. **Table 4 其余单折小样本数据集**：在全部 12 个测试集规模 $N < 1000$ 的单折数据集（URDU 100、Oreau 104、AESDD 149、MESD 214、RESD 280、EMNS 291、eNTERFACE 312、MER2023 411、TurEV-DB 432、ASED 616、TESS 700、ShEMO 707）上，共有 **114/120（95.0%）** 个 WA 单元格落在单次 $k/N$ 网格之外（其中 URDU、Oreau、AESDD、MESD、EMNS、eNTERFACE、MER2023 全部为 10/10 离网）。
4. **Table 5 · 跨语料测试（`data/track2/{IEMOCAP,MELD,RAVDESS,SAVEE}_selected_balenced.jsonl`：每集严格 $N = 240$，4 类各 60 条）**：
   - 在 $N=240$ 网格（步长 $1/240 = 0.4167\%$）下，全部 120 个单元格中有 **117/120（97.5%）** 离网，仅 3 个单元格（`22.50`、`29.58`、`30.42`）落在网格 $\pm 0.005\%$ 容差内——与两位小数随机均匀分布的理论期望命中数 $120 \times 240 / 10000 = 2.88$ 几乎完全一致。
   - 按训练语料拆分，即使在本身仅含**单折**的 MELD 训练集（`Train=M`）上，仍有 **29/30** 单元格不在 $k/240$ 网格上（`Train=I: 29/30`、`Train=R: 30/30`、`Train=S: 29/30`）；小倍乘假设 $M \in \{2, 3, 4, 5, 10\}$ 最多仅能容纳 38/120 格，须至 $M \ge 40$（即 100 epoch 累积区间内）才能覆盖 120/120 格。

---

## 三、第三方复现步骤

随附脚本 [`evidence/verify_emobox_metrics.py`](evidence/verify_emobox_metrics.py) 仅依赖 **Python 3 标准库**（无需 GPU、PyTorch、SpeechBrain、scikit-learn 或音频数据），可在 1 秒内完成：(1) `train.py` 与 `scoring_metric.py` 的 AST 静态审计；(2) 提取原样 AST 方法执行确定性多 epoch 评测复现；(3) 核查仓库全部 32 个语料库及 `track2` 的真实 JSONL 划分与 Table 4 / Table 5 网格可行性：

```bash
git clone --depth 1 https://github.com/emo-box/EmoBox.git
git -C EmoBox rev-parse HEAD
# 预期: 39c306b37302e6696d4622e23da2d32418a30491

# 仅需克隆仓库（零外部依赖，核查代码、原样复现及 URDU/TESS/Table 5）：
python3 evidence/verify_emobox_metrics.py --repo ./EmoBox

# 可选：同时下载 arXiv:2406.07162v1 LaTeX 源码，交叉校验全部 32 个数据集的 Table 4 与 Table 5：
curl -sL https://arxiv.org/e-print/2406.07162v1 -o 2406.07162v1.tar.gz
tar -xzf 2406.07162v1.tar.gz template.tex
python3 evidence/verify_emobox_metrics.py \
  --repo ./EmoBox \
  --tex ./template.tex \
  --out ./verification_report.json
```

关键原样 AST 复现输出摘要（完整 JSON 见 [`evidence/verification_report.json`](evidence/verification_report.json)）：

| 复现场景（运行 `39c306b` 原样 `EmoIdBrain.evaluate` + `scoring_metric`） | Epoch | 单轮真实样本数与 WA | 原样代码实际记录 `Sample [K]` | 原样代码实际记录 WA / UA（2 位小数） | 偏差 |
| --- | --- | --- | --- | --- | --- |
| URDU 规模（$N=100$，4 类各 25，单轮准确率逐轮上升） | 1 | `100` / `60.00%` | `100` | `60.00%` / `60.00%` | `0.00 pp` |
| URDU 规模 | 2 | `100` / `80.00%` | `200` | `70.00%` / `70.00%` | `-10.00 pp` |
| URDU 规模 | 3 | `100` / `90.00%` | `300` | **`76.67%`** / **`76.67%`**（非整数且 `UA==WA`） | `-13.33 pp` |
| URDU 规模 | 4 | `100` / `95.00%` | `400` | **`81.25%`** / **`81.25%`**（非整数且 `UA==WA`） | `-13.75 pp` |
| TESS 规模（$N=700$，7 类各 100；Epoch 1 错 1 条，Epoch 2–4 全对） | 1 | `700` / `99.86%` | `700` | `99.86%` / `99.86%` | `0.00 pp` |
| TESS 规模 | 4 | `700` / `100.00%` | `2800` | **`99.96%`** / **`99.96%`**（复现单轮不可达的 `99.96%`） | `-0.04 pp` |

---

## 四、证据边界、替代解释与局限

1. **证据能明确说明什么**：
   - 官方仓库当前 `main`（`39c306b`）中的 [`examples/sb/train.py`](https://github.com/emo-box/EmoBox/blob/39c306b37302e6696d4622e23da2d32418a30491/examples/sb/train.py) 存在确定性实现缺陷：`on_stage_start` 在 `for checkpoint in checkpoints:` 循环外仅调用一次，导致多 checkpoint 评测时 `self.error_metrics` 不断累积跨 epoch 预测结果，日志与得分文件给出的并非对应单个 checkpoint 的测试集性能。
   - 论文 `arXiv:2406.07162v1` / INTERSPEECH 2024 正式版及官方榜单中的 Table 4（URDU 10/10 非整数且 `UA == WA`、TESS `99.96%` 要求分母 $\ge 2{,}223$、全部 12 个 $N<1000$ 单折数据集 114/120 离网）与 Table 5（117/120 离网，含单折训练 `Train=M` 的 29/30 离网）与单次测试集评估在数学上不兼容，而与 `examples/sb/train.py` 的跨 epoch 累积机制高度一致。
   - 注：仓库另行提供的独立评测工具类 `EmoBox/EmoEval.py` 对单次传入的预测列表直接计算指标，**不受**上述循环缺陷影响。
2. **还有哪些可能成立的替代解释（区分观察与猜测）**：
   - **未记录的大规模多种子或跨轮次平均**：论文 Sec. 3.1 未提及多种子平均，且全部 12 个 `examples/sb/hparams/*.yaml` 均硬编码单一随机种子 `seed: 1993`（README 示例命令为 `--seed 1234`）。小规模多种子平均（$M \le 10$）无法解释 URDU（单个模型即需 $M \ge 29$）与 Table 5（$M=10$ 仅覆盖 38/120）；理论上，若作者在未披露的内部流程中对几十个随机种子或几十个 checkpoint 的指标主动取平均，也能产生类似高密度小数，但此类汇总口径未在论文中声明，且与 `examples/sb/train.py` 现成的无意缺陷相比缺乏公开依据。
   - **超参数网格平均**：论文 Sec. 3.1 明确声明从 $2 \times 2 = 4$ 组超参数中**选取最优配置**呈现（*"selected for presentation"*），即便误取 4 组均值（$M=4$），仍仅能覆盖 URDU 的 2/10 与 Table 5 的 11/120。
   - **跨语料多折训练平均**：IEMOCAP（5 折）、RAVDESS（6 折）、SAVEE（4 折）含多折，若按多折模型结果求平均可细化步长；但单折的 MELD 训练列（`Train=M`）同样有 29/30 离网，且语料内单折的 URDU 与 TESS 不存在多折平均。
   - **缺失音频 / 特征过滤（`dataset_prepare.py:check_exists`）**：若实验时部分音频特征缺失导致实际测试样本数 $N' < N$，可能会改变网格步长（例如 `eNTERFACE` 在 Table 4 中有 8/10 出现 `UA != WA`，提示可能存在个别样本缺失或微调）。但对于 URDU（10/10 严格 `UA == WA`，且穷举全部均衡子集 $4m \le 100$ 最多仅拟合 1/10 模型）以及 TESS `99.96%`（数学上要求 $D \ge 2{,}223 > 700$），缺失样本无法解释观测现象。
   - **对模型数值与排名的实际影响方向与幅度未知**：仓库未公开原始 `train_log.txt` / `test_scores/` 日志及跨语料评测脚本，因此我们无法从公开材料直接还原作者究竟取了哪个 epoch 的累积值，也无法断言修复缺陷后各模型（如 Whisper large v3 与 WavLM large）的绝对分数或相对排名会如何变化。理论上，将早期未收敛（含前 10 轮 warmup）epoch 混入累积预测通常会**拉低**后期收敛良好的 checkpoint 的报告准确率，且对收敛快慢不同的模型影响不均，但这需在原始音频与特征上重跑全部实验后方可量化。
3. **亲自核对与未做实验声明**：
   - **已亲自核对**：全新克隆 `emo-box/EmoBox@39c306b`，通读 `examples/sb/train.py`、`examples/sb/scoring_metric.py`、`examples/sb/dataset_prepare.py`、`examples/sb/environment.yml`、`examples/sb/hparams/*.yaml`、`EmoBox/EmoDataset.py`、`EmoBox/EmoEval.py` 及 `README.md`；核对 `speechbrain==0.5.16` 源码中 `Checkpointer.save_checkpoint` 与 `Brain.evaluate` 实现；解析仓库全部 32 个语料库折划分与 `data/track2/` 全部 4 个测试集文件；下载并交叉核对 `arXiv:2406.07162v1`（PDF 与 LaTeX 源码）、ISCA INTERSPEECH 2024 正式 PDF（`doi:10.21437/Interspeech.2024-788`）与官方榜单页面；检索全部 GitHub Issues/PRs 与 `paper-broadside` 登记库；运行 AST 静态核查与原样代码确定性复现脚本。
   - **未做实验**：未下载 32 个第三方受许可语音语料库原始音频，未提取 10 个预训练模型特征，未重新训练 32 × 10 语料内及 4 × 3 × 10 跨语料模型，因此**不报告**修复后的替代基准分数或修订排名。

---

## 五、附件清单与许可

| 相对路径 | 来源 | 用途 | 公开范围与许可 |
| --- | --- | --- | --- |
| [`evidence/verify_emobox_metrics.py`](evidence/verify_emobox_metrics.py) | 本次调查原创脚本 | AST 审计 `train.py` / `scoring_metric.py`、执行原样代码多 epoch 累积复现、核查仓库真实 JSONL 划分与 Table 4 / Table 5 网格可行性 | 仅含公开仓库与论文核查逻辑，零外部依赖，不含个人信息或受限材料；按 **MIT** 许可公开 |
| [`evidence/verification_report.json`](evidence/verification_report.json) | 运行上述脚本在 `emo-box/EmoBox@39c306b` 与 `arXiv:2406.07162v1` `template.tex` 上生成的结构化结果 | 便于审阅者免环境直接核对 AST 审计行号、复现数值、测试集划分与 Table 4 / Table 5 离网统计 | 已检查脱敏，不含本地路径、用户名或论文原文拷贝；按 **CC BY 4.0** 许可公开 |

---

## 六、AI 参与、独立性与利益关系披露

- **AI 参与**：本次源码审计、论文 LaTeX/PDF 数值比对、全部 32 语料库与 `track2` 划分解析、复现脚本编写与报告起草由 AI 助手（Antigravity / Gemini）辅助完成，随后交由操作者亲自核对所有代码行号、论文原文、脚本运行结果与拟公开表述后决定是否提交。
- **独立性与上游关系**：经检索 `emo-box/EmoBox` 全部公开 Issues 与 PRs 以及 `paper-broadside` 登记库，本次审计涉及的 `examples/sb/train.py` 未重置 `self.error_metrics` 问题及 Table 4 / Table 5 网格可行性交叉核查尚未见上游公开记录，为直接核对官方仓库与论文源码得出的独立发现。
- **利益关系**：与被核查论文作者、机构及任何语音情感识别基准或模型均无利益关联。
