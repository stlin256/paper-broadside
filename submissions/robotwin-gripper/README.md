# 新主张 · https://proceedings.mlr.press/v306/chen26j.html

## 一句话标题

RoboTwin 2.0 两项排序测试中，夹爪还夹着最后一块积木就能得分

## 一分钟读懂

机器人抓着蓝块，距离桌面还有约 9 厘米。它接到松手指令，12 毫秒后，RoboTwin 2.0 的颜色排序程序就判了成功。我们用公开示范重放前 430 个动作，把下一步改成在原高度张开夹爪。两种几乎相同的关节指令都得分了。再模拟一秒，一种情况下蓝块落了桌，另一种情况下机械手还夹着它。用开爪指令判断任务完成，可能把这两种结果算在一起。

## 原说法

论文表 17 要求从左到右按红绿蓝或从大到小排列三块积木，表 15 报告两项任务的成功率（Chen et al. 2026）。公开评分代码还要求两只夹爪都张开，开度值要大于 0.8。

## 动手核对

看颜色排序第 0 条的改动动作。抓蓝块的夹爪驱动目标从 0 开始，每个模拟步最多增加 0.1。三个模拟步收到的开度请求依次是三分之一、三分之二、1。算完三步，驱动目标最多是多少？把它和最后收到的请求分别与 0.8 比较。用哪个数会判为张开？

## 核对结果

驱动目标只到 0.3，请求值 1 超过了 0.8。评分用的是请求值。物理模拟中，颜色和大小排序各改动一条公开示范，均在第 3 步判成功。保持当时的驱动目标再模拟 1 秒，两只指尖仍夹着最后一块积木，积木底部分别离桌 89.71 和 90.02 毫米。

## 证据边界

这里改动了开爪动作。关节目标四舍五入后，动作时间缩短。若保留原精度，或得分后每步都重发开爪请求，积木均落桌。已有研究也指出请求值与手指状态有别（Song et al. 2026）。未运行论文中的学习策略，无法估计其成绩受影响的程度。

## 来源定位

https://proceedings.mlr.press/v306/chen26j.html 正式版第 20 页表 15、第 22 页表 17（Chen et al. 2026）。 https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/robot/robot.py#L632-L663 第 638 至 655 行先记录请求值再限制驱动增量，另见同文件第 542 至 546 行的张开判据。 https://arxiv.org/html/2611.25179v1#A3 附录 C（Song et al. 2026）。

## 调查记录

### 先看最后一次动作

颜色和大小两项任务都从 [RoboTwin 2.0 公开演示集][archive] 的第 0 条开始，种子均为 0。重建双臂、桌面与三块积木的碰撞几何，用每帧 14 个关节和夹爪目标调用原版 [take_action][take]。仿真开始后没有手动摆放或固定积木。重放至最后一块已经移到放置点上方，尚未开始下降。此时两项都没有达标。

下一次动作只要求负责最后一块的夹爪完全张开，另一只夹爪已张开。两组从初始状态分别重跑。对照组保留双臂全部十二个关节的当前目标，试验组把这些目标四舍五入至小数点后四位，每个目标变动至多 0.00005 弧度。试验组未改动夹爪请求。

| 任务与改动动作编号 | 关节精度 | 动作开始至记分的物理步数 | 记分时的请求值 | 记分时的驱动目标 | 1 秒后末块最低点离桌 | 1 秒后与末块有接触冲量的物体 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 颜色，第 431 次 | 四位小数 | 3 | 1 | 0.3 | 89.71 毫米 | 左夹爪两指 |
| 颜色，第 431 次 | 原精度 | 41 | 0.82 | 0.82 | 约 0 毫米 | 桌面 |
| 大小，第 425 次 | 四位小数 | 3 | 1 | 0.3 | 90.02 毫米 | 右夹爪两指 |
| 大小，第 425 次 | 原精度 | 41 | 0.82 | 0.82 | 约 0 毫米 | 桌面 |

数据见 [trajectory.csv](evidence/trajectory.csv)。取颜色任务的 `round` 行，`action_step` 35174 减 `pre_step` 35171 得 3。每个物理步 4 毫秒。到这一步 `eval_success` 由假变真，蓝块最低点距桌面 89.52 毫米。`end_contacts` 中的 `fl_link7+fl_link8` 表示再推进 250 步后，两个手指仍各对蓝块产生接触冲量。该时点再次调用评分函数仍判成功。

额外一秒是诊断实验，保持最后写入的驱动目标，仅推进物理引擎。对照组在记分瞬间也悬空，颜色和大小任务的末块分别距桌面 67.93 和 89.70 毫米，随后都落桌。因此，刚得分时离桌本身不足以区分正常下落与继续夹持。

### 继续开爪会怎样

