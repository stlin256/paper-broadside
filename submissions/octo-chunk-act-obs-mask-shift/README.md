# 新主张 · https://arxiv.org/abs/2405.12213v2

## 一句话标题

Octo 官方数据管线括号写错，多放行两步目标后动作进入训练损失

## 一分钟读懂

Octo 是通用机器人操作策略，会看最近 2 帧画面并一次预测未来 4 步动作。为了避免模型学到“到达目标后还在乱动”或“末尾补齐的重复动作”，官方代码写了掩码函数把目标时刻及之后的动作屏蔽掉。但该函数把减 (window_size - 1) 错写成减 (window_size + 1)，导致算出的剩余步数永远多 2。这是官方代码与其自身注释契约不一致：它会影响预训练与微调的损失屏蔽，但尚不能证明真机成功率受到多大影响。

## 原说法

论文 arXiv:2405.12213v2（III-C/III-D）说明用 2 帧历史、4 步动作块和均匀事后目标重标注，但未写掩码闭式公式。官方 traj_transforms.py 第 72、89 行注释称要屏蔽超过目标或末尾的动作，第 34–36 行定义观测时刻为 t - window_size + 1 + w。

## 动手核对

取 window_size=2, action_horizon=4, traj_len=10, goal=9, w=1, h=0（终点 t=9）。请先手算：按观测时刻得 9-(9-(2-1)+1+0)；按第 85 行代码得 9-(9-(2+1)+1+0)。再看各自是否 <=0（应屏蔽）。可对比正常对照 t=5, goal=9。

## 核对结果

静态推断+离线复算（未跑 TF/JAX）：对照 t=5,goal=9,w=1 双方均全 True。仅改 t=9，w=1 剩余步数应为 [0,-1,-2,-3]（全屏蔽），代码却得 [2,1,0,-1]，放行 2 个重复动作。若 a_8 误差 1、a_9 误差 9，均值由 1.0000 变为 7.4000。

## 证据边界

系官方代码与注释契约偏差，论文无掩码公式；仅做静态追踪和纯 Python 复算，未运行 TF/JAX。比例分母为全部非观测填充槽位（含合法应屏蔽槽位）。未在 OXE 重训，下游成功率与排名影响未知（keep_image_prob=0.5）。v1.5 修复的注意力掩码 off-by-one（README:155）系另一问题。不构成造假指控。

## 来源定位

https://arxiv.org/abs/2405.12213v2 v2（2024-05-26）III-C/III-D；https://github.com/octo-models/octo/blob/241fb3514b7c40957a86d869fecb7c7fc353f540/octo/data/traj_transforms.py#L34-L97 提交 241fb3514b7c40957a86d869fecb7c7fc353f540 chunk_act_obs（缺陷 L85）；调用链见同提交 dataset.py:116-142,358、scripts/train.py:227-233、scripts/finetune.py:275-281、action_heads.py:58-59,515-525。

## 调查记录

### 论文与代码版本

- 论文：`Octo: An Open-Source Generalist Robot Policy`（`arXiv:2405.12213v2`，2024-05-26；访问日期 2026-12-30）。Sec. III-C/III-D（`sections/03_approach.tex:55-72`）说明使用 2 帧观测历史、动作块预测、均匀事后目标重标注与扩散损失，但未给出 `task_completed` 或 `action_pad_mask` 的显式数学公式。因此本案定性为**官方代码与内部注释契约不一致**。
- 代码仓库：`https://github.com/octo-models/octo`，固定提交 `241fb3514b7c40957a86d869fecb7c7fc353f540`（2024-07-30，已包含 v1.5 修复）。

### 公式推导与实际调用链

1. `octo/data/dataset.py:358` 定义 0 起始时间步 `new_obs["timestep"] = tf.range(traj_len)`。
2. `octo/data/dataset.py:116-142` 依次调用 `goal_relabeling` → `task_augmentation` → `traj_transforms.chunk_act_obs(window_size, action_horizon)`（`subsample` 在 `chunk_act_obs` 之后运行，不会修正掩码）。
3. `octo/data/utils/goal_relabeling.py:20-37`（`uniform`）在 `[t, traj_len - 1]` 中均匀采样 `goal_idxs` 并把 `observation["timestep"]` 复制进 `task["timestep"]`。
4. `octo/data/utils/task_augmentation.py:143-147`（被 `delete_and_rephrase` 调用）在丢弃目标图像时把 `task["timestep"]` 覆盖为 `traj_len - 1`；`scripts/configs/config.py:111,126` 默认 `keep_image_prob=0.5` 与 `goal_relabeling_strategy="uniform"`。
5. `scripts/configs/octo_pretrain_config.py:58,110,123` 设置活跃预训练配置：`window_size=2`、`action_horizon=4`、`DiffusionActionHead`。
6. `octo/data/traj_transforms.py:34-40` 定义观测历史索引 `history_indices = tf.range(traj_len)[:, None] + tf.range(-window_size + 1, 1)`，即对 `(t, w)` 有 `obs_idx = t - (window_size - 1) + w`。
7. `octo/data/traj_transforms.py:50-58,68-70` 构建动作块索引并截断到 `traj_len - 1`，再按 `history_indices` 聚集。因此未截断的动作时刻应为：
   `t_act(t, w, h) = t - (window_size - 1) + w + h = t - window_size + 1 + w + h`。
