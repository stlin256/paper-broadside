# 新主张 · [TimeMixer（ICLR 2024）](https://proceedings.iclr.cc/paper_files/paper/2024/file/a7ac8a21e5a27e7ab31a5f42a0117bdb-Paper-Conference.pdf)

## 一句话标题

TimeMixer 在四张车流图中的 48 个预测点均吻合未来真值的三点平均

## 一分钟读懂

论文用过去 8 小时的车流量预测下一小时，每 5 分钟一个点。图 15 里，TimeMixer 的预测线紧跟实际车流。逐点复算发现，用未来相邻三次的实际车流量取平均，就能重画出这段预测线。其余三幅车流图也一样。做预测时，这些数还不知道。因此，单看曲线贴得多近，无法分辨模型确实预测得准，还是制图时用了别的序列。汇总成绩是否受影响，还要查原始输出。

## 原说法

论文附录 I 用测试集最后一个变量的预测图说明 TimeMixer 表现更好。图 14 至 17 从四组车流数据中各展示一段。蓝线代表实际车流，橙线标为预测。两线前 96 点共用历史，最后 12 点才是比较对象。

## 动手核对

图 15 对应的公开数据中，未来前三次实际车流量为 243、262、266。用历史段把图上的刻度换回车流量，第二步预测分别约为 257.000（TimeMixer）和 257.515（SCINet）。请算出三次实际车流量的平均值。哪一个预测与它相差不到 0.01？预测前能知道这三个数吗？

## 核对结果

平均值为 257，TimeMixer 吻合，SCINet 差约 0.515。预测前还不知道这三个数。再直接读取四图的线条坐标，在每段未来 12 点内把首尾各重复一次，逐点算三点平均。按图内纵坐标误差不超过 0.001 复算，TimeMixer 吻合 48/48，其余七种模型合计 0/336。

## 证据边界

这削弱了四幅图对短期车流预测优势的支持。制图时选错序列、另做平滑都可能出现这种现象。需核对相同窗口的原始输出和制图脚本，才能查明原因。图中关系无法证明模型使用了未来数据，也不足以改判表 3、表 24 或其他任务的排名。

## 来源定位

https://proceedings.iclr.cc/paper_files/paper/2024/file/a7ac8a21e5a27e7ab31a5f42a0117bdb-Paper-Conference.pdf ICLR 2024 正式版，第 6 页表 1，第 22 页附录 I，第 26–27 页图 14–17 各面板最后 12 点。定量比较见第 7 页表 3 和第 24 页表 24。

## 调查记录

核对对象为 Wang 等人的 *TimeMixer: Decomposable Multiscale Mixing for Time Series Forecasting*，以 ICLR 2024 正式版为准。公开材料核对于 2026 年 12 月 31 日（UTC）。

### 哪一条结论需要重新核对

