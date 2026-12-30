# 新主张 · https://arxiv.org/abs/2403.10506v2

## 一句话标题

HumanoidBench 的 cabinet 终局 1000 分不可达，2500 分目标线无解

## 一分钟读懂

HumanoidBench 用仿真人形机器人评测全身操作，论文为每项任务画了成功目标线。其中开关四类柜门并搬方块的 cabinet 目标线是 2500 分。按论文写法，4 个子任务每步最多 1 分、完成时各奖 100 到 400 分，全部完成后再加 1000 分。但代码把那 1000 分塞进第 5 槽，而第 4 子任务完成瞬间回合就终止，第 5 槽永远执行不到。所以总分上限只有 2000 分，连理想策略都够不到 2500 分。

## 原说法

论文 arXiv:2403.10506v2 附录 B-E 14 称：cabinet 有 4 个子任务，进行中每步奖励为 R_i，完成子任务 i 奖 i×100，全部完成当步再加 1000 分，并在 1000 步或全部完成时终止回合。表 V 与表 VI 及官方代码均将 Target 设为 2500.0。

## 动手核对

无需仿真器，手算一次上限：max_episode_steps 为 1000，进行中每步奖励不超过 1.0。把 4 个子任务奖 100+200+300+400 加上满 1000 步的 1.0，总和是多少？再看 cabinet.py 第 99、108–111、244–247 行：第 4 子任务完成时加 400 并把编号改成 5，同一步终止判断就返回 True，看第 99 行那 1000 分还会执行吗？

## 核对结果

静态追踪与纯 Python 复算显示：第 99 行 1000 分回调恒执行 0 次。合规回合稀疏奖共 1000 分，加最多 1000 步密集分（每步≤1.0），总分上界严格为 2000.0（按 0.95/0.99 等待约 1976.10），比 2500.0 低 500 分。按论文写法第 501 步完成可得 2501.0。

## 证据边界

表 V/VI 基线远低于 2000（均值 57–212，最大 486–723），故论文得分与排名不变；仅 2500.0 目标线及将其作成功判据的评测不可达（理想策略 0%）。本稿为静态追踪与纯 Python 复算，未运行 MuJoCo；复核因截断与 API 403 未重读 cabinet.xml 与全部议题。此属实现偏差，非造假证据。

## 来源定位

https://arxiv.org/abs/2403.10506v2 附录 B-E 14（cabinets）、表 V（A3.T5）、表 VI（A3.T6）；v1 与 v2 一致。代码：https://github.com/carlosferrazza/humanoid-bench/blob/cb1189039151c8aadaaa987b442da54383c87fab/humanoid_bench/envs/cabinet.py 第 53、94–119、244–247 行；tasks.py 第 12、60–69 行；__init__.py 第 19 行；dreamerv3/embodied/envs/from_gymnasium.py 第 79–80 行

## 调查记录

### 固定版本与检查范围

- 论文：Carmelo Sferrazza 等，HumanoidBench: Simulated Humanoid Benchmark for Whole-Body Locomotion and Manipulation，RSS 2024（DOI: 10.15607/RSS.2024.XX.061），`arXiv:2403.10506v1`（2024-03-15）与 `v2`（2024-06-18，当前最新），访问日期 2026-12-30。
- 官方代码：`https://github.com/carlosferrazza/humanoid-bench` 固定提交 `cb1189039151c8aadaaa987b442da54383c87fab`。
- 涉及文件与行号：
  - `humanoid_bench/envs/cabinet.py:53`（`success_bar = 2500`）
  - `humanoid_bench/envs/cabinet.py:94-119`（`subtask_get_reward` 数组索引 4 为 `lambda: (1000, {}, False)`，位于第 99 行；第 102–106 行按 `self.current_subtask - 1` 调度；第 108–111 行完成时加 `100 * self.current_subtask` 并执行 `self.current_subtask += 1`）
  - `humanoid_bench/envs/cabinet.py:244-247`（`get_terminated()` 在 `self.current_subtask == 5` 时返回 `True`）
  - `humanoid_bench/tasks.py:12`（默认 `max_episode_steps = 1000`）、`:60-69`（`step()` 在同一步先后调用 `get_reward()` 与 `get_terminated()`）
  - `humanoid_bench/__init__.py:19`（注册环境时传递 `max_episode_steps=task_info.max_episode_steps`）
  - `dreamerv3/embodied/envs/from_gymnasium.py:79-80`（`self._done = terminated or truncated`，下一步触发重置）
  - `humanoid_bench/assets/envs/h1hand_pos_cabinet.xml` 引用 `../tasks/cabinet.xml`

