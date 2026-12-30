# 支持 · https://github.com/stlin256/paper-broadside/pull/141

## 一句话标题

RoboTwin 2.0 两项摇瓶任务的 100 条专家回放均在交替摇动前达标

## 一分钟读懂

机器人拿起瓶子，正准备左右摇，计分程序就可能判它成功。RoboTwin 2.0 用成功率比较机器人策略，公开的两项摇瓶判据都只检查高度。我们在专家回放中额外逐步检查高度，发现水平摇瓶第 0 条示范在第一段交替摇动前约 2.13 秒就已达标。专家仍会摇完，策略接口却会在达标时提前返回。只看成功标记，读者无法分辨机器人有没有摇瓶。

## 原说法

RoboTwin 2.0 表 17 要求用正确的机械臂摇瓶，其中一项还指定水平方向。表 15 分开报告两项任务的成功率（Chen et al. 2026）。本次补充 #141，核对专家示范的首次达标时刻与摇动开始时刻。

## 动手核对

打开 expert.csv，找到 task 为 shake_bottle_horizontally 且 episode 为 0 的一行。高度首次达标的 first_step 是 1432，开始交替摇动的 first_shake_step 是 1964。用后者减前者，再乘每个仿真子步的 0.004 秒，看哪件事先发生、相差多久。

## 核对结果

实测记录相差 532 步，复算得 2.128 秒。两项各 50 条专家回放都先达标。另把低频目标依次送入原策略接口，只送到抬升段末，两项各有 48/50 条触发成功。公开程序只看高度，可能把抬升当作摇动的替代指标。

## 证据边界

两项共用 50 个种子。这里额外读取了专家回放中的高度判定，专家继续执行，策略接口才会提前返回。真实策略可能在达标前已经摇过。未重跑论文模型，无法推算表 15 中有多少次成功受影响或排名是否变化。

## 来源定位

https://proceedings.mlr.press/v306/chen26j.html 正式版第 4.2 节、表 15 和表 17（Chen et al. 2026）。 https://github.com/stvlynn/paper-broadside/blob/09ae00b61ed4fac3e57d872ac88f04bc944bfbaa/submissions/robotwin-shake-bottle/evidence/expert.csv PR #148 的回放表，水平任务第 0 条，另见同目录 sparse.csv。

## 调查记录

