# 新主张 · LiveCodeBench（arXiv:2403.07974v2）

## 一句话标题
续跑测试输出预测时，一条旧结果会跳过同题其余用例

## 一分钟读懂
LiveCodeBench 测试输出预测集有 442 条用例，仅来自 185 道 LeetCode 题，同一 question_id 有多条 test_id。续跑参数 --continue_existing 只按 question_id 判重：该题只要有一条旧结果，其余 test_id 用例就不再生成。4 条合成用例中，旧结果只有 q1/0，预期还差 3 条，实际只再跑 2 条；真实评测因样本 4、生成 3 组报 IndexError。

## 原说法
README 称可用 --continue_existing 或 --continue_existing_with_eval 复用旧计算；论文第 2 节说每个问题提供一组固定测试输入，模型逐个预测对应输出。runner 按 (question_id, test_id) 排序测试输出预测样本。因此续跑应只跳过已完成的用例，其余仍会生成。

## 动手核对
运行 evidence/verify_resume_testoutput.py --repo /path/to/LiveCodeBench。输入 4 条用例（q1/0、q1/1、q2/0、q2/1），旧结果含非空 q1/0 与空 output_list 的 q1/1。对照中 4 条问题号各不相同；反例中旧题号仍含 q1，但 q1/1 尚未生成。核对剩余列表、保存行数及评测报错。

## 核对结果
对照：4 条唯一问题号，续跑 3 条，保存 4 条，真实评测 pass@1=1.0。反例：预期续跑 q1/1、q2/0、q2/1 共 3 条，实际只跑 q2/0、q2/1，q1/1 被跳过，保存 3 条；main() 给出样本 4 条、生成 3 组，真实 test_output_metrics 报 IndexError。

## 证据边界
只在 Python 3.11.9 上实测 4 条合成数据；缺失依赖用空壳，runner 与 get_metrics 用假记录器，真实 test_output_metrics 单独复核。不推断这类旧文件如何产生，只证明过滤会跳过未完成的同题用例；代码执行场景仅静态推断。不影响单次完整评测。

## 来源定位
https://github.com/LiveCodeBench/LiveCodeBench/tree/28fef95ea8c9f7a547c8329f2cd3d32b92c1fa24 lcb_runner/runner/main.py:44-59；README.md:102,112-118；lcb_runner/runner/scenario_router.py:62-65；lcb_runner/evaluation/compute_test_output_prediction_metrics.py:83-94；论文 https://arxiv.org/html/2403.07974v2 第 2 节、第 3.3 节；数据卡 https://huggingface.co/datasets/livecodebench/test_generation。

## 调查记录

### 对象与版本

- 上游仓库：`https://github.com/LiveCodeBench/LiveCodeBench`，`main` 分支固定提交 `28fef95ea8c9f7a547c8329f2cd3d32b92c1fa24`（2025-07-16，提交信息 `fix: typo in the Explorer URL top README (#109)`）。
- 调查时在外部固定提交克隆中核对，`git status --porcelain` 为空，未改动仓库文件；附件脚本用 `--repo` 指向该克隆。
- 访问与实测日期：2026-12-31。操作系统 Windows，Python 3.11.9，numpy 2.4.2。
- 论文：arXiv:2403.07974v2（2024-06-06），第 2 节 “Holistic Evaluation” 的 “Test Case Output Prediction” 段，以及第 3.3 节 “Code Execution” 段。

### 原说法与文档位置

- README.md:102：更新到 v2 时可用 `--continue_existing` 或 `--continue_existing_with_eval` 复用旧生成或旧评测。
- README.md:112-118：对更小的子集或版本，可用 `--continue_existing` 复用旧生成；旧评测再用 `--continue_existing_with_eval`。
- 论文第 2 节说，测试输出预测会为每个问题提供一组固定测试输入（“a fixed set of test inputs for each problem”），模型只预测这些输入对应的输出；也就是说同一道题对应多个测试用例。
- 论文第 3.3 节说，代码执行最终数据集是“479 samples from 85 problems”。
- 数据卡 `livecodebench/test_generation` 说明该集有 442 个实例，取自 185 道 LeetCode 题。
- 代码里 `lcb_runner/runner/scenario_router.py:62-65` 把测试输出预测样本按 `(question_id, test_id)` 排序，而不是按 `question_id` 唯一标识。

### 代码路径

1. `lcb_runner/runner/main.py:31-59`：`--continue_existing` 读取旧生成结果，先过滤 `output_list` 为空的行。
2. `main.py:49-51`：只收集旧结果的 `question_id` 到 `old_save_results_question_ids`。
3. `main.py:52-56`：`remaining_benchmark` 只保留 `question_id` 不在该集合中的样本。这里没有检查 `test_id`（测试输出预测）或 `id`（代码执行）。
4. `main.py:64-68`：runner 只为 `remaining_benchmark` 生成；`main.py:74-89` 把旧结果与新结果合并排序后写出。
5. 普通 `--continue_existing` 的评测在 `main.py:159-160` 调用 `get_metrics`，传入完整 `benchmark`（始终是全部行）与续跑后合并的 `combined_results`（被跳过的行没有生成）；`scenario_router.py:188-204` 再进入对应指标。第 135–136 行属于 `continue_existing_with_eval` 且已有旧评测的另一分支。
6. `lcb_runner/evaluation/compute_test_output_prediction_metrics.py:83-94`：`for idx in range(num_samples)` 用同一个 `idx` 取 `samples[idx]` 和 `generations[idx]`；生成组数不足即 `IndexError`。

