# 新主张 · https://www.roboticsproceedings.org/rss19/p016.pdf

## 一句话标题

ACT 训练只取四十个回合，动作标准化却用上了十个验证回合

## 一分钟读懂

机器人学双手插接时，先把动作减去平均值，再除以标准差，好让不同关节用相近的尺度学习。ACT 每组 50 次示范留 10 次作验证，选模型时看验证误差。公开程序算均值和标准差时却用了全部 50 次。用四套公开模拟数据实测，改成只用训练回合，68,000 个训练时间步每一步都至少有一个动作分量改变。验证示范没有直接进入训练批次，但它们影响了训练标签的数值。是否影响模型表现仍需另测。

## 原说法

ACT 论文说，测试时选验证损失最低的模型。公开程序把 50 次示范分为 40 次训练、10 次验证。本稿核查固定这 40 次训练数据，单独改变验证部分，训练程序读到的关节和动作数值会不会变。

## 动手核对

看人工操作的模拟插接任务。每回合 500 步，第一个动作分量在训练回合的均值约 0.02022，验证回合约 −0.04320。按 40 比 10 加权，合起来是多少？再把训练均值减去这个结果，除以合并标准差 0.10981。只用训练回合做标准化时，该均值本应是 0。

## 核对结果

合并均值约为 0.00754，训练部分标准化后的均值约为 0.116。原程序实际用了合并统计量。另做对照，只替换 10 个验证回合，四套数据各取 40 个相同的训练片段，共 160 个，关节输入和动作标签全部发生变化。仅用训练回合计算时，替换前后统计量逐位相同。

## 证据边界

论文没有明说必须只用训练数据估计尺度。整组统一尺度可能是有意选择。这里验证的是预处理依赖，不涉及测试任务泄漏。只读取公开模拟示范的数值列，未重训，也没有证据能确定最佳模型、成功率或排名会改变。

## 来源定位

https://www.roboticsproceedings.org/rss19/p016.pdf RSS 2023 正式版，第 5 页的模型选择及第 8 页表 II

https://github.com/tonyzhaozh/act/blob/742c753c0d4a5d87076c8f69e5628c79a8cc5488/utils.py#L79-L128 原版统计与回合划分

https://huggingface.co/datasets/lerobot-raw/aloha_sim_insertion_human_raw/tree/28d8b88ad3ae6bca8c1fb5b435170d61a66a93d4 原格式 0 至 49 号回合，动作第 0 列

## 调查记录

### 把模型选择与训练输入分开检查

