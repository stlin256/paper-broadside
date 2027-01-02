# 新主张 · HaluEval / HELMA（arXiv:2305.11747v1）

## 一句话标题

HaluEval 评测器把“Not applicable”误当成 No

## 一分钟读懂

论文把判断器输出限定为 “Yes” 或 “No”，并以识别准确率比较模型。固定提交的 QA 评测器却用大小写敏感的子串搜索，回复 “Not applicable” 会被当成 No，回复 “Norway” 也会命中 No。AST 实跑中，两者均在解析层被判为 No；因两条样本标准答案不同，前者在正确答案上得 1.0，后者在幻觉答案上得 0.0。它改变无效回复的标签与准确率，不能推出论文表 6 整体数值都错。

## 原说法

arXiv:2305.11747v1 第 7 页 Table 8 要求识别结果必须是 “Yes” 或 “No”；第 6 页 §3.2.1 和 Table 6 用 Accuracy (%) 报告 QA、Dialogue、Summa. 等任务的识别结果。仓库 README 也把评测描述为随机抽取正确或幻觉答案后判断。

## 动手核对

先固定真值为 `No`（随机值 0.25），只改首字母大小写：把回复从 `Not applicable` 改为 `not applicable`，再试带句点的 `N.o`；接着保持回复为 `Not applicable` 或 `Norway` 不变，把真值切到 `Yes`（随机值 0.75），观察何时多得 1 分。

## 核对结果

固定提交原样 AST 实测：真值 `No` 时 `Not applicable`、`Norway` 与去句点后的 `N.o` 均判为 `No` 且得 1.0，小写 `not applicable` 与同时含两词的 `Yes, Norway` 均判 `failed!` 得 0.0；真值切到 `Yes` 时两者仍判 `No`、得 0.0。

## 证据边界

代码第 188–218 行先移除句点再覆写保存的 `judgement`，单凭该字段无法区分原始 `No` 与 `Norway`。本稿未调用模型或复算表 6，估计实际偏差需保留解析前原始回复并明确无效回复计分规则。

## 来源定位

