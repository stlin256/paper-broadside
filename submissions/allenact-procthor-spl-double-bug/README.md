# 新主张 · https://arxiv.org/abs/2206.06994v1

## 一句话标题

AllenAct 与 ProcTHOR-RL 算 SPL 时漏计首步，并在结束动作重复计入末步

## 一分钟读懂

具身导航常用成功加权路径长度（简称 SPL）衡量机器人在房子里找目标是否又准又近，数值越接近 1 越好。比如机器人原地左转、向前走 0.25 米到终点、宣布结束，最短距离和实际距离都是 0.25 米，满分是 1.0。但在 AllenAct 和 ProcTHOR-RL 的任务代码里，轨迹列表漏了起点，且结束动作会把最后一步距离再加一次。结果这段最优路线被算成走了 0.50 米，SPL 跌到 0.50；反过来先走后转再结束时，则会漏算首步而抬高 SPL。

## 原说法

标准 SPL 公式（Anderson 等，2018；AllenAct 与 ProcTHOR 论文采用）按成功指示乘以最短路径长度再除以实际行走长度与最短长度的较大值。实际行走长度应从起点坐标开始，把每一步在水平面上的位移累加到结束。若起点已在目标处且零位移成功，SPL 记为 1；若移动后才结束，SPL 记为 0。

## 动手核对

假设最短距离 0.25 米，起点 x=0，每步前进 0.25 米。按代码追踪「左转，前进 0.25 米，结束」：列表初值为空（漏起点）。左转后记 x=0（长度 1，不累加）；前进后记 x=0.25（长度 2，加 0.25）；结束时不追加坐标，但累加写在分支外，会再加一次末两位之差。请算出代码总距离与 SPL，再对比真实值 0.25 米、1.00。

## 核对结果

独立复算表明：上述序列真实 0.25 米、SPL=1.0000，代码算出 0.50 米、0.5000。先前进四步再左转结束（最短 0.50 米），真实 1.00 米、0.5000，代码得 0.75 米、0.6667（虚高）。起点已在目标（最短 0 米）前进 0.25 米结束，代码得距离 0、SPL=1.0000（真实 0.0000）。

## 证据边界

官方 RoboTHOR Challenge 榜单脚本 convert_allenact_metrics.py 用另一条带起点轨迹重算 SPL，不受影响。首步与结束前一步都是 0.25 米前进时两错抵消。未运行 ai2thor 仿真和原实验轨迹，ProcTHOR 等论文表格 SPL 实际变化未知。这是代码实现缺陷，不涉及不当行为指控。

## 来源定位

https://arxiv.org/abs/2206.06994v1 v1（2022-06-14）；AllenAct arXiv:2008.12760v1；allenai/allenact 提交 d055fc9d robothor_tasks.py 第 24-38、67-72、95-108、191-195、232-237、279-292、397-401 行；allenai/procthor-rl 提交 ed4feaf4 object_nav.py 第 6、80-87、223-240、347-352 行

## 调查记录

### 检查范围与固定版本（访问日期：2026-12-30）

- 论文 1：*ProcTHOR: Large-Scale Embodied AI Using Procedural Generation*（`https://arxiv.org/abs/2206.06994v1`，2022-06-14，arXiv 最新版 `v1`）。
- 论文 2：*AllenAct: A Framework for Embodied AI Research*（`https://arxiv.org/abs/2008.12760v1`，2020-08-28，arXiv 最新版 `v1`）。
- 仓库 1：`allenai/allenact` 分支 `main`，提交 `d055fc9d4533f086e0340fe0a838ed42c28d932e`。
  - `allenact_plugins/robothor_plugin/robothor_tasks.py`：
    - `spl_metric`：第 `24-38` 行（成功时返回 `optimal_distance / max(travelled_distance, optimal_distance)`；`optimal_distance == 0` 且 `travelled_distance == 0` 时返回 `1.0`，否则返回 `0.0`）。
    - `PointNavTask`：第 `67-70` 行 `self.path = []` 与 `self.travelled_distance = 0.0`（第 `72` 行 `self.task_info["followed_path"] = [self.env.agent_state()]`）；`_step` 第 `95-108` 行；`metrics` 第 `191-195` 行。
    - `ObjectNavTask`：第 `232-235` 行 `self.path = []` 与 `self.travelled_distance = 0.0`（第 `237` 行 `self.task_info["followed_path"] = [self.env.agent_state()]`）；`_step` 第 `279-292` 行；`metrics` 第 `397-401` 行。
  - `allenact_plugins/ithor_plugin/ithor_environment.py`：第 `733-751` 行 `position_dist`（`ignore_y=True` 时计算 `(x, z)` 平面欧氏距离）。
  - 检索确认 `projects/objectnav_baselines/` 与 `projects/pointnav_baselines/` 直接使用 `ObjectNavTask` 与 `PointNavTask`，且 `robothor_plugin/` 与 `ithor_plugin/` 中无任何外部代码向 `self.path` 补入起点。
