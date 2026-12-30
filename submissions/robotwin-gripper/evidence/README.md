# RoboTwin 2.0 积木排序的夹爪开度与成功标记

本次复核只用公开仿真资料，未运行论文里的学习策略，也没有重算论文成功率。

## 从第一条示范核对

颜色排序的第 0 条示范中，机械臂先放红块和绿块，再将蓝块移到放置点上方。取归档中的前 430 帧关节目标，依次送入[原版动作接口][action]。第 431 个动作请求完全打开左爪，双臂各六个关节目标都保留到小数点后四位，省略向桌面下降的动作。

动作开始前，夹爪夹着蓝块，成功条件为假。3 个物理子步后，动作接口给出成功。此时蓝块最低点高出桌面 89.52 毫米，两个指尖仍各自对蓝块施加接触冲量。在相同驱动目标下再模拟 1 秒，蓝块仍高出桌面 89.71 毫米，两个指尖仍有冲量，重新运行评分函数仍返回真。

在 [trajectory.csv](trajectory.csv) 中可核对 `rgb,0,0,round`。用 `action_step` 的 35174 减 `pre_step` 的 35171，得到 3 个子步，每步 4 毫秒。再看 `action_grip_target` 与 `action_drive`。前者是评分读取的请求值 1，后者是限幅后发给物理引擎的驱动目标 0.3。

大小排序的第 0 条取前 424 帧，第 425 个动作同样请求开爪。大块最低点在记分时离桌 90.42 毫米，1 秒后离桌 90.02 毫米，右夹爪两指仍对大块产生冲量。两条原精度对照都在第 41 个子步记分，1 秒后都已落桌。四条试验均从初始场景开始，未经专家计划抵达中间状态。