### 差异机理与上界推导（静态推断）

1. 在 `Cabinet.get_reward()` 中，当 `current_subtask == 4` 且第 4 个子任务完成时，代码执行的是索引 3（`get_reward_subtask_four`），加完 `100 * 4 = 400` 后把 `current_subtask` 递增为 5，但本步不会再调用索引 4 的 `lambda: (1000, {}, False)`。
2. 紧接着在同一 `Task.step()` 内，`get_terminated()` 发现 `self.current_subtask == 5` 并返回 `terminated = True`。所有遵守 Gymnasium 终止语义的训练与评测框架（含仓库内 DreamerV3 封装 `from_gymnasium.py:79-80`）均会立即结束回合。
3. 因此索引 4 的终局 `+1000` 奖励属于不可达死代码，实际稀疏奖励总和仅为 `100 + 200 + 300 + 400 = 1000.0`（而非论文所述的 `1000 + 1000 = 2000.0`）。
4. 密集奖励上界核对：按 `cabinet.py` 代码结构与论文附录 B-E 14 范围说明，稳定项 `stabilization_reward = stand_reward * small_control ∈ [0, 1]`；子任务 1–2 在 `abs(q / limit) > 0.95` 时立即判定完成（作者另通过 jsDelivr 读取 `cb1189039151c8aadaaa987b442da54383c87fab` 处的 `humanoid_bench/assets/tasks/cabinet.xml` 核对 5 个关节范围为 `drawer_slide [0, 0.45]`、`left_door_hinge [-1.57, 0]`、`right_door_hinge [0, 1.57]`、`pull_door_slide [-0.4, 0]`、`pullup_door_hinge [0, 1.57]`，且索引 `-33..-29` 与关节顺序一致；说明：AI 交叉自查 pass 因本地压缩包截断与匿名 GitHub API 403 未能重新读取 `cabinet.xml`）；子任务 3–4 的门开启项带 `min(1, ...)` 且 `tolerance ∈ [0, 1]`。故在任意合规回合步数 `T ∈ [4, 1000]` 内，密集分总和 `<= T × 1.0 <= 1000.0`。
5. 综上，即使忽略子任务 1–2 未完成前的 `0.95` 阈值约束并允许关节在完成步瞬移到上限，合规终止回合总分的数学上确界仍为 `1000.0 + 1000.0 = 2000.0`，比论文表 V/VI 与 `cabinet.py:53` 的 `2500.0` 低 `500.0` 分。

### 独立复算与最小对照（离线纯 Python，未运行 MuJoCo）

运行附件 [evidence/verify_humanoid_bench_cabinet.py](evidence/verify_humanoid_bench_cabinet.py)（仅使用 Python 3.9+ 标准库），实测输出摘要：

| 场景 | 完成步 `t4` | 第 5 槽调用次数 | 回合总分 | 是否达到 2500 | 距 2500 差值 |
|---|---:|---:|---:|---|---:|
| 正常对照（按论文 B-E 14：第 4 步完成加 1000） | 501 | — | 2501.00 | 是 | +1.00 |
| 正常对照（按论文 B-E 14） | 1000 | — | 3000.00 | 是 | +500.00 |
| 实际代码逻辑（最快完成，遵守终止） | 4 | 0 | 1004.00 | 否 | -1496.00 |
| 实际代码逻辑（中段完成，遵守终止） | 500 | 0 | 1500.00 | 否 | -1000.00 |
| 实际代码逻辑（理论极限，等待项全取 1.0） | 1000 | 0 | 2000.00 | 否 | -500.00 |
| 实际代码逻辑（更紧上界，s1/s2 等待 0.95，s3/s4 0.99） | 1000 | 0 | 1976.10 | 否 | -523.90 |
| 异常诊断（调用方无视 `terminated=True` 强行继续到第 1000 步） | 4 | 996 | 997004.00 | 是 | +994504.00 |

