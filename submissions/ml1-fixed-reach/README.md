# 新主张 · https://proceedings.mlr.press/v100/yu20a/yu20a.pdf

## 一句话标题

Meta-World 隐藏目标后，固定一套动作在两项伸手模拟中通过 500 局

## 一分钟读懂

研究者把目标坐标藏起来，想测机械臂能否靠几次试探学会往哪儿伸手。实测发现，在普通伸手和隔墙伸手两项模拟中，可以提前排好一套动作，让夹爪分五层来回移动。目标怎么换，动作都一样。每局有 500 步，只要一次进入目标周围 5 厘米就算成功。500 个测试目标全部通过，但到最后一步只有 5 个仍在范围内。这两项的通过率无法单独说明机械臂根据目标调整过动作。

## 原说法

Meta-World 论文介绍 ML1 测试时说，观测里没有目标位置，算法因此需要通过试错适应目标（Yu et al. 2020）。现行说明保留此说法。更新论文用普通伸手任务展示 ML1 的调用方式（McLean et al. 2025）。

## 动手核对

普通伸手前三局，夹爪离目标最近时分别相距 1.16、2.01、2.65 厘米，最后一步分别相距 19.75、22.39、22.29 厘米。把每个数和 5 厘米比较。按任一步到达就算成功，能通过几局？若只看最后一步呢？

## 核对结果

三局都曾到达，最后一步都已离开。用同一套固定动作实跑两个任务各 250 局，按公开规则合计通过 500 局。另算前 100 步，只有 85 局到达。作为对照，事先告知目标坐标再走，500 局都在前 100 步到达。

## 证据边界

伸手任务可以只要求经过目标，停留和限时是另设的对照。固定动作利用了已知的目标范围和起始手位。这里只测公开第三版模拟器，无法据此判断已有模型是否真的适应了目标，也不能推及其他操作或改算论文成绩。

## 来源定位

https://proceedings.mlr.press/v100/yu20a/yu20a.pdf PMLR 100 正式版第 6 页 ML1 段。https://proceedings.neurips.cc/paper_files/paper/2025/file/da295a7037612bb3bfc1334a6f8fc8bd-Paper-Datasets_and_Benchmarks_Track.pdf NeurIPS 2025 正式版第 17 页图 8。https://metaworld.farama.org/evaluation/evaluation/ Meta-Reinforcement Learning 小节的回合成功条件。

## 调查记录

### 原说法和实际测试的版本

核对日期为 2026 年 12 月 31 日。ML1 是 Meta-World 的一种测试。在同类任务中，机械臂先接触一些目标位置，测试时目标换到训练时没有出现过的位置。研究者希望知道它能否通过少量尝试学会适应新目标。

