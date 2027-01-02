# 新主张 · https://arxiv.org/abs/1811.12354v7

## 一句话标题

Touchdown 表 8 不看图的 GA 近半失败，平均只差 0.1 步？

## 一分钟读懂

机器人沿街景找目标。一条边连接两个相邻街景点，跨一条边算一步。只要停在目标点就算成功，失败至少还差一步。假如十次中有五次失败，即使其余五次都正好到达，平均也至少差半步。Touchdown 论文附录里，关掉图像输入后，GA 模型的成功率是 50.1%，平均却只差 0.1 步。用 100% 减去成功率，可以查出同批任务的平均距离至少是多少。另一种模型也有这个问题。可能是两列放反了。没有逐次记录，还不能确定哪一列该改，或模型看不到图像时究竟表现如何。

## 原说法

Touchdown 预印本 v7 第 3.1 节把 TC 定义为任务成功率，SPD 为停下后距目标的平均图距离，转向不计。附录表 8 的开发集 NO-IMAGE 行按表头读，GA 的成功率为 50.1%，平均差 0.1 步。RConcat 为 35.68% 和 0.22 步。

## 动手核对

假定两列对同一批任务等权平均。把 GA 的百分数折成每 1000 次有 501 次成功，还剩几次失败？成功的都算差 0 步，失败的都只算差 1 步。总共至少差几步？除以 1000，与表里的 0.1 步相比。再用 1 减去 0.3568，和 0.22 步相比。

## 核对结果

按印刷值复算，GA 每千次有 499 次失败，总共至少差 499 步，平均至少 0.499 步，高于 0.1。RConcat 的下限是 0.6432 步，也高于 0.22。两行都无法用末位四舍五入解释。假如交换这两列，这个矛盾就消失了。

## 证据边界

每千次只是换算，未重跑两种模型。即使部分邻点也算成功，下限仍成立。若距离另作缩放，或两列的样本、权重不同，需要重算。交换列只是可能解释，不能拿它作更正值。表 5 和表 7 的各行都通过了同一检查。

## 来源定位

https://arxiv.org/pdf/1811.12354v7 2020-05-16 版第 3 页 §3.1、第 5 页 §5、第 8 页表 5、第 13 页表 7、表 8 和 §F.2。 https://arxiv.org/pdf/1811.12354v6 2019-06-03 版第 13 页表 8。 https://github.com/lil-lab/ciff/blob/856c350633038452554ac2d762b4b6f2ba0d8762/src/server_streetview/streetview_server.py 第 57–105 行的停止与统计。

## 调查记录

### 先后查了什么

