# 新主张 · https://arxiv.org/abs/2304.06364v2

## 一句话标题

AGIEval 的 gaokao-mathqa 留有 7 道多选题，单选判分最高只得 98.01%

## 一分钟读懂

AGIEval 用高考、SAT 等真实考试给大模型打分。仓库说明写着 1.1 版选择题都已改成只有一个正确答案。但高考数学选择题文件 gaokao-mathqa.jsonl 里仍留着 7 道真正的多选题，答案写成 AD 或 A B D 这类多字母字符串。判分代码把它当单选题处理，只截取一个字母再做全等比对。就算模型一字不差答对，这 7 题也必得零分，满分被锁死在 344/351，即 98.01%。

## 原说法

仓库 README 第 11 行声明：为便于评测，1.1 版所有选择题任务现在都只有一个正确答案，并点名此前含多选的 Gaokao-Physics 和 JEC-QA 已改为单选。同时，官方判分代码未将 gaokao-mathqa 列入多选列表，按单选题抽取单个选项字母并比较字符串相等。

## 动手核对

假设模型给出了标准答案，先看单选对照，再看多选反例。对照：第 1 题标准答案是 D，模型答 D。反例：第 149 题标准答案是 AD，模型一字不差答 AD。代码会先只截取第一个大写字母 A 到 F，再用等号判断是否等于标准答案。请分别写下两题截取后的结果，判断哪一题能得分。

## 核对结果

离线实测官方判分函数：对照第 1 题输入 D，截取 D，等于 D，判对；全部 344 道单选题均为 344/344。反例第 149 题输入 AD，被截成 A，不等于 AD，判错；7 道多选题全部为 0/7，四类评测设置下满分上限均为 344/351（98.01%）。复算论文第 2、3 表分母仍为 351。

## 证据边界

全库 19 个 JSONL 文件（覆盖 18 项选择题任务）中仅该文件违背单选声明。未重测闭源 API 模型在多选提示下的表现；若剔除这 7 题，该单项分数变化不超过 +1.03 个百分点，占 21 项任务之一，难以改变主表跨模型排名。仓库压缩包无本地 git 历史，匿名接口受 403 限流；此属数据整理缺陷，不构成学术不端。

## 来源定位

https://github.com/ruixiangcui/AGIEval main 提交 84ab72d94318290aad2e4ec820d535a95a1f7552（2024-06-13）README.md 第 11 行、src/dataset_loader.py 第 16-22 与 41 行、src/post_process.py 第 72-78 与 179-196 行、src/evaluation.py 第 17-25 行、data/v1 与 v1_1 的 gaokao-mathqa.jsonl 第 149/150/246/247/248/286/287 行；https://arxiv.org/abs/2304.06364v2 第 2、3 表 GK-Math-QA 行

## 调查记录

### 固定版本与访问信息

- 论文：AGIEval: A Human-Centric Benchmark for Evaluating Foundation Models，arXiv:2304.06364v2（2023-04-13 提交，2023-09-18 修订为 v2，无 v3）。主表来源为论文 `sections/04_experiment.tex:60` 引入的 `tables/main-result.tex`（`tab:zero-shot`、`tab:few-shot`）。
- 仓库与数据：`ruixiangcui/AGIEval` 分支 `main`，提交 `84ab72d94318290aad2e4ec820d535a95a1f7552`（2024-06-13T14:20:49Z，`update AGIEval scripts for ver. 1.1.`，经 `commits/main.atom` 确认；通过 `codeload.github.com` 压缩包获取，解压目录无完整 `.git` 提交历史）。
- 访问日期：2026-12-30。

### 关键代码路径与数据核对

1. `README.md:11` 原文声称：“To facilitate evaluation, now all multi-choice question (MCQ) tasks have one answer only (Gaokao-Physics and JEC-QA used to have multi-label answers).”
2. 全量核查 `data/v1_1/` 下 **19 个 MCQ JSONL 文件（覆盖 18 项选择题任务，含 `sat-en` 与去篇章版 `sat-en-without-passage`）**：
   - `jec-qa-ca.jsonl`（533/533）、`jec-qa-kd.jsonl`（479/479）、`gaokao-physics.jsonl`（174/174）均确为单答案。
   - **唯一违规文件**是 `gaokao-mathqa.jsonl`：共 351 题，其中 **7 题（1.99%）** 是真实的新高考数学多项选择题，答案保存为多字母字符串（1-indexed 行号）：
     - `L149`: `'AD'`
     - `L150`: `'ACD'`
     - `L246`: `'A B D'`
     - `L247`: `'A C'`
     - `L248`: `'B C D'`
     - `L286`: `'CD'`
     - `L287`: `'AC'`
