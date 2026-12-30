# 在颜色排序场景中复查三层堆叠

## 先用两份记录复算

在本目录运行 `python3 verify.py`。只需要 Python 标准库。程序读取 [zero.csv](zero.csv) 和 [plus.csv](plus.csv)，用导出的坐标和夹爪布尔值重算排序与堆叠条件，检查两组初始状态、实验组的支撑关系和一秒后的结果。这一步只能验证表内一致性。

每组的五行依次为原稳定性检查后的起点、执行完第 161 和 321 个动作、动作停止时、再过 250 个物理子步。带偏转的实验在第 441 次调用内触发了成功标记。零偏转对照运行完 466 个目标。停止后只让物理时钟继续走一秒，当前关节驱动目标保留。

| 字段 | 含义 |
| --- | --- |
| offset_rad | 第一关节的最大额外偏转量，单位为弧度 |
| calls、physics_step | 从稳定性检查结束后开始累计的策略调用数、物理步数 |
| latched | 原 take_action 设置的 eval_success，额外静置时不更新 |
| rgb、stack | 在该时刻分别调用两项原始检查的结果，1 表示通过 |
| left_open、right_open | 上游定义的开度判定，保存的控制值超过 0.8 即通过 |
| contacts | 至少一个接触点的冲量向量范数大于 0.000001 N·s 的接触对，排除零冲量的预测接触 |
| edge_m、x1 至 z3 | 边长及三个中心的坐标，单位为米。编号 1、2、3 分别为红、绿、蓝，T 为桌面 |

## 取得原始输入

上游代码固定至 [c971390](https://github.com/RoboTwin-Platform/RoboTwin/tree/c971390b50c863002dccf0f62c28890bacb5336c)，数据固定至 [3dc3b79](https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/tree/3dc3b798668feb99ac61cc9086d84cbcc3d79186)。本地用 Linux x86_64、Python 3.12.16、NumPy 1.26.4、SAPIEN 3.0.0b1、mplib 0.2.1、toppra 0.6.11。所需 Python 包列在 [requirements.txt](requirements.txt)。在新的工作目录放入本文件夹内的脚本、依赖表和校验值，再执行下列命令。

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
git clone --no-checkout https://github.com/RoboTwin-Platform/RoboTwin.git
git -C RoboTwin checkout --detach c971390b50c863002dccf0f62c28890bacb5336c

base=https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/resolve/3dc3b798668feb99ac61cc9086d84cbcc3d79186
curl --fail --location "$base/dataset/blocks_ranking_rgb/aloha-agilex_clean_50.zip" -o rgb.zip
curl --fail --location "$base/dataset/stack_blocks_three/aloha-agilex_clean_50.zip" -o stack.zip
curl --fail --location "$base/embodiments.zip" -o embodiments.zip
unzip embodiments.zip 'embodiments/aloha-agilex/*'
sha256sum -c SHA256SUMS
```

[SHA256SUMS](SHA256SUMS)覆盖两个完整数据包及用到的 12 个机器人文件。两个包分别约 928 和 951 MB。已有原始文件可以按相同名称放置。使用其他目录时，环境变量 ROBO_ROOT 指向源码根目录，ROBO_ARM 指向含 config.yml 的机器人目录。物理试验从校验过的上游 Python 文件提取对应函数执行，应使用隔离环境。

## 重新运行

每个对照使用单独的 Python 进程。保留文中附带的结果文件，输出到另一个目录。用相同版本和硬件复跑时可以直接比较 CSV。跨平台的接触求解及浮点结果可能发生变化，应同时报告实际判据、支撑关系和停止步数。

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
mkdir -p rerun
python -B screen.py rgb.zip stack.zip --dense > rerun/screening.csv
python -B collision.py rgb.zip stack.zip --offset 0 > rerun/zero.csv
python -B collision.py rgb.zip stack.zip --offset 0.023 > rerun/plus.csv
python verify.py rerun
```

[screen.py](screen.py)先查两份 seed.txt 的交集，再逐个比较原 load_actors 生成的三块积木静置前的 x、y 和四元数。两项对位置的约束不同，只有部分种子完全相同。可省去 --dense 只检查候选集，主实验不依赖筛选程序的输出。

加入 --dense 后，候选中边长大于 38 毫米的五组会继续运行。该阈值来自堆叠判据的最小垂直间距，便于选择水平放置时有机会通过的积木。较小积木没有做正式对照，空格不能算作失败。早期调试中曾漏设单块质量，这些调试回放已排除。本文只列使用 0.01 千克的重跑结果。

[筛选输出](screening.csv)中，前两列是堆叠和排序的示范文件编号。joint_frames 是采样关节目标与堆叠归档逐值相等的帧数。rgb_ever 表示在高频回放及静置过程中是否曾通过颜色检查。其余带 after 的列均为静置一秒后的瞬时结果或横坐标。高频计划取自 _traj_data，解析时用 pickletools 检查操作码并读取数值字节，不调用 pickle 反序列化。高频回放使用 take_dense_action 等原控制函数，不能与策略调用次数直接比较。

[collision.py](collision.py)的正式对照只从两个数据包核对种子，并读取堆叠包中 data/episode5.hdf5 的 joint_action/vector。它包含 466 行、14 列。每行按左臂六关节、左夹爪、右臂六关节、右夹爪排列。依次将各行传给 take_action，沿用默认的 qpos 路径和插值逻辑。行号从零开始。

| 关节 | 偏转曲线的节点，括号内为行号和弧度 |
| --- | --- |
| 左臂第一关节 | (84, 0)，(115, 0.023)，(163, 0.023)，(190, 0) |
| 右臂第一关节 | (393, 0)，(419, −0.023) |

节点之间线性插值，范围之外维持最近端点的值。两只夹爪和其余关节没有额外调整。偏转方向根据原回放向左的趋势选择，用意是让红块再靠左、蓝块再靠右。选定示范后，只对比零偏转和上述偏转，未以模型成绩为依据优化参数。

## 仿真边界

[audit.py](audit.py)保留原机器人初始化与控制函数、原积木抽样、[稳定性检查](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/_base_task.py#L161-L192)和成功判据。用 CPU 物理系统、桌面碰撞体及双臂 URDF，去除视觉网格，保留碰撞网格。略去墙、桌腿、相机图像、杂物、语言任务和图形渲染。没有直接写入积木的末态。

桌面高 0.74 米，物理步长为 1/250 秒，静摩擦、动摩擦和恢复系数依次为 0.5、0.5、0。积木质量取自 [Actor 默认值](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/utils/actor_utils.py#L24-L27)。仿真初始化保留了桌高抽样和两台[静态相机](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/camera/camera.py#L98-L100)消耗的随机数。稳定性检查先步进 2,000 次，再检查 500 步，之后将本文计数器置零。策略调用上限取[原配置](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/task_config/_eval_step_limit.yml#L3)的 1,200 次。

程序在未改变场景状态的情况下调用另一个任务的检查函数。没有在另一套初始条件上运行第二个评测回合。合成的关节目标专门针对第 5 号示范，不能代表训练策略通常会采取的动作。

## 来源和许可

本目录四个 Python 文件、依赖表、输入校验清单及本说明由调查方整理，三个 CSV 是本次模拟和筛选生成的记录。拟按仓库 MITNC-1.0 提供原创程序及文档，按 CC BY 4.0 提供原创数据。公开归档、论文及第三方程序保留原许可，复现时从原发布位置另取。脚本没有包含图像、上游函数正文、模型资产或原关节轨迹。
