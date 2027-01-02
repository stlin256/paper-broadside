# 新主张 · https://arxiv.org/abs/2303.04137v5

## 一句话标题

Diffusion Policy 的推块实验，206 条示范中只有 90 条进入训练批次

## 一分钟读懂

机器人看人推一个 T 形物块，学着把它放进目标轮廓。论文任务表列出 200 条示范，作者的公开数据包有 206 条。照着三份实验配置运行原抽样程序，每轮只有 90 条示范进入训练批次，另外 116 条进了验证集。原因是程序先留出 4 条，再限制训练最多用 90 条，最后把训练之外的都归入验证集。九份公开日志的批次数与这套规则吻合。表格可能只在介绍数据规模，照表估算训练量会高估。

## 原说法

论文第 7 页表 3 在模拟推块任务 Push-T 的人工示范栏列出 200。作者提供了复现实验的配置和日志。这里检查训练程序实际从多少条示范切片，以及配置中的 2% 验证比例是否等于最终划分。

## 动手核对

数据包有 206 条示范，先把 206 乘 2% 并取最近整数，再把剩余示范中的 90 条交给训练。验证集最后取训练集合的补集，共有几条？在低维卷积配置里，这 90 条共 11,356 步，每条切出比步数少 7 个窗口。每批装 256 个，不足一批也保留，一轮有几批？

## 核对结果

先留 4 条，余下 202 条中只取 90 条训练，验证共有 116 条。训练窗口为 11,356 减去 90 乘 7，等于 10,726 个，共 42 批。原抽样器与三份对应日志均给出 42 批。另两种配置分别为 45 和 168 批，九份日志前缀的 207 个完整轮次全部吻合。

## 证据边界

表格可能是数据规模的概述，限制训练量也可能是有意设计。90 条指直接进入训练批次的示范，标准化还可读取整包。日志能核对每轮批次量，不能单独证明所选示范的身份。未重训、未比较成功率，也不涉及真机推块。

## 来源定位

https://arxiv.org/abs/2303.04137v5 2024 年 3 月 14 日版，第 7 页表 3 的 Simulation Benchmark

https://diffusion-policy.cs.columbia.edu/data/experiments/low_dim/pusht/diffusion_policy_cnn/config.yaml 低维卷积配置第 95–103 行，训练上限 90

https://github.com/real-stanford/diffusion_policy/blob/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/dataset/pusht_dataset.py#L29-L64 先限训练数，再以补集得到验证集

## 调查记录

### 要核对的三种计数

