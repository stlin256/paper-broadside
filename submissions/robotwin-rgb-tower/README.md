# 新主张 · https://proceedings.mlr.press/v306/chen26j.html

## 一句话标题

RoboTwin 2.0 要把红绿蓝排成一行，叠成三层也能过关

## 一分钟读懂

三块积木各宽约 50 毫米，最上面的蓝块只比最下面的红块向右偏了约 9 毫米。RoboTwin 2.0 用成功率比较双臂机器人的操作能力。我们在公开的颜色排序场景中，改动另一项叠积木示范的两处放置动作。机器人把绿块放在红块上，蓝块放在绿块上，排序程序就记了成功。读者可以用三块积木的中心位置，核对评分时用到了哪些方向的距离。

## 原说法

论文表 17 把红、绿、蓝从左到右排序与三块堆叠列为两项任务，表 15 分别报告成功率（Chen et al. 2026）。官方颜色排序说明还明确要求排成一行。

## 动手核对

按红、绿、蓝的顺序，三个中心的左右坐标是 −12.42、−8.43、−3.88 毫米，高度是 764.85、814.56、864.27 毫米。相邻两对的前后距离是 8.56 和 4.70 毫米，两只夹爪都判为打开。先算相邻高度差，再试着只检查左右坐标是否递增且相邻差小于 130 毫米、前后距离是否小于 30 毫米。第二种检查能分辨这三块有没有叠起来吗？

## 核对结果

物理模拟中，两段高度差都约为一块积木的边长 49.71 毫米。左右坐标每次却只增加约 4 毫米，前后距离也都达标。排序程序没有检查高度，在第 441 次动作时记为成功。同一时刻的姿态也通过了叠块检查，再等一秒，两项检查仍然通过。

## 证据边界

评分可能只想检查中心投影的次序。这个例子用公开示范种子 5，有意调整了放置方向，说明这样计分容许三层堆叠。未重跑论文模型，无法推算原始成绩中有多少次类似情形。

## 来源定位

https://proceedings.mlr.press/v306/chen26j.html 正式版第 20 页表 15、第 22 页表 17（Chen et al. 2026）。 https://robotwin-platform.github.io/doc/tasks/blocks_ranking_rgb.html Description 段。 https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/blocks_ranking_rgb.py#L155-L164 排序判据。

## 调查记录

### 原始任务与核对范围

