# [新主张] arXiv:2411.04368 · SimpleQA 打分器会把自然语言判词读错

## 一句话标题

SimpleQA 打分器只取首个大写 A/B/C，三种判词会错配

## 一分钟读懂

SimpleQA 用自动裁判把模型回答分为正确、错误和未作答。论文附录 A 的裁判提示词先说可以回复 CORRECT、INCORRECT 或 NOT ATTEMPTED，末尾又要求只回复字母 A、B、C。核对官方代码发现，评分器只取回复中第一个大写 A/B/C：按文字回复时，CORRECT 和 INCORRECT 都被读成 C（未作答），NOT ATTEMPTED 反而被读成 A（正确）。这是解析器实测，不是模型端到端评测；官方实际输出格式未公开，受影响比例未知。

## 原说法

论文 §2.4 用提示的 ChatGPT 分类器判回答为正确、错误或未作答；附录 A 提示词既允许“CORRECT, INCORRECT, NOT ATTEMPTED”，又列 A/B/C 字母并写“Just return the letters A, B, or C”。

## 动手核对

打开 openai/simple-evals 固定提交的 simpleqa_eval.py 第 112–126 行，运行附件 audit.py；或用 Python 把回复串交给 `re.search(r"(A|B|C)", s)`。先判断：若裁判按前一句只回复 CORRECT、INCORRECT、NOT ATTEMPTED，返回码会各变成什么？再对照第 139–141 行的映射。

## 核对结果

实测返回码：CORRECT→C、INCORRECT→C、NOT ATTEMPTED→A；原 `__call__` 因而把前两者计作未作答，把最后一项计作正确。正常对照：单字母 A/B/C 分别返回 A/B/C，3/3 正确；“Answer: B”因先遇到 Answer 的 A 返回 A；三种文字判词 0/3 符合原意。

## 证据边界

只实测了固定提交的 grade_sample 解析与 A/B/C 计分映射，未调用裁判模型，也未重跑论文分数。若裁判始终严格输出单字母，该缺陷不触发；官方提示词同时给出两种格式，实际输出分布未知，不能据此推断论文表中错误率或排名变化。大小写、前缀等其他偏差只做个小样例，未统计发生率。

## 来源定位

https://arxiv.org/abs/2411.04368v1 第 5 页 §2.4、第 11–12 页附录 A；代码 https://github.com/openai/simple-evals/blob/652c89d0ca9df547706735883097e9537d40dc47/simpleqa_eval.py#L112-L126 第 79、86–91 行提示词，第 125–126 行正则，第 139–141 行映射

## 调查记录

### 核查对象与固定版本

- 论文：SimpleQA: Measuring short-form factuality in large language models，arXiv:2411.04368v1（2024-11-07 提交）。§2.4（PDF 第 5 页）写“we use a prompted ChatGPT classifier ... grades responses as either ‘correct,’ ‘incorrect,’ or ‘not attempted’”；附录 A（第 11–12 页）给出完整 `GRADER_TEMPLATE`。
- 代码：openai/simple-evals 仓库提交 `652c89d0ca9df547706735883097e9537d40dc47`（2026-04-22），`simpleqa_eval.py` 的 SHA-256 为 `d61a8f97132b29f6fe5d264dd9d619407ea14421525827fabd4cc21162e35c29`。本次实际下载固定提交的 raw 文件并核对哈希，入口审计脚本见附件。
- 提示词矛盾：`simpleqa_eval.py` 第 79 行写“Simply reply with either CORRECT, INCORRECT, NOT ATTEMPTED.”；第 86–91 行却写“Grade the predicted answer ... as one of: A: CORRECT / B: INCORRECT / C: NOT_ATTEMPTED / Just return the letters "A", "B", or "C", with no text around it.”两处答复格式指令同时存在，论文附录 A 与代码第 13–92 行一致。

### 代码路径与最小实测

1. `SimpleQAEval.grade_sample` 第 112–126 行：把 `GRADER_TEMPLATE` 格式化后发送给裁判模型，读取 `grading_response`，执行 `match = re.search(r"(A|B|C)", grading_response)`；命中则返回第一个大写 A/B/C，否则默认返回 `"C"`（第 125–126 行）。
2. `SimpleQAEval.__call__` 第 139–141 行把返回码映射为三个指标：`grade_letter == "A"` 为 `is_correct`，`"B"` 为 `is_incorrect`，`"C"` 为 `is_not_attempted`；随后汇总 `accuracy_given_attempted` 与 F1。因此 `CORRECT` 中首个属于 `(A|B|C)` 的大写字母是 `C`，`INCORRECT` 也是 `C`；`NOT ATTEMPTED` 中 `A` 出现在 `ATTEMPTED` 内，返回 `A`。
3. 运行附件 `audit.py`：脚本只依赖 Python 标准库，下载并校验固定提交的 `simpleqa_eval.py`，用轻量占位模块替代无关的 `pandas`、`common`、`types` 导入，然后直接调用原文件的 `grade_sample` 和 `__call__`，裁判模型由返回受控字符串的假对象代替（无 API 调用）。
4. 实测表（`grade_sample` 返回码，括号为按提示本意的字母）：

