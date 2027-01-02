# 新主张 · https://proceedings.neurips.cc/paper/2021/file/7f489f642a0ddb10272b5c31057f0663-Paper.pdf

## 一句话标题

Decision Transformer 的 Atari 训练代码把上一局的时间写进下一局首步

## 一分钟读懂

模型要根据过去的动作和所在时间决定下一步。新的一局开始时，程序评测从 0 计时。把四个游戏的 40 局真实回放分别交给原训练数据代码，每组第一局从 0 开始，其余 36 局却都到第二步才回到 0。例如同一局打砖块，只换前一局，起始时间就从 2,363 变为 1,663。动作和回报没有变化。这里用的是后来公开的回放，说明代码会产生这样的训练输入，不能据此断定论文得分有变化。

## 原说法

论文第 3 节给各个时刻加入时间编码。Atari 评测代码每局从 0 开始，训练时按一段动作的起始时间查表。这里核对一个局部条件，同一局的首步编号是否也从 0 开始，换掉前一局能否改变它。

## 动手核对

真实打砖块回放第一局有 2,363 个动作，从 0 数，占第 0 到 2,362 行，下一局首行是 2,363。程序给第 0 到 2,363 行依次写入同号时间，下一段从第 2,364 行才写 0。第二局前两个动作会读到哪两个数？把前一局改成 1,663 步再算一次。

## 核对结果

原代码返回 2,363、0，换掉上一局后返回 1,663、0。按本局从零计时都应为 0、1。四组共 78,763 个动作。实际遍历训练数据集的 78,343 个索引，有 70,330 个读出的起始时间不同于本局步数。去掉重复窗口后仍有 69,242 个。

## 证据边界

用后续 Minari 数据验证代码，未取得当年原始训练回放。位置表还叠加窗口内位置，不同编号也可能学到相近表示。只核查输入时间，不把这些窗口算作错误动作。未运行游戏、重训模型或改算成绩。

## 来源定位

https://proceedings.neurips.cc/paper/2021/file/7f489f642a0ddb10272b5c31057f0663-Paper.pdf NeurIPS 2021 定稿第 3–4 页第 3 节

https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/create_dataset.py#L52-L102 回合边界与时间赋值

https://minari.farama.org/main/datasets/atari/breakout/expert-v0/ 第 0、1、2 局，按文件编号顺序

## 调查记录

### 检验同一局能否独立计时

