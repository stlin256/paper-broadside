# 新主张 · https://arxiv.org/abs/2502.19187v2

## 一句话标题

BBEH 官方评测代码连删两次末尾句号，Linguini 11 题照抄标准答案全判错

## 一分钟读懂

BBEH 是 DeepMind 推出的大模型通用推理基准，以 23 项任务的调和平均分计分。官方脚本 evaluate.py 会从模型回答末尾连删最多两个句号，却保留标准答案末尾句号。在 Linguini 的 200 题中，有 11 题答案带句号（如“He really cried.”）。本地实测：照抄原答案、去句号或写两个句号全判错，仅写三个句号才判对，照抄全库上限 94.5%。因未公开模型逐题回答，原表受影响未知。

## 原说法

BBEH 论文（arXiv:2502.19187v2 第 2 页、附录 C 第 35 页）称提供公开自动且确定性的评分机制，指导模型用前缀 "The answer is:" 直接作答，并明确“将回答与标签小写后若完全一致即判对”；仓库 README 指定 bbeh/evaluate.py 为官方评测代码。

## 动手核对

查看 bbeh/evaluate.py 第 43–44、85 及 89–92 行。取 bbeh_linguini 第 2 题答案 "He really cried."，将 "The answer is: He really cried." 依次经 extract_answer 与 preprocess_sample 处理，再对照 preprocess_reference 结果是否一致。

## 核对结果

本地运行固定提交 80d12ca 的官方 bbeh/evaluate.py 实测：全库 4,520 题中，bbeh_linguini 有 11/200 题（5.5%）照抄标准答案、不写句号或写两个句号均判 False，仅写三个连续句号（如 "He really cried..."）才判 True；照抄全题库上限为 189/200（94.5%）。

## 证据边界

仓库 Issue #5 中作者明确表示暂不公开各模型逐题回答，无法核查论文表 2 各模型在这 11 题上实际答对了多少，也不能确认论文成稿时的内部评测脚本是否与后续提交（65b4e60）的 bbeh/evaluate.py 完全一致。此外，BBEH Mini（460 题）实测 0 题含末尾句号，不受此影响。

## 来源定位

https://arxiv.org/abs/2502.19187v2 论文 v2 第 2、8–9 页表 2、第 25 页附录 A.9 与第 35–36 页附录 C；https://github.com/google-deepmind/bbeh/blob/80d12ca916b7158f22293fcf3144f4d3d854d4be/bbeh/evaluate.py#L43-L98 提交 80d12ca；https://github.com/google-deepmind/bbeh/blob/80d12ca916b7158f22293fcf3144f4d3d854d4be/bbeh/benchmark_tasks/bbeh_linguini/task.json 题库

## 调查记录

### 1. 固定版本与检查范围

