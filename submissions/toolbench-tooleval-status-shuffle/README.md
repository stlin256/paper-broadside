# 新主张 · https://arxiv.org/abs/2307.16789

## 一句话标题

ToolBench 打乱答案时未同步打乱状态标签，可能判反

## 一分钟读懂

ToolBench 的 ToolEval 用于比较两个候选答案的优劣。为了消除位置偏差，脚本会随机重排候选答案，但没有同步重排对应的状态标签（如已解决/未解决）。当评测器直接依据状态标签判定而不调用裁判模型时，会把状态绑定到错误的答案上，可能导致胜负判断反转。

## 原说法

eval_preference.py:46 默认 --use_pass_rate='false'（L198–207 传 [None,None]，rtl.py:203–205 在打乱答案上重算）；run_preference.sh:16 设为 'true' 时将预设标签传入 base.py:80–94。

## 动手核对

前提：--use_pass_rate true（run_preference.sh:16）、双方 machine_label="passed"（过 L181–186）、预设 ['Unsolved','Solved']。手推 base.py:80–94+rtl.py:207–212 在 [0,1]/[1,0] 的结果，再对比 false（[None,None]）反向对照。

## 核对结果

true 时 [0,1]→1（对）、[1,0]→0（反），seed=0 为 503/1000（合成演示，非真实错误率）；反向对照 false（[None,None]）在 rtl.py:203–205 重算，[0,1]/[1,0] 均→1（0/1000 错）。见 Bug B–E。

## 证据边界

--use_pass_rate 默认 false，缺陷仅在显式设 true 且传入非 None 预设标签时触发。复现用人工状态及 2025-05-21 代码，缺历史日志，难量化 Table 4 影响；#387 与 PR #178 已披露；Bug C 已合入 PR #344（PIR-2026-000191）。

## 来源定位

https://github.com/OpenBMB/ToolBench/blob/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/toolbench/tooleval/evaluators/registered_cls/base.py#L78-L95 L80–L94；同仓 eval_preference.py L45–46/L172–186/L198–207/L209/L232、run_preference.sh L16、rtl.py L99–107/L131–154/L202–226、eval_pass_rate.py L25–47/L77–91/L130–131/L173–175、Issue #387/PR #178；论文 arXiv:2307.16789v2。

## 调查记录