- 仓库 2：`allenai/procthor-rl` 分支 `main`，提交 `ed4feaf4944a01ad1d8b12a3dfc46f2c9cb4c992`（`requirements.txt` 固定 `allenact==0.5.4`；`README.md` 第 `5` 行注明用于 ProcTHOR、Embodied-Codebook 及 PoliFormer LoCoBot 实验）。
  - `procthor_objectnav/tasks/object_nav.py`：第 `6` 行导入 `spl_metric`；第 `80-82` 行 `self.path = []`（沿用原注释 `# the initial coordinate will be directly taken from the optimal path`）；第 `83` 行 `self.travelled_distance = 0.0`；第 `85-87` 行 `self.task_info["followed_path"]` 记录起点；`_step` 第 `223-240` 行（其中第 `237-240` 行位于 `else:` 分支之外）；`metrics` 第 `347-352` 行。
  - `procthor_objectnav/callbacks/local_logging.py`：第 `216` 行直接写入 `"spl": task._metrics["spl"]`。
  - `procthor_objectnav/utils/__init__.py`：第 `22-45` 行 `position_dist`。

### 闭式误差推导（静态代码审查）

记起点坐标为 $p_0$，前 $T$ 个非结束动作后的坐标为 $p_1, \dots, p_T$，每步水平位移 $d_k = \|p_k - p_{k-1}\|_2$，真实累计距离为 $d_{\text{true}} = \sum_{k=1}^{T} d_k$。

因为代码将 `self.path` 初始化为空列表 `[]`，非结束动作后 `self.path = [p_1, ..., p_T]`，且 `if len(self.path) > 1:` 置于 `else:` 之外：

1. 回合以 `End`/`END` 结束且 $T \ge 2$：代码漏加 $d_1$，并在结束动作时重复累加一次 $d_T$，因此
   $$d_{\text{repo}} - d_{\text{true}} = d_T - d_1 = \|p_T - p_{T-1}\|_2 - \|p_1 - p_0\|_2$$
   误差方向取决于首步和结束前最后一步的位移差：当两者均为 `0.25m` 前进时恰好抵消；当首步前进、结束前转向/抬头/撞墙失败时少计 `0.25m`（虚高 SPL）；当首步转向/抬头/撞墙失败、结束前前进时多计 `0.25m`（压低 SPL）。
2. 回合以 `End`/`END` 结束且 $T = 1$：代码 `len(self.path)` 始终为 `1`，故 $d_{\text{repo}} = 0.0$，完全丢弃第一步位移。若 $d_{\text{opt}} = 0$ 且成功，`spl_metric(True, 0.0, 0.0)` 返回 `1.0` 而非 `0.0`。
3. 回合未执行 `End`/`END`（超时 `max_steps`）且 $T \ge 2$：不触发结束时的重复累加，但首步仍缺失，故 $d_{\text{repo}} - d_{\text{true}} = -d_1$（纯少计，虽然超时通常失败使 SPL 记为 0）。

### 最小复算结果（独立 Python 3.9+ 标准库脚本，未运行 `ai2thor`）

运行 [evidence/repro_allenact_spl.py](evidence/repro_allenact_spl.py)（使用 `python3 -I`，仅依赖标准库，复刻固定提交中的 `position_dist`、`spl_metric` 与 `_step` 控制流；属于**静态代码路径审查 + 独立 Python 复算**，非仿真器实测）：