[原论文](https://proceedings.mlr.press/v100/yu20a/yu20a.pdf)（Yu et al. 2020）第 6 页把伸手列为三种 ML1 测试之一，明确将隐藏目标位置和需要通过试错适应新目标联系起来。[3.1.2 版说明](https://github.com/Farama-Foundation/Metaworld/blob/b9839f6210b68c38feb2ad92df33f8fd7c38d689/docs/benchmark/benchmark_descriptions.md#L57-L66)也保留了这一说法。

[更新论文](https://proceedings.neurips.cc/paper_files/paper/2025/file/da295a7037612bb3bfc1334a6f8fc8bd-Paper-Datasets_and_Benchmarks_Track.pdf)（McLean et al. 2025）第 17 页图 8 以 reach-v3 说明 ML1 的训练和测试环境。该文第 5.2 节主要比较 ML10 和 ML45。这里研究 ML1 的两个伸手任务，不评价其他任务集或论文里的算法排名。

原论文描述了 10 个保留位置。本次用的是 PyPI 的 Meta-World 3.1.2。其 [ML1 类](https://github.com/Farama-Foundation/Metaworld/blob/b9839f6210b68c38feb2ad92df33f8fd7c38d689/metaworld/__init__.py#L271-L300)分别生成训练和测试任务，[默认每种 50 个位置](https://github.com/Farama-Foundation/Metaworld/blob/b9839f6210b68c38feb2ad92df33f8fd7c38d689/metaworld/__init__.py#L95-L159)。使用全部测试位置，不假定这些位置或动力学与 2020 年实验相同。

### 同一份动作表怎样运行

[普通伸手](https://github.com/Farama-Foundation/Metaworld/blob/b9839f6210b68c38feb2ad92df33f8fd7c38d689/metaworld/envs/sawyer_reach_v3.py#L39-L86)和[隔墙伸手](https://github.com/Farama-Foundation/Metaworld/blob/b9839f6210b68c38feb2ad92df33f8fd7c38d689/metaworld/envs/sawyer_reach_wall_v3.py#L39-L88)都在夹爪中心距目标不超过 5 厘米时给出成功信号。测试观测的[目标坐标被置零](https://github.com/Farama-Foundation/Metaworld/blob/b9839f6210b68c38feb2ad92df33f8fd7c38d689/metaworld/sawyer_xyz_env.py#L513-L528)。[计分说明](https://github.com/Farama-Foundation/Metaworld/blob/b9839f6210b68c38feb2ad92df33f8fd7c38d689/docs/evaluation/evaluation.md#L50-L58)规定，只要回合里有一步成功，这局就算通过。

先查公开的目标范围、初始手位和[控制步长](https://github.com/Farama-Foundation/Metaworld/blob/b9839f6210b68c38feb2ad92df33f8fd7c38d689/metaworld/sawyer_xyz_env.py#L320-L337)。用种子 0 了解控制响应，用种子 804 的训练场景调整路线。选定后改用 42、102、202、302、402 五个种子，两个环境各 250 个测试目标。固定路线的生成早于测试环境的建立，没有按测试目标修改动作。

从高到低走五层，每层沿三个深度来回横移。命令位置的横坐标在正负 11.8 厘米之间，深度为 80、86、94 厘米，高度为 35.5、29.5、23.3、16.7、9.6 厘米。每个坐标每步最多改 1 厘米，夹爪命令始终为 −1。前 478 步走完路线，剩余 22 步位置命令不变。夹爪实际位置由 MuJoCo 计算，以下距离均以实际位置为准。

固定策略只按步数取动作。测试框架在局外记下目标和每步的夹爪中心，用三维直线距离逐步核对环境返回的成功信号。另设一条明确告知目标坐标的路线，先移动到目标上方，再降到相应高度并停住。这是为了检查计分规则能否区分两种走法，额外给出的坐标不属于 ML1 的正常输入。

### 同一批轨迹按不同条件计数

每个目标分别用两种走法各跑一局。直接调用原始环境，一直走完 [500 步](https://github.com/Farama-Foundation/Metaworld/blob/b9839f6210b68c38feb2ad92df33f8fd7c38d689/metaworld/sawyer_xyz_env.py#L151-L154)，即使中途已经命中也保留后续记录。前 100 步、末步及连续 20 步都是本次另算的诊断条件。官方只要求回合内至少命中一次。

| 任务与走法 | 目标数 | 前 100 步曾到达 | 500 步内曾到达 | 末步仍在内 | 曾连续 20 步在内 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 普通伸手，固定动作 | 250 | 45 | 250 | 5 | 31 |
| 普通伸手，已知坐标 | 250 | 250 | 250 | 250 | 250 |
| 隔墙伸手，固定动作 | 250 | 40 | 250 | 0 | 0 |
| 隔墙伸手，已知坐标 | 250 | 250 | 250 | 250 | 250 |

固定动作最晚在第 474 步首次到达，已知坐标时最晚在第 59 步首次到达。互动中的三局来自 episodes.csv 里 reach-v3、种子 42、索引 0 至 2、fixed 三行。把 closest_m 和 last_m 乘 100 转成厘米，保留两位小数。三局的首次到达步数依次为 160、46、96。

再对种子 42 的 100 个目标套用官方[成功即终止的封装](https://github.com/Farama-Foundation/Metaworld/blob/b9839f6210b68c38feb2ad92df33f8fd7c38d689/metaworld/wrappers.py#L207-L230)。只重放固定动作，程序完全不取目标坐标，每个位置跑三遍。300 次全通过，停止步数逐一与主实验一致。另在 Meta-World 3.0.0 上复查同一种子，两种走法合计 200 行逐局输出与 3.1.2 版对应记录相同。重复检查不扩大主实验分母。

### 固定动作为什么能覆盖目标范围

同一套动作在不同环境里不一定产生同一条物理轨迹。分开取两项任务中种子 42 的第一局，记录夹爪中心在 500 步里的[实际坐标](evidence/trace.csv)。普通任务的目标范围为横向 −10 至 10 厘米、纵向 80 至 90 厘米、高度 5 至 30 厘米。隔墙任务的横向范围缩小到 −5 至 5 厘米，纵向为 85 至 90 厘米。

在各自范围内沿三个坐标每隔 5 毫米放一个网格点。普通任务共 41 × 21 × 51 = 43911 个点，隔墙任务共 21 × 11 × 51 = 11781 个点。每个网格点都在 500 个夹爪位置中找最近的一个。所有最近距离里的最大值分别为 42.04 和 35.47 毫米。

任意目标到最近网格点的距离至多为半个小格子的空间对角线，即 5 × √3 / 2 毫米。按三角不等式再加上这段距离，两条参考轨迹覆盖目标范围所需的半径分别小于 46.38 和 39.81 毫米，都小于环境的 50 毫米门槛。

[几何核对表](evidence/geometry.csv)还记录了同一任务中每条实测轨迹逐步偏离参考轨迹的最大距离。两项都低于十亿分之一米，表内保留九位小数后显示为零。复查脚本另从 CSV 读取坐标，用整数逐点穷举，给坐标舍入误差预留 1 纳米。上述覆盖计算针对已记录的物理轨迹。它不能保证换一种机械臂初始状态或接触条件，模拟器还会产生同样的轨迹。

### 反例与查重

如果目标是让夹爪至少经过目标附近一次，那么固定路线确实完成了任务。这个例子质疑的是由成功直接推断算法需要试错适应目标。让目标位置分布更广、改变起始手位或缩短时限，都可能使这套动作失效。要查具体模型有没有利用试错经验，需要在相同目标上比较保留、清空和调换适应记录后的表现。

没有训练模型，也没有运行论文的整套元学习评测。固定动作策略根本不用适应数据，故没有先收集适应回合。主实验每个目标各跑一次完整轨迹，另对一组种子做三次早停检查。原版与第三版的差别可能影响可达性。本文不就原始模拟器下同样一套动作是否有效作结论。

核过登记库、截至 #534 可见的投稿以及 [Meta-World 公开议题和 PR](https://github.com/Farama-Foundation/Metaworld/issues?q=ML1) 标题与正文。另用 ML1、reach-v3、reach-wall、blind policy、open-loop、sweep、without adaptation 等组合查找英文资料。未查到同一固定路线测试或直接说明这种覆盖现象的勘误，检索无法证明此前无人发现。

[自带伸手策略](https://github.com/Farama-Foundation/Metaworld/blob/b9839f6210b68c38feb2ad92df33f8fd7c38d689/metaworld/policies/sawyer_reach_v3_policy.py#L14-L29)使用观测中的目标坐标。另有[上游议题 #606](https://github.com/Farama-Foundation/Metaworld/issues/606)指出并行评测可能优先计入先结束的回合。本次逐个测试位置执行，不按完成顺序选取样本。仓库 #202 与 #250 分别讨论抽屉关闭阈值及 ML25 任务类型重叠，均与本次测试不同。

### 复查步骤与附件

[逐局表](evidence/episodes.csv)记录任务、种子、从 0 起的测试索引、走法、目标三坐标、首次到达步、到达总步数、最长连续步数、末步信号及最近和末步距离，长度单位为米。[汇总表](evidence/summary.csv)按任务和走法计数。[历史版本表](evidence/early.csv)只列种子 42。[重复检查表](evidence/repeat.csv)记录早停时刻。

在附件目录运行 [verify.py](evidence/verify.py) 可不安装模拟器，核对逐局表、上述计数和两条参考轨迹的几何覆盖。重跑 [audit.py](evidence/audit.py) 与 [repeat.py](evidence/repeat.py) 时，用 Python 3.12.16 及以下依赖。主程序输出目录后面的数字是并行进程数，可改为 1。历史版命令额外指定种子 42。不同系统的浮点轨迹可能有细微差别。

```sh
python verify.py
python -m venv v312
v312/bin/python -m pip install metaworld==3.1.2 mujoco==3.3.0 numpy==2.3.5 scipy==1.17.0 gymnasium==1.2.3 imageio==2.39.0
export OPENBLAS_NUM_THREADS=1
v312/bin/python audit.py out 5
v312/bin/python repeat.py out/repeat.csv
diff -u summary.csv out/summary.csv
diff -u repeat.csv out/repeat.csv
python -m venv v300
v300/bin/python -m pip install metaworld==3.0.0 mujoco==3.3.0 numpy==2.3.5 scipy==1.17.0 gymnasium==1.2.3 imageio==2.39.0
v300/bin/python audit.py old 2 42
diff -u early.csv old/summary.csv
```

附件脚本由本次调查编写，拟随正文按 MITNC-1.0 公开。CSV 为本次模拟产生的位置记录及计算结果，拟按 CC BY 4.0 公开。环境程序和论文只作链接引用。OpenAI Codex（GPT-6）参与资料检索、实验设计、编程、运行和撰稿。两个版本共同使用 Meta-World 代码及 MuJoCo，重复检查不构成独立复现。投稿人的利益关系和公开授权另见 PR 清单。
