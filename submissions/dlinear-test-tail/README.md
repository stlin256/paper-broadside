# 新主张 · https://doi.org/10.1609/aaai.v37i9.26317

## 一句话标题

DLinear 旧版测未来 36 周，最后 30 个预测起点没计分

## 一分钟读懂

假设每周都用过去两年的记录预测未来 36 周，预测一次就多一张答卷。DLinear 旧版程序每 32 张一起批改，不够一批的就跳过。用论文的 ILI 公开数据，158 张里只算了前 128 张。上游已修复。用同一组本地训练的权重重测，补回的 30 张恰好更难，均方误差从 2.074 升到 2.235。换一段数据也可能反过来。没有论文当年的权重和运行日志，不能据此改写原表。

## 原说法

AAAI 2023 论文表 1 和表 2 给出 ILI 的 966 周数据，以及预测未来 36 周等设置下的误差。论文未逐项列出测试起点数。按公开程序，最后 193 周用于测试，之前的历史可作输入。每周往前滑一次，只要未来 36 周都在测试段内，就能评一次。

## 动手核对

先算 193−36＋1，得到可用的起点数。每 32 个分一批，能装满几批，还剩多少个？已知前面完整批次合起来的均方误差为 2.074076，剩下部分为 2.923753。把两者各乘起点数，相加后除以总起点数。

## 核对结果

共 158 个起点。4 批装满 128 个，余 30 个，占约 19%。加权后约 2.235407。公开数据上用同一组本地训练权重实测，旧版只算前 128 个，修复版算全 158 个，前 128 个的误差逐项相同。这里数的是互相重叠的预测窗口。

## 证据边界

上游 #58 已讨论并修复。相同批大小可能让模型少算同一段，排名未必变。尾段误差低时补回会拉低均值。这里只跑了一个训练种子。局部对照不能确认论文当时用了哪版程序、多少个起点，也不能据此判断不同模型的优劣。

## 来源定位

https://ojs.aaai.org/index.php/AAAI/article/view/26317/26089 AAAI 2023 第 11124 页表 1、2 · https://github.com/cure-lab/LTSF-Linear/blob/a65bd85be6dd2f73f7b3fcea5e26374b0592e44b/data_provider/data_factory.py#L18-L22 旧版测试分批 · https://github.com/cure-lab/LTSF-Linear/issues/58 上游讨论与修复说明，实测修复版 0c11366

## 调查记录

### 先算应该有多少次预测

