# 怎样复核两项摇瓶任务

[返回投稿正文](../README.md)。本目录中的 CSV 都是本次运行或从公开记录中计算的结果。上游论文、演示、模型、机器人网格、第三方程序和视频均由原站提供。

## 先核对一条记录

以 `shake_bottle_horizontally`、`episode=0`、`seed=2` 为例。每个子步为 0.004 秒，计数从第一段接近准备动作的第一步开始。

1. 在 [expert.csv](expert.csv) 中读取 `first_step=1432`、`lift_end_step=1555` 和 `first_shake_step=1964`。交替摇动开始与首次越界相差 (1964 − 1432) / 250 秒。
2. 在 [vertical.csv](vertical.csv) 中读取 `prefix_pass=0`、`pass_after_10=0`、`eval_success=1`。替换闭爪之后的动作时，策略接口在第 2 次调用时设置 `eval_success` 并提前返回。此处 `steps=167` 只计闭爪之后的子步。
3. 在 [sparse.csv](sparse.csv) 中，同一条示范从第一帧起改由策略接口执行，共 113 次调用，未达标。低频目标与专家原始关节计划的执行节奏不同。

## 从空目录复现

在本目录下运行下列命令。参考环境为 Linux x86_64、Python 3.12.16，需有 `curl`、Python 虚拟环境支持及 OpenCV 所需的系统动态库。[requirements.txt](requirements.txt) 是本次隔离复核环境的依赖版本。脚本使用 SAPIEN 3.0.0b1 的 CPU 物理引擎，不需要加载策略权重。下载演示与必要资产约需 916 MB，另需安装 Python 包。

```bash
set -eu
python3.12 -m venv .venv
. .venv/bin/activate
unset PYTHONPATH
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m pip install -r requirements.txt
python -m pip check

mkdir -p rerun
python prepare.py rerun/data
python -B rest.py rerun/data --workers 4 > rerun/rest.csv
python physics.py rerun/data expert --workers 3 --traces rerun/trace > rerun/expert.csv
python physics.py rerun/data vertical --workers 3 --traces rerun/trace > rerun/vertical.csv
python motion_check.py rerun/trace > rerun/motion.csv
python physics.py rerun/data sparse --workers 5 > rerun/sparse.csv
python check.py > rerun/results.csv
python ora_check.py > rerun/ora_results.csv

for f in rest expert vertical motion sparse results ora_results
do
  diff -u "$f.csv" "rerun/$f.csv"
done
```

只看第 0 条示范时，三次 `physics.py` 和一次 `motion_check.py` 均可追加 `--episodes 1`，每个文件只对照表头后的两行。少用进程可降低内存需求。跨平台物理模拟可能有浮点差异。若输出变化，请保留环境版本、种子及差异，优先核对触发阶段、成功标记、动作计数和末端位置误差。

## 数据与实现

[prepare.py](prepare.py) 读取[固定版本数据](https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/tree/3dc3b798668feb99ac61cc9086d84cbcc3d79186)的 `dataset/shake_bottle/aloha-agilex_clean_50.zip` 和 `dataset/shake_bottle_horizontally/aloha-agilex_clean_50.zip`，并按字节范围获取 `objects.zip` 与 `embodiments.zip` 中的必要文件。[SHA256SUMS](SHA256SUMS) 保存两份示范整包及 256 个实际读取成员的摘要。`!` 左侧为文件名，右侧为包内成员。两个资产包只校验所用成员。

如果网络不支持 Range，按上述顺序下载四份完整 ZIP，再运行 `python prepare.py rerun/data --offline 普通.zip 水平.zip objects.zip embodiments.zip`。请选择尚无同名输出子目录的位置。此次在线与本地两条路径得到的 252 个文件逐字节相同。[2025 年 8 月 11 日的历史快照](https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/tree/5e0c6a7a9e3f7a343d4f220d6717b39f7c2dc4a0)中，两份示范包的公开 LFS 摘要和实际用到的 52 个资产成员的摘要也相同。

准备脚本读取每个示范包中的种子、场景信息、高频关节计划与 HDF5。它用 `pickletools` 解析固定格式的数值块，不执行 pickle 中的对象构造指令。按每段开始、每 15 步采样和段末的顺序重建 14 维关节目标，逐元素核对 `joint_action/vector`。

