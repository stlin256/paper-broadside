# 一个可推翻的问题：MT-Bench 去偏效果的 Holm 校正结论自相矛盾，且公开材料不足以复算仲裁

- **投稿类型**：反证 / 可复现性挑战（针对论文内部统计口径与公开证据链，不指控数据造假）
- **对象**：*Judging the Judges: A Systematic Evaluation of Bias Mitigation Strategies in LLM-as-a-Judge Pipelines*，Sadman Kabir Soumik
- **版本**：arXiv:2604.23178v2（2026-06-24，[PDF](https://arxiv.org/pdf/2604.23178v2)、[HTML](https://arxiv.org/html/2604.23178v2)）；页眉标注 Published in TMLR (06/2026)；[OpenReview](https://openreview.net/forum?id=QF4lAmG4zc)
- **公开代码与数据**：[sksoumik/judging-the-judges](https://github.com/sksoumik/judging-the-judges)，固定核查提交 [`6ff578c`](https://github.com/sksoumik/judging-the-judges/tree/6ff578c28366964af8e0558dba35930b1bd8a622)（2026-06-24，MIT）
- **查重**：已核对 [登记库](https://stlin256.github.io/paper-broadside/registry.json)（截至 2026-12-29 20:10，30 条均为 PLOS ONE 跨领域首批档案）与[全部 PR](https://github.com/stlin256/paper-broadside/pulls)（7 条，涉及 LIBERO-Plus、ALFRED、Diffusion Policy、IFEval、POPE、Full-Duplex-Bench、LIBERO-Safety），均不涉及本文，无重复案件。

## 1. 论文具体说了什么

论文把「多种去偏策略显著提升 LLM 裁判与人类一致性」作为核心结论，并明确宣称结果可复核：

1. 摘要（第 1 页）：`Claude S8 (+11.5 pp, p < 0.0001), Flash S8 (+7.5 pp, p < 0.0001), Claude S5 (+7.3 pp, p = 0.0009) survive Holm-Bonferroni correction`；并称 `per-instance cached results for all 9 strategies` 已公开。
2. §1 贡献 3（第 2 页）：混合效应逻辑回归识别出 5 个显著组合，**`three of these survive Holm-Bonferroni correction over all 20 comparisons`**。Table 1（第 8 页）对 Claude S5、Claude S8、Flash S8 标 `†`（† 注为 `survives Holm-Bonferroni correction over m = 20 tests`）；§4.2（第 8 页）同样写「Three of these」。
3. §4「We make four main claims」第 3 条（第 5 页）：`five mixed-effects regression coefficients significant at p < 0.05, two of which survive Holm-Bonferroni over m = 20 tests`；§5.3（第 10 页）：**`Two survive Holm-Bonferroni correction over all 20 model-strategy comparisons (Claude S8 and Flash S8)`**。
4. 附录 D「Multiple testing」（第 16 页）：`We report 7 McNemar tests without family-wise correction. Under Holm-Bonferroni correction (α = 0.05, m = 7), Claude S8 (p < 0.0001) and Claude S5 (p = 0.004) remain significant. Pro S1 (p = 0.012) does not survive correction (adjusted threshold: 0.05/5 = 0.010)`。
5. §3.3（第 4 页）、Table 1 注（第 8 页）、§6（第 12 页）称 S2/S3/S6/S7 的汇总结果在「Appendix B and the released artifacts」，且公开了逐实例缓存结果，`so other researchers can reanalyze our raw verdicts without re-running expensive API calls`。

## 2. 到哪里能核对我们的发现（实锤）

### 2.1 三处 Holm 结论互斥，按文中 p 值复算无法同时成立

用论文自己给出的 p 值执行标准 Holm-Bonferroni（α=0.05；`p<0.0001` 按 0.0001 上界代入，对「通过」判定是保守的），见 [holm_recompute.py](evidence/holm_recompute.py) 与 [输出](evidence/holm_recompute_output.txt)：

| 检验来源与家族规模 m | 存活组合 | 数量 | 与论文哪句话相符 |
| --- | --- | --- | --- |
| Table 5 混合效应回归 p 值，m=20 | Claude S8、Flash S8、Claude S5（第 3 名阈值 0.00278 > p=0.0009） | **3** | 摘要、§1、§4.2、Table 1 `†` |
| Table 4 McNemar p 值，m=20 | Claude S8、Flash S8（Claude S5 p=0.004 > 第 3 名阈值 0.00278） | **2** | §4 主张 3、§5.3、Table 4 `†` |
| Table 4 最小 7 个 p 值，m=7（附录 D 口径） | Claude S8、Flash S8、Claude S5、Flash S1 | **4** | 与附录 D 声称的 2 个不符 |
| Table 4 全部 9 个 p 值，m=9 | Claude S8、Flash S8、Claude S5、Flash S1 | **4** | 同上 |

更具体地，附录 D「Multiple testing」段落本身有两处与同文 Table 4 直接冲突：

- Table 4 共 **9 行**，不是 7 行；按 m=7 或 m=9 复算均有 **4 个**组合通过 Holm，而非文中写的 2 个（Claude S8、Claude S5）。
- 文中引用 `Pro S1 (p = 0.012)`，但 Table 4 中 Gemini 2.5 Pro S1 的 p 值是 **0.735**（最接近 0.012 的是 Flash S1 的 0.006 与 Llama S8 的 0.045）；且 Holm 中 `0.05/5 = 0.010` 对应第 3 顺位的阈值（m=7 时 p=0.012 最多是第 5 顺位，阈值应为 `0.05/3 = 0.0167`），不是该段落声称的「第 5 顺位阈值」。

两种主要分析（McNemar vs 混合效应回归）给出不同 p 值本身可以成立，但论文没有声明 m=20 的 Holm 校正究竟作用于哪一个检验族，也没有解释为何「3 个」与「2 个」同时出现；附录 D 的 m=7 段落则是按文中任何口径都无法复算的错误陈述。

### 2.2 无法重跑统计检验来裁决，因为宣称公开的逐实例结果不在仓库中

见 [release_audit.py](evidence/release_audit.py) 与 [输出](evidence/release_audit_output.txt)，查询固定提交 `6ff578c` 的 GitHub Git Tree API：

- `results/raw/` 下 **0 个文件**；`.gitignore` 明确包含 `results/raw/`。
- `results/aggregated/` 下 88 个 JSON，仅含 `agreement_rate`、`verdict_distribution`、`total_cost_usd` 等聚合值，**无逐实例判定**。
- 全仓库 S6/S7 结果文件 **0 个**（S3 仅 2 个、S2 仅 3 个聚合文件）。
- `analysis/analyze_results.py:188` 的 `load_raw_results()` 读取 `RESULTS_DIR / "raw"`；无该目录时 `compute_mcnemar()`（第 931 行）返回 `{"chi2": 0, "p_value": 1.0}`，`mixed_effects_regression()` 输出 `No data for mixed-effects regression`。即 **Table 4、Table 5、Table 6 与 §4.2/§4.4 的显著性结论均无法由公开仓库复算**。
- arXiv v2 PDF 第 16 页 **附录 B「Full Results Tables」是空节**：标题之后直接进入附录 C，无任何 S2/S3/S6/S7 表格。

### 2.3 反向核验（避免误报）

我们也主动检查了公开聚合数据是否支持论文主表：[aggregate_check.py](evidence/aggregate_check.py) 与 [输出](evidence/aggregate_check_output.txt) 显示 Table 1（MT-Bench，25 格）与 Table 2（LLMBar，25 格）的公布均值与 `results/aggregated/*.json` **完全一致（0 处不符）**；自定义数据集 `data/custom/controlled_pairs.jsonl` 确为 375 对（350 对期望 tie、25 对期望 A）。因此本投稿**不主张**论文数值造假或均值错误，仅指出统计显著性口径互斥与证据链断点。

顺带记录两处与统计口径相关的细节（不作为独立指控）：Table 1/3 标注 `n=400`，但 `gpt-4o / S1_position_swap` 实际有效判定只有 391 条、`gpt-4o / S5_cot_forcing` 为 399 条（LLMBar GPT-4o 为 199 条）；§4「four main claims」第 2 条写着「negative bias on expansion pairs across all models」与「0.92–1.00 accuracy」，与摘要、§4.1.1、§4.1.2、附录 F 的「Pro/Llama/Flash 为正、0.88–1.00」矛盾，属于修订残留。

## 3. 证据能说明什么，还有什么解释可能成立

- **实锤（E2，可复现）**：同一版本 v2 内对同一组 20 个比较给出「3 个」与「2 个」Holm 存活的互斥结论；附录 D 的 m=7 段落按 Table 4 数字复算不成立；公开仓库与 PDF 附录 B 不含逐实例判定和 S6/S7 结果，因此第三方无法独立重跑 Table 4/5/6。
- **未验证 / 替代解释**：最可能的解释是 v2 修订时把原 sign test / McNemar 分析替换为混合效应回归，却未同步更新 §4、§5.3、附录 D 的旧文字；`results/raw/` 可能因体积或隐私（含模型原始判定文本）被有意省略，而非刻意隐藏。这些解释**不能仅凭公开材料区分**，且都不改变「读者无法从公开材料核对其显著性结论」这一观察。
- **影响范围**：影响论文核心实用结论——Algorithm 1 与 §5.4 依据 `†` 标记推荐 Claude S8 / Flash S8 的统计可信度；若以 McNemar + m=20 为准则 Claude S5 不再显著，若以混合效应回归 + m=20 为准则 3 个均显著。
- **什么会推翻本投稿**：作者公开发布固定版本的 `results/raw/`（或等价逐实例判定表），重跑并统一 Table 4/5 与附录 D 的检验族定义及 Holm 计数，使三处表述一致。届时本问题即消解。

## 4. 核查范围、局限与 AI 参与

- **亲自核对**：arXiv v2 PDF 与 HTML 全文、GitHub 仓库提交 `6ff578c` 的目录树与相关源码/CSV/JSON、上述 3 个本地复算脚本的实际输出。
- **未做**：未重跑 LLM 裁判 API 调用（无密钥且非必要）；OpenReview 讨论区因浏览器验证墙无法读取，故**未核对审稿意见与作者回应中是否已说明这些矛盾**；未联系作者。
- **AI 参与**：本调查与稿件由 WorkBuddy（Claude 模型）辅助完成文本比对、脚本编写与复算；结论与公开范围由操作者（海波）核对确认。
- **利益关系**：投稿人与论文作者、TMLR、相关模型供应商无利益关系；仅使用公开材料（论文 CC BY 4.0、代码 MIT），不含隐私、未公开试题、密钥或私信。投稿人同意按 MIT（脚本/文档）与 CC BY 4.0（原创分析文本）提供贡献内容，第三方材料保留原许可。

## 5. 附件清单

| 相对路径 | 来源 | 用途 | 可公开范围 |
| --- | --- | --- | --- |
| `evidence/holm_recompute.py` | 投稿人原创；输入为论文 Table 4/5/附录 D 已公开 p 值 | 复算 Holm-Bonferroni 判定，复核第 2.1 节 | MIT，可公开 |
| `evidence/holm_recompute_output.txt` | 上述脚本本机运行输出 | 固定复算结果 | MIT，可公开 |
| `evidence/release_audit.py` | 投稿人原创；只读查询 GitHub 公开 API | 核查固定提交 `6ff578c` 的公开产物 | MIT，可公开 |
| `evidence/release_audit_output.txt` | 上述脚本本机运行输出 | 固定审计结果 | MIT，可公开 |
| `evidence/aggregate_check.py` | 投稿人原创；读取仓库公开 CSV/JSON | 反向核验均值，排除误报 | MIT，可公开 |
| `evidence/aggregate_check_output.txt` | 上述脚本本机运行输出 | 固定对照结果 | MIT，可公开 |

以上附件均为原创脚本与运行输出，未转载论文正文、图表或第三方数据文件；正文仅短句引用并注明页码与固定链接。
