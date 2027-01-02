# 新主张 · https://doi.org/10.3389/fninf.2024.1494970

## 一句话标题

29 篇论文的近三千个成绩，和电脑随机抽的数分不出来

## 一分钟读懂

论文说自己的 AI 更省，常列四个数。模型有多少个参数（百万个），算一次的计算量（十亿次），答一次几毫秒，训练几秒。四样东西单位都不同，就像身高、体重、年龄和工资，没道理挤在同一个范围。可有 29 篇论文，对比模型的这四个数九成以上都在 200 到 400 之间，铺得特别匀，互相毫无关系，和电脑在这个范围里随机抽的数分不出来。正常的模型个头越大算得越多，这里连这个都没有。这样的表不能当实验结果，更证明不了谁更省。

## 原说法

脑电论文第 11 页说，自家模型的参数、计算量、推理时间和训练时间都胜过所有对比模型。第 13 页表 3 里，对比模型 EEGNet 在第二个数据集上有 241.71M 个参数（M 是百万），DeepConvNet 有 350.60M 个。另外 28 篇论文也有同样的四列数，也用来比谁更省。

## 动手核对

先看配图，甲乙两张表，一张抄自这篇脑电论文，一张是电脑在 200 到 400 之间随机抽的，猜猜哪张是论文。再查一个有标准答案的。EEGNet 是出了名的小模型，它的原论文列过参数个数，最多的一种 2,322 个。用 241,710,000 除以 2,322，看这篇论文写大了多少倍。

## 核对结果

乙是论文，甲是随机数，看不出来很正常。EEGNet 写大了约 10 万倍。29 篇合起来，去掉自家模型和重复的，有 730 组对比成绩，681 组的四个数全在 200 到 400 之间，用统计方法也分不清它们和随机数。另外 82 篇也列了这四项的论文有 654 组，一组这样的都没有。

## 证据边界

分不出来，说的是样子像，不等于证明有人按了随机数按钮。谁填的、怎么填的，要看原始日志。挑这 29 篇时，只要求八成以上的成绩四个数都在 95 到 400，没要求铺得匀，也没要求互不相关。不能说每位作者都知情，也没有检验这些模型好不好用。没有联系作者。截至 2026 年 12 月 31 日没有查到撤稿。

## 来源定位

https://doi.org/10.3389/fninf.2024.1494970 脑电论文 Leveraging deep learning for robust EEG analysis in mental health monitoring（Frontiers in Neuroinformatics，2025-01-03），第 11 页正文，第 13 页表 3。EEGNet 原论文 arXiv:1611.08024v4 第 9 页表 3。其余 28 篇的 DOI 和表号见调查记录。

## 调查记录

### 怎么算的

从 1.1 万多篇公开的机器学习论文里，取出同时列了参数、计算量、推理时间和训练时间的论文。另有 13 篇写着同一套数，已单独投稿，这里不算。剩下 111 篇里，有 29 篇至少八成的成绩四个数都落在 95 到 400 之间，共 935 组，见 [cells.csv](evidence/cells.csv)。其余 82 篇见 [others.csv](evidence/others.csv)。

去掉各篇自家模型的行，再去掉几篇论文之间重复的行，剩 730 组，2,920 个数。每 50 一格数一数有多少组。

| | 150 以下 | 150 到 200 | 200 到 250 | 250 到 300 | 300 到 350 | 350 到 400 | 400 以上 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 参数（M） | 8 | 10 | 169 | 184 | 179 | 178 | 2 |
| 计算量（G） | 4 | 12 | 179 | 188 | 179 | 168 | 0 |
| 推理时间（毫秒） | 8 | 6 | 190 | 193 | 166 | 167 | 0 |
| 训练时间（秒） | 11 | 8 | 175 | 171 | 186 | 158 | 21 |
| 电脑随机抽的 | 0 | 0 | 203 | 162 | 189 | 176 | 0 |