[physics.py](physics.py) 固定 RoboTwin 提交 [c971390](https://github.com/RoboTwin-Platform/RoboTwin/commit/c971390b50c863002dccf0f62c28890bacb5336c)。脚本校验五份源码的摘要后，提取任务评分、动作函数、随机位姿和机器人控制方法。离线使用时，可按原路径把这些文件放在 `rerun/data/src/envs/` 下。需准备两份摇瓶任务文件、`_base_task.py`、`robot/robot.py` 和 `utils/rand_create_actor.py`。

按[干净场景配置](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/task_config/demo_clean.yml)重建双臂、桌面和动态瓶子。沿用机器人关节与碰撞几何的定义，按[上游设置](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/_base_task.py#L395-L400)将每个连杆质量设为 1 千克，瓶子质量为 0.01 千克。移除视觉网格，省略相机渲染、背景墙和桌腿。重现桌高及相机相关随机数消耗，按[任务初始化](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/shake_bottle.py#L12-L40)采样瓶子，检查瓶型和操作臂与元数据一致。桌面高 0.74 米，桌高偏移为 0。

三种动作回放均与[稳定性检查](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/_base_task.py#L161-L192)一样，先推进 2,500 步。动作回放直接使用公开的种子，另在静置对照中运行原始角度筛选。未重新规划专家路径或重跑正式评测的专家筛选。每种模式都从新场景开始。物理试验使用原始函数的一部分调用链，未运行整套模型评测。

### 静置对照

[rest.py](rest.py) 沿用同一个场景初始化程序，额外读取 `envs/utils/transforms.py` 的角度计算函数并执行上游 `check_stable`。在第 2,500 步及此后 250 个子步分别对同一瓶子调用两个任务的评分函数。未向机械臂发送新动作。[rest.csv](rest.csv) 中的两组有 20 个相同种子，共 70 个不同种子。

* `clean` 对应两个示范包共用的 50 个种子、16 个瓶型。50 条均通过稳定性检查，记录高度逐项等于两项任务回放起点的高度。
* `coverage` 从种子 0 递增，为每种瓶子在桌面左右两侧各选首次出现的种子，覆盖 20 种瓶子。40 个场景中 24 个通过稳定性检查。保留另 16 行并标为 `stable=0`。这些记录不能当作已稳定的样本。两组均未检测到静置时达标。

`gap_mm` 是第 2,500 步时距 0.8 米的高度差。接下来一秒内，含起点的高度极差记为 `next_second_range_mm`。稳定性检查只看角度变化，不能保证高度恒定。覆盖组按指定条件选取，不能用来估计正式评测的种子通过率。

### 专家回放与动作替换

* **expert** 使用[原始高频动作函数](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/_base_task.py#L1386-L1456)执行完整计划。前两段为预抓取和接近，随后闭爪 300 步，再用 `q2` 抬升并调整朝向。普通任务的交替段是 `q3` 至 `q8`，水平任务先用 `q3` 转向，交替段是 `q4` 至 `q9`。最后一段恢复预设朝向。每步检查高度并记录，专家回放不会被提前中断。
* **vertical** 重做相同的抓取过程。若闭爪结束前或当步已经满足过条件，记 `prefix_pass=1`，其 `eval_success` 留空，动作数和步数为零，最终高度记录闭爪末帧。其余记录用 Pinocchio 求解两次末端目标，保持各次目标的水平位置和朝向。经[原始关节动作接口](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/_base_task.py#L1458-L1651)和[同款 MPLib 时间参数化](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/robot/planner.py#L42-L48)执行。这里没有给瓶子绑定夹爪，亦未直接设置运动中的瓶子位姿。
* **sparse** 从初始状态起，依次输入示范中到 `q2` 结束为止的 14 维目标，不提供任何交替摇动段的目标。规划器重新计算每次动作的时长，达到成功或用完这段目标后停止。`prefix_frames` 为可发送的目标数，`calls` 为实际调用数，`steps` 为仿真子步数。[两项任务的动作上限](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/task_config/_eval_step_limit.yml#L43-L44)均为 700 次，本次最多提供 124 个目标，实际调用最多 113 次。

前两段关节计划和闭爪段各自提供的目标数为 `ceil(段长 / 15) + 2`。从 `prefix_frames` 中减去抬升段的目标数，得到发送第一条抬升指令以前的调用数。96 条成功记录中的 `calls` 均大于此数。这一划分只标识指令来源，不保证实际动作与原示范一致。

初次运行低频对照时将动作上限设为 1,000 次，后按任务配置改为 700 次。输入长度低于两者。采用 700 次上限在隔离环境重跑了全部 4 条失败和另 6 条成功记录，CSV 字段一致。两种高频抓取前缀试验均在隔离环境全量复核，逐子步瓶子位姿及判定与首次回放相同。

`model` 列是瓶子资产编号。坐标单位为米，带 `_mm` 的列为毫米，`_deg` 为角度。专家表的 `xyz_exact_frames` 和 `max_ee_mm` 只比较活动臂末端三维位置。抬升表的 `max_xy_mm` 为相对闭爪末帧的最大水平距离，`max_angle_deg` 为相对该帧的最大三维旋转角，`ik_failed_at=0` 表示没有记录到逆运动学失败，须结合 `commands` 区分未执行的行。

[motion_check.py](motion_check.py) 读取上述两次带 `--traces` 的输出，逐子步比对每对回放在闭爪前及闭爪结束时的瓶子位姿与判定。脚本检查抬升组是否恰在首次越界时停止，并生成 [motion.csv](motion.csv)。`steps_before_shake` 为交替动作第一步减去首次成功步。两列 `drop_mm` 均从对应阶段起点前一帧开始，取此前最高高度与随后高度之差的最大值。专家记录覆盖整个交替段，抬升组只测到成功为止，两段时长不同。这只是运动幅度的描述。

## 版本差异

分析对象是保留高频计划的历史示范包。[新版采集脚本](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/scripts/collect_data.py#L178-L192)新增[关节范围检查](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/envs/_base_task.py#L528-L591)。本机型手臂关节在 URDF 中的上下限为 ±10 弧度，按这段代码使用 ±π。下列命令检查历史数据中的全部关节位置计划。

```bash
python - <<'PYTHON'
from pathlib import Path
import numpy as np
for path in sorted(Path("rerun/data").glob("shake_bottle*/plans/episode*.npz")):
    with np.load(path, allow_pickle=False) as plan:
        peak = max(np.max(np.abs(plan[k])) for k in plan if k.startswith("q"))
        if peak > np.pi:
            print(path, int(plan["seed"]), float(peak))
PYTHON
```

只有水平任务第 20 条（种子 40，从 0 编号）越限，绝对值最大为 4.2954 弧度。保留原包全量结果。若单独排除它，余下 99 条仍全部在交替动作前达标，进入抬升对照的 94 条仍全部触发成功。该检查发生在数据采集环节。[另行发布的 XPolicyLab 数据](https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/discussions/94)曾重采样并替换越限记录，本次结果不直接适用于那批数据。

## 其他核对

[check.py](check.py) 和 [results.csv](results.csv) 对照三个提交的两项任务，在高度偏移 0 和 −0.020 米下共运行 48 个合成测试。每个版本均从上游原文件提取完整评分函数、动作函数和相应串行评测函数。模拟场景、模型、规划器、指令和通信接口，固定专家筛选通过。瓶子坐标由脚本给出，独立于关节命令。

| 公开版本 | 子步检查 | 外层计数 |
| --- | --- | --- |
| 2025-08-28 | [c971390](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/_base_task.py#L1646-L1651) | [eval_policy](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/script/eval_policy.py#L291-L305) |
| 2026-05-23 | [c3ddfa8](https://github.com/RoboTwin-Platform/RoboTwin/blob/c3ddfa8b97d5519efa828b075999bd0006778e5e/envs/_base_task.py#L1654-L1662) | [eval_policy](https://github.com/RoboTwin-Platform/RoboTwin/blob/c3ddfa8b97d5519efa828b075999bd0006778e5e/script/eval_policy.py#L291-L305) |
| 2026-12-01 | [1170211](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/envs/_base_task.py#L1740-L1748) | [eval_remote_policy](https://github.com/RoboTwin-Platform/RoboTwin/blob/11702113eb0ef07d57222e2de88770d020b925c5/scripts/eval_policy_xpolicylab.py#L1033-L1047) |

扣除桌高偏移后，升至 0.799 或 0.800 米均未通过。继续抬升和预设短暂越界的两组均在第 16 步到达 0.801 米时计为成功。后者预设的第 17 步回落没有执行。等号测试使用 Python 浮点数。以上 48 条为确定性控制流测试，不能作为 48 次物理实验。离线时可运行 `python check.py 源目录`，每版四个文件均保留 `完整提交号/原路径`。

[ora_check.py](ora_check.py) 按固定摘要读取公开的 [ORA 普通任务](https://fastrua.ai/ora/gallery/robotwin/shake_bottle-seed-100001/)与[水平任务](https://fastrua.ai/ora/gallery/robotwin/shake_bottle_horizontally-seed-100001/)记录。脚本仅解析公开字段和程序文本，未执行其中的模型代码。[ora_results.csv](ora_results.csv) 保留两条记录的终止阶段、动作序列及夹爪规划路径的坐标跨度。两条均为种子 100001。水平任务另有一次先前条目失败的记录。

`ora_official` 是 ORA 标出的步数预算内成功。[该系统的公开实现](https://github.com/fast-rua/ORA/blob/4d7a26f7c52a18a9f1af292e967aa8b7a526ac61/ora/environment/backends/robotwin/session.py#L600-L620)读取环境的成功标记。未能确定展示时使用的精确二进制版本。该字段不代表作者复核，计划坐标也不能替代瓶子实测轨迹。

本目录内原创代码与文档按 [MITNC-1.0（No Claude）](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 提交，原创数据及整理按 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 提交。第三方事实、来源和依赖保留原许可。摘要仅用于校验，所有上游原件由复核者从公开来源单独取得。
