# 新主张 · https://arxiv.org/abs/2004.07219v4

## 一句话标题

D4RL 厨房同一批动作，按指南有 19 条完整示范，按代码有 0 条

## 一分钟读懂

机器人要靠零散示范学会四件厨房任务。D4RL 论文说，混合数据里没有一条示范能完成全部目标。按实际程序算，确实是零。官方指南要求三套任务都拉开滑柜，混合任务的代码却要求操作炉头。把同一份公开数据的 613 段动作按指南重算，有 19 段能做完四件事。复用相同动作、换一套目标是合理的实验设计。读者若按指南设目标，机器人就有完整动作可模仿，任务难度的解释也会变。

## 原说法

论文第 6 页用滑柜举例，说混合数据里没有完整解法。项目指南在 FrankaKitchen 一节把微波炉、水壶、灯和滑柜列为三套任务的共同目标，还说混合数据里从未依次完成这四项。这里核对指南和实际评分指的是不是同一组目标。

## 动手核对

查混合文件从 0 数的第 133453 行。物体与目标的距离小于 0.3 就得 1 分。微波炉、水壶、灯的距离约为 0.048、0.124、0.008，滑柜是 0.020，炉头是 0.880。保留前三项，分别加上滑柜或炉头，各能得几分？文件记了 3 分，符合哪一组？

## 核对结果

这一行按滑柜给 4 分，按炉头给 3 分。重算混合文件全部 136,950 行，炉头规则与存档逐行一致，换成滑柜后 41,919 行分数改变。按官方切出的 613 段，滑柜规则下有 19 段依次完成四项，炉头规则下为零。改按 601 个原始终止标记分段，仍是 19 和 0。

## 证据边界

证据指向 v0 任务指南把目标写成了同一套。论文只举了一个例子，实际注册目标支持“混合数据没有完整解法”。同一批动作可以服务不同任务。这里只重算已发布的模拟器示范，没有重跑训练、测量策略回报或检查后续数据版本。

## 来源定位

https://arxiv.org/abs/2004.07219v4 2021 年 2 月 6 日版，第 6 页 FrankaKitchen 与第 13 页表 1

https://github.com/Farama-Foundation/D4RL/wiki/Tasks/7ac5f44a63a7acb5d57580c3f04b6a75cadef514 2021 年 4 月 18 日，FrankaKitchen 的三套目标及 mixed 条目

https://github.com/Farama-Foundation/D4RL/blob/89141a689b0353b0dac3da5cba60da4b1b16254d/d4rl/kitchen/__init__.py#L5-L39 v0 三个环境、数据文件和所用任务类

## 调查记录

### 同一句「没有完整解法」需要先固定目标

