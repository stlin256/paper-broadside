# 新主张 · RAGChecker（NeurIPS 2024）

## 一句话标题

同一错误被两类检索块同时支持时，RAGChecker 只计相关类，附录两式可各计一次

## 一分钟读懂

RAGChecker 评估回答里的错误声明来自含真实答案的“相关块”还是不含真实答案的“无关块”。同一错误被两类检索块同时支持时，代码在第 115 行只计入相关类，而论文附录 B.3 两式可各计一次。两条错误声明（一条同时命中两类块、一条仅命中无关块）按附录得 `(0.5, 1.0)`，代码得 `(0.5, 0.5)`，差额恰为重叠数除以总声明数。未重跑完整基准，不推断主表影响。

## 原说法

论文第 5 页 §3.3.3 将错误声明分三类并用第 16 页附录 B.3 两式分别计算“错误且被相关块支持”和“错误且被无关块支持”占全部回答声明的比例；两式未写重叠时优先归相关类的排除条件。

## 动手核对

设两块检索文本（块 1 含真值属相关块，块 2 属无关块）。先用一条仅被块 2 支持的错误声明，按附录与代码各算 `(相关, 无关)`；再让它同时被块 1、块 2 支持；最后合并这两条错误声明重算，比较两口径差额。

## 核对结果

仅无关块支持时两边均为 `(0.0, 1.0)`；单条同时支持时附录两式各计一次得 `(1.0, 1.0)`，代码只计相关类得 `(1.0, 0.0)`；两条合并对照附录得 `(0.5, 1.0)`，代码得 `(0.5, 0.5)`。差额等于同时命中的错误声明占比。

## 证据边界

第 5 页将错误声明分成三类可作避免重复计数的解释，源码第 115 行亦注有 `# to keep them exclusive`，表明这是有意实现，但论文未说明重叠时优先归相关类。本稿未重跑完整基准，不能推断主表影响。

## 来源定位

https://proceedings.neurips.cc/paper_files/paper/2024/file/27245589131d17368cccdfa990cbf16e-Paper-Datasets_and_Benchmarks_Track.pdf NeurIPS 2024 第5页 §3.3.2–3.3.3、第16页附录 B.3；https://github.com/amazon-science/RAGChecker/blob/6091f08c00e676e87a970f2aeb4a23a484746348/ragchecker/computation.py#L103-L124 第115行（同提交 evaluator.py 第236行分发）。

## 调查记录

### 主张与预期
论文把回答声明记为 (c_i^{(m)})。相关块集合 `{r-chunk_j}` 与无关块集合 `{irr-chunk_j}` 按真实答案声明是否被块蕴含来划分。两项噪声敏感度都以全部回答声明为分母，且集合条件独立。只要一个错误声明同时落入两集合，按定义应同时计入两项。

### 固定版本与静态核对
论文 PDF SHA-256、源码 SHA-256、提交 SHA、精确位置及上游链接见 [evidence/paper-sha256.txt](evidence/paper-sha256.txt) 和 [evidence/source-sha256.txt](evidence/source-sha256.txt)。源码第 111–114 行分别构造 `relevant_faithful` 与 `irrelevant_faithful`。两项指标沿 `ragchecker/evaluator.py` 第 236 行共用 `evaluate_noise_sensitivity`。第 115 行执行 `irrelevant_faithful &= ~relevant_faithful  # to keep them exclusive`，表明代码作者有意避免重复计数并优先归入相关类；第 5 页将错误声明分成三类可作避免重复计数的解释，但第 5 页与附录 B.3 两式均未说明重叠时优先归相关类，按附录两式逐式计算时会各计一次。

