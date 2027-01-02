# 新主张 · https://proceedings.mlr.press/v267/sun25b.html

## 一句话标题

ShadowKV 改写 RULER 问答判分逻辑，空输出与结束符在两项 QA 题库均得满分

## 一分钟读懂

ShadowKV 通过压缩长文本大模型的键值缓存来省显存，并用 RULER 基准验证精度不降。RULER 原判分规则要求回答包含标准答案才得分；但 ShadowKV 公开代码额外加了反向判定——只要输出是标准答案的子串也给满分，且未拦截空文本。以首题（答案 France）为例，本地调用官方函数实测：输出空串、结束符 </s> 或单字母 e 均得满分，96 题全交白卷在 QA-1 与 QA-2 均拿 100%。因未公开论文逐题日志，原表影响未知。

## 原说法

ShadowKV（ICML 2025 正式版第 6–7 页表 1 及附录 B.2）声明在 RULER（Hsieh 等，2024）长文本基准上评估多文档问答（QA-1、QA-2）等任务，称 ShadowKV 在 1.56% 稀疏预算下保持精度且优于基线；全文及附录未说明改动 RULER 官方问答判分规则。

## 动手核对

对照 ShadowKV 的 data/metrics.py（第 50–57 行）与 NVIDIA RULER 的 constants.py（第 23–25 行）。取首题答案 ["France"]，将 ""、"</s>"、"e" 代入 preds.lower() in r.lower()，判断真假并估算 96 题全交白卷的得分。

## 核对结果

本地运行固定提交 e51904c 官方函数实测：对答案 ["France"]，输入 ""、"</s>"、"<|eot_id|>" 或 "e" 均得 1.0，NVIDIA RULER 均得 0.0。在仓库自带 QA-1、QA-2 前 96 题实测，空串或结束符均得 96/96（100.00%），单字母 "e" 分别得 66.67% 与 59.38%。

## 证据边界

反向子串匹配可能原本意在宽容简短回答（如答案 "3,677 seated" 而模型答 "3,677"），但缺少非空与最小长度限制会放行空输出与单字符。仓库未公开论文表 1、表 2 及附录各表的逐题生成日志，无法统计原实验中实际触发反向匹配的题数，也不能推算原表分数变化或方法排名是否翻转。

## 来源定位

https://proceedings.mlr.press/v267/sun25b.html ICML 2025 正式版第 6–7 页表 1 与 5.1 节、第 18 页附录 B.2；https://github.com/ByteDance-Seed/ShadowKV/blob/e51904cdeab7d4d34013370f09f2cf5fcd655e15/data/metrics.py#L40-L57 提交 e51904c；https://github.com/NVIDIA/RULER/blob/4f6507ee054935417007791211b1f33e2fa2ab68/scripts/eval/synthetic/constants.py#L23-L25 提交 4f6507e

## 调查记录

### 1. 固定版本与检查范围