2026-12-30 核对 Zeng 等《Are Transformers Effective for Time Series Forecasting?》的 [AAAI 2023 版](https://doi.org/10.1609/aaai.v37i9.26317) 第 11124 页表 1、2，以及 [arXiv 2205.13504v3](https://arxiv.org/pdf/2205.13504v3#page=5) 第 5 页。表 2 在多变量设置下比较均方误差 MSE 和平均绝对误差 MAE。本文只检验公开代码选了哪些测试样本及其影响。论文没有明说所有可能的起点都计入了表格。

先以 ETTh1 预测 96 小时检验。设测试段长度为 T，预测长度为 H，回看 L 个历史点。测试用数组额外保留了前面的 L 点，故起点数为 (T+L)−L−H+1=T−H+1。相邻两个窗口的目标重叠 H−1 个点。若每批 B 个且丢弃不满批的部分，实际计入数量应为 B×⌊(T−H+1)/B⌋。若最后一批被保留，或汇总时补齐了遗漏的预测，这一推断就不成立。

按 [ETTh1 脚本](https://github.com/cure-lab/LTSF-Linear/blob/a65bd85be6dd2f73f7b3fcea5e26374b0592e44b/scripts/EXP-LongForecasting/Linear/etth1.sh#L9-L25) 取 L=336、B=32。加载器用 4×30×24=2880 个测试时点。用与表 1 相同长度的 **合成序列** 跑原版采样器，2785 个只少 1 个。查到 [上游 #58](https://github.com/cure-lab/LTSF-Linear/issues/58) 对小数据集的讨论后，进一步核对同表的 ILI，保留全部四种预测长度，避免只报差异最大的情形。

### 静态路径和上游回应

1. [旧版 ILI 脚本](https://github.com/cure-lab/LTSF-Linear/blob/a65bd85be6dd2f73f7b3fcea5e26374b0592e44b/scripts/EXP-LongForecasting/Linear/ili.sh#L9-L70) 选择 DLinear、多变量、7 列、回看 104 周、标签长度 18、预测 24/36/48/60 周、批大小 32、学习率 0.01。[run_longExp.py](https://github.com/cure-lab/LTSF-Linear/blob/a65bd85be6dd2f73f7b3fcea5e26374b0592e44b/run_longExp.py#L118-L124) 训练后调用 `exp.test`。选择最优权重看验证损失，本文检查的是最后的测试指标。
2. [data_loader.py 第 235–290 行](https://github.com/cure-lab/LTSF-Linear/blob/a65bd85be6dd2f73f7b3fcea5e26374b0592e44b/data_provider/data_loader.py#L235-L290) 按训练段拟合标准化。966 行中，训练 676 行，验证 97 行，测试 193 行。测试数据切片起点向前借 104 行。每个起点都能给出 36×7 个误差。`label_len` 只影响返回的历史标签长度。
3. 旧版 [data_factory.py](https://github.com/cure-lab/LTSF-Linear/blob/a65bd85be6dd2f73f7b3fcea5e26374b0592e44b/data_provider/data_factory.py#L18-L50) 设 `shuffle=False`、`drop_last=True`，漏掉的是时间顺序最后一批。[exp_main.py](https://github.com/cure-lab/LTSF-Linear/blob/a65bd85be6dd2f73f7b3fcea5e26374b0592e44b/exp/exp_main.py#L212-L304) 只收集测试加载器送来的预测和标签，取最后 H 步。[metrics.py](https://github.com/cure-lab/LTSF-Linear/blob/a65bd85be6dd2f73f7b3fcea5e26374b0592e44b/utils/metrics.py#L15-L20) 对全部元素求平均。H=36 时，旧分母为 128×36×7=32,256，全量分母为 158×36×7=39,816。
4. [维护者说明](https://github.com/cure-lab/LTSF-Linear/issues/58#issuecomment-1470293604) 指出 ILI 和 ETTh1/2 上采用与对比模型相同的批大小 32，认可应修正。2023 年 3 月 15 日的 [6fe4c28](https://github.com/cure-lab/LTSF-Linear/commit/6fe4c28ff36b4228792f2bbe513e807577e4a57e) 保留测试末批。3 月 17 日的 [932c61d](https://github.com/cure-lab/LTSF-Linear/commit/932c61d4908e22d96730920d6ecb8e158a33d31b) 改用按首维拼接。实测的 [0c11366](https://github.com/cure-lab/LTSF-Linear/blob/0c113668a3b88c4c4ee586b8c5ec3e539c4de5a6/exp/exp_main.py#L281-L290) 已含两处改动。当前版本无此丢弃现象。

### 最小样例和反向对照

取 158 个起点，每个起点只设一个合成误差。前 128 个误差为 0，后 30 个为 1。按实测采样索引选取后调用上游 `metric`，MSE 和 MAE 都应是有误差的起点比例。旧版批大小为 1、8、16、32 时分别计入 158、152、144、128 个，实测分别得 0.189873、0.157895、0.111111、0。修复版四次均得 0.189873。把每个误差都设为 1，各次得分也都为 1。少算窗口并不必然改变均值。

### 真实公开数据，固定同一组权重比两次

从[项目 README 第 89 行](https://github.com/cure-lab/LTSF-Linear/blob/0c113668a3b88c4c4ee586b8c5ec3e539c4de5a6/README.md#L89) 所指的 Autoformer 数据目录取 [ILI 文件](https://drive.google.com/file/d/1n4kDxT38rQEGmczIaYaaUWqRPWs-rtcH/view)。仅用公开汇总时间序列。对每个 H 各用 2023 年 3 月 10 日的 a65bd85 在 CPU 训练一次，把本次生成的最佳验证权重原样复制给后续版本，再以 `--is_training 0` 测试。每个 H 内只比较同一份权重。脚本还从 CSV 独立构造目标并用保存的预测重算两项误差。

| 预测周数 | 旧版 / 修复版窗口数 | 旧版 MSE | 修复版 MSE | 旧版 MAE | 修复版 MAE | 补回部分 MSE |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 24 | 160 / 170 | 2.047492 | 2.279543 | 1.007521 | 1.060639 | 5.992366 |
| 36 | 128 / 158 | 2.074076 | 2.235407 | 1.001514 | 1.058789 | 2.923753 |
| 48 | 128 / 146 | 2.154073 | 2.298314 | 1.030529 | 1.078803 | 3.324032 |
| 60 | 128 / 134 | 2.454742 | 2.573103 | 1.130557 | 1.157084 | 5.098153 |

在四组共同覆盖的窗口上，对应误差的最大绝对差都为 0。以 36 周为例，(128×2.074076+30×2.923753)/158≈2.235407。中间版 6fe4c28 也能选到 158 个起点，但在本机 numpy 1.24.4 下，`exp_main.py` 第 280 行把长度不齐的批次转数组时报 ValueError，因此未给中间版填分。以上均为本次运行结果。

### 与原表的距离

正式版表 2 的 ILI、36 周、DLinear 栏是 1.963 和 0.963。本机两次均未重现该值。按论文列名定位，[上游 #70](https://github.com/cure-lab/LTSF-Linear/issues/70) 另有仓库汇总表行名的讨论。项目 [README 的脚本更新说明](https://github.com/cure-lab/LTSF-Linear/blob/0c113668a3b88c4c4ee586b8c5ec3e539c4de5a6/README.md#L15-L17) 和 [#39](https://github.com/cure-lab/LTSF-Linear/issues/39#issuecomment-1398345611) 也提示实现与初始化曾变动，后者举的是汇率数据。不能把本机与论文的差值全部归给末批。

两版选择的共同窗口一致，只能证明在这里补回尾段如何改变平均数。作者当时可能用相同批大小保持各模型的测试子集一致，也可能采用其他脚本。未取得论文权重、逐窗输出或原始提交号。要判断表内比较，应逐模型对齐测试起点和预处理后再算。未重跑其他模型，未估计跨种子方差。

### 重跑方式

Python 3.9.6、PyTorch 2.0.0 CPU、numpy 1.24.4、pandas 1.5.3、scikit-learn 1.3.2、scipy 1.13.1、matplotlib 3.8.4。保留脚本种子 2021、最多 10 轮、早停耐心 3。改用单线程 CPU 及 `--num_workers 0`。从投稿目录执行以下命令。脚本校验数据摘要，在临时目录提取三个提交的必要源码，调用原训练测试入口。定稿脚本本机完整运行两次，标准输出一致，同一种子重跑不能替代不同种子的实验。

```sh
git clone https://github.com/cure-lab/LTSF-Linear.git
curl -fL 'https://drive.usercontent.google.com/download?id=1n4kDxT38rQEGmczIaYaaUWqRPWs-rtcH&export=download' -o national_illness.csv
python evidence/check.py LTSF-Linear national_illness.csv
```

### 材料和参与

[检查脚本](evidence/check.py) 为本次自写，[运行输出](evidence/results.txt) 由脚本在本地产生。两份附件均可全文公开。原创代码和文档按 MITNC-1.0，原创数据按 CC BY 4.0 授权。第三方论文、代码和数据保留原许可，仅提供定位。OpenAI Codex（GPT-6）完成选题、检索、推导、编程、执行、写作和互动自查。这些工作共用材料，不构成多份独立复现。操作者未另提供个人利益关系声明，未声称已经逐项人工复核。
