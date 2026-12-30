# 新主张 · https://doi.org/10.52202/079017-3188

## 一句话标题

同义动作重复记命中、解析报错跳过漏报，VirtualHome 目标解释分数如何被抬高？

## 一分钟读懂

Embodied Agent Interface 测试大模型把家务指令翻译成形式化目标的能力，用召回率衡量真值目标被找出的比例。核对公开代码与存档可见两处偏差：一是遇到“冲洗或洗”这类二选一动作真值时，同时答出两词会被记两次命中并产生负数漏报，跨题抵消别处失误，使 17 个模型动作召回率偏高；二是输出无法解析为 JSON 时直接跳过整题而不记漏报，让 71.9% 题目解析失败的 Cohere Command R 仅凭 96 题升至状态目标第一和总榜第二。

## 原说法

论文 §3.1 与附录 D.1 按预测与真值目标集合计算精确率、召回率和 F1。表 4 与表 9 报告 VirtualHome 动作召回率最高为 Claude-3.5 Sonnet 的 98.8%，状态目标三项最高均为 Cohere Command R（F1 58.9%，附录 E.1.1 称其领先），表 3 总 F1 列其以 36.7% 居第二。

## 动手核对

试算两组简化对照：（甲）共 2 题各 1 个动作真值，第 1 题真值为二选一 RINSE|WASH，模型答出 WASH 和 RINSE，第 2 题漏答；（乙）共 4 题各 1 个状态真值，模型第 1 题答对，后 3 题 JSON 解析报错。按集合召回率（命中真值数除以总真值数），甲、乙应得多少？若甲第 1 题记 2 次命中与负 1 次漏报，乙直接跳过报错题，又会算出多少？

## 核对结果

手算中，甲、乙应得 50% 和 25%，按公开脚本规则却都得 100%。复算官方存档：修复去重失效后，Claude-3.5 Sonnet 动作召回率由 98.8% 变为 84.6%；补计 246 道未解析题漏掉的 597 个真值后，Cohere Command R 状态 F1 由 58.9% 变为 36.4%，总 F1 由 36.7% 变为 18.6%。

## 证据边界

同仓库 BEHAVIOR 模块将解析失败按空预测计漏报，162 格表值均可复现，问题限于 VirtualHome 目标解释脚本。即便宽松修复 JSON 瑕疵后评全集，Cohere Command R 总 F1 仍为 23.0%。本次基于官方存档静态复算，未重跑推理；修复后 o1-preview 仍以 42.7% 居首，论文总体定性结论不变。

## 来源定位

https://arxiv.org/pdf/2410.07166v3 NeurIPS 2024 Oral / arXiv v3（DOI 10.52202/079017-3188）第 5 页 §3.1、第 8 页表 3 与表 4、第 39 页附录 E.1.1、第 40 页表 9
https://github.com/embodied-agent-interface/embodied-agent-interface/blob/524f68064dcdc9694c94468535910a02d3ef6063/src/virtualhome_eval/evaluation/goal_interpretation/scripts/evaluate_results.py 提交 524f6806 第 102–118、243–274 行及同版 behavior_eval 同名脚本第 484–485 行

## 调查记录

### 1. 核查对象与原文位置