这是对 [PR #141](https://github.com/stlin256/paper-broadside/pull/141) 的补充。[该稿的构造测试](https://github.com/liuuwei1/paper-broadside/blob/bb9f2b8660980b82001837afe0138af9f97c8a19/submissions/robotwin2-shake-bottle-height-only-eval/README.md)验证了高度判据和子步早停。本次使用 SAPIEN 回放公开关节计划，观察在物理模拟中何时达标，再去掉后续摇动指令，检查只给向上的目标是否仍会触发成功。

### 论文与评分程序

[RoboTwin 2.0 正式版](https://proceedings.mlr.press/v306/chen26j.html)第 4.2 节按成功率比较策略。[表 17，第 22 页](https://raw.githubusercontent.com/mlresearch/v306/c6b3bc5c0e527ca68c38d2d69d5e4ca89f67b8b4/assets/chen26j/chen26j.pdf#page=22)要求用正确的机械臂摇瓶，其中一项明确要求水平摇动。[表 15，第 20 页](https://raw.githubusercontent.com/mlresearch/v306/c6b3bc5c0e527ca68c38d2d69d5e4ca89f67b8b4/assets/chen26j/chen26j.pdf#page=20)分别报告两项成绩，DP3 在 Easy 条件下为普通摇瓶 98%、水平摇瓶 100%（Chen et al. 2026）。[预印本 v2 表 10](https://arxiv.org/pdf/2506.18088v2#page=23)也给出这两个数值（Chen et al. 2025）。

在[论文更新时的公开版本](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/README.md#L39-L40)中，[普通摇瓶](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/shake_bottle.py#L42-L84)和[水平摇瓶](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/shake_bottle_horizontally.py#L42-L94)都只比较当前瓶子位姿原点的高度，条件为 `z > 0.8 + table_z_bias`，单位为米。判定函数没有读取此前的运动，也没有检查使用了哪只手。

[串行评测](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/script/eval_policy.py#L222-L260)先用专家筛选场景，重置后再执行策略。[策略动作函数](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/_base_task.py#L1646-L1651)每个仿真子步都检查一次，达标即设置 `eval_success` 并返回。[外层循环](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/script/eval_policy.py#L291-L305)随后将该回合计为成功。专家做过的动作不会成为被测策略必须完成的条件。

### 100 条公开示范在哪一步达标

本次回放[普通](https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/tree/3dc3b798668feb99ac61cc9086d84cbcc3d79186/dataset/shake_bottle)和[水平](https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/tree/3dc3b798668feb99ac61cc9086d84cbcc3d79186/dataset/shake_bottle_horizontally)两个 `aloha-agilex_clean_50` 包里的全部关节计划。两组共用 50 个种子，瓶型和操作臂按种子一一对应。

[对 #141 的复核意见第 2 条](https://github.com/stlin256/paper-broadside/pull/141#issuecomment-8212488764)提到，生成时设定的高度和静置后的实测高度需要分开。瓶子原点的初始设定是 785 毫米，桌面是 740 毫米，评分阈值是 800 毫米。生成时距阈值 15 毫米。

本次重建的 50 个示范种子均通过上游稳定性检查。此时瓶子原点高度为 772.96 至 784.05 毫米，距阈值还有 15.95 至 27.04 毫米。机械臂保持不动再等一秒，两项任务均未达标。详见[静置对照](evidence/rest.csv)的 `clean` 组。

下表按每条示范首次触发成功条件时所在的指令阶段统计。

| 任务 | 接近瓶子时首次达标 | 闭爪时首次达标 | 抬升并调整朝向时首次达标 | 交替摇动前已达标 |
| --- | ---: | ---: | ---: | ---: |
| 普通摇瓶 | 3 | 0 | 47 | 50/50 |
| 水平摇瓶 | 1 | 1 | 48 | 50/50 |

按专家脚本划分阶段，普通任务在抬升之后交替改变朝向，水平任务还会先转向。普通任务首次达标比第一段交替动作早 0.686 秒，水平任务早 2.306 秒，均为中位数。四条在接近时就达标的回放，到闭爪结束时均已回到阈值以下。只看闭爪结束的快照会漏掉这四次越界。

本次在专家回放的每个子步后额外读取判定，专家动作照常执行。两组共 26,447 个采样帧的活动臂末端三维位置都与发布的记录逐值相同。瓶子位姿来自本次物理模拟，未取得原始逐步瓶子位姿供直接比对。详见[逐条时间及核对结果](evidence/expert.csv)。

### 把摇动换成向上抬升

专家抬升时也会调整朝向。为了单独检验向上抬升，另起场景，重放每条示范直至闭爪结束，去掉此后所有专家动作。排除已经触发过的 5 条，余下 95 条来自 49 个种子。

先把活动臂末端的目标设在当前位置正上方 10 毫米，沿用当前朝向。执行后再从当时的位置向上设定 40 毫米。逆运动学把目标转为关节指令，随后调用原始 `take_action`。瓶子作为自由动态刚体参与仿真，脚本没有直接指定它的运动轨迹。

| 任务 | 执行第一个目标后通过 | 执行第二个目标期间通过 |
| --- | ---: | ---: |
| 普通摇瓶 | 0/47 | 47/47 |
| 水平摇瓶 | 0/48 | 48/48 |

以开头那条水平示范为例，闭爪结束时、第一条指令结束时和第二条指令触发成功时，瓶子高度依次为 780.68、788.17 和 800.15 毫米。第二条指令执行期间，接口设置了成功标记并提前返回。

向上指的是末端目标的方向。相对闭爪结束时的瓶子位姿，95 条记录中水平偏移峰值的中位数为 1.08 毫米，最大 13.78 毫米。朝向偏差峰值的中位数为 0.47°，最大 8.63°。详见[逐条抬升结果](evidence/vertical.csv)。

再看瓶子从先前高点回落的最大距离。100 条专家回放在完整交替摇动阶段都至少回落了 38.12 毫米。95 条替换动作记录从闭爪结束算到首次达标，回落最多为 3.44 毫米。两组观察时长不同，这个比较只描述动作幅度，详见[逐步核对](evidence/motion.csv)。

还有一种回放方式会得到不同结果。从初始状态起，把示范文件中低频保存的关节目标逐条交给策略接口，只送到抬升段末尾。此时规划器会重新安排动作时长。两项任务各有 48/50 条达标，96 次触发均发生在发送抬升段目标期间。普通任务未通过的是种子 2 和 66，水平任务未通过的是种子 2 和 83。详见[逐条结果](evidence/sparse.csv)。这组对照说明，回放方式会影响是否达到高度条件。

### 已有记录与结论边界

[Huang 等人在第 4 页](https://arxiv.org/pdf/2611.08318v1#page=4)已指出水平任务可以在抬起瓶子时通过，文中修改判据并重新评分的实验针对 RoboDojo（Huang et al. 2026）。[RoboTwin Issue #565 末节](https://github.com/RoboTwin-Platform/RoboTwin/issues/565)也指出两项任务的高度条件。[关闭回复](https://github.com/RoboTwin-Platform/RoboTwin/issues/565#issuecomment-7257826576)涉及批量评测与策略调用错误，未说明为何选择高度。

[SimAudit 图 1](https://arxiv.org/pdf/2611.25179v1#page=2)已展示普通任务只把瓶子抬高 3 厘米也能通过。该研究还用修改后的判据[重评了五个公开策略](https://arxiv.org/html/2611.25179v1#S4.SS4)（Song et al. 2026）。本次进一步核对两组公开示范在执行途中首次达标的时点，以及分别替换后续动作、重新安排指令时长的结果。

[ORA 普通摇瓶](https://fastrua.ai/ora/gallery/robotwin/shake_bottle-seed-100001/)和[水平摇瓶](https://fastrua.ai/ora/gallery/robotwin/shake_bottle_horizontally-seed-100001/)两条公开记录均标为通过，最后一段动作均标为抬升。两条同属一个系统，种子相同。动作计划无法证明瓶子的实际轨迹。ORA 的[数据卡](https://huggingface.co/datasets/FastRUA/ora-traces/blob/0d12b1adc2db66960bc1971df62ff66283163b4f/README.md#L97-L98)也说明其发布的轨迹集排除了这两项任务。

[普通任务的十条未见指令](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/description/task_instruction/shake_bottle.json#L57-L67)中，有一条只要求拿起瓶子。[水平任务的十条](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/description/task_instruction/shake_bottle_horizontally.json#L57-L67)均要求摇动。论文实验实际抽到的指令和使用的代码版本仍待核对。

**公开代码的成功标记本身，无法区分只抬起瓶子和完成了规定的摇动。** 如果策略在越过阈值前已经摇动，或者边抬边摇，同样可能达标。本次使用公开示范和受控动作，未重跑论文中的五个策略，也未取得表 15 的逐回合记录。无法据此估计其中多少次成功未完成摇动，或推算改分后的排名。

希望核对表 15 是否有额外的摇动检查。若有，可用实际提交号、计分条件或逐回合记录重新判断。若高度是有意选择的替代指标，希望说明它与表 17 动作要求的对应关系。

[复现步骤、证据清单和限制](evidence/README.md)列出全部附件。OpenAI Codex（GPT-6）参与检索、代码核对、试验设计与运行、交叉检查及撰稿。多次运行和多个 AI 助手使用共同的上游材料。本稿单独编写复核程序，与 #141 依赖同一项目的判据，不据此主张独立的人工复核。投稿人无相关利益冲突。