[正式版第 4.2 节](https://proceedings.mlr.press/v306/chen26j.html)介绍用成功率比较策略。[表 15](https://raw.githubusercontent.com/mlresearch/v306/c6b3bc5c0e527ca68c38d2d69d5e4ca89f67b8b4/assets/chen26j/chen26j.pdf#page=20)中，Pi0 在 Easy 条件下的颜色排序和堆叠三块分别为 19% 和 17%。[表 17](https://raw.githubusercontent.com/mlresearch/v306/c6b3bc5c0e527ca68c38d2d69d5e4ca89f67b8b4/assets/chen26j/chen26j.pdf#page=22)分别列出两项任务（Chen et al. 2026）。这里没有对这两个百分比做重算。

[官方排序说明](https://robotwin-platform.github.io/doc/tasks/blocks_ranking_rgb.html)在从左到右的要求后写了 “placing in a row”。[官方堆叠说明](https://robotwin-platform.github.io/doc/tasks/stack_blocks_three.html)则要求把绿块放在红块上、蓝块放在绿块上。两项任务的积木都是红绿蓝三色。

[排序判据](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/blocks_ranking_rgb.py#L155-L164)只比较相邻中心的横向与前后距离，同时要求两个夹爪判为打开。[堆叠判据](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/stack_blocks_three.py#L122-L130)另要求每上一层，中心高度增加 50 毫米，容差 12 毫米，左右和前后的偏差各小于 25 毫米。

如果对“从左到右”的理解只限于三块中心横坐标递增，这个判定符合这种定义。不过，除了文档里成行的要求，[排序示范的目标位置](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/blocks_ranking_rgb.py#L86-L104)也给了近乎相反的几何参照。三个目标高度相同，前后坐标相同，左右则相隔至少 70 毫米。

### 为什么选种子 5

两份 ALOHA-AgileX 的 clean_50 示范各有 50 个种子，其中 49 个相同。用公开代码分别生成场景，有 12 个种子的三色积木初始左右坐标、前后坐标和旋转完全相同。这里比较的是静置前的抽样结果，高度与边长不参与匹配。按排序场景的边长从大到小排列，种子 5 最接近堆叠场景固定的 50 毫米。

先尝试把堆叠示范的高频关节计划原样放进排序场景。堆叠判据要求相邻高度差大于 38 毫米，所以试了上述 12 个种子中边长超过 38 毫米的 5 个。五次都在额外静置一秒后通过堆叠检查，三块中心却从下到上向左偏。五次均未触发颜色排序判据，见[筛选记录](evidence/screening.csv)。这一筛选只用来寻找反例，无法估算实际发生率。

### 从分开的三块积木开始

主实验在种子 5 上重新生成排序场景。起始时三块都放在桌上，左右坐标依次约为 −175、260 和 157 毫米，两项检查都未通过。之后只给机械臂发送关节目标，没有直接改动积木的位置、速度或接触关系。

取[堆叠示范](https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/tree/3dc3b798668feb99ac61cc9086d84cbcc3d79186/dataset/stack_blocks_three)第 5 号文件中的 466 组目标。对照组逐组发送。实验组只在搬运和放置红、蓝块的阶段，分别将左臂第一关节最多增加 0.023 弧度、右臂第一关节最多减少 0.023 弧度，约为 1.32 度。调整是有意设计的，信号和角度曲线见[动作脚本](evidence/collision.py)。

两组从第一个动作起都调用原始 [take_action](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/_base_task.py#L1458-L1651)。该函数在每个物理子步后读取判据，首次通过就设置成功标记并返回。[串行评测入口](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/script/eval_policy.py#L291-L305)会读取这个标记。本次直接读取同一个标记，没有运行外层评测。

### 两组都叠成了三层

下表取各组停止时的记录。左右差等于后一块的横坐标减去前一块，按红、绿、蓝的顺序计算，单位为毫米。

| 关节目标 | 已执行动作数 | 物理子步数 | 绿减红 | 蓝减绿 | 排序成功标记 | 同时读取的堆叠判据 |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| [未偏转](evidence/zero.csv) | 466 | 35,917 | −3.179 | −1.875 | 未触发 | 通过 |
| [偏转约 1.32 度](evidence/plus.csv) | 441 | 34,233 | 3.987 | 4.556 | 触发 | 通过 |

两组在停止时与额外静置一秒后，承受接触冲量的组合都是桌面与红块、红块与绿块、绿块与蓝块。偏转组的红蓝中心高度相差 99.42 毫米，左右只相差 8.54 毫米。计分只发生在排序场景里。堆叠函数是在同一组物理状态上另行调用的核对项，基准没有为一次操作记两份成绩。

### 适用条件和未验证之处

这里用 SAPIEN 在 CPU 上重建无杂物的桌面、双臂和动态积木。保留了关节控制、碰撞、原始场景抽样和成功检查，省略了图像渲染等步骤。夹爪判开指[控制程序保存的开度值超过 0.8](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/envs/robot/robot.py#L542-L546)。受力接触另外由物理引擎读取。

[排序示范](https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/tree/3dc3b798668feb99ac61cc9086d84cbcc3d79186/dataset/blocks_ranking_rgb)确实收录了这个种子。我们没有重新运行[评测入口的专家筛选](https://github.com/RoboTwin-Platform/RoboTwin/blob/c971390b50c863002dccf0f62c28890bacb5336c/script/eval_policy.py#L222-L260)，无法据此认定它进入过论文测试集。关节目标来自另一项示范，按固定序列发出，没有依据相机画面调整，也没有运行学习策略。结论限于指定版本中评分条件允许的状态。

### 查重、署名和附件

在[登记库](https://stlin256.github.io/paper-broadside/registry.json)及已有 PR 中检索 RoboTwin、2506.18088、blocks_ranking_rgb 和积木排序。[#141](https://github.com/stlin256/paper-broadside/pull/141) 与 [#148](https://github.com/stlin256/paper-broadside/pull/148)讨论摇瓶。[上游 #475](https://github.com/RoboTwin-Platform/RoboTwin/issues/475)涉及语言指令与动作次序，[#288](https://github.com/RoboTwin-Platform/RoboTwin/issues/288)涉及场景复现。所查材料中未找到相同的颜色排序物理反例。

[SimAudit 附录 C](https://arxiv.org/html/2611.25179v1#A3)已讨论夹爪指令代理，以及堆叠任务先通过、随后在 60 毫秒内失稳的情形（Song et al. 2026）。本次关注颜色排序能否区分横排与竖直堆叠。额外静置一秒后，三块仍彼此支撑，两项检查仍然成立。

OpenAI Codex（GPT-6）参与了选题、检索、代码编写、运行、结果核对及草拟。重复运行属于同一环境的自查。投稿人的利益关系和授权见 PR 声明。

[复现说明与附件清单](evidence/README.md)列出所需输入、各文件来源、用途和许可。复算程序为 [verify.py](evidence/verify.py)，物理环境封装为 [audit.py](evidence/audit.py)，候选筛选见 [screen.py](evidence/screen.py)。另附[环境依赖](evidence/requirements.txt)及[输入校验值](evidence/SHA256SUMS)。没有随稿分发上游源码、论文、关节轨迹或模型资产。
