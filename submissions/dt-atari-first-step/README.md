# 支持 · PIR-2027-000021

## 一句话标题

打砖块回放逐局归零，更新一次后首步概率微变，排名第一的动作没变

## 一分钟读懂

Decision Transformer 从游戏回放里学下一步怎么做。它给每段训练画面标上起始时间。打砖块的第一局走了 2,363 步，第二局刚开始，公开代码却给开头这段标了 2,363，往后挪一步才标 0。我们用 Minari 的 10 局回放，固定画面、动作和奖励，只改成每局从 0 开始计时。让两版模型各学一次，再给它们看同一张开局画面。后九局的对照里，四个动作的概率分布都有细微差别，每对模型中排第一的动作都相同。没有实测游戏得分。

## 原说法

原证据 EVID-000270 发现，训练时新一局的开头沿用了上一局的时间，评测时却从 0 开始。原核查追踪到模型会用这个编号查表，尚未运行模型。改动编号后，开局的动作概率会变多少？

## 动手核对

取第二局开头的 30 步，随机种子固定为 123。只用这段回放更新一次，再看首步。排第一的动作在原版中概率为 46.7076%，逐局归零后为 46.7016%。用前一个数减去后一个数，差距到 0.01 个百分点了吗？

## 核对结果

按显示值相减，差 0.0060 个百分点，低于 0.01。在后九局中，每局用 3 个种子、2 种取段方式，共 54 对，首步概率分布都变了，最高概率动作都没变。第一局本来就从 0 开始，6 对结果完全相同。

## 证据边界

起始时间决定哪一行参数得到更新。模型还保留段内位置，更多训练可能减弱或放大差异。各局预处理后的首帧相同，选段有重叠。这里用的是后来的 Minari 回放，未用论文的 DQN 回放完整训练。按概率抽取动作时，首选相同也不能保证抽到同一个动作。

## 来源定位

https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/create_dataset.py#L93-L102 作者代码的时间赋值。https://stlin256.github.io/paper-broadside/cases/PIR-2027-000021/#reader-EVID-000270 原证据的第二局首段。概率来自本次附件 results.json，查 trials 中 episode 为 1、seed 为 123、batch_size 为 1 的记录，动作编号 1。

## 调查记录

### 补充哪一环证据

