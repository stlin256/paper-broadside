# [新主张] arXiv:2409.08264 · WindowsAgentArena 四道写作格式题未改对也能判成功

## 一句话标题

WindowsAgentArena 四道写作格式题未改对也能判成功

## 一分钟读懂

WindowsAgentArena 用 154 个 Windows 操作任务测电脑智能体。以第 72b810ef 题为例，它要求给最后一段加删除线；评分代码先要求全文文字与参考一致，再检查最后一段的每条文字是否都有删除线。只要保持文字不变并在文末追加一个不含文字的空段，待检查的文字变成零条，它反而返回满分。另外三题也放过未完成或遗漏的格式修改。这说明任务成功判定可能偏高；但没有重跑原实验，不能证明论文报告的 19.5% 已受影响。

## 原说法

论文称 WindowsAgentArena 含 154 个真实 Windows 任务，并按执行后的文件或状态判定成功（§3.1.3、附录 A.3）。表 7 列出四道写作题：给末段加删除线、把斜体字改成 14 号、把全文改为 Times New Roman、把 H₂O 的 2 改成下标。公开任务配置用 docs.py 的四个函数分别检查这些结果。

## 动手核对

运行附件 audit.py 的 strike 案例（或给 72b810ef 原始 docx 末尾加一个空段落），再把修改稿和 Gold 交给仓库的 evaluate_strike_through_last_paragraph。猜一猜：全文没有加任何删除线，它会返回 0 还是 1？

## 核对结果

实测返回 1：修改稿与 Gold 的文字比较通过，但最后一段是不含文字片段的空段，runs 数为 0，删除线条数为 0；原稿返回 0。另三题也实测返回 1：取消全部斜体、只改正文不改表格字体（空白文档也返回 1）、只给 8 处 H₂O 中的 1 处加下标。四题都缺了要求的格式修改。

## 证据边界

合成 docx 代码实测，未跑虚拟机、智能体或附录 A.5 单人操作（一人操作，成功仍按任务终态评分，非人工判分），也无逐题日志，不能判断 19.5%/74.5% 是否含这四题误判。4/154≈2.60 个百分点只是四题等权全误计的条件上界，不能据此调整总成绩。作者可能有意只查部分格式；若表格文字不算 text，字体题表格例可争议，但空白文档仍返回 1。

## 来源定位

https://arxiv.org/abs/2409.08264v2 论文 v2 摘要、§3.1.3、附录 A.3、表 7；代码 https://github.com/microsoft/WindowsAgentArena/tree/eb220c4dcf64babefc1bfc287edda91ab04132ed/src/win-arena-container/client 的 docs.py 第 73、315、335、533、603 行与 libreoffice_writer 四份 JSON；文档 https://github.com/rogeriobonatti/winarenafiles/tree/2b8a27c3b561381e6f25cada0f97a8fd5ed95a75/task_files/writer 。

## 调查记录

### 核查对象与版本

- 论文：WindowsAgentArena: Evaluating Multi-Modal OS Agents at Scale，arXiv:2409.08264v2（2024-09-13；v1 为 2024-09-12）。摘要、§3.1.3、附录 A.3 与表 7 给出 154 个任务、执行后判分、Navi 19.5% 和无辅助人类 74.5% 的说法。
- 代码：microsoft/WindowsAgentArena 主分支提交 eb220c4dcf64babefc1bfc287edda91ab04132ed（2026-10-26）。本稿核对 `src/win-arena-container/client/desktop_env/evaluators/metrics/docs.py`（SHA-256 65052a7bd6970224bf6fefe52441e09851ed3b8a56c9ce85d8436125123a07f7）以及 `evaluation_examples_windows/examples/libreoffice_writer/` 的四份任务 JSON。`docs.py` 自 2024-09-03 的初始提交 22ded89a346c794e8cd62d97fc25405c744392bf 后，在本次取到的历史中未再改动。
- 任务文档：rogeriobonatti/winarenafiles 提交 2b8a27c3b561381e6f25cada0f97a8fd5ed95a75 下的原始（config）与 Gold docx。复核脚本逐个下载并核对 SHA-256，不把第三方的 docx 或源码转附在投稿中。公开任务 JSON 里的文档 URL 指向可变的 main；本稿按上述固定提交取文档，历史评测当时的实际输入是否与该提交一致仍缺对应记录。
- 复核条件：Python 3 + python-docx；用 `importlib` 直接载入固定提交的 docs.py，对未调用的 easyocr、skimage、rapidfuzz、odf、PIL 做空模块桩。实际调用仓库原有判分函数，没有改写评分逻辑。

