# 支持 · PIR-2026-000180

## 一句话标题

RIQL 读取 D4RL 回放，33 条仅超时记录都计入下一段开头的估值

## 一分钟读懂

训练模拟机器人走路时，程序会给每一步动作打分。除了当下的奖励，还要考虑接下来能拿多少奖励。若回放按超时标记切段，再接上另一段，该用哪一段的信息？D4RL 的说明写道，开启相应选项会把末步标为终止。本次实测 Robust Decision Transformer 仓库的 RIQL 对比基线。按它的默认抽样设置处理 Walker2d 回放，33 条仅标超时的记录都计入了下一段开头的估值。改标记会改变学习目标，参数却未必跟着变。每批只测一步更新，不能判断机器人最终走得怎样。

## 原说法

D4RL 的转换函数说明，开启 terminate_on_end 会把轨迹末步标成终止。RIQL 基线开启了它。程序计算学习目标时，终止就只取本步奖励，未终止还要加上后继估值的 99%。

## 动手核对

在 Walker2d 回放按 10% 设置抽段、无扰动、网络种子 0 的边界对照中，拼接表第 440 行只标超时，奖励 4.057028。下一段开头的估值为 −0.028952。先算 4.057028 − 0.99 × 0.028952，再算将本步标成终止时的目标。两者哪个包含下一段的信息？行号从 0 开始。

## 核对结果

实测原路径得到 4.028366，计入了下一段。只把超时标为终止得到 4.057028。另用 5 个种子各抽 32 批，每批从初始网络重来。38 批抽到仅超时记录，改标记后这 38 批的目标都变了，只有 4 批的动作价值网络参数随之改变。

## 证据边界

到达时限后也可能需要继续估值，但用哪个后继是另一个问题。保留未终止标记，只改用文件为本步保存的后继，第 440 行目标为 4.012033。4 批参数变化只涉及 2 条不同的超时记录。未核实历史运行的样本顺序和权重，不能推断长期得分或排名。

## 来源定位

https://github.com/jiawei415/RobustDecisionTransformer/blob/865fb60632153ed7d8a49e7941b675f026480006/algos/RIQL.py#L658-L890 Robust Decision Transformer 仓库 865fb60 的 RIQL 基线，第 793 行开启选项，第 723、668 行取估值并计算目标。依赖清单第 24 行指定 D4RL 71a9549，见 d4rl/__init__.py 第 73、103–125 行。数值见本次附件 results.json 的 examples 首行、draws 和 tests。

## 调查记录

### 补上哪一步

