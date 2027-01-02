# 新主张 · https://proceedings.mlr.press/v270/ke25a.html

## 一句话标题

3D Diffuser Actor 评测代码上限 1,140 步，为声称 360 步的 3.17 倍

## 一分钟读懂

这项研究让机械臂按文字指令在仿真基准 CALVIN 中连续完成 5 个任务。论文称每段动作平均 6 步、最多预测 60 次，合计 360 步，与基线对齐。但公开脚本将每段轨迹强制插值为固定 20 位姿（去起点后固定 19 步），直接运行原代码实测单任务最多执行 1,140 步（60×19），是标准 360 步的 3.17 倍。独立复评 CALVIN-MAX 限到 360 步后，均分降至 1.93（表 4 为 3.35，v1 为 3.27）；本稿未重跑仿真或重训。

## 原说法

CoRL 2024 正式版第 4.2 节（PMLR 270，第 7 页）称：在 CALVIN 评测中，3D Diffuser Actor 每个子任务最多连续预测 60 条轨迹，每条轨迹平均长 6 个动作，以此确保与先前最多预测 360 个动作的方法公平对比；表 4 据此报告平均连续完成 3.35 个任务，位列第一。

## 动手核对

查提交 4faf00bd 三处参数：1）CALVIN 脚本设 interpolation_length=20；2）evaluate_model.py 按 length-1 构造轨迹掩码，算出每次推理固定输出几步；3）evaluate_policy.py 设 EP_LEN=60、EXECUTE_LEN=20 且无总步数截断。将外层次数乘单次步数，再与官方 CALVIN 360 步对比。

## 核对结果

实测运行原版插值类：原始 3、6 或 12 帧均重采为 20 位姿，切片后固定 19 步。实测运行原版评估循环单任务最多调用 env.step 1,140 次（60×19），是官方 CALVIN 360 步的 3.17 倍，第 361–1,140 步完成均判成功。外部 CALVIN-MAX 复评中，公开权重限 360 步均分降至 1.93。

## 证据边界

可能解释：1）约 6 帧原始段插值成 19 步后单步位移更小，作者或许按原始段长而非仿真步数估算；2）若正式 3 种子实验曾改用更短插值长度，公开仓库无记录。局限：本稿直接实测了原评估循环与插值代码，未重跑 PyBullet 仿真或按 6 步重训模型；仅能确认公开代码上限 1,140 步与原文 360 步不符，不能断言重训后必然落后或推论造假。

## 来源定位

https://proceedings.mlr.press/v270/ke25a.html CoRL 2024 第 7 页 §4.2、表 4；https://github.com/nickgkan/3d_diffuser_actor/blob/4faf00bdf89a3b3d07e266a59a28f9fbd02c7844/online_evaluation_calvin/evaluate_policy.py#L35-L37 评估；https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/evaluation/evaluate_policy.py#L38 基线；https://arxiv.org/abs/2611.31868v1 表 S6。

## 调查记录

### 1. 核查对象、版本与可检验主张