[renew.csv](renew.csv) 单独记录成功后持续重发开爪请求的试验。两项均使用第 0 条示范、四位小数的最后动作。成功后每个子步调用一次夹持臂的 `set_gripper(1.0, arm)`，再推进一个物理步，共 250 次。最后两次试验中，驱动目标均为 1，末块只同桌面有接触冲量。相同输入下不补发请求时，驱动目标保持在 0.3，末块仍被双指夹住。两个分支在成功后都是诊断实验。开度命令代理问题及延长模拟的先前工作见 [SimAudit 附录 C](https://arxiv.org/html/2611.25179v1#A3)（Song et al. 2026）。

## 同一开爪请求为什么会有两种结果

[机器人控制函数][control]先把当前子步请求的开度写入变量，再按驱动目标限制增量。默认每子步最多增加 0.1。这里的驱动目标经[归一化函数][drive]从物理引擎读回，与真实手指位置是两个量。[夹爪张开的判据][open]只检查先前写入的变量是否大于 0.8。

[颜色][rgbscore]和[大小][sizescore]排序都要求两只夹爪张开，同时只比较积木中心的平面坐标，未检查积木是否已经脱离手指。编号 1、2、3 分别为红、绿、蓝或大、中、小。横坐标按编号递增，相邻横向间距小于 130 毫米，纵向差绝对值小于 30 毫米。[动作循环][stop]在任意子步满足条件时立即写入成功标志并返回。

在相同示范的最后一块积木下降前，分别从头重放到相同的关节目标与物理状态，再做一次动作。两种动作的开爪请求都为 1。颜色、大小各取归档顺序的前 5 条，每种动作共 10 次。这批对照用高频专家计划抵达起点，最后一次才用策略接口。其子步编号和上节全程使用策略接口的实验不同。

| 双臂关节目标 | 首次记分时的驱动目标 | 接口返回成功 | 额外 1 秒后双指仍有冲量 | 额外 1 秒后桌面有冲量 |
| --- | --- | ---: | ---: | ---: |
| 保留小数点后四位 `round` | 9 次为 0.3，1 次为 0.2 | 10/10 | 10/10 | 0/10 |
| 保持原精度 `open` | 10 次为 0.82 | 10/10 | 0/10 | 10/10 |

保留四位小数时，每个关节目标的改变量不超过 0.00005 弧度。按[上游接口][topp]调用 MPLib 对关节路径作时间参数化，两只手臂分别得到 2 或 3 个子步。开爪请求很快到达 1，驱动目标从 0 只增至 0.2 或 0.3。10 次试验在动作结束 1 秒后，最后一块积木仍高出桌面 89.15 至 90.27 毫米。

维持原精度时，零长度关节路径得到空结果。上游回退到 50 个子步。执行至第 41 步时，开度请求与驱动目标均为 0.82，此时仍有 64.88 至 90.03 毫米的离桌距离。继续模拟 1 秒后，所有末块均落桌。因此仅凭记分时悬空这一项，不能认定夹爪没有松开。

四位小数是本次选择的测试输入。两组差异包含微小关节运动和由此引发的不同时间参数化。这里没有声称作者或任何公开策略采用这种舍入，也没有测量实际策略碰到短轨迹的频率。

## 原始专家示范

两项任务各 50 条示范均完整回放。颜色 23,091 帧、大小 23,220 帧，共 46,311 帧的 14 维关节与夹爪目标和双臂末端三维位置均与归档逐项相等。100 条都在最后一块已下降、夹爪执行张开动作期间首次满足判据。在抓起末块或移至放置点上方时，均未满足判据。

颜色组 50 条首次达标时，末块均已对桌面产生接触冲量。大小组 50 条首次达标时，末块最低点仍高出桌面 5.43 至 21.49 毫米。完整专家动作执行结束后，所有末块都已与桌面产生接触冲量且仍然达标。

这组在每个物理子步额外调用评分函数，仍将专家动作执行完毕。它未经过策略动作接口的提前返回。两组提前开爪试验中的末动作都由本次复核构造，不属于发布的示范。

## 实验方法和限制

- [原始论文表 17][paper]列出两项从左到右的排序任务（Chen et al. 2026）。[颜色任务脚本][rgbtarget]和[大小任务脚本][sizetarget]均将放置目标设在桌面高度。这里验证公开代码能否把仍受双指夹持的状态识别为两爪已开。若只要求排列顺序，悬空积木仍可满足平面位置条件。
- 代码固定在 [c971390b][rev]。[audit.py](audit.py) 校验六份源码的 SHA-256，从语法树载入原函数。采用官方 Aloha AgileX 碰撞网格与双臂关节配置，去掉渲染、相机成像和视频。用 SAPIEN CPU 物理引擎重建地面、桌面与自由刚体，三块积木的质量照[上游包装类][mass]设为每块 0.01 千克。全程没有直接修改积木位置、焊接或附着积木。
- 两份[颜色][rgbdata]与[大小][sizedata]演示归档均于 2025 年 8 月 11 日发布，已核对完整 ZIP 的 SHA-256。用归档的种子、手臂分配和高频关节位置、速度计划重建示范。只用 `pickletools` 读取数组字节，不执行归档内的 pickle 指令。按[上游开爪计划][gripplan]和[末尾保持段][pad]复现手指控制。未重新运行 cuRobo 规划器。
- `trajectory.py` 从初始场景逐帧送入 `joint_action/vector`，每帧均由上游 `take_action` 重新定时。该组不要求重现专家运动的时间长度。相反，`audit.py` 的高频回放分支要求逐帧关节目标与归档一致，并把双臂末端三维位置同 HDF5 作数值比对。积木高度和接触冲量来自仿真重建，未从 HDF5 直接读出。
- 额外一秒只推进物理引擎 250 步，保留终止时的驱动目标，随后直接重算 `check_success()`。这段是诊断性试验。成功后的原流程会停止，若继续发送新的开爪命令，物理结果可能变化。两指冲量来自终止时和延时检查时各自的物理步，不代表测过期间每一帧的冲量。
- [正式评测][eval]先用专家筛选评测种子。这里用发布的示范种子和构造动作，未复现正式种子筛选、模型推理或论文运行环境，不能据此推断表格分数偏差。上游 [#493][i493] 谈到短暂成功，[#491][i491] 与 [#544][p544] 讨论另外两项叠块任务的稳定性。本次另外核对了排序任务中请求开度与驱动目标的差值，以及继续模拟后的接触冲量。

## 查重范围

截至 2026 年 12 月 30 日，在 paper-broadside 的登记库和包含 RoboTwin 的公开 PR 中查到 [#141][pb141] 和 [#148][pb148]，均针对摇瓶任务的高度条件和提前记分。另按 `blocks_ranking_rgb`、`blocks_ranking_size`、`gripper` 与夹爪相关词检索了该仓库的 PR，未找到相同开度限幅问题。

另检查了 RoboTwin 上游的相关议题和 PR，包括 [#577][i577] 报告的铃铛接触点有距离却无冲量。这里的接触判据要求非零冲量。仅凭公开检索无法排除其他出处已有类似报告。

另对 [c3ddfa8b][mid] 和 [11702113][recent] 做过源码比对。两项任务文件与本次固定版本逐字节一致。三个版本的 `set_gripper`、`get_normal_real_gripper_val` 和两侧 `is_*_gripper_open` 的 Python 函数语法树分别相同。这两版没有重做物理回放。

## 文件和字段

[expert.csv](expert.csv) 为原始示范回放。[paired.csv](paired.csv) 为改动最后一次动作的 20 次配对实验。[timing.csv](timing.csv) 从归档的分支起点重新调用 TOPP 计算两臂的轨迹长度。[trajectory.csv](trajectory.csv) 为从初始场景逐帧调用策略接口的试验。

`frames` 在专家组和配对组是核对过的采样帧数，在全程策略组为归档总帧数，`prefix` 为实际输入的帧数。其他表中 `exact` 是双臂 XYZ 完全一致的帧数，`ee_mm` 是把六个坐标拼合后各帧误差的最大欧氏范数。这里的 `ep` 从 0 开始，和 `seed` 分开记录。

`pre` 为改动动作前，`first` 为首次满足判据，`action` 为策略接口返回时，`end` 为本次试验结束时。`score` 是当时重算的判据，`eval_success` 是策略接口返回的成功标志。专家组不填策略动作相关字段。`step` 从初始稳定性检查结束后计数，`phase` 为动作阶段，`block` 为正在处理的积木编号。

`grip_target` 为参与评分的请求值，`drive` 为对应主动手指的归一化驱动目标，`grip_actual` 为该手指真实的移动关节位置，单位米。`x1` 至 `z3` 为各块中心坐标，单位米。`low_mm` 是最后一块积木最低点相对桌面的高度，计入旋转。设半边长为 h、中心高度为 z，旋转矩阵第三行为 R，计算为 `1000 × (z − 0.74 − h × sum(abs(R)))`。接近 0 的微小负值可能来自接触求解。

`contacts` 只登记最后一块积木与其他物体之间，至少有一个接触点冲量范数大于 0.000001 牛顿秒的接触对。T 表示桌面，fl 或 fr 的 link7 和 link8 是同一夹爪的两根手指。`table` 单列桌面冲量是否达到上述门槛。此标准排除了只有候选接触记录、冲量为零的情形。

## 复算

只核对现有表格可用 `python3 verify.py`。重跑仿真可在本目录的空白副本中执行以下命令。测试环境为 Linux x86_64 和 Python 3.12.16。输入下载量约 2.04 GB。需要 Python 的 venv、curl、unzip 和 sha256sum。不同 CPU 或软件版本可能出现微小数值差异。

```bash
set -eu
python3.12 -m venv .venv
.venv/bin/python -m pip install --no-deps -r requirements.txt
bash fetch.sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
mkdir rerun
.venv/bin/python audit.py expert > rerun/expert.csv
.venv/bin/python audit.py paired > rerun/paired.csv
.venv/bin/python timing.py rerun/paired.csv > rerun/timing.csv
.venv/bin/python trajectory.py > rerun/trajectory.csv
.venv/bin/python trajectory.py --renew --modes round > rerun/renew.csv
.venv/bin/python verify.py rerun
```

本记录由 OpenAI Codex（GPT-6）完成公开资料检索、程序编写、仿真实验和记录整理。目录仅含本次生成的记录、代码和测量结果，未附原始归档、论文或机器人资产。

[paper]: https://raw.githubusercontent.com/mlresearch/v306/c6b3bc5c0e527ca68c38d2d69d5e4ca89f67b8b4/assets/chen26j/chen26j.pdf#page=22
[rgbtarget]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/blocks_ranking_rgb.py#L87-L104
[sizetarget]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/blocks_ranking_size.py#L82-L99
[rgbscore]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/blocks_ranking_rgb.py#L155-L164
[sizescore]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/blocks_ranking_size.py#L149-L158
[rev]: https://github.com/RoboTwin-Platform/RoboTwin/tree/c971390b50c863002dccf0f62c28890bacb5336c
[action]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/_base_task.py#L1458-L1655
[control]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/robot/robot.py#L632-L663
[drive]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/robot/robot.py#L623-L630
[open]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/robot/robot.py#L542-L546
[stop]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/_base_task.py#L1620-L1651
[topp]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/_base_task.py#L1509-L1551
[eval]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/script/eval_policy.py#L218-L305
[gripplan]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/robot/planner.py#L380-L389
[pad]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/_base_task.py#L613-L647
[mass]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/utils/actor_utils.py#L24-L27
[rgbdata]: https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/blob/3dc3b798668feb99ac61cc9086d84cbcc3d79186/dataset/blocks_ranking_rgb/aloha-agilex_clean_50.zip
[sizedata]: https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/blob/3dc3b798668feb99ac61cc9086d84cbcc3d79186/dataset/blocks_ranking_size/aloha-agilex_clean_50.zip
[i491]: https://github.com/RoboTwin-Platform/RoboTwin/issues/491
[i493]: https://github.com/RoboTwin-Platform/RoboTwin/issues/493
[p544]: https://github.com/RoboTwin-Platform/RoboTwin/pull/544

[pb141]: https://github.com/stlin256/paper-broadside/pull/141
[pb148]: https://github.com/stlin256/paper-broadside/pull/148
[i577]: https://github.com/RoboTwin-Platform/RoboTwin/issues/577
[mid]: https://github.com/RoboTwin-Platform/RoboTwin/tree/c3ddfa8b97d5519efa828b075999bd0006778e5e
[recent]: https://github.com/RoboTwin-Platform/RoboTwin/tree/11702113eb0ef07d57222e2de88770d020b925c5