- **论文版本**：Mehran Kazemi 等，*BIG-Bench Extra Hard*，[arXiv:2502.19187v2](https://arxiv.org/abs/2502.19187v2)（2025-05-06，共 36 页；已核对正文第 1–12 页、附录 A.9 第 25 页、附录 C 第 34–36 页）。
- **官方仓库**：`google-deepmind/bbeh`，固定提交 `80d12ca916b7158f22293fcf3144f4d3d854d4be`（2025-05-06）。核对 git 历史确认 `bbeh/evaluate.py` 自 `65b4e604f10ab0d98b2b779526097813f90a8517`（2025-03-06，`Adds evaluation code.`）加入以来未作任何修改；已核对仓库全部 10 条历史 Issue 与 PR，均未提及末尾句号不对称剥离问题。
- **检查范围**：遍历完整版 BBEH 全部 23 个子任务共 4,520 题及 BBEH Mini 全部 460 题（100% 全量实测，非抽样）。
- **访问与复核日期**：2027-01-02。

### 2. 代码路径追踪（固定提交 `80d12ca`）

1. **论文附录 C（第 35 页）与 Issue #5 约定**：评测在题面后追加固定提示词，要求模型以 `"The answer is:"` 开头直接输出答案，并说明规则 1 为小写后完全一致即判对。
2. **预测端双次删句号**：`evaluate_correctness(sample, reference)`（`bbeh/evaluate.py` 第 95–98 行）先调用 `preprocess_sample(sample)`（第 81–86 行）：
   - 先调用 `extract_answer(sample.strip())`（第 31–45 行），在第 43–44 行执行 `if answer.endswith("."): answer = answer[:-1]`，删除**第 1 个**末尾句号；
   - 返回后在 `preprocess_sample` 第 85 行再次执行 `prediction = prediction[0:-1] if prediction.endswith(".") else prediction`，删除**第 2 个**末尾句号。
3. **标签端未删句号**：`preprocess_reference(reference)`（第 89–92 行）仅执行 `.strip().lower().replace(", ", ",")`，**未删除末尾句号**。
4. **模糊匹配无句号兜底**：`fuzzy_match(prediction, reference)`（第 48–78 行）依次检查完全相等、`(a)` 括号、浮点数、单引号 `'`、方括号 `[]` 与末尾问号 `?`，不含任何末尾句号容错。因此，凡标准答案以 `.` 结尾的题目，模型输出 0 个、1 个（原样照抄）或 2 个末尾句号均会落入 `False`，唯有输出 3 个连续句号（`...`）在连删两次后才恰好剩 1 个 `.` 并判为 `True`。

### 3. 本地全量实测（正常对照与全部 11 道反例）

使用 Python 3.13 直接导入固定提交 `80d12ca` 的 `bbeh/evaluate.py` 对全库 4,520 题及 BBEH Mini 460 题执行实测（脚本见 [`evidence/verify_bbeh_trailing_period.py`](evidence/verify_bbeh_trailing_period.py)）。

#### 3.1 正常对照（`bbeh_linguini` 中末尾无句号的题目）

| 题号 | 标准答案 `target` | `The answer is: {target}` | `The answer is: {target}.` |
| :---: | :--- | :---: | :---: |
| `0` | `"els llaços"` | `True` | `True` |
| `1` | `"[ətkəbox]"` | `True` | `True` |
| `3` | `"jajaga"` | `True` | `True` |
| `4` | `"to bite"` | `True` | `True` |

#### 3.2 全部 11 道照抄标准答案仍判错的题目（均位于 `bbeh_linguini`，11/200 = 5.50%）

| 题号 | 标准答案 `target` | 无句号 (`0dot`) | 照抄原答案 (`1dot`) | 双句号 (`2dot`) | 三句号 (`3dot`) |
| :---: | :--- | :---: | :---: | :---: | :---: |
| `2` | `"He really cried."` | `False` | **`False`** | `False` | `True` |
| `11` | `"ar mangi bimaːgru."` | `False` | **`False`** | `False` | `True` |
| `36` | `"Amaruit ukiakhaqtuq."` | `False` | **`False`** | `False` | `True` |
| `71` | `"Qingmirmik qukiqsijutit."` | `False` | **`False`** | `False` | `True` |
| `78` | `"I danced."` | `False` | **`False`** | `False` | `True` |
| `87` | `"We shuddered."` | `False` | **`False`** | `False` | `True` |
| `100` | `"Ngirrajba gunu janji."` | `False` | **`False`** | `False` | `True` |
| `148` | `"'Oy abatz'i na."` | `False` | **`False`** | `False` | `True` |
| `155` | `"Gulugbi ga ngunybulugi."` | `False` | **`False`** | `False` | `True` |
| `168` | `"Angatkuup aanniqtaatit."` | `False` | **`False`** | `False` | `True` |
| `172` | `"He killed you."` | `False` | **`False`** | `False` | `True` |

同时核查这批题目的题面示例（如第 2、78、87、172 题），题干中给出的所有英文翻译示例均以句号结尾（如 `16. a-ɣuyaɣah | You_{sg} shuddered.`），模型按示例格式写出带句号的正确译文时必然触发该缺陷。其余 22 个子任务及 BBEH Mini（460 题）实测均无此类题目（0/4,320 及 0/460）。

### 4. 调和平均分敏感度（边界模拟，非实测原表改分）

论文第 8 页脚注 2 注明主指标为对各任务准确率加 1 后的调和平均分，独立复算表 2 数值完全吻合（例如 `o3-mini (high)` 23 项任务复算得 `44.798`，表 2 报告 `44.8`；`Gemini 2.0 Flash` 复算得 `9.780`，表 2 报告 `9.8`）。由于 `Linguini` 是表 2 中 `o3-mini (high)` 倒数第二低的任务（`17.0%`），在极端边界假设下（仅作敏感度模拟，假设该模型实际答对了全部 11 题，使 `Linguini` 从 `17.0%` 升至 `22.5%`），其总体调和平均分最多可上升 `+1.16` 个百分点（由 `44.8%` 至 `46.0%`）。但因原始回答未公开，无法得知实际答对题数，真实改变量可能为 0 至上限之间的任意值。

### 5. 反向核查与替代解释

- **问号等其他标点**：全库仅 `bbeh_linguini[18]`（`"Did we go?"`）以问号结尾，照抄原答案 `"The answer is: Did we go?"` 判 `True`（仅在省略问号时判 `False`），不在上述 11 道“照抄标准答案仍判错”的计数内。
- **合理替代解释**：1）`bbeh/evaluate.py` 于 2025-03-06 才提交至 GitHub（提交 `65b4e60`），论文表 2 最初可能使用内部脚本评测，若内部脚本对 `reference` 同样剥离末尾句号，则表 2 原分数不受影响，缺陷仅影响后续复现与提交榜单的社区评测者；2）即便表 2 使用相同代码，若模型在较难的 Linguini 题目上原本就未答对这 11 题，实际分数变化亦可能很小或为零。
- **未做项**：未调用各闭源模型 API 重新评测 BBEH。

### 6. 附件清单与说明

- [`evidence/verify_bbeh_trailing_period.py`](evidence/verify_bbeh_trailing_period.py)：本地复现脚本（原创代码，按 MITNC-1.0 授权），直接导入固定提交 `80d12ca` 的 `bbeh/evaluate.py`，遍历全部 4,520 道完整版题目与 460 道 Mini 题目复核上述结果。

### 7. AI 参与及利益关系说明

- **AI 参与**：本稿的论文精读、代码追踪、本地全量 Python 实测脚本编写、官方格式/脱敏校验与文稿起草由 Google Antigravity（Gemini 4 Neon）辅助完成；操作者已于对话中回复「同意」批准发起 Draft PR。
- **利益关系**：操作者已对包含利益关系提示的确认清单回复「同意」，保留 Draft 状态待操作者本人在 PR 评论区明确补充利益关系声明与页面互动预览确认后再审核合入。

## 证据摘抄

### 原文 · 文本
来源 https://arxiv.org/abs/2502.19187v2
定位 arXiv:2502.19187v2 第 35 页附录 C（Reproducibility）
批注 论文约定模型直接输出最终答案，并明确将预测与标签小写后完全一致即判正确，未说明会单方面删除预测末尾句号。
~~~
Then we lowercase both the final answer and the label determine correctness using a few simple rules: ⟦1- if the two are identical, then we consider the final answer correct⟧, 2- if the final answer is identical to the label up to removing single or double quotes or brackets from the beginning and end of it, we consider it to be correct
~~~

### 差异 · 代码
来源 https://github.com/google-deepmind/bbeh/blob/80d12ca916b7158f22293fcf3144f4d3d854d4be/bbeh/evaluate.py#L43-L45
定位 google-deepmind/bbeh 提交 80d12ca，bbeh/evaluate.py 第 43–45 行（extract_answer）
批注 提取答案阶段首先删除预测字符串末尾的第 1 个句号。
~~~
  if ⟦answer.endswith("."):
    answer = answer[:-1]⟧
  return strip_latex(answer)
~~~

### 对照 · 代码
来源 https://github.com/google-deepmind/bbeh/blob/80d12ca916b7158f22293fcf3144f4d3d854d4be/bbeh/evaluate.py#L81-L92
定位 google-deepmind/bbeh 提交 80d12ca，bbeh/evaluate.py 第 81–92 行（preprocess_sample 与 preprocess_reference）
批注 preprocess_sample 再次删去末尾第 2 个句号，而 preprocess_reference 保留末尾句号，导致以句号结尾的标准答案照抄必判错。
~~~
def preprocess_sample(sample: str) -> str:
  prediction = extract_answer(sample.strip()).lower()
  prediction = prediction.replace(", ", ",").replace("**", "")
  prediction = prediction.split("\n")[0]
  ⟦prediction = prediction[0:-1] if prediction.endswith(".") else prediction⟧
  return prediction


def preprocess_reference(reference: str) -> str:
  reference = reference.strip().lower()
  reference = reference.replace(", ", ",")
  return reference
~~~
