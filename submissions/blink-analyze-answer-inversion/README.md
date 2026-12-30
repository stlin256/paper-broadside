# BLINK (ECCV 2024, arXiv:2404.12390v4) · `analyze_answer` 空白分词交集覆写 GPT-4o 在 Jigsaw 中 19 验证 / 21 测试条粗体终答（验证集 55.33% → 65.33%）

## 1. 核查对象与原文位置

- **论文**：Xingyu Fu, Yushi Hu, Bangzheng Li, Yu Feng, Haoyu Wang, Xudong Lin, Dan Roth, Noah A. Smith, Wei-Chiu Ma, Ranjay Krishna. *BLINK: Multimodal Large Language Models Can See but Not Perceive*.
  - **ECCV 2024 正式会议版**：LNCS pp. 148–166（DOI [`10.1007/978-3-031-73337-6_9`](https://doi.org/10.1007/978-3-031-73337-6_9)；[ECVA 公开 PDF](https://www.ecva.net/papers/eccv_2024/papers_ECCV/papers/03356.pdf)，**§4.1 p. 11** 与 **Table 1 p. 12**）。
  - **arXiv 预印本（含完整附录）**：[`arXiv:2404.12390v4`](https://arxiv.org/abs/2404.12390v4)（2024-07-03，[PDF](https://arxiv.org/pdf/2404.12390v4)），**§4.1 p. 11**、**Table 1 p. 12**（测试集）、**Appendix `Evaluation Prompts` pp. 21–22**、**Table 4 p. 24**（验证集分任务明细，对应源码 `Tables/val_results.tex`）。
- **论文报告的关键数值（GPT-4o 对比 GPT-4V / GPT-4 Turbo）**：
  - **Table 1（测试集，p. 12）**：GPT-4o 在 `Validation (1,901)` 均值 **60.04%**、`Test (1,906)` 均值 **59.03%**；在两项三图二选一任务上，`Visual Similarity (136)` 为 **65.44%**（GPT-4V 与 GPT-4 Turbo 均为 **83.09%**），`Jigsaw (150)` 为 **58.00%**（GPT-4V 为 **62.67%**，GPT-4 Turbo 为 **66.00%**）。
  - **Table 4（验证集，arXiv v4 p. 24）**：GPT-4o 的 `Jigsaw (150)` 为 **55.33%**（GPT-4V **70.00%**，GPT-4 Turbo **69.33%**），`Visual Similarity (135)` 为 **72.59%**（GPT-4V **78.52%**，GPT-4 Turbo **80.74%**），14 任务宏平均 **60.04%**。
- **官方代码与公开输出（固定提交 `529b0ba0`）**：[`zeyofu/BLINK_Benchmark`](https://github.com/zeyofu/BLINK_Benchmark/tree/529b0ba055416dea5df79d594e7f62a910d8a308)（Apache-2.0）
  - [`eval/test_benchmark.py#L10-L44`](https://github.com/zeyofu/BLINK_Benchmark/blob/529b0ba055416dea5df79d594e7f62a910d8a308/eval/test_benchmark.py#L10-L44)（`analyze_answer`，自 2024-04-18/05-15 起保持该规则逻辑，早于 2024-07-02 合入 GPT-4o / GPT-4 Turbo 输出的提交 `90490185a7`）
  - [`eval/evaluate.py#L48-L87`](https://github.com/zeyofu/BLINK_Benchmark/blob/529b0ba055416dea5df79d594e7f62a910d8a308/eval/evaluate.py#L48-L87)（入口设置为 `split = 'val'`，执行严格字符串相等 `predictions[idx] == gold_answer`）
  - [`eval/multiple_choice.py`](https://github.com/zeyofu/BLINK_Benchmark/blob/529b0ba055416dea5df79d594e7f62a910d8a308/eval/multiple_choice.py)（`match_multiple_choice`）
  - [`eval/val_answers.json`](https://github.com/zeyofu/BLINK_Benchmark/blob/529b0ba055416dea5df79d594e7f62a910d8a308/eval/val_answers.json)、[`eval/saved_outputs/`](https://github.com/zeyofu/BLINK_Benchmark/tree/529b0ba055416dea5df79d594e7f62a910d8a308/eval/saved_outputs) 与 [`eval/saved_test_predictions/`](https://github.com/zeyofu/BLINK_Benchmark/tree/529b0ba055416dea5df79d594e7f62a910d8a308/eval/saved_test_predictions)（重点：[`GPT4o/Jigsaw.json`](https://github.com/zeyofu/BLINK_Benchmark/blob/529b0ba055416dea5df79d594e7f62a910d8a308/eval/saved_outputs/GPT4o/Jigsaw.json)、[`GPT4o/Visual_Similarity.json`](https://github.com/zeyofu/BLINK_Benchmark/blob/529b0ba055416dea5df79d594e7f62a910d8a308/eval/saved_outputs/GPT4o/Visual_Similarity.json)）。
- **查重与边界**：截至 2026-12-29，已核对 `stlin256/paper-broadside` 登记库与全部已有 PR 及 `zeyofu/BLINK_Benchmark` 全部 15 条 Issues（#1–#15），未见针对 `analyze_answer` 空白分词覆写终答的记录。本次核查仅审计官方公开代码与公开存档，未重跑任何模型推理、GPT-3.5 回退或 EvalAI 测试集评分，亦未触及未公开的测试集标准答案。

---

## 2. 核心主张（严格限定于公开证据可验证范围）

在 BLINK（ECCV 2024 / `arXiv:2404.12390v4`）及其固定版本官方仓库 `zeyofu/BLINK_Benchmark@529b0ba0` 中，`eval/saved_outputs` 逐格复现了论文 Table 4 全部 **285 / 285 个单元格**（19 个模型 × 14 任务 + 验证集宏平均，0 偏差）。核查该存档与官方抽取函数 `analyze_answer`（`eval/test_benchmark.py#L25-L41`）可得以下分层次、可复核的观察：

1. **核心可验证观察（无需语义假设：去除粗体标记 `**` 即可复现终答被覆写）**：`analyze_answer` 在回退 GPT-3.5 之前，直接对未去 Markdown 符号与标点的空白分词集合求交（`set(all_choices).intersection(set(gpt_answer.split()))`）。在 **Jigsaw** 上，GPT-4o 有 **19 / 150 条验证集**与 **21 / 150 条测试集**回答在末段显式给出最终选项 `**(A) the second image**`（同时包含选项字母 `(A)` 与选项原文 `the second image`）。因为 `split()` 保留粗体星号，`"**(A)"` 不在 `['(A)', '(B)']` 内，末段交集 `intersect_last` 为空，而前文 `the second image (B)` 中的 `"(B)"` 使全文交集 `intersect == ['(B)']`，规则分支遂跳过 GPT-3.5 并输出 **`(B)`**。在 GPT-4o 全部 14 项任务（val + test）中，**仅执行去掉粗体标记 `**` 这一条操作再运行相同规则逻辑**，恰使这 **19 条 Jigsaw 验证集**与 **21 条 Jigsaw 测试集**末段单独匹配到 `(A)`（其余 13 项任务变更均为 0 条）。仅按这一条无歧义规则重计，GPT-4o 的 Jigsaw 验证集准确率由 **55.33%（83/150）变为 65.33%（98/150，+10.00 个百分点；17 题真值 `(A)`、2 题 `(B)`）**，14 任务验证集宏平均由 **60.04% 变为 60.76%（+0.71 个百分点）**。
2. **扩展敏感性重算（显式依赖“按图像序号优先重解析”假设，不直接断定模型意图）**：在 Jigsaw 与 Visual Similarity 两项三图二选一任务中（选项为 `(A) the second image` 与 `(B) the third image`），除上述明确粗体终答外，还存在大量末段无单独选项行、但在文字与括号之间出现张力的回答（文字指向“第二张图”却在括号写 `(B)`，或文字指向“第三张图”且括号写 `(C)` 并被回退抽为该二选题不存在的越界选项 `(C)`）。**在“按图像序号优先重解析”这一显式假设下**（即将“文字指向第二张图 + 括号 `(B)`”按 `(A)` 重解析、“文字指向第三张图 + 越界 `(C)`”按 `(B)` 重解析），与公开存档 `prediction` 不同的条数为：
   - **Jigsaw**：验证集 **31 / 150 条（20.67%）**（含第一层 19 条明确粗体终答、10 条文字指向第二张图但括号写 `(B)`、2 条文字指向第三张图且存档抽为越界 `(C)`），测试集 **35 / 150 条（23.33%）**（21 + 12 + 2）。**在该假设下的验证集重算值**为：仅重解析 `split()` 分支 29 条得 **68.00%（102/150）**，再计入 2 条越界 `(C)` 得 **68.67%（103/150）**。
   - **Visual Similarity**：验证集 **28 / 135 条（20.74%）**（22 条文字指向第二张图但括号写 `(B)` + 6 条文字指向第三张图且存档抽为越界 `(C)`），测试集 **36 / 136 条（26.47%）**（32 条 `split_last` + 1 条 `test_Visual_Similarity_93` 回退判 `(B)` + 3 条越界 `(C)`）。**在该假设下的验证集重算值**为：仅重解析 `split()` 分支 22 条得 **81.48%（110/135）**，再计入 6 条越界 `(C)` 得 **82.22%（111/135）**。
   - **两任务合并在该假设下的 14 任务验证集宏平均重算值**为 **61.58%**（仅 `split()` 分支）或 **61.68%**（含越界 `(C)`）。上述 68.67%、82.22% 与 61.68% 均属**按图像序号优先重解析假设下的重算值**，不能直接等同于无歧义的模型真实意图。
3. **同源函数的跨模型双向观察与验证/测试范围区分**：
   - **反向（假阳性）格式覆写**：在 `GPT-4 Turbo` 的 `IQ_Test` 验证集上，同一粗体+标点空白分词机制覆写了 2 条以 `**(C) picture C**.` 结尾的回答（`val_IQ_Test_10` 与 `val_IQ_Test_36`），其中 `val_IQ_Test_36`（真值 `(A)`）被抽取为正文早先出现的 `(A)` 而计对，构成假阳性。
   - **未归一化长字符串与严格相等的适用边界**：`analyze_answer` 原样返回 `match_multiple_choice` 生成的带选项文本长字符串（如 `"(C) About the same"`、`"(C) Point C"`）。由于 [`eval/evaluate.py#L48-L87`](https://github.com/zeyofu/BLINK_Benchmark/blob/529b0ba055416dea5df79d594e7f62a910d8a308/eval/evaluate.py#L48-L87) 入口设为 `split = 'val'` 而测试集按[项目说明](https://github.com/zeyofu/BLINK_Benchmark/tree/529b0ba055416dea5df79d594e7f62a910d8a308#evaluation)交由 EvalAI 评分（EvalAI 端评分脚本未公开），公开材料可直接复核的是：**验证集上 8 个模型共有 33 条长字符串在 `eval/evaluate.py` 的严格相等下不匹配（其中 15 条首部前缀命中真值，含 Claude 3 OPUS 的 5 条）**；测试集存档（`eval/saved_outputs` 与 `eval/saved_test_predictions`）中另存在 **29 条**同类长字符串，**若 EvalAI 测试端采用相同的严格相等规则，则这 29 条同样不匹配**。

**可推翻条件**：如果作者说明论文 Table 4 的 GPT-4o 验证集数值并非由 `eval/saved_outputs` 生成（尽管二者在 285/285 格完全一致），或提供当时评估协议明确规定含 Markdown 粗体 `**(A) the second image**` 的终答行应判为 `(B)`，则第一层核心主张应予修正；若公开 EvalAI 测试端评分脚本并显示其对长字符串做了前缀归一化，则关于测试集 29 条长字符串的条件性提示不再适用。

---

## 3. 详细观察与可复核证据

### 3.1 `analyze_answer` 规则分支定位与对照

官方 [`eval/test_benchmark.py#L25-L41`](https://github.com/zeyofu/BLINK_Benchmark/blob/529b0ba055416dea5df79d594e7f62a910d8a308/eval/test_benchmark.py#L25-L41) 如下：

```python
intersect = list(set(all_choices).intersection(set(gpt_answer.split())))
intersect_last = list(set(all_choices).intersection(set(gpt_answer.split('\n\n')[-1].split())))
if gpt_answer in ["A", "B", "C", "D", "E"]:
    prediction = "(" + gpt_answer + ")"
elif gpt_answer in ['(A)', '(B)', '(C)', '(D)', '(E)']:
    prediction = gpt_answer
elif (len(intersect) != 1 and len(intersect_last) != 1) or len(intersect) < 1:
    choices = ['(A)', '(B)', '(C)', '(D)', '(E)']
    options = '\n'.join([f'{choices[i]} {d["choices"][i]}' for i in range(len(d['choices']))])
    extracted_answer = match_multiple_choice(f"{d['question']}\nSelect from the following choices", options, gpt_answer)
    prediction = extracted_answer
else:
    if len(intersect_last) == 1:
        intersect = intersect_last
        gpt_answer = gpt_answer.split('\n\n')[-1]
    prediction = intersect[0]
```

在 `Jigsaw` 与 `Visual Similarity` 中，`all_choices = ['(A)', '(B)']`（对应 Hugging Face `BLINK-Benchmark/BLINK` 提示词：`(A) the second image` / `(B) the third image`）。上述代码产生三类可复现行为：

1. **Markdown 粗体 / 标点使末段显式终答无法匹配 `all_choices`，转由全文交集捕获前文 `(B)`**：以 `val_Jigsaw_2` 与 `val_Jigsaw_4` 为最小对照——
   - `val_Jigsaw_2`（无粗体）：正文含 `the second image (B)`，末段为 `(A) the second image` → `intersect_last = ['(A)']` → 抽出 **`(A)`**。
   - `val_Jigsaw_4`（仅多出 `**...**`）：正文含 `the second image (B)`，末段为 `So, the answer is:\n**(A) the second image**` → `"**(A)"` 不在 `['(A)', '(B)']` 中，故 `intersect_last = []`，而全文 `intersect = ['(B)']` → 跳过 GPT-3.5，抽出 **`(B)`**（真值为 `(A)`）。
   - 对照 `Art_Style`（如 `val_Art_Style_2`）：正文同样出现 `the second image (B)`，但末段为无粗体的 `(A) the second image`，故 `intersect_last` 正常命中 `(A)`，验证集未发生粗体覆写。
2. **空白分词在散文结论中直接捕获 `(B)`**：当回答末段无单独选项行、仅写 `The second image (B) is most similar to the first image... whereas the third image (C)...` 时，由于 `(C)` 不在 `all_choices` 中，`set(['(A)', '(B)']) & set(fp.split())` 唯一命中 `'(B)'` 并跳过 GPT-3.5。
3. **GPT-3.5 回退既未限制合法选项范围，也未剥离选项后缀文本**：
   - 当回答仅出现 `the third image (C)` 时，`intersect` 为空进入 `match_multiple_choice`，但存档中记录了该二选题不存在的 **`"(C)"`**（Jigsaw 验证/测试各 2 条；Visual Similarity 验证 6 条、测试 3 条）。
   - 当回退返回 `"(C) About the same"`、`"(C) Point C"` 等带选项文本的长字符串时，`analyze_answer` 原样写入 `prediction`，在 `eval/evaluate.py#L51` 的严格相等比较中均无法匹配单字母括号格式 `"(C)"`。

### 3.2 全量复算结果与报告字段假设说明

运行 [`evidence/verify_blink_extraction.py`](evidence/verify_blink_extraction.py) 对 `zeyofu/BLINK_Benchmark@529b0ba0` 进行确定性复算（结构化结果见 [`evidence/verification_report.json`](evidence/verification_report.json)）：

- **论文 Table 4 逐格对齐**：由 `eval/saved_outputs/*/*.json` 计算的 19 模型 × 15 列共 **285 / 285 个单元格**与 `arXiv:2404.12390v4` Table 4 **完全一致（0 偏差）**。（附注：`eval/saved_val_predictions/GPT4V.json` 在 `val_Functional_Correspondence_26` 一题上为 `(D)`，与 `saved_outputs/GPT4V` 及真值 `(C)` 差 1 题，Table 4 的 `26.15 / 51.14` 对应 `saved_outputs`。）
- **规则分支兼容性**：在 GPT-4o 全部 14 项任务（val + test）上，复现 `analyze_answer` 规则分支的输出与存档 `prediction` **0 例偏差**（与该公开规则逻辑完全兼容；因仓库未附运行日志，无法仅凭离线复现排除其他等价后处理脚本）。
- **仅去粗体标记 `**` 复核**：在 GPT-4o 全部 14 项任务（val + test）上，仅执行 `fp.replace("**", "")` 后重跑相同规则分支（见报告 `strip_markdown_bold_only_recheck`），**恰且仅改变 Jigsaw 验证集 19 条与测试集 21 条**（全部由 `split_full` 的 `(B)` 变为 `split_last` 的 `(A)`），其余 13 项任务变更均为 0 条。
- **报告字段假设说明**：[`evidence/verification_report.json`](evidence/verification_report.json) 顶层 `methodology_assumptions` 与各任务 `assumption_note` 明确区分了两类字段——
  - `tier1_explicit_bold_override_count` 与 `tier1_strip_bold_only_*`：**不引入语义意图假设**，仅反映去除末段粗体 `**` 后的确定性规则匹配结果；
  - `total_diff_under_image_index_reparse`、`pred_dist_under_image_index_reparse` 与 `recomputed_*_under_image_index_hypothesis_*`：**显式采用“按图像序号优先重解析”假设**（即将散文 `the second image (B)` 按 `(A)`、越界 `(C)` 按 `(B)` 重解析），表示该假设下与公开存档不同的条数与重算得分，不构成对模型本意的直接证明。

#### 表 1：GPT-4o 在 Jigsaw 与 Visual Similarity 上的分层明细（区分明确粗体覆写与按图像序号优先重解析假设）

| 任务与划分 | 题数 N | 原存档分布 `(A)/(B)/(C)` | 按图像序号重解析分布 `(A)/(B)` | 分层子类（文本模式、规则分支与重解析映射） | 条数 | 验证集真值 `(A)/(B)` | 验证集净变化 |
| --- | ---: | --- | --- | --- | ---: | --- | ---: |
| **Jigsaw (val)** | 150 | 41 / 107 / 2 | 70 / 80 | **第一层（无需语义假设）**：末段显式 `**(A) the second image**`，去粗体即匹配 `(A)`（`split_full`: `(B)→(A)`） | **19** | 17 / 2 | **+15（55.33% → 65.33%）** |
| | | | | **第二层（图像序号假设）**：末段散文文字指第二张图、括号写 `(B)`（`split_last`: `(B)→(A)`） | **10** | 7 / 3 | +4 |
| | | | | **第二层（图像序号假设）**：末段散文文字指第三张图、括号写 `(C)` 且存档抽为越界 `(C)`（`gpt35`: `(C)→(B)`） | **2** | 1 / 1 | +1 |
| *Jigsaw (val) 按图像序号优先重解析合计* | *150* | *71.3% 为 (B)* | *53.3% 为 (B)* | *按图像序号优先重解析时，与存档不同的条数：31/150（20.67%）* | **31** | — | *假设下重算 +20（→ 68.67%）* |
| **Jigsaw (test)** | 150 | 41 / 107 / 2 | 74 / 76 | **第一层（无需语义假设）**：末段显式 `**(A) the second image**`，去粗体即匹配 `(A)`（`split_full`: `(B)→(A)`） | **21** | *隐藏* | *不可算* |
| | | | | **第二层（图像序号假设）**：末段散文文字指第二张图、括号写 `(B)`（`split_last`: `(B)→(A)`） | **12** | *隐藏* | *不可算* |
| | | | | **第二层（图像序号假设）**：末段散文文字指第三张图、存档抽为越界 `(C)`（`gpt35`: `(C)→(B)`） | **2** | *隐藏* | *不可算* |
| *Jigsaw (test) 按图像序号优先重解析合计* | *150* | *71.3% 为 (B)* | *50.7% 为 (B)* | *按图像序号优先重解析时，与存档不同的条数：35/150（23.33%）* | **35** | — | — |
| **Visual Similarity (val)** | 135 | 44 / 85 / 6 | 66 / 69 | **第二层（图像序号假设）**：末段散文文字指第二张图、括号写 `(B)`（`split_last`: `(B)→(A)`） | **22** | 17 / 5 | +12 |
| | | | | **第二层（图像序号假设）**：末段散文文字指第三张图、括号写 `(C)` 且存档抽为越界 `(C)`（`gpt35`: `(C)→(B)`） | **6** | 5 / 1 | +1 |
| *Vis. Sim. (val) 按图像序号优先重解析合计* | *135* | *63.0% 为 (B)* | *51.1% 为 (B)* | *按图像序号优先重解析时，与存档不同的条数：28/135（20.74%）* | **28** | — | *假设下重算 +13（→ 82.22%）* |
| **Visual Similarity (test)** | 136 | 29 / 104 / 3 | 62 / 74 | **第二层（图像序号假设）**：末段散文文字指第二张图、括号写 `(B)`（`split_last`: `(B)→(A)`） | **32** | *隐藏* | *不可算* |
| | | | | **第二层（图像序号假设）**：末段散文文字指第二张图、括号写 `(B)`（`gpt35`: `(B)→(A)`，`test_Visual_Similarity_93`） | **1** | *隐藏* | *不可算* |
| | | | | **第二层（图像序号假设）**：末段散文文字指第三张图、存档抽为越界 `(C)`（`gpt35`: `(C)→(B)`） | **3** | *隐藏* | *不可算* |
| *Vis. Sim. (test) 按图像序号优先重解析合计* | *136* | *76.5% 为 (B)* | *54.4% 为 (B)* | *按图像序号优先重解析时，与存档不同的条数：36/136（26.47%）* | **36** | — | — |

#### 表 2：不同口径下 GPT-4o 验证集（Table 4）重算值与同系列模型对照

| 口径与性质 | Jigsaw (val, N=150) | Visual Similarity (val, N=135) | 14 任务验证集宏平均 | 相对论文原值变化 |
| --- | ---: | ---: | ---: | ---: |
| 论文 Table 4 原值（`saved_outputs` 原样） | 55.33% (83/150) | 72.59% (98/135) | **60.04%** | — |
| **仅去粗体标记 `**`（无需语义假设）**：Jigsaw 19 条显式粗体终答 | **65.33%** (98/150) | 72.59% (98/135) | **60.76%** | **+0.71 pp**（Jigsaw +10.00 pp） |
| *按图像序号优先重解析假设下重算*（仅 `split()` 分支：Jigsaw 29 条 + Vis. Sim. 22 条） | *68.00%* (102/150) | *81.48%* (110/135) | *61.58%* | *+1.54 pp* |
| *按图像序号优先重解析假设下重算*（再含 2 + 6 条越界 `(C)`） | *68.67%* (103/150) | *82.22%* (111/135) | *61.68%* | *+1.64 pp* |
| *对照：Table 4 中 GPT-4V(ision)* | *70.00%* | *78.52%* | *51.14%* | — |
| *对照：Table 4 中 GPT-4 Turbo* | *69.33%* | *80.74%* | *54.61%* | — |

#### 3.3 第二层有歧义子集的描述性特征与局限

对于第二层中文字指向“第二张图”但括号写成 `(B)`、且未另附选项行的 32 条验证集样本（Jigsaw 10 条 + Visual Similarity 22 条），以及对应测试集样本，公开存档呈现以下**描述性特征**（明确区分于第一层 19 条无歧义粗体终答）：

1. **部分原句文本显式呈现三图编号 `(A)/(B)/(C)`**：例如 `test_Visual_Similarity_93` 原文同时出现 *"the second image (B) is most similar to the first image (A) ... whereas the third image (C) features a gazebo"*；在 Jigsaw 第一层 19 条样本中，模型先在推理段写 `the second image (B)`，随后在末段显式写明 `**(A) the second image**`。
2. **验证集真值分布的描述性统计（剔除第一层 19 条明确终答后单列）**：
   - 仅看**两组有歧义的散文 `B→A` 子集（共 32 条）**：真值为 `(A)` 的比例为 **24 / 32（75.00%**，相对 50% 基线的双侧二项参考值 $p = 7.00 \times 10^{-3}$），其中 Jigsaw 10 条为 **7 / 10（70.00%）**，Visual Similarity 22 条为 **17 / 22（77.27%）**。
   - 单独对照第一层 19 条明确粗体终答：真值为 `(A)` 的比例为 **17 / 19（89.47%**，双侧二项参考值 $p = 7.29 \times 10^{-4}$）。
3. **存档中 `(B)` 占比偏斜**：原存档在两任务四划分上记录为 `(B)` 的比例分别为 **71.3% / 71.3% / 63.0% / 76.5%**（验证集真值 `(B)` 占比为 47.3% 与 52.6%）；按图像序号优先重解析后 `(B)` 占比为 **53.3% / 50.7% / 51.1% / 54.4%**。

**重要边界**：上述上下文共现、真值偏向（24/32）与分布变化**仅作为描述性观察，不能独立确定模型在每一条有歧义回答中的真实意图，也不能独立证明线上实际执行路径**；因此表 1、表 2 与 JSON 报告均将第二层明确归入“按图像序号优先重解析假设”并与第一层分离。

#### 3.4 跨模型对照：反向假阳性与未归一化长字符串

1. **反向（假阳性）对照——GPT-4 Turbo `IQ_Test`**：在 `eval/saved_outputs/GPT4Turbo/IQ_Test.json` 验证集中，同一粗体+标点空白分词机制覆写了 2 条以 `**(C) picture C**.` 结尾的回答：
   - `val_IQ_Test_10`（真值 `(B)`）：末段为 `**(C) picture C**.`，规则分支捕获前文 `options (A) and (B).` 中的 `(A)`（错→错）。
   - `val_IQ_Test_36`（真值 `(A)`）：末段为 `**(C) picture C**.`，规则分支捕获前文 `(A)` 并意外命中真值 `(A)`（**假阳性**）。这说明缺陷属于规则解析器的双边格式敏感问题，而非仅朝单一方向起作用。
2. **未归一化长字符串在严格相等下的不匹配（严格区分验证集与 EvalAI 测试集）**：`analyze_answer` 原样返回 `match_multiple_choice` 的长字符串（如 `"(C) About the same"`、`"(C) Point C"`、`"(B) the third image"`）。核查全部 19 个模型：
   - **验证集（可由 `eval/evaluate.py#L48-L87` 与 Table 4 直接复核）**：8 个模型共有 **33 条**带合法选项前缀的长字符串在 `eval/evaluate.py#L51` 的严格相等下不匹配，其中 **15 条**首部选项前缀命中真值：
     - `Claude 3 OPUS`：12 条（**5 条前缀命中真值**：`Functional_Correspondence` 2 条 `"(C) Point C"`、`Relative_Reflectance` 2 条 `"(C) About the same"`、`Visual_Similarity` 1 条 `"(B) the third image"`）；
     - `MiniGPT-4-v2`：5 条（**3 条前缀命中真值**）；
     - `GPT-4 Turbo`：2 条（**2 条前缀命中真值**）；
     - `LLaVA-internLM2-7B`：8 条（**2 条前缀命中真值**）；
     - `GPT-4V`（1/1）、`Qwen-VL-Max`（1/1）、`LLaVA-v1.5-13B`（1/3）、`LLaVA-v1.5-13B-xtuner`（0/1）。
   - **测试集（条件性观察，受 EvalAI 评分端未公开所限）**：上述模型的公开测试集存档（`eval/saved_outputs` 与 `eval/saved_test_predictions` 完全一致）中存在 **29 条**同类长字符串（含 `OPUS` 10 条、`LLaVA-internLM2-7B` 8 条、`MiniGPT-4-v2` 4 条、`Qwen-VL-Max` 4 条、`GPT-4V` / `GPT-4 Turbo` / `LLaVA-v1.5-13B` 各 1 条）。因为 [`eval/evaluate.py#L48-L87`](https://github.com/zeyofu/BLINK_Benchmark/blob/529b0ba055416dea5df79d594e7f62a910d8a308/eval/evaluate.py#L48-L87) 入口设为 `split = 'val'`，测试集交由 EvalAI 评分且 EvalAI 端脚本未公开，无法核实测试端实际匹配逻辑；仅可说明**若测试端采用与 `eval/evaluate.py` 相同的严格相等规则，这 29 条长字符串同样不匹配**。

---

## 4. 如何复核

只需 Python 3 标准库，无需 GPU、模型权重或 API 密钥：

1. **离线最小单元测试**（不下载外部仓库，直接验证 `analyze_answer` 规则分支与严格相等的行为）：
   ```bash
   python3 submissions/blink-analyze-answer-inversion/evidence/verify_blink_extraction.py
   ```
2. **基于官方固定提交的全量复算**：
   ```bash
   git clone https://github.com/zeyofu/BLINK_Benchmark.git /tmp/BLINK_Benchmark
   git -C /tmp/BLINK_Benchmark checkout --detach 529b0ba055416dea5df79d594e7f62a910d8a308
   python3 submissions/blink-analyze-answer-inversion/evidence/verify_blink_extraction.py \
     --blink-repo /tmp/BLINK_Benchmark \
     --output-json /tmp/reproduced_blink_report.json
   ```
   比对输出的输入文件 SHA-256、Table 4 285 格复核、仅去粗体 `**` 复核、按图像序号优先重解析假设下的分层统计与各项题号清单是否与 [`evidence/verification_report.json`](evidence/verification_report.json) 一致。

---

## 5. 证据边界、替代解释与未做事项

1. **已亲自核对的公开材料**：ECCV 2024 正式会议版 PDF（`ecva.net/.../03356.pdf` pp. 11–12）、`arXiv:2404.12390v4` PDF 与 LaTeX 源码（`Tables/main_results.tex`、`Tables/val_results.tex`、`sections/4-exp.tex`、`sections/7-appendix.tex`）、`zeyofu/BLINK_Benchmark@529b0ba0` 的 `eval/test_benchmark.py` / `eval/evaluate.py` / `eval/multiple_choice.py` / `eval/val_answers.json` / `eval/saved_outputs` / `eval/saved_test_predictions`、Hugging Face `BLINK-Benchmark/BLINK` 的三任务提示词字段，以及仓库全部 15 条 Issues 与提交历史。
2. **未做事项与不作过度推断**：
   - **未获取隐藏测试集答案，亦未核查 EvalAI 服务端脚本**：因此不推算 Table 1 中 GPT-4o 测试集准确率的精确变化，也不断言测试集 29 条长字符串在 EvalAI 端实际全部判错。
   - **未重跑模型推理或 GPT-3.5**：未重新调用 `gpt-4o-2024-05-13` 或 `gpt-3.5-turbo` API，所有统计严格基于公开固定存档。
   - **不推翻论文核心定性结论**：即使只按去粗体规则重计（60.76%）或在图像序号优先假设下全部重算（61.68%），GPT-4o 验证集宏平均仍远低于人类水平（95.67%），论文关于“多模态大模型在核心视觉感知任务上仍大幅落后人类”的总体结论不受影响。
3. **替代解释与公平语境**：
   - 对于第二层纯散文回答（如文字指“第二张图”却在括号写 `(B)`），严格的格式遵循视角完全可以认为模型本身混用了图像序号与选项字母、存在输出歧义，从而将存档的 `(B)` 归因于模型自身格式瑕疵而非评测器错误。因此本稿将核心主张聚焦于**第一层无需语义假设的 19 验证 / 21 测试条粗体终答覆写**，而将第二层全部结果明示为“按图像序号优先重解析假设下的差异条数与重算值”，供读者与维护者独立评判。
   - 对于 GPT-4o 之外的 18 个模型，未逐一人工复核所有长文本的语义抽取质量，仅系统扫描了粗体/标点规则覆写与长字符串严格相等不匹配两类可确定性复核的模式。
4. **希望解决的问题**：
   - 建议在 `eval/test_benchmark.py` 的 `analyze_answer` 中，在规则匹配前清理 Markdown 粗体/外围标点（防止 `**(A) the second image**` 等显式终答被前文单个 `(B)` 覆写），并对 `match_multiple_choice` 的返回值做首部合法选项归一化与合法选项范围校验。
   - 希望作者说明 EvalAI 测试端是否采用与 `eval/evaluate.py` 相同的严格相等规则，以及是否计划以修复后的抽取逻辑重评公开存档或补充勘误。

---

## 6. 附件清单与许可说明

| 相对路径 | 用途 | 来源 | 可公开范围与许可 |
| --- | --- | --- | --- |
| [`evidence/verify_blink_extraction.py`](evidence/verify_blink_extraction.py) | 独立复核脚本：离线单元测试 `analyze_answer` 规则分支与严格相等；全量校验输入 SHA-256、复算 Table 4 285 格、执行仅去粗体 `**` 复核、输出图像序号优先假设下的分层重算与跨模型长字符串核查 | 本次原创编写（仅使用 Python 3 标准库，内联复现 `analyze_answer` 规则分支） | 完全公开，不含隐私、密钥或第三方原始数据；原创代码按仓库 [MITNC-1.0（No Claude）](../../LICENSE) 许可提供 |
| [`evidence/verification_report.json`](evidence/verification_report.json) | 上述脚本在 `zeyofu/BLINK_Benchmark@529b0ba0` 上运行生成的结构化核查报告（含 `methodology_assumptions` 与逐项 `assumption_note` / `scope_note` 说明各字段假设边界、输入 SHA-256、统计计数与题号 ID） | 由 `verify_blink_extraction.py` 本地运行产出 | 完全公开，不含模型原文摘录、受限测试集答案或个人信息；原创汇总数据按仓库 [CC BY 4.0](../../DATA-LICENSE.md) 许可提供 |

---

## 7. AI 参与、独立性与利益关系披露

- **AI 参与**：本次选题检索、论文与固定提交源码核对、全量存档统计、复现脚本编写与正文起草（含根据审稿意见收紧结论边界的修订）均由 AI 助手（Antigravity / Gemini）完成；所有拟公开正文、附件与统计结果在提交前均交由操作者核对确认。
- **独立性与共同依赖**：本核查直接基于论文作者公开发布的代码、论文表格与公开存档开展确定性静态分析与复算（同源材料依赖），未进行独立模型推理、GPT-3.5 回退或 EvalAI 评分复现。
- **利益关系**：投稿人与论文作者、所属机构（University of Pennsylvania、University of Washington、Allen Institute for AI、UC Davis、Columbia University、Cornell University）及相关模型提供方无已知利益冲突。
- **第三方材料授权**：所引用的 `zeyofu/BLINK_Benchmark` 代码与数据链接沿用其原 Apache-2.0 许可，本投稿仅作必要说明性引用与链接，未打包转载第三方数据集或原始输出文件。
