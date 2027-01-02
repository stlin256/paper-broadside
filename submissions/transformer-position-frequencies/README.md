# 新主张 · https://arxiv.org/abs/1706.03762v7

## 一句话标题

Transformer 基础版位置编码的 256 种频率，公式与默认代码只重合 1 种

## 一分钟读懂

机器翻译要分清词序。比如“猫追狗”和“狗追猫”用词相同，意思却反了。Transformer 用一串随词序变化的数标记位置，叫位置编码。论文表 3 的基础版用 512 个数，两两一组。每组变化的快慢叫频率。看最慢的一组，第 3.5 节公式把位置编号除以约 9646.62，再算正弦和余弦。实测作者公开的 Tensor2Tensor 1.0.3 默认代码，除数约为 10000，频率比公式低约 3.53%。照公式重写，模型收到的数会有差别。翻译质量是否受影响还不知道。

## 原说法

《Attention Is All You Need》第 3.5 节给每组配两条周期变化的波，分别取同一角度的正弦和余弦。角度等于位置编号除以一个数。组号 i 从 0 起，公式给的除数是 10000 的 (2i/总维数) 次方。除数越大，变化越慢。波长就是波变化一整圈的跨度。同段写的波长范围是 2π 到 10000×2π 个位置。

## 动手核对

假设只用 4 个数，分成编号 0、1 两组。先算第 0 组，再算第 1 组。按论文，除数是 10000 的 i/2 次方。按公开代码默认值，除数是 10000 的 i/(2−1) 次方。0 次方得 1，1/2 次方就是开平方。把两边的除数从小到大写下来，只换顺序能对齐吗？

## 核对结果

四维手算，论文除数为 1、100，代码为 1、10000，换序也对不上。按组配好正余弦后，位置 0 两边相同。到位置 1，第二组正弦按公式约为 0.01，原函数实测约为 0.0001。512 维实测，允许百万分之二的相对误差，只有 1 种频率重合。只把代码上限改成公式的最大除数（约 9646.62），256 种频率就都对齐了。

## 证据边界

代码取到了文字描述的两个端点，公式可能只把 10000 当上界。512 维下按组号比，代码频率比公式最多低约 3.53%。两种做法都能表示相对位置。实测用了合成输入，未确认论文训练时的代码和参数。表 3 比较的是固定与学出来的位置编码，没有单独比较这两套频率。判断翻译分数是否改变还需同条件重训和评测。

## 来源定位

https://arxiv.org/pdf/1706.03762v7 v7 第 6 页 §3.5 两式与下文，第 9 页表 3 的 base 和 (E) 行。 https://github.com/tensorflow/tensor2tensor/blob/e34d6642a1b8c928d20a949b66b327d72908578b/tensor2tensor/models/common_attention.py#L29-L70 Tensor2Tensor v1.0.3，add_timing_signal_1d 第 60–67 行，默认参数见第 29 行。

## 调查记录

### 核查的问题和判据

