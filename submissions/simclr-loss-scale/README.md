# 新主张 · https://proceedings.mlr.press/v119/chen20j.html

## 一句话标题

SimCLR 四张小图轮流找同伴，损失该除以几？

## 一分钟读懂

把两张照片各裁两次，拿一张小图问电脑“其余三张里，哪张和它来自同一张照片？”SimCLR 靠这类练习学认图。四张小图轮流出题，电脑给正确答案分配的概率越低，记下的“损失”就越大。用模拟数据核对发现，论文把四次损失一起平均，公开代码则每两次取一次平均，再把两个平均值相加。比较训练日志前，得先统一计算口径。这可能只是计量习惯，推不出识别准确率变了。把四个数平分为两组，你也能算出差别。

## 原说法

SimCLR 论文式（1）规定，每张小图都要排除自己，保留同源的另一张。算法 1 让两组变换后的图像轮流出题。N 张原图共出 2N 道题，把每题的损失加起来除以 2N。

## 动手核对

取两张原图，假设四张小图的特征都相同。每题三个候选等可能，正确答案的概率是 1/3，单题损失为 −ln(1/3)≈1.0986。写下四个 1.0986，先算四个数的平均值。再按第一轮、第二轮裁剪分成两组，每组两个数，分别求平均后相加。第二个结果是第一个的几倍？

## 核对结果

论文算法复算约为 1.0986。同一批模拟特征，默认等权、温度设为 1，在单 CPU 副本上用 TensorFlow 2.16.2 实测官方两版函数（根目录用 v1 兼容接口），都返回约 2.1972。代码把两组均值相加，得到论文对比损失的两倍。作者在 2021 年已确认这个系数。对照时只将日志中的对比项减半，别把其他损失也减半。

## 证据边界

这里只核对训练中的对比损失，差异可能来自计量习惯。单独最小化这一项时最优点相同。另测论文用的 LARS 优化器，关闭权重衰减后，它能自动调整部分参数的步长，抵消梯度缩放。本例中的偏置没有这种调节。未重跑原训练，不能据此判断准确率或排名变化。

## 来源定位

https://proceedings.mlr.press/v119/chen20j/chen20j.pdf#page=3 ICML 2020 第 2 页式（1）、第 3 页算法 1
https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/objective.py#L82-L88 根目录第 82–88 行、同提交 tf2/objective.py 第 83–89 行及 lars_optimizer.py 第 98–118 行
https://github.com/google-research/simclr/issues/51#issuecomment-860226024 2021-06-13 作者回复及上一条提问

## 调查记录

### 要复核的只有一个量