核对对象是 Diffusion Policy 在模拟器中的 Push-T。论文[期刊版 PDF 第 7 页](https://diffusion-policy.cs.columbia.edu/diffusion_policy_ijrr.pdf#page=7)和 [arXiv v5](https://arxiv.org/pdf/2303.04137v5#page=7) 的表 3 都把这一行的熟练人工示范数列为 200。表格另有真实机器人任务，本文不混用两行。论文没有在这一栏承诺每轮使用全部 200 条。真正需要区分的是数据包里有什么、哪些示范能生成训练窗口、哪些示范会进入验证抽样。

反向检查有三项。如果实际发布的实验配置覆盖了仓库的默认上限，不能从默认配置判断。若验证集保留最初留出的下标，也不能用 206 减 90。若正常读取整包同样能产生相同的日志步数，还需另找证据区分两种解释。

### 固定输入和真实入口

[官方 README](https://github.com/real-stanford/diffusion_policy/blob/5ba07ac6661db573af695b419a7947ecb704690f/README.md#L26-L44)介绍实验配置和训练记录，[数据说明](https://github.com/real-stanford/diffusion_policy/blob/5ba07ac6661db573af695b419a7947ecb704690f/README.md#L106-L126)给出 Push-T 下载方式。本次直接读取[公开数据包](https://diffusion-policy.cs.columbia.edu/data/training/pusht.zip)，SHA-256 为 `63d52a114a3f010861f0181309d165b7d69133ccae426ece2fc94caed147bdf9`。其中的 `pusht_cchi_v7_replay.zarr/meta/episode_ends` 有 206 个累积终点。相邻差分得到每条长度，最短 49 步、最长 246 步，合计 25,650 步。状态、关键点和动作数组的步数完全一致。

固定仓库提交 `5ba07ac6661db573af695b419a7947ecb704690f`。下表链接到下载的具体实验配置和每组第一份日志。每组另外两份的地址、所有文件的长度和校验值都在附件中。

| 配置与对应记录 | 窗口长 | 每批窗口数 | 训练窗口数 | 验证窗口数 | 原配置每轮批数 | 去掉上限后的每轮批数 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [低维卷积](https://diffusion-policy.cs.columbia.edu/data/experiments/low_dim/pusht/diffusion_policy_cnn/config.yaml) · [日志](https://diffusion-policy.cs.columbia.edu/data/experiments/low_dim/pusht/diffusion_policy_cnn/train_0/logs.json.txt) | 16 | 256 | 10,726 | 13,482 | 42 | 93 |
| [低维 Transformer](https://diffusion-policy.cs.columbia.edu/data/experiments/low_dim/pusht/diffusion_policy_transformer/config.yaml) · [日志](https://diffusion-policy.cs.columbia.edu/data/experiments/low_dim/pusht/diffusion_policy_transformer/train_0/logs.json.txt) | 10 | 256 | 11,266 | 14,178 | 45 | 98 |
| [图像卷积](https://diffusion-policy.cs.columbia.edu/data/experiments/image/pusht/diffusion_policy_cnn/config.yaml) · [日志](https://diffusion-policy.cs.columbia.edu/data/experiments/image/pusht/diffusion_policy_cnn/train_0/logs.json.txt) | 16 | 64 | 10,726 | 13,482 | 168 | 372 |

三份配置的 `task.dataset` 都写明随机种子 42、验证比例 0.02 和 `max_train_episodes=90`。用的是数据集自己的种子。核对训练入口时还检查了每批大小、梯度累积及是否提前截断训练批次。训练入口见[低维卷积](https://github.com/real-stanford/diffusion_policy/blob/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/workspace/train_diffusion_unet_lowdim_workspace.py#L73-L97)、[低维 Transformer](https://github.com/real-stanford/diffusion_policy/blob/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/workspace/train_diffusion_transformer_lowdim_workspace.py#L71-L99)和[图像卷积](https://github.com/real-stanford/diffusion_policy/blob/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/workspace/train_diffusion_unet_hybrid_workspace.py#L70-L96)。

### 运行原始分组和窗口程序

从固定源码选取[低维类](https://github.com/real-stanford/diffusion_policy/blob/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/dataset/pusht_dataset.py#L12-L79)和[图像类](https://github.com/real-stanford/diffusion_policy/blob/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/dataset/pusht_image_dataset.py#L13-L71)的构造、验证划分和长度方法，运行原始[抽样器](https://github.com/real-stanford/diffusion_policy/blob/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/common/sampler.py#L7-L159)的两个掩码函数、窗口构造和逐窗取样。仅跳过即时编译装饰器。存储适配器从 ZIP 内按块解码上述三个数值数组及终点，用原始终点和数值供抽样器读取。图像配置也使用真实动作，不解码图像。另构造 PyTorch 数据加载器核对长度。未启动优化器、环境或网络。

1. 初始验证掩码选出 4 条，训练候选有 202 条。
2. 对后者无放回抽到上限 90 条。三份配置的最终训练掩码逐字节一致，包含 11,356 个原始时间步。
3. `get_validation_dataset` 反转最终训练掩码。原先的 4 条和被上限排除的 112 条共同进入验证集合，总计 116 条、14,294 步，占示范条数约 56.31%。训练与验证的直接抽样集合不重叠。
4. 遍历所有窗口，按左右端点反查所属示范，再按原始动作数组核对窗口内容及填充部分。没有发现越过边界的窗口。单独检查每条示范贡献的窗口数，排除某些短示范根本没有被切到的情况。

三份配置都允许前补 1 步、后补 7 步。长度为 L 的示范，窗口长为 H 时，起点从 −1 到 L−H+7，包括两端，共 L−H+9 个窗口。故 H 为 16 时每条减 7，H 为 10 时每条减 1。低维 Transformer 因此有 11,356−90=11,266 个训练窗口。44 批最多容纳 11,264 个，余下 2 个构成第 45 批。

### 用已经公开的训练日志反查

训练入口在非末批写一行，末批信息与该轮评估合成一行，见[低维卷积的写入分支](https://github.com/real-stanford/diffusion_policy/blob/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/workspace/train_diffusion_unet_lowdim_workspace.py#L184-L299)。三个入口都按批递增 `global_step`。对每个配置的 `train_0`、`train_1`、`train_2` 分别取开头 131,072 字节。丢弃最后可能不完整的一行，并且只算后面已经出现下一轮的完整轮次。核对步号连续、轮号非递减和各行含训练损失。三个低维卷积前缀各有 31 个完整轮次，低维 Transformer 各 30 个，图像卷积各 8 个，共 207 个。

程序换掉单一配置项，取消训练数上限，保持最初 4 条验证不变。低维卷积此时有 23,804 个训练窗口，批数变成 93，另外两项见表。三个对照均不符合相应公开日志。此对照没有把总数 206 强行改成表格的 200。不同数据和参数组合也可能恰好产生同一批数，日志不能证明每次运行的文件内容或所用提交。

### 其他解释及相关记录

[上游讨论 #128](https://github.com/real-stanford/diffusion_policy/issues/128)已问过为何上限是 90。本次在这一线索之外，运行了两种数据类，确认验证补集实际扩大到了 116 条，并用真实窗口数和九份日志检验训练上限是否只停留在配置中。未确认实验设计动机。另需注意[低维标准化](https://github.com/real-stanford/diffusion_policy/blob/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/dataset/pusht_dataset.py#L66-L73)和[图像标准化](https://github.com/real-stanford/diffusion_policy/blob/5ba07ac6661db573af695b419a7947ecb704690f/diffusion_policy/dataset/pusht_image_dataset.py#L60-L69)能访问整个回放缓冲区，不能由此宣称其余 116 条完全没被训练流程读取。

截至 2026 年 12 月 31 日，检索了登记库、任务、已有 PR 和议题。同一论文已登记的 PIR-2026-000033、000086、000091 分别讨论 Kitchen 提升比例、摘要平均提升和检查点汇总。本稿核对的是训练与验证数据的数量及实际每轮步数。没有把原训练日志当成另一组独立实验。未重跑模型或建立训练量与结果之间的因果关系。

### 复算和材料

从本稿目录执行。程序对公开数据、配置、代码和日志前缀逐一校验 SHA-256，只从原站读取必要的字节。若日志变动或服务器不再响应指定区间就中止。输出数值逐项保存在 [results.json](evidence/results.json)，复算入口为 [audit.py](evidence/audit.py)。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install numpy==2.3.5 torch==2.8.0 numcodecs==0.13.1 PyYAML==6.0.2
.venv/bin/python evidence/audit.py --cache .pusht-cache --out recomputed.json
cmp recomputed.json evidence/results.json
```

只提交原创说明、脚本和派生汇总，不附原始图像、动作数据、第三方代码、模型权重或日志全文。第三方资料保留各自权利。OpenAI Codex（GPT-6）完成检索、程序、复算、写作与同一流程内的自查，未进行独立第三方复核。利益关系待投稿人声明。原创代码和文档按 MITNC-1.0 提供，原创汇总数据按 CC BY 4.0 提供。