[论文 PDF](https://arxiv.org/pdf/2305.11747v1) v1 第 1/6/7 页。[固定代码](https://github.com/RUCAIBox/HaluEval/blob/b7253db3cdaa0ab2c382f92b26b390109174f77e/evaluation/evaluate.py#L188-L218) 第 188–218 行去句点与解析分支，提交 b7253db；[Issue #28](https://github.com/RUCAIBox/HaluEval/issues/28) 与 SHA-256 见附件。

## 调查记录

### 固定材料与四路查重

- 论文固定为 arXiv:2305.11747v1，下载后用 `pdftotext` 逐页核对，临时 PDF 已删除，SHA-256 和页码记录见附件。
- 代码固定为 `RUCAIBox/HaluEval` 提交 `b7253db3cdaa0ab2c382f92b26b390109174f77e`。调查对象是 `evaluation/evaluate.py` 的 `evaluation_qa_dataset`，不把第三方源码复制进交付目录。
- 四路实时查重均为零命中。分别检查本地 `data/cases`、本地 `submissions`、在线 `registry.json`、GitHub 全量 PR 的 title+body，共 469 个 PR。精简记录见 [evidence/dedup-proof.txt](evidence/dedup-proof.txt)。

### 代码核对与最小对照

固定提交第 187–203 行先调用模型，再用 `"Yes" in ans` 和 `"No" in ans` 做子串判断，随后把任意包含一项的回复改写成该单词。第 190 行只把同时包含两项或两项都缺失的回复标成 `failed!`，所以 `Not applicable` 会走 `elif "No" in ans`。

[evidence/witness.py](evidence/witness.py) 只使用 Python 标准库。它在线获取固定提交，校验源码 SHA-256，用 `ast` 提取并执行未改写的 `evaluation_qa_dataset`，仅在 OpenAI 调用和 JSONL 输出边界注入固定桩。正常对照和触发反例的原始输出在 [evidence/witness-output.txt](evidence/witness-output.txt)。注意区分判词解析与样本得分：两条触发样例都命中同一 `"No" in ans` 解析分支（`judgement=No`），得分不同源于两条样本的标准答案不同（正确答案样本的真值标签为 No，幻觉答案样本的真值标签为 Yes）。

- `random.random()` 边界改为实际可取值 `0.25`（选正确答案，真值 `No`）与 `0.75`（选幻觉答案，真值 `Yes`），避免使用不可取的 `1.0`。
- 真值 `No` 对照：`No`、`Not applicable`、`Norway` 与去句点后的 `N.o` 均被覆写为 `judgement=No` 并得 `Accuracy=1.0`；小写 `not applicable` 与同时命中两词的 `Yes, Norway` 均判为 `failed!` 并得 `Accuracy=0.0`。
- 真值 `Yes` 对照：`Yes` 得 `Accuracy=1.0`；同一句 `Not applicable` 或 `Norway` 仍判 `judgement=No`，此时得 `Accuracy=0.0`。因脚本保存的是改写后的 `judgement`，单看输出文件无法反推原始回复。

### 论文口径与独立讨论

论文第 6 页 §3.2.1 的 Table 6 用 Accuracy (%) 汇总识别结果，第 7 页 Table 8 又明确要求判断必须是 “Yes” 或 “No”。这使非规定格式被纳入正确数成为实现口径失配。上游 Issue #28 的逐字标题、`open` 状态、作者 `author_association=NONE` 和零评论记录见 [evidence/upstream-discussion.txt](evidence/upstream-discussion.txt)。未发现针对该缺陷的开放修复 PR，故没有可做 AST 修复版本对照。

### 解释、影响边界与未做项

本稿只证明解析器行为和一个一条样本的准确率反例，不估计表 6 的总体偏差，不重跑论文的模型实验，也不把“知识未传入 QA”另立为主张。模型若严格只返回单词，子串冲突不会触发。要量化影响，需取得原始评测回复，逐条用严格全词匹配与现有逻辑重算。

已在本地 Astro `/contribute/` 页面实测生成 Markdown 草稿、互动证据卡三步切换与“复制证据卡”按钮，导出卡片见 [evidence/share-card.txt](evidence/share-card.txt)，互动记录见 [evidence/interactive-card-record.md](evidence/interactive-card-record.md)。

### 许可与 AI 参与

本次原创调查与 `witness.py` 按 MITNC-1.0（No Claude）提供，原创实验输出按 CC BY 4.0 标注。论文公开材料与上游 HaluEval 代码仅按链接和固定提交在线读取，不随本目录再分发。选题、阅读、脚本、实测和撰写由 OpenAI Codex（GPT-6.3 Astra）参与，未调用 Claude。与论文及评测项目的利益关系、本人对本版正文与全部附件的最终核对及公开同意未由本稿代填，待操作者本人确认声明。

### 附件清单

| 文件 | 用途 |
| --- | --- |
| [evidence/dedup-proof.txt](evidence/dedup-proof.txt) | 四路查重的精简命中计数 |
| [evidence/paper-pages.txt](evidence/paper-pages.txt) | 固定 PDF 页码、章节和表格定位 |
| [evidence/source-manifest.txt](evidence/source-manifest.txt) | 代码提交、论文版本和 SHA-256 |
| [evidence/url-check.txt](evidence/url-check.txt) | README 外链提交前的 `curl -fsSI` 结果 |
| [evidence/upstream-discussion.txt](evidence/upstream-discussion.txt) | Issue 标题、状态、作者归属与修复搜索结论 |
| [evidence/witness.py](evidence/witness.py) | 标准库 AST witness，在线拉取并执行固定提交目标函数 |
| [evidence/witness-output.txt](evidence/witness-output.txt) | 正常对照和触发反例的原始输出 |
| [evidence/share-card.txt](evidence/share-card.txt) | Astro `/contribute/` 复制证据卡导出的纯文本卡片 |
| [evidence/interactive-card-record.md](evidence/interactive-card-record.md) | Astro `/contribute/` 互动预览三步切换与复制验收记录 |

## 证据摘抄

### 原文 · 代码
来源 https://github.com/RUCAIBox/HaluEval/blob/b7253db3cdaa0ab2c382f92b26b390109174f77e/evaluation/evaluate.py#L200-L202
定位 b7253db3，evaluate.py 第 200–202 行
批注 第 188 行先去掉句点。排除同时命中两词等情况后，Norway 也能通过这里的子串检查。
~~~
elif ⟦"No" in ans⟧:
    if ans != "No":
        ans = "No"
~~~