### 实测输入与输出

核查脚本：`evidence/verify_resume_testoutput.py`；完整实测记录：`evidence/verify_output.txt`。脚本用 `--repo` 指向固定提交克隆，从其中导入真实的 `lcb_runner.runner.main` 和 `test_output_metrics`，并打印提交号与关键源文件的 SHA-256。

- 依赖处理：环境中 `torch`、`numpy` 可用，实测直接导入；缺失的 `datasets`、`tqdm`、`anthropic` 用最小空壳模块占位。runner 的 `run_main` 与 `main.get_metrics` 用本地假记录器替换，用来记录传给它们的样本数量并返回固定占位值；生成内容不参与结论。`main()`、续跑过滤、保存路径、`sort_and_extract_save_results`、`test_output_metrics` 都是固定提交中的真实函数。
- 正常对照输入：benchmark 为 `q1/0、q2/0、q3/0、q4/0`；旧结果 1 条 `q1/0`。
- 正常对照实测：`remaining = [(q2,0),(q3,0),(q4,0)]`；保存行 4 条；传给 `get_metrics` 的样本 4 条、生成 4 组；真实 `test_output_metrics` 在预期输出为 `"0"`、预测为 `"0"` 时返回 `pass@1 = 1.0`。
- 最小反例输入：benchmark 为 `q1/0、q1/1、q2/0、q2/1`；旧结果仍只有 1 条 `q1/0`。
- 最小反例实测：预期剩余 `[(q1,1),(q2,0),(q2,1)]`；实际剩余 `[(q2,0),(q2,1)]`；被跳过的未完成用例是 `(q1,1)`；保存行只有 `[(q1,0),(q2,0),(q2,1)]`（3 条）；交给 `get_metrics` 的样本数 4、生成组数 3。
- 把上述 4 条样本、3 组生成交给真实的 `test_output_metrics`，复现 `IndexError: list index out of range`。
- 对照反例 B（与第 44–48 行过滤直接对应）：旧结果同时含非空 `q1/0` 与 `output_list=[]` 的 `q1/1`。真实 `main()` 先丢弃空行 `q1/1`，但因 `q1/0` 仍在，旧题号集合仍含 `q1`；随后按题号过滤又跳过 `q1/1`。实际剩余仍是 `[(q2,0),(q2,1)]`，保存仍是 `[(q1,0),(q2,0),(q2,1)]`，样本 4 条与生成 3 组交给真实 `test_output_metrics` 再次报 `IndexError`。这直接验证“部分旧结果会触发”，不依赖对文件产生方式的猜测。

### 实测与静态推断

- 已实测：固定提交的 `main()` 续跑过滤与保存、`sort_and_extract_save_results`、真实 `test_output_metrics` 的控制组通过和反例 `IndexError`。
- 仅静态推断：代码执行场景复用同一段 `question_id` 过滤（`main.py:49-56`），而论文称 479 个样本来自 85 道题；因此它也会受同类问题影响，但本次未在代码执行场景做实测，也未验证其生成数量不足时下游会报错还是静默截断。
- 未做：没有加载或逐条运行真实的 442 条 `test_generation` 数据，也没有调用任何模型 API。

### 反证与替代解释

- 若旧结果中的每一行都已覆盖同题全部用例，按 `question_id` 过滤不会漏行；脚本反例 B 则给出一个合法的部分旧状态：`q1/0` 非空、`q1/1` 的 `output_list` 为空。第 44–48 行明确会先丢弃空输出行，却随后用剩下的题号跳过同题其他用例；因此代码路径接受这类输入，但本稿不主张它一定来自执行中断。
- 控制组表明，当 `question_id` 唯一时续跑逻辑工作正常，缺陷并非由合成行构造或工具链占位造成。
- 数据卡称 442 个实例来自 185 道题，说明 `question_id` 在真实数据中重复；论文第 2 节也说明每个问题有一组固定测试输入。
- 最强替代解释：如果测试输出预测的旧结果总能保证按题完整写入，或者官方从未在部分完成状态下续跑，则实际运行不会触发。我们只验证旧文件为部分状态时会发生什么，不推断中断或写盘时机；`main.py:64-89` 是先取回整批 `results`，再合并旧结果并一次写出 JSON，并没有逐题写盘路径。旧文件从何而来、是否来自官方运行，本稿未确认，也没有官方续跑日志。

### 查重与覆盖