### 最小复算与实测
输入矩阵按“真实答案声明 × 检索块”和“模型回答声明 × 检索块”排列。正常对照（`normal-exclusive`）只让错误声明被无关块蕴含，两边均为 `(0.0, 1.0)`；单条重叠（`trigger-overlap`）附录为 `(1.0, 1.0)`、代码为 `(1.0, 0.0)`；两条混合（`two-claims-mixed`，一条同时命中、一条仅命中无关块）附录为 `(0.5, 1.0)`、代码为 `(0.5, 0.5)`，差额等于同时命中的错误声明数除以全部回答声明数。`witness.py` 仅用标准库模拟数组（支持广播），在线下载固定提交、核验 SHA-256、用 `ast.parse` 提取真实的 `to_bool` 与 `evaluate_noise_sensitivity` 并执行，未重写目标逻辑或导入第三方包。原始 stdout 见 [evidence/witness-output.txt](evidence/witness-output.txt)，脚本见 [evidence/witness.py](evidence/witness.py)。

### 反向核查与上游状态
正常对照与论文公式一致，排除了矩阵方向或分母写错。相关上游 Issue 36 的标题、state、作者归属和关闭事件见 [evidence/upstream-issue-36.json](evidence/upstream-issue-36.json)。该 issue 作者 `author_association=NONE`，无评论，由报告者自行关闭，不能视为维护者确认。四路查重结果见 [evidence/dedupe.txt](evidence/dedupe.txt)。

### 影响与未做项
本证据锁定指标定义与实现的局部硬失配，未访问模型 API，未重跑 4,162 条基准或论文主表，因而不报告排名变化或总分变化。要量化影响，需在固定数据与检查器输出上统计同时落入两类块的错误声明数量，并对修正版做同一全量对照。

### 许可与 AI 披露
论文和上游源码按其公开许可引用。本投稿包按 MITNC-1.0（No Claude）/ CC BY 4.0 交付。由 OpenAI Codex（GPT-6.3 Astra）参与检索、脚本编写和复核，未调用 Claude。已在本地 Astro `/contribute/` 页面实测生成 Markdown 草稿、互动证据卡三步切换与“复制证据卡”按钮。与论文及评测项目的利益关系、本人对本版正文与全部附件的最终核对及公开同意未由本稿代填，待操作者本人确认声明。

文末 `## 证据摘抄` 仅保留固定公开提交的单行定位代码与语境批注，上游代码仍受原公开许可约束，本稿不重新授权第三方材料；原创说明、脚本与记录按 MITNC-1.0（No Claude）/ CC BY 4.0 公开，转载时请保留固定来源链接、原许可边界与语境。

### 附件清单
- [evidence/witness.py](evidence/witness.py)　标准库 AST witness，在线拉取并校验固定源码后运行两种输入。
- [evidence/witness-output.txt](evidence/witness-output.txt)　`python3 evidence/witness.py` 原始 stdout。
- [evidence/paper-sha256.txt](evidence/paper-sha256.txt)　固定 PDF SHA-256 与 `pdftotext` 页码核对。
- [evidence/source-sha256.txt](evidence/source-sha256.txt)　提交、文件 SHA-256、行号和差异说明。
- [evidence/dedupe.txt](evidence/dedupe.txt)　四路查重及排除清单核对。
- [evidence/upstream-issue-36.json](evidence/upstream-issue-36.json)　相关 issue 的精确状态与作者归属。
- [evidence/README-evidence.txt](evidence/README-evidence.txt)　证据文件用途与许可说明。
- [evidence/link-checks.txt](evidence/link-checks.txt)　README 外链 `curl -fsSI` 实测 HTTP 200。
- [evidence/share-card.txt](evidence/share-card.txt)　Astro `/contribute/` 复制证据卡导出的纯文本卡片。
- [evidence/interactive-card-record.md](evidence/interactive-card-record.md)　Astro `/contribute/` 互动预览三步切换与复制验收记录。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/amazon-science/RAGChecker/blob/6091f08c00e676e87a970f2aeb4a23a484746348/ragchecker/computation.py#L115
定位 6091f08c，computation.py 第 115 行
批注 一条错误声明同时被两类块支持时，这行会清除无关块一侧的标记。
~~~
irrelevant_faithful ⟦&= ~relevant_faithful⟧  # to keep them exclusive
~~~