[原案 PIR-2026-000180](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000180/) 的 EVID-000208 来自 [@ledondev520 的 #342](https://github.com/stlin256/paper-broadside/pull/342)。它用小样本说明，只有超时标记为真时，转换器保留这一步却没有把终止标记改成真。案页进一步问，有哪些下游训练流程开启该选项并直接使用返回的终止标记？

这里给出一个可定位的下游。[Robust Decision Transformer 的使用说明](https://github.com/jiawei415/RobustDecisionTransformer/blob/865fb60632153ed7d8a49e7941b675f026480006/README.md#L35-L43)列出 RIQL 对比基线。它在训练入口开启选项，把结果送入回放缓冲区，取出终止标记来计算动作价值网络（Q 网络）的学习目标。这一观察只适用于这里核对的基线实现。本文不把它归给 RDT 主方法、其他 RIQL 实现，或 [Fu 等的 D4RL 论文 v4](https://arxiv.org/abs/2004.07219v4) 中的实验结论。

### 先核对版本和数据流

1. [依赖清单第 24 行](https://github.com/jiawei415/RobustDecisionTransformer/blob/865fb60632153ed7d8a49e7941b675f026480006/requirements.txt#L24)固定了 D4RL 的 71a9549。[该版转换器](https://github.com/Farama-Foundation/D4RL/blob/71a9549f2091accff93eeff68f1f3ab2c0e0a288/d4rl/__init__.py#L63-L134)和[原案的 89141a6](https://github.com/Farama-Foundation/D4RL/blob/89141a689b0353b0dac3da5cba60da4b1b16254d/d4rl/__init__.py#L69-L140)文件摘要不同，提取出的 qlearning_dataset 函数全文完全相同。第 73 行的说明针对开启选项的情况。实际循环到倒数第二行，取下一行的 observations，保留当前行的 terminals。关闭选项则跳过超时行。
2. [基线默认配置](https://github.com/jiawei415/RobustDecisionTransformer/blob/865fb60632153ed7d8a49e7941b675f026480006/algos/RIQL.py#L37-L97)选用 walker2d-medium-replay-v2。[下采样设置](https://github.com/jiawei415/RobustDecisionTransformer/blob/865fb60632153ed7d8a49e7941b675f026480006/algos/RIQL.py#L187-L200)令比例为 0.1。[原抽样程序](https://github.com/jiawei415/RobustDecisionTransformer/blob/865fb60632153ed7d8a49e7941b675f026480006/utils/ratio_dataset.py#L10-L43)遇到 terminals 或 timeouts 为真就切段，用种子 1234 从 1,093 段无放回抽取 109 段并按抽取顺序拼接。它带走观测、动作、奖励和两个标记，未带走文件中的 next_observations。下文“仅超时”指 timeouts 为真、terminals 为假。“下一段”只指脚本切分后接上的那一段。没有据此认定模拟器实际耗尽时限或重置。
3. [训练入口](https://github.com/jiawei415/RobustDecisionTransformer/blob/865fb60632153ed7d8a49e7941b675f026480006/algos/RIQL.py#L777-L828)在第 793 行调用转换器，设置 terminate_on_end=True，随后按原路径归一化。[缓冲区](https://github.com/jiawei415/RobustDecisionTransformer/blob/865fb60632153ed7d8a49e7941b675f026480006/algos/RIQL.py#L297-L333)将 terminals 转为浮点数存入 _dones，按索引抽出。[训练循环](https://github.com/jiawei415/RobustDecisionTransformer/blob/865fb60632153ed7d8a49e7941b675f026480006/algos/RIQL.py#L885-L890)调用 [train](https://github.com/jiawei415/RobustDecisionTransformer/blob/865fb60632153ed7d8a49e7941b675f026480006/algos/RIQL.py#L710-L737)，先用价值网络计算后继估值，再更新价值网络，把先前算出的估值和标记送入 [_update_q](https://github.com/jiawei415/RobustDecisionTransformer/blob/865fb60632153ed7d8a49e7941b675f026480006/algos/RIQL.py#L658-L682)。

### 在哪几行能看出差别

从[D4RL 数据地址表](https://github.com/Farama-Foundation/D4RL/blob/71a9549f2091accff93eeff68f1f3ab2c0e0a288/d4rl/infos.py#L288-L300)定位 [Walker2d 公共回放](https://rail.eecs.berkeley.edu/datasets/offline_rl/gym_mujoco_v2/walker2d_medium_replay-v2.hdf5)。固定文件 86,323,963 字节。另按分段终点和相同随机种子重建原始行号映射，逐项比对五个抽出字段。下表只统计有下一行、经开启选项转换后保留的记录。

| 数据范围 | 转换前 → 后 | 仅超时 | 原表标终止 | 两标记均假 |
| --- | ---: | ---: | ---: | ---: |
| 完整文件，补充对照 | 302,000 → 301,999 | 301 | 791 | 300,907 |
| 抽取 109 段后，用于更新 | 27,937 → 27,936 | 33 | 75 | 27,828 |

原文件末行只有超时标记，拼接表末行只有终止标记，均不进入转换结果。两表都没有同时置位的行。两表的仅超时行全部保留终止值 0，且转换器给出的后继与原文件为本步保存的 17 维后继至少一维不同。原表标终止的各行也有这个差别，但终止值为 1。两标记均假的各行后继逐元素相同。

### 四种条件，固定一次更新的起点

记奖励为 r，终止标记为 d，后继估值为 V。实测从 _update_q 返回时读取的目标，逐元素核对它等于把 r + (1 − d) × 0.99 × V 限制在 [−100, 1000] 内的结果。比较时复用同一批、原路径的均值与标准差、相同初始参数和新建的 Adam 优化器。两项改动都发生在抽出批次后。

| 附件中的键 | 终止标记 | 后继观测 | 第 440 行估值 | 第 440 行目标 |
| --- | --- | --- | ---: | ---: |
| next | 原样 | 拼接表下一行 | −0.028952 | 4.028366 |
| done | 仅超时置 1 | 拼接表下一行 | −0.028952 | 4.057028 |
| file | 原样 | 本行存档后继 | −0.045450 | 4.012033 |
| both | 仅超时置 1 | 本行存档后继 | −0.045450 | 4.057028 |

表中数值来自网络种子 0 的边界对照批。拼接表第 440 行是原文件第 196999 行，下一行却来自原文件第 22000 行。手算所用数值已四舍五入。两项改动都做时，目标和更新后的 Q 参数与只改标记逐元素相同。仅换后继时替换整批输入，包括原表标终止的记录。例如拼接表第 689 行，两种估值为 −0.027395 和 0.004737，原终止值为 1，四组目标均为 1.631046。普通行 0 的四组目标均为 1.027241。

为看清边界，每个网络种子各取一批 141 条，包含全部 33 条仅超时、75 条原表标终止和前 33 条普通记录。种子 0 至 4 各自比较，单改标记或单换后继，两种对照均使每批的 33 个超时目标发生变化，其余 108 个不变。每批只有 3 个样本在至少一个 Q 输出上出现损失斜率变化。这批刻意集中边界，不能拿来估算日常抽样比例。

### 目标变了，为什么参数可能不动

初试边界批和各种子首个命中批后，又对每个种子从头取前 32 个有放回随机批次，每批 256 条。下表只统计扩展后的这组批次，包含初试命中批，不重复计数。由原 sample_index 抽样，另复制 NumPy 随机状态重建索引并比对六个张量。每批都从相应种子的初始网络做一次更新，没有沿用前一批的训练结果。

| 种子 | 抽到仅超时记录的批数 | 其中目标改变 | 其中 Q 梯度及更新后参数改变 |
| --- | ---: | ---: | ---: |
| 0 | 7 | 7 | 1 |
| 1 | 10 | 10 | 0 |
| 2 | 10 | 10 | 1 |
| 3 | 4 | 4 | 2 |
| 4 | 7 | 7 | 0 |
| 合计 | 38 / 160 | 38 | 4 |

单改标记和单换后继相对原路径的批次计数相同，数值差异大小不同。其余 122 批的目标、Q 梯度和更新后 Q 参数均未变。命中的 35 批各有 1 条，3 批各有 2 条，共出现 41 次，去重只有 21 行。参数变化来自拼接表第 26418 行一次、第 11824 行三次。各批共享样本和初始权重，不能当作 160 次独立训练。

[这里的平滑 L1 损失](https://github.com/jiawei415/RobustDecisionTransformer/blob/865fb60632153ed7d8a49e7941b675f026480006/algos/RIQL.py#L365-L370)在 sigma 为 1 时，对每个 Q 输出的导数在取平均前等于把 Q 减目标的差限制在 [−1, 1] 内。误差若一直大于 1，或一直小于 −1，目标变动可以改变损失，导数却保持原值。逐项检查 5 个 Q 输出，在目标改变而参数不变的 34 批中，超时项在各版本的绝对误差均超过 1，斜率完全相同。

- 种子 0 第 3 批，第 9545 行。仅改标记后目标相差约 0.026550，损失从 1.971465 变到 1.971569，Q 梯度和参数最大绝对差均为 0。
- 同种子第 6 批，第 26418 行。仅改标记后目标相差约 0.026222，已有输出落在斜率会变化的区间，Q 梯度、更新后参数最大绝对差分别约为 0.00002050 和 0.00039682。

### 可推翻的条件和已有讨论

若指定依赖的转换函数不同、缓冲区重写了标记或训练时屏蔽这些行，就不能用原案推断这条路径。脚本分别比较函数正文、缓冲区实际内容和训练内部目标。若只换后继也改变了终止值为 1 的样本目标，上述掩码解释也要重查。

上游的 [#145](https://github.com/Farama-Foundation/D4RL/issues/145)、[#182](https://github.com/Farama-Foundation/D4RL/issues/182) 和 [#204 的讨论](https://github.com/Farama-Foundation/D4RL/issues/204#issuecomment-1463795988) 已涉及后继来源、文档和任务定义。这里补充的是一条具体下游调用链及其配对实测。继续估值可能符合某些任务的定义，存档后继也只是一种可测试的对照。对本次抽样之外的环境、其他预处理、别的依赖版本及开启扰动的实验需另核对。要谈长期影响，仍需还原实际数据、版本和配置，连续训练并在相同环境中评测回报。

### 复跑和附件

- [复核脚本](evidence/audit.py)按固定地址下载并核验 7 项输入的 SHA-256，再由 Python 语法树选取指定定义和训练入口第 789–873 行。运行原抽样、转换、归一化、缓冲、[网络定义](https://github.com/jiawei415/RobustDecisionTransformer/blob/865fb60632153ed7d8a49e7941b675f026480006/utils/networks.py)、训练方法与优化器。用 h5py 直接读取原数组，内存传递抽样结果，未读写模型文件。模拟器包装、环境播种和日志以空操作代替。仅把缓冲区容量缩到实际条数，未启动环境评测。
- [实测数据](evidence/results.json)含输入摘要、分段编号、转换计数、每批差值和 141 行示例。full 与 subset 分别是全表与抽段结果。examples 是种子 0 的边界批，i、raw、following 依次是拼接行、对应原行、拼接下一行对应的原行。draws 列出全部 160 批，tests 详列 5 个边界批和 38 个命中批。draw 从 1 开始，行号从 0 开始。各项差值相对 next，均按未舍入值统计。
- 在含 Python、NumPy、PyTorch、h5py 的环境中，从投稿目录运行下列命令。先检查脚本及它将执行的固定版本代码。首次下载需访问 GitHub 和 Berkeley，已有缓存可离线核验。输出另存，保留原件。

```sh
python -B evidence/audit.py --cache ../riql-cache --out ../riql-check.json
python -B evidence/audit.py --cache ../riql-cache --offline --out ../riql-offline.json
```

实测为 Windows、Python 3.13.9、NumPy 2.3.5、h5py 3.15.1、PyTorch 2.6.0+cu124，CPU 单线程。训练网络种子同时用于 NumPy 抽批。沿用配置中的无扰动和状态归一化，未归一化奖励。与仓库所列的 NumPy 1.21.6、h5py 3.8.0、PyTorch 1.8.1+cu101 有别，也未运行说明中的扰动示例。不同软件环境可能改变抽样、初始化及浮点结果。相同环境下空缓存和离线运行结果文件一致。

### 来源、独立性与披露

截至 2027-01-01，检查案页、公开证据目录和项目可检索的 PR，未找到同一 RIQL 路径的同批实测。建议作为 EVID-000208 的支持材料，沿用依赖组 d4rl-qlearning-done-flag。转换器和原线索同源，不主张独立复现或更改证据等级。

本次由 OpenAI Codex（GPT-6）辅助检索、核对代码、编写并执行脚本、分析、起草和检查互动材料。本人核对、利益关系及授权在投稿说明中单列。原创文档和脚本拟按 MITNC-1.0 提供，原创结果拟按 CC BY 4.0 提供。样例奖励取自 Justin Fu、Aviral Kumar、Ofir Nachum、George Tucker、Sergey Levine 等发布的 D4RL Walker2d 回放，已抽段重排并加入计算结果，遵循其[数据许可](https://github.com/Farama-Foundation/D4RL/blob/71a9549f2091accff93eeff68f1f3ab2c0e0a288/README.md#licenses)及 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。第三方代码保留原权利，仅提供引用与获取位置，不附源码、完整数据或模型。