[NeurIPS 2021 正式论文](https://proceedings.neurips.cc/paper/2021/file/7f489f642a0ddb10272b5c31057f0663-Paper.pdf#page=4)说明每个时间步有一份时间表示，同一步的回报、状态和动作共享时间信息。正式版第 4 页的算法示例针对连续动作，不能把示例逐行当作 Atari 实现。本稿的零起点依据来自 [Atari 评测循环](https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/mingpt/trainer_atari.py#L181-L218)，它每次开始新回合给模型传入零，再按当前步数更新。训练侧另有回合时间表，值得检查它是否也从当前回合计时。

判断条件是，保持一局的全部数据不变，只替换它前面那一局的长度。如果本局首步的全局时间索引因此改变，就不可能单由本局已经经过的步数决定。若偏差只存在于多分配的空位置、只在回合结束之后、或在训练数据集输出前被覆盖，就不足以说明训练输入会变。

### 版本与数据范围

正式论文 PDF 的 SHA-256 为 `075d32eba700062cef24a6f6138432e2584cc1770518092add54e407ce0a5b31`。[补充材料 A.1 表 7](https://proceedings.neurips.cc/paper/2021/file/7f489f642a0ddb10272b5c31057f0663-Supplemental.pdf#page=1) 给出上下文长度。固定代码 `e2d82e68f330c00f763507b3b01d774740bee53f` 的[四个训练命令](https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/run.sh#L1-L20)与表格一致。Pong 使用 50 步，另三个环境使用 30 步。

[原复现说明](https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/readme-atari.md) 采用 DQN 回放。本次未能从所列原始存储地址取得那批文件，不能声称复现了训练中实际出现的比例。转用 [Farama Minari 固定版](https://huggingface.co/datasets/farama-minari/atari/tree/9bb759a7fcc0c720f944307ba4e5c3e0acac59bf)同名环境的 expert-v0 文件。每份取完整 10 局，按 HDF5 的数字编号排序。每局只有最后一行动作带终止标记，没有截断标记。文件由另一种策略采集，边界也未必与 DQN 的生命损失处理相同。这里用这些真实长度和序列检验一个适用于任意连续两局的索引条件。

| 数据 | 总动作数 | 首局长度 | 训练数据集索引数 | 时间不符的索引数 | 不重复起点中时间不符的数量 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Breakout](https://huggingface.co/datasets/farama-minari/atari/tree/9bb759a7fcc0c720f944307ba4e5c3e0acac59bf/breakout/expert-v0/data) | 23,075 | 2,363 | 22,985 | 20,622 | 20,390 / 22,724 |
| [Pong](https://huggingface.co/datasets/farama-minari/atari/tree/9bb759a7fcc0c720f944307ba4e5c3e0acac59bf/pong/expert-v0/data) | 14,790 | 1,864 | 14,640 | 12,776 | 12,384 / 14,199 |
| [Qbert](https://huggingface.co/datasets/farama-minari/atari/tree/9bb759a7fcc0c720f944307ba4e5c3e0acac59bf/qbert/expert-v0/data) | 18,188 | 1,515 | 18,098 | 16,583 | 16,351 / 17,837 |
| [Seaquest](https://huggingface.co/datasets/farama-minari/atari/tree/9bb759a7fcc0c720f944307ba4e5c3e0acac59bf/seaquest/expert-v0/data) | 22,710 | 2,271 | 22,620 | 20,349 | 20,117 / 22,359 |

### 两处用到同一个边界的地方

[数据生成代码](https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/create_dataset.py#L46-L102)先把当前状态添加到列表，遇到终止标记时记下列表此时的长度 i。用从零开始的行号表示，上一局最后一个动作的下标是 i−1。存在下一局时，它的第一行就是 i。

- 计算剩余回报的循环用到 i 之前为止，下一段从 i 开始。对四份真实数据按局反向累加的结果与原程序逐行相等。
- 时间循环把 i 也写进上一段，下一段从 i+1 开始。于是只有第一局时间从首行开始，新局从第二行才写 0。对第一局长度为 L 的一对回合，第二局开头得到 L、0、1。第三局及以后，首行得到前一局长度减一，因为前一段的时间写入本身已经晚了一行。

在 Breakout 实际数据中，前三局长度为 2,363、2,956、1,663。原函数为这三局首步写入 0、2,363、2,955。第二局之前有 2,363 步并不等于第二局已经过了 2,363 步。原程序分配的时间数组比动作数多 1 项。本稿完全排除最后那项后，在 78,763 个真实动作上仍有 70,750 个编号与局内从零计时不符。

### 这些值是否进入训练窗口

原[训练数据集类](https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/run_dt_atari.py#L39-L77)返回每个窗口起点的一项时间值。靠近回合末尾时可能把窗口向前移，因此多个请求索引可以指向相同的窗口。代码的长度定义减去的是三倍上下文长度。这里逐个遍历其实际暴露的索引，不把动作总数当作窗口数。

复算执行原 `create_dataset` 和 `StateActionReturnDataset.__getitem__` 函数体。把 Minari 保存的动作、奖励、终止位通过内存适配器送到回放读取接口。每环境用一个按序回放的缓冲区，读取总步数等于文件实际长度。原函数在发现终止时先检查剩余预算再递减，因此传入 9 以读足 10 局。逐个核实边界就是终止标记下标加 1。没有取作者的 50 个缓冲区随机抽样序列。

图像不参与时间赋值。输入接口的像素位置用原始行号作标记，只用于确认返回窗口实际从哪里开始，并没有把这些标记送给模型。所有窗口均处在一个回合内。每个窗口的动作和剩余回报与原始序列、独立回报计算逐项一致。所有回合都比窗口长，故没有把短局处理的问题混进来。

78,343 个请求中有 70,330 个读到的时间与对应窗口起点在本局的下标不同。按环境和实际窗口起点去重，77,119 个不同窗口中有 69,242 个。核对[模型取值位置](https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/mingpt/model_atari.py#L220-L259)可见，它用这个参数索引全局时间嵌入，再加上窗口内的位置嵌入。模型端是源码追踪。没有调用有权重的策略或测量输出差异。

### 三个对照

1. 每份文件第一局的所有可取窗口均与本局时间相符，排除所有行统一偏一的解释。
2. 交换 Breakout 第 0 局和第 2 局，保持第 1 局原样。第 1 局首个 30 步窗口的动作与剩余回报在交换前后逐项相同，训练接口返回的时间却从 2,363 变为 1,663。仅仅把起点约定由 0 改成 1 也解释不了这一变化。
3. 保持原始数据集类不变，只把时间数组替换为各局各自从 0 开始再拼接的向量。遍历相同索引后，与实际局内起点不符的计数为零。这是诊断对照，不推断替换后分数一定提高。

### 查重及复算

截至 2026 年 12 月 31 日，核查了上游议题、相关实现、登记库、任务列表和历史 PR。本站同论文 [#408](https://github.com/stlin256/paper-broadside/pull/408) 核对按回报选取部分轨迹的预算条件，与本文 Atari 回合时间的写入及读取不同。没有查到同项登记或消除这处下标影响的修订。检索范围有限。

在稿件目录运行，首次执行需从公开归档读入四个 HDF5 文件。运行程序只取数值字段。脚本校验来源哈希，结果应与附件一致。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install numpy==2.3.5 torch==2.8.0 h5py==3.14.0
.venv/bin/python evidence/audit.py --cache .dt-cache --out recomputed.json
cmp recomputed.json evidence/results.json
```

[程序](evidence/audit.py)为原创复算脚本。[结果](evidence/results.json)只附数据来源、校验值、长度与派生计数，不发布任何游戏画面、回放序列、上游代码或权重。原始材料按各自权利条件使用。OpenAI Codex（GPT-6）完成核对、代码调用、统计、撰写与自查，未作独立第三方复核。利益关系待投稿人声明。原创文字和程序采用 MITNC-1.0，原创汇总采用 CC BY 4.0。
