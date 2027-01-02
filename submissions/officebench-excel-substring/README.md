# [新主张] arXiv:2407.19056 · OfficeBench 精确评分用子串匹配，98 分写成 980 也算通过

## 一句话标题

OfficeBench 精确评分用子串匹配，98 分写成 980 也算通过

## 一分钟读懂

OfficeBench 用 300 个办公任务测智能体。论文把“Carol 的期中成绩改成 98 分”列为 Excel 单元格精确评分示例；官方评分把表格读成“(21, 2): 98”，用 pattern in content 做子串判断。实测：把该格改成 980 或 98.5，评分仍返回通过，改成 99 才失败；要求“Y”填“Yes”也通过。300 个任务配置中 31 个用该函数、21 个仅靠它评分；21 个能被前缀扩展错误值通过。未跑模型评测，不能重算论文的 47.0%。

## 原说法

论文 §4.3 说采用精确匹配与模糊匹配，并称精确匹配会判断智能体最终输出是否与参考答案完全一致；表 6 把 `excel_cell_value(index=(21,2), content="98")` 列为精确匹配例子，对应任务要求把 Carol 的期中成绩改成 98（任务 1-5/subtasks/0.json）。

## 动手核对

打开固定提交的 `utils/evaluate.py` 第 119–132 行，或运行附件 audit.py；在任务 1-5/subtasks/0.json 的 testbed 中把 `data/score.xlsx` 的 (21,2) 由 97 改成 980（或 98.5），再调用 evaluate_excel_cell_value。猜一猜：评分返回 True 还是 False？

## 核对结果

实测返回 True：excel_read_file 输出“(21, 2): 980”，函数只检查“(21, 2): 98”是否为其子串；改成 99 才返回 False。1-6 题要求填“Y”，填“Yes”也通过。300 个任务配置中 31 个调用该函数，21 个只依赖它；把这 21 个任务的 53 个单元格改为前缀扩展的错误值后，21/21 全部通过。

## 证据边界

未运行原始 Docker、完整评测或任何模型，也未拿到模型逐题输出，因此不能判断论文表 2 的 47.0% 等成绩是否包含这些误收。若作者本意是把 980、98.5 或 Yes 视作可接受的近似答案，则属于设计选择；但论文把该函数列为精确匹配，要求“完全一致”。独立复算仅覆盖单元格读取与评分函数，不含生成模型行为。

## 来源定位

https://arxiv.org/abs/2407.19056v1 论文 §4.3、表 6；代码 https://github.com/zlwang-cs/OfficeBench/tree/b978b808667c32b52ce19a67ce1def1de9ae02b7 的 utils/evaluate.py 第 119–132 行，evaluation.py 第 17–28 行，apps/excel_app/excel_read_file.py 第 27–46 行，tasks/1-5/subtasks/0.json、tasks/1-6/subtasks/1.json 及对应 testbed。

## 调查记录

### 核查对象与版本

- 论文：OfficeBench: Benchmarking Language Agents across Multiple Applications for Office Automation，arXiv:2407.19056v1（2024-07-26；访问于 2027-01-01）。§4.3 把评估方法分为 Exact Matching、Fuzzy Matching 和 Execution-based Evaluation，并称精确匹配使用标注的参考答案判断输出是否“match them exactly”；表 6 将 `excel_cell_value(index=(21,2), content="98")` 列在 Exact 一栏。论文表 2 报告 300 个任务的通过率，例如 GPT-4 Omni 总体 47.00%。
- 代码：zlwang-cs/OfficeBench，固定提交 `b978b808667c32b52ce19a67ce1def1de9ae02b7`（2026-03-31；默认分支 HEAD）。核对文件：`utils/evaluate.py`（SHA-256 `f4a675a5…`）、`evaluation.py`（`db9d7d44…`）、`apps/excel_app/excel_read_file.py`（`3d9cd1c3…`）、`tasks/1-5/subtasks/0.json`（`226e298a…`）、`tasks/1-6/subtasks/1.json`（`11fc0cc0…`）以及对应 testbed 的 xlsx。`audit.py` 逐个下载并核对完整 SHA-256；完整哈希与 31 个使用该函数的配置清单在脚本中。
- 任务规模与对应：论文与仓库 README 称 300 个任务（Single App 93、Two Apps 95、Three Apps 112）；固定提交下 `tasks/*/subtasks/*.json` 本地枚举也为 300 个评分配置。论文的 Table 6 例子与 `tasks/1-5/subtasks/0.json` 的评分配置一致：要求把 `data/score.xlsx` 的 (21,2)（原值 97）改为 98。