3. `data/v1/gaokao-mathqa.jsonl` 与 `data/v1_1/gaokao-mathqa.jsonl` **逐字节完全一致**（均为 `139,660` 字节），表明该问题自 v1 论文实验起即已存在并延续至 v1.1。
4. 官方评测调用链：
   - `src/dataset_loader.py:16-17,21` 将 `"gaokao-mathqa"` 归入 `chinese_qa_datasets`，但未加入 `multi_choice_datasets = ["jec-qa-kd", "jec-qa-ca", "gaokao-physics"]`；第 41 行提示词亦未告知模型允许多选。
   - `src/post_process.py:72-78,179-196` 对 `gaokao-mathqa` 在 `zero-shot` / `zero-shot-CoT` 下调用 `find_first_capital_letter()`，在 `few-shot` / `few-shot-CoT` 下调用 `parse_few_shot_qa_single_answer()`，仅能返回单个字母（`A`–`G`）或空串 `""`。
   - `src/evaluation.py:17-25` 因 `"gaokao-mathqa"` 不在 `multi_choice_datasets` 或 `math_output_datasets` 中，落入 `else: return prediction == label`（字符串全等比较）。

### 实测对照与反例

附带零依赖 Python 3.9+ 复核脚本 [evidence/verify_agieval.py](evidence/verify_agieval.py)（支持独立镜像模式，也支持 `--repo-path` 直接加载官方 `src/post_process.py` 与 `src/evaluation.py` 并以标准库 stub 替换与判分无关的 `pandas`/`tiktoken` 依赖，脚本会断言 stub 常量与 `src/dataset_loader.py:14-22` 逐字一致）。

直接运行官方 `post_process` 与 `evaluate_single_sample` 的 Oracle 实测结果（输入标准答案本身）：

| 用例 | 行号 | 标准答案 | `zero-shot` / `zero-shot-CoT` 输入 | `few-shot` / `few-shot-CoT` 输入 | 截取输出 | 判分 |
|---|---|---|---|---|---|---|
| 正常对照 | L1 | `D` | `D` | `答案是 D` | `D` | `True`（全部单选 344/344） |
| 反例 1 | L149 | `AD` | `AD` | `答案是 AD` | `A` | `False` |
| 反例 2 | L150 | `ACD` | `ACD` | `答案是 ACD` | `A` | `False` |
| 反例 3 | L246 | `A B D` | `A B D` | `答案是 A B D` | `A` | `False` |
| 反例 4 | L247 | `A C` | `A C` | `答案是 A C` | `A` | `False` |
| 反例 5 | L248 | `B C D` | `B C D` | `答案是 B C D` | `B` | `False` |
| 反例 6 | L286 | `CD` | `CD` | `答案是 CD` | `C` | `False` |
| 反例 7 | L287 | `AC` | `AC` | `答案是 AC` | `A` | `False` |

穷举全部可能的单字符返回集合 `['A','B','C','D','E','F','G','']`，与上述 7 个多选标签匹配数为 `0`。四类设置下的最高理论准确率均为 `344/351 = 98.01%`。

### 论文主表分母影响（复算）

核对 `arXiv:2304.06364v2` `tables/main-result.tex` 第 2、3 表 `GK-Math-QA` 行（共 12 个数值），若剔除这 7 道不可得分的多选题并将分母从 `351` 改为 `344`（按整数题数 `k/351 → k/344` 复算）：