Chen 等的 [A Simple Framework for Contrastive Learning of Visual Representations](https://proceedings.mlr.press/v119/chen20j.html)（ICML 2020，PMLR 119，1597–1607 页）用两种变换后的图像互相配对。本文只问，在相同的两组投影向量、相同温度、单副本和默认等权下，官方预训练函数返回的对比损失，是否等于算法 1 的批平均值？

2026-12-30 查阅。逐页定位 [正式版式（1）](https://proceedings.mlr.press/v119/chen20j/chen20j.pdf#page=2)和[算法 1](https://proceedings.mlr.press/v119/chen20j/chen20j.pdf#page=3)，回看 PDF 排版、脚注与 §2.2–2.3。[预印本 v3](https://arxiv.org/pdf/2002.05709v3#page=3)（2020-07-01）分母相同。[版本记录](https://arxiv.org/abs/2002.05709)列出 v1–v3，预印本 [DOI](https://doi.org/10.48550/arXiv.2002.05709) 指向 arXiv。PMLR 引用条目未列会议版 DOI。正文第一页脚注给出作者仓库。

**已有公开说明。** [2021-06-09 的提问](https://github.com/google-research/simclr/issues/51#issuecomment-857305304)明确问根目录实现的损失是否放大两倍，[作者 6 月 13 日确认](https://github.com/google-research/simclr/issues/51#issuecomment-860226024)。回复没有说明动机或下游影响。本稿复核已知差异，新增内容是可重跑的函数、损失集合、梯度与更新量对照。投稿类型“新主张”表示在本库新登记。

### 先从公式推预期

N 是原图数，两个视图记为 Aᵢ、Bᵢ。每行投影向量非零，温度 τ>0。将向量除以各自长度，点积记作 s。式（1）的分母有 2N−1 项，包含正确配对 j，排除出题者 i。取自然对数可得

    ℓ(i,j) = log Σ[k≠i] exp(sᵢₖ/τ) − sᵢⱼ/τ
    aᵢ = ℓ(Aᵢ,Bᵢ)        bᵢ = ℓ(Bᵢ,Aᵢ)
    L论文 = Σᵢ₌₁…N (aᵢ+bᵢ)/(2N) = (mean(a)+mean(b))/2

这里的 2N−1 是一道题的候选数，2N 是整批的题数。把两组均值直接相加，得到 Σ(aᵢ+bᵢ)/N。差异出在整批如何平均，每题用的候选没有变。对照同一批输入时，可以把日志中单列的对比项除以 2。监督、正则等其他项不能一起除。

读实现前写下预期。N=1 时只剩正确答案，两种写法都是 0，不能用这一例判断倍数。只把原图数增至 2，保持所有向量为 (1,0)、τ=1。每题概率为 e/(3e)=1/3，四题平均应为 ln 3，分组均值之和为 2 ln 3。只要发现上游给每个方向半权、最终按 2N 归约，或调用点再除以二，就撤回相应环节的差异判断。再用可分辨的配对和两个方向均值不同的输入排除平局巧合。

### 从预训练入口追到损失汇总（静态检查）

固定 [google-research/simclr 提交 383d414](https://github.com/google-research/simclr/tree/383d4143fd8cf7879ae10f1046a9baeb753ff438)（2023-05-22）。下列训练流程按代码阅读，实际执行范围见下一节。

1. [根目录示例](https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/README.md#L74-L109)中，CIFAR-10 预训练指定 N=512、τ=0.5、关闭 TPU。ImageNet 例用 N=4096、τ=0.1 和 TPU。对照 [run.py](https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/run.py#L414-L438) 第 110–114、171、191–203、414–438 行，模式为预训练，默认归一化，投影宽度 128，优化器为 LARS。前一命令覆盖温度默认值，未关闭归一化。
2. [data.py](https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/data.py#L120-L148) 对同一原图变换两次，按通道拼接，训练时保留完整批。[model.py](https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/model.py#L41-L94) 拆开通道，沿批维拼成先 A 后 B 的 2N 行，经过编码器和[投影头](https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/model_util.py#L141-L177)，传入归一化开关、温度、TPU 上下文，未传半权。标签掩码用于另一条微调分支。
3. [objective.py 第 34–88 行](https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/objective.py#L34-L88) 把 2N×d 拆为两个 N×d。单副本的四个相似度矩阵各为 N×N。同组对角减去 10⁹，跨组对角为正样本。每个方向拼成 N×2N，两次[交叉熵](https://www.tensorflow.org/api_docs/python/tf/compat/v1/losses/softmax_cross_entropy)在默认权重 1 下各平均 N 行。函数返回两者之和。两项已分别进损失集合，[model.py 第 92–94、133–136、153–160 行](https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/model.py#L92-L160)取集合总和用于优化，返回值另供日志使用，没有再加一次或除以二。
4. [TF2 示例](https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/tf2/README.md#L58-L67)在非 TPU 模式下走 [MirroredStrategy](https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/tf2/run.py#L490-L526)。[数据变换](https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/tf2/data.py#L48-L88)和[模型拼接](https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/tf2/model.py#L252-L280)仍按两组排列。[tf2/objective.py](https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/tf2/objective.py#L52-L89)先逐行加，再对 N 行取平均，与根目录结果等价。[tf2/run.py](https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/tf2/run.py#L577-L622)单记对比项，还可叠加监督项和正则项。最后除以副本数，单副本除以 1。这里不能把整个训练目标都称为两倍。

### 实际执行与可复算输入

[检查脚本](evidence/check.py)只加载固定提交中两个 `objective.py` 和根目录 `lars_optimizer.py`，先比对三个文件的 SHA-256，再执行验证过的原文件内容。使用 Python 3.10.17、TensorFlow 2.16.2、NumPy 1.26.4、arm64 CPU。根目录用 `tf.compat.v1` 图模式，TF2 用单 CPU 的 `MirroredStrategy`。根目录 [requirements.txt](https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/requirements.txt) 指定 TensorFlow 1.15.4，本次使用兼容接口，未复建历史环境。

从[固定版本源码包](https://github.com/google-research/simclr/archive/383d4143fd8cf7879ae10f1046a9baeb753ff438.tar.gz)解压取得根目录。在独立 Python 3.10 环境中，从投稿目录运行以下两行，将最后一个参数换成解压目录。脚本不联网、不下载权重。

```sh
python -m pip install tensorflow==2.16.2 numpy==1.26.4
python evidence/check.py /path/to/simclr
```

输入都是构造的投影特征，没有读图。自写 NumPy 参考程序按论文交错配对，用 float64 逐题算完再平均。原函数用 float32。下面是全部五组预设输入，记 e=(1,0)、f=(0,1)，竖线分隔 A、B 两组。[完整输出](evidence/results.txt)保留分方向结果。下表保留六位小数，检验用未舍入值。

| 条件 | 输入 A ｜ B | τ | 论文复算 | 根目录实测 | TF2 实测 |
| --- | --- | ---: | ---: | ---: | ---: |
| 单图边界 | e ｜ e | 1 | 0 | 0 | 0 |
| 只增加一对 | e,e ｜ e,e | 1 | 1.098612 | 2.197225 | 2.197225 |
| 同源吻合、异源正交 | e,f ｜ e,f | 1 | 0.551445 | 1.102889 | 1.102889 |
| 方向不对称 | e,f ｜ (1,1),(−1,2) | 0.5 | 0.533917 | 1.067834 | 1.067834 |
| 仅匹配示例批大小、宽度和温度 | 两组各 512 个相同的 128 维首单位向量 | 0.5 | 6.930495 | 13.860991 | 13.860991 |

- 各方向先单独核对。第三行每题应为 ln(1+2/exp(1))。第四行图模式两组均值约 0.456130 和 0.611704，仍满足相加关系。五组的根目录集合总和均等于函数返回值，图中不含其他损失。非零的四组均符合 2L。相对容差 0，绝对容差 2×10⁻⁶，大批次放宽至 5×10⁻⁶ 以容纳 float32 归约误差。
- **反向对照。** 只将第二行根目录函数的 `weights` 从 1 改为 0.5，返回值和集合总和均变为 1.098612309，能对上论文。官方预训练调用未传此值。
- **梯度。** 对第四行 8 个坐标分别用步长 10⁻³、10⁻⁴、10⁻⁵ 做论文函数中心差分。两版对输入的自动微分与两倍差分值比较，三种步长合计最大绝对误差约 4.15×10⁻⁷。没有对整个网络求导。

### 为什么不能把这个倍数搬到参数更新或准确率上

1. 单独把目标乘正常数不改变最优点集合。论文 §2.2–2.3 使用 LARS。核对[优化器配置](https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/model_util.py#L86-L106)和[逐层更新](https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/lars_optimizer.py#L76-L118)，当权重和梯度范数非零、无衰减、启用层自适应时，梯度 g 前的系数含 ‖w‖/‖g‖。把 g 换为 2g，系数就减半。若有衰减，2g+λw 一般不等于 2(g+λw)。
2. **实际调用根目录 LARS 做单步反例。** 另造 w=(3,4)，分别传入 g=(0,1) 和 (0,2)，每次重置动量，学习率 1，衰减 0。名为 kernel 的参数两次都减少约 (0,0.005000114)。改名为 bias 使其落入排除名单，分别减少 (0,1) 和 (0,2)。这组人工梯度与上表分开，说明两种结果都可能。原实验有权重衰减，不能直接套用这个反例。
3. [补充材料 §B.1](https://proceedings.mlr.press/v119/chen20j/chen20j-supp.pdf#page=2)与[学习率调度](https://github.com/google-research/simclr/blob/383d4143fd8cf7879ae10f1046a9baeb753ff438/model_util.py#L59-L83)显示 N=4096 时 0.075√4096 和 0.3×4096/256 同为 4.8。这里没有另减半的证据。README 的 ImageNet 命令写衰减 10⁻⁴，论文 §2.3 写 10⁻⁶，不能假定示例命令复原了所有历史设置。

### 检索范围、未做项和材料归属

[早期公开实现](https://github.com/google-research/simclr/blob/be133b38fb21abb77403391dc6db3412edfe92f2/objective.py#L86-L92)已将两项相加，[TF2 目录](https://github.com/google-research/simclr/commit/be265c2266ba20ed5a6eb8fdb80817f591c8625f)在论文发表后加入。查过 PMLR 正文和补充材料、arXiv 版本页、作者仓库相关 issue 与 PR，检索词含 SimCLR、erratum、loss、divide、half、scale、twice。找到上述作者回应，未查到将算法 1 分母改为 N 的正式更正。按题名、SimCLR、2002.05709 和 chen20j 查[登记库](https://stlin256.github.io/paper-broadside/registry.json)与[开放 PR](https://github.com/stlin256/paper-broadside/pulls)，当次快照 93 条案件、45 个开放 PR，未命中。

没有运行完整训练入口、数据增强、跨 TPU 汇总或分类评测，未核定原实验实际提交，也没重算主表。要判断训练影响，需固定当时配置、初值、数据顺序和优化器，仅改变损失系数，分别记录逐层更新并重复线性评估。没有这些对照，不能判断准确率、排名或论文主要结论是否受影响。

OpenAI Codex（GPT-6）辅助选题、查源、推导、写脚本、调用上游函数、审阅反例与起草。两个实现和作者回复同源，复算、运行与 AI 自查不计作独立团队或人工复核。未以任何论文作者或维护者身份发言。

拟公开附件仅两件。[check.py](evidence/check.py) 为本次自写的复算与实测脚本，拟随原创文档按 MITNC-1.0 提供。[results.txt](evidence/results.txt) 是该脚本在合成输入上的标准输出，拟按 CC BY 4.0 提供。均可逐行审阅，不含原数据、模型、外部代码副本或个人路径。论文、上游代码和讨论只给链接，权利归原权利人。