### 代码路径与最小对照

1. **单元格读取格式**
   - `apps/excel_app/excel_read_file.py` 第 27–46 行：`excel_read_file()` 遍历工作表，把每个单元格写成 `({row_idx}, {col_idx}): {value}\t`，每行追加换行；空单元格写成 `[Empty Cell]`。任务 `tasks/1-5` 的 (21,2) 写成 `98` 后，输出片段为 `(21, 2): 98\t`。

2. **评分配置到函数的调用链**
   - `evaluation.py` 第 17–28 行：`evaluate_output()` 读取 `config['evaluation']`，对每个条目用 `function` 名字调用评估函数，所有条目都返回真才判该任务通过。
   - `utils/evaluate.py` 第 119–132 行的 `evaluate_excel_cell_value()`：读取 xlsx 的文本表示后，对配置中的每个 `{row, col, value}` 构造 `pattern = f'({match["row"]}, {match["col"]}): {match["value"]}'`，只检查 `if pattern in content: continue`；否则返回 False，全部匹配则返回 True。
   - 关键差异：`pattern in content` 是子串判断，不检查单元格值是否到此结束。目标值 `98` 的 pattern 是 `(21, 2): 98`，它会匹配 `(21, 2): 980`、`(21, 2): 98.5`、`(21, 2): 98 points`，但不会匹配 `(21, 2): 99`；目标值 `Y` 的 pattern 会匹配 `Yes`。这不是浮点舍入或空行问题，而是字符串前缀匹配。

3. **正常对照与最小反例（本机实测）**
   - 正常值：把任务 1-5 的 (21,2) 设为 98，`evaluate_excel_cell_value` 返回 True。
   - 错误值：设为 980，读取出的 token 是 `(21, 2): 980`，函数仍返回 True；设为 98.5 也返回 True；设为 99 返回 False。完整配置（任务 1-5/subtasks/0.json 只有一个评估条目）因此会把 980 或 98.5 判为通过。
   - 字符串对照：任务 1-6/subtasks/1.json 要求表头 `Attendance`、第 2–6 行值为 `Y`。把第 2–6 行这 5 个单元格都写成 `Yes` 后，两条评估条目都返回 True；写成 `No` 返回 False。
   - `audit.py` 使用固定提交的 `utils/evaluate.py` 原函数和 `excel_read_file.py` 原读取器，未改写判分逻辑；仅用标准库桩隔离无关的 OCR/PDF/Word 依赖导入，并把 xlsx 复制到临时目录后改值。

4. **影响范围的静态扫描与重放**
   - 扫描固定提交的 300 个 `tasks/*/subtasks/*.json`：31 个配置的 `evaluation` 含 `evaluate_excel_cell_value`；其中 21 个配置的所有评估条目都只有这一个函数（只用它判分）。`audit.py` 下载并核对这 31 个配置与 5 个涉及 testbed 的全部 23 个文件（外加 3 个代码文件，共 57 个文件）的 SHA-256，并复核 31/21 的计数。
   - 对 21 个只用该函数的配置，逐个复制对应 testbed，把配置列出的 53 个匹配单元格改为“前缀扩展”的错误值：数值按位数扩展（98→980，1→10，0→字符串 `00`），`Y`→`Yes`、`N`→`No`，其余文本末尾加一个空格；再运行原函数。结果 21/21 个配置全部返回通过（`audit.py` 输出 `only_configs_wrong_value_accepted: 21`、`only_configs_matched_cells: 53`）。这证明不一致不只出现在一个题例，而是所有仅用该函数的任务都能被这种错误值判通过。
   - 未对另外 10 个同时使用其他评估函数的配置做完整错误提交重放；它们仍可能因其他检查失败，所以 31 个是“使用该函数的配置数”，不宣称 31 个都能仅靠此问题整题通过。

