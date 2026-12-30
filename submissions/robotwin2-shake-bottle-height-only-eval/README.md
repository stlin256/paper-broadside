# RoboTwin 2.0（ICML 2026）：`shake_bottle` 与 `shake_bottle_horizontally` 评测判据仅检查瓶体高度，且子步早停使摇晃与水平姿态无法被检验

在 [RoboTwin 2.0](https://proceedings.mlr.press/v306/chen26j.html)（ICML 2026，PMLR 306:13673–13699）的 50 任务双臂基准中，`shake_bottle` 与 `shake_bottle_horizontally` 被列为两项独立的动态操作任务，分别要求用合适机械臂抓起瓶子并完成竖向或水平摇晃。但核查固定版本公开代码可知：

1. **两项任务的 `check_success()` 语法树完全相同**，仅检验单一标量高度不等式 `bottle_pose[2] > 0.8 + self.table_z_bias`，完全不检查摇晃往复运动、瓶体姿态四元数、夹爪闭合或接触状态，也不检查左右臂选择。
2. **在线策略评测在每个物理子步调用 `check_success()` 并立即早停判成功**：`Base_Task.take_action()` 一旦检测到 `check_success()` 为真即置 `self.eval_success = True` 并返回，评测主循环随即跳出回合记为成功。由于两项任务的专家脚本 `play_once()` 均先将瓶体垂直抬升 `z = +0.1` 米，再执行水平 90° 旋转（仅 `shake_bottle_horizontally`）与 3 轮摇晃，**任何复现抬升动作的策略都会在初始抬升阶段即触发早停判成功，水平旋转与摇晃阶段在评测中结构上无法触达；仅抬升约数厘米或使瓶体无抓持弹起超过阈值也可直接判成功。**

本次核查未运行 SAPIEN 物理仿真或重测已训练策略，结论基于固定提交源码、AST 校验、构造状态/合成轨迹上对上游 `check_success()` 的直接执行，以及论文表 15 与官方榜单 JSON 的对照统计。

---

## 1. 核查对象、版本与查重

- **论文正式出版版（本次直接核对）**：Tianxing Chen 等，*RoboTwin 2.0: A Scalable Data Generator and Benchmark with Strong Domain Randomization for Robust Bimanual Robotic Manipulation*，ICML 2026，PMLR 306:13673–13699（出版日期 2026-09-29）。[PMLR 落地页](https://proceedings.mlr.press/v306/chen26j.html) · [固定提交 PDF（`mlresearch/v306` @ `c6b3bc5c`）](https://github.com/mlresearch/v306/blob/c6b3bc5c0e527ca68c38d2d69d5e4ca89f67b8b4/assets/chen26j/chen26j.pdf)（SHA-256 见 [`evidence/verify_output.txt`](evidence/verify_output.txt)）。仓库 README 另提供预印本链接 [arXiv:2506.18088](https://arxiv.org/abs/2506.18088)（本地环境受限未直接抓取 arXiv 页面，下文页码与表号均以 PMLR 306 正式版 PDF 为准）。
- **官方代码仓库**：[`RoboTwin-Platform/RoboTwin`](https://github.com/RoboTwin-Platform/RoboTwin)
  - 当前 `main` 固定提交：[`11702113eb0ef07d57222e2de88770d020b925c5`](https://github.com/RoboTwin-Platform/RoboTwin/tree/11702113eb0ef07d57222e2de88770d020b925c5)（2026-12-01）
  - 首次公开提交：[`8187d5b6af58fd49596ff54b991b3eaefcaef338`](https://github.com/RoboTwin-Platform/RoboTwin/tree/8187d5b6af58fd49596ff54b991b3eaefcaef338)（2025-06-23）
  - 另核对活跃分支 `stable_2.0`、`Subtask_info` 与 `RLinf_support`，两任务 `check_success()` 均与上述提交一致，自首次提交起未改动。
- **官方任务文档与榜单数据**：
  - [`RoboTwin-Platform/doc`](https://github.com/RoboTwin-Platform/doc/tree/a42893104a3bd4bbb6da7f958eefa3c138791b37) @ `a4289310`（[`shake_bottle.md`](https://github.com/RoboTwin-Platform/doc/blob/a42893104a3bd4bbb6da7f958eefa3c138791b37/docs/tasks/shake_bottle.md)、[`shake_bottle_horizontally.md`](https://github.com/RoboTwin-Platform/doc/blob/a42893104a3bd4bbb6da7f958eefa3c138791b37/docs/tasks/shake_bottle_horizontally.md)）
  - [`RoboTwin-Platform/RoboTwin-Platform.github.io`](https://github.com/RoboTwin-Platform/RoboTwin-Platform.github.io/blob/293893a47090320f7b29d1b58ca4f466b29ff75c/data/robotwin_leaderboard.json) @ `293893a4`（`data/robotwin_leaderboard.json`，更新日期 2026-12-02）
- **查重结果（2026-12-30）**：在 `stlin256/paper-broadside` 全部已登记案件与历史/开放 PR 中检索 `RoboTwin`、`2506.18088`、`shake_bottle`，无重复记录；在上游 `RoboTwin-Platform/RoboTwin` 的公开 Issue 与 PR 中检索 `shake` 与 `check_success`，未见针对 `shake_bottle` / `shake_bottle_horizontally` 判据仅检查高度或子步早停问题的报告或修复。

---

## 2. 论文与官方任务文档对两项任务的定义

- **论文附录表 17（PMLR 306 第 22 页）**将两项任务列为 50 任务基准中的独立条目：
  - `Shake Bottle`：“*Shake the bottle with the correct arm.*”
  - `Shake Bottle Horizontally`：“*Shake the bottle horizontally with the correct arm.*”
- **论文正文与附录结果表**在表 15（第 20 页，5 种基线策略 Easy/Hard 评测）、表 16（第 21 页，5 种机械臂数据生成成功率）及表 12（第 17 页，自动代码生成成功率）中均分别列出两行独立成绩。
- **官方语言指令与代码生成规范**：
  - [`description/task_instruction/shake_bottle.json`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/shake_bottle.json) 描述为“*Shake the bottle with proper arm*”；[`shake_bottle_horizontally.json`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/description/task_instruction/shake_bottle_horizontally.json) 描述为“*Shake the bottle horizontally with proper arm*”。
  - [`code_gen/task_info.py#L1254-L1289`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/code_gen/task_info.py#L1254-L1289) 分别要求“*Shake the bottle by moving the arm up and down*”与“*Shake the bottle horizontally by moving the arm left and right*”。
  - 官方文档标注两任务在 Aloha-AgileX（`save_freq=15`）上的专家轨迹平均步数分别为 **246 步**（`shake_bottle`）与 **276 步**（`shake_bottle_horizontally`），[`env_cfg/task_config/_eval_step_limit.yml`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/env_cfg/task_config/_eval_step_limit.yml) 为两者均配置了 700 步评测上限。
- **专家示范脚本 `play_once()` 的分阶段动作**：
  - [`envs/shake_bottle.py#L42-L80`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/envs/shake_bottle.py#L42-L80)：先按 `p[0] > 0` 选定右臂或左臂（L44）→ 抓取瓶体（L47）→ **垂直抬升 `z=0.1`**（L51）→ 连续 3 轮在两个偏转姿态间上下摇晃（`z=0.05` / `z=-0.05`，L67–L71）→ 复原姿态（L74）。
  - [`envs/shake_bottle_horizontally.py#L42-L90`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/envs/shake_bottle_horizontally.py#L42-L90)：选臂（L44）→ 抓取（L47）→ **垂直抬升 `z=0.1`**（L51）→ **绕 y 轴旋转 π/2 至水平姿态**（L54–L57）→ 连续 3 轮摇晃（L72–L81）→ 复原至水平起始姿态（L84）。

---

## 3. 公开评测代码核查：单高度阈值与子步早停

核查固定提交 `11702113eb`（以及首次提交 `8187d5b6af`）的以下五处源码位置：

1. **两任务 `check_success()` 完全相同，仅检查瓶体 `z` 坐标**：
   - [`envs/shake_bottle.py#L82-L84`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/envs/shake_bottle.py#L82-L84) 与 [`envs/shake_bottle_horizontally.py#L92-L94`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/envs/shake_bottle_horizontally.py#L92-L94) 的 AST 完全一致（见 [`evidence/verify_output.txt`](evidence/verify_output.txt) 第 2 节）。两者均只读取 `self.bottle.get_pose().p[2]` 与 `self.table_z_bias`，判断 `bottle_pose[2] > 0.8 + self.table_z_bias`。
   - 两个方法均**不读取**瓶体四元数 `.q`、不调用夹爪开闭状态（`is_left_gripper_close` / `is_right_gripper_close`）、不检查接触关系（`check_actors_contact`）、不检查左右臂是否与瓶体初始左右侧对应，也不维护任何跨步历史或摇晃计数状态。
   - 作为同仓对照，仅要求“用正确机械臂直立拿起瓶子”的 [`envs/adjust_bottle.py#L63-L67`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/envs/adjust_bottle.py#L63-L67) 至少设置了更高的高度阈值（`0.9`）并核对 `qpose_tag` 对应的左右侧 `x` 范围，而要求更高动态难度的两个摇瓶任务反而仅检验无侧别、无姿态、无抓持约束的 `z > 0.8 + self.table_z_bias`。

2. **阈值相对桌面与初始生成高度的参数关系**：
   - [`envs/_base_task.py#L112`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/envs/_base_task.py#L112) 与 [`#L272-L275`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/envs/_base_task.py#L272-L275) 将桌面高度设为 `0.74 + self.table_z_bias`（`demo_clean.yml` 中 `random_table_height: 0`，`demo_randomized.yml` 中 `random_table_height: 0.03`，`table_z_bias` 在 `[-0.03, 0]` 内采样）。
   - 两任务的 `load_actors()`（[`envs/shake_bottle.py#L14-L38`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/envs/shake_bottle.py#L14-L38)、[`envs/shake_bottle_horizontally.py#L14-L38`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/envs/shake_bottle_horizontally.py#L14-L38)）均以 `zlim=[0.785]` 调用 `rand_pose`，并经 [`envs/utils/create_actor.py#L18-L23`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/envs/utils/create_actor.py#L18-L23) 中的 `preprocess()` 叠加上 `self.table_z_bias`，即初始生成参数坐标为 `z = 0.785 + self.table_z_bias`（距阈值 `0.8 + self.table_z_bias` 仅差 1.5 cm，距桌面参数 `0.74 + self.table_z_bias` 差 6.0 cm）。

3. **在线策略评测在每个物理子步检查并立刻早停**：
   - 在 [`envs/_base_task.py#L1740-L1748`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/envs/_base_task.py#L1740-L1748) 中，`Base_Task.take_action()` 每次推进一个物理子步 `self.scene.step()` 后即调用 `self.check_success()`；只要任一子步返回 `True`，便立刻置 `self.eval_success = True` 并 `return`（后续进入 `take_action()` 亦在 [`#L1557-L1558`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/envs/_base_task.py#L1557-L1558) 立即返回）。
   - 当前评测主脚本 [`scripts/eval_policy_xpolicylab.py#L778-L797`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/scripts/eval_policy_xpolicylab.py#L778-L797)（多进程 worker）与 [`#L978-L998`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/scripts/eval_policy_xpolicylab.py#L978-L998)（单进程路径），以及首次公开提交的 [`script/eval_policy.py#L326-L331`](https://github.com/RoboTwin-Platform/RoboTwin/blob/8187d5b6af58fd49596ff54b991b3eaefcaef338/script/eval_policy.py#L326-L331)，在每次 `take_action()` 后检测到 `eval_success` 为真即置 `succ = True` 并 `break` 结束整条回合。
   - **由此导致的结构性后果**：对照 `play_once()` 的动作顺序（抓瓶 → 垂直抬升 `z = +0.1` → 水平旋转 90° → 3 轮摇晃），任何策略只要在抬升过程中使瓶体 `z` 坐标首次跨过 `0.8 + self.table_z_bias`，回合即在该物理子步终止并记成功——**既不需要完成摇晃，也不需要进入水平姿态；反过来，即使策略本来会继续执行水平旋转和摇晃，评测循环也会在初始抬升途中将其截断，无法对后续阶段作任何检验。**

---

## 4. 构造状态与合成轨迹上的直接核验

附件脚本 [`evidence/verify_shake_bottle_eval.py`](evidence/verify_shake_bottle_eval.py) 不依赖 SAPIEN 或 NumPy，直接读取固定提交 `11702113eb` 的上游源码文件，通过 Python AST 提取并编译上游真实的 `shake_bottle.check_success` 与 `shake_bottle_horizontally.check_success` 字节码，在构造的物体位姿与合成轨迹上直接执行（完整输出见 [`evidence/verify_output.txt`](evidence/verify_output.txt)）。

### 4.1 构造位姿测试（非 SAPIEN 物理仿真）

| 构造状态 | 参数设定（单位：m） | `shake_bottle` | `shake_bottle_horizontally` |
| --- | --- | :---: | :---: |
| C1：初始生成参数高度、未移动 | `z=0.785`, `bias=0.0`, 夹爪全开 | `False` | `False` |
| C2：仅垂直抬升 2 cm、0 次摇晃、0° 倾角 | `z=0.805`, `bias=0.0`, 直立姿态 | **`True`** | **`True`** |
| C3：桌面降高随机化下纯垂直抬升 | `z=0.780`, `bias=-0.025`（阈值 0.775） | **`True`** | **`True`** |
| C4：倒置姿态、0 次摇晃、双爪全开 | `z=0.810`, `q=[0,1,0,0]`, 无接触 | **`True`** | **`True`** |
| C5：无抓持/半空弹起（双爪全开且无接触） | `z=0.850`, `bias=0.0`, 无接触 | **`True`** | **`True`** |
| C6：错用机械臂仅抬升（右侧瓶用左臂） | `x=+0.12`, `z=0.820`, 左臂抓持、0 次摇晃 | **`True`** | **`True`** |
| C7：水平放倒但仍贴近桌面 | `z=0.760`, 水平四元数 | `False` | `False` |
| C8：恰好等于阈值边界 | `z=0.800`, `bias=0.0` | `False` | `False` |

### 4.2 合成多阶段轨迹在子步早停规则下的截断位置

按 `shake_bottle_horizontally.play_once()` 的四阶段顺序构造 55 个离散子步（阶段 1 抓取 5 步 `z=0.785` → 阶段 2 线性垂直抬升 `+0.10 m` 共 10 步至 `0.885` → 阶段 3 绕 y 轴旋转 90° 共 10 步 → 阶段 4 三轮摇晃共 30 步），按 `take_action()` 逻辑逐子步调用提取出的上游 `check_success()`：

- **`shake_bottle`** 与 **`shake_bottle_horizontally`** 均在**第 7/55 子步**（即阶段 2 垂直抬升的第 2 子步，`z = 0.8050 m`）即返回 `True` 并触发 `eval_success = True` 终止；此时水平倾角为 **0.0°**，已进入的摇晃周期数为 **0/3**，阶段 3 与阶段 4 完全未执行。

---

## 5. 论文表 15 与官方榜单中的背景数据对照

以下数据仅作为背景上下文，用以说明这两项任务在已发布 50 任务评测结果中的占比与表现分布，**不代表对修正判据后真实成功率的估计**（全部数字可由 [`evidence/verify_shake_bottle_eval.py`](evidence/verify_shake_bottle_eval.py) 复算核对）：

1. **论文附录表 15（PMLR 306 第 20 页，5 种单任务基线策略）**：
   - 5 种策略在两项任务上的 Easy / Hard 成功率均显著高于各自的 50 任务均值：RDT 为 `74%/45%` 与 `84%/51%`（均值 `34.5%/13.7%`）；$\pi_0$ 为 `97%/60%` 与 `99%/51%`（均值 `46.4%/16.3%`）；ACT 为 `74%/10%` 与 `63%/4%`（均值 `29.7%/1.7%`）；DP 为 `65%/8%` 与 `59%/18%`（均值 `28.0%/0.6%`）；DP3 为 `98%/19%` 与 `100%/25%`（均值 `55.2%/5.0%`）。
   - 尤其在 **DP（Hard）** 一列，全部 50 项任务仅 4 项非零（`Click Alarmclock` 5%、`Turn Switch` 1%、`Shake Bottle` 8%、`Shake Bottle Horizontally` 18%，合计 32 个百分点，平均 0.64%，表列 0.6%），**两项摇瓶任务合计占 DP Hard 总得分的 26/32（81.25%）**。
2. **官方公开榜单（`robotwin_leaderboard.json` @ `293893a4`，截至 2026-12-02）**：
   - 共 39 条记录，其中 38 条包含完整 50 任务逐项分数（且 5 条 `sft` 基线与论文表 15 逐项一致）。
   - 跨全部 38 条记录计算各任务 Hard（`clean2random`）均值，**`Shake Bottle Horizontally`（72.68%，Easy 96.82% 排第 3）与 `Shake Bottle`（72.34%，Easy 96.89% 排第 2）分列全基准 50 项任务 Hard 成功率第 1 与第 2 位**（领先第 3 名 `Grab Roller` 的 67.50% 约 5 个百分点），且两项任务跨 38 个模型的均值差在 Easy 上仅 0.08 个百分点、在 Hard 上仅 0.34 个百分点。

---

## 6. 证据边界、替代解释与修正条件

### 证据能说明什么

- 在公开固定版本代码（`8187d5b6af` 至 `11702113eb` 及 `stable_2.0`、`Subtask_info`、`RLinf_support`）下，`shake_bottle` 与 `shake_bottle_horizontally` 的在线评测实际检验的是“瓶体坐标 `z` 是否在任一物理子步超过 `0.8 + table_z_bias`”，而非论文表 17、语言指令及专家脚本所定义的竖向/水平摇晃与正确机械臂操作。
- 由于 `take_action()` 在首个通过子步即早停并记为成功，该评测流程不仅允许纯抬升、错臂抬升或无抓持弹起通过，还会在策略刚完成初始抬升时终止回合，使水平旋转与摇晃动作在标准在线评测中无法得到检验。

### 证据不能说明什么（未做的实验）

- **未运行 SAPIEN 物理仿真与真实策略推理**：本稿未在 SAPIEN 中加载 `001_bottle` 网格资产测量 20 个模型变体静止于桌面时的精确 `p[2]`，也未运行任何已训练策略检查点。第 4 节全部样例为直接传入上游 `check_success()` 的构造状态与合成轨迹。
- **不能量化真实掉分幅度或断定榜单排位反转**：本稿仅指出两项任务当前分数的评测口径问题，未重算任何模型在补全摇晃/姿态/抓持判据后的成功率，也不能由此断定模型间相对排名一定会改变。
- **关于论文表 12（自动代码生成均为 0%）**：核查 [`code_gen/test_gen_code.py#L261-L290`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/code_gen/test_gen_code.py#L261-L290) 可知，表 12（第 17 页）测试的是 LLM 生成的 `play_once()` 代码在 `plan_success and check_success()` 下的执行通过率；两项任务在表 12 得 0% 反映的是生成脚本未能完成有效规划/抓抬或出现运行异常，并不意味着 `check_success()` 检验了摇晃动作。

### 可能的合理解释（设计由来）

- 在数据采集脚本 [`scripts/collect_data.py#L178-L180`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/scripts/collect_data.py#L178-L180) 与 [`#L287-L290`](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/scripts/collect_data.py#L287-L290) 中，`play_once()` 先按固定专家脚本完整执行抓瓶、抬升、水平旋转与 3 轮摇晃，结束后才一次性调用 `check_success()`。在这一开环采集场景下，`bottle_pose[2] > 0.8 + self.table_z_bias` 可能原本被用作“脚本结束后瓶子仍在空中未被摔回桌面”的轻量校验。但当同一 `check_success()` 被直接复用于 `Base_Task.take_action()` 的逐子步早停闭环策略评测时，便与任务定义发生实质偏离。

### 什么新证据会修正本判断

- 若作者公开说明并给出证据表明，论文表 15 与官方榜单在评测 `shake_bottle` / `shake_bottle_horizontally` 时实际运行了另一套独立的、检测姿态旋转与周期摇晃（且不在初始抬升阶段早停）的评测代码，本判断中涉及已发表分数的适用范围将需要相应修正。截至固定提交 `11702113eb`（2026-12-01），公开仓库中不存在此类替代判据。

---

## 7. 复现步骤与附件说明

本机验证环境：macOS，Python 3.9.6（仅使用标准库，无第三方依赖）。从固定提交检出上游文件后运行：

```bash
python3 evidence/verify_shake_bottle_eval.py \
  --robotwin-dir /path/to/RoboTwin \
  --leaderboard-json /path/to/robotwin_leaderboard.json \
  --paper-pdf /path/to/chen26j.pdf \
  --output evidence/verify_output.txt
```

附件清单（均为本次原创，不含个人信息、密钥、私信或第三方源代码/PDF/榜单原文件拷贝）：

- [`evidence/verify_shake_bottle_eval.py`](evidence/verify_shake_bottle_eval.py)：原创独立核验脚本，按本仓库现行 [MITNC-1.0（No Claude）](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 授权；对上游固定提交文件做 SHA-256 校验、AST 检查、提取执行上游 `check_success()` 并复算表 15 及官方榜单统计。
- [`evidence/verify_output.txt`](evidence/verify_output.txt)：脚本实际完整输出日志，按 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 授权。

所有第三方材料（`RoboTwin-Platform/RoboTwin`、`RoboTwin-Platform/doc`、`RoboTwin-Platform/RoboTwin-Platform.github.io` 及 `mlresearch/v306` 中的论文 PDF）均仅以固定提交链接引用，遵循原发布者许可。

---

## 8. AI 参与、独立性与操作者核对声明

- **AI 参与**：文献检索、阅读论文 PDF 与上游代码、查重、编写并运行 [`evidence/verify_shake_bottle_eval.py`](evidence/verify_shake_bottle_eval.py) 以及撰写本文稿，由 AI 助手 **Antigravity（Google DeepMind，基于 Gemini 模型）**辅助完成；过程中使用了本地 shell、Python 3.9.6 与 GitHub CLI（`gh`），未使用 Anthropic/Claude 工具或代码，未运行 SAPIEN 仿真或调用任何被评策略模型。
- **独立性与利益关系**：投稿人与 RoboTwin 2.0 作者团队、相关机构及 ICML 2026 无隶属、资助、合作或竞争利益冲突；未向第三方举报。本文仅为面向公开代码与论文口径的可核查技术记录，不构成学术不端认定或主观意图推断，亦不等同于维护者独立科学复核。
- **操作者公开前核对**：操作者已亲自核对拟公开的完整正文、附件清单、目标仓库与分支，明确确认同意公开，并同意原创 Markdown 与核验脚本按 [MITNC-1.0（No Claude）](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 授权、原创输出数据按 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 授权；AI 仅按操作者确认执行 Fork、建分支与发起 Draft PR，不自行合并或联系第三方。

---

## 9. 希望作者与维护者核查的问题

1. 论文表 15（PMLR 306 第 20 页）与官方榜单中 `Shake Bottle`、`Shake Bottle Horizontally` 的成绩，是否均由当前公开的 `bottle_pose[2] > 0.8 + self.table_z_bias` 判据配合 `Base_Task.take_action()` 逐子步早停测得？
2. 若确系复用数据采集判据导致，团队是否计划在后续基准版本中为两项任务补充摇晃往复轨迹、水平姿态与抓持/机械臂一致性校验，并避免在初始抬升阶段即提前终止回合？