D4RL 是一组用存档数据训练决策策略的基准。论文[第 6 页](https://arxiv.org/pdf/2004.07219v4#page=6)讨论机器人能否把不同示范中的局部动作组合起来。完整集叫 complete，部分集叫 partial，混合集叫 mixed。原文的滑柜情境用作例子。把滑柜明确列作三套共同目标的是[项目任务页](https://github.com/Farama-Foundation/D4RL/wiki/Tasks/7ac5f44a63a7acb5d57580c3f04b6a75cadef514)的 FrankaKitchen 段。该页还说 mixed 中从来没有按顺序完成全部目标。

可推翻本稿的证据包括下列任一结果。按指南的四项定义，混合集依旧找不到一段依次完成的示范。或者按注册目标重算，存档奖励无法还原。又或者所谓完整示范只在错误拼接两条轨迹后才出现。下面固定真实观察、动作及顺序，单独替换目标来区分这些解释。

### 固定代码和数据

核查日期为 2026 年 12 月 31 日。[论文 v4](https://arxiv.org/abs/2004.07219v4) 的 PDF 哈希为 `8a7b164dda59674366520aabbd6717b1049b489af383cb9b17b505b861799f5f`（SHA-256）。[官方注册文件](https://github.com/Farama-Foundation/D4RL/blob/89141a689b0353b0dac3da5cba60da4b1b16254d/d4rl/kitchen/__init__.py#L5-L39)把三个环境分别指向以下文件。脚本从该文件的语法树核对每个环境与数据地址，下载改用同一主机和路径的 HTTPS。三个文件的行数也与论文表 1 相符。

| v0 公开文件 | 存档行数 | 注册任务中的区分项 | 存档中同时达成四项的行数 |
| --- | ---: | --- | ---: |
| [complete](https://rail.eecs.berkeley.edu/datasets/offline_rl/kitchen/mini_kitchen_microwave_kettle_light_slider-v0.hdf5) | 3,680 | 滑柜 | 255 |
| [partial](https://rail.eecs.berkeley.edu/datasets/offline_rl/kitchen/kitchen_microwave_kettle_light_slider-v0.hdf5) | 136,950 | 滑柜 | 255 |
| [mixed](https://rail.eecs.berkeley.edu/datasets/offline_rl/kitchen/kitchen_microwave_kettle_bottomburner_light-v0.hdf5) | 136,950 | 下方炉头 | 0 |

[任务类及奖励代码](https://github.com/Farama-Foundation/D4RL/blob/89141a689b0353b0dac3da5cba60da4b1b16254d/d4rl/kitchen/kitchen_envs.py#L9-L98)给出目标、下标和严格小于 0.3 的阈值。滑柜版有微波炉、水壶、灯、滑柜。炉头版有微波炉、水壶、下方炉头、灯。后者的任务列表顺序也不同，但奖励函数遍历未完成任务的集合，不强制执行顺序。

另取 [2021 年 2 月 6 日仓库快照](https://github.com/Farama-Foundation/D4RL/tree/c0095c78c3fed9f3b12955ed8397298398c0879d)，核对厨房注册、任务类及生成脚本。三份源码与本次固定提交 `89141a689b0353b0dac3da5cba60da4b1b16254d` 逐字节一致。这只确定公开源码沿革，不能确定过去服务器提供的二进制数据与今天完全相同。

### 实际运行方式

从固定文件选取原始函数体执行。调用 [父类奖励方法](https://github.com/Farama-Foundation/D4RL/blob/89141a689b0353b0dac3da5cba60da4b1b16254d/d4rl/kitchen/adept_envs/franka/kitchen_multitask_v0.py#L177-L189)、任务类的 `_get_task_goal`、`_get_reward_n_score`、[生成脚本的数组转换与目标替换](https://github.com/Farama-Foundation/D4RL/blob/89141a689b0353b0dac3da5cba60da4b1b16254d/scripts/generation/generate_kitchen_datasets.py#L31-L45)。只保留这些调用需要的类、常量和继承关系，跳过模拟器构造、装饰器及训练依赖。未运行会读取原始序列化文件的整套生成入口。

生成脚本[第 73、88–101 行](https://github.com/Farama-Foundation/D4RL/blob/89141a689b0353b0dac3da5cba60da4b1b16254d/scripts/generation/generate_kitchen_datasets.py#L73-L101)关闭已完成任务的移除，逐行保存当时达标的物体数。这里也如此处理。观察向量前 30 列代表状态，后 30 列代表目标。各用滑柜版和炉头版设置后半向量，前半不动，对全部三份数据分别逐行重放。另对原始状态按物体下标计算欧氏距离，求达标数，和原函数结果逐行相同。按各自注册目标，三份文件中每行的目标向量和奖励都与存档完全相符。

在线交互时，默认环境会移除已经达标的项。所以每项通常只计一次，存档则记录「此时几项达标」。为此还分别检查同一段内是否四项各自至少达标一次、是否在某一行同时达标、是否在最后一行同时达标、各项首次达标时间是否严格按列表顺序递增。前者给出宽松判据，最后一种直接检查指南中的顺序。本稿只检查存档观察，未用动作重新驱动模拟器。

### 一段实测与全部分母

以下数组下标和行号均从 0 数。mixed 中按终止标记分出的第 582 段，行区间为 `[133270, 133454)`。相对该段起点，微波炉、水壶、灯、滑柜首次达标在第 42、79、139、172 行，严格递增。最后一行的滑柜距离约 0.02015，炉头距离约 0.88009。整个片段没有一次炉头达标。该段和 complete 的第 0 段具有完全相同的状态和动作序列。

使用 [sequence_dataset](https://github.com/Farama-Foundation/D4RL/blob/89141a689b0353b0dac3da5cba60da4b1b16254d/d4rl/__init__.py#L143-L191) 原函数时，遇到终止或超时都会切分。把传入数据的 `timeouts` 也算进去，partial 和 mixed 各有 601 个终止标记、12 个额外超时标记，切成 613 段。对照用生成脚本的示范末行标记 `terminals` 单独切出 601 段。complete 两种方法均为 19 段。原迭代器产生的每段长度已逐一核对。

| 文件与目标 | 官方分段 | 各项至少达标一次 | 有一行四项同时达标 | 末行四项同时达标 | 首次达标严格按序 |
| --- | ---: | ---: | ---: | ---: | ---: |
| complete 滑柜 | 19 | 19 | 19 | 19 | 19 |
| partial 滑柜 | 613 | 19 | 19 | 19 | 19 |
| mixed 滑柜 | 613 | 19 | 19 | 19 | 19 |
| mixed 炉头 | 613 | 0 | 0 | 0 | 0 |

按终止标记单独切分，四列达标计数均不变。对照把 complete 和 partial 也改成炉头目标，四列均为零。对 mixed 的 136,950 行应用滑柜规则，有 6,532 行比存档多 1 分，35,387 行少 1 分，合计 41,919 行改变，约 30.61%。其中 255 行在滑柜规则下给满 4 分。这是行级差异，不把连续多行满足条件当作多段成功。

### 匹配相同状态和动作，排除同长度巧合

逐段拼接 30 列状态与 9 列动作，保留原始单精度数值、行序和长度。明确排除目标、奖励与编号。先按字节做 SHA-256 索引，再逐字节比较相等的片段。partial 和 mixed 的 613 段逐一配对成功，覆盖全部 136,950 行。只按终止标记切分时，601 段也全部配对。两个文件中的段落顺序有差别，不能按原始行号直接比较。

complete 的 19 段共 3,680 行全部在另两份数据中找到。配对后比较 partial 和 mixed 的原始奖励，仍是 41,919 行不同，两边统一为滑柜目标时为 0 行。这符合重新指定目标并重算奖励的解释。没有证据表明复用动作本身不当，也不涉及训练集与测试集泄漏。

### 先报、局限与复算材料

[TAILO 附录 F.3](https://openreview.net/pdf/968da9db0b0d808d6b1a43b7e9e24756264a3339.pdf#page=24)在另一项模仿学习实验中已指出 complete 与 mixed 的任务列表不同。本稿核查 D4RL 任务指南、三份存档及按共同目标重算的实际差额，不主张首次发现任务列表差异。检查了仓库的相关讨论以及本站登记库和投稿队列。[PIR-2026-000180 对应的投稿](https://github.com/stlin256/paper-broadside/pull/342)讨论转换函数的超时终止标志，本稿没有用那个转换函数决定奖励。

结论限上述三个 v0 文件。后续数据集、历史实验具体数据、策略得分和方法排名均未复核。最直接的核对方式是查 mixed 注册类，再检查文件中每一行的目标向量。指南若按实际目标分开列出三套任务，就能保留论文关于混合数据需要组合动作的结论。

从本稿所在目录复算。首次运行从原站下载并核对源码和数据文件，后续可用同一缓存。源材料哈希不一致会中止。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install numpy==1.26.4 h5py==3.14.0
.venv/bin/python evidence/audit.py --cache .kitchen-cache --out recomputed.json
cmp recomputed.json evidence/results.json
```

本次环境为 Python 3.12.12、NumPy 1.26.4、h5py 3.14.0。[audit.py](evidence/audit.py) 为原创复算程序，[results.json](evidence/results.json) 是原创统计、分段定位及输入哈希清单。仅公开程序、文字和派生量，不随稿分发原始演示、动作、第三方实现或图片。第三方来源保留原有许可。

OpenAI Codex（GPT-6）完成资料核对、原方法调用、复算、写作及自查，未进行独立第三方科学复核。利益关系待投稿人声明。原创代码与文档采用 MITNC-1.0，原创统计采用 CC BY 4.0。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/Farama-Foundation/D4RL/blob/89141a689b0353b0dac3da5cba60da4b1b16254d/d4rl/kitchen/__init__.py#L33-L34
定位 89141a68，__init__.py 第 33–34 行（Farama-Foundation/D4RL，Apache-2.0）
批注 mixed 注册类名指向下炉头。还需对照任务类和指南中的滑柜目标，完整段数按两套规则分别统计。
~~~
id='kitchen-mixed-v0',
entry_point='d4rl.kitchen:⟦KitchenMicrowaveKettleBottomBurnerLightV0⟧',
~~~