- **论文正式版**：Hanshi Sun 等，*ShadowKV: KV Cache in Shadows for High-Throughput Long-Context LLM Inference*，ICML 2025（Spotlight），PMLR Vol. 267, pp. 57355–57373（[PMLR 页面](https://proceedings.mlr.press/v267/sun25b.html)，[正式版 PDF](https://raw.githubusercontent.com/mlresearch/v267/main/assets/sun25b/sun25b.pdf)，共 19 页全文已逐页核对）；同步核对 [arXiv:2410.21465v3](https://arxiv.org/abs/2410.21465)。
- **ShadowKV 官方仓库**：`ByteDance-Seed/ShadowKV`，固定提交 `e51904cdeab7d4d34013370f09f2cf5fcd655e15`（2025-05-01，`ICML Spotlight`）。核对 git 历史确认 `data/metrics.py` 自首个提交 `21e29b35f94590508baf9a4d523b4a1ed1d403c0`（2024-10-23）起未作任何修改；已查全库 22 条历史 Issue 及全部 PR，均未涉及 `string_match_part` 反向匹配问题。
- **NVIDIA RULER 官方参照**：`NVIDIA/RULER`，固定提交 `4f6507ee054935417007791211b1f33e2fa2ab68`（2024-04-25，`scripts/eval/synthetic/constants.py` 第 23–25 行）。
- **访问与复核日期**：2027-01-02。

### 2. 调用路径追踪（固定提交 `e51904c`）

1. **官方评测入口**：`README.md` 及 `test/eval_acc.py` 第 18 行给出的 RULER 评测命令包含 `ruler/qa_1,ruler/qa_2`。
2. **数据集构建**：`data/ruler/create_dataset.sh` 第 24 行设置 `NUM_SAMPLES=96`（与论文表 1 中 `QA-1`、`QA-2` 各项数值均为 `1/96` 倍数一致，如 `75.00 = 72/96`、`48.96 = 47/96`、`72.92 = 70/96`、`52.08 = 50/96`）；`data/ruler/synthetic.yaml` 将 `qa_1` 映射至 `squad`、`qa_2` 映射至 `hotpotqa`；`data/ruler/synthetic/qa.py` 第 171–190 行确定性地按索引 `0..95` 顺序抽取 `data/ruler/synthetic/json/squad.json` 和 `hotpotqa.json` 的前 96 题及标准答案列表 `outputs`。
3. **指标绑定与调用**：`data/dataset.py` 第 25–32、123–124 行将 `qa` 任务绑定至 `data/metrics.py` 的 `string_match_part`。`test/evaluator.py` 第 76–82 行直接将 `llm.generate()` 返回的原始字符串逐条送入 `dataset.metric(pred, gt)`，上游无空字符串过滤或最小长度拦截。
4. **生成解码链路**：`models/base.py` 第 205–263 行在命中 `eos_token_id`、`<|eot_id|>`、`<|im_end|>`、`<|endoftext|>`、`<|end|>` 等停止符时跳出循环，并以 `skip_special_tokens=True` 解码；若模型立即吐出结束符或仅输出空白符/控制符，`postprocess_pred`（`data/metrics.py` 第 40–48 行，剥离 `<|eot_id|>`、`</s>`、`</s`、`</` 及 `[\x00-\x1f]` 并 `.strip()`）会将其变为 `""`。
5. **判分差异点**：
   - NVIDIA RULER 官方 `string_match_part`（单向）：仅检查 `r.lower() in pred.lower()`（模型预测必须包含任一标准答案）。
   - ShadowKV `data/metrics.py` 第 50–57 行（双向）：额外计算 `score_pred_in_ref = max([1.0 if preds.lower() in r.lower() else 0.0 for r in refs])` 并取两者最大值 `max(score_ref_in_pred, score_pred_in_ref)`。在 Python 中 `"" in r.lower()` 对任意字符串恒为 `True`，且任意单字符/短片段只要出现在标准答案任意别名中即返回 `1.0`。

### 3. 本地实测：正常对照、最小反例与全题库探针

使用 Python 3.13 直接导入固定提交 `e51904c` 的 `data/metrics.py` 与 NVIDIA RULER `constants.py`，在仓库自带的 `squad.json`（全量 5,928 题，前 96 题为 `qa_1`）与 `hotpotqa.json`（全量 7,405 题，前 96 题为 `qa_2`）上实测（脚本见 [`evidence/verify_shadowkv_qa_metric.py`](evidence/verify_shadowkv_qa_metric.py)）。

#### 3.1 单题正常对照与最小反例（`qa_1[0]`：*In what country is Normandy located?*，答案 `["France"]`）

| 类别 | 输入预测 `pred` | ShadowKV 实测得分 | NVIDIA RULER 实测得分 |
| :--- | :--- | :---: | :---: |
| 正常对照（精确匹配） | `"France"` | 1.00 | 1.00 |
| 正常对照（含答案整句） | `"The answer is France."` | 1.00 | 1.00 |
| 正常对照（无关错答） | `"New England Patriots"` | 0.00 | 0.00 |
| 最小反例（空字符串） | `""` | **1.00** | 0.00 |
| 最小反例（结束符） | `"</s>"` / `"<|eot_id|>"` | **1.00** | 0.00 |
| 最小反例（纯空白/换行） | `"\n "` | **1.00** | 0.00 |
| 最小反例（单字母） | `"e"` | **1.00** | 0.00 |

对 `qa_1[1]`（*When were the Normans in Normandy?*，答案含 `"10th and 11th centuries"`）输入错误片段 `"1"` 或 `"10"`，以及对 `qa_2[7]`（答案 `"3,677 seated"`）输入错误片段 `"3"` 或 `"3,"`，ShadowKV 均判 `1.00`，NVIDIA RULER 均判 `0.00`。

#### 3.2 恒定无效输出在仓库前 96 题（`NUM_SAMPLES=96`）上的实测得分

| 恒定输入 `pred` | `qa_1` (SQuAD, N=96) ShadowKV | `qa_1` NVIDIA RULER | `qa_2` (HotpotQA, N=96) ShadowKV | `qa_2` NVIDIA RULER |
| :--- | :---: | :---: | :---: | :---: |
| `""` / `"</s>"` / `"<|eot_id|>"` / `"\n"` / `" "` / `"</"` | **96/96 (100.00%)** | 0/96 (0.00%) | **96/96 (100.00%)** | 0/96 (0.00%) |
| `"e"` | **64/96 (66.67%)** | 0/96 (0.00%) | **57/96 (59.38%)** | 0/96 (0.00%) |
| `"a"` | **57/96 (59.38%)** | 0/96 (0.00%) | **49/96 (51.04%)** | 0/96 (0.00%) |
| `"the"` | **24/96 (25.00%)** | 0/96 (0.00%) | **4/96 (4.17%)** | 0/96 (0.00%) |
| `"in"` | **19/96 (19.79%)** | 0/96 (0.00%) | **14/96 (14.58%)** | 0/96 (0.00%) |
| `"1"` | **17/96 (17.71%)** | 0/96 (0.00%) | **14/96 (14.58%)** | 0/96 (0.00%) |

在仓库全量题池实测趋势一致：`qa_1` 全量 5,928 题上 `""`/`"</s>"` 得 100.00%、`"e"` 得 77.68%、`"a"` 得 70.33%；`qa_2` 全量 7,405 题上 `""`/`"</s>"` 得 100.00%、`"e"` 得 67.90%、`"a"` 得 63.73%（NVIDIA RULER 均为 0.00%）。

### 4. 反向核查与替代解释

- **已核查的正常分支**：仓库 `data/metrics.py` 中的另外三个函数 `multi_number`、`multi_words`、`needle_score` 对空字符串均返回 `0.0`（`needle_score` 第 84 行将 `min_length` 覆写为 `len(ground_truth)`，不会误判空串）。本发现仅限于 `qa_1` 与 `qa_2` 所调用的 `string_match_part`。
- **最合理的替代解释**：作者加入 `score_pred_in_ref` 可能是为了在参考答案较冗长时（如 `qa_2[7]` 标准答案为 `"3,677 seated"`，而模型仅回答核心数字 `"3,677"`）不误杀简洁回答。若原始评测中所有模型从未输出空串、单字符或短残片，则该缺陷在主表上可能几乎不触发或仅触发极少样本。
- **未做项与证据边界**：本调查未在 GPU 上复跑 128K/1M 长文本模型推理，且 ShadowKV 官方仓库未公开论文表 1、表 2、图 8、图 9、表 7 及附录表 8、10、12、14 对应的逐题预测 `.jsonl` 文件。尽管表 1 及表 14 中部分检索几乎归零的基线（如 1M 长度下 Loki 的 MK2 为 0.00%，QA-1 却为 38.54%）存在被反向匹配放大的风险，但在取得原实验逐题预测日志前，无法确定表 1 任何一行的实际偏差分数，也不构成对论文相对排名或核心压缩结论的推翻。

### 5. 附件清单与说明

- [`evidence/verify_shadowkv_qa_metric.py`](evidence/verify_shadowkv_qa_metric.py)：本地复现脚本（原创代码，按 MITNC-1.0 授权），直接导入固定提交 `e51904c` 的 `data/metrics.py` 与 NVIDIA RULER `constants.py`，在仓库自带 `squad.json` / `hotpotqa.json` 上复算上述对照与统计。

### 6. AI 参与及利益关系说明

- **AI 参与**：本稿的论文精读、代码路径追踪、本地 Python 复现脚本编写、官方格式/脱敏脚本校验与文稿起草由 Google Antigravity（Gemini 4 Neon）辅助完成；操作者已于对话中回复「同意」批准发起 Draft PR。
- **利益关系**：操作者已对包含利益关系提示的确认清单回复「同意」，保留 Draft 状态待操作者本人在 PR 评论区明确补充利益关系声明与页面互动预览确认后再审核合入。

## 证据摘抄

### 原文 · 文本
来源 https://proceedings.mlr.press/v267/sun25b.html
定位 ICML 2025 正式版（PMLR 267）第 7 页 5.1 节 Setup 与 RULER 段、第 18 页附录 B.2
批注 论文直接引用 RULER（Hsieh 等，2024）报告表 1 中 QA-1 与 QA-2 成绩，全文未提及改写其问答判分函数。
~~~
We evaluate our approach on three challenging long-context benchmarks: ⟦RULER (Hsieh et al., 2024)⟧, LongBench (Bai et al., 2023), and Needle In A Haystack (Kamradt, 2023), covering QA, multi-hop, reasoning, summarization, code completion.
~~~

### 对照 · 代码
来源 https://github.com/NVIDIA/RULER/blob/4f6507ee054935417007791211b1f33e2fa2ab68/scripts/eval/synthetic/constants.py#L23-L25
定位 NVIDIA/RULER 提交 4f6507e，scripts/eval/synthetic/constants.py 第 23–25 行
批注 RULER 官方 QA 指标严格为单向包含（标准答案必须在预测文本中出现），空串与单字符均判 0 分。
~~~
def string_match_part(preds, refs):
    score = sum([max([1.0 if ⟦r.lower() in pred.lower()⟧ else 0.0 for r in ref]) for pred, ref in zip(preds, refs)]) / len(preds) * 100
    return round(score, 2)
~~~

### 差异 · 代码
来源 https://github.com/ByteDance-Seed/ShadowKV/blob/e51904cdeab7d4d34013370f09f2cf5fcd655e15/data/metrics.py#L50-L57
定位 ByteDance-Seed/ShadowKV 提交 e51904c，data/metrics.py 第 50–57 行
批注 新增反向子串判定且无非空校验，导致空串、被剥离的结束符及任意标准答案子串均返回满分 1.0。
~~~
def string_match_part(preds, refs):
    preds = postprocess_pred(preds)
    if isinstance(refs, str):
        refs = [refs]
    score_ref_in_pred = max([1.0 if r.lower() in preds.lower() else 0.0 for r in refs])
    ⟦score_pred_in_ref = max([1.0 if preds.lower() in r.lower() else 0.0 for r in refs])⟧
    score = max(score_ref_in_pred, score_pred_in_ref)
    return round(score, 2)
~~~