Lili Chen、Kevin Lu 等，*Decision Transformer: Reinforcement Learning via Sequence Modeling*，NeurIPS 2021。[原案](https://stlin256.github.io/paper-broadside/cases/PIR-2027-000021/)书目为 [arXiv:2106.01345v1](https://arxiv.org/abs/2106.01345v1)，这里核对的是 [NeurIPS 定稿第 4 页 §3、第 5 页表 1](https://proceedings.neurips.cc/paper/2021/file/7f489f642a0ddb10272b5c31057f0663-Paper.pdf#page=4) 和[补充材料第 1 页表 7](https://proceedings.neurips.cc/paper/2021/file/7f489f642a0ddb10272b5c31057f0663-Supplemental.pdf#page=1)。论文说明模型会加入时间信息，在最近若干步中学习预测动作。使用哪种切片边界是实现问题。

[@daemonx666 的原始核查](https://github.com/stlin256/paper-broadside/blob/6be980d4edbf82cea9549646f0daace472179983/submissions/decision-transformer-atari-timestep/README.md) 用行号标记状态，追踪四款游戏的训练窗口。[维护者登记说明](https://github.com/stlin256/paper-broadside/pull/532#issuecomment-8278431894) 留下了关于原回放、策略输出和成绩的问题。本稿沿用其中的 Breakout 数据和作者代码，解码画面、运行模型并追踪一次参数更新。与 EVID-000270 共享依赖，建议关联原证据并沿用组 `decision-transformer-atari-e2d82e68`。只回答在这组受控条件下输出能否改变。

**判据**　使两版在同一次预测时读入相同的开局状态、目标回报和时间 0，比较四个动作的概率。如果更新后两版的概率向量完全相同，就没有观察到输出差异。如果更新前已经不同，或更新后除全局时间表外还有其他参数不同，就不能把差异单独归因于本次查表对照。

### 从第二局的两个窗口推到模型输出

固定作者仓库 [e2d82e68](https://github.com/kzl/decision-transformer/tree/e2d82e68f330c00f763507b3b01d774740bee53f/atari)。下标从 0 开始，正文的“第二局”对应结果文件的 `episode=1`。

1. [数据生成第 51–102 行](https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/create_dataset.py#L51-L102) 在读到终止标记后记下累计行数 i。上一局的最后一行是 i−1。剩余回报统计到 i 之前，时间却多写到 i，下一段从 i+1 才归零。第一局长 2,363 步，所以第二局的前两行编号是 2363 和 0。第三局起，首行编号为前一局长度减 1，因为上一段自身也晚了一行才开始。对照组只把时间数组换成逐局从 0 计数的序列。
2. [训练窗口第 49–66 行](https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/run_dt_atari.py#L49-L66) 每窗仅读一个起始编号。用 A 表示本局第 1 至 30 步，B 表示第 2 至 31 步。第二局中原版 A、B 分别读第 2363、0 行，对照版分别读第 0、1 行。
3. [模型第 129–144 行](https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/mingpt/model_atari.py#L129-L144) 把全局时间表 G 初始化为零。[前向计算第 220–281 行](https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/mingpt/model_atari.py#L220-L281) 对每个输入位置 j 加上 G[t] 和段内位置向量 P[j]。所以即使时间编号 t 不同，第一次前向计算拿到的 G[t] 也相同。
4. 反向传播时，某行 G[k] 的梯度是所有起始编号为 k 的窗口对该行的梯度之和。记同一批次中 A、B 各自的贡献为 gA、gB，已含损失的平均因子。在第二局，只用 A 时，原版第 0 行梯度为 0，对照版为 gA。把 A、B 放在同一批时原版第 0 行梯度为 gB，对照版为 gA。因此即使两版都更新第 0 行，它们也可能学到不同的值。
5. [评测第 161–162、182–189 行](https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/mingpt/trainer_atari.py#L161-L189) 在 Breakout 开局传入目标回报 90 和时间 0。[采样函数第 45–57 行](https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/mingpt/utils.py#L45-L57) 把模型输出转成概率再抽样。本稿调用模型首步分支并按温度 1 计算 softmax，到四个概率为止，未执行抽样和环境交互。

### 输入和配对方法

- [Minari Breakout expert-v0](https://minari.farama.org/datasets/atari/breakout/expert-v0/) 由 PPO 策略采集。[固定文件 9bb759a7](https://huggingface.co/datasets/farama-minari/atari/tree/9bb759a7fcc0c720f944307ba4e5c3e0acac59bf/breakout/expert-v0/data) 共 10 局、23,075 步。检查每局最后一步是唯一终止点，没有截断。按各局奖励反向累加，逐行核对训练时的剩余回报。
- 每局解码前 31 张 JPEG，转灰度，双线性缩放到 84×84，叠最近四帧，开局不足处补零。其余图像用占位值，断言两个实测窗口没有引用占位图像。通过单缓冲区内存适配器顺序提供动作、奖励、终止和状态。按上游先检查配额再递减的顺序传入 9，读足 10 局。
- [脚本](evidence/audit.py) 提取固定源码中的 `create_dataset`、`StateActionReturnDataset` 和 `TrainerConfig`，加载原版模型模块，运行 GPT、交叉熵及模型配置的 AdamW。保留[训练入口第 77–87 行](https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/run_dt_atari.py#L77-L87)的 6 层、8 头、128 维、30 步上下文，使用[原脚本的三个种子](https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/run.sh#L1-L5) 123、231、312。两版最大时间均为 3577。
- 每个种子生成一个随机初始模型，每局分别取 A 或 A+B，每对从同一初始模型深拷贝两份，互不延续训练。逐项核对状态、动作、剩余回报相同，重放同一 dropout 随机状态。按[训练器第 100–127 行](https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/mingpt/trainer_atari.py#L100-L127)先反传、将梯度范数上限设为 1，再做一次学习率 0.0006 的更新。学习率调度在首次更新之后。本稿复建这一步，未启动完整训练循环。切到评测模式，对同一局的开局状态预测，不传历史动作。

### 实测与对照

用总变差 TV 衡量四个概率的整体变化，等于逐项绝对差之和除以 2。对每对模型直接比较概率向量，同时比较最大概率所在的动作编号。数值取自[完整结果](evidence/results.json)的 `summary` 和 `trials`。

| 取段条件 | 分布改变 | 最大概率动作改变 | TV 中位数 | TV 范围 |
| --- | ---: | ---: | ---: | ---: |
| 第 2 至 10 局，A | 27/27 | 0/27 | 0.000423 | 0.000168–0.001175 |
| 第 2 至 10 局，A+B | 27/27 | 0/27 | 0.000274 | 0.000055–0.000912 |
| 第一局，A 和 A+B 分开测试 | 0/6 | 0/6 | 0 | 0 |

第二局，种子 123，只用 A，训练损失两版均为 1.35951066。更新后再次输入开局画面，按动作编号列出首步概率。互动题用四舍五入后的显示值相减。

| 时间编号 | 动作 0 | 动作 1 | 动作 2 | 动作 3 |
| --- | ---: | ---: | ---: | ---: |
| 原版 | 17.7079% | 46.7076% | 5.9711% | 29.6134% |
| 每局归零 | 17.6970% | 46.7016% | 5.9825% | 29.6189% |

**会使差异消失的对照**　60 对模型更新前的训练输出与损失逐一相同。裁剪前，按窗口对应的梯度向量相同。更新后，除全局时间表外，所有参数的最大绝对差为 0。评测时改让两版都读未更新的第 2 行，或分别读各自训练 A 时所用的行，四个概率全部一致。第一局起点编号本来就相同，两种取段方式均无差异。这些检查在脚本中逐对断言。

### 适用范围、反例与未解问题

- **分母不同。** 原窗口类的长度是总步数减去 3×30，临近回合末尾时还会把窗口向前移。按这两条规则重算，22,985 个合法索引请求中有 20,622 个得到不同的时间编号，但仅有 18 个会改变是否读第 0 行，即后九局各自的 A 和 B。两版都各有 10 个请求读第 0 行，只有第一局的首窗相同。详见 `request_counts`。这里按请求计数，没有把它当作去重后的窗口数。
- **选择的窗口专门覆盖边界。** A 和 B 重叠 29 步，10 局按上述方法处理的首帧完全相同。每局每个种子都从头做一次更新，训练和测量还共用开局画面。54 对分布不同不能解释为随机训练中变化的频率，也不构成泛化测试。互动题中的 0.01 个百分点只供读者比较量级。
- **作者的解释。** [Issue #19](https://github.com/kzl/decision-transformer/issues/19#issuecomment-902303242) 和 [#51](https://github.com/kzl/decision-transformer/issues/51#issuecomment-1345296495) 说明同窗共用全局位置、同时保留段内位置是设计选择。作者认为位置编码细节对成绩影响有限。本次保留共用规则，测得的微小差异与这一解释相容。没有证据表明归零能提高成绩。
- **原训练仍待查。** [作者说明](https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/atari/readme-atari.md) 使用 DQN 回放。本次匿名取 Breakout 第 1 组第 45 号终止标记文件时返回 HTTP 403。替代回放的采集策略、分局和图像预处理可能与原实验不同。没有按原配置抽取 50 万步、以批量 128 训练 5 轮，也没有运行 Atari 环境。要判断表 1 的分数，仍需核对当时的回放、代码和抽样顺序，配对重训并按同一协议评测。

### 第三方怎样复跑

实测环境为 Windows、Python 3.13.9、NumPy 2.3.5、PyTorch 2.6.0+cu124（仅用 CPU，单线程）、h5py 3.15.1、Pillow 12.0.0。使用这几项依赖即可，不需要游戏 ROM 或训练权重。在本稿 README.md 所在目录执行，下面两条路径可换成投稿目录外的任意缓存目录和一个尚不存在的输出文件。

```text
python -B evidence/audit.py --cache ../../../dt-cache --out ../../../dt-rerun.json
```

首次运行从固定的 GitHub 提交和 Hugging Face 数据版本取回 5 份源文件和 1 份 HDF5，共约 70 MB。脚本校验长度和 SHA-256 后才使用，已有完整缓存时离线运行。不要加 `-O`，逐项对照依赖断言。每次更换输出文件名，避免覆盖。

核对三组种子均运行完成，并将新文件的 `windows`、`summary` 和 `trials` 与附件对照。种子 123、`episode=1`、`batch_size=1` 对应互动题，看 `p_original[1]` 和 `p_local[1]`。本机空缓存和已有缓存复跑的输出均与附件逐字节一致。不同平台的浮点归约顺序、图像解码和软件版本可能影响末位，严格相等断言失败时应先核对环境和具体张量。

### 查重、附件与披露

2027-01-01（UTC+8）查 [公开登记库](https://stlin256.github.io/paper-broadside/registry.json)、[原案证据](https://github.com/stlin256/paper-broadside/blob/6b9e78b87596f8a5f933cc7c38a942f9a607ce03/data/evidence/community-pr532.json) 和[含未合并稿的 PR](https://github.com/stlin256/paper-broadside/pulls?q=is%3Apr+%22Decision+Transformer%22)。按题名、2106.01345、PIR-2027-000021、EVID-000270 检索，见到 [#532](https://github.com/stlin256/paper-broadside/pull/532) 和[登记 #592](https://github.com/stlin256/paper-broadside/pull/592)。[#408](https://github.com/stlin256/paper-broadside/pull/408) 讨论另一处轨迹预算边界。所查范围内未见相同的单次更新对照，不能排除其他版本或后续投稿。

- [audit.py](evidence/audit.py) 是本次编写的复核脚本，负责输入校验、配对运行和对照检查。
- [results.json](evidence/results.json) 保存本次输出的概率、损失、梯度范数、窗口摘要、汇总和环境信息。没有附上回放、画面、权重或上游源码。作者代码沿用[原 MIT 许可](https://github.com/kzl/decision-transformer/blob/e2d82e68f330c00f763507b3b01d774740bee53f/LICENSE.md)，第三方数据沿用来源条款。
- 本文和脚本原创部分拟按 MITNC-1.0 授权，原创结果拟按 CC BY 4.0 授权。OpenAI Codex（GPT-6）辅助查重、阅读、设计对照、编写与运行脚本、撰稿和自查。多次复跑沿用相同输入和程序，不计作独立团队复现。利益关系与授权由投稿人在 PR 中确认。
