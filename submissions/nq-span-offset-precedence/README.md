# Natural Questions · 字节冲突时词元回退仍判相等

## 一句话标题

字节位置冲突时，NQ 比较函数仍以相同词元判相等

## 一分钟读懂

Natural Questions 允许答案记录 HTML byte 偏移或文档 token 偏移，公开格式也能同时带两套。固定比较函数在 byte 不同后继续比 token。合成反例中，非空标注 `(10,20;1,2)` 与预测 `(11,21;1,2)` 上游返回 True，按 byte 优先应为 False。论文整题还要求五份标注至少两份非空，因此本卡只证明 span 比较异常，不把一份标注的结果说成整题判对，也不推断榜单变化。

## 原说法

论文第 5.1 节要求五份标注中至少两份非空，并以答案是否与任一标注匹配计分。仓库 README 说明 byte 偏移和 token 偏移都可提交；`nq_eval.py` 第 55–63 行说明预测格式不预期同时提供两套，`eval_utils.py` 的注释写明 byte 可用时优先。

## 动手核对

运行 `python3 evidence/verify_nq_span_precedence.py --upstream <UPSTREAM_ROOT>/eval_utils.py`。先对照 `(10,20;1,2)` 与 `(11,21;1,2)` 的 byte，再看 token-only、正常 byte、混合表示及 `(11,21;3,4)` 的双冲突对照。

## 核对结果

标准库 AST 见证实际执行上游 `Span` 与 `nonnull_span_equal`。七组非空输入和一组空值边界均执行。byte 冲突但 token 相同的反例返回 `True`，独立 byte-first 计算为 `False`；byte 与 token 都冲突的新增对照中两者均为 `False`。

## 证据边界

问题只在两边都带 byte 且 byte 不同、token 恰好相同的输入触发。格式说明虽写着“不期望同时提供两套”，代码仍接受它，标注记录也保存两套。token-only 预测不受影响。没有全量日志，不能估计分数或排名变化。若有意 token 兜底，需解释为何不同于 byte 优先规则。

## 来源定位

论文 https://aclanthology.org/Q19-1026.pdf，PDF 第 8 页第 5.1 节 Definition 1；固定代码 https://github.com/google-research-datasets/natural-questions/blob/fb26a3073b1fe636c97302890a27b491d6530130/eval_utils.py，提交 `fb26a3073b1fe636c97302890a27b491d6530130`，第 125–157 行；格式说明 `nq_eval.py` 同提交第 55–63 行，长答案调用第 130–167 行、短答案调用第 209–210 行；README 同提交第 44–50、128–149 行。哈希和 HTTP 200 见 `evidence/sources.json`。

## 调查记录

### 固定材料与主张

- 论文为 *Natural Questions: a Benchmark for Question Answering Research*。本次使用 ACL Anthology PDF，SHA-256 为 `bb1423eb40e9ca3c864bcd9c316d4f84f4f84694924b873ae3e20da1e600dcb6`。PDF 第 8 页是 Section 5 “Evaluation Measures” 和 5.1 “Definition of an Evaluation Measure Based on 5-Way Annotations”。
- 代码固定到 `google-research-datasets/natural-questions@fb26a3073b1fe636c97302890a27b491d6530130`。`eval_utils.py` SHA-256 为 `83f1783159ef450b5d19d6e8e6935ccb1f974a0b7767b87273e8f843a44ba55e`。README 明确 token 偏移和 byte 偏移均可提交，`nq_eval.py` 第 55–63 行规定 byte 可用时优先，注释与实现的 byte-first 分支位于 `nonnull_span_equal`。
- `nq_eval.py` 的 `score_long_answer` 和 `score_short_answer` 都调用该比较函数，所以反例同时适用于单段长答案和短答案 span 集合中的单段比较。

### 预期与实测

