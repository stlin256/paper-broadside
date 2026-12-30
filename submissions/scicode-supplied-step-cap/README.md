# 支持或独立复现 · SciCode（arXiv:2407.13168v1）

## 一句话标题

SciCode 的 3 个已给子步骤：跳过测试仍计入分母，全部答对也算错？

## 一分钟读懂

SciCode 是科学编程基准，每题分多个子问题。其中 3 题各把 1 个子问题的代码和答案写在题面里，模型无需生成。论文说全部子问题正确且集成解正确即可解决主问题；官方推荐的 inspect_ai 评分器却跳过这 3 个已给步骤，又仍把它们算进总步数。复跑问题 13：14 个生成步骤全通过，仍返回 (0,14,15)，主问题判失败；这 3 题因此恒拿不到主问题分。

## 原说法

论文 §2.4 说，所有子问题解都正确且集成解正确，即解决主问题；§2.1 把 test 分为 65 道主问题、288 个子问题。官方 README 推荐用 eval/inspect_ai/scicode.py 评分。作者在上游 issue #12 说明，被跳过的 3 个子问题是题面直接给出的。

## 动手核对

看固定提交的 eval/inspect_ai/scicode.py 第 253–261、293 行。问题 13 共有 15 个 sub_steps，其中索引 5（第 6 步）不生成、不测试；假设其余 14 个生成步骤全部通过。先按代码手算：total_correct 和 total_steps 各是多少？problem_correct 会返回 0 还是 1？

## 核对结果

调用同提交真实的 ScicodeEvaluator.test_code()，把生成代码的子进程设为成功：问题 13 返回 (0,14,15)，62 返回 (0,5,6)，76 返回 (0,3,4)；无跳过步骤的 3 步对照返回 (1,3,3)。三题的已给步骤本身正确，14、5、3 个生成步骤也全通过，主问题仍全部返回 0。

## 证据边界

本次只复算计数分支，未调用模型或运行真实 hdf5 测试，不知道历史运行与榜单会变多少。作者可能有意不把已给步骤算作模型成果，但代码仍把它们留在总步数分母。上游 PR #68 已报告同一问题，本稿是独立复现，不是首次发现；截至 2026-12-30 该修复尚未合入。

## 来源定位

https://github.com/scicode-bench/SciCode/blob/e3158ea011d4235245a547460d3688d7ccbf9900/eval/inspect_ai/scicode.py#L253-L294 固定提交 e3158ea（2025-10-07；2026-12-30 核对 main 仍为该提交）第 253–261 行在 total_steps = len(sub_steps) 后跳过 3 步，第 293 行用 total_correct == total_steps 判主问题正确；第 358–366 行将 Total Correct / Total Steps 汇总为子问题指标。

## 调查记录

### 固定版本与公开讨论