- paper-broadside：2026-12-31 较早收集的 368 条 PR 标题中，`livecodebench`、`live-code-bench`、`live_code_bench` 均 0 命中。提交前最后一次复核为 386 条 PR、上游 main 更新到 https://github.com/stlin256/paper-broadside/commit/d77b775dc3eeb3617988e9bf4e5c6a0451c5bc3a；此时仅有 [PR #377](https://github.com/stlin256/paper-broadside/pull/377)，它检查的是 `compute_code_execution_metrics.py:12-13` 的输入回显跳过候选，与 `main.py:44-59` 的续跑题目编号过滤是不同文件、不同条件和不同后果，不构成本项的重复。其余既有稿件与数据中检索五个关键词均无命中。
- 上游 LiveCodeBench：枚举 121 个 issue（含 7 个带 `[Withdrawn]` 标签的历史项）和 66 个 PR 的标题与正文；检索快照保留在调查目录，不属于公开附件。
- 与本题最接近的是开放 PR #178 `Preserve per-problem verdicts and pass@k detail when resuming evaluations`：其 diff 只改 `main.py:135-155` 的指标合并与 `runner_utils.py`，没有改 `main.py:44-59` 的续跑行过滤；其说明针对 verdict 与 pass@k detail 的合并，不涉及按 `question_id` 跳过同题其他 `test_id`。
- 其他相关开放项：#153/#154 只处理加载器的日期、发布版本参数；#158/#174 处理代码执行的 input-echo 分母；#184 处理空判定列表；#187 处理 `compute_scores` 的 pass@k 上界与缺失 difficulty；#188 处理结束日期包含全天。它们都不改 `question_id` 判重。`old_save_results_question_ids` 在全部 121 个 issue 与 66 个 PR 正文中均无命中。
- issue #50 的报错栈里出现过 `remaining_benchmark`，但该 issue 的报错是 `LMStyle.GenericBase not implemented`（testoutputprediction 提示词分支），与过滤逻辑无关。

### 影响边界与未做项

- 影响范围：仅 `--continue_existing`（以及经同一段过滤代码进入的 `--continue_existing_with_eval`）在测试输出预测（以及静态推断的代码执行）场景下、旧结果按题部分完成时触发。它会跳过未完成的同题用例，并使后续评测的样本/生成数量不对齐；不会改变一次完整、无旧结果的评测，也不改变 pass@k 的计算公式。
- 未确认：真实 442 条中究竟有多少道题有多个 `test_id`、官方是否曾用续跑产出过已发布分数；这些需要真实数据和运行记录，本次未做。
- 操作者已于 2026-12-31 审阅完整稿、附件与互动记录后明确同意公开并提交 Draft PR；调查阶段未提交上游 issue，未修改任何上游内容。

### AI 参与

由 AI 助手（DeepSeek，经 DeepSeek Harness）完成代码审阅、合成用例实测、查重与草稿撰写；与 LiveCodeBench 作者、维护者及 paper-broadside 维护者无利益关系。没有独立第三方人工科学复核。操作者已于 2026-12-31 审阅完整稿、附件与互动记录后明确同意公开并提交 Draft PR。

### 附件与本地互动实测

复现命令（在投稿目录执行）：`python evidence/verify_resume_testoutput.py --repo /path/to/LiveCodeBench`。脚本需要 Python 3.9+、NumPy、可选的 `torch`（缺失时仅用于空壳导入）和 Git；运行时从固定提交读取源码，不内嵌或再分发第三方源码、模型输出或数据。

| 文件 | 用途 | 来源、许可与公开范围 |
| --- | --- | --- |
| [evidence/verify_resume_testoutput.py](evidence/verify_resume_testoutput.py) | 加载真实 runner 与测试输出评测函数；用 4 条合成用例对照唯一问题号与同题多用例，复现续跑漏生成及后续 `IndexError` | 本次原创；MITNC-1.0；运行时不内嵌第三方源码或数据；可公开 |
| [evidence/verify_output.txt](evidence/verify_output.txt) | 完整实际输出：版本、源码哈希、对照、反例、真实评测报错 | 本次运行生成；CC BY 4.0；仅含公开路径与合成数据；可公开 |
| [evidence/interactive-card-record.md](evidence/interactive-card-record.md) | 在本地 Astro 投稿页实际填表、切换三步、反向回切及读取剪贴板的记录 | 本地实测记录；CC BY 4.0；无个人信息；可公开 |
| [evidence/share-card.txt](evidence/share-card.txt) | 点击“复制证据卡”后从系统剪贴板读回的独立分享文案 | 本地实测输出；CC BY 4.0；可脱离正文阅读；可公开 |
| [evidence/ui-step-1.png](evidence/ui-step-1.png)、[evidence/ui-step-2.png](evidence/ui-step-2.png)、[evidence/ui-step-3.png](evidence/ui-step-3.png)、[evidence/ui-full-page.png](evidence/ui-full-page.png) | 三步揭晓状态及整页的本地预览截图 | 本地预览生成；CC BY 4.0；无个人信息或密钥；可公开 |

已在本地无头 Chromium 中实际切换并逐字核对原说法、动手步骤与揭晓结果，点击复制后读回独立文案；复制文案不含“调查记录”。记录与截图见上表。该操作只验证页面交互，不是独立科学复核。
