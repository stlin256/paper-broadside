# 新主张 · Social-STGCNN（CVPR 2020，arXiv:2002.11927v3）

## 一句话标题

行人轨迹预测只换计分规则，每人各挑最佳误差 0.45 米，全场共用一次 0.60 米

## 一分钟读懂

自动驾驶要预判行人会走到哪。Social-STGCNN 为每人抽 20 条候选路线，只拿最接近真实的算误差，并与 Social-GAN 同表比较。但两边公开代码挑法不同：前者让每个行人各挑一次，后者要求全场共用同一次。用前者的官方权重实测，各挑各的平均误差 0.45 米，与论文的 0.44 相近；改为全场共用，升到 0.60 米，接近表中 Social-GAN 的 0.61。作者曾说明两类模型采样方式不同，不宜照搬。表中领先多少来自模型、多少来自口径还分不清，不等于模型无效。

## 原说法

论文第 5 节说，从预测分布抽 20 个样本，用离真实轨迹最近的样本算平均误差（ADE）和终点误差（FDE），Social-GAN 等也用这种方法。表 2 把两者并列，五个测试集平均 ADE/FDE 为 0.44/0.75 米，Social-GAN 的 S-GAN-P 版为 0.61/1.21 米。表注称概率模型都取 20 个样本中的最佳。

## 动手核对

下面是 ZARA1 测试集一个两人场景的真实打分，单位米，取自 20 次预测中的 3 次，其余 17 次不影响答案。
第 14 次：甲 0.20，乙 0.77
第 19 次：甲 0.52，乙 0.26
第 13 次：甲 0.32，乙 0.31
先让甲、乙各挑自己最小的一次，求两人平均。再只准选一次给两人共用，让平均最小。两个答案差多少？

## 核对结果

各挑各的：(0.20+0.26)/2=0.23 米。共用一次要选第 13 次，得 0.315 米。五个测试集实测（官方权重，抽样 5 轮）：各挑各的 0.45/0.75 米，接近论文；套用 Social-GAN 官方函数为 0.60/1.10 米。与表中 S-GAN-P 相比，平均误差的领先从 0.17 米缩到约 0.01 米，终点误差仍领先 0.11 米。

## 证据边界

作者 2020 年回应：本模型逐人输出分布，Social-GAN 一次生成整场，按场景挑不适合前者。另试让全场行人共用同一组随机数，仍为 0.58/1.07 米。Social-GAN 的数字取自论文表格，未重跑其权重，也不知当年是否用公开脚本算出。若统一为各挑各的，两份公开复算对谁领先结论相反。不能断言排名翻转或有意为之。

## 来源定位

https://arxiv.org/pdf/2002.11927v3#page=5 论文 v3 第 5 节，第 6 页表 2
https://github.com/abduallahmohamed/Social-STGCNN/blob/ebd57aaf34d84763825d05cf9d4eff738d8c96bb/test.py#L107-L125 CVPR 版评测
https://github.com/agrimgupta92/sgan/blob/691231e1adb6a344c7bcea9ebf2534518b226ead/scripts/evaluate_model.py#L44-L55 SGAN 评测
https://github.com/abduallahmohamed/Social-STGCNN/issues/14 作者回应

## 调查记录

### 已有讨论与本稿新增