- 到了 200 和 400 就像撞了墙，墙里面铺得一样高。真实的模型有大有小，不会这样。
- 拿四个数全在 200 到 400 之间的 681 组，和均匀随机数做 KS 检验，参数、计算量、推理时间、训练时间的 p 值分别是 0.16、0.59、0.69 和 0.32。低于 0.05 才算看得出区别，一个都没有。
- 参数和计算量的次序一致程度（斯皮尔曼相关）是 0.06，差不多等于毫无关系。对照论文里至少有 10 组成绩的 21 篇，中位数是 0.90。
- 自家模型的 135 组走的是另一个范围，132 组四个数都不到 250，所以自家永远“更省”。

### 能对答案的，全都错得离谱

表里有些对比模型是公开的，大小有标准答案。

| 论文 | 表里的模型 | 论文写的参数 | 实际 |
| --- | --- | --- | --- |
| 本文，10.3389/fninf.2024.1494970 | EEGNet | 208.72M 和 241.71M | 原论文四种用法是 796 到 2,322 个 |
| 本文，同上 | DeepConvNet | 270.48M 和 350.6M | 同一张表里约 15 万到 18 万个 |
| 10.3389/fnbot.2024.1443432 | ResNet-18 | 218.57M 到 392.06M | 11.7M |
| 10.3389/fnbot.2024.1443432 | ResNet-50 | 241.69M 到 368.17M | 25.6M |
| 10.1038/s41598-025-19628-w | GPT-4 | 382.28M 和 239.85M | 从未公布，论文是联网调用的 |
| 10.3389/fncom.2025.1495313 | ARIMA | 379.53M 和 331.85M | 通常几个到几十个 |