2026-12-30 核对 Chen 等的 [Touchdown: Natural Language Navigation and Spatial Reasoning in Visual Street Environments](https://arxiv.org/abs/1811.12354v7)。本文只判断 v7 第 13 页表 8 里 TC 与 SPD 能否按表头同时成立。任务是在一张街景图中沿指令行走，目标是某个街景点。这里讨论导航，排除到达后在图片中点击目标的定位分数。

起初查的是成功加权编辑距离 SED。按[第 3 页](https://arxiv.org/pdf/1811.12354v7#page=3)定义，每次最多贡献该次的成功标记。把 TC 百分数除以 100 后，[表 5](https://arxiv.org/pdf/1811.12354v7#page=8)、[表 7 和表 8](https://arxiv.org/pdf/1811.12354v7#page=13)共 18 行的 SED 都不高于这个上限，未发现该项矛盾。原代码返回的是未归一化的编辑步数，在核查的服务器返回值中没有看见 SED，不能用编辑步数直接代替它。

读表时另注意到表 8 去掉图像输入的两行。一列说不少回合失败，另一列却说最后几乎都在目标旁。于是另设检验。如果距离按图的边数计，失败不能停在目标上。只要两列按同一批任务、相同权重平均，就能推出一个下限。若距离另有单位、两列统计对象不同，或已发表勘误，就应按实际口径重判。

### 只需要一个保守条件

令 Sᵢ 为第 i 次是否成功，成功为 1，失败为 0。令 dᵢ 为停下时到目标至少还要跨过的边数。原地转向不跨边。这里没有假定走过的总路程等于到目标还差的距离。

- 成功时，dᵢ ≥ 0。停在合格的邻点上也可能算成功，这时 dᵢ 可以大于零。
- 失败时，肯定没停在目标点，dᵢ ≥ 1。
- 所以逐次有 dᵢ ≥ 1−Sᵢ。取同一组非负权重、归一化到总和为 1，得到 **SPD ≥ 1−TC/100**。这里 TC 用表中的百分数单位。若所有邻点都算成功，失败至少差两步，界还可以加倍。下面仅用一步。

算术对照很简单。两次中一次正好停在目标，一次失败且差两步，TC 为 50，SPD 为 1。若一次失败只差一步，均值也只能降到 0.5。若两列取相同的多轮平均，逐轮成立的下限仍成立。若只看成功样本的距离，则不受这个界约束。

### 回到印刷数字

在 v7 第 13 页核对了表头、列线、行名和 §F.2。去掉图像为 NO-IMAGE，去掉文字是另外两行。第 3.1 节称 TC 是完成任务的准确率，表中出现 50.1 这样的数，按百分数理解。下表把每个读数按最后一位的半个单位向两侧放宽，两端都计入。成功率取上端来压低失败比例，距离取上端来尽量满足下限。

| 表 8 去掉图像的模型 | TC 最高值 | 失败比例最低值 | SPD 最高值（步） | 仍少的距离（步） |
|---|---:|---:|---:|---:|
| GA | 50.15% | 0.4985 | 0.15 | 0.3485 |
| RConcat | 35.685% | 0.64315 | 0.225 | 0.41815 |

即使改按非负数直接截断，GA 的失败比例仍高于 0.498，SPD 低于 0.2。RConcat 的失败比例高于 0.6431，SPD 低于 0.23。逐行检查了表 5 的十行、表 7 的四行和表 8 的四行，只有这两行低于保守下限。

### 原程序有不同的成功口径

[项目文档第 16 行](https://github.com/lil-lab/touchdown/blob/2ad8ef2664d1aa8ff1a8eebf88b9e88b2cb1d1c6/README.md#L16)把原始导航实验指向 CIFF。下面固定 CIFF 提交 856c350。没有把当前代码当作产生表 8 的已知历史版本。

**静态追踪。** [测试入口第 130–167 行](https://github.com/lil-lab/ciff/blob/856c350633038452554ac2d762b4b6f2ba0d8762/src/experiments_streetview/test_asynchronous_learning_streetview.py#L130-L167)分批建立 StreetViewServer，传入 forward_setting_strict=False。[测试进程](https://github.com/lil-lab/ciff/blob/856c350633038452554ac2d762b4b6f2ba0d8762/src/learning/asynchronous/tmp_streetview_asynchronous_contextual_bandit_learning.py#L371-L426)调用 Agent.test。[单次行动循环](https://github.com/lil-lab/ciff/blob/856c350633038452554ac2d762b4b6f2ba0d8762/src/agents/tmp_streetview_agent.py#L243-L299)遇到停止动作或达到步数上限，调用 halt_and_receive_feedback。

- [服务器的停止与汇总](https://github.com/lil-lab/ciff/blob/856c350633038452554ac2d762b4b6f2ba0d8762/src/server_streetview/streetview_server.py#L57-L105)按本进程已处理的全部回合数取平均。成功数换成百分数，距离没有按路线长度缩放。
- [路径搜索和成功判断](https://github.com/lil-lab/ciff/blob/856c350633038452554ac2d762b4b6f2ba0d8762/src/dataset_agreement_streetview/streetview_fsa.py#L342-L468)区分最少动作数 navigation_error 和所选路径的前进次数 node_error。[相邻动作](https://github.com/lil-lab/ciff/blob/856c350633038452554ac2d762b4b6f2ba0d8762/src/dataset_agreement_streetview/streetview_fsa.py#L549-L607)包括原地转向。最少动作的走法未必经过最少的边。未到目标时，两项都至少为 1。
- 服务器在目标点必判成功。若停在目标前后标记的两个点之一，还要看相应的目标标注是否有效。[输入转换](https://github.com/lil-lab/ciff/blob/856c350633038452554ac2d762b4b6f2ba0d8762/src/dataset_agreement_streetview/dataset_parser.py#L25-L52)会把坐标为 (−1,−1) 的标注当作无效。[论文第 4–5 页](https://arxiv.org/pdf/1811.12354v7#page=4)也讲到邻点能否看见目标。
- [Agent.test 的另一条汇总](https://github.com/lil-lab/ciff/blob/856c350633038452554ac2d762b4b6f2ba0d8762/src/agents/tmp_streetview_agent.py#L368-L391)还把 navigation_error 小于 5 的次数记为成功，另写入日志。该口径也会接受精确到达。没找到足以确定表 8 选用哪个字段、如何合并进程的日志。这里只追踪了上游测试流程，未执行模型及多进程测试。

### 给原评分程序喂什么，得到什么

**实际调用。** 在一条双向直路 A—B—C—D—E 上，从 A 面朝 B，参考为 ABCD。用原 ActionSpace、DataPoint 和 StreetViewServer，依次调用 reset_receive_feedback、若干次 send_action_receive_feedback、最后 halt_and_receive_feedback。读取服务器的成功标记和两种距离。下表是原函数输出。前四行停下时都未额外转向。

| 走法 | C 有有效目标标注 | 成功 | node_error | navigation_error |
|---|---|---:|---:|---:|
| ABCD | 有 | 1 | 0 | 0 |
| ABC | 有 | 1 | 1 | 1 |
| AB | 有 | 0 | 2 | 2 |
| ABC | 无 | 0 | 1 | 1 |
| ABC 后转身 | 无 | 0 | 1 | 2 |

前三条按六种顺序喂给服务器，均得到成功率 66.666…%，平均节点距离 1。第二行和第四行只改一个有效标记，说明不能一概把所有失败都当作差两步。最后两行只改朝向，说明动作距离和节点距离需要区分。

再枚举停止前 0 到 6 次动作，每次可前进、左转、右转，最后都停下。共 1＋3＋9＋27＋81＋243＋729＝1093 条动作串，按动作串计，未按行走路线去重。允许 C、E 都算成功时成功 369 次，都不算时成功 98 次。两种条件下节点距离总和都是 1998，所有回合满足上述一步下限。将前进的严格对齐选项从测试入口的 False 切为 True，复测计数相同。

**如何复做这组调用。** 参考[图读取逻辑](https://github.com/lil-lab/ciff/blob/856c350633038452554ac2d762b4b6f2ba0d8762/src/dataset_agreement_streetview/streetview_fsa.py#L39-L99)和[特征读取](https://github.com/lil-lab/ciff/blob/856c350633038452554ac2d762b4b6f2ba0d8762/src/dataset_agreement_streetview/streetview_fsa.py#L212-L246)。节点行依次填 0 到 4 的编号、对应字母和三个零。每对相邻点写两条边，向右朝向 0、向左 180，第四个字段填 0。用 new 模式，每个点提供 8 行 1 列全零 float32 特征，按字母命名为 .npy 文件。[DataPoint](https://github.com/lil-lab/ciff/blob/856c350633038452554ac2d762b4b6f2ba0d8762/src/dataset_agreement_streetview/datapoint.py#L4-L23)的路径填四个字母组成的列表，首尾朝向均为 0，前后点填 C、E 并按上文切换有效标记。动作依次编号为 forward、turnleft、turnright、stop。直接指定动作，不从图像推断。

### 用表 5 的原地停止策略检查距离单位

另取作者公开的 [links.txt](https://github.com/lil-lab/touchdown/blob/2ad8ef2664d1aa8ff1a8eebf88b9e88b2cb1d1c6/graph/links.txt) 和 [dev.json](https://github.com/lil-lab/touchdown/blob/2ad8ef2664d1aa8ff1a8eebf88b9e88b2cb1d1c6/data/dev.json)。不下载街景或读取测试集。取全部 1391 条开发路线的首末点，假定从起点就停止，分两路核对。

1. 自写广度优先搜索求最少边数，另用 NetworkX 3.4.2 逐条校对。按文件方向和补齐反向边分别计算，两个总数均为 37147，均值约 26.7052，保留一位小数为 26.7，与表 5 的 STOP 开发集 SPD 一致。
2. 用同一批首末点、原朝向和原邻点标记，按边文件出现顺序给点编号，保留所列方向和角度，补齐 CIFF 需要的占位列，用全零特征和占位指令。每次重置服务器后直接停下。用 Python 3.8.20 搭配 NumPy 1.21.4 及 Python 3.12.16 搭配 NumPy 1.26.4，均用 cachetools 5.5.2。每套环境分别设 PYTHONHASHSEED 为 0、1、2、3、123。十次的服务器成功数均为 0，平均节点距离在 26.7304 到 26.7384 之间，保留一位也为 26.7。含转向的平均动作距离约 28.6161。

逐条对照，每次有 27 至 35 条记录的 node_error 大于图上最少边数。若多个走法同为最少动作，采用哪一个可能影响前进次数。没有把同样舍入到 26.7 当作算法相同。只按距目标不超过一条边会有两次成功，服务器按标注判断均未接受。这是选用较弱下限的又一理由。以上两个对照不能恢复表 8 的模型轨迹。

### 能否确定是两列对调

如果把表 8 前两个数值列整体对调，四行都满足下限。这样读，GA 和 RConcat 在去掉图像后成功率分别变成 0.1% 和 0.22%，在去掉文字后则是 6.8% 和 7.26%。这种方向更符合 §F.2 的描述，原文认为去掉图像后几乎没有学到有效导航。它是一个待核实的解释。

再作附条件的计数检验。按[第 5 页](https://arxiv.org/pdf/1811.12354v7#page=5)的 1391 条开发样例，假设各跑一次、无缺失且等权，枚举 0 到 1391 个成功。按表头读，RConcat 的 24.48% 和 35.68% 均找不到可以舍入到该值的整数命中数。换列后，7.26% 和 0.22% 分别可以由 101 次和 3 次得到。多次运行或按进程平均会破坏这项整数假设，本文主要的距离下限不依赖它。

还可能是单元格转录、不同任务子集、不同汇总权重或距离另有缩放。要区分这些解释，需要表 8 每个模型的实际终点、成功判据、距离单位和汇总脚本。不能据此认定某两列必须交换，不能给出更正后的排名，也不据此否定表 5 的完整输入实验。

### 版本与复核范围

核对了[预印本版本史](https://arxiv.org/abs/1811.12354)及七版 PDF。v1 至 v5 未找到当前这张单模态表。[v6](https://arxiv.org/pdf/1811.12354v6#page=13)与 v7 第 13 页表 8 的列次、数字和 §F.2 文字一致。CVPR 2019 论文 DOI 为 10.1109/CVPR.2019.01282，检索到会议正文第 3.1 节相同的指标定义，未能核实会议网站另发的补充文件。未查到作者更正这两行的公开说明。CIFF 的服务器和路径搜索文件历史可追到 2018 年 12 月的[首次提交](https://github.com/lil-lab/ciff/commit/349c006bca013041b46d5b5bf623e38ed11d6e8c)。软件、论文和公开标注均来自相关团队。

在 evidence 目录运行。前两个模式只用自写程序做算术与模拟，不调用 CIFF。最后的 stop 模式为可选对照，先将上面两个固定版本文件按原文件名放在当前目录。程序核对大小和 SHA-256 后才解析，只输出汇总。

```sh
python3 -I check.py > rerun.tsv
diff -u bounds.tsv rerun.tsv
python3 -I check.py corridor
```

```sh
python3 -I check.py stop
```

[check.py](evidence/check.py) 是自写的标准库复算程序。[bounds.tsv](evidence/bounds.tsv) 保存表 8 的两种读法和派生的舍入区间端点、冲突判定与整数候选。printed 指印刷顺序，swapped 指换列假设。no 仅表示未低于下限。两份附件可公开。原创文档和代码按 MITNC-1.0，原创数据按 CC BY 4.0 授权。[Touchdown 数据](https://github.com/lil-lab/touchdown/blob/2ad8ef2664d1aa8ff1a8eebf88b9e88b2cb1d1c6/README.md#L65-L76)由原团队以 CC BY 4.0 提供，本次只报告聚合复算。第三方材料保留原权利，未附原程序、图像、人员资料、街景编号、原始路线或指令。

OpenAI Codex（GPT-6）参与选题、查证、推导、代码追踪、实测、写作及互动自查。多版本与重复运行不算独立人工复核。操作者未另行声明利益关系。