- **论文**：Manling Li, Shiyu Zhao, Qineng Wang, Kangrui Wang, Yu Zhou, Sanjana Srivastava, Cem Gokmen, Tony Lee, Li Erran Li, Ruohan Zhang, Weiyu Liu, Percy Liang, Li Fei-Fei, Jiayuan Mao, Jiajun Wu. *Embodied Agent Interface: Benchmarking LLMs for Embodied Decision Making*.
  - **NeurIPS 2024 正式会议版（Datasets and Benchmarks Track, Oral）**：*Advances in Neural Information Processing Systems 37 (NeurIPS 2024)*（DOI [`10.52202/079017-3188`](https://doi.org/10.52202/079017-3188)；[NeurIPS 论文页](https://proceedings.neurips.cc/paper_files/paper/2024/hash/b631da756d1573c24c9ba9c702fde5a9-Abstract-Datasets_and_Benchmarks_Track.html)；[会议版 PDF](https://proceedings.neurips.cc/paper_files/paper/2024/file/b631da756d1573c24c9ba9c702fde5a9-Paper-Datasets_and_Benchmarks_Track.pdf)，共 107 页）。
  - **arXiv 最终定稿版**：[`arXiv:2410.07166v3`](https://arxiv.org/abs/2410.07166v3)（2025-01-19，[PDF](https://arxiv.org/pdf/2410.07166v3)，共 107 页，页码与图表编号与 NeurIPS 2024 会议版完全一致）。
- **原文涉及的具体章节、表格与论断**：
  - **§3.1（p. 5）与 Appendix D.1（p. 31）**：定义模块 1 `Goal Interpretation` 的集合匹配 `Precision / Recall / F1` 指标（预测目标集合与真值目标集合之间的精确率、召回率与微平均 `F1`）。
  - **§5 Table 3（p. 8，源码 `tables/main_results.tex`）**：汇总 18 个模型在 VirtualHome（`V`）与 BEHAVIOR（`B`）四项能力模块上的总览得分与四模块综合分 `Average Perf. (Module SR)`（公式见 **Appendix D.5 p. 38**）。其中 VirtualHome `Goal Interpretation F1` 列报告 `o1-preview` **42.7%**（第 1）、**`Cohere Command R` 36.7%（第 2，高于 `GPT-4o` 36.5%、`Gemini 1.5 Pro` 36.2%、`GPT-4-turbo` 33.2% 与 `Claude-3.5 Sonnet` 33.0%）**。
  - **§5 Table 4（p. 8，源码 `tables/goal_results.tex`）与 Appendix E.1 Table 9（p. 40，源码 `tables/goal_full_results.tex`）**：报告全部 18 个模型的分项 `Precision / Recall / F1`（共 378 格：VirtualHome 216 格 + BEHAVIOR 162 格）。其中：
    - VirtualHome `Action Goal Recall` 列将 **`Claude-3.5 Sonnet` 98.8%** 加粗标为全场最高（另报告 `Claude-3 Haiku` **95.7%**、`Mixtral 8x22B MoE` **94.8%**、`Claude-3 Opus` **92.6%**、`Gemini 1.5 Flash` **90.1%**、`Llama 3 70B Instruct` **88.8%**、`GPT-4o` **85.8%**）；
    - VirtualHome `State Goal` 的 `Precision / Recall / F1` 三列全部将 **`Cohere Command R`（51.1% / 69.6% / 58.9%）** 加粗标为全场第一，且 **Appendix E.1.1 正文（p. 39）** 据此写出文字结论：*"while the Cohere Command R model leads in terms of VirtualHome state goals"*。
- **官方代码与公开模型输出存档（固定版本）**：
  - 官方仓库 [`embodied-agent-interface/embodied-agent-interface`](https://github.com/embodied-agent-interface/embodied-agent-interface/tree/524f68064dcdc9694c94468535910a02d3ef6063)（MIT 许可，固定提交 `524f68064dcdc9694c94468535910a02d3ef6063`）：
    - VirtualHome 目标解释评测器：[`src/virtualhome_eval/evaluation/goal_interpretation/scripts/evaluate_results.py#L14-L350`](https://github.com/embodied-agent-interface/embodied-agent-interface/blob/524f68064dcdc9694c94468535910a02d3ef6063/src/virtualhome_eval/evaluation/goal_interpretation/scripts/evaluate_results.py#L14-L350)
    - 同仓库 BEHAVIOR 目标解释评测器（对照实现）：[`src/behavior_eval/evaluation/goal_interpretation/scripts/evaluate_results.py#L395-L485`](https://github.com/embodied-agent-interface/embodied-agent-interface/blob/524f68064dcdc9694c94468535910a02d3ef6063/src/behavior_eval/evaluation/goal_interpretation/scripts/evaluate_results.py#L395-L485)
    - 场景相关物体提取：[`src/virtualhome_eval/simulation/evolving_graph/motion_planner.py#L95-L109`](https://github.com/embodied-agent-interface/embodied-agent-interface/blob/524f68064dcdc9694c94468535910a02d3ef6063/src/virtualhome_eval/simulation/evolving_graph/motion_planner.py#L95-L109)
    - 官方 LLM 响应下载入口：[`src/eai_eval/utils/download_utils.py#L20-L47`](https://github.com/embodied-agent-interface/embodied-agent-interface/blob/524f68064dcdc9694c94468535910a02d3ef6063/src/eai_eval/utils/download_utils.py#L20-L47)（下载官方公开压缩包 `helm_output.zip`，Google Drive ID `15RG2tVWDiDQpXioyT4TTB64sOIQqUl5d`，SHA-256 为 `3c11e46f3621e53a4a9d341049be7d643a95153d16cd116b795c93481a8e805b`）。
- **查重说明**：截至 2026-12-30，已核查 `stlin256/paper-broadside` 全部已登记案件与已有 PR（#1–#162），无该论文记录；已逐条核对官方仓库全部 29 条 Issues（#1–#29）与 10 条 PRs（#1–#10），均未涉及 `virtualhome_eval/.../goal_interpretation/scripts/evaluate_results.py` 的上述评测逻辑缺陷（Issue #18 仅询问为何真值 JSON 为 342 条而 Hugging Face 展示集为 338 条）。

### 2. 核心主张（严格限定于公开代码与公开存档可确定性验证范围）

在 `embodied-agent-interface@524f6806` 搭配官方 `helm_output.zip` 的核查中，同仓库的 **BEHAVIOR** `goal_interpretation` 评测器可逐格复现论文 Table 9 全部 **162 / 162 个 BEHAVIOR 单元格**（偏差均在 `<= 0.1` 个百分点舍入范围内）；同时，`helm_output.zip` 内置的作者运行汇总文件 `helm_output/virtualhome/goal_interpretation/claude35_summary.json`（保留 4 位小数）与 VirtualHome `evaluate_results.py` 的输出结构及 **12 / 12 项四位小数数值完全吻合（`0.0000` 偏差）**，直接锁定了论文表格所用的评测代码路径。核查该脚本可确认两处直接扭曲论文主表数值与排名的代码级评测缺陷：

1. **动作目标去重分支中的类型错配死代码，造成重复计入 `TP` 与单题负数 `FN`（波及 17 / 18 个模型，最高虚增动作召回率 +15.5 个百分点）**：
   - VirtualHome 全部 342 道任务共含 **800 个去重真值目标**（`340` 个状态目标、`298` 个空间关系目标、`162` 个动作目标），其中 `149` 题含动作真值、**`82` 题**含 `"|"` 析取项（如 `['RINSE|WASH']`、`['TOUCH|PUSH']`）。
   - 在 [`evaluate_results.py#L257-L270`](https://github.com/embodied-agent-interface/embodied-agent-interface/blob/524f68064dcdc9694c94468535910a02d3ef6063/src/virtualhome_eval/evaluation/goal_interpretation/scripts/evaluate_results.py#L257-L270) 中，`gold_action_goals` 为字符串列表 `list[str]`，但循环内先将迭代变量 `gd_action_goals` 从 `str` 覆写为大写 `list[str]`（如 `['RINSE', 'WASH']`），随后才执行第 269–270 行 `if gd_action_goals in gold_action_goals: gold_action_goals_cp.remove(gd_action_goals)`。由于 `list` 永远不可能属于 `list[str]`，该移除语句**执行率为 0%（死代码）**。
   - 一旦模型对同一条动作真值同时输出多个候选动作（例如在 `Wash hands` 题 `176_1` 上同时预测 `WASH` 与 `RINSE`，或同一动作配不同 `description`），每次命中都会重复累加 `delta_TP_acion_goals`，进而使第 274 行 `delta_FN_action_goals += len(gold_action_goals) - delta_TP_acion_goals` 产生**负数假阴性**（如 `1 - 2 = -1`、`1 - 3 = -2`），跨题抵消其他题目真实漏报的 `FN`。
   - 作者随包发布的 `claude35_summary.json` 记录 `"action_recall": 98.7654`（即 **`160 / 162`**，对应 Table 4 与 Table 9 加粗第一的 **98.8%**），其中恰包含 **18 道负 `FN` 题**产生的 **23 个重复 `TP`**。仅修复这一处死代码移除逻辑（无论将已满足析取真值后的其余同义动作计为 `FP` 还是按同义中性不罚分，**Action Recall 恒完全相同**），**17 / 18 个模型**的虚增 `TP` 与负 `FN` 消失，`Claude-3.5 Sonnet` 的动作召回率由 **98.8% 降至 84.6%（`137 / 162`，-14.2 个百分点）**，`Mixtral 8x22B MoE` 由 **94.8% 降至 79.3%（-15.5 pp）**，`Claude-3 Haiku` 由 **95.7% 降至 80.7%（-15.0 pp）**，`Gemini 1.5 Flash` 由 **90.1% 降至 76.5%（-13.6 pp）**，`Llama 3 70B Instruct` 由 **88.8% 降至 75.2%（-13.6 pp）**，`Claude-3 Opus` 由 **92.6% 降至 80.9%（-11.7 pp）**，`Claude-3 Sonnet` 由 **85.8% 降至 75.3%（-10.5 pp）**，`Llama 3 8B Instruct` 由 **79.4% 降至 69.4%（-10.0 pp）**，`GPT-4o` 由 **85.8% 降至 75.9%（-9.9 pp）**，`Mistral Large` 由 **84.0% 降至 74.1%（-9.9 pp）**。
2. **`json.loads` 解析异常直接 `continue` 漏计整题真值 `FN`，将解析失败任务从召回率分母中抹除（波及 8 / 18 个模型共 343 题、漏计 824 个真值目标，使 `Cohere Command R` 仅凭 96 题子集升至状态目标第一与总榜第二）**：
   - 同仓库 BEHAVIOR 评测器在 [`behavior_eval/.../evaluate_results.py#L484-L485`](https://github.com/embodied-agent-interface/embodied-agent-interface/blob/524f68064dcdc9694c94468535910a02d3ef6063/src/behavior_eval/evaluation/goal_interpretation/scripts/evaluate_results.py#L484-L485) 明确规定解析失败视为空预测（`# For either error case, treat as if model predicted nothing` → `{"node goals": [], "edge goals": []}`），使该题全部真值目标计入 `FN`；而 VirtualHome 评测器在 [`evaluate_results.py#L110-L118`](https://github.com/embodied-agent-interface/embodied-agent-interface/blob/524f68064dcdc9694c94468535910a02d3ef6063/src/virtualhome_eval/evaluation/goal_interpretation/scripts/evaluate_results.py#L110-L118) 捕获 `json.loads` 异常后仅递增 `format_wrong_goals` 即直接 `continue`，**未将该题任何真值目标计入 `FN`**。
   - 在全部 18 个模型中，共有 **8 个模型**总计 **343 道任务响应**因触发该异常分支而从 `FN` 中漏计 **824 个真值目标**。其中受影响最大的是：
     - **`Cohere Command R`**：在 **246 / 342 题（71.93%）** 上触发 `json.loads` 失败，直接从召回率分母中抹除了 **597 / 800 个真值目标（74.62%，含 202 个状态、251 个空间关系、144 个动作目标）**，仅在通过解析的 96 题（28.07%）子集上计分，从而在 Table 9 获得 VirtualHome `State Goal` 三项加粗第一（**51.1% / 69.6% / 58.9%**，并写入 Appendix E.1.1 p. 39 正文结论）及 Table 3 VirtualHome `Goal Interpretation F1` 全场第二（**36.7%**）。
     - **`Mixtral 8x22B MoE`**：在 **80 / 342 题（23.39%）** 上输出纯文本 `SYMBOLIC NODE GOALS:...` 而非 JSON，从 `FN` 中漏计 **166 / 800 个真值目标（20.75%，含 59 个状态、61 个空间关系、46 个动作目标）**。
   - 按 §3.1 集合召回定义与同仓库 BEHAVIOR 口径将解析失败题的真值目标补计入 `FN`（并同时修复缺陷 1）：
     - `Cohere Command R` 的 VirtualHome `State Recall` 由 **69.6% 降至 28.2%（-41.4 pp）**、`State F1` 由 **58.9%（第 1）降至 36.4%（第 7，-22.5 pp；`Gemini 1.5 Pro` 以 47.0% 居第一）**、`Overall Recall` 由 **55.7% 降至 14.1%（-41.6 pp）**、`Overall F1` 由 **36.7%（第 2）降至 18.6%（第 18 / 末位，-18.1 pp；`GPT-4o` 35.3% / 35.5% 与 `Gemini 1.5 Pro` 34.9% / 35.1% 居第 2、3 位，仅次于 `o1-preview` 42.7%）**，Table 3 四模块 `Average Perf. (Module SR)` 由 **46.1% 降至 41.6%（-4.5 pp）**。
     - `Mixtral 8x22B MoE` 的 `State Recall` 由 **56.9% 降至 47.1%（-9.8 pp）**、`Overall Recall` 由 **56.2% 降至 42.2%（-14.0 pp）**、`Overall F1` 由 **26.6% 降至 23.7% / 23.9%**，Table 3 `Module SR` 由 **52.5% 降至 51.8% / 51.9%**。

**可推翻条件**：如果作者提供另一套已公开的评测定义，明确规定同一单元素析取动作真值在单题内允许被重复计分并以负数 `FN` 抵消其他任务的漏报，且明确规定 `json.loads` 解析失败的任务应从召回率分母中剔除（并解释为何同仓库 BEHAVIOR `goal_interpretation` 模块采用相反的空预测计 `FN` 规则），则上述结论应按其正式定义相应修正。

### 3. 代码级证据与全量复算明细

#### 3.1 两处评测缺陷的精确源码定位

1. **缺陷 1：动作目标移除死代码与单题负 `FN`**（[`src/virtualhome_eval/evaluation/goal_interpretation/scripts/evaluate_results.py#L243-L274`](https://github.com/embodied-agent-interface/embodied-agent-interface/blob/524f68064dcdc9694c94468535910a02d3ef6063/src/virtualhome_eval/evaluation/goal_interpretation/scripts/evaluate_results.py#L243-L274)）：
   ```python
   gold_action_goals_cp = copy.deepcopy(gold_action_goals)
   for action_goal_dict in pred_action_goals:
       ...
       action_goal = action_goal_dict["action"].upper()
       found_flag = False
       for gd_action_goals in gold_action_goals_cp:
           if "|" in gd_action_goals:
               gd_action_goals = gd_action_goals.split("|")
               gd_action_goals = [
                   gd_action_goal.upper() for gd_action_goal in gd_action_goals
               ]
           else:
               gd_action_goals = [gd_action_goals.upper()]
           if action_goal in gd_action_goals:
               delta_TP_acion_goals += 1
               found_flag = True
               if gd_action_goals in gold_action_goals:
                   gold_action_goals_cp.remove(gd_action_goals)
               break
       if not found_flag:
           delta_FP_action_goals += 1
   delta_FN_action_goals += len(gold_action_goals) - delta_TP_acion_goals
   ```
   - 最小实证样本：在任务 `176_1`（`Wash hands`，真值 `gold_action_goals = ['RINSE|WASH']`，长度 `1`）上，`Claude-3.5 Sonnet` 输出 `WASH` 与 `RINSE` 两个动作字典。第 1 次循环将 `gd_action_goals` 覆写为列表 `['RINSE', 'WASH']`，第 269 行判断 `['RINSE', 'WASH'] in ['RINSE|WASH']` 恒为 `False`，未从 `gold_action_goals_cp` 移除 `'RINSE|WASH'`；第 2 次循环 `RINSE` 再次命中同一真值，单题得出 `delta_TP = 2`、**`delta_FN = 1 - 2 = -1`**。在任务 `672_1` 上，`GPT-4o` 输出两个不同描述的 `RINSE` 与一个 `WASH`，单题得出 `delta_TP = 3`、**`delta_FN = 1 - 3 = -2`**。（经全量核对，同脚本中的 `node goals` 与 `edge goals` 因其预测列表先经 `remove_duplicate_dicts` 去重且按映射后唯一物体 `id` 精确匹配，在 18 个模型上均不会产生负 `FN`。）
2. **缺陷 2：JSON 解析异常跳过整题真值 `FN`**（[`src/virtualhome_eval/evaluation/goal_interpretation/scripts/evaluate_results.py#L102-L118`](https://github.com/embodied-agent-interface/embodied-agent-interface/blob/524f68064dcdc9694c94468535910a02d3ef6063/src/virtualhome_eval/evaluation/goal_interpretation/scripts/evaluate_results.py#L102-L118) 对照 [`src/behavior_eval/evaluation/goal_interpretation/scripts/evaluate_results.py#L484-L485`](https://github.com/embodied-agent-interface/embodied-agent-interface/blob/524f68064dcdc9694c94468535910a02d3ef6063/src/behavior_eval/evaluation/goal_interpretation/scripts/evaluate_results.py#L484-L485)）：
   - VirtualHome 在 `json.loads(output)` 抛出异常时执行 `format_wrong_goals += 1` 后立即 `continue`，未累加 `FN_node_goals`、`FN_edge_goals` 与 `FN_action_goals`（顺带使第 312 行 `format_wrong_rate` 以失败任务数除以*其余已解析任务的预测目标总数*）。
   - 对照同仓库 BEHAVIOR 模块第 484–485 行注释与实现：`# For either error case, treat as if model predicted nothing` → `return {"node goals": [], "edge goals": []}, error_message`，解析失败任务的所有真值条件均计入 `unsatisfied_conditions`（即 `FN`）。

#### 3.2 原表对齐校验与评测路径锁定

运行独立复核脚本 [`evidence/verify_eai_goal_interpretation.py`](evidence/verify_eai_goal_interpretation.py)（结构化输出见 [`evidence/verification_report.json`](evidence/verification_report.json)）：

- **BEHAVIOR 对照模块（Table 9 中 162 格）**：18 个模型 × 9 列共 **162 / 162 格**与论文 Table 9 偏差均 `<= 0.1` pp（`0` 格超界），确认 BEHAVIOR 侧无负 `FN` 或漏计解析失败题 `FN` 的问题。
- **`claude35_summary.json` 四位小数锁定**：对齐 `helm_output.zip` 内置的 `helm_output/virtualhome/goal_interpretation/claude35_summary.json` 后，脚本复算出的 12 项四位小数指标（`25.3056, 60.8824, 35.7513, 31.0966, 63.7584, 41.8042, 13.9983, 98.7654, 24.5211, 21.6563, 69.625, 33.0368`）与 `claude35_summary.json` **12 / 12 项完全相等（`0.0000` 偏差）**，四舍五入至 1 位小数即 Table 4 与 Table 9 的整行数值。
- **VirtualHome 模块（Table 9 中 216 格）**：计入 46 道含同名多实例物体任务的 `name_to_id` 消歧取值区间后，**208 / 216 格**落在 `[min - 0.1, max + 0.1]` 内。其余 8 格中，7 格来自 `Gemini 1.0 Pro`（其 22 条 ```` ```json ```` 包裹响应在添加 `startswith("```json")` 剥离前的规则下恰复现原表 `68.7% / 17.2%` Action Recall / F1），另 1 格为 `Mistral Large` 的 `State Precision`（表印 `23.6%`，实际为 `22.7%`，由 `2 × 22.7 × 59.1 / (22.7 + 59.1) = 32.80` 可确认表印 `State F1 = 32.8%` 由 `22.7%` 算出）。

#### 3.3 全部 18 个模型的分层修复复算表

为严格区分两处缺陷各自的独立影响与联合影响，表 1 同时报告：
- **仅修缺陷 1（动作去重）** 的两种判分细则——**`1对1`**（最小单行修复 `gold_action_goals_cp.remove(raw_gd)`，已匹配真值后的额外同义预测计 `FP`）与 **`同义中性`**（每条真值析取项至多计 `1` 次 `TP`，同属该析取项的其余同义动作不额外计 `FP`；**两种细则下的 `Action Recall`、`State F1` 与 `Overall Recall` 恒完全一致**）；
- **同时修缺陷 1 + 缺陷 2（未解析题真值计 `FN`）** 后的 `State F1`、`Overall Recall`、`Overall F1`（`1对1 / 同义中性`）以及传导至论文 Table 3 的四模块综合分 `Module SR`（`1对1 / 同义中性`）。同类多实例物体统一按最大 `id` 确定性对齐（与 `claude35_summary.json` 完全一致）：

##### 表 1：VirtualHome `Goal Interpretation` 18 模型分层复算对照（单位：%）

| 模型 | JSON 失败题 `/342` | 漏计真值数 `/800` | 负 `FN` 题数（虚增 `TP`） | 原表 Action Recall → 修缺陷1 | 原表 Action F1 → 修缺陷1（1对1 / 同义中性） | 原表 State F1 → 修缺陷1+2 | 原表 Overall Recall → 修缺陷1+2 | 原表 Overall F1 → 修缺陷1+2（1对1 / 同义中性） | Table 3 `Module SR` 原值 → 修缺陷1+2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `o1-preview` | 0 | 0 | 1 (1) | 81.5 → **80.9** | 39.5 → 39.2 / 39.2 | 38.5 → 38.5 | 65.4 → 65.2 | **42.7** → **42.7** / **42.7** | 64.4 → 64.4 / 64.4 |
| `Cohere Command R` | **246** | **597** | 0 (0) | 38.9 → 38.9* | 6.5 → 6.5 / 6.5* | **58.9 (#1)** → **36.4 (#7)** | **55.7** → **14.1** | **36.7 (#2)** → **18.6 (#18)** / **18.6 (#18)** | **46.1** → **41.6** / **41.6** |
| `GPT-4o` | 0 | 0 | 12 (16) | 85.8 → **75.9** | 33.1 → 29.3 / 29.9 | 39.1 → 39.1 | 59.1 → 57.2 | 36.5 → **35.3 (#2)** / **35.5 (#2)** | 63.3 → 63.0 / 63.0 |
| `Gemini 1.5 Pro` | 8 | 19 | 4 (8) | 81.4 → **76.3** | 37.2 → 34.8 / 35.3 | 47.3 → **47.0 (#1)** | 39.3 → 37.4 | 36.2 → **34.9 (#3)** / **35.1 (#3)** | 65.7 → 65.4 / 65.5 |
| `GPT-4-turbo` | 0 | 0 | 10 (10) | 82.1 → **75.9** | 30.9 → 28.6 / 28.9 | 38.4 → 38.4 | 53.8 → 52.6 | 33.2 → 32.5 / 32.6 | 57.1 → 56.9 / 56.9 |
| `Claude-3.5 Sonnet` | 0 | 0 | **18 (23)** | **98.8 (#1)** → **84.6** | 24.5 → 21.0 / 21.4 | 35.8 → 35.8 | 69.6 → 66.8 | 33.0 → 31.7 / 31.9 | 65.7 → 65.4 / 65.5 |
| `Claude-3 Opus` | 1 | 18 | 17 (19) | 92.6 → **80.9** | 25.1 → 21.9 / 22.3 | 38.5 → 38.4 | 65.0 → 61.3 | 31.4 → 30.1 / 30.3 | 59.5 → 59.2 / 59.2 |
| `o1-mini` | 0 | 0 | 1 (3) | 56.8 → **54.9** | 21.8 → 21.1 / 21.1 | 36.3 → 36.3 | 51.3 → 50.9 | 31.2 → 31.0 / 31.0 | 59.3 → 59.3 / 59.3 |
| `Claude-3 Sonnet` | 0 | 0 | 14 (17) | 85.8 → **75.3** | 21.7 → 19.0 / 19.3 | 33.1 → 33.1 | 61.5 → 59.4 | 29.4 → 28.4 / 28.5 | 49.4 → 49.2 / 49.2 |
| `Claude-3 Haiku` | 1 | 4 | 15 (24) | 95.7 → **80.7** | 21.6 → 18.2 / 18.5 | 31.8 → 31.8 | 63.2 → 60.1 | 28.0 → 26.7 / 26.9 | 49.4 → 49.1 / 49.1 |
| `Llama 3 70B Instruct` | 2 | 3 | **18 (22)** | 88.8 → **75.2** | 19.8 → 16.8 / 17.0 | 34.3 → 34.3 | 58.0 → 55.0 | 26.9 → 25.5 / 25.7 | 47.3 → 46.9 / 47.0 |
| `Gemini 1.5 Flash` | 0 | 0 | 17 (22) | 90.1 → **76.5** | 23.5 → 19.9 / 20.3 | 33.5 → 33.5 | 50.8 → 48.0 | 26.8 → 25.3 / 25.5 | 57.9 → 57.5 / 57.6 |
| `Mistral Large` | 0 | 0 | 10 (16) | 84.0 → **74.1** | 19.7 → 17.4 / 17.6 | 32.8 → 32.8 | 57.1 → 55.1 | 26.8 → 25.8 / 26.0 | 55.8 → 55.5 / 55.6 |
| `Mixtral 8x22B MoE` | **80** | **166** | 13 (18) | 94.8 → **79.3*** | 20.0 → 16.8 / 17.0* | 33.4 → 31.5 | **56.2** → **42.2** | 26.6 → **23.7** / **23.9** | 52.5 → 51.8 / 51.9 |
| `Gemini 1.0 Pro` | 0 | 0 | 9 (10) | 68.7‡ → **61.7** | 17.2 → 15.7 / 15.8 | 34.9‡ → 34.4 | 45.2 → 44.0 | 23.8 → 23.3 / 23.3 | 41.7 → 41.5 / 41.5 |
| `GPT-3.5-turbo` | 0 | 0 | 8 (10) | 60.5 → **54.3** | 24.4 → 21.9 / 22.1 | 30.9 → 30.9 | 40.5 → 39.2 | 22.7 → 22.0 / 22.0 | 33.0 → 32.9 / 32.9 |
| `Llama 3 8B Instruct` | 2 | 6 | 11 (16) | 79.4 → **69.4** | 19.4 → 17.0 / 17.2 | 31.0 → 30.9 | 41.9 → 39.6 | 22.6 → 21.5 / 21.6 | 28.4 → 28.1 / 28.1 |
| `Cohere Command R+` | 3 | 11 | 12 (12) | 82.6 → **75.2** | 18.5 → 16.9 / 17.0 | 29.8 → 29.5 | 44.5 → 42.4 | 22.4 → 21.5 / 21.6 | 47.1 → 46.8 / 46.9 |

*注：`*` 前两列动作指标仅隔离缺陷 1（仍在已解析任务上统计）；若同时纳入缺陷 2（补计未解析题漏掉的动作真值 `FN`），`Cohere Command R` 的 `Action Recall / F1` 为 `4.3% / 3.9%`，`Mixtral 8x22B MoE` 的 `Action Recall / F1` 为 `56.8% / 16.1%`（同义中性为 `16.3%`）。`‡` `Gemini 1.0 Pro` 在当前代码剥离 ```` ```json ```` 后的未修复值为 `Action Recall = 67.9%`、`State F1 = 34.4%`。完整 12 列指标见 [`evidence/verification_report.json`](evidence/verification_report.json)。*

### 4. 如何复核

仅需 Python 3 标准库，无需安装 `numpy`、`igibson`、模拟器或任何 API 密钥：

1. **离线最小单元测试**（不依赖外部仓库或下载文件，直接验证两处代码缺陷的输入输出行为）：
   ```bash
   python3 submissions/eai-vh-goal-interpretation-f1/evidence/verify_eai_goal_interpretation.py
   ```
2. **基于官方固定提交与官方 `helm_output.zip` 存档的全量复算**：
   ```bash
   git clone https://github.com/embodied-agent-interface/embodied-agent-interface.git /tmp/eai_repo
   git -C /tmp/eai_repo checkout --detach 524f68064dcdc9694c94468535910a02d3ef6063

   # 下载官方 src/eai_eval/utils/download_utils.py 指定的公开 LLM 输出存档（file_id=15RG2tVWDiDQpXioyT4TTB64sOIQqUl5d）
   python3 -c '
   import urllib.request, zipfile
   url = "https://drive.google.com/uc?export=download&id=15RG2tVWDiDQpXioyT4TTB64sOIQqUl5d"
   urllib.request.urlretrieve(url, "/tmp/helm_output.zip")
   with zipfile.ZipFile("/tmp/helm_output.zip") as zf:
       zf.extractall("/tmp/eai_helm")
   '

   python3 submissions/eai-vh-goal-interpretation-f1/evidence/verify_eai_goal_interpretation.py \
     --eai-repo /tmp/eai_repo \
     --helm-dir /tmp/eai_helm/helm_output \
     --helm-zip /tmp/helm_output.zip \
     --output-json /tmp/reproduced_eai_report.json
   ```
   核对输出的 SHA-256 清单、`claude35_summary.json` 12/12 项四位小数对齐、Table 9 复核与分层修复数值是否与 [`evidence/verification_report.json`](evidence/verification_report.json) 完全一致。

### 5. 证据边界、替代解释与未做事项

1. **已亲自核对的公开材料**：NeurIPS 2024 会议版 PDF（DOI `10.52202/079017-3188`）与 `arXiv:2410.07166v3` PDF 及 LaTeX 源码（`sections/3_metric_new.tex`、`sections/5_result.tex`、`appendix_body.tex`、`tables/main_results.tex`、`tables/goal_results.tex`、`tables/goal_full_results.tex`），官方仓库固定提交 `524f68064dcdc9694c94468535910a02d3ef6063` 的 VirtualHome 与 BEHAVIOR 两侧 `goal_interpretation` 源码及场景图数据，官方 `helm_output.zip` 全部模型响应与 `claude35_summary.json`，以及仓库全部 Issues（#1–#29）与 PRs（#1–#10）。
2. **关于语法过滤与宽松 JSON 修复敏感性的边界说明（避免过度指认）**：
   - Appendix D.1（p. 31）写道：*"we first filter for grammatically correct predicted goals while keeping track of structurally incoherent predictions and object/state hallucinations. Then, we evaluate the remaining grammatically correct predicted goals against ground truth goals"*。在单题已解析出 JSON 后，VirtualHome 代码将引用非相关物体的单条预测目标计入 `hallucination_goals` 并跳过 `FP`（而 BEHAVIOR 侧仍计入 `FP`）。由于这一单目标过滤行为与 Appendix D.1 字面表述存在可解释的对应关系，**本稿不将“已解析 JSON 内的幻觉目标跳过 `FP`”列为错误**，而是严格限定于：（a）`list in list[str]` 恒假导致的单题重复计 `TP` 与负 `FN`；（b）整题 `json.loads` 失败直接 `continue` 导致真值目标从召回率分母中消失。
   - 此外，即使对所有模型可修复的 JSON 语法瑕疵做宽松修复后再在全部 342 题上评测（见报告 `lenient_parse_sensitivity_1dp` 字段），`Cohere Command R` 的 `State F1` 也仅为 **33.1%**、`Overall F1` 仅为 **23.0%**，同样远低于原表所载第一名（`58.9%`）与第二名（`36.7%`），说明排名失真并非仅取决于是否容忍轻量语法错误。
3. **未做事项与结论边界**：
   - 未重新调用任何闭源或开源大模型 API 生成新响应，所有复算均基于官方发布的 `helm_output.zip`。
   - 本稿仅核查模块 1 `Goal Interpretation`（及其对 Table 3 四模块均值 `Module SR` 的直接传导），未在本 PR 中混入其余三个能力模块的独立问题。
   - **不推翻论文总体高层结论**：修复后，`o1-preview`（VirtualHome `42.7%`）与 `Claude-3.5 Sonnet`（BEHAVIOR `82.7%`）依然分别是两个模拟器上 `Goal Interpretation` 的最高分模型，论文关于“前沿闭源模型整体领先开源模型、空间关系目标难于单物体状态目标”的定性判断依然成立；受实质影响的是 **VirtualHome 动作目标召回率的普遍虚高（17/18 个模型受影响，最高达 +15.5 pp）以及 `Cohere Command R` 在 VirtualHome 状态目标夺冠（p. 39 正文结论与 Table 9 加粗第一）和总榜第二的排名结论**。
4. **希望解决的问题**：
   - 在 `src/virtualhome_eval/evaluation/goal_interpretation/scripts/evaluate_results.py` 中：（1）修复 `gold_action_goals_cp.remove(...)` 的变量覆写错误，确保每条真值动作目标至多匹配一次且单题 `delta_FN >= 0`；（2）与同仓库 BEHAVIOR 评测器对齐，在 `json.loads` 失败时将该题全部真值目标计入 `FN`；并相应勘误 Table 3、Table 4、Table 9 及 Appendix E.1.1（p. 39）中关于 `Action Goal Recall` 与 `Cohere Command R` 的数值和文字结论。

### 6. 附件清单与许可说明

| 相对路径 | 用途 | 来源 | 可公开范围与许可 |
| --- | --- | --- | --- |
| [`evidence/verify_eai_goal_interpretation.py`](evidence/verify_eai_goal_interpretation.py) | 独立复核脚本：离线单元测试 VirtualHome `goal_interpretation` 两处评测缺陷；全量校验输入文件 SHA-256、复核 BEHAVIOR 162 格与 `claude35_summary.json` 12/12 项四位小数对齐，并输出 18 模型分层修复结果 | 本次原创编写（仅使用 Python 3 标准库） | 完全公开，不含密钥、隐私或第三方受限内容；原创代码按仓库 [MITNC-1.0（No Claude）](../../LICENSE) 许可提供 |
| [`evidence/verification_report.json`](evidence/verification_report.json) | 上述脚本在 `embodied-agent-interface@524f6806` 与官方 `helm_output.zip` 上运行产出的结构化核查报告（含输入文件 SHA-256、负 `FN` 题号清单与各修复口径复算指标） | 由 `verify_eai_goal_interpretation.py` 本地运行生成 | 完全公开，不含模型长文本摘录或个人信息；原创汇总数据按仓库 [CC BY 4.0](../../DATA-LICENSE.md) 许可提供 |

### 7. AI 参与、独立性与利益关系披露

- **AI 参与**：本次候选论文筛选、源码与公开存档审计、数学与代码级交叉核验、复现脚本编写、通俗导读与互动卡自查及投稿正文撰写均由 AI 助手（Antigravity / Gemini）完成；所有拟公开正文、数据与脚本在提交前均交由操作者核对确认。
- **独立性与共同依赖**：本核查基于论文作者公开发布的评测代码、场景资源与 `helm_output.zip` 存档进行确定性静态审计与离线复算（同源公开材料依赖），未独立重跑各 LLM 推理，稿件自查不构成独立第三方复核。
- **利益关系**：投稿人与论文作者、所属机构（Stanford University、Northwestern University、MIT、Amazon 等）及所评测模型提供方无已知利益冲突。
- **第三方材料授权**：所引用的 `embodied-agent-interface` 仓库遵循其 MIT 许可，本投稿仅作代码片段说明性引用与固定版本链接，未在仓库内打包转载第三方数据集或原始输出存档。