- **论文与正式版本**：Tsung-Wei Ke, Nikolaos Gkanatsios, Katerina Fragkiadaki, *3D Diffuser Actor: Policy Diffusion with 3D Scene Representations*，CoRL 2024 正式会议录 [PMLR 270:1949–1974 (2025)](https://proceedings.mlr.press/v270/ke25a.html)（PDF 存档：[ke25a.pdf](https://raw.githubusercontent.com/mlresearch/v270/main/assets/ke25a/ke25a.pdf)，26 页）；同时核对预印本 [arXiv:2402.10885v1](https://arxiv.org/abs/2402.10885v1)（2024-02-16，19 页）与 [arXiv:2402.10885v3](https://arxiv.org/abs/2402.10885v3)（2024-07-25，27 页）。核查日期：2027-01-01。
- **固定代码提交**：
  - 3D Diffuser Actor 官方仓库：[nickgkan/3d_diffuser_actor](https://github.com/nickgkan/3d_diffuser_actor) 最新提交 `4faf00bdf89a3b3d07e266a59a28f9fbd02c7844`（2024-08-17），并回溯核对最早公开提交 `3c3a2b3277`（2024-02-14，早于 arXiv v1 提交两天）。
  - CALVIN 官方基准仓库：[mees/calvin](https://github.com/mees/calvin) 提交 `fa03f01f19c65920e18cf37398a9ce859274af76` 与仿真器 [mees/calvin_env](https://github.com/mees/calvin_env) 提交 `797142c588c21e76717268b7b430958dbd13bf48`。
  - 表 4 同场基线核对：[RoboFlamingo](https://github.com/RoboFlamingo/RoboFlamingo) 提交 `1475a07d043a62bb07ab11abfc71115bb72e2a16`、[HULC](https://github.com/lukashermann/hulc) 提交 `7fdb09f5f1ff831ec8df29cfc61a41db573e9a06`。
  - 外部独立实证复评文献：Sajjad Pakdamansavoji 等，*CALVIN-MAX: When Does a Mid-Execution Change Hurt a Robot Policy?*，[arXiv:2611.31868v1](https://arxiv.org/abs/2611.31868v1)（2026-11-24），正文表 2（第 7 页）、附录 D.2（第 21 页）与表 S6（第 22 页）。
- **论文可证伪主张**：
  - CoRL 2024 正式版第 4.2 节（第 7 页）写道：每个子任务最多连续预测 60 条轨迹，且「每条轨迹平均长 6 个动作」，理由是「确保与先前最多预测 360 个动作的方法公平对比（`[70, 45, 72]` 即 HULC、SuSIE、RoboFlamingo）」。表 4（第 8 页）据此报告 3D Diffuser Actor 在 CALVIN ABC→D 零样本长程任务上平均连续完成任务数 `Avg. Len = 3.35±0.04`（arXiv v1 60 keyposes 为 `3.27`），高于 GR-1（`3.06`）、SuSIE（`2.69`）、RoboFlamingo（`2.48`）、HULC（`0.67`）、MCIL（`0.31`）。
  - 另见第 3 节（第 5 页）仅笼统提及「将每段轨迹重采样为相同长度 T」，全文与表 8（第 25 页超参数表，仅写 `maximal # of keyposes = 60`）均未披露 T = 20（每次输出 19 步）。arXiv v3 第 9 页 Runtime 一段甚至继续按「执行 6、6、4 个末端位姿」折算控制频率。
- **预先设定的推翻条件**：若公开脚本默认 `interpolation_length <= 7`（单次 ≤ 6 步），或 `evaluate_policy.py` / `calvin_env.step()` 内部存在总步数到达 360 时强制终止的逻辑，则本质疑被推翻。

### 2. 步数推导与公开代码执行路径追踪

设单子任务外层最多推理 `EP_LEN` 次，每次推理返回长度为 `L` 的动作序列，内层每次最多执行 `EXECUTE_LEN` 步，且无跨推理循环的全局步数截断。当任务未提前成功时，仿真器单子任务总调用次数为：

```text
max_env_steps = EP_LEN * min(L, EXECUTE_LEN)
```

在 `nickgkan/3d_diffuser_actor@4faf00bdf89a3b3d07e266a59a28f9fbd02c7844` 中逐环核对实际生效路径：

1. **官方训练与评测入口脚本均固定 `interpolation_length = 20`**：
   - 评测脚本 [scripts/test_trajectory_calvin.sh#L8-L9](https://github.com/nickgkan/3d_diffuser_actor/blob/4faf00bdf89a3b3d07e266a59a28f9fbd02c7844/scripts/test_trajectory_calvin.sh#L8-L9)（及第 43 行 `--interpolation_length`）与训练脚本 [scripts/train_trajectory_calvin.sh#L8-L9](https://github.com/nickgkan/3d_diffuser_actor/blob/4faf00bdf89a3b3d07e266a59a28f9fbd02c7844/scripts/train_trajectory_calvin.sh#L8-L9)、[scripts/train_trajectory_calvin_nohistory.sh#L8-L9](https://github.com/nickgkan/3d_diffuser_actor/blob/4faf00bdf89a3b3d07e266a59a28f9fbd02c7844/scripts/train_trajectory_calvin_nohistory.sh#L8-L9) 全部硬编码 `dense_interpolation=1`、`interpolation_length=20`。
2. **数据加载强制等长重采样，而非保留原始变长约 6 帧**：
   - [data_preprocessing/package_calvin.py#L108-L121](https://github.com/nickgkan/3d_diffuser_actor/blob/4faf00bdf89a3b3d07e266a59a28f9fbd02c7844/data_preprocessing/package_calvin.py#L108-L121) 提取的原始关键帧片段为变长（原始演示约 60 帧 / 10 个关键帧，每段平均约 6 帧）。
   - 但 [datasets/dataset_calvin.py#L51-L56](https://github.com/nickgkan/3d_diffuser_actor/blob/4faf00bdf89a3b3d07e266a59a28f9fbd02c7844/datasets/dataset_calvin.py#L51-L56) 与第 183–185 行强制断言 `assert dense_interpolation` 并调用 [datasets/utils.py#L99-L130](https://github.com/nickgkan/3d_diffuser_actor/blob/4faf00bdf89a3b3d07e266a59a28f9fbd02c7844/datasets/utils.py#L99-L130) 的 `TrajectoryInterpolator`，用 `np.linspace(0, 1, 20)`（三次样条 `CubicSpline` + 线性 `interp1d`）将**每一段任意长度的轨迹**重采样为固定 20 个位姿。
   - 随后 [main_trajectory.py#L177](https://github.com/nickgkan/3d_diffuser_actor/blob/4faf00bdf89a3b3d07e266a59a28f9fbd02c7844/main_trajectory.py#L177) 执行 `sample["trajectory"] = sample["trajectory"][:, 1:]`，去掉起始当前位姿，使模型固定学习预测 **19 步**未来动作。
3. **在线推理固定输出 19 步动作**：
   - [online_evaluation_calvin/evaluate_model.py#L149-L154](https://github.com/nickgkan/3d_diffuser_actor/blob/4faf00bdf89a3b3d07e266a59a28f9fbd02c7844/online_evaluation_calvin/evaluate_model.py#L149-L154) 在每次 `DiffusionModel.step()` 构造 `trajectory_mask = torch.full([1, self.args.interpolation_length - 1], False)`（长度恒为 `20 - 1 = 19`），[diffuser_actor/trajectory_optimization/diffuser_actor.py#L211-L212](https://github.com/nickgkan/3d_diffuser_actor/blob/4faf00bdf89a3b3d07e266a59a28f9fbd02c7844/diffuser_actor/trajectory_optimization/diffuser_actor.py#L211-L212) 据此生成形状恒为 `(1, 19, 7)` 的输出轨迹，不存在变长截断。
4. **评估双重循环无全局 360 步上限，且 `calvin_env.step()` 永不自动截断**：
   - [online_evaluation_calvin/evaluate_policy.py#L35-L37](https://github.com/nickgkan/3d_diffuser_actor/blob/4faf00bdf89a3b3d07e266a59a28f9fbd02c7844/online_evaluation_calvin/evaluate_policy.py#L35-L37) 设 `EP_LEN = 60`、`EXECUTE_LEN = 20`，第 220–250 行外层循环 60 次，内层执行 `for act_ind in range(min(trajectory.shape[1], EXECUTE_LEN)):` 逐拍调用 `env.step(curr_action)` 并检查任务完成，全程无总步数计数器。
   - [online_evaluation_calvin/evaluate_utils.py#L156-L173](https://github.com/nickgkan/3d_diffuser_actor/blob/4faf00bdf89a3b3d07e266a59a28f9fbd02c7844/online_evaluation_calvin/evaluate_utils.py#L156-L173) 直接实例化原版 `calvin_env` 的 `PlayTableSimEnv`，未改动物理子步数 `action_repeat`。核查 [mees/calvin_env/calvin_env/envs/play_table_env.py#L222-L243](https://github.com/mees/calvin_env/blob/797142c588c21e76717268b7b430958dbd13bf48/calvin_env/envs/play_table_env.py#L222-L243) 可见 `step(action)` 每次推进真实物理仿真并恒返回 `return obs, 0, False, info`（不含任何内部步数上限）。
   - 因此单子任务最大仿真步数为 ==`60 × min(19, 20) = 1,140` 步==，是官方 CALVIN 上限 `360` 步的 `19/6 ≈ 3.17` 倍。
5. **全提交历史一致**：回查仓库最早提交 `3c3a2b3277`（2024-02-14，早于 arXiv v1），`EP_LEN = 60`、`EXECUTE_LEN = 20`、`dense_interpolation=1`、`interpolation_length=20` 与现行 HEAD `4faf00bd` 完全一致。
6. **基线与附录对照**：
   - 官方 [mees/calvin/calvin_models/calvin_agent/evaluation/evaluate_policy.py#L38](https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/evaluation/evaluate_policy.py#L38) 及第 160–162 行：`EP_LEN = 360`，每轮 1 次 `env.step()`，封顶 360 步。
   - HULC [hulc/evaluation/evaluate_policy.py#L7](https://github.com/lukashermann/hulc/blob/7fdb09f5f1ff831ec8df29cfc61a41db573e9a06/hulc/evaluation/evaluate_policy.py#L7) 直接导入 `calvin_agent.evaluation.evaluate_policy`。
   - RoboFlamingo [robot_flamingo/eval/eval_utils.py#L45](https://github.com/RoboFlamingo/RoboFlamingo/blob/1475a07d043a62bb07ab11abfc71115bb72e2a16/robot_flamingo/eval/eval_utils.py#L45) 及第 536、552 行：`EP_LEN = 360`，封顶 360 步。
   - 值得对照的是，CoRL 2024 附录 A.5.1（第 19 页）在描述重训基线 3D Diffusion Policy（DP3）时明确写出了乘积：「执行 3 步动作、允许预测 360 次，产生最大 1,080 步时间视界」；却未在正文对 3D Diffuser Actor 自身因 `interpolation_length = 20` 导致的 `60 × 19 = 1,140` 步作同类核算。

### 3. 确定性实测：正常对照与最小反例

为区分静态读码与实际代码运行，编写确定性脚本 [verify_3da_calvin_budget.py](evidence/verify_3da_calvin_budget.py)（提供纯 Python 标准库离线模式与原代码实测模式），校验上述 9 个固定提交文件的 SHA-256 哈希后，直接导入并执行**未经修改的** `3d_diffuser_actor@4faf00bd` 与 `mees/calvin@fa03f01f` 的 `rollout()` 函数，以及 `datasets/utils.py` 的 `TrajectoryInterpolator`（仅对未安装的 `pybullet`/`torch`/`hydra`/`scipy` 等外部库注入内存桩）。完整两次运行的逐字节一致报告见 [verification_report.json](evidence/verification_report.json)。

**表 A：`TrajectoryInterpolator(use=True, interpolation_length=20)` 原代码实测**

| 原始片段长度（帧） | 重采样后形状 | `[:, 1:]` 切片后动作步数 | 说明 |
| --- | --- | ---: | --- |
| 3 | `(20, 8)` | [[橙\|19]] | 无论原始片段长短均定长 19 步 |
| 6 | `(20, 8)` | [[橙\|19]] | 与论文「平均 6 步」示例直接对照 |
| 12 | `(20, 8)` | [[橙\|19]] | 长片段同样定长 19 步 |

**表 B：原版 `rollout()` 最小正常对照与反例实测（单子任务）**

| 探针场景（任务在第 k 步完成） | 官方 `mees/calvin` 实测 | 3DA 对照组 `interp=7`（6 步/次）实测 | 3DA 公开默认 `interp=20`（19 步/次）实测 | 判定是否分歧 |
| --- | --- | --- | --- | --- |
| 永不完成（测最大上限） | 失败（360 步，360 次推理） | [[蓝\|失败（360 步，60 次推理）]] | [[橙\|失败（1,140 步，60 次推理）]] | 步数上限差 3.17 倍 |
| `k = 360`（标准边界内） | 成功（360 步） | 成功（360 步） | 成功（360 步，19 次推理） | 一致 |
| `k = 361`（最小反例） | 失败（360 步） | 失败（360 步） | [[橙\|成功（361 步，19 次推理）]] | **分歧** |
| `k = 500` | 失败（360 步） | 失败（360 步） | [[橙\|成功（500 步，27 次推理）]] | **分歧** |
| `k = 1,140`（3DA 上限） | 失败（360 步） | 失败（360 步） | [[橙\|成功（1,140 步，60 次推理）]] | **分歧** |
| `k = 1,141`（检验 1,140 vs 1,200） | 失败（360 步） | 失败（360 步） | 失败（1,140 步，60 次推理） | 一致（证伪 1,200 步） |

离线模式同时验证：若在 `interpolation_length = 20` 条件下额外增加 360 步全局硬截断，则循环会在第 19 次推理的第 18 步（`18×19 + 18 = 360`）准确停止。

### 4. 如何复核

1. **离线纯 Python 3 标准库复核（零外部依赖，无需下载仓库）**：
   ```bash
   python3 submissions/3da-calvin-step-budget/evidence/verify_3da_calvin_budget.py
   ```
2. **固定提交原代码实测复核（仅需 `numpy`；若本机已装 `scipy` 自动调用原生 `CubicSpline`）**：
   ```bash
   git clone https://github.com/nickgkan/3d_diffuser_actor.git /tmp/3da_repo
   git -C /tmp/3da_repo checkout --detach 4faf00bdf89a3b3d07e266a59a28f9fbd02c7844
   curl -fsSL https://raw.githubusercontent.com/mees/calvin/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/evaluation/evaluate_policy.py -o /tmp/calvin_evaluate_policy.py
   python3 submissions/3da-calvin-step-budget/evidence/verify_3da_calvin_budget.py \
     --repo-3da /tmp/3da_repo \
     --calvin-eval /tmp/calvin_evaluate_policy.py \
     --output-json /tmp/reproduced_3da_report.json
   ```

### 5. 外部独立实证印证（CALVIN-MAX）与精确细节辨析

本稿未在 GPU 物理仿真环境中重跑 1,000 条 PyBullet 链，但近期独立工作 [CALVIN-MAX (arXiv:2611.31868v1)](https://arxiv.org/abs/2611.31868v1) 在正文表 2（第 7 页）、附录 D.2（第 21 页）及表 S6（第 22 页）报告了对作者公开发布的 3D Diffuser Actor 权重（`H=19, Q=19`）与同场基线的统一 360 步 ABC→D 1,000 链复评：

| 模型（均使用公开权重） | CoRL 2024 表 4 发表值 | CALVIN-MAX 统一 360 步实测（1,000 链） | 公开评估原步数上限 |
| --- | ---: | ---: | ---: |
| RoboFlamingo | 2.48 | 2.481 | 360 |
| GR-1 | 3.06 | 3.204 | 360 |
| 3D Diffuser Actor | 3.35±0.04（v1: 3.27） | [[橙\|1.928（1.93）]] | 1,140（本文实测代码定值） |

两点细节需准确区分：
1. **公开权重版本**：上游仓库 README 共发布两份 CALVIN 权重——`test_trajectory_calvin.sh` 默认加载的 `diffuser_actor_calvin.pth`（`num_history=3`，对应 arXiv v1 单种子发表值 `3.27`，亦即 CALVIN-MAX 表 S6 所列的 `Published = 3.27‡`）以及 2024-08-16 新增的 `diffuser_actor_calvin_nohistory.pth`（`num_history=1`；CoRL 2024 表 4 报告 3 种子均值 `3.35±0.04`）。两套脚本均硬编码 `interpolation_length=20`（`H=19, Q=19`）。
2. **`1,140` 步与 `(1200)` 步的来源差异**：CALVIN-MAX 采用按环境总步数封顶的统一适配器，在前 100 条链诊断中按 `EP_LEN × EXECUTE_LEN = 60 × 20 = 1,200` 步上限复测该权重得 `3.62`（标准误约 `0.15`，并注明 100 链不能归因全部差距），因此在表 S6 括号内记为 `(1200)`；而作者原仓库未经修改的 `evaluate_policy.py` 按外层 `EP_LEN = 60` 次推理封顶，每次 `evaluate_model.py#L149-L154` 固定产出 `interpolation_length - 1 = 19` 步，**原版评估代码的精确步数上限是 `60 × 19 = 1,140` 步**（第 1,141 步无法触发）。

### 6. 反向验证、替代解释与结论边界

- **最强替代解释 1（插值密度与单步物理位移）**：[[绿|原始约 6 帧片段被重采样为 19 步后，单步末端位移幅度缩小至约 6/19。]] 因此作者在正文写作「平均每条轨迹 6 个动作」时，可能误把原始关键帧片段长度等同于仿真器执行步数。但仿真层面每次 `env.step()` 仍执行完整的 PyBullet 物理步进与任务成功检测，且外部统一 360 步复评已显示公开权重实际高度依赖超过 360 步的交互预算。
- **最强替代解释 2（未公开的重训或历史配置）**：本稿无法排除作者在 CoRL 2024 三次随机种子实验中使用过未推送到公开仓库的短插值参数；但公开仓库从最早提交 `3c3a2b3277`（2024-02-14）至最新提交 `4faf00bd`（2024-08-17）全程为 `interpolation_length = 20`，且作者发布的官方预训练权重即为 `H=19, Q=19`。
- **已查更正与讨论**：核查 `nickgkan/3d_diffuser_actor` 全部公开 Issues、PR 及提交历史，截至 2027-01-01 未发现关于 `EP_LEN`、`EXECUTE_LEN`、`interpolation_length=20` 导致 1,140 步上限的勘误或修复提交。
- **明确未做项与边界**：本稿未重跑 PyBullet 全量物理仿真，也未将 3D Diffuser Actor 以 `interpolation_length = 7`（单次 6 步）从头重训后再在 360 步下评测；因此本稿**不**主张「该架构在重训为 6 步块后于 360 步下必然落后于基线」，更**不**作造假或主观动机推定。

### 7. 附件清单（来源、用途、许可与脱敏）

1. [evidence/verify_3da_calvin_budget.py](evidence/verify_3da_calvin_budget.py)：投稿人原创确定性核验脚本（支持纯 Python 3 标准库离线运行及传入本地克隆仓库直接运行原版 `rollout()` 与 `TrajectoryInterpolator`）；按 [MITNC-1.0（No Claude）](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 授权公开，不含本机路径或密钥。
2. [evidence/verification_report.json](evidence/verification_report.json)：上述脚本两次运行逐字节一致的输出报告（记录全部 9 个上游文件 SHA-256 摘要、参数解析结果及对照/反例实测矩阵）；原创数据按 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 授权公开，已复查不含本机路径与个人信息。
3. [evidence/calvin_step_budget_mismatch.png](evidence/calvin_step_budget_mismatch.png)：投稿人自绘对照图（图 A 为代码链路，图 B 为本稿实测最大步数上限对照，图 C 援引外部独立复评 CALVIN-MAX 表 S6 公开数字）；原创图表按 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) / [MITNC-1.0（No Claude）](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 授权公开，已移除全部 PNG 文本元数据块（仅保留 `IHDR`/`IDAT`/`IEND`）。

### 8. AI 参与及利益关系说明

- **AI 参与**：本调查由 AI 助手（Antigravity）辅助完成文献检索、PDF 文本与公开仓库代码链路追踪、确定性实测脚本编写、原创图表绘制及本地 GenUI 互动卡校验；正文、摘抄、附件与复制文案交操作者核对确认。
- **利益关系**：待操作者在确认声明中如实填写。

## 证据摘抄

### 原文 · 文本
来源 https://raw.githubusercontent.com/mlresearch/v270/main/assets/ke25a/ke25a.pdf
定位 CoRL 2024 正式版（PMLR 270:1949-1974，2025），第 4.2 节第 7 页倒数第二段
批注 论文正文把最多 60 次推理折算为 360 个动作，作为与先前 360 步基线公平比较的直接依据。
~~~
For evaluation, for each task, our model predicts at most 60 trajectories in sequence, one after the other (it conducts 60 inferences per task). ⟦Each trajectory is on average 6 action long. We did this to ensure a fair comparison to prior works that predict a maximum of 360 actions in total per task [70, 45, 72].⟧
~~~

### 对照 · 代码
来源 https://github.com/nickgkan/3d_diffuser_actor/blob/4faf00bdf89a3b3d07e266a59a28f9fbd02c7844/online_evaluation_calvin/evaluate_policy.py#L35-L37
定位 nickgkan/3d_diffuser_actor · 提交 4faf00bd · evaluate_policy.py 第 35–37 与 220–237 行
批注 外层循环 60 次，内层按轨迹长度与 EXECUTE_LEN=20 的较小值连续调用 env.step，全程未设 360 步总上限。
~~~
EP_LEN = 60
NUM_SEQUENCES = 1000
EXECUTE_LEN = 20
# ... L220-L237 ...
    pbar = tqdm(range(EP_LEN))
    for step in pbar:
        # ...
        with torch.cuda.amp.autocast():
            trajectory = model.step(obs, lang_embeddings)
        ⟦for act_ind in range(min(trajectory.shape[1], EXECUTE_LEN)):⟧
            # ...
            obs, _, _, current_info = env.step(curr_action)
~~~

### 差异 · 代码
来源 https://github.com/nickgkan/3d_diffuser_actor/blob/4faf00bdf89a3b3d07e266a59a28f9fbd02c7844/online_evaluation_calvin/evaluate_model.py#L149-L154
定位 nickgkan/3d_diffuser_actor · 提交 4faf00bd · evaluate_model.py 第 149–154 行（脚本均设 interpolation_length=20）
批注 官方 CALVIN 脚本均设 interpolation_length=20，每次推理固定返回 19 步而非变长平均 6 步；60×19=1,140 步。
~~~
        # Organize inputs
        trajectory_mask = torch.full(
            ⟦[1, self.args.interpolation_length - 1]⟧, False
        ).to(device)
        fake_trajectory = torch.full(
            [1, self.args.interpolation_length - 1, self.args.action_dim], 0
        ).to(device)
~~~

### 澄清 · 代码
来源 https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/evaluation/evaluate_policy.py#L38
定位 mees/calvin · 提交 fa03f01f · evaluate_policy.py 第 38 与 160–162 行
批注 官方 CALVIN 评估每轮循环仅调用一次 env.step，单子任务严格封顶 360 步（HULC、RoboFlamingo 同口径）。
~~~
⟦EP_LEN = 360⟧
NUM_SEQUENCES = 1000
# ... L160-L162 ...
    for step in range(EP_LEN):
        action = model.step(obs, lang_annotation)
        obs, _, _, current_info = env.step(action)
~~~

### 差异 · 图片
来源 https://github.com/nickgkan/3d_diffuser_actor/blob/4faf00bdf89a3b3d07e266a59a28f9fbd02c7844/online_evaluation_calvin/evaluate_policy.py#L35-L37
定位 投稿人据提交 4faf00bd 与 fa03f01f 实测绘制 · 图 B 单子任务最大仿真步数上限对照
批注 框内红柱为 3DA 公开代码实测上限 1,140 步（60×19），达官方 CALVIN 与原文声称 360 步的 3.17 倍；对照组 interp=7 为 360 步。
配图 evidence/calvin_step_budget_mismatch.png
选区 3.0 39.8 51.0 54.4

## 互动配图

![全程显示 · 3D Diffuser Actor 代码执行链路、单子任务最大仿真步数上限实测对照及外部独立复评 CALVIN-MAX 成绩变化。投稿人据公开提交 4faf00bd、fa03f01f 及 arXiv:2611.31868v1 自绘，CC BY 4.0 / MITNC-1.0 允许公开。](evidence/calvin_step_budget_mismatch.png)