8. `octo/data/traj_transforms.py:72-97` 的注释写明 *"marking which actions are past the goal timestep (or final timestep if no goal)"*（第 72 行）与 *"mark actions past the goal timestep as padding"*（第 89 行），但第 84–87 行写为：
   `relative_goal_timestep = goal_timestep[:, None, None] - (t - (window_size + 1) + w + h)`
   `traj["observation"]["task_completed"] = relative_goal_timestep <= 0`
   因为 `t - (window_size + 1) = (t - (window_size - 1)) - 2`，所以算出的 `relative_goal_timestep` 恒比真实值 `goal_timestep - t_act` **大 2**，导致 `task_completed` 晚 2 步触发，从而在 `action_pad_mask`（第 90–97 行）中多放行 2 个目标后或末尾重复动作。
9. `scripts/train.py:227-233` 与 `scripts/finetune.py:275-281` 均把 `batch["action_pad_mask"]` 直接传入 `bound_module.heads["action"].loss(...)`；`octo/model/components/action_heads.py:58-59,515-525` 将其与 `timestep_pad_mask` 取交集后送入 `masked_mean` 参与扩散损失的分子和分母计算。

### 正常对照与最小反例

以下均为纯 Python 3 离线复算（`evidence/verify_octo_task_completed.py`，未执行 TF/JAX）：

- **正常对照**（`window_size=2, action_horizon=4, traj_len=10, t=5, goal=9`）：
  - `w=0 (obs=4)`：截断动作索引 `[4, 5, 6, 7]`，`rel_goal` 预期 `[5, 4, 3, 2]` vs 代码 `[7, 6, 5, 4]` → 掩码均为 `[True, True, True, True]`。
  - `w=1 (obs=5)`：截断动作索引 `[5, 6, 7, 8]`，`rel_goal` 预期 `[4, 3, 2, 1]` vs 代码 `[6, 5, 4, 3]` → 掩码均为 `[True, True, True, True]`。
- **最小反例**（仅将 `t` 从 `5` 改为 `9`，`goal=9`）：
  - `w=0 (obs=8)`：截断动作索引 `[8, 9, 9, 9]`，`rel_goal` 预期 `[1, 0, -1, -2]` vs 代码 `[3, 2, 1, 0]` → 掩码预期 `[True, False, False, False]` vs 代码 `[True, True, True, False]`。
  - `w=1 (obs=9)`：截断动作索引 `[9, 9, 9, 9]`，`rel_goal` 预期 `[0, -1, -2, -3]` vs 代码 `[2, 1, 0, -1]` → 掩码预期 `[False, False, False, False]` vs 代码 `[True, True, False, False]`。
  - **损失影响示意**（假设真实动作 `a_8` 误差为 `1.0`、重复的末尾动作 `a_9` 误差为 `9.0`，合并 `w=0, 1` 共 8 个动作槽）：预期有效槽 `1/8`，`masked_mean = 1.0000`；代码实际有效槽 `5/8`，`masked_mean = 7.4000`。