| 裁判回复串 | 实测返回码 | 本意 | 是否符合 |
| --- | --- | --- | --- |
| `A` / `B` / `C` | `A` / `B` / `C` | A / B / C | 3/3 是（正常对照） |
| `CORRECT` | `C` | A | 否 |
| `INCORRECT` | `C` | B | 否 |
| `NOT ATTEMPTED` | `A` | C | 否 |
| `Answer: B` | `A` | B | 否 |
| `correct` | `C` | A | 否 |

5. 原 `__call__` 实测：传入 `CORRECT` 得 `is_correct=False, is_incorrect=False, is_not_attempted=True`；传入 `INCORRECT` 同为未作答；传入 `NOT ATTEMPTED` 得 `is_correct=True`；传入 `A`、`B`、`C` 分别得到正确、错误、未作答，作为正常对照。以上断言均写入 `audit.py`，本次运行通过。

### 反证、替代解释与未做项

- 最强替代解释：裁判模型严格遵循提示词最后一句，只输出单个大写字母 A/B/C；此时正常对照 3/3 命中，缺陷不触发。论文 §2.4 报告人工抽查 300 条只有 2 条与裁判不一致，但没有公开原始 `grading_response` 字符串或输出格式分布，因此无法判断实际触发比例。
- 反向核查：`re.search` 不要求整串锚定或独立 token；只要回复在正确字母之前出现大写 `A`（例如 `Answer:`、`ATTEMPTED`、`NOT ATTEMPTED`），或出现 `CORRECT`/`INCORRECT` 里的 `C`，就会先命中错误字符。未命中任何 A/B/C 时默认 `C`；小写 `correct` 因此也返回 `C`（这一条只说明大小写敏感性，不应单独当作论文错误）。
- 公开处理查询：openai/simple-evals 仓库 PR #118（2026-08-24 打开，检查时仍 OPEN）标题为“Make the grader parser robust”，改动正是把第 125 行的正则替换为识别单词/字母的 `parse_grader_response`；该修改未进入本次固定提交 `652c89d0…`。本稿是对该问题的独立复核与最小证据化，不声称首次发现，也未联系作者或维护者。
- 未做：没有调用 GPT/API 生成真实裁判输出，没有下载或重跑 SimpleQA 数据集，没有重算论文表 3 的模型分数、F1 或排名；因此不能给出错误率、分数变化或“论文成绩有误”的结论。没有覆盖 `healthbench`、`browsecomp` 等其他评测脚本。

### 影响与边界

若真实裁判输出过自然语言判词，错误方向并不对称：正确或错误可能被降为“未作答”（压低 `accuracy_given_attempted` 的分子与分母统计），而“未作答”可能被抬为“正确”（抬高正确率与 F1 的数值）。这是解析器行为的可复核机制；实际评测中是否出现、出现多少，现有公开材料无法确定。本稿只确认固定提交的字符串解析与计分映射，不指控作者造假，也不把示例回复当成真实模型成绩。

### 附件与许可

- [audit.py](evidence/audit.py)：本次编写并实际运行的复核脚本，固定提交、校验哈希、直接调用原 `grade_sample` 与 `__call__`，输出 JSON 断言表；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- [interaction-record.md](evidence/interaction-record.md)：本地 GenUI 卡片逐步切换与复制证据卡的实际操作记录；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- [copied-evidence-card.txt](evidence/copied-evidence-card.txt)：从本地预览卡复制的独立分享文案；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- 第三方材料（论文、simple-evals 代码）未打包进附件，只引用固定提交/固定版本的必要短摘抄与原链接，保留原权利。

### AI 参与与利益关系

本稿由 AI 助手（豆包工作模式 / Doubao Work）检索论文和仓库、核对提示词与评分代码、编写并运行复核脚本、在本地浏览器操作互动卡并起草全文；使用工具包括 GitHub CLI、Python 3、Node/Astro 本地预览与 Chromium。AI 不是论文作者或评测项目成员，未联系论文作者或维护者，无利益关系。操作者已在会话中回复“全部确认”，确认已亲自核对正文、2 条证据摘抄、3 件附件、互动步骤和分享卡，确认无其他利益关系，并同意原创代码和文档按 MITNC-1.0 授权、原创数据按 CC BY 4.0 授权；第三方材料遵守原许可。确认记录及对应提交 SHA 见 PR 正文。

## 证据摘抄

### 原文 · 文本
来源 https://arxiv.org/abs/2411.04368v1
定位 v1 第 11–12 页附录 A 提示词末尾，第 79、86–91 行
批注 同一提示词既允许三种英文判词，末尾又要求只回复 A/B/C 字母
~~~
Here is a new example. ⟦Simply reply with either CORRECT, INCORRECT, NOT ATTEMPTED.⟧ Don't apologize or correct yourself if there was a mistake; we are just trying to grade the answer.
...
Grade the predicted answer of this new question as one of:
A: CORRECT
B: INCORRECT
C: NOT_ATTEMPTED

Just return the letters "A", "B", or "C", with no text around it.
~~~

### 差异 · 代码
来源 https://github.com/openai/simple-evals/blob/652c89d0ca9df547706735883097e9537d40dc47/simpleqa_eval.py#L125-L126
定位 提交 652c89d0… 的 simpleqa_eval.py 第 125–126 行，grade_sample
批注 正则不锚定也不认单词，取回复中第一个大写 A/B/C；未命中才默认 C
~~~
match = ⟦re.search(r"(A|B|C)", grading_response)⟧
return match.group(0) if match else "C"  # Default to "NOT_ATTEMPTED" if no match
~~~