- `TD-003 ZS`: `28.2%` (`99/351=28.21%`) → `99/344=28.78%`（`+0.57 pp`）
- `ChatGPT ZS`: `36.5%` (`128/351=36.47%`) → `128/344=37.21%`（`+0.74 pp`）
- `GPT-4 ZS`: `47.0%` (`165/351=47.01%`) → `165/344=47.97%`（`+0.96 pp`）
- `TD-003 ZS-CoT`: `28.8%` (`101/351=28.77%`) → `101/344=29.36%`（`+0.59 pp`）
- `ChatGPT ZS-CoT`: `33.3%` (`117/351=33.33%`) → `117/344=34.01%`（`+0.68 pp`）
- `GPT-4 ZS-CoT`: `50.7%` (`178/351=50.71%`) → `178/344=51.74%`（`+1.03 pp`）
- `TD-003 FS`: `27.6%` (`97/351=27.64%`) → `97/344=28.20%`（`+0.56 pp`）
- `ChatGPT FS`: `31.3%` (`110/351=31.34%`) → `110/344=31.98%`（`+0.64 pp`）
- `GPT-4 FS`: `39.9%` (`140/351=39.89%`) → `140/344=40.70%`（`+0.81 pp`）
- `TD-003 FS-CoT`: 报告 `33.1%`，最近整数 `116/351=33.05%`（误差 `−0.0516 pp`）→ `116/344=33.72%`（`+0.67 pp`）
- `ChatGPT FS-CoT`: `31.6%` (`111/351=31.62%`) → `111/344=32.27%`（`+0.64 pp`）
- `GPT-4 FS-CoT`: `49.0%` (`172/351=49.00%`) → `172/344=50.00%`（`+1.00 pp`）

注：12 个数值中有 11 个在 `±0.039 pp` 舍入误差内匹配 `k/351`，仅 `TD-003 FS-CoT` 距 `116/351=33.0484%` 差 `−0.0516 pp`。未重新调用闭源 API 模型在多选提示下重测，故无法判断模型若被允许多选能否答对这 7 题。

### 反证、查重与范围排除

- **查重**：检查 `paper-broadside` 登记库 `registry.json` 与全部开放 PR，无 `AGIEval` 重复案件。
- **外部佐证**：检索公开网页发现下游评测框架 `opencompass` 的相关 issue 也提及 `gaokao-mathqa` 混有 344 道单字母标签与 7 道多选标签（如 `AD`/`ACD`），但上游 `ruixiangcui/AGIEval` 当前 `main`（`84ab72d9`）仍未修复。因匿名访问 GitHub REST API 触发 403 限流，完整 issue 列表仅经网页检索核对。
- **推翻条件**：若上游证明这 7 题在正式评测前已被剔除或使用了另一套多选判分脚本且表 2、表 3 分母实为 344，则本主张不成立；现有仓库文件字节与表格 `k/351` 数值均不支持该假设。
- **最强替代解释**：出题时作者可能本意是按单项严格匹配计算且提示词也未说明多选；但这仍与 `README.md:11` “全部选择题任务仅一个答案”的明文声明冲突，且将 7 道无单选正确答案的题保留在分母中。
- **排除在主主张外的其他观察**（仅作记录，不并入本案结论）：`sat-en.jsonl` 与 `sat-en-without-passage.jsonl` 中 L101/L102 存在同题异标（`B` 与 `A`）、`v1_1` 部分高考文件存在完全重复样本、`tables/main-result.tex` 中 `TD-003 Zero-Shot` 平均行印为 `38.1` 而 21 行均值实为 `37.6667`。

### 附件说明、AI 参与、许可与利益关系

- 附件：[evidence/verify_agieval.py](evidence/verify_agieval.py) — 原创零依赖 Python 3.9+ 离线复核脚本（仅含题号、标签字符串与判分函数镜像，不含题干或受版权保护的试卷正文），允许公开。
- AI 参与：本稿选题、核查、复算与起草由 Google Antigravity + Gemini 辅助完成（未使用 Claude；AI 交叉自查不计作人工独立复核）。提交前需由操作者亲自预览互动卡片、核对原文与附件后决定是否公开。
- 许可：原创代码与文档按 MITNC-1.0（No Claude）授权；原创核查数据与表格摘要按 CC BY 4.0 授权。
- 利益关系：无利益冲突（zero COI），与 AGIEval 作者及维护团队无关联。