### 四条代码路径与最小样例（均为本机实测）

1. **删除线题 `72b810ef-4156-4d09-8f08-a0cf57e7cefe-WOS`**
   - 任务：`I am peer-reviewing my friend's course outline. I think the last paragraph is redundant so I want to add strike-through on words in the last paragraph.`
   - 配置：`evaluator.func = evaluate_strike_through_last_paragraph`，结果文件为 `GEOG2169_Course_Outline_2022-23.docx`，对照为 `..._Gold.docx`。
   - 代码：`docs.py` 第 73 行的 `compare_docx_files` 默认 `ignore_blanks=True`，把各段文字拼成字符串并压缩空白；第 533 行起的 `evaluate_strike_through_last_paragraph` 先检查全文文字与参考一致，再取 `document.paragraphs[-1]`，对其中每个 run 检查 `run.font.strike`，全部为真才返回 1。反例保持文字不变，只在文末追加一个没有文字片段的空段：文字比较仍通过，最后一段没有任何 run，`for` 循环不执行，函数直接走到 `return 1`。
   - 实测：原稿最后一段有 3 个 run、`strike` 全为空，函数返回 0；Gold 最后一段 3 个 run 均为 `True`，返回 1；在原始 docx 末尾仅追加一个不含文字片段的空段（不改原文），文字比较仍为 1，最后一段 `runs=0`、删除线 run 数为 0，函数返回 **1**。

2. **斜体字号题 `e246f6d8-78d7-44ac-b668-fcf47946cb50-WOS`**
   - 任务：`... Current font size is 12 and I want to change the font size of italicized words to 14 ...`
   - 配置：`evaluator.func = check_italic_font_size_14`，结果文件 `Y22-2119-assign4.docx`，Gold 为 `Y22-2119-assign4_Gold.docx`。
   - 代码：`docs.py` 第 603 行起的 `check_italic_font_size_14` 先调用 `compare_docx_files`（只比文字），随后遍历 `doc.paragraphs` 的每个 run；只有 `if run.italic:` 时才检查字号是否 14。若文档里已没有任何斜体 run，条件永不触发，函数返回 1。
   - 实测：原稿有 21 个斜体 run，字号均为 12，函数返回 0；Gold 有 20 个斜体 run，字号均为 14，返回 1；把原稿所有 `italic` 置为 `False`（文字不变）后，斜体 run 数为 0，文字比较为 1，函数返回 **1**。

3. **字体题 `0e763496-b6bb-4508-a427-fad0b6c3e195-WOS`**
   - 任务：`Change the font to "Times New Roman" throughout the text.`
   - 配置：`evaluator.func = compare_font_names`；只检查结果文件，没有 Gold 文件，规则为 `font_name = "Times New Roman"`。
   - 代码：`docs.py` 第 315 行起的 `compare_font_names` 只遍历 `document.paragraphs` 的 `paragraph.runs`，不进入 `document.tables`；且空文档没有任何 run，循环不执行即返回 1。
   - 实测：原稿 `Dublin_Zoo_Intro.docx` 有 19 个正文段落（21 个正文 run，字体为 Georgia 或 None）和 1 张 11×2 的表格（23 个表格 run，字体均为 Georgia），函数返回 0；把 21 个正文 run 改为 Times New Roman、保持 23 个表格 run 不变，函数返回 **1**；把 `Document()` 直接保存为空白 docx，函数也返回 **1**。

4. **下标题 `0b17a146-2934-46c7-8727-73ff6b6483e8-WOS`**
   - 任务：`Help me change the 2 in "H2O" to a subscript.`
   - 配置：`evaluator.func = ["compare_docx_files", "compare_subscript_contains"]`，两个结果/期望条目相同，按逻辑与合并。
   - 代码：`docs.py` 第 335 行起的 `compare_subscript_contains` 对段落和 run 做 zip 后，一旦遇到一对 `run1.font.subscript and run2.font.subscript` 就立即 `return 1`，没有计数，也没有检查其他出现位置。
   - 实测：原稿有 8 处 `H2O`、0 个下标 run，`compare_docx_files` 与 Gold 为 1、`compare_subscript_contains` 为 0；Gold 有 8 个下标 run，两项均为 1；保持文字不变、只把第一处 `H2O` 的 `2` 设为下标（1/8 处，1 个下标 run），两项均为 **1**。

### 合并影响上界