EEGNet 和 DeepConvNet 的数字来自 EEGNet 原论文第 9 页表 3，ResNet 的来自 [torchvision 官方文档](https://docs.pytorch.org/vision/stable/models.html)。后两篇各自另行投稿。

### 是哪 29 篇

| DOI | 论文 | 期刊和日期 | 位置 |
| --- | --- | --- | --- |
| [10.3389/fnins.2023.1273931](https://doi.org/10.3389/fnins.2023.1273931) | Leveraging natural cognitive systems in conjunction with ResNet50-BiGR | Frontiers in Neuroscience，2023-09-19 | 表 3、4、6、7 |
| [10.3389/fnbot.2023.1274543](https://doi.org/10.3389/fnbot.2023.1274543) | Research on deep reinforcement learning basketball robot shooting skil | Frontiers in Neurorobotics，2023-10-13 | 表 2、4 |
| [10.3389/fnbot.2023.1275645](https://doi.org/10.3389/fnbot.2023.1275645) | Sports competition tactical analysis model of cross-modal transfer lea | Frontiers in Neurorobotics，2023-10-30 | 表 1、4 |
| [10.3389/fnins.2024.1369832](https://doi.org/10.3389/fnins.2024.1369832) | Design of urban road fault detection system based on artificial neural | Frontiers in Neuroscience，2024-04-29 | 表 2、4 |
| [10.3389/fnbot.2024.1375886](https://doi.org/10.3389/fnbot.2024.1375886) | Real-time precision detection algorithm for jellyfish stings in neural | Frontiers in Neurorobotics，2024-05-23 | 表 1、2、5、6 |
| [10.3389/fnbot.2024.1439188](https://doi.org/10.3389/fnbot.2024.1439188) | RL-CWtrans Net | Frontiers in Neurorobotics，2024-08-14 | 表 2、4 |
| [10.1016/j.heliyon.2024.e37229](https://doi.org/10.1016/j.heliyon.2024.e37229) | Application of GWO-attention-ConvLSTM model in customer churn predicti | Heliyon，2024-09 | 表 2 |
| [10.3389/fnbot.2024.1452019](https://doi.org/10.3389/fnbot.2024.1452019) | Swimtrans Net | Frontiers in Neurorobotics，2024-09-24 | 表 3、6、7 |
| [10.1016/j.heliyon.2024.e38227](https://doi.org/10.1016/j.heliyon.2024.e38227) | Artificial intelligence-based power market price prediction in smart r | Heliyon，2024-10 | 表 2、4 |
| [10.3389/fnbot.2024.1443432](https://doi.org/10.3389/fnbot.2024.1443432) | Sports-ACtrans Net | Frontiers in Neurorobotics，2024-10-11 | 表 2、4 |
| [10.3389/fnbot.2024.1453571](https://doi.org/10.3389/fnbot.2024.1453571) | CAM-Vtrans | Frontiers in Neurorobotics，2024-10-11 | 表 2、4 |
| [10.3389/fnbot.2024.1443177](https://doi.org/10.3389/fnbot.2024.1443177) | TL-CStrans Net | Frontiers in Neurorobotics，2024-10-21 | 表 2、4 |
| [10.3389/fnbot.2024.1453061](https://doi.org/10.3389/fnbot.2024.1453061) | A multimodal educational robots driven via dynamic attention | Frontiers in Neurorobotics，2024-10-31 | 表 2、4 |
| [10.3389/fnbot.2024.1478181](https://doi.org/10.3389/fnbot.2024.1478181) | Multimodal fusion-powered English speaking robot | Frontiers in Neurorobotics，2024-11-15 | 表 4 |
| [10.3389/fnbot.2024.1483131](https://doi.org/10.3389/fnbot.2024.1483131) | Multimodal robot-assisted English writing guidance and error correctio | Frontiers in Neurorobotics，2024-11-20 | 表 2、3 |
| [10.3389/fnbot.2024.1479694](https://doi.org/10.3389/fnbot.2024.1479694) | MusicARLtrans Net | Frontiers in Neurorobotics，2024-11-21 | 表 2、4 |
| [10.3389/fnbot.2024.1439195](https://doi.org/10.3389/fnbot.2024.1439195) | A multimodal travel route recommendation system leveraging visual Tran | Frontiers in Neurorobotics，2024-11-26 | 表 2、4 |
| [10.3389/fnbot.2024.1513488](https://doi.org/10.3389/fnbot.2024.1513488) | Cross-attention swin-transformer for detailed segmentation of ancient  | Frontiers in Neurorobotics，2024-12-13 | 表 2、3 |
| [10.3389/fnbot.2024.1499734](https://doi.org/10.3389/fnbot.2024.1499734) | EEG-powered cerebral transformer for athletic performance | Frontiers in Neurorobotics，2024-12-20 | 表 2、3 |
| [10.3389/fnbot.2024.1517960](https://doi.org/10.3389/fnbot.2024.1517960) | Architectural planning robot driven by unsupervised learning for space | Frontiers in Neurorobotics，2025-01-03 | 表 2、3 |
| [10.3389/fninf.2024.1494970](https://doi.org/10.3389/fninf.2024.1494970) | Leveraging deep learning for robust EEG analysis in mental health moni | Frontiers in Neuroinformatics，2025-01-03 | 表 3、4 |
| [10.3389/fnins.2024.1493163](https://doi.org/10.3389/fnins.2024.1493163) | ClinClip | Frontiers in Neuroscience，2025-01-07 | 表 2、4 |
| [10.3389/fnbot.2024.1464572](https://doi.org/10.3389/fnbot.2024.1464572) | RL-QPSO net | Frontiers in Neurorobotics，2025-01-08 | 表 2、4、5 |
| [10.3389/fnbot.2024.1513354](https://doi.org/10.3389/fnbot.2024.1513354) | NavBLIP | Frontiers in Neurorobotics，2025-01-24 | 表 3、5 |
| [10.3389/fnbot.2024.1502071](https://doi.org/10.3389/fnbot.2024.1502071) | Brain-inspired multimodal motion and fine-grained action recognition | Frontiers in Neurorobotics，2025-01-24 | 表 1、4、6 |
| [10.3389/fnhum.2025.1503228](https://doi.org/10.3389/fnhum.2025.1503228) | PilotCareTrans Net | Frontiers in Human Neuroscience，2025-01-29 | 表 5、6、9 |
| [10.3389/fncom.2025.1495313](https://doi.org/10.3389/fncom.2025.1495313) | TourismNeuro xLSTM | Frontiers in Computational Neuroscience，2025-04-08 | 表 4、5 |
| [10.3389/fpsyg.2025.1496013](https://doi.org/10.3389/fpsyg.2025.1496013) | SensoriMind-Trans Net | Frontiers in Psychology，2025-04-28 | 表 4、5 |
| [10.1038/s41598-025-19628-w](https://doi.org/10.1038/s41598-025-19628-w) | Cognitive-inspired xLSTM for multi-agent information retrieval | Scientific Reports，2025-10-16 | 表 1、4 |

其中 10.3389/fnbot.2024.1439188 和 10.3389/fnbot.2024.1439195、10.3389/fnbot.2024.1452019 和 10.3389/fnbot.2024.1443177 这两对，连数字都整张一样，已经在 [#306](https://github.com/stlin256/paper-broadside/pull/306) 和 [#307](https://github.com/stlin256/paper-broadside/pull/307) 提交。

### 几种常见的解释

- 数字经过统一缩放。没有找到这样的说明，表头写的都是百万、十亿次、毫秒和秒。
- 选了差不多大的模型。那参数会接近，毫秒和秒没理由跟着落进同一个范围，参数和计算量也不该毫无关系。
- 挑选造成的。挑选只要求八成以上的成绩落在 95 到 400，没有要求在 200 处截断，也没有要求铺匀。而且不是硬切出来的，这 29 篇里落在范围内的比例最低也有 89%，没挑中的 82 篇最高是 0%，中间没有过渡。

### 更正和撤稿

2026-12-31 逐篇查了 Crossref 和 OpenAlex。没有撤稿或关注声明。10.3389/fnbot.2024.1452019 有一条更正，见 #307。

### 什么会推翻本稿

任何一篇的作者给出参数统计和计时日志，能对上表里的数，那一篇就应当从名单里拿掉。如果这些数经过某种统一换算，把换算办法写出来，并能还原成真实的大小，本稿的主张也不成立。

### 没有做的

没有重新训练模型，没有联系作者或期刊，没有查这些论文之间有没有共同来源。PubPeer 有人机验证，没能查看，请复核者代查。

### 附件、授权与披露

- [cells.csv](evidence/cells.csv) 是 29 篇论文的全部 935 组成绩，转写自原文。[others.csv](evidence/others.csv) 是另外 82 篇的成绩，由程序取出，没有逐篇人工核对。
- [check.py](evidence/check.py) 只需 Python 3 标准库，加 `--fetch` 会重新下载 29 篇原文核对，输出为 [check.txt](evidence/check.txt)。
- [guess.png](evidence/guess.png) 和 [histogram.png](evidence/histogram.png) 由投稿人用 cells.csv 和现抽的随机数绘制，没有转载原文图表。

拟按仓库 MITNC-1.0 授权原创代码与文档，按 CC BY 4.0 授权原创数据。

选题方式是用程序筛查期刊论文表格里互相矛盾的数字，再逐篇核对。Claude Code（Claude Opus 5.6）参与了选题、查重、核对、编程、运行和撰稿。上述检查出自同一套程序，属于同源证据。利益关系和公开授权由操作者在 PR 清单中确认。

## 互动配图

![动手核对 · 一张抄自脑电论文第 13 页表 3，一张是电脑随机抽的。投稿人绘制，CC BY 4.0，允许公开](evidence/guess.png)

![核对结果 · 29 篇论文 730 组对比成绩的分布，最后一行是随机数。投稿人用 cells.csv 绘制，CC BY 4.0，允许公开](evidence/histogram.png)