[论文第 7 页](https://proceedings.iclr.cc/paper_files/paper/2024/file/a7ac8a21e5a27e7ab31a5f42a0117bdb-Paper-Conference.pdf#page=7)把 PEMS 的结果作为模型处理复杂多变量序列有效的依据。[第 22 页附录 G 和 I](https://proceedings.iclr.cc/paper_files/paper/2024/file/a7ac8a21e5a27e7ab31a5f42a0117bdb-Paper-Conference.pdf#page=22)另外用测试集的曲线作直观比较。附录 I 列出的图号中，四张 PEMS 图只点名了图 17。图 14–16 的依据来自各自的图题、模型名和图例。

**建议先撤下这四幅图作为预测优势的例证，待核对原始输出后再使用。** 四个例子里，读者都能用预测时尚不知道的真实车流重建标为 TimeMixer 的整段预测线。仅凭线条贴合程度，难以判断模型能否提前做出这样的预测。这个问题直接影响定性比较。它没有提供改写主表所需的各模型逐次预测。

### 与 [#385](https://github.com/stlin256/paper-broadside/pull/385) 的区别

| 核对项 | [#385 核对版本](https://github.com/stlin256/paper-broadside/blob/63b29bfcd8f010a83381e326b48fd629a4a85ed0/submissions/timemixer-mape-clipped/README.md) | 本稿 |
|---|---|---|
| 待检验的问题 | 给定预测和真值，平均绝对百分比误差（MAPE）如何计算？ | 标为预测的橙线与未来蓝线之间，有没有逐点成立的关系？ |
| 最小材料 | [预印本第 13 页](https://arxiv.org/pdf/2405.14616v1#page=13)、[计分实现](https://github.com/kwuking/TimeMixer/blob/d6acc2017a8b04b2c3d7e612d459c6c8bac20739/utils/metrics.py#L26-L29)及构造输入 | [正式版图 14、15](https://proceedings.iclr.cc/paper_files/paper/2024/file/a7ac8a21e5a27e7ab31a5f42a0117bdb-Paper-Conference.pdf#page=26)和[图 16、17](https://proceedings.iclr.cc/paper_files/paper/2024/file/a7ac8a21e5a27e7ab31a5f42a0117bdb-Paper-Conference.pdf#page=27)。只用 PDF 即可复算 |
| 观察 | 函数返回比例，未乘 100。相对误差严格大于 5（500%）时置零 | 四幅 (a) 均为 12/12。相同坐标检查在 (b) 至 (h) 均为 0/12 |
| 待补材料 | 实际计分路径、零分母口径及逐次预测 | 画图所用窗口、传感器、原始输出与制图脚本 |

修复百分比单位或去掉清零规则，PDF 中的等式依然成立。重新绘制预测图也不会改变计分函数。按下文的公开数据换算，展示窗口共有 48 个非零目标，8 条曲线对应的 384 次比较中，最大绝对百分比误差约 95.10%，没有一个超过 500%。这一检查只涉及图中样例。

建议与 #385 互链并分案。本稿没有复现或反驳 #385 的计分实验。两稿共享论文和部分代码来源，不能算成同一问题的两次独立验证。

### 直接用 PDF 复算

令 y₁ 到 y₁₂ 为同一面板蓝线最后 12 个纵坐标。截出这 12 点后，再令 y₀ = y₁、y₁₃ = y₁₂。对第 h 步计算 mₕ = (yₕ₋₁ + yₕ + yₕ₊₁) / 3，比较橙线第 h 步和 mₕ 的绝对差。首点不取第 96 个历史值。每一步都用到待预测目标本身，前 11 步还用到其后的真值。

例如图 15(a) 的前三个未来蓝点是 206.9336、222.6750、225.9889。首步算得 (206.9336 × 2 + 222.6750) / 3 ≈ 212.1807，第二步算得 (206.9336 + 222.6750 + 225.9889) / 3 = 218.5325。橙线前两点正是 212.1807、218.5325。这里用的是图内部的坐标，导读里的 257 用的是车流量。

绘图时若纵坐标变为 a × y + b，三数的均值也变为 a × 均值 + b。因此在同一坐标系内，无须读刻度或反推标准化方式。脚本按图例颜色配对，要求两条线共用裁剪框和坐标变换，横坐标对齐且各有 108 点。核对历史段重合后，只比较末 12 点。面板按行从上到下、每行从左到右与印刷的模型名配对。

| 图与数据 | TimeMixer 吻合点 | 其余七种吻合点 | TimeMixer 最大绝对差 | 其余七种最小绝对差 |
|---|---:|---:|---:|---:|
| 14 · PEMS03 | 12/12 | 0/84 | 0.00002333 | 0.608480 |
| 15 · PEMS04 | 12/12 | 0/84 | 0.00006667 | 0.427033 |
| 16 · PEMS07 | 12/12 | 0/84 | 0.00005000 | 0.942593 |
| 17 · PEMS08 | 12/12 | 0/84 | 0.00000000 | 0.053750 |

按未舍入绝对差 ≤ 0.001 计数。改用 0.0001 到 0.01 之间任一容差，计数不变。若改算当前点与之前两点的均值，允许跨过历史边界，TimeMixer 仅 1/48 吻合。该对照仍使用当前真值。四段是看过图后识别的样例，48 点彼此相关，不能用命中率估计发生概率。

### 能否归因于排版或公开代码

[arXiv v1 第 27–28 页](https://arxiv.org/pdf/2405.14616v1#page=27)和[源包](https://arxiv.org/src/2405.14616v1)可作交叉检查。源文件 `iclr2024_conference.tex` 第 1337、1347、1357、1367 行引用 `fig/show_case_pemsXX_new.pdf`，XX 依次为 03、04、07、08。四个独立图稿的内容流解压后，与两个版本中各自对应的绘图流逐字节一致。这排除了只有整篇论文最终排版时才出现这一关系的解释。它们是同一组图，不能重复计证。

[ICLR 会议附件](https://proceedings.iclr.cc/paper_files/paper/2024/file/a7ac8a21e5a27e7ab31a5f42a0117bdb-Supplementary-Conference.zip)中，`TimeMixer/scripts/short_term_forecast/PEMS/TimeMixer.sh` 使用长预测入口执行 96 步预测 12 步的任务。它传入 `down_sampling_method=avg` 和 `down_sampling_window=2`。`run.py` 第 67–68 行的两个开关 `only_use_down_sampling` 和 `pred_down_sampling` 保持默认关闭。相应的[测试代码](https://github.com/kwuking/TimeMixer/blob/d6acc2017a8b04b2c3d7e612d459c6c8bac20739/exp/exp_long_term_forecasting.py#L293-L359)先把模型输出存为 `pred`，对应的第 313–318 行把同一段历史分别接上真值与预测，交给[画图函数](https://github.com/kwuking/TimeMixer/blob/d6acc2017a8b04b2c3d7e612d459c6c8bac20739/utils/tools.py#L90-L99)。第 333–350 行才还原尺度、计算和记录误差。这些绘图语句里没有看到用未来真值取三点平均的步骤。[同一文件第 362–390 行](https://github.com/kwuking/TimeMixer/blob/d6acc2017a8b04b2c3d7e612d459c6c8bac20739/exp/exp_long_term_forecasting.py#L362-L390)的两点平均只处理历史输入，无法直接解释未来目标的三点等式。公开代码只能说明可见的实现路径，不能确认当时的图稿沿用了它。

### 影响有多大

**图里能看到的优势。** 在找到与蓝线匹配的公开车流后，只用每个面板前 96 个蓝点拟合坐标到车流量的直线，另留末 12 个蓝点验证，32 个面板中最大的验证偏差小于 0.000063。以换算的橙线对实际车流计算平均绝对误差（MAE）、均方根误差（RMSE）和未截断的 MAPE。在四段各 12 点、每段 8 种模型的比较中，TimeMixer 在 12 项里有 11 项误差最低。例外是 PEMS08 的 MAPE，Scaleformer 约 15.646%，TimeMixer 约 15.738%。这些是图上读数的复算。图上 11 项领先均来自这四条能由未来真值重建的线，不能据此判断模型实际能赢多少项。

**论文的全量结果。** [表 3](https://proceedings.iclr.cc/paper_files/paper/2024/file/a7ac8a21e5a27e7ab31a5f42a0117bdb-Paper-Conference.pdf#page=7)和[表 24](https://proceedings.iclr.cc/paper_files/paper/2024/file/a7ac8a21e5a27e7ab31a5f42a0117bdb-Paper-Conference.pdf#page=24)合计列出 15 种不同模型。按表中印刷值，TimeMixer 在四组数据、三项指标上均居首。仅去掉四幅图，这 12 项表内排名都不会变化。缺少原实验逐次输出，尚不能验证这些排名，也没有证据计算应扣多少分。M4、长期预测、架构消融和效率实验均不在本次核对范围。

**反向检验。** 如果把每个测试窗口、每个传感器的 12 个预测都换成该窗口未来真值的三点平均，会得到论文的 MAE 吗？按会议脚本的切分与批大小复算，得到的四个误差都远低于表中数值。

| 数据 | 保留窗口 | 传感器 | 目标数 | 假设全部套用规则的 MAE | 表 3 与表 24 的 MAE |
|---|---:|---:|---:|---:|---:|
| PEMS03 | 416 | 358 | 1,787,136 | 7.73 | 14.63 |
| PEMS04 | 256 | 307 | 943,104 | 10.81 | 19.21 |
| PEMS07 | 448 | 883 | 4,747,008 | 10.61 | 20.57 |
| PEMS08 | 288 | 170 | 587,520 | 8.16 | 15.22 |

这里对 8,064,768 个实际目标做了假设计算。规则读取真实答案，不能用来预测未知的车流。这一结果不支持用全量替换直接解释论文分数，也无法排除仅在制图阶段或部分样本上有不同处理。假设分数与论文分数之差不能当作实际影响。

### 复核步骤和附件

仅需 Python 3.10 以上标准库。将[会议版 PDF](https://proceedings.iclr.cc/paper_files/paper/2024/file/a7ac8a21e5a27e7ab31a5f42a0117bdb-Paper-Conference.pdf)保存为 `iclr.pdf`。在附件目录执行第一行即可核对主张。其余两行分别用于可选的源图比对和车流对照。输出目录应事先不存在。

```sh
python3 -I -B check.py iclr.pdf --out pdf-check
python3 -I -B check.py iclr.pdf --source v1.tar.gz
python3 -I -B check.py iclr.pdf --data flow --out with-flow
```

- 会议版 PDF 的图对象号为 304、305、317、318。换用 [arXiv v1](https://arxiv.org/pdf/2405.14616v1) 时为 1147–1150。第二行的 `v1.tar.gz` 来自[该版源包](https://arxiv.org/src/2405.14616v1)。会议附件 ZIP 的 SHA-256 为 `dbbf08a029a8604c7152048be206ef8b397ce384a455b27deefcca64f926de4e`。
- 第三行需要[项目说明第 127 行](https://github.com/kwuking/TimeMixer/blob/e24610583b36fdd8c76cc17a8df4e65759a5f460/README.md#L127)链接的 [Kaggle 数据](https://www.kaggle.com/datasets/wentixiaogege/time-series-dataset)。取 `dataset/PEMS/` 下的 `PEMS03.npz`、`PEMS04.npz`、`PEMS07.npz`、`PEMS08.npz` 放入 `flow/`。脚本固定输入文件的 SHA-256。这里验证了窗口匹配，未证明公开副本与原实验全部文件逐字节相同。
- 窗口规则来自会议附件 `TimeMixer/data_provider/data_loader.py` 第 705–748 行、`data_factory.py` 第 29–35 行及上述 PEMS 脚本。取第一个特征，测试段从总时长的 80% 向下取整处开始，索引从 0 计。首个窗口的最后一列用于图示换算。全量假设按步长 12，每批 32，丢弃尾部不足一批的窗口，MAE 包含零值。脚本不联网，不执行论文代码。

| 附件 | 来源与用途 | 拟采用的许可 |
|---|---|---|
| [check.py](evidence/check.py) | 为本稿编写的离线核对脚本，含固定哈希、配对检查和可选对照 | MITNC-1.0 |
| [panels.csv](evidence/panels.csv) | 从正式版复算的 32 个面板，末 12 列是逐点绝对差，单位为图内坐标 | CC BY 4.0 |
| [windows.csv](evidence/windows.csv) | 公开数据与图稿换算得到的 32 组局部误差、名次和标定检查 | CC BY 4.0 |
| [sensitivity.csv](evidence/sensitivity.csv) | 公开数据上的四组全量假设计算 | CC BY 4.0 |

### 哪些材料能改变判断

若复查显示图例、模型对应或 96 与 12 的分界读错，或同版矢量点在上述容差下不满足等式，应更正本条观察。若同次实验的原始预测和制图脚本能在仅输入历史的条件下重现这四条线，等式仍在，但对图示证明力的判断应更新。若原始预测与图稿不同，应先更正或说明制图步骤，再沿计分路径单独核对表格。

最有用的是对应实验版本、种子、窗口及传感器编号，保存的 `pred.npy`、`true.npy` 与从数组生成这四幅图的脚本。核对的会议附件未提供这组原始预测。查过公开论文版本、源包和[项目讨论](https://github.com/kwuking/TimeMixer/issues?q=is%3Aissue+PEMS)，本次未找到针对该等式的勘误或解释。未穷尽所有讨论，未向作者询证。现有观察无法判断成因、处理范围或主观意图。

本稿由 OpenAI Codex（GPT-6）辅助检索、编写脚本、复算和撰写。论文、源图和基于它们的分析属于同源证据，未由另一组研究者独立复现。附件只含本稿编写的代码和计算结果。第三方论文、图稿、程序和数据保留原许可，仅链接来源。投稿人的利益关系和公开授权以 PR 中的本人确认记录为准。