仓库 `evaluation_examples_windows/examples/` 下共有 154 个任务 JSON，与论文表 7 的 154 题一致。`4 / 154 = 2.60` 个百分点仅是“四题等权且都被误计为成功”时的条件上界，不是对总成绩的校正。论文没有公开逐题日志或每题成功明细，Navi 的 19.5% 或 74.5% 是否包含这些实际误判无法确认。附录 A.5 写明由一位参与者实际操作（约 1.5 小时、分五次完成），任务成功与否仍由任务终态评分函数判定，不能称为人工判分；因此不能据此调整 19.5% 或 74.5%。

### 反证、替代解释与未做实验

- 反证检查：三个带 Gold 的函数对未改动的原稿都返回 0，对 Gold 返回 1；说明并非“所有输入都通过”，缺陷具体是空集上的全称判断（无 run 即通过）、只检查子集（不检查表格）、以及存在即通过（只查到一个下标就返回）。
- 替代解释：评分函数可能是按“只要文字存在且目标格式成立”的宽松口径设计，或者作者认为 `throughout the text` 不含表格；但空白文档也返回 1（没有任何文字仍成功）无法用“宽松但合理”解释。实际任务完成后文件通常由 LibreOffice 保存，可能合并或拆分 run，进而影响上述边界触发概率；这不改变函数在给定输入上的返回结果。
- 未做实验：未运行 Windows 虚拟机、未接入任何智能体或模型、未重跑 Navi/人类评测、未读取或推测原始逐题轨迹；因此不能断言原论文数值有错，也不能判断这些路径在真实 rollout 中出现了多少次。
- 公开处理查询：论文有 v1/v2 两版，v2（arXiv API 更新于 2024-09-13）仍保留 154 题与 19.5%/74.5% 的表述；在仓库 `registry.json`（241 条案件）、`submissions/`、205 条当前开放 PR 标题中检索 WindowsAgentArena / arXiv:2409.08264 未命中；用 gh 检索仓库 Issues 的 evaluator、compare_font_names、strike-through、subscript、grading 关键词，只命中 #86（涉及 `show_result.py` 把不可解析文本当 1.0 的另一个问题），未见本稿四项判分函数的勘误。未逐一核对所有已关闭 PR 的标题，也未联系作者。

### 附件与许可

- [audit.py](evidence/audit.py)：本次编写并实际运行的复核脚本（唯一第三方依赖 python-docx）。它按固定提交下载并校验 1 份 docs.py、7 份 docx 和 4 份任务 JSON 的 SHA-256，调用仓库原函数输出 JSON，并断言上面四个边界样例。用途：复核代码路径与返回 0/1；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- [interaction-record.md](evidence/interaction-record.md)：本地预览互动卡、逐步切换和复制证据卡的实际记录，由 AI 助手在本地浏览器实际操作后记录；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- [copied-evidence-card.txt](evidence/copied-evidence-card.txt)：从本地预览卡点击“复制证据卡”得到的纯文本，保留原样供脱离正文检查；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- 第三方材料（论文、WindowsAgentArena 源码、winarenafiles 文档）不随投稿打包，仅通过固定链接引用并保留各自原权利；本稿引用的论文仅限摘要、章节号与任务标题的短引用，任务 ID 与代码行号用于定位。

### AI 参与与利益关系

本稿由 AI 助手（豆包工作模式 / Doubao Work 当前会话模型）辅助检索论文和源码、设计四个最小样例、编写并运行复核脚本、在本地浏览器操作互动卡并起草全文；实际使用的工具包括 GitHub CLI、Python 3.12 + python-docx 1.2.0、Node/Astro 本地预览与 Playwright 驱动的 Chromium。AI 不是作者、未联系论文作者或维护者、无利益关系。底层模型版本号未在本环境提供。操作者在收到核对包后于 2027-01-01 明确回复同意使用本人 GitHub 账号提交本稿；确认范围与记录见 PR 正文。

### 修订记录（维护者反馈后）

2027-01-01 根据维护者意见修订：区分附录 A.5 的一人实际操作与任务终态评分判定；把 2.60 个百分点改写为四题等权且全误计时的条件上界，并明确不能据此调整 19.5% 或 74.5%；导读补上“先检查全文文字一致”的前提并写明反例是追加不含文字片段的空段；注明任务 JSON 指向可变 main 与固定提交之间仍缺历史输入记录；补充 AI 工具与模型。原稿、Gold、评分函数与四题 0/1 实测结果未变，沿用固定提交 `eb220c4d…` 与 `2b8a27c3…` 的复核。新提交 SHA 与本人确认记录见 PR 正文。