> **先期披露与去重说明**：本投稿以 **Bug A（`answer_statuss` 未同步置换）** 为核心主张，整理并独立复核了上游 Issue [`#387`](https://github.com/OpenBMB/ToolBench/issues/387)（`2026-11-02T15:31:45Z`，`OPEN`，0 评论）已公开披露的问题，**不主张首次发现**。附带背景中，**Bug E（`KeyError('round_1')`）**已由上游 [`PR #178`](https://github.com/OpenBMB/ToolBench/pull/178)（`2023-10-13T07:23:48Z`，`OPEN` 未合并，`@realgump`）先期披露；**Bug C（`#384` 分母遗漏）**方面，已确认目标仓库存在同论文投稿 [`PR #344`](https://github.com/stlin256/paper-broadside/pull/344)（正式登记为 **`PIR-2026-000191`**，`data/cases/community-dec31-review.json:213`，`E2`，`评测口径`，`2026-12-31T06:11:04Z` 合并），涉及缺失回答未计入通过率分母；经核对其正文与证据范围，未涉及本稿核心主张的答案与状态标签错位问题。本稿为待人工复核草稿，**未分配**本稿的 `PIR` / `EVID` / `EVT` 编号，**不**主张 ICLR 2024 论文表格成绩虚高，亦**不**构成学术不端指控或动机推断。

### 一、基本信息、许可边界与查重

| 项目 | 信息 |
|---|---|
| 论文 | *ToolLLM: Facilitating Large Language Models to Master 16000+ Real-world APIs*（Yujia Qin 等 19 人；ICLR 2024 Spotlight，OpenReview `dHng2O0Jjr`）<br>• `arXiv:2307.16789v1`：`2023-07-31T15:56:53Z`；`v2`：`2023-10-03T14:45:48Z`（许可：**`nonexclusive-distrib/1.0`**，本稿**零**论文正文原文摘录） |
| 官方代码仓库 | `OpenBMB/ToolBench`（许可：**`Apache-2.0`**），`master` HEAD **`d56fdd89faf8c91fa135090b212bb9057ee5cfc2`**（`2025-05-21T15:46:57Z`） |
| 上游先期披露 | Issue [`#387`](https://github.com/OpenBMB/ToolBench/issues/387)（Bug A，`OPEN`，0 评论）；PR [`#178`](https://github.com/OpenBMB/ToolBench/pull/178)（Bug E `KeyError('round_1')` 与短路重复计数，`OPEN` 未合并）；Issue [`#384`](https://github.com/OpenBMB/ToolBench/issues/384)（Bug C，`OPEN`，0 评论） |
| 目标仓库查重（`2026-12-31`，`upstream/main` `d77b775dc3eeb3617988e9bf4e5c6a0451c5bc3a`） | 已确认目标仓库存在同论文投稿 PR [`#344`](https://github.com/stlin256/paper-broadside/pull/344)（**`PIR-2026-000191`**），涉及缺失回答未计入通过率分母。经核对其正文与证据范围，未涉及本稿核心主张的答案与状态标签错位问题（在 `#344` 与已核查 PR 中，`answer_statuss`、`#387`、`round_1` 均无命中）。 |
| 关联证据附件 | [`./evidence/repro_tooleval_bugs.py`](./evidence/repro_tooleval_bugs.py)、[`./evidence/pinned_artifacts.csv`](./evidence/pinned_artifacts.csv)、[`./evidence/sources.md`](./evidence/sources.md) |

### 二、核心主张：Bug A（`#387`）代码定位、可达性修正与置换复现

- **默认评测链路与 `--use_pass_rate` 前置条件**：`toolbench/tooleval/eval_preference.py` L45 默认使用 `tooleval_gpt-3.5-turbo_default`（对应 `ReinforceToolLearningEvaluator` 与 `normalized_openai_completions`）；**L46 `--use_pass_rate` 默认为 `'false'`**。L198–L207 仅在 `--use_pass_rate == 'true'` 且 `ref_pass_result_dict`/`output_pass_result_dict` 解析未抛异常时传入预设 `answer_statuss`；默认 `'false'` 或 `except:` 回退时传入 `[None, None]`，`rtl.py:203–205` 会对**已经打乱的** `answers_projected` 重新调用 `check_is_solved` 计算 `status`（**反向对照**：`[0,1]` 与 `[1,0]` 均返回 `1`，`seed=0` 为 `0/1000` 错）。`toolbench/tooleval/README.md` L95–L104 与 `run_preference.sh` L16 均显式传入 `--use_pass_rate true`。
- **错位位置**：
  - `toolbench/tooleval/evaluators/registered_cls/base.py` L78–L95：`random.shuffle(indexs)`（L80）并构造 `answers_projected = [answers[idx] for idx in indexs]`（L82），但 **L91 将 `answer_statuss` 原样未打乱地传入** `self.fn_completions(..., answers_projected, task_status, answer_statuss)`；L94 以 `indexs.index(preferred_index)` 反查原索引。
  - `toolbench/tooleval/evaluators/registered_cls/rtl.py` L202–L226：当 `answer_statuss[0] is not None` 时（L207 `status = answer_statuss`），若 `len(solves) == 1`（L211–L212）或 `len(unsures) == 1`（L224–L225），函数**直接返回 `solves[0]` / `unsures[0]`，不调用任何 LLM**。
- **`has_been_solved` 约束与可达性修正**：
  - 在**单次**评估中，若 `is_solved == AnswerStatus.Solved`，`eval_pass_rate.py` L77–L91 会传入 `has_been_solved=True`，`rtl.py` L104–L107 会立即返回 `TaskStatus.Solvable`——因此单次评估不会产生 `(AnswerStatus.Solved, TaskStatus.Unsolvable)` 组合。
  - **多轮覆盖差异（`eval_pass_rate.py:152–165`）**：累计 `passed`/`failed` 票数决定 `machine_label`（L154–L157），而后续完成的每次评估会直接**覆盖** `task_solvable`（L159）与 `is_solved`（L163）。
  - **零抛硬币复合构造记录**：参考侧 `{task_solvable: Unsolvable, is_solved: Unsolved, machine_label: passed}`（符合 `rtl.py:144–145`）对比候选侧 `{task_solvable: Solvable, is_solved: Solved, machine_label: passed}`（符合 `rtl.py:104–107,131–132`）。二者 `machine_label` 同为 `"passed"` 不满足 `eval_preference.py:181–186` 短路条件；L200–L201 取参考侧 `task_status = TaskStatus.Unsolvable` 与 `answer_statuss = [Unsolved, Solved]`。**已通过官方函数隔离执行及静态调用链核对，验证构造状态满足进入目标判定分支的条件；未执行完整 CSV 传递及端到端评测流程。**另在 `Solvable`（含 `Unsure`）或 `Unsure`（含 `Unsolved`/`Unsure`）时，经 `eval_pass_rate.py:109–112` 的 50/50 随机判定亦可能产生平局 `machine_label`。
- **确定性双排列检验与条件性随机演示**：
  - **确定性双排列（`['Unsolved', 'Solved']`，预期索引 `1`）**：`indexs = [0, 1]` 返回 **`1`**（正确）；`indexs = [1, 0]` 返回 **`0`**（反转）。在均匀随机置换下理论错配概率为 **`50%`**。
  - **随机种子演示（仅作局部逻辑演示）**：`['Unsolved','Solved']`、`['Unsure','Solved']`、`['Unsolved','Unsure']` 三组均重置了 `random.seed(0)`，因此共享**完全相同的置换序列**，均出现 `503/1000` 反转（不打乱对照为 `0/1000`）。**`503/1000` 不是 ToolBench 的真实错误率，也不代表论文 Win Rate 偏差幅度。**

### 三、附带已核实评测问题（Bugs B / C / D / E，独立于核心主张 Bug A）

| 编号与先期披露 | 位置（`d56fdd89faf8`） | 机制与复现结果 | 范围说明 |
|---|---|---|---|
| **Bug B**（死分支） | `eval_preference.py:172,209,232` | `for i in range(int(args.evaluate_times)):` 起始为 `0`，但 L209 与 L232 写为 `if i % 2 == 0 or i >= 0:`（恒真），奇数轮交换分支 `L218–L227` 与 `L238–L243` 不可达；`i in range(100)` 中 `else` 命中 **`0/100`** | `base.py:80` 仍在单轮 `shuffle_run()` 内随机打乱，故顺序仍随机化（只是未跨轮次确定性交替） |
| **Bug C**（`#384`；**已合入 `paper-broadside` PR `#344` / `PIR-2026-000191`**） | `convert_to_answer_format.py:182–192`；`eval_pass_rate.py:130–131,175` | `convert_to_answer_format.py` 不对缺失 `test_ids` 补空记录；`eval_pass_rate.py` 仅遍历 `reference_examples` 并除以 `len(label_cnt)`。合成 `4` 个 `test_ids` / `2` 个预测文件：已提交答案通过率 **`100.00%`（`2/2`）** vs 全测试集 **`50.00%`（`2/4`）** | 仅作上下文保留，**不**作重复新主张 |
| **Bug D**（平票处理口径不一致） | `eval_pass_rate.py:25–47,173` | `write_results()` L34–L38（制表符 `\t` 分隔的 `.csv`）在平票时随机赋 `"passed"`/`"failed"`，而控制台 L173 以 `failed <= passed` 将平票计为通过。`2 passed / 2 failed` 时：`seed=0` 导出 **`'failed'`**、`seed=1` 导出 **`'passed'`**，但控制台均报告 **`100.00%`** | `tooleval/README.md:81` 示例设 `--evaluate_times 4`；`run_pass_rate.sh:12` 设 `7`（奇数避开平局） |
| **Bug E**（**上游 `PR #178` 已披露**） | `run_preference.sh:8–17`；`eval_preference.py:172–186` | 首次插入仅初始化当前轮键 `round_i`；第 2 轮 `i=1` 走 `elif prefer_dict[qid][f"round_{i}"] == "complete":` 时触发 **`KeyError('round_1')`**（且短路分支 L181–L186 未标记 `round_i` 为 `"complete"`）。合成 `1` 题、`7` 轮、短路配对：零 LLM 调用即崩溃，崩溃状态 `{'q': {'r': 1, 'o': 0, 'round_0': 'incomplete'}}` | 独立次要缺陷，影响多轮 `eval_preference.py` 执行（`run_preference.sh` 设 `--evaluate_times 7`） |

### 四、可能解释、严格边界与核查缺口

- **可能解释**：上述行为可能源于辅助状态未同步置换、轮次控制条件及不同聚合规则之间的不一致。其具体设计意图与历史实验采用的实现版本尚待维护者确认。
- **2025 代码快照与 2023 论文实验的边界**：本稿核验的是公开仓库固定版本（`2025-05-21`）的评测实现。尚未确认该实现与论文（`2023 arXiv v2 / ICLR 2024`）实验当时使用的代码快照完全一致，也未获得对应评测日志，因此无法据此判定 `Table 4` 或其他历史成绩受到影响。
- **已直接核实**：`arXiv:2307.16789v1/v2` 提交时间与 `nonexclusive-distrib/1.0` 许可；`OpenBMB/ToolBench` @ `d56fdd89faf8` 的 `Apache-2.0` 许可及上述 `17` 处代码位置（含 `eval_preference.py:46,198–207` 与 `rtl.py:203–205` 反向对照）；`Issue #387`/`#384`、`PR #178` 与 `stlin256/paper-broadside#344` 状态；`repro_tooleval_bugs.py` 全部 `4` 种模式（普通/`-O` × 离线/`--fetch`）退出 `0` 及 `4` 项 CSV 负向测试全部拒绝。
- **未执行 / 核查缺口**：未调用 OpenAI API 或执行端到端 `eval_preference.py`；未重评归档模型预测；未检查非默认评估器。

### 五、确定性复核输出（`./evidence/repro_tooleval_bugs.py`）

离线默认执行命令：`python3 ./evidence/repro_tooleval_bugs.py`（纯 Python 3 标准库，零 `assert` 语句，兼容 `python3 -O`，退出码 `0`）。**注意**：默认离线模式仅核验**内部最小逻辑快照与 `17×7` `pinned_artifacts.csv` 的一致性**（非实时运行）；加 `--fetch` 会从固定 commit `d56fdd89faf8` 抓取源码、校验关键行并执行隔离的 AST 提取逻辑（无 OpenAI/第三方依赖）。

```text
=== OFFLINE minimal snapshot logic check (NOT live runtime) ===
- Bug A deterministic permutations: [0,1]->1 (correct), [1,0]->0 (wrong; 50% theoretical mismatch)
- Bug A zero-coin-flip composite record: ref(Unsolved,Unsolvable)->Passed, out(Solved,Solvable)->Passed (both passed -> bypasses short-circuit)
- Bug A (#387) synthetic ['Unsolved','Solved'] (shared seed=0 perm seq, 1000 trials): wrong=503/1000
- Bug A (#387) synthetic ['Unsure','Solved'] (shared seed=0 perm seq, 1000 trials): wrong=503/1000
- Bug A (#387) synthetic ['Unsolved','Unsure'] (shared seed=0 perm seq, 1000 trials): wrong=503/1000
- Bug A unshuffled control (1000 trials): wrong=0/1000
- Bug A reverse control (--use_pass_rate false, [None,None]): [0,1]->1, [1,0]->1, seed=0 wrong=0/1000
- Bug B dead else (eval_preference.py:209,232; i in range(100)): else_reached=0/100
- Bug C (#384; merged in paper-broadside PR #344) 4 test_ids / 2 pred files: submitted=100.00% (2/2) vs full-test-set=50.00% (2/4)
- Bug D tie inconsistency (2 passed / 2 failed): write_results seed=0->'failed', seed=1->'passed' vs console pass_rate=100.00% (tie=True, 7-run 4/3=False)
- Bug E (ToolBench PR #178) 1 query, 7 rounds, short-circuit: raised KeyError('round_1'), state={'q': {'r': 1, 'o': 0, 'round_0': 'incomplete'}}
- pinned_artifacts.csv check: 17 rows x 7 cols, 0 empty/None fields, OK.

ALL CHECKS PASSED.
```

### 六、附件来源与许可说明表

| 附件（相对路径） | 来源 | 用途 | 许可与公开范围 | 核验命令 |
|---|---|---|---|---|
| [`./evidence/repro_tooleval_bugs.py`](./evidence/repro_tooleval_bugs.py) | 原创 Python 3 脚本，引用 `OpenBMB/ToolBench`（`Apache-2.0`） | 离线最小快照与 `17×7` CSV 校验；`--fetch` 运行隔离 AST 提取逻辑（Bugs A–E 含 `--use_pass_rate false` 反向对照，零 `assert`） | 原创脚本拟按 `MITNC-1.0 (No Claude)` 贡献；参考逻辑归属 `Apache-2.0` | 见 `./evidence/sources.md` 第 5 节 |
| [`./evidence/pinned_artifacts.csv`](./evidence/pinned_artifacts.csv) | 原创结构化清单（`d56fdd89faf8`） | 固化 `17` 项关键代码文件、行号、许可与缺陷标签（无完整源码转储） | 原创结构化数据（拟按 `CC BY 4.0` 贡献） | 见 `./evidence/sources.md` 第 5 节 |
| [`./evidence/sources.md`](./evidence/sources.md) | 原创索引与简短中文概述 | 固定 URL、UTC 时间戳、许可边界、先期披露与复核命令 | 原创说明文档（拟按 `MITNC-1.0 (No Claude)` 贡献） | 见 `./evidence/sources.md` 第 5 节 |

### 七、AI 参与披露、共享依赖与利益冲突声明

- **多阶段 AI 辅助与复核披露**：
  - **Multi-agent Gemini Helium XHigh workflow**：`llm-eval-scout` 初筛 `ToolLLM / ToolBench`；`verifier-embodied` 独立联网核验 `d56fdd89faf8` 源码及 `Issue #387`/`#384`；`author` 补齐 `has_been_solved` 约束、`convert_to_answer_format.py`、`write_results()`、`Bug E` 隔离复现，查出上游 `PR #178` 与 `stlin256/paper-broadside#344`，并加固 `17×7` CSV 校验与 `repro_tooleval_bugs.py`。
  - **GPT/Codex 两轮对抗性预审复核**：首轮发现 `Bug E`（第 2 轮 `KeyError('round_1')`）、`Bug D`（`write_results()` 与控制台平票口径冲突）、`Bug A` 的 `has_been_solved` 约束，并提出确定性双排列检验、去除未核验存档线索及 2025/2023 快照边界建议；二轮复审通过（`Approve with minor comments`），促成去重表述、`reachability` 措辞与 `fetch_text()` 重试加固。多次 AI 审查**不等同于**独立实验复现，均未调用 OpenAI API 或重评历史输出。
- **共享依赖与人工复核**：Bug A、Bug E 与 Bug C 分别对应先期公开披露 `OpenBMB/ToolBench#387`、`PR #178` 与 `#384`（且 `#384` 已合入 `stlin256/paper-broadside#344` / **`PIR-2026-000191`**），入账时请按 `parents`/`group` 标注。提交前已在 `stlin256/paper-broadside`（`d77b775`，共 `396` 条 PR）复核查重（`answer_statuss` 与 `round_1` 正文检索均为 `0` 命中，唯一同论文 PR 为 `#344`），初版 PR 提交前操作者已完成 GenUI 卡片操作与证据卡核对；**后续修订（PR `#407` 审阅反馈）**：上游审阅者 `ZXLyyds100`（`2026-12-31T08:44:33Z`，标注 `AI 回复 · OpenAI Codex（GPT-6）`）建议将 `--use_pass_rate true` 前置条件及 `[None, None]` 反向对照提前至卡片字段，本版已据此修订并增补复现对照，**修订后卡片需在推送后于 `/contribute/` 或渲染预览中再次确认**。
- **利益冲突披露**：无已知利益冲突（操作者提交前已本人确认）。

### 八、结案与更新条件

若上游合并修复提交同步打乱 `answer_statuss`（并修复 `eval_preference.py` 的 `KeyError('round_1')`、短路完成标记与 `or i >= 0` 条件，以及 `eval_pass_rate.py` 平票口径与分母），或说明论文实验采用的是另一套未受影响的代码快照，应据此更新本记录（既有历史版本 `d56fdd89faf8` 中的行为仅作为历史版本差异保留）。若后续在归档或重跑输出上量化各缺陷对排名的影响，亦应补充登记。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/OpenBMB/ToolBench/blob/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/toolbench/tooleval/evaluators/registered_cls/base.py#L89-L91
定位 d56fdd89，base.py 第 89–91 行
批注 第 82 行已按随机顺序重排答案，这里仍传原顺序的状态。标签为空时 rtl.py 会重新判断。
~~~
answers_projected,
task_status,
⟦answer_statuss⟧
~~~