[SimAudit 附录 C](https://arxiv.org/html/2611.25179v1#A3) 已指出请求值不能代表手指实际位置。作者在十次涉及夹持的测试中延长模拟并保持开爪命令，十次最终都到位（Song et al. 2026）。本稿把成功后的控制方式分开测量，具体任务、动作和后续干预均有自己的限定。

两条四位小数试验各从初始状态重跑。核对[补发指令的记录](evidence/renew.csv)，从起点信息到成功瞬间的全部已记录字段，都与前表中两条四位小数记录一致。随后 250 步中，每步都向夹持臂的 `set_gripper` 重新发送开度 1，再推进物理引擎。结果两次驱动目标都升至 1，末块均落桌，末块的受力接触只剩桌面。

只维持上次写入的驱动目标和每步重发请求，给出了两种物理结局。两种情况下，一秒末的排序检查都通过了。反复发指令是本次额外干预，正式接口在首次达标时已经返回。这项比较不能证明论文评测进行了哪种后续操作。

### 评分读到了什么

[颜色判据][rgb]和[大小判据][size]都检查平面位置与双爪是否张开。三块中心的横坐标按要求递增，相邻横向间距小于 130 毫米，前后差绝对值小于 30 毫米，就满足位置条件。两项都没有要求末块接触桌面。论文的[任务描述][paper]只说排序，没有规定开爪的测量方法（Chen et al. 2026）。

[控制函数][control]把当前子步的开度请求记在左右夹爪变量中，随后限制驱动目标单步增加的幅度。[张开判据][open]读取前者。后者是传给物理引擎的目标，和手指实际位置仍有差别。附件分别记录了这三个量，另以指尖冲量和离桌高度判断积木是否仍被机械手支持。

[动作接口][timing]给两臂的关节路径分配执行时间，再将开爪请求按子步插值。保留四位小数时，两条全程试验中负责末块的手臂均只用 3 步，驱动增量上限为每步 0.1。原精度的零长度路径使时间规划返回空结果，代码回退到 50 步。第 41 步的请求值是 41 除以 50，首次超过 0.8。[动作循环][stop]即刻记分并返回。

### 对照与适用范围

按归档的高频计划完整回放两项各 50 条官方专家示范，共 46,311 个采样帧，关节和夹爪目标、双臂末端三维位置与归档逐项一致。额外逐步检查评分时，100 条均在最后一块下降后、执行开爪动作期间首次达标。颜色组当时末块都已触桌，大小组末块还离桌 5.43 至 21.49 毫米。专家动作执行结束后，100 条末块都已触桌且仍达标。

另从每项任务按归档顺序取前五条，以高频专家计划重放至最后一块下降前，分别接入两种开爪动作。每对试验在改动前与各自示范的 14 维动作、双臂末端位置逐帧一致。每种精度共核对 4,150 个采样帧。最后一次动作通过策略接口执行。[20 次试验](evidence/paired.csv)都获成功。四位小数组的一秒后，10 次均有双指冲量，末块离桌 89.15 至 90.27 毫米。原精度组的一秒后，10 次均已落桌。

全程策略组每个动作都经过重新定时，和高频组的时间轴不同。全程组的两条示范也在前五条中，不能把这两组当作独立样本。四位小数是本次构造的输入，未核实论文中任何策略采用同样的精度。[正式评测][evaluation]另有专家筛选步骤。本次没有运行正式评测种子、图像策略或原论文训练过程。

[上游议题 #493][transient] 已讨论一过性成功。本次关注的是开爪请求与驱动目标的差值，即使保持最后的驱动目标再推进物理模拟也能观察到。若评分目的只在确认平面次序和曾经发出开爪指令，上述行为符合这种设计。由此不能推断论文表中已有多少次机器人实际未松手。

### 附件、来源与披露

[实验记录](evidence/README.md)列出六份固定版本源码、原始归档、物理参数、查重范围和复算命令。相关任务与机器人代码来自 [RoboTwin c971390b][rev]，论文具体实验提交未确认。

- [fetch.sh](evidence/fetch.sh) 获取原始输入并校验归档，[requirements.txt](evidence/requirements.txt) 固定软件环境。
- [audit.py](evidence/audit.py) 生成 [专家回放表](evidence/expert.csv) 和 [配对试验表](evidence/paired.csv)。[timing.py](evidence/timing.py) 用相同起点复算 [双臂时间规划结果](evidence/timing.csv)。
- [trajectory.py](evidence/trajectory.py) 从初始场景逐帧调用策略接口，生成 [全程试验表](evidence/trajectory.csv)。[verify.py](evidence/verify.py) 直接检查五份结果表。

附件仅包含本次编写的说明、代码和模拟测量表，未转载原始示范、网格或论文。拟按仓库 MITNC-1.0 授权原创代码与文档，按 CC BY 4.0 授权原创数据。外部资料各自适用原许可。

OpenAI Codex（GPT-6）参与查重、检索、试验设计、编程、运行、核对与撰写。同一套程序产生的结果属于同源证据。利益关系和公开授权由操作者另在 PR 清单中确认。

[archive]: https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/tree/3dc3b798668feb99ac61cc9086d84cbcc3d79186/dataset
[take]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/_base_task.py#L1458-L1655
[rgb]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/blocks_ranking_rgb.py#L155-L164
[size]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/blocks_ranking_size.py#L149-L158
[paper]: https://raw.githubusercontent.com/mlresearch/v306/c6b3bc5c0e527ca68c38d2d69d5e4ca89f67b8b4/assets/chen26j/chen26j.pdf#page=22
[control]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/robot/robot.py#L632-L663
[open]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/robot/robot.py#L542-L546
[timing]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/_base_task.py#L1509-L1618
[stop]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/_base_task.py#L1620-L1651
[evaluation]: https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/script/eval_policy.py#L218-L305
[transient]: https://github.com/RoboTwin-Platform/RoboTwin/issues/493
[rev]: https://github.com/RoboTwin-Platform/RoboTwin/tree/c971390b50c863002dccf0f62c28890bacb5336c