评分口径不同并非首次发现。2020 至 2021 年，Social-STGCNN 仓库的 [#14](https://github.com/abduallahmohamed/Social-STGCNN/issues/14)、[#27](https://github.com/abduallahmohamed/Social-STGCNN/issues/27)、[#30](https://github.com/abduallahmohamed/Social-STGCNN/issues/30)、[#47](https://github.com/abduallahmohamed/Social-STGCNN/issues/47) 和 Social-GAN 仓库的 [#95](https://github.com/agrimgupta92/sgan/issues/95) 已经提出，论文作者也作了回应。[Joint Metrics Matter](https://arxiv.org/abs/2305.06292v2)（arXiv v2）系统比较过两类指标，基线含 S-GAN，未列 Social-STGCNN。

==本稿新增的是一次实测==：用 Social-STGCNN 的官方权重和原版评测函数，在同一批样本上改用 Social-GAN 的原版挑选函数，量出差多少。查重时（2027-01-02）登记库和全部 PR 标题中未见同一论文。

### 版本

- 论文：arXiv:2002.11927v3。v1 第 5 节的评测描述和表 2 的全部数值相同。CVF 正式版页面返回 403，未核对。
- Social-STGCNN 代码：`ebd57aaf34d84763825d05cf9d4eff738d8c96bb`。README 标明这是 CVPR 精确版本。`test.py` 第 91–126 行与当前主分支 `333d3a5` 一致。权重和测试数据随仓库提供。
- Social-GAN 代码：`691231e1adb6a344c7bcea9ebf2534518b226ead`。论文 arXiv:1803.10892v1。

### 公式复推

记第 k 次采样中第 n 个行人的误差为 e(k,n)，共 K 次、N 人。

- 每人各挑一次：P = (1/N) Σₙ minₖ e(k,n)
- 全场共用一次：S = (1/N) minₖ Σₙ e(k,n)

对任意固定的 k，Σₙ e(k,n) ≥ Σₙ minⱼ e(j,n)。两边对 k 取最小，得 S ≥ P。只有同一次采样恰好让所有人都最小时取等号，N=1 或 K=1 必然相等。所以换规则只会让误差持平或变大，方向由数学决定，要实测的是幅度。论文式 (6)、(7) 只定义距离平均，没有写明在哪一层取最小。

### 代码路径

| 步骤 | Social-STGCNN `test.py` | Social-GAN `evaluate_model.py` |
| --- | --- | --- |
| 采样 | 第 95–97 行，逐时刻逐人从二元高斯分布抽样，20 次 | 第 70–73 行，生成器一次输出整批场景，20 次 |
| 取最小 | 第 120–122 行，[[蓝\|对每个行人取最小]] | 第 51–53 行，[[橙\|先对场景内行人求和，再取最小]] |
| 平均 | 第 124–125 行，除以行人数 | 第 89–90 行，除以行人数 |

两边数据加载都只保留至少两名完整行人的片段，平均分母都按行人计，这两处没有差别。

### 事前预期与推翻条件

运行前写下：若整场景规则带来的变化落在不同种子的波动以内，或两段代码实际等价，就撤回质疑。

### 最小对照（实测，调用 Social-GAN 原版函数）

| 输入（行为采样，列为行人） | 各挑各的 | 全场共用 |
| --- | ---: | ---: |
| 正常对照 [0.2, 0.2]、[0.8, 0.8] | 0.2 | 0.2 |
| 只交换一列 [0.2, 0.8]、[0.8, 0.2] | 0.2 | [[橙\|0.5]] |
| 只采样一次 [0.2, 0.8] | 0.5 | 0.5 |
| 只有一人 [0.2]、[0.8] | 0.2 | 0.2 |

互动步骤的真实例子是 ZARA1 测试集第 101 个场景（从 0 计），种子 0。未舍入到两位的值为第 14 次 0.196/0.774，第 19 次 0.519/0.263，第 13 次 0.315/0.312，两种规则得 0.2295 和 0.3134。正文按两位小数计算，所以写作 0.23 和 0.315。

### 全量实测

官方 `test()` 未改动，在 CPU 上运行，种子 0 得 ETH 0.642/1.081、HOTEL 0.486/0.849、UNIV 0.441/0.798、ZARA1 0.342/0.537、ZARA2 0.305/0.483。重放脚本按同一随机数顺序取样，与官方输出相差不超过 0.000002。下表为种子 0 至 4 的平均，单位米，格式为 ADE/FDE。

| 测试集 | 行人数 | 论文表 2 | 各挑各的 | 全场共用 | 表 2 的 S-GAN-P |
| --- | ---: | ---: | ---: | ---: | ---: |
| ETH | 181 | 0.64/1.11 | 0.65/1.10 | 0.79/1.43 | 0.87/1.62 |
| HOTEL | 1053 | 0.49/0.85 | 0.49/0.85 | 0.65/1.18 | 0.67/1.37 |
| UNIV | 24334 | 0.44/0.79 | 0.44/0.80 | 0.65/1.23 | 0.76/1.52 |
| ZARA1 | 2253 | 0.34/0.53 | 0.34/0.53 | 0.48/0.85 | 0.35/0.68 |
| ZARA2 | 5833 | 0.30/0.48 | 0.31/0.48 | 0.45/0.81 | 0.42/0.84 |
| 五集平均 | | 0.44/0.75 | [[蓝\|0.446/0.754]] | [[橙\|0.604/1.098]] | 0.61/1.21 |

五集平均在 5 个种子间的范围：各挑各的 ADE 0.443–0.450，全场共用 0.602–0.609。变化约 0.16 米，远大于种子波动，推翻条件未触发。

### 反证与替代解释

- **采样方式不同。** 作者在 #14 和 #30 说明，Social-GAN 的一次采样对应整场，行人之间相关；本模型逐人独立抽样，按场景取最小不合适。这一理由成立与否取决于想评什么。为检验影响，改用每个时刻全场共用一组标准正态随机数，单人分布不变。各挑各的仍是 0.447，全场共用为 [[绿\|0.583/1.067]]。这种相关方式只消除了一小部分差距，别的相关方式未试。
- **对手的数字。** S-GAN-P 的 0.61/1.21 与 Social-GAN 论文表 1 一致。该仓库 MODEL_ZOO 说明公开权重的结果优于论文，按其列表自行平均，SGAN-20VP-20 为 0.53/1.04。无法确认论文数字当年由哪版脚本算出。
- **统一成各挑各的会怎样。** 证据冲突。#47 中有用户报告 SGAN-P 为 0.34/0.60，优于 Social-STGCNN；Joint Metrics Matter 表 1 中 S-GAN 各挑各的为 0.528/1.067、全场共用为 0.589/1.212，则落后。后者 ETH 每段平均 1.4 人，本稿为 2.6 人，数据处理不同，不能直接互换。
- **其他基线。** 表 2 其余方法用哪种规则，未逐一核对。作者在 #14 说这些数字抄自各论文。

### 附带观察

论文写用“最近的样本”（单数）计算两个指标，代码却分别取最小。约 60% 的行人，ADE 最小和 FDE 最小来自不同采样。若 FDE 改用 ADE 最小的那次采样，五集平均从 0.75 升到 0.90 米。Social-GAN 的公开脚本同样分开取最小，所以这一点不构成两者间的口径差异。

### 复核步骤

环境为 Python 3.11.9、torch 2.2.2、numpy 1.26.4、networkx 3.1、scipy 1.13.0，仅用 CPU。检出上述两个提交后运行：

```text
mkdir out
python run_official.py <Social-STGCNN 目录> zara1 out 0
python rescore.py <sgan 目录> out zara1 5
python minimal_example.py <sgan 目录> out   # 需先跑完 eth 和 zara1
```

驱动脚本只做兼容处理：`.cuda()` 改为空操作，补两个新版库中改名的函数，数据加载进程数设为 0。UNIV 的官方评测约需 4 分钟，其余各在 1 分钟内。

### 未做项

没有运行 Social-GAN 权重（需另从 Dropbox 下载），没有重新训练，没有联系作者，也没有核对 CVF 正式版。若有人用同一数据加载器跑出 Social-GAN 权重在两种规则下的结果，就能判断统一口径后谁领先。若发现 Social-GAN 论文数字按单人取最小算出，本稿关于表 2 口径不一致的判断应撤回。

### 附件

均为本次原创，不含原始数据集。

- [averages.png](evidence/averages.png)：五集平均对照图，据 results.csv 与论文表 2 绘制。
- [results.csv](evidence/results.csv)：五个测试集、5 个种子的全部汇总值。
- [run_official.py](evidence/run_official.py)：在 CPU 上调用官方评测。
- [rescore.py](evidence/rescore.py)：在同一批样本上套用不同规则。
- [minimal_example.py](evidence/minimal_example.py)：最小对照和两人场景。

### AI 参与

选题、代码追踪、脚本编写、运行和起草由 Claude Code（模型 Claude Opus 5.6）完成。这是同一助手的自查，不是独立复现。利益关系由投稿人在 PR 中本人声明。

## 证据摘抄

### 原文 · 文本
来源 https://arxiv.org/pdf/2002.11927v3#page=5
定位 Social-STGCNN 论文 v3 第 5 页，第 5 节，式 (6) 上方
批注 下一句称 Social-GAN 等工作也采用这种评测。文中没有说明最近的样本是按单个行人还是按整个场景挑。
~~~
the ADE and FDE are computed using the ⟦closest sample⟧ to the ground truth
~~~

### 对照 · 代码
来源 https://github.com/abduallahmohamed/Social-STGCNN/blob/ebd57aaf34d84763825d05cf9d4eff738d8c96bb/test.py#L120-L122
定位 Social-STGCNN ebd57aa（CVPR 版），test.py 第 120–122 行，MIT 许可
批注 循环变量 n 是行人。每个行人从自己的 20 个误差里取最小，不同行人可以取自不同的采样。
~~~
        for n in range(num_of_objs):
            ade_bigls.append(⟦min(ade_ls[n])⟧)
            fde_bigls.append(min(fde_ls[n]))
~~~

### 差异 · 代码
来源 https://github.com/agrimgupta92/sgan/blob/691231e1adb6a344c7bcea9ebf2534518b226ead/scripts/evaluate_model.py#L48-L54
定位 Social-GAN 691231e，evaluate_model.py 第 48–54 行，MIT 许可
批注 start 到 end 是同一场景的行人。先把他们的误差相加，再在 20 次采样里取最小，全场只能共用一次。
~~~
    for (start, end) in seq_start_end:
        start = start.item()
        end = end.item()
        _error = error[start:end]
        ⟦_error = torch.sum(_error, dim=0)
        _error = torch.min(_error)⟧
        sum_ += _error
~~~

## 互动配图

![核对结果 · 看蓝色两条的差距。同一批预测只换挑选规则，灰色取自论文表 2。投稿人自绘，允许公开](evidence/averages.png)