- **轨迹中段事后目标反例**（`t=5, goal=5`）：`w=1 (obs=5)` 掩码预期 `[False, False, False, False]` vs 代码 `[True, True, False, False]`。
- **单步边界检验**（`window_size=1, action_horizon=1, t=5, goal=5`）：`rel_goal` 预期 `[0]`（`False`）vs 代码 `[2]`（`True`）。
- **不同轨迹长度下被错误放行的非观测填充动作槽位比例**（`window_size=2, action_horizon=4`，分母为全部 `obs_valid=True` 槽位，含合法应屏蔽的目标后槽位）：
  - `L=10`：仅语言 `12/76 (15.79%)` 全窗口、`7/40 (17.50%)` 当前帧 `w=1`；均匀事后目标 `24.31/76 (31.99%)` 全窗口、`13.67/40 (34.17%)` `w=1`；`34/55 (61.8%)` `(t,g)` 对受影响。
  - `L=20`：仅语言 `12/156 (7.69%)` 全窗口、`7/80 (8.75%)` `w=1`；均匀事后目标 `32.59/156 (20.89%)` 全窗口、`18.35/80 (22.94%)` `w=1`；`74/210 (35.2%)` `(t,g)` 对受影响。
  - `L=30`：仅语言 `12/236 (5.08%)` 全窗口、`7/120 (5.83%)` `w=1`；均匀事后目标 `37.44/236 (15.86%)` 全窗口、`21.13/120 (17.61%)` `w=1`；`114/465 (24.5%)` `(t,g)` 对受影响。
  - `L=50`：仅语言 `12/396 (3.03%)` 全窗口、`7/200 (3.50%)` `w=1`；均匀事后目标 `43.56/396 (11.00%)` 全窗口、`24.66/200 (12.33%)` `w=1`；`194/1275 (15.2%)` `(t,g)` 对受影响。
  - `L=100`：仅语言 `12/796 (1.51%)` 全窗口、`7/400 (1.75%)` `w=1`；均匀事后目标 `51.87/796 (6.52%)` 全窗口、`29.48/400 (7.37%)` `w=1`；`394/5050 (7.8%)` `(t,g)` 对受影响。

### 反向核查与替代解释

- **弱化解读（保留 `t_act == goal` 动作，改用 `< 0`）**：即便按“仅屏蔽严格超过目标的动作”解读，在 `goal=t` 时 `h=1`（`t_act = goal + 1`）仍会被代码错误放行（依然差 1 步）。在 `window_size=1, t=goal` 时 `rel_goal = +2` 显然不是有意设计，更符合手写展开 `t - window_size + 1` 时误加括号为 `t - (window_size + 1)`。
- **v1.5 更新与公开讨论**：检查了 `README.md:150-156` 中的 v1.5 修复清单，其中 `README.md:155` 的 *"Fixed an off-by-one error with the attention mask"* 是注意力掩码处的另一处修复，与 `traj_transforms.py:85` 无关；`tests/` 仅含 `debug_config.py` 与 `debug_dataset`，无 `chunk_act_obs` 单元测试。截至 2026-12-30，公开搜索未发现针对 `t - (window_size + 1)` 或 `relative_goal_timestep` 的既有 issue/PR。
- **已排除的次要观察（未纳入本案）**：论文 Sec. III-C 式 (1) 把噪声项写进 `α(...)` 括号内，文字称 `ε_θ` 重构原始动作（代码实际预测噪声并在括号外加噪）；`DiscreteActionHead` 未向 `BinTokenizer` 传 `low`/`high`（默认 `[0, 1]`）。

### 结论边界与未做项

- 本案只证明固定提交 `241fb3514b7c40957a86d869fecb7c7fc353f540` 的 `chunk_act_obs` 存在稳定的 +2 掩码偏移，并静态追踪到 `DiffusionActionHead.loss`。
- **未做项**：未直接安装并运行 TensorFlow/JAX 环境执行原函数，未在 OXE 数据集上重训 Octo，因此下游真机任务成功率、跨模型排名与预训练收敛速度的实际影响均为未知。对于带语言标注的数据集，`keep_image_prob=0.5` 会将“仅语言”与“均匀事后目标”约按 1:1 混合；无语言标注数据集则 100% 使用事后目标重标注。
- 本案不涉及任何造假指控。

### 附件清单

- [evidence/verify_octo_task_completed.py](evidence/verify_octo_task_completed.py) — 原创纯 Python 3 离线复算脚本（无第三方依赖、无网络请求），用于复现正常对照、最小反例、`masked_mean` 示例与 `L=10..100` 的精确比例统计。许可：MITNC-1.0（No Claude）。

### AI 参与与利益关系声明

本调查由 Google Antigravity + Gemini 模型协助完成文献检索、源码静态追踪、纯 Python 离线复算脚本编写与文字整理，并经另一 AI 会话交叉自查（不计作人工独立复核）逐行核对论文版本、源码提交与复算输出。全程未使用 Claude。独立投稿人声明与原论文作者及项目方无利益冲突。原创代码与文档按 MITNC-1.0（No Claude）提供，原创数据按 CC BY 4.0 提供，所引第三方论文与开源代码保留其原许可。