[正式论文第 5 页](https://www.roboticsproceedings.org/rss19/p016.pdf#page=5)写明测试时采用验证损失最低的策略。第 8 页表 II 按脚本示范和人工操作分别报告两项模拟任务。正式 PDF 的 SHA-256 为 `8ba87afc999609ed38bf254aa974607aa2a838a812c50fc6b44d0d74052d4fb8`。另对照 [arXiv v1](https://arxiv.org/abs/2304.13705v1)，相关说明在第 4 页和第 8 页表 I。本文以正式版定位。

可直接检验的预期是，在训练下标、训练数组和抽取时刻不变时，若训练预处理不依赖验证部分，替换验证回合就不该改变训练片段。反过来，若均值虽用全体计算，进入数据集时却重新计算或被覆盖，单看均值源码也不能证明影响传到了训练输入。

### 从入口追到模型选择

以下为 [ACT 仓库](https://github.com/tonyzhaozh/act) 固定提交 `742c753c0d4a5d87076c8f69e5628c79a8cc5488` 的路径，核查于 2026 年 12 月 31 日。

1. [任务配置](https://github.com/tonyzhaozh/act/blob/742c753c0d4a5d87076c8f69e5628c79a8cc5488/constants.py#L3-L31)列出四组模拟数据，每组 50 个回合。人工插接每回合 500 步，另三组 400 步。
2. [训练入口](https://github.com/tonyzhaozh/act/blob/742c753c0d4a5d87076c8f69e5628c79a8cc5488/imitate_episodes.py#L24-L118)先设种子 1，再将数据集路径与全部回合数传给 `load_data`，并保存返回的统计量。[训练循环](https://github.com/tonyzhaozh/act/blob/742c753c0d4a5d87076c8f69e5628c79a8cc5488/imitate_episodes.py#L323-L356)才重新设训练种子，并根据验证损失更新最佳权重。
3. [数据函数](https://github.com/tonyzhaozh/act/blob/742c753c0d4a5d87076c8f69e5628c79a8cc5488/utils.py#L79-L128)随机排列回合后按 80% 分开。训练和验证使用的回合编号没有交集。统计函数仍收到总数 50，按数字文件名依次读入全部回合。对每个关节和动作分量沿回合、时间两维求均值与样本标准差，标准差最低为 0.01。
4. [取样函数](https://github.com/tonyzhaozh/act/blob/742c753c0d4a5d87076c8f69e5628c79a8cc5488/utils.py#L24-L76)按上述统计量对状态及动作做标准化。两个数据集对象引用同一份统计量。[评测入口](https://github.com/tonyzhaozh/act/blob/742c753c0d4a5d87076c8f69e5628c79a8cc5488/imitate_episodes.py#L171-L180)也加载已保存的数值。

主程序的配置、检查点选择及推理入口是静态核对。实际执行了原始 `set_seed`、`load_data`、`get_norm_stats` 和 `EpisodicDataset.__getitem__`。没有运行神经网络或优化器。

### 四套原始格式数据及顺序核对

[作者说明](https://github.com/tonyzhaozh/act/blob/742c753c0d4a5d87076c8f69e5628c79a8cc5488/README.md#L6-L13)链接模拟器和示范。数值复算采用 LeRobot 公开的原格式归档，以下每组固定两个版本。不能证实它们与论文作者当年机器上的副本逐字节相同。

- [aloha_sim_transfer_cube_human 原格式](https://huggingface.co/datasets/lerobot-raw/aloha_sim_transfer_cube_human_raw/tree/bd7d4b46c3b72deb44a26c776d76f6281b51bb77) 和[数值转存版](https://huggingface.co/datasets/lerobot/aloha_sim_transfer_cube_human/tree/6a43d500f101255823a9d2b9dc244eeb01a2cd31)
- [aloha_sim_transfer_cube_scripted 原格式](https://huggingface.co/datasets/lerobot-raw/aloha_sim_transfer_cube_scripted_raw/tree/6d6d1f4868d80ae9130189a968b43ab00487e549) 和[数值转存版](https://huggingface.co/datasets/lerobot/aloha_sim_transfer_cube_scripted/tree/c5467ba9059e4c65f27775ced212076980a173fb)
- [aloha_sim_insertion_human 原格式](https://huggingface.co/datasets/lerobot-raw/aloha_sim_insertion_human_raw/tree/28d8b88ad3ae6bca8c1fb5b435170d61a66a93d4) 和[数值转存版](https://huggingface.co/datasets/lerobot/aloha_sim_insertion_human/tree/cc571a3c661df81b566dbfde3d5c1e85fcdf7884)
- [aloha_sim_insertion_scripted 原格式](https://huggingface.co/datasets/lerobot-raw/aloha_sim_insertion_scripted_raw/tree/43c4887317bfd75800a71c33d33952e176c83cca) 和[数值转存版](https://huggingface.co/datasets/lerobot/aloha_sim_insertion_scripted/tree/8ab660912970111cbb26738b11458e6fc4a4aed1)

主核查按 `episode_0.hdf5` 到 `episode_49.hdf5` 的数字顺序。对每个文件只请求开头的 71,584 或 88,384 字节。用 HDF5 元数据确认模拟标记、实际数组位置、形状和类型，读取完整的关节位置、关节速度和动作。程序在内存中按原有键名提供这些原值。相机读取接口用单像素空白占位，图像不进入统计或数值对照，不据此检查视觉分支。原始列的校验值按每组的回合、字段、时间及分量顺序计算，采用小端 float32。

转存版按文件名字符顺序排成 0、1、10、11 等。把顺序还原后，200 个回合的关节位置与动作数组逐字节一致。两版直接套同一组编号会挑出不同回合。按原入口种子 1，数值编号下验证回合是 0、5、8、9、11、12、15、16、37、43。若误用转存行序，对应的原回合为 0、2、13、16、17、19、22、23、42、48，只有 0 和 16 重合。下文数字全部按原格式重算。

### 全部 85,000 步的数值核查

每组分别调用原函数处理全部 50 个回合，以及仅含相同 40 个训练回合的映射。后者只重排文件访问表，不改变单回合内容。另用双精度逐列核对两次计算及标准差下限。四组各有 14 个关节位置分量和 14 个动作分量。计算训练原值使用两套统计量标准化后的绝对差，按所有实际动作分量取平均。没有把补齐长度用的零动作算入。

| 模拟示范 | 总步数 | 训练步数 | 动作平均绝对差 | 动作最大绝对差 |
| --- | ---: | ---: | ---: | ---: |
| 人工插接 | 25,000 | 20,000 | 0.03323 | 0.15818 |
| 脚本插接 | 20,000 | 16,000 | 0.01341 | 0.14333 |
| 人工转移方块 | 20,000 | 16,000 | 0.02364 | 0.26713 |
| 脚本转移方块 | 20,000 | 16,000 | 0.01183 | 0.10260 |

这些都是无量纲的标准化数值差。以「至少一个分量绝对差大于 0.00001」计，动作和关节位置各自都有 68,000 个训练时间步达标。单个分量也可能保持相同。例如脚本转移方块数据中，14 个动作分量只有 6 个的均值变化超过 0.000001。诊断阈值只用于避免把浮点末位当成差异，不能当作机器人的控制误差容限。

以人工插接的动作第 0 列为例。40 个训练回合的均值是 0.020220092，10 个验证回合的均值是 −0.043201196。每个回合等长，按四比一加权约为 0.00753583。原程序输出 0.007535835，合并标准差为 0.109806173。训练部分标准化后的均值约为 0.115515。只用训练回合计算时，该列的标准差为 0.111564226，训练均值经标准化后约为零。

### 只改留出数据的对照

保持回合总数和种子。用按数字排序最靠前的十个训练回合的副本替换验证槽位。这是专门设置的干预，未修改发布数据。在训练部分保持每个原值不动。原始统计函数只要仍接收 50 个回合，两类均值和两类标准差就都会改变。把统计范围限定为那 40 个训练回合，四组统计量均逐位不变。

在每组的 40 个训练回合各取一段，原组与干预组的第 j 对都使用 NumPy 种子 200+j，j 从 0 开始。比对两次填充掩码、实际的起始关节输入和未填充动作。160 对都满足掩码相同，关节和动作各有分量差值超过 0.00001。还按原始数值和当次统计量反算返回值。这个对照只检验数值依赖。训练片段未直接包含留出回合，也不能据此推断验证损失必然偏低。

### 查重、复算与许可

核查了项目公开议题、登记库、待办和历史投稿。PIR-2026-000113 对应的 [#171](https://github.com/stlin256/paper-broadside/pull/171)检查时间集成时对零值的处理，本稿只检查训练前的标准化。未找到针对这四个公开文件集合并统计的同项登记。检索不能保证从未有人提及这一做法。

[审计脚本](evidence/audit.py) 和[结果清单](evidence/results.json)提供原始列与转存文件校验值、固定来源、逐维和逐组数值。在稿件目录执行以下命令。首次执行需要原站支持分段读取，后续可复用已验证的本地数值缓存。不同硬件的浮点归约末位可能略有差别，应先核对回合划分、容差和计数。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install numpy==2.3.5 torch==2.8.0 h5py==3.14.0 pyarrow==22.0.0
.venv/bin/python evidence/audit.py --cache .act-cache --out recomputed.json
```

只公开原创文字、复算程序、派生统计和来源清单。原始动作、图像及第三方实现不随稿分发，各自保留原许可。OpenAI Codex（GPT-6）完成版本核对、代码调用、对照计算、写作及自查，未进行独立第三方科学复核。利益关系待投稿人声明。原创文档与代码采用 MITNC-1.0，原创汇总数据采用 CC BY 4.0。