2027-01-02 核对 Vaswani 等人的《Attention Is All You Need》。[第 7 节](https://arxiv.org/pdf/1706.03762v7#page=10)给出了 Tensor2Tensor 仓库，未给实验提交号。这里核查按论文第 3.5 节生成的固定位置编码与该仓库 v1.0.3 基础版的默认输出，能否用同一套坐标重排逐位置对齐。导读中“猫追狗”和“狗追猫”是自拟例句，数值取自表 3 的维数和下述计算。

先按论文写下预期。若默认配置绕开这个函数、实际使用同一组频率，或两边经固定重排后处处相同，就撤回相应质疑。按波长范围的文字取到两个端点，也是预先列出的另一种解释。比较对象是加到词向量上的那串数，不能从差异大小推导翻译好坏。

### 先从公式算到最后一组

[会议版第 6 页](https://proceedings.neurips.cc/paper_files/paper/2017/file/3f5ee243547dee91fbd053c1c4a845aa-Paper.pdf#page=6)和 [arXiv v7 第 6 页](https://arxiv.org/pdf/1706.03762v7#page=6)都写了两条未编号的公式。令总维数为偶数 `d=2m≥4`。位置 `p` 从 0 开始，每一组占用第 `2i` 和 `2i+1` 两个坐标，所以 `i=0,…,m−1`。把第 i 组的除数记作 `sᵢ`，两个值就是 `sin(p/sᵢ)` 和 `cos(p/sᵢ)`。

- 公式给出 `sᵢ=10000^(2i/d)=10000^(i/m)`。每前进一格，角度增加 `1/sᵢ` 弧度，波长为 `2πsᵢ`。最后一个除数是 `10000^((m−1)/m)`，达不到 10000。
- 若两端恰取 1 和 10000，m 个点之间只有 m−1 段，公比 r 满足 `r^(m−1)=10000`，所以 `sᵢ=10000^(i/(m−1))`。这与公式后的波长描述相符。
- 不要求组号相同。任意两组要有相同的频率，须有 `i/m=j/(m−1)`。因 m 与 m−1 互质，m 必须整除 i。范围内只有 `i=j=0`。基础版 m=256，另外 255 种各不相同。
- 按同一组号比，代码频率除以公式频率为 `10000^(−i/(m(m−1)))`。第 255 组差得最多，相对降幅 `1−10000^(−1/256)≈3.53384%`，实测约 3.53385%。这一组每格角度相差约 0.00000366 弧度。这里的百分比衡量角频率，即每格转过的角度。

**如何一次排除所有固定换序？** 把位置 0 和 1 的向量逐项相乘再求和，叫点积。两个向量同时换序，点积不变。位置 0 每组是 (0, 1)，所以点积是所有 `cos(1/sᵢ)` 之和。对每个 i>0，取到上限的方案角度更小，余弦更大，两边的和必然不同。这连拆散正余弦配对再重排也排除了。两种方案各自都满足三角加法公式，平移 k 格仍能用每组旋转 `k/sᵢ` 来表示。

### 沿公开代码追到输入与损失

固定 [Tensor2Tensor v1.0.3](https://github.com/tensorflow/tensor2tensor/blob/e34d6642a1b8c928d20a949b66b327d72908578b/README.md#L25-L64)，提交 `e34d6642a1b8c928d20a949b66b327d72908578b`（2017-06-20）。以下为**静态追踪**。README 的英译德示例使用 `wmt_ende_tokens_32k`、`transformer`、`transformer_base`，没有另传参数覆盖位置选项。

1. [训练入口](https://github.com/tensorflow/tensor2tensor/blob/e34d6642a1b8c928d20a949b66b327d72908578b/tensor2tensor/bin/t2t-trainer#L41-L51)把参数传给 [trainer_utils.py](https://github.com/tensorflow/tensor2tensor/blob/e34d6642a1b8c928d20a949b66b327d72908578b/tensor2tensor/utils/trainer_utils.py#L131-L236)。第 133、208–213 行先取预设再应用覆盖项。[基础版预设](https://github.com/tensorflow/tensor2tensor/blob/e34d6642a1b8c928d20a949b66b327d72908578b/tensor2tensor/models/transformer.py#L245-L277)指定 512 维、最大长度 256、`pos="timing"`。
2. [任务映射表](https://github.com/tensorflow/tensor2tensor/blob/e34d6642a1b8c928d20a949b66b327d72908578b/tensor2tensor/data_generators/problem_hparams.py#L682)调用[英译德配置](https://github.com/tensorflow/tensor2tensor/blob/e34d6642a1b8c928d20a949b66b327d72908578b/tensor2tensor/data_generators/problem_hparams.py#L421-L439)，输入和目标都经 [SymbolModality](https://github.com/tensorflow/tensor2tensor/blob/e34d6642a1b8c928d20a949b66b327d72908578b/tensor2tensor/utils/modality.py#L228-L249) 查词向量，零编号被遮去。[模型选择](https://github.com/tensorflow/tensor2tensor/blob/e34d6642a1b8c928d20a949b66b327d72908578b/tensor2tensor/utils/trainer_utils.py#L385-L406)进入 [model_fn](https://github.com/tensorflow/tensor2tensor/blob/e34d6642a1b8c928d20a949b66b327d72908578b/tensor2tensor/utils/t2t_model.py#L300-L413)，单任务第 0 项不跳过模型主体。
3. [Transformer 主体及准备函数](https://github.com/tensorflow/tensor2tensor/blob/e34d6642a1b8c928d20a949b66b327d72908578b/tensor2tensor/models/transformer.py#L45-L131)先移除形状中多余的单维轴。编码器加上目标语言向量，解码器将目标向右移一格。第 110、130 行都只传入张量，沿用 [默认值 1 和 10000](https://github.com/tensorflow/tensor2tensor/blob/e34d6642a1b8c928d20a949b66b327d72908578b/tensor2tensor/models/common_attention.py#L29-L70)。长度为 L 时，取位置 0 到 L−1。第 60–66 行先用 `ln(10000)/(m−1)` 算步长，再取负指数，正好得到第二种分法的 `1/sᵢ`。第 67 行将所有正弦排在所有余弦前。偶数维时无额外补列，同一串位置数加到批内每条输入上。
4. 随后才做训练时的随机丢弃、[注意力投影和加权](https://github.com/tensorflow/tensor2tensor/blob/e34d6642a1b8c928d20a949b66b327d72908578b/tensor2tensor/models/common_attention.py#L320-L397)，最后由 [词表输出与损失](https://github.com/tensorflow/tensor2tensor/blob/e34d6642a1b8c928d20a949b66b327d72908578b/tensor2tensor/utils/modality.py#L139-L159) 汇总。下文的实测点积仅用于辨别位置向量，不等于模型投影后的注意力分数。

### 实测与复算分开看

在 Windows x64 上使用 Python 3.6.8、TensorFlow 1.2.1 的 CPU 版、NumPy 1.16.6、protobuf 3.19.6。加载上述提交的原模块，未替换算子。独立复算用精确分数比较指数，三角函数用双精度。原函数用 32 位浮点数。

- **正常对照和最小样例。** 给 `add_timing_signal_1d` 全零张量 `[1,2,d]`，即 1 条、2 个位置、d 个数。四维是满足至少两组的最小偶数维示例。将两边各自的正余弦按组号配回去，位置 0 都是 (0,1,0,1)。只把位置换成 1，第一组仍匹配，第二组立即不同。
- **基础版全查。** 用 d=512 重做。由位置 1 每对正余弦用 `atan2(正弦,余弦)` 还原角度。所有角度在 (0,1] 弧度内，不会绕一整圈。每个实测值与公式的全部 256 个候选逐一比，容许相对误差 0.000002，只有 1 个命中。与包含两端的算法相比，最大相对误差约 0.000000571。
- **对照点积。** 点积容许绝对误差 0.00001。下表的第二列和第三列是手推后用程序复算的数，后两列用原函数输出。各组按从快到慢排列。

| 维数 | 公式点积 | 含两端的点积 | 实测点积 | 位置 1 末组正弦实测 |
| --- | ---: | ---: | ---: | ---: |
| 4 | 1.540252 | 1.540302 | 1.540302 | 0.00010000 |
| 512 | 249.102098 | 249.128125 | 249.128125 | 0.00010000 |

也查了中间一组。取长度为 101 的合成序列、位置 100、组号 128，论文除数恰为 100，正弦应为 `sin(1)≈0.841471`，实测为 0.831667。

**反向对照。** 仅在调用原函数时改传 `max_timescale=10000^((m−1)/m)`。再取 `i/(m−1)` 次方后，两个指数相乘恰好得到 `i/m`，还原了论文公式。四维传入 100，2/2 组对齐。512 维传入按公式计算的 9646.616199…（未先舍入到两位小数），256/256 组对齐，最大相对误差约 0.000000528。该参数是本次人为设置的，默认调用没有传它。

**公开模型的训练路径是否用到了它？** 调用原版两个准备函数，输入形状均为 `[1,2,512]`、值 0.25，目标语言编号 8，复用同一目标语言向量（初值 0.125）。各自比较 `timing` 开启与关闭时的输出，取差后与直接调用位置函数的结果比较，最大绝对偏差均为 0.0000000596，小于 0.0000002。另用 32 项合成词表，输入和目标编号都是 [2,3]，随机种子 7，执行 `Transformer.model_fn(train=True)` 一次前向计算。沿损失的输入回溯，两处正余弦张量均与原函数逐项相同，损失有限。没有更新权重。

### 反证、更正与影响

- **可能是有意取到上限。** [初版 v1 第 5 页](https://arxiv.org/pdf/1706.03762v1#page=5)、[v5 第 6 页](https://arxiv.org/pdf/1706.03762v5#page=6)、会议版和 [v7 第 6 页](https://arxiv.org/pdf/1706.03762v7#page=6)的指数相同。v7 发布于 2023-08-02，[预印本 DOI](https://doi.org/10.48550/arXiv.1706.03762)。公式下的波长范围和函数说明都支持包含两端的理解。[会议页面](https://proceedings.neurips.cc/paper/2017/hash/3f5ee243547dee91fbd053c1c4a845aa-Abstract.html)未列单独补充文件，核对的版本中未找到改写该指数的勘误。
- **换序的解释能走多远？** [问题 #1423](https://github.com/tensorflow/tensor2tensor/issues/1423) 已问及频率和排列，回复指向 [#391](https://github.com/tensorflow/tensor2tensor/issues/391#issuecomment-385606244)。论文作者 Łukasz Kaiser 讨论了后续层重排坐标的可能性。[PR #177 的差异](https://github.com/tensorflow/tensor2tensor/pull/177/files)只改排列，未改指数分母。提交者[报告速度和翻译分数相近](https://github.com/tensorflow/tensor2tensor/pull/177#issuecomment-317610580)，作者[指出旧模型兼容问题](https://github.com/tensorflow/tensor2tensor/pull/177#issuecomment-317911773)，随后[撤回重排](https://github.com/tensorflow/tensor2tensor/commit/ca08ad9bf1ec957646a17eda089d3b530fb77d93)。这些讨论不能分离频率差异的效果。本次点积检验排除了纯换序，仍允许模型通过学习适应不同输入。
- **历史与适用范围。** 静读[首次公开提交](https://github.com/tensorflow/tensor2tensor/blob/3d9c62f2aca9492db5c22676416974005b9dcbae/tensor2tensor/models/common_attention.py#L57-L70)、[2017 年 12 月版本](https://github.com/tensorflow/tensor2tensor/blob/9a8f203cffcf8fe433b905ea62f2a7168e438f22/tensor2tensor/layers/common_attention.py#L303-L314)、[归档版本](https://github.com/tensorflow/tensor2tensor/blob/bafdc1b67730430d38d6ab802cbd51f9d053ba2e/tensor2tensor/layers/common_attention.py#L443-L456)，此处都使用 m−1（归档版还为小维数设下限并注明与论文略有不同）。只执行了 v1.0.3。未跑命令行训练、真实分词与完整数据集，未核实原训练提交、覆盖参数或检查点。
- [表 3](https://arxiv.org/pdf/1706.03762v7#page=9) 在英译德开发集 newstest2013 上给出的翻译指标 BLEU，基础版为 25.8，改用学出来的位置向量的 (E) 行为 25.7。两行不能当作上述两组固定频率的对照。v7 附录图 3–5 展示注意力权重，未给出这两套频率的对照成绩。要估算分数影响，需先拿到训练配置，固定数据、通道顺序、训练预算与解码方式，只改频率，配对多个随机种子重训评测。若实验另用了匹配公式的参数，差异就仅限于公开默认路径。

### 材料、复查与披露

1. [01-check.py](evidence/01-check.py) 为本次编写的复算与实测脚本。执行 `python 01-check.py` 只用标准库，不会调用原代码。要重做实测，在隔离环境中准备上述依赖（另用 six 1.16.0，TensorFlow 的其余依赖按其包说明）和[固定提交的源目录](https://github.com/tensorflow/tensor2tensor/tree/e34d6642a1b8c928d20a949b66b327d72908578b)，执行 `python 01-check.py --t2t SOURCE_ROOT`，把 SOURCE_ROOT 换成包含 tensor2tensor 子目录的路径。脚本不下载资料。
2. [02-observations.txt](evidence/02-observations.txt) 为实测模式的标准输出，含复算、默认与改参结果。拟公开这两份纯文本，原创代码和文档拟按 MITNC-1.0、原创数据拟按 CC BY 4.0 授权。仅转写必要数学式并短引代码作对照，代码 © 2017 Google Inc.，保留[原许可 Apache 2.0](https://github.com/tensorflow/tensor2tensor/blob/e34d6642a1b8c928d20a949b66b327d72908578b/LICENSE)，不附论文原图、上游源码包、模型或语料。
3. 查过[登记库](https://stlin256.github.io/paper-broadside/registry.json)和开放投稿。同论文 [PR #627](https://github.com/stlin256/paper-broadside/pull/627) 核对英译法分数，与本条问题不同。OpenAI Codex（GPT-6）辅助选题、检索、复推、编写和执行脚本、起草及卡片自查。公式按原文自行验算。原函数、训练路径和改参实测共享同一代码来源，未获独立团队复核。操作者的利益关系和公开授权以 PR 中的本人确认为准。

## 证据摘抄

### 原文 · 公式
来源 https://arxiv.org/pdf/1706.03762v7#page=6
定位 Vaswani 等，arXiv:1706.03762v7，第 6 页 §3.5，两条未编号公式，按原上下标转写为纯文本
批注 成对的坐标用同一角度。512 维的最后一对占第 510、511 号坐标，i 最大为 255。下文还说波长从 2π 到 10000×2π。
~~~
PE(pos,2i) = sin(pos/10000^(⟦2i/d_model⟧))
PE(pos,2i+1) = cos(pos/10000^(2i/d_model))
~~~

### 对照 · 代码
来源 https://github.com/tensorflow/tensor2tensor/blob/e34d6642a1b8c928d20a949b66b327d72908578b/tensor2tensor/models/common_attention.py#L60-L63
定位 Tensor2Tensor v1.0.3（e34d664），models/common_attention.py 第 60–63 行，add_timing_signal_1d
批注 此处的组数是总维数的一半。默认最小值为 1、最大值为 10000。组数减一就是相邻组之间的间隔数。© 2017 Google Inc.，Apache 2.0。
~~~
  num_timescales = channels // 2
  log_timescale_increment = (
      math.log(float(max_timescale) / float(min_timescale)) /
      (tf.to_float(num_timescales) ⟦- 1⟧))
~~~

## 证据附件

- [01-check.py](evidence/01-check.py) · 8595 bytes
- [02-observations.txt](evidence/02-observations.txt) · 1472 bytes