- **论文**：Minyang Tian 等，*SciCode: A Research Coding Benchmark Curated by Scientists*，[arXiv:2407.13168v1](https://arxiv.org/abs/2407.13168)（2024-07-18）。[§2.1](https://arxiv.org/html/2407.13168v1) 写明 test 为 65 道主问题、288 个子问题；[§2.4](https://arxiv.org/html/2407.13168v1) 将主问题成功定义为“所有子问题解正确，且主问题的集成解正确”。论文正文中的主问题层结果和子问题层结果分别报告（Table 2 的 pass@1）。
- **代码版本**：`scicode-bench/SciCode` 固定提交 [`e3158ea011d4235245a547460d3688d7ccbf9900`](https://github.com/scicode-bench/SciCode/tree/e3158ea011d4235245a547460d3688d7ccbf9900)（2025-10-07）。2026-12-30 通过 GitHub API 查询，`main` 仍指向该提交。所用 `eval/inspect_ai/scicode.py` 的 Git blob 为 `8537b6a11839158845af9b01cb5bd8d6cdcad667`（15,612 字节），SHA-256 为 `d007ac9250ec596849ea1a71e3be78c254ff3c80163b09d1320250af5ca8194a`。上游仓库为 Apache-2.0；本稿只读取并链接固定提交，不再分发其源码或数据。
- **推荐入口**：同一提交的 `README.md` 写明 inspect_ai 是推荐评测方式；`eval/inspect_ai/README.md` 说明 `split=test` 有 65 个样本，并把“解决主问题”定义为通过该主问题的全部子步骤。
- **公开讨论与定位**：上游 [PR #68](https://github.com/scicode-bench/SciCode/pull/68)（2026-11-14，ZenAlexa，标题 “exclude supplied substeps from inspect scoring”）已指出相同计数问题，称当前公开 test split 的 291 条 `sub_steps` 含 3 个已给步骤、实际待评 288 条；截至 2026-12-30 该 PR 为 open、可合并、尚无评论。上游 [Issue #12](https://github.com/scicode-bench/SciCode/issues/12#issuecomment-2353319945) 的作者回复（2024-09-16）解释，这 3 个子问题的代码与答案直接作为题面的一部分给出，以控制开放性和评测不确定性。**本稿是独立复现，不是首次发现。** 类别抽取、跳过步骤参考代码被截断等相邻问题分别见 Issue #49、#59 和 PR #61，本稿不把它们算入本结论。
- **查重**：2026-12-30 在 stlin256/paper-broadside 的 PR 与代码搜索中检索 `SciCode`、`2407.13168`，无匹配；本地已有投稿与 PR 标题中也无 SciCode。

### 代码路径与最小反例

`ScicodeEvaluator.test_code()`（固定提交第 253–294 行）在遍历前先设：

```python
total_steps = len(sub_steps)
total_correct = 0
```

随后遍历全部 `sub_steps`，却对三个指定位置直接 `continue`：

```python
if (
    (problem_id == "13" and idx == 5) or
    (problem_id == "62" and idx == 0) or
    (problem_id == "76" and idx == 2)
):
    continue
```

因此这三个位置既不运行测试，也无法让 `total_correct` 加一；但 `total_steps` 已包含它们。最后第 293 行要求 `total_correct == total_steps` 才给 `problem_correct = 1`。同一提交 `scicode_solver()` 的第 320–327 行也不要求模型生成这三步，`prepare_final_prompt_with_steps()` 则从 `eval/data/{prob}.{step}.txt` 读取已给代码。也就是说，模型即便把其余步骤全部写对，也永远无法让这三个题目的等式成立。

下表的第一列是 `problem_id`；`sub_steps` 长度直接取自公开 test 集三条记录（13、62、76）。输入假设是「其余生成步骤全部通过」，不是某个模型的真实作答。

| problem_id | sub_steps | 已给且跳过的索引（从 1 起） | 生成并测试的步数 | 真实 `test_code()` 返回 `(problem_correct, total_correct, total_steps)` | 主问题判定 |
| --- | ---: | ---: | ---: | --- | --- |
| 13 | 15 | 6 | 14 | `(0, 14, 15)` | 失败 |
| 62 | 6 | 1 | 5 | `(0, 5, 6)` | 失败 |
| 76 | 4 | 3 | 3 | `(0, 3, 4)` | 失败 |
| 无跳过步骤的对照 | 3 | — | 3 | `(1, 3, 3)` | 成功 |

### 数值复算

附件脚本 [evidence/verify_scicode_given_steps.py](evidence/verify_scicode_given_steps.py) 从固定提交的源码文件读取全文并校验 SHA-256，仅为 `inspect_ai`、`scicode` 等导入项提供桩，然后执行真实的 `eval/inspect_ai/scicode.py`，继承并调用其 `ScicodeEvaluator.test_code()`，不改写计数或跳过逻辑。它为每个待生成步骤写入占位文件，并把测试用 `subprocess.run` 桩成返回成功，因此运行的是无模型、无数值测试的目标场景：「所有生成步骤均通过」。脚本只依赖 Python 标准库。本次运行环境为 Python 3.11.9，输出见 [evidence/verify_output.txt](evidence/verify_output.txt)；复跑命令：

```bash
python evidence/verify_scicode_given_steps.py \
  --scorer-file /path/to/SciCode/eval/inspect_ai/scicode.py
```

为把三个最小反例放到官方 test 集上观察上界：论文 §2.1 报告 65 道主问题、288 个子问题，而上游 PR #68 说明当前公开 test split 为 291 条 `sub_steps`，其中 3 条是题面已给的步骤、实际评测 288 条。**若采用 PR #68 所述 291 条公开记录**，即使每个生成步骤都通过：

- 三个题目各少记 1 个正确步骤，`Total Correct` 最大是 `291 - 3 = 288`；`sub_problem_correctness()`（第 358–366 行）把各题 `Total Correct` 之和除以 `Total Steps` 之和，故汇总上界为 `288/291 = 98.9691%`。
- 三个题目 `problem_correct` 恒为 0，故 `Problem Correctness` 的均值上界为 `62/65 = 95.3846%`。

这两项是我的算术上界，不是任何模型的实际成绩；论文 Table 2 的模型分数远低于该上界。291 这个当前记录数来自公开 PR #68 的说明，本稿没有下载 Hugging Face test split 重新清点；13、62、76 的长度和真实评分器返回值则由本次脚本直接核对。

### 反向检查与什么会推翻判断

- **重读原来源**：直接核对论文 HTML 的 §2.1、§2.4，官方 README，`eval/inspect_ai/README.md`，以及固定提交的评分器、求解器、参考代码加载位置；没有只凭某条摘要或转述。也读了上游保留的 [Issue #12 回复](https://github.com/scicode-bench/SciCode/issues/12#issuecomment-2353319945)，作者说明这 3 个子问题的代码与答案是题面的一部分。
- **更正与反例检索**：截至 2026-12-30，在 SciCode 的 issue 与 PR 中检索跳过步骤、`total_steps`、`total_correct`、计数和 inspect 评分；没有发现推翻“给定步骤应视为正确/无需生成”的说明。反而找到上游 PR #68 独立报告同一计数问题并给出 2 行修复；它是解释冲突的最强公开反证，而不是支持现状的材料。
- **会推翻本稿的结果**：若原文或作者说明明确要求把题面已给出的 3 步视为未完成，或实际评测入口在传入 `test_code()` 前已把 `total_steps` 改成排除这 3 步后的值，或这 3 题不属于被报告的 test 集，那么本稿结论不能成立。第一项与 §2.4 及 Issue #12 回复相反；第二项与固定提交源码第 253–261 行相反；第三项与 §2.1 的 test 划分及公开数据记录不符。若上游合入 #68，本稿只描述修复前的固定提交，不能再用于修复后的版本。
- **支持与反对分开**：支持当前结论的是论文定义、作者对给定步骤的说明和真实 `test_code()` 的返回值；反对“模型应该生成这些步骤”的是求解器第 320–327 行的跳过逻辑。对模型历史行为、真实数值测试和榜单变化，本稿没有提出结论。

### 替代解释、影响与未做项

- **可能的意图解释**：这三个步骤是题面给定的正确代码，不是待生成子问题。若作者想在分母里完全排除它们，那么 `problem_correct` 的判定也必须同步使用排除后的步数；当前实现只在 `total_correct` 侧跳过，在 `total_steps` 侧保留，不能由「给定步骤不计分」这一意图单独解释。该解释恰好支持应修正计数，而不是支持「全写对也算失败」。
- **能说明什么**：在这三个题上，当前推荐评分器对「其余生成步骤全部正确」的作答返回主问题失败，且返回的步骤计数缺少已给步骤。任何以该方法计算 `Problem Correctness` 或 `sub_problem_correctness` 的评测都会继承这个上界，前提是实际运行的是该提交及未合入 #68 的版本。
- **不能说明什么**：本稿没有调用任何模型、没有运行真实 SciCode 数值测试或 hdf5 目标，不知道历史日志中有多少次生成步骤本已全过却受此影响，也不能据此断言现有模型排名、榜单数值或论文 Table 2 的具体误差。论文报告的当前分数远低于满分，因此这条缺陷是否改变某个榜单名次是未核实的。
- **未做项**：未运行 65 道题的端到端模型或数值评测；未审计 #68 未修复前可能同时存在的数据、代码抽取或测试目标缺陷；未联系作者或维护者，也未向上游提交代码。2026-12-30 只检查了 `main` 指向、PR #68 的 open 状态与其文字说明；若上游后续合入修复，本结论的适用版本应随之更新。

### 附件清单

| 文件 | 用途 | 来源与许可 | 可公开范围 |
| --- | --- | --- | --- |
| [evidence/verify_scicode_given_steps.py](evidence/verify_scicode_given_steps.py) | 校验固定提交源码 SHA-256；加载真实 `ScicodeEvaluator.test_code()`；对 13、62、76 和对照复算「全部生成步骤通过」时的返回值 | 本次独立编写的原创脚本（Python 标准库），按仓库规则以 MITNC-1.0 提供；不再分发 SciCode 源码 | 完全公开，不含隐私、密钥或未公开试题 |
| [evidence/verify_output.txt](evidence/verify_output.txt) | 本次运行的完整文本输出（版本哈希、四个场景返回值、上界算术） | 本次运行生成，按 CC BY 4.0 提供 | 完全公开，仅含公开代码行与算术 |

### AI 参与与利益关系

本调查的选题、论文与源码阅读、脚本编写、复算和草稿撰写由 AI 助手（DeepSeek）完成；与 SciCode 作者、维护者或相关论文作者无利益关系；没有独立第三方人工科学复核。上游代码为 Apache-2.0，论文为 CC BY 4.0；本稿只链接并按固定提交读取公开源码，不再分发。公开前由操作者核对正文、附件和互动预览；本稿是独立复核，不声称首次发现。