见证脚本只接收 `--upstream <UPSTREAM_ROOT>/eval_utils.py`，先读取文件并校验 SHA-256，再用 Python 标准库 `ast` 提取并执行上游 `Span` 类和 `nonnull_span_equal` 函数，没有复制上游源码。当前脚本覆盖七组非空输入：正常 byte、token-only、byte 冲突但 token 相同、byte 相同但 token 冲突、混合表示同 token、混合表示无共享偏移、两套坐标均冲突 `(10,20;1,2)` 与 `(11,21;3,4)`；另有一组 null span 断言边界。实测结果记录在 [`evidence/upstream-run.log`](evidence/upstream-run.log)，可复核脚本在 [`evidence/verify_nq_span_precedence.py`](evidence/verify_nq_span_precedence.py)。

关键反例是 gold `Span(10,20,1,2)` 与 prediction `Span(11,21,1,2)`。实现先在第 141–147 行发现 byte 不相等，但没有结束比较，随后在第 149–155 行按相同 token 返回 `True`。README 的提交格式允许两种偏移同时存在，函数注释的 “Otherwise” 表示只有 byte 不可用时才应回退 token。独立规则按 byte 可用性先决定，反例应为 `False`。

### 替代解释与未做项

最强替代解释是调用方约束每个预测只填一套偏移，或者把两套偏移视为互相校验后允许 token 兜底。公开 README 允许两套形式，示例标注同时带两套字段，因此当前材料不能把这种解释当作已证实。未下载模型权重，未重跑开发集或测试集，也未将局部反例外推为总体分数、榜单或论文结论变化。

### 查重、许可与 AI 参与

四重查重的原样命令和输出见 [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)，本地 cases、submissions、在线 `/registry.json` 与全部 PR 标题均为零命中。固定来源与哈希、四个链接的 HTTP 200 状态见 [`evidence/sources.json`](evidence/sources.json)。原创代码与文档采用 MITNC-1.0 (No Claude)，原创结构化元数据采用 CC BY 4.0，第三方材料不重新授权。调查由 OpenAI Codex（GPT-6.3 Astra）完成，未使用 Claude。与论文及评测项目的利益关系、附件来源、公开权限、元数据、脱敏及本人最终公开确认未代填，需由投稿人本人完成。

### 附件清单

- [`evidence/verify_nq_span_precedence.py`](evidence/verify_nq_span_precedence.py) 只读上游、校验哈希并执行 AST 见证。
- [`evidence/upstream-run.log`](evidence/upstream-run.log) 记录正常对照、反例和边界输出。
- [`evidence/results.json`](evidence/results.json) 保存同一轮见证的结构化结果。
- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt) 记录四重零重复核查。
- [`evidence/sources.json`](evidence/sources.json) 记录固定 URL、版本、位置、哈希、HTTP 状态和双许可声明。
- [`evidence/LICENSE.txt`](evidence/LICENSE.txt) 记录代码、文档、原创 JSON 元数据和第三方材料的许可边界。
- [`evidence/share-card.txt`](evidence/share-card.txt) 是本地 Astro `/contribute/` 导出的带名称原始复制文本（遮蔽名称仅用于另行回读）。
- [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md) 记录本地 Astro `/contribute/` 页面三步互动与复制实测结果。
- [`evidence/word-counts.json`](evidence/word-counts.json) 由 Python `len(body)` 生成，逐段核对前七个 H2 的字符数。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/google-research-datasets/natural-questions/blob/fb26a3073b1fe636c97302890a27b491d6530130/eval_utils.py#L150-L151
定位 fb26a307，eval_utils.py 第 150–151 行
批注 第 145–147 行字节边界相等才直接返回真。不相等时还可继续按词元比较，见第 153–155 行。
~~~
⟦if⟧ ((span_a.start_token_idx >= 0 and span_a.end_token_idx >= 0) and
    (span_b.start_token_idx >= 0 and span_b.end_token_idx >= 0)):
~~~