对 `t4 ∈ [4, 1000]` 全枚举得到 `sup return = 2000.00`。异常诊断中若调用方无视 `terminated=True` 强行继续步进，第 5 槽会每步重复返回 `1000.0`（996 次共得 `997004.00`），这进一步印证该 lambda 是放错控制流位置的单次终局奖励，而非刻意设计的每步奖励。

### 同仓库对照与反向验证

- 同仓库其余带 `+1000` 终局奖励的任务均在 `get_reward()` 完成当步直接相加，无此问题：`humanoid_bench/envs/package.py:134`、`humanoid_bench/envs/basketball.py:132`、`humanoid_bench/envs/truck.py:203`、`humanoid_bench/envs/push.py:42,79,88`。
- `arXiv:2403.10506v1` 与 `v2` 在附录 B-E 14 的文字及表 V/VI 中的 `2500.0` 均完全一致，排除版本更新已修复或排版错列的可能。
- 物理数值过冲检查：即使极端情况下 MuJoCo 软限制在子任务 1 或 2 的单次完成步让 `|q / limit|` 略高于 1.0（由于完成条件为 `> 0.95`，超限最多发生 1 步），也不可能填平 `500.0` 的缺口。
- 影响评估边界：
  - 论文表 V（平均回报）：DreamerV3 `57.3 ± 66.3`、TD-MPC2 `112.8 ± 142.9`、SAC `211.8 ± 33.8`。
  - 论文表 VI（最大回报）：DreamerV3 `722.6 ± 7.3`、TD-MPC2 `721.6 ± 25.9`、SAC `485.9 ± 137.2`。
  - 以上实测分数远低于 `2000.0`，因此**不会改变论文已发表的基线分数与算法排名**；但会导致基准公开的目标线 `2500.0` 及以 `return >= success_bar` 判定的下游评测（例如 FARBench 等封装）出现理想策略成功率亦为 0% 的不可达现象。
- 议题排查局限：未登录环境下 `api.github.com` 触发 403 速率限制，无法完整遍历 `carlosferrazza/humanoid-bench` 的全部 GitHub Issues/PR；公开网页检索未发现关于 `cabinet` `2500` 或不可达 `+1000` 回调的勘误或修复讨论。

### 顺带核查但未作为主主张的其他观察

本次调查在同一提交及同池仓库中还观察到以下次要问题，未并入本稿主主张：
- `humanoid_bench/envs/truck.py` 缺少 `reset_model()`（包裹状态列表在 `env.reset()` 后跨回合残留）且在遍历列表时原地 `remove()`。
- `humanoid_bench/wrappers.py:303-312`（`DoubleReachBaseWrapper`）将缩放到 `[0, 2π]` / `[0, 1]` 后的 `coords` 写回 `self.last_coords`。
- `humanoid_bench/envs/cube.py:104-110` 直接用 `||q - q_target||` 衡量四元数距离（未处理双倍覆盖 `q` 与 `-q` 等价）。
- `humanoid_bench/envs/room.py:138-145` 使用 `range(-7, 0)` 改写 49 维 `qpos`，而 `Room.dof = 42`。
- 多个任务在 G1 初始化时修改模块级 `global _STAND_HEIGHT`。

### 附件与许可

- [evidence/verify_humanoid_bench_cabinet.py](evidence/verify_humanoid_bench_cabinet.py)：零依赖 Python 3.9+ 离线复算脚本（作者原创，按 MITNC-1.0 许可提供），用于重现正常对照、实际代码逻辑枚举及异常诊断。

### 未做项与 AI 参与说明

- 未做项：未安装和运行 MuJoCo 仿真环境（本证明为控制流与奖励上界的纯静态分析加离线状态机复算）；未抓取完整 GitHub Issues 列表（匿名 API 403）。
- AI 参与与独立性：本稿由 Google Antigravity + Gemini 辅助完成代码定位、论文比对、复算脚本编写与文案整理（未使用 Claude）；另一 AI 会话交叉自查（不计作人工独立复核）在相同提交与论文版本上重新核对代码行号并复跑脚本，明确记录了未能在自查 pass 重读 `cabinet.xml` 的局限。作者与论文无利益关系。原创代码与文档按 MITNC-1.0（No Claude）授权，衍生表格与说明按 CC BY 4.0 授权。