### 反向验证、替代解释与未做项

- 反向检查：改值 99 时返回 False，说明函数不是无条件通过；检查列/行号也不匹配时 `pattern` 不在 `content` 中。问题集中在目标单元格值被当作前缀匹配，缺少对结束边界的检查。
- 最强替代解释：作者可能把 Excel 单元格检查当成宽松的模糊匹配，接受 `980`、`Yes` 等近似写法。但论文 §4.3 将 Exact Matching 定义为检查是否与参考答案“match them exactly”，表 6 明确把 `excel_cell_value` 放在 Exact 一栏，且该函数的名称和代码也没有模糊归一化或容差说明；`980` 与 `98` 是十倍差异，难以视为同值。若作者确认这是有意设计，则应属于设计选择/文档错配，而不是“精确匹配”的代码实现。
- 主表影响：论文表 2 报告 GPT-4 Omni 等模型的总通过率（例如 47.00%），但公开仓库没有随附逐题模型输出或评分日志；本稿没有运行任何 LLM 智能体，不能确认这些成绩中实际出现过前缀扩展错误值，也不能重算 47.0% 或排名。要判断主表是否受影响，需要作者提供逐题输出，或用原评估器重放固定模型输出并检查被接受的 980/Yes 等单元格。
- 未做项：未构建/运行 OfficeBench Docker 环境，未运行完整 300 题评测，未审计其他评估函数（如 `evaluate_contain`、`evaluate_excel_cell_comparator`、日历重叠检查等），也未验证 `evaluation.py` 的完整流程对多条目配置的行为；上述结论只覆盖 `evaluate_excel_cell_value` 的读取与判分行为及 21 个仅用该函数配置的重放。
- 公开处理查询：在仓库 `data/cases`、`submissions/`、当前开放 PR 标题与 zlwang-cs/OfficeBench Issues/PRs 中检索 OfficeBench / 2407.19056 / excel_cell_value / substring，未发现已有相同报告（访问日期 2027-01-01）；未联系论文作者或维护者。

### 附件与许可

- [audit.py](evidence/audit.py)：本稿原创复核脚本；下载固定提交的代码、31 个评分配置和 5 个 testbed 文件并校验 SHA-256，运行原 `evaluate_excel_cell_value` 做最小对照与 21 配置重放。依赖 openpyxl；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- [interaction-record.md](evidence/interaction-record.md)：本地预览互动卡、逐步切换与复制证据卡的实际记录；来源：本稿原创；许可：MITNC-1.0。
- [copied-evidence-card.txt](evidence/copied-evidence-card.txt)：本地预览卡点击“复制证据卡”得到的纯文本，用于脱离正文检查；来源：本稿原创；许可：MITNC-1.0。
- 第三方材料（论文、OfficeBench 源码、任务配置、testbed xlsx）未打包，仅通过固定提交链接引用并保留各自原权利；附件不含原论文图片或试题正文。论文引文仅限 §4.3 的短句、表 6 的示例与任务 ID。

### AI 参与与利益关系

本稿由 AI 助手（豆包工作模式 / Doubao Work 当前会话模型）辅助检索论文与仓库、定位代码路径、构造最小 xlsx 对照、编写并运行复核脚本、在本地浏览器操作互动卡并起草全文；使用的工具包括 GitHub CLI、Python 3.12 + openpyxl 3.1.5、Node/Astro 本地预览与 Playwright 驱动的 Chromium。底层模型版本号未在本环境提供。AI 不是作者，未联系论文作者或维护者、无利益关系。操作者已于 2027-01-01 核对本稿并回复“全部确认”，同意公开、按 MITNC-1.0 / CC BY 4.0 授权并沿用第三方原许可；对应提交与确认记录见 PR 正文。

### 修订记录

2027-01-01 按维护者复核意见修订：把任务 1-6 的行号改为第 2–6 行；更新操作者确认状态表述；为 `audit.py` 增加 `fire`、`icalendar`、`pytz` 的空桩，使其在仅安装 `openpyxl` 的干净环境也能运行。三件附件中的互动记录与复制证据卡未变（卡片正文七段未改），沿用原确认。