| 样例 | 动作序列 | 最短距离 `d_opt` | 真实距离 `d_true` | 代码距离 `d_repo` | 误差 `d_repo - d_true` | 真实 SPL | 代码 SPL | SPL 差值 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CONTROL | `MoveAhead×3, End` | 0.50 | 0.75 | 0.75 | +0.00 | 0.6667 | 0.6667 | +0.0000 |
| CE1 | `MoveAhead×4, RotateLeft, End` | 0.50 | 1.00 | 0.75 | -0.25 | 0.5000 | 0.6667 | +0.1667 |
| CE2 | `RotateLeft, MoveAhead, End` | 0.25 | 0.25 | 0.50 | +0.25 | 1.0000 | 0.5000 | -0.5000 |
| CE3 | `MoveAhead, End` | 0.00 | 0.25 | 0.00 | -0.25 | 0.0000 | 1.0000 | +1.0000 |
| CE4 | `RotateLeft, MoveAhead×2, End` | 0.50 | 0.50 | 0.75 | +0.25 | 1.0000 | 0.6667 | -0.3333 |
| CE5 | `MoveAhead×2, MoveAhead_FAIL, End` | 0.25 | 0.50 | 0.25 | -0.25 | 0.5000 | 1.0000 | +0.5000 |
| CE6（失败超时） | `MoveAhead×2`（无 `End`） | 0.50 | 0.50 | 0.25 | -0.25 | 0.0000 | 0.0000 | +0.0000 |

表注：全部数值均来自 [evidence/repro_allenact_spl.py](evidence/repro_allenact_spl.py) 的独立离线复算，假定每次成功 `MoveAhead` 沿 `+x` 方向位移 `0.25m`（AI2-THOR/RoboTHOR 默认网格步长）。

### 反向核查与反证

1. **官方 RoboTHOR Challenge 转换脚本不受影响**：核查 `allenai/robothor-challenge` 提交 `f3c4f35bc397aff4d5236e269efe3ff41f6d218e` 的 `robothor_challenge/scripts/convert_allenact_metrics.py`（第 `62`、`68-71`、`85-86`、`96` 行）。该脚本丢弃了 `metrics()["spl"]` 与 `self.travelled_distance`，改为从正确包含起点的 `episode["task_info"]["followed_path"]` 经 `ai2thor.util.metrics.compute_spl` 重算 SPL（第 `68-71` 行对 `Stop` 复制末位坐标增加的距离为 `0`）。因此通过该脚本提交的官方 **RoboTHOR Challenge** 榜单结果不受影响。
2. **首尾等步长抵消**：如上表 CONTROL 所示，当首步和结束前最后一步均为等长 `MoveAhead`（`0.25m`）时，两处缺陷数值恰好抵消。
3. **既有更新与 Issue 检索**：公开检索显示 AllenAct `v0.2.3` 发行说明曾修复一处不同的 RoboTHOR ObjectNav 点间距离上报问题，并说明不影响 Success 与 SPL；当前 `main`（`d055fc9d`）仍保留上述两处代码缺陷。检索未发现专门针对本组合缺陷的既有修复或勘误；注意本次检查期间未认证的 GitHub API 触发 `403` 速率限制，因此未完成全量历史 Issue 枚举。
4. **什么条件会推翻本发现**：若存在未检查的下游包装器在 `metrics()` 前重算了 `travelled_distance`，或某实验全量成功轨迹均满足首尾等步长移动，则该实验受影响幅度为 `0`。

### 未做项与影响边界

- 未安装或运行 `ai2thor` 仿真器与模型权重，也未获取 ProcTHOR、AllenAct 或 PoliFormer 等论文的原始回合轨迹日志。因此**无法推断**各论文主表（如 ProcTHOR 表 1、表 2）发表的 SPL 具体数值变化多少或是否影响方法排名。
- 本发现定位为**开源代码中的实现缺陷**（导致内部训练、验证及 `local_logging.py` 日志记录的 SPL 出现双向偏差），不构成对作者或研究的学术不端指控。

### 附件清单、许可与披露

- 附件：[evidence/repro_allenact_spl.py](evidence/repro_allenact_spl.py) — 来源：本次调查自编；用途：零依赖离线复算上述 7 组对照与反例并验证断言；可公开范围：全部原创，允许公开。
- 许可声明：原创文档与代码按 `MITNC-1.0（No Claude）` 授权，原创数据与汇总按 `CC BY 4.0` 授权。
- AI 参与与独立性披露：本稿使用 **Google Antigravity + Gemini** 辅助完成代码审查、脚本编写与文案起草（**未使用 Claude**；AI 交叉自查不计作人工独立复核）。提交人及所属机构与论文作者无已知利益冲突。
