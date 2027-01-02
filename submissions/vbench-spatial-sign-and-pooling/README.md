# 新主张 · https://arxiv.org/abs/2311.17982v1

## 一句话标题

VBench 要花瓶在右，检测框在左也能得满分

## 一分钟读懂

VBench 给按文字生成的视频打分。要求花瓶在剪刀右边，花瓶的检测框却在左边，程序也能给满分。实测作者发布的 1680 段视频，来自 4 个模型，每段取 16 帧。保留同一批框，先要求两个框分别对应两种物体，再查左右或上下，空间均分从 30.65% 降到 7.75%。原本得正分的 9595 帧里，7238 帧变零。这反映评分规则的差别，检测本身也可能出错。对照两个框的中心就能看出区别。

## 原说法

VBench 论文说，要判断两种物体是否按文字要求摆放，区分上下左右。附录强调横、竖距离谁更大，还会按重叠扣分，没有明说怎样区分左右。公开的第 31 条空间提示要求花瓶在剪刀右边。

## 动手核对

取 LaVie 为第 31 条生成的 0 号视频的最后一帧。两个框不重叠，花瓶框、剪刀框中心的横坐标分别是 195 和 471，横坐标越大越靠右。用大数减小数，和竖直距离 74 比一比。横向距离更大吗？花瓶在哪边？

## 核对结果

471−195＝276，大于 74。花瓶框在左边。这两个框不重叠，原程序看横向距离更大，给满分。固定这段视频的检测框，先要求花瓶框只和剪刀框配对，16 帧仍都满分。再要求花瓶在右，16 帧全变零。另有画面只检出一种目标，也能靠同类的两个框得分。

## 证据边界

若只想测横排还是竖排，比较距离有道理。检测可能认错物体，多个框也可能框住同一物体。正分变零的比例只表示规则间的分歧。人工比较的是整段视频，不能判定每帧对错。收紧规则后，程序更常判平。不能断定它整体更接近人评，也不能据此还原论文当时的排名。

## 来源定位

https://arxiv.org/pdf/2311.17982v1#page=18 第4、6页及第18页图A20
https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/spatial_relationship.py#L25-L137 判分
https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/VBench_full_info.json#L8322-L8336 空间第31条
https://drive.google.com/file/d/1hviZzsInIgJA96ppVj4B2DHhTZWeM4nc/view LaVie 尾号0，末帧

## 调查记录

### 先确认论文要测什么

保留两处可复查的程序行为，收窄原稿对真实错误和榜单的判断。按[维护意见](https://github.com/stlin256/paper-broadside/pull/194#issuecomment-8221446397)删去两个内嵌上游函数。复跑脚本只调用读者本地取得的原文件。离线核验用框的整数坐标和分数另算。

[预印本第 4 页第 3.1.2 节](https://arxiv.org/pdf/2311.17982v1#page=4)把目标定为生成内容能否遵循提示里的空间关系。[第 20 页附录 H.1](https://arxiv.org/pdf/2311.17982v1#page=20)与实际提示都区分四个方向。但[第 18 页图 A20 附近](https://arxiv.org/pdf/2311.17982v1#page=18)强调横、竖距离的大小和交并比。按这一段单独理解，原程序可以看作只测横排或竖排。这能解释省略符号，却难以解释为何缺少一种目标框时也能得分。

再看文中引用的第 44 项 T2I-CompBench。[预印本第 5 页](https://arxiv.org/pdf/2307.06350v1#page=5)与[正式版第 6 页](https://proceedings.neurips.cc/paper_files/paper/2023/file/f8ad010cdd9143dbb0e9308c093aff24-Paper-Datasets_and_Benchmarks.pdf#page=6)第 4.2 节以“左”为例，要求第一个物体中心确实更靠左。下文因此把配对和方向分开试。对照版只是一种可检验的读法。

另有一句可能影响解释。[附录 J.2 第 26 页](https://arxiv.org/pdf/2311.17982v1#page=26)提到，语义不合的视频也可能得 100%，包含空间关系。但它位于讨论理论下限 0% 的段落，表 1 该列的经验下限也为 0%。可能是行文有误，也可能是在提醒读者高分有例外。这句话没有说明方向符号和框对如何选取。

### 沿一次评测走进去

固定 [VBench fd18b3d0](https://github.com/Vchitect/VBench/tree/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490)。从 VBench.evaluate 进入，标准模式，单进程，只评空间关系。原文件按摘要检查，未改动。用 Python 返回事件旁听解码张量、预测框和逐帧分，再与原入口输出的逐段和总体成绩核对。

1. [标准模式第 144–162 行](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/__init__.py#L144-L162)匹配提示和视频后缀，[第 171–189 行](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/__init__.py#L171-L189)分派维度。[提示加载第 222–234 行](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/utils.py#L222-L234)带入两种目标的次序和关系。
2. [空间入口第 117–150 行](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/spatial_relationship.py#L117-L150)逐段读取 16 帧。[采样第 68–90 行](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/utils.py#L68-L90)与[解码第 133–173 行](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/utils.py#L133-L173)决定所取位置。由 [GRiT 检测入口](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/third_party/grit_model.py#L16-L37)按帧预测，[输出类别和整数框](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/third_party/grit_src/image_dense_captions.py#L57-L65)。[检测阈值](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/third_party/grit_src/image_dense_captions.py#L75-L90)为 0.5。
3. [第 84–115 行](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/spatial_relationship.py#L84-L115)用类别相等筛框。标签是甲或乙就把坐标放进同一个列表，再枚举任意两框取最高分，初值为 0。即使乙一个也没有，仍可能比较两个甲。检测顺序无法补回这一步丢掉的类别。
4. [第 25–82 行](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/spatial_relationship.py#L25-L82)用两个框的中心差判断主轴。原版第 51–52 行用第二框中心减第一框中心，两个框的次序由检测列表决定。本文的方向对照按提示认出甲乙后，用甲中心减乙中心，向右和向下为正。左右都要求横差的绝对值大于纵差的绝对值。上下相反。相等得 0。交并比是相交面积除以合并面积。主轴满足时，交并比不超过 0.1 得 1，超过时得 0.1 除以交并比。代码在刚好 0.1 时走除法，结果仍是 1。

原版先照常跑完检测和评分。此后保持框、次序、主轴、重叠惩罚和取最大值不变，在同一个评分函数入口逐对限制资格。第一步只让一甲一乙配对。第二步才要求左、右的横差分别为负、正，上、下的纵差分别为负、正。每步只缩小可选集合，故分数只能持平或下降。逐帧复算均吻合原版。只把请求换成相反方向，或把检测列表倒序，原版分数也逐帧不变。

还在[第 112 行调用的位置](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/spatial_relationship.py#L103-L114)单独换过一次判定。保留整帧检测列表的次序和长度，用原序号对应回类别。先走未改动的整帧函数，再仅在该调用处让不合条件的框对得 0，合条件的一律交回原函数。两种筛法依次跑完，恢复原函数再跑。共 40740 个位置，含全帧补测，与每对框分开重算的结果逐项相同。程序在逐个加入检测结果时会重算此前的框对。若一帧有 N 个检测，某对框中较晚出现的序号为 j，从 0 数，该对会被评 N−j 次。重复比较不影响最大值。随稿核验脚本另按这个公式检查调用次数。

### 能用一张表查到的例子

互动例来自实测后为讲清规则所选的 [第 31 条](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/VBench_full_info.json#L8322-L8336)。视频 0 的 16 个位置见逐帧表第一片编号 2401–2416，末帧的两个检测框见[框表第二片](evidence/boxes-02.csv)第 1479–1480 行。左上和右下坐标分别为花瓶 (101,210) 到 (289,458)、剪刀 (431,40) 到 (511,480)。中心 (195,334) 和 (471,260)，横差 −276，纵差 74。两框没有重叠，花瓶却在左。另看编号 55，四个检测里只有两个甲框进入候选，原版 1，限类别后 0。缺乙框不能说明画面一定没有乙。

这两个案例另在 CPU 上从视频重新检测。32 帧的检测总数、84 个目标框的次序、类别与坐标，以及各版分数都和显卡主结果相同。复测不增加样本分母。

为排除只是某个名称或检测顺序触发，另对 84 条元数据各构造三种横竖分明、互不重叠的输入。正确摆放，原版和两步对照都给满分。反向摆放，原版和只限类别给满分，再限方向变零。只放两个甲框，原版给满分，限类别后为零。另有 19 个小测试，包含空输入、只一个框、横竖相等、轴不合、重叠、反序和多框。合成异常仅用来定位规则，不估计频率。

### 作者所发视频的实测

取[作者发布说明](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/sampled_videos/README.md#L58-L65)列出的四个包，对照[附录 J.1 第 25 页](https://arxiv.org/pdf/2311.17982v1#page=25)。每包空间目录 540 段，包含另外 24 条表示“在里面”的提示。固定版和最早版的空间元数据相同，只有四方向 84 条，分别有左 27、右 23、上 17、下 17。每条按后缀 0 到 4 全取，四组各 420 段，合计 1680 段、26880 个采样位置。其余 480 段不进自动评分。没有重新生成视频。

另按[上游议题 214](https://github.com/Vchitect/VBench/issues/214)提到的成对提示复查。[第 51–84 条](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/VBench_full_info.json#L8622-L9131)按 51 和 52、53 和 54 依次配对，每对要求的物体和次序相同，上下要求相反。用这 17 对的实际元数据，对同一段的同一批框分别调用第 98–115 行。共 34×4×5＝680 段，10880 个位置，原程序的两次分数逐帧相同，其中 3719 个位置有正分。对照逐帧表[第二片](evidence/frames-02.csv)及后续各片，取前四组提示号 51 至 84 的记录。按段各取 signed 和 opposite 的均值，差值不超过 10⁻⁸ 记平。再限方向后，请求方向分高的有 91 段，反向高的有 99 段，490 段打平。另一条提示不能代替人工真值。

**能解释原图吗？** [第 18 页图 A20](https://arxiv.org/pdf/2311.17982v1#page=18)的两排分别标 100% 和 0%。事后把每张小图和视频各帧等分为 16×16 格，比较各格 RGB 均值的平均绝对差，以 0 至 255 计。用上述 1680 段的[全部 34020 个原生位置](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/utils.py#L108-L177)找最近画面，不用分数筛选。两排的五张图分别最接近[第 30 条](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/VBench_full_info.json#L8307-L8321) VideoCrafter-0.9 和 LaVie 后缀 3 视频的第 0、3、6、9、12 帧，从 0 计。十张图的最近误差均小于 1.84，其他视频的最近误差都大于 38.66。相似不能确认历史文件身份。见[逐段表](evidence/videos.csv)第 990、150 行。两段的 16 个计分位置，三版分别都给满分和零分。下排不满足横向距离更大。图示与原程序相容，也与两种对照相容，单凭图示分不清有没有核对左右。

后续论文 [VBench++ v1 第 5 页](https://arxiv.org/pdf/2411.13503v1#page=5)仍说按提示判断四类关系。[第 9 页表 2](https://arxiv.org/pdf/2411.13503v1#page=9)明确写出 VideoCrafter-0.9，沿用这四个模型的空间分。[第 11 页图 8](https://arxiv.org/pdf/2411.13503v1#page=11)保留了下文的相关系数标注。这些位置未给出另一套方向判据。

以下除[第 6 页表 1](https://arxiv.org/pdf/2311.17982v1#page=6)一列外，均为本次复跑。原入口把所有帧平均。这里每段都取 16 帧，与每段先取均分再等权相同。分数乘 100 写成百分数，变化超过 0.00000001 才计降分。每个模型分母 6720 帧。视频降分指至少一帧降分。

| 模型 | 论文表 1 | 原版 | 限类别 | 再限方向 | 总差，百分点 | 变零 / 原正分帧 | 变零比例 | 降分视频 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| LaVie | 34.09% | 34.06% | 15.39% | 10.32% | −23.74 | 1819 / 2578 | 70.56% | 189 / 420 |
| ModelScope | 33.68% | 33.67% | 14.12% | 8.77% | −24.90 | 2028 / 2712 | 74.78% | 215 / 420 |
| VideoCrafter-0.9 | 36.74% | 36.74% | 16.49% | 8.21% | −28.53 | 2194 / 2812 | 78.02% | 250 / 420 |
| CogVideo | 18.24% | 18.11% | 5.90% | 3.69% | −14.43 | 1197 / 1493 | 80.17% | 183 / 420 |
| 合计 | 无 | 30.65% | 12.97% | 7.75% | −22.90 | 7238 / 9595 | 75.44% | 837 / 1680 |

三版按顺序只改类别、再改方向。第一步 5826 帧降分，第二步 1716 帧降分，其中 106 帧两步都降。与原版合计有 7436 帧降分，其中 198 帧仍有分。至少有一帧由正变零的有 822 段。原本有分的 952 段中，653 段整段变零。

把由正变零的 7238 帧按先后顺序分开。“缺类”指至少一种没有检测框。“异类轴不合”指两类都有框，但任一异类组合都过不了主轴条件。“反向”指有通过主轴的异类对，却没有合方向的。三项互斥。

| 要求 | 帧数 | 原版 | 限类别 | 再限方向 | 缺类 | 异类轴不合 | 反向 | 合计变零 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 左 | 8640 | 30.57% | 12.34% | 7.45% | 1710 | 165 | 454 | 2329 |
| 右 | 7360 | 33.90% | 14.84% | 8.86% | 1544 | 73 | 480 | 2097 |
| 上 | 5440 | 29.66% | 14.34% | 8.70% | 982 | 44 | 355 | 1381 |
| 下 | 5440 | 27.35% | 10.08% | 5.76% | 1124 | 19 | 288 | 1431 |

事后再排除多框选择的影响。两类各只有一个检测框的 2183 帧里，原正分有 1209 帧，其中 630 帧只因方向反了而归零，含 351 帧原先满分。多框时有 587 帧正反方向均能找到合格框对。不能把所有反向候选都算作变零。

另调用 T2I-CompBench [2023 年函数](https://github.com/Karine-Huang/T2I-CompBench/blob/5bd50dd453fbb18d01669442bb5dbc82397aeaf6/UniDet_eval/determine_position_for_eval.py#L23-L78)和[后续函数](https://github.com/Karine-Huang/T2I-CompBench/blob/4aa404212eb5d06e5adbcd9cee696c750d0d25a5/UniDet_eval/2D_spatial_eval.py#L23-L78)。主评测共 18264 对异类框，两版逐对几何得分相同。取最大值后与第二步逐帧绝对差小于 10 的负 12 次方。但[旧版](https://github.com/Karine-Huang/T2I-CompBench/blob/5bd50dd453fbb18d01669442bb5dbc82397aeaf6/UniDet_eval/determine_position_for_eval.py#L232-L250)和[后续版](https://github.com/Karine-Huang/T2I-CompBench/blob/4aa404212eb5d06e5adbcd9cee696c750d0d25a5/UniDet_eval/2D_spatial_eval.py#L233-L251)的整套计分另用了首对与置信度。这里只比较几何。若只取首对，有 1012 帧分数比最高值低。

[当前汇总脚本](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/scripts/cal_final_score.py#L42-L67)及[权重](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/scripts/constant.py#L95-L118)使空间分每变 1 个百分点，其他项固定时，语义分变 1/9、总分变 1/45 个百分点。实测把其他项固定在各自下界，空间项输入 0、0.5、1，三处符合。这里没有重测其他维度。

### 哪些算误判

没有逐帧人工真值。为尽量接近“画面是否符合”的问题，按 [事先写下的取样方案](evidence/SAMPLE.md)，每个模型每条提示从 5×16 个位置里确定 1 个。只给 AI 看画面、物体和请求方向，图页不显示模型名、框和分数。前三组在第一次检测启动前记录，第四组在第一组运行期间、查看第四组分数前记录。分组顺序已知，无法保证盲评。核对了各位置的 RGB 字节摘要。互动例另选，不追加到样本。

336 张中，有 120 张看不清或难以稳判。其余 216 张里，AI 判断 15 张满足、10 张反向、11 张轴不合、180 张至少缺一种物体。把程序给正分当作判符合。表内两种分歧为程序给分但 AI 观察不符、AI 观察符合但程序零分。末列把 120 张未定项都算相同或都算不同，分母均为 336。

| 规则 | 两者都判符合 | 观察不符 / 程序正分 | 程序零分 / 观察符合 | 两种分歧合计 | 全 336 张的极端范围 |
|---|---:|---:|---:|---:|---:|
| 原版 | 15 | 68 / 83 | 0 / 15 | 68 / 216 | 20.24% 至 55.95% |
| 限类别 | 13 | 15 / 28 | 2 / 15 | 17 / 216 | 5.06% 至 40.77% |
| 再限方向 | 13 | 6 / 19 | 2 / 15 | 8 / 216 | 2.38% 至 38.10% |

这是同一 AI 的抽图自查。少量看清的例子里也可能出现检测遗漏、重复框、透视遮挡、主体中心难定和 AI 自身误读。不能换算成人工误判率。

### 用作者的整段人工偏好再比一次

另从[作者说明](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/sampled_videos/README.md#L444-L468)指向的[公开偏好档案](https://drive.google.com/file/d/1XzhFOapCZCI519QUGB6HVJVosgnxS5nA/view)取数。按提示、两类物体、请求关系、后缀、模型目录和文件名逐一匹配。检查同组四个模型的视频后缀相同、成对结果互补、没有重复或缺失。全档有 108 条提示、540 组、每组 6 个不同模型组合，计 3240 对。每对取一次。按[第 6 页第 4.2 节](https://arxiv.org/pdf/2311.17982v1#page=6)，胜 1、平 0.5、负 0。偏好是[整段判断](https://arxiv.org/pdf/2311.17982v1#page=21)，可以两段都差，也可以两段都好。

在共有的四方向 84 条、420 组、2520 对上，按单段各帧均分比较胜平负，相差不超过 0.00000001 记平。三类完全相同的分母为 2520。平均绝对分差取同一方在人工、程序两种判定下的得分差的绝对值，平对胜负计 0.5，反向计 1。再限于人工有明确胜负的 1389 对，程序胜负同向给 1，程序平手给 0.5，反向给 0。

| 规则 | 三类相同 | 其中都判平 | 相同比例 | 平均绝对分差 | 人有胜负时同向 | 程序打平 | 反向 | 平手给半分 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 原版 | 1300 | 411 | 51.59% | 0.3020 | 889 | 198 | 302 | 71.13% |
| 限类别 | 1459 | 778 | 57.90% | 0.2413 | 681 | 553 | 155 | 68.93% |
| 再限方向 | 1363 | 907 | 54.09% | 0.2544 | 456 | 808 | 125 | 61.92% |
| 总判平 | 1131 | 1131 | 44.88% | 0.2756 | 0 | 1389 | 0 | 50.00% |

加一项事后对照。即使不看视频、全部判平，也能与人评中的 1131 个平手相符。前三行的完全相符数，可以拆成两边都判平和两边分出同一胜负。两边都判平的从 411 对变成 907 对，分出相同胜负的从 889 对变成 456 对。区分是否同向、程序是否给出分差，能避免把大量平手误解为更会辨别优劣。

相对于原版，限制类别与方向后，1336 对程序判定改变，其中 593 对从不符变相符，530 对从相符变不符。以提示为单位，每条 30 对，完全相符数增加的有 39 条、减少 38 条、不变 7 条。变成平手可能使三类相符率提高，也可能掩盖难分胜负的情况。分数整体下降本身不能验证更接近人的判断。

反过来，事后只取人工和三版程序全都分出胜负的 540 对。可在联合计数表中选采样与平手规则都为 0、四种判定都不等于 1 的行，按次数相加。三版选中人工赢家的分别有 405、443、431 对。这个子集里，两版都比原版更常选中人工赢家。但它只占人工分出胜负的 1389 对中的一部分，排除了任一程序打平的情况。

下表是每个模型与另外三个模型逐对计分后得到的胜率。全档每模型 1620 对，同题每模型 1260 对。自动列只用同题。胜率和空间平均分的分母不同。

| 模型 | 人工全档 | 人工同题 | 本次原版 | 限类别 | 再限方向 |
|---|---:|---:|---:|---:|---:|
| LaVie | 49.81% | 45.71% | 52.30% | 50.63% | 51.39% |
| ModelScope | 53.15% | 52.74% | 53.21% | 50.99% | 50.71% |
| VideoCrafter-0.9 | 54.66% | 56.23% | 56.51% | 53.53% | 51.19% |
| CogVideo | 42.38% | 45.32% | 37.98% | 44.84% | 46.71% |

**核对历史表时另有一个限制。** [第 24 页表 A5](https://arxiv.org/pdf/2311.17982v1#page=24)空间列的人评四项与全档四舍五入一致。表中自动胜率依序为 52.30%、53.25%、56.11%、38.33%。假设只按胜平负计半分，按百分数四舍五入到两位，分母 1260 时分别只容许得 659、671、707、483 分。分母 1620 时前两项各自都无法由这一规则产生。但 630 作分母同样能对上四个印刷值，不能只凭小数锁定当年用了哪些视频。

[第 7 页图 5](https://arxiv.org/pdf/2311.17982v1#page=7)标明 Spearman，给出 0.9759。若观测点就是表中四对模型胜率，排序完全相同，Spearman 为 1。即使允许并列，枚举四个对象的 74 种非恒定排序，两两取平均名次相关，小于 1 的最大值是 √0.9≈0.948683。用印刷值计算 Pearson 约 0.975737。用上面按 1260 反推的自动得分率和档案 1620 对的人评，Pearson 为 0.975889，舍入到 0.9759。若换为同题人评则为 0.716477。这提供一种数值解释。分组、数据版本和汇总脚本都可能不同，不能据此认定当年具体用了哪种计算，也不能把相关系数读成逐对一致率。另见[作者团队对相关的说明](https://github.com/Vchitect/VBench/issues/22#issuecomment-2146480313)和[分母说明](https://github.com/Vchitect/VBench/issues/22#issuecomment-2853597847)。

### 换采帧方式能否解释

静态核对默认分支中改过评分文件的 10 个版本，框对评分和合并候选两个函数的语法树相同。最早的[内层函数](https://github.com/Vchitect/VBench/blob/fed99821796c304bb99a176cecaf1fafeac7c64b/vbench/spatial_relationship.py#L106-L121)不指定帧数，[外层末尾](https://github.com/Vchitect/VBench/blob/fed99821796c304bb99a176cecaf1fafeac7c64b/vbench/spatial_relationship.py#L124-L129)没有显式返回，[下一版](https://github.com/Vchitect/VBench/blob/5efbef71695763a1ec393f80a1496224613defc6/vbench/spatial_relationship.py#L124-L130)才返回结果。到[2024 年 1 月的版本](https://github.com/Vchitect/VBench/blob/eff4d125e63e100c592c9cef5a07b55336abe227/vbench/spatial_relationship.py#L110-L121)改为抽 16 帧。不能把最早公开快照直接当成投稿时的运行环境。

在相同依赖中加载最早的评分文件，并分别调用早期和当前解码函数。前三组 1260 个 MP4 的全帧与当前 16 帧张量相同。CogVideo 的 420 个 GIF 每个有 33 帧，故在同一检测器上另跑全部 13860 帧。两版评分函数在相同框上逐帧相符。两次都评的 6720 个位置，检测总数、保留框和分数逐项相同。改用全帧时，CogVideo 三版空间均分为 18.25% → 6.04% → 3.72%，四模型与人评的完全相符数依次为 1301、1458、1367 对，分母仍为 2520。改为完全相等才算平手，两种采帧方式下的联合统计均不变。同一 GIF 被复测，主结果不重复计入。

全帧原分 18.24892% 比 16 帧的 18.11349% 更接近表 1 的 18.24%，但按两位小数四舍五入仍不同。也有反例。以 CogVideo 自身的 1260 对为分母，原版胜率从 37.98% 变成 39.33%，反而离表 A5 的 38.33% 更远。不能从某个均分接近就认定论文用的是全帧。

### 同一帧再检一次

首次运行中断，主数据从头完整采集。中断前 LaVie 的 245 段只用于复跑比对。CogVideo 的两次运行也有 6720 个采样位置重合，逐一对照。记录不同指框总数、筛出的目标框序号、类别或整数坐标有变化，几列可能重叠。改分指分差绝对值超过 0.00000001。两个分母都不增加本次评测的样本量。

| 同一采样位置 | 分母 | 记录不同 | 框总数不同 | 目标框记录不同 | 原版改分 | 限类改分 | 再限方向改分 |
|---|---:|---:|---:|---:|---:|---:|---:|
| LaVie 首次与完整 | 3920 | 17 | 0 | 17 | 0 | 0 | 0 |
| CogVideo 16 帧与全帧 | 6720 | 0 | 0 | 0 | 0 | 0 | 0 |

LaVie 中 17 处目标框序号和类别相同但坐标有变，单个坐标最大相差 1 像素，三版的逐帧分数均未变。CogVideo 两次保留的共同位置没有检测差异。这些比对只能反映本机这两次运行。各模型的分数还可能受生成文件、GRiT 权重与依赖、阈值、解码和汇总方法影响。本轮没有恢复表 1 的原始检测记录、改写作者榜单或鉴定生成质量。

### 反证渠道、复核和发布范围

已通过认证 GitHub API 查上游议题、评论、PR、默认分支提交、标签和发布记录。上游[问题 214](https://github.com/Vchitect/VBench/issues/214)已提出方向和同类配对问题，[参与者](https://github.com/Vchitect/VBench/issues/214#issuecomment-8194747407)也报告过 84 条合成例的复算，不能当作官方确认。[问题 75 的回复](https://github.com/Vchitect/VBench/issues/75#issuecomment-2853513525)谈物体类别任务，空间函数的筛选仍要看实走路径。也查了[项目页 PDF](https://github.com/Vchitect/VBench-project/blob/aa943fdb625fe9234a0dca2bc8f5a91d4f7c7a44/assets/vbench/VBench_paper.pdf)、正式版可检索片段、勘误、榜单程序与本库重复稿。[CVPR 主文](https://openaccess.thecvf.com/content/CVPR2024/papers/Huang_VBench_Comprehensive_Benchmark_Suite_for_Video_Generative_Models_CVPR_2024_paper.pdf)和[补充图 A13 附近](https://openaccess.thecvf.com/content/CVPR2024/supplemental/Huang_VBench_Comprehensive_Benchmark_CVPR_2024_supplemental.pdf)的索引文本也分别说要跟随提示、比较主轴与重叠。正式版表 1 的四个空间分和预印本一致。补充材料 D.2 的理论下限段落也提到语义不符仍可得满分。直接下载未成功，页码和主证据按完整 arXiv v1。未取得原逐帧自动评分或原始胜率计算脚本。若能提供当时的检测、采帧及候选配对记录，或证明只评主轴且允许同类框，应据此复核解释和适用范围。

在投稿目录运行 `python3 -I evidence/verify_vbench_spatial.py`。[核验脚本](evidence/verify_vbench_spatial.py)只需标准库，可从整数坐标用有理数复算，不能重做检测或替代原始偏好读取。框、帧表按编号连续分片，分片边界与分组无关。

- [复跑指南](evidence/GUIDE.md) 给出命令、数据下载位置和列定义。[运行环境](evidence/environment.txt)、[上游文件摘要](evidence/sources-sha256.txt) 和 [附件摘要](evidence/SHA256SUMS.txt) 用于核对输入版本及随稿文件。
- [版本核验](evidence/versions.py) 读取自备的十个历史快照，先验 SHA-256，再把关键函数解析成语法树。[逐版结果](evidence/versions.csv) 只记分支特征和行号，未逐版重跑实验。
- [主比较方案](evidence/PLAN.md)、[补充偏好方案](evidence/PREFERENCE.md) 和前述抽图方案都是本地时间顺序记录，无外部预注册。
- [同一个调用位置的干预](evidence/gate.py) 和 [调用计数](evidence/gate.csv)，保留原程序的整帧循环和最大值。
- [重复运行核验](evidence/repeat.py)、[首轮中断前逐帧分数](evidence/repeat.csv)及对应检测框分片 [01](evidence/repeat-boxes-01.csv)、[02](evidence/repeat-boxes-02.csv)、[03](evidence/repeat-boxes-03.csv)，不并入主样本。
- [只跑两个案例的 CPU 入口](evidence/example.py)、[逐帧复测](evidence/example-scores.csv) 与 [复测框](evidence/example-targets.csv)。
- [原入口实测](evidence/run_video.py)、[全帧检查](evidence/all_frames.py)、[视频摘要](evidence/videos-sha256.txt) 和 [逐段结果](evidence/videos.csv)。
- [框重算](evidence/replay.py)、[小样例](evidence/controls.csv)、[按真实提示构造的对照](evidence/prompts.csv)、[汇总权重](evidence/weight.csv)、[跨库几何核对](evidence/compare_position.py)、[配对统计](evidence/geometry.csv)。
- 逐帧表 [01](evidence/frames-01.csv)、[02](evidence/frames-02.csv)、[03](evidence/frames-03.csv)、[04](evidence/frames-04.csv)、[05](evidence/frames-05.csv)、[06](evidence/frames-06.csv)、[07](evidence/frames-07.csv)、[08](evidence/frames-08.csv)、[09](evidence/frames-09.csv)、[10](evidence/frames-10.csv)、[11](evidence/frames-11.csv)、[12](evidence/frames-12.csv)。
- 目标框表 [01](evidence/boxes-01.csv)、[02](evidence/boxes-02.csv)、[03](evidence/boxes-03.csv)、[04](evidence/boxes-04.csv)、[05](evidence/boxes-05.csv)、[06](evidence/boxes-06.csv)、[07](evidence/boxes-07.csv)、[08](evidence/boxes-08.csv)、[09](evidence/boxes-09.csv)、[10](evidence/boxes-10.csv)、[11](evidence/boxes-11.csv)、[12](evidence/boxes-12.csv)、[13](evidence/boxes-13.csv)、[14](evidence/boxes-14.csv)、[15](evidence/boxes-15.csv)、[16](evidence/boxes-16.csv)。
- [固定抽图](evidence/sample.py)、[像素摘要](evidence/sample-sha256.txt)、[AI 记录](evidence/inspection.csv)。[偏好对照](evidence/preference.py)、[胜率及分母](evidence/human.csv)、[各模型对联合计数](evidence/pair-counts.csv)、[逐提示相符数](evidence/agreement.csv)。

保留原稿披露。原稿的代码定位、文献比对、最小脚本编写和自查由 Google Antigravity 与 Gemini 协助，原稿声明无已知利益冲突。本轮由 OpenAI Codex（GPT-6） 复推、读源码、跑实验、抽图、改写和操作预览。视频检测设备为 AMD Ryzen AI Max+ 395 的 Radeon 8060S 集成显卡（gfx1151），单设备，ROCm 7.2、PyTorch 2.9.1。未使用 Claude。AI 自查不计人工独立复核，操作者另行确认新版。

原创代码和文档按 MITNC-1.0，原创数值按 CC BY 4.0。上游 [VBench](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/LICENSE) 保留 Apache-2.0。其他程序、模型、视频、提示和偏好由各自权利方控制。附件只含自写程序、说明、编号、数值和摘要，不转发第三方源码、视频、画面、提示文本、权重或逐对人工标注。

### 摘抄复查与许可

2027-01-02（UTC）复查。花瓶框和剪刀框的中心横坐标是 195 和 471。把花瓶放在第一位，第 51 行的横差为 471−195＝276，花瓶在左。若按[议题 214](https://github.com/Vchitect/VBench/issues/214)建议中这个减法次序，左边应判正值，不能直接照搬建议里的负号。[T2I-CompBench 第 29–57 行](https://github.com/Karine-Huang/T2I-CompBench/blob/4aa404212eb5d06e5adbcd9cee696c750d0d25a5/UniDet_eval/2D_spatial_eval.py#L29-L57)也用第二框减第一框，向左判正。本文的方向对照用花瓶减剪刀，195−471＝−276，向左判负，判断一致。

用第一轮完整检测记录重跑原程序判分、单处干预和偏好对照，另用 CPU 重检两个示例共 32 帧。重建的 46 份文件与已有附件逐字节一致。本次重检在 71 段后中断过一次，已排除这部分。随后从头重检 1680 段。对照首轮的 26880 个采样位置，6 处目标框有变化，只有 1 处原分改变。原版均分从 30.64605563% 变为 30.64605148%。只配异类框、再限方向两列逐帧不变，均分分别是 12.97% 和 7.75%。重检有 9595 个正分位置，其中 7238 个在两步后变零。两轮使用同一批视频，不合并分母。

重检与首轮的框总数、目标框序号和类别都一样。第三组 VideoCrafter 的 6720 个位置里，5 处各有一个整数坐标相差 1 像素。以下按采样位置编号查框，检测序号从 0 数。[框表第 8 片](evidence/boxes-08.csv)第 875 行对应编号 15136，框 0 的下边从 255 变为 256。第 3641、3648 行对应编号 16921 的框 1 和编号 16922 的框 4，右边均从 256 变为 255。[第 9 片](evidence/boxes-09.csv)第 3785 行对应编号 18857，框 3 的右边从 255 变为 256。[第 10 片](evidence/boxes-10.csv)第 2077 行对应编号 20132，框 2 的左边从 156 变为 157。第四组 CogVideo 另有一处。[框表第 11 片](evidence/boxes-11.csv)第 1698 行对应编号 23333，框 1 的右边从 480 变为 479。这个位置只有一个候选框，前后都没有框可配。附件保留上一完整轮的数值。

六处中只有一处原分改变。取[帧表第 6 片](evidence/frames-06.csv)第 1358 行的编号 18857，查[框表第 9 片](evidence/boxes-09.csv)第 3784–3785 行。两个框都是乙类。第二个框的右边多 1 像素，交集面积从 12954 增至 13005，并集从 37880 增至 37884。按 0.1 乘并集再除以交集，得分从 0.292419 变为 0.291303。两种限制都要求两类齐全，前后均为 0。重算能解释分差，无法只凭整数框确定检测坐标变化的原因。

本次由 OpenAI Codex（GPT-6）核对来源、复算和自查互动卡。检测使用 AMD Ryzen AI Max+ 395 的 CPU 及 Radeon 8060S 集成显卡（gfx1151，ROCm 7.2、PyTorch 2.9.1）。未使用 Claude。AI 自查不计独立人工复核。[操作者对 2949e570 的声明](https://github.com/stlin256/paper-broadside/pull/194#issuecomment-8276214960)只覆盖当时的版本。

下方三行摘自 [spatial_relationship.py 第 68–70 行](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/spatial_relationship.py#L68-L70)，VBench。只去掉共同缩进，添加重点标记和批注。摘抄保留[上游 Apache-2.0 许可](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/LICENSE)，不随本稿重新授权。以下是许可全文。

~~~text
                                 Apache License
                           Version 2.0, January 2004
                        http://www.apache.org/licenses/

   TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION

   1. Definitions.

      "License" shall mean the terms and conditions for use, reproduction,
      and distribution as defined by Sections 1 through 9 of this document.

      "Licensor" shall mean the copyright owner or entity authorized by
      the copyright owner that is granting the License.

      "Legal Entity" shall mean the union of the acting entity and all
      other entities that control, are controlled by, or are under common
      control with that entity. For the purposes of this definition,
      "control" means (i) the power, direct or indirect, to cause the
      direction or management of such entity, whether by contract or
      otherwise, or (ii) ownership of fifty percent (50%) or more of the
      outstanding shares, or (iii) beneficial ownership of such entity.

      "You" (or "Your") shall mean an individual or Legal Entity
      exercising permissions granted by this License.

      "Source" form shall mean the preferred form for making modifications,
      including but not limited to software source code, documentation
      source, and configuration files.

      "Object" form shall mean any form resulting from mechanical
      transformation or translation of a Source form, including but
      not limited to compiled object code, generated documentation,
      and conversions to other media types.

      "Work" shall mean the work of authorship, whether in Source or
      Object form, made available under the License, as indicated by a
      copyright notice that is included in or attached to the work
      (an example is provided in the Appendix below).

      "Derivative Works" shall mean any work, whether in Source or Object
      form, that is based on (or derived from) the Work and for which the
      editorial revisions, annotations, elaborations, or other modifications
      represent, as a whole, an original work of authorship. For the purposes
      of this License, Derivative Works shall not include works that remain
      separable from, or merely link (or bind by name) to the interfaces of,
      the Work and Derivative Works thereof.

      "Contribution" shall mean any work of authorship, including
      the original version of the Work and any modifications or additions
      to that Work or Derivative Works thereof, that is intentionally
      submitted to Licensor for inclusion in the Work by the copyright owner
      or by an individual or Legal Entity authorized to submit on behalf of
      the copyright owner. For the purposes of this definition, "submitted"
      means any form of electronic, verbal, or written communication sent
      to the Licensor or its representatives, including but not limited to
      communication on electronic mailing lists, source code control systems,
      and issue tracking systems that are managed by, or on behalf of, the
      Licensor for the purpose of discussing and improving the Work, but
      excluding communication that is conspicuously marked or otherwise
      designated in writing by the copyright owner as "Not a Contribution."

      "Contributor" shall mean Licensor and any individual or Legal Entity
      on behalf of whom a Contribution has been received by Licensor and
      subsequently incorporated within the Work.

   2. Grant of Copyright License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      copyright license to reproduce, prepare Derivative Works of,
      publicly display, publicly perform, sublicense, and distribute the
      Work and such Derivative Works in Source or Object form.

   3. Grant of Patent License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      (except as stated in this section) patent license to make, have made,
      use, offer to sell, sell, import, and otherwise transfer the Work,
      where such license applies only to those patent claims licensable
      by such Contributor that are necessarily infringed by their
      Contribution(s) alone or by combination of their Contribution(s)
      with the Work to which such Contribution(s) was submitted. If You
      institute patent litigation against any entity (including a
      cross-claim or counterclaim in a lawsuit) alleging that the Work
      or a Contribution incorporated within the Work constitutes direct
      or contributory patent infringement, then any patent licenses
      granted to You under this License for that Work shall terminate
      as of the date such litigation is filed.

   4. Redistribution. You may reproduce and distribute copies of the
      Work or Derivative Works thereof in any medium, with or without
      modifications, and in Source or Object form, provided that You
      meet the following conditions:

      (a) You must give any other recipients of the Work or
          Derivative Works a copy of this License; and

      (b) You must cause any modified files to carry prominent notices
          stating that You changed the files; and

      (c) You must retain, in the Source form of any Derivative Works
          that You distribute, all copyright, patent, trademark, and
          attribution notices from the Source form of the Work,
          excluding those notices that do not pertain to any part of
          the Derivative Works; and

      (d) If the Work includes a "NOTICE" text file as part of its
          distribution, then any Derivative Works that You distribute must
          include a readable copy of the attribution notices contained
          within such NOTICE file, excluding those notices that do not
          pertain to any part of the Derivative Works, in at least one
          of the following places: within a NOTICE text file distributed
          as part of the Derivative Works; within the Source form or
          documentation, if provided along with the Derivative Works; or,
          within a display generated by the Derivative Works, if and
          wherever such third-party notices normally appear. The contents
          of the NOTICE file are for informational purposes only and
          do not modify the License. You may add Your own attribution
          notices within Derivative Works that You distribute, alongside
          or as an addendum to the NOTICE text from the Work, provided
          that such additional attribution notices cannot be construed
          as modifying the License.

      You may add Your own copyright statement to Your modifications and
      may provide additional or different license terms and conditions
      for use, reproduction, or distribution of Your modifications, or
      for any such Derivative Works as a whole, provided Your use,
      reproduction, and distribution of the Work otherwise complies with
      the conditions stated in this License.

   5. Submission of Contributions. Unless You explicitly state otherwise,
      any Contribution intentionally submitted for inclusion in the Work
      by You to the Licensor shall be under the terms and conditions of
      this License, without any additional terms or conditions.
      Notwithstanding the above, nothing herein shall supersede or modify
      the terms of any separate license agreement you may have executed
      with Licensor regarding such Contributions.

   6. Trademarks. This License does not grant permission to use the trade
      names, trademarks, service marks, or product names of the Licensor,
      except as required for reasonable and customary use in describing the
      origin of the Work and reproducing the content of the NOTICE file.

   7. Disclaimer of Warranty. Unless required by applicable law or
      agreed to in writing, Licensor provides the Work (and each
      Contributor provides its Contributions) on an "AS IS" BASIS,
      WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or
      implied, including, without limitation, any warranties or conditions
      of TITLE, NON-INFRINGEMENT, MERCHANTABILITY, or FITNESS FOR A
      PARTICULAR PURPOSE. You are solely responsible for determining the
      appropriateness of using or redistributing the Work and assume any
      risks associated with Your exercise of permissions under this License.

   8. Limitation of Liability. In no event and under no legal theory,
      whether in tort (including negligence), contract, or otherwise,
      unless required by applicable law (such as deliberate and grossly
      negligent acts) or agreed to in writing, shall any Contributor be
      liable to You for damages, including any direct, indirect, special,
      incidental, or consequential damages of any character arising as a
      result of this License or out of the use or inability to use the
      Work (including but not limited to damages for loss of goodwill,
      work stoppage, computer failure or malfunction, or any and all
      other commercial damages or losses), even if such Contributor
      has been advised of the possibility of such damages.

   9. Accepting Warranty or Additional Liability. While redistributing
      the Work or Derivative Works thereof, You may choose to offer,
      and charge a fee for, acceptance of support, warranty, indemnity,
      or other liability obligations and/or rights consistent with this
      License. However, in accepting such obligations, You may act only
      on Your own behalf and on Your sole responsibility, not on behalf
      of any other Contributor, and only if You agree to indemnify,
      defend, and hold each Contributor harmless for any liability
      incurred by, or claims asserted against, such Contributor by reason
      of your accepting any such warranty or additional liability.

   END OF TERMS AND CONDITIONS

   APPENDIX: How to apply the Apache License to your work.

      To apply the Apache License to your work, attach the following
      boilerplate notice, with the fields enclosed by brackets "[]"
      replaced with your own identifying information. (Don't include
      the brackets!)  The text should be enclosed in the appropriate
      comment syntax for the file format. We also recommend that a
      file or class name and description of purpose be included on the
      same "printed page" as the copyright notice for easier
      identification within third-party archives.

   Copyright [yyyy] [name of copyright owner]

   Licensed under the Apache License, Version 2.0 (the "License");
   you may not use this file except in compliance with the License.
   You may obtain a copy of the License at

       http://www.apache.org/licenses/LICENSE-2.0

   Unless required by applicable law or agreed to in writing, software
   distributed under the License is distributed on an "AS IS" BASIS,
   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   See the License for the specific language governing permissions and
   limitations under the License.
~~~

## 证据摘抄

### 原文 · 代码
来源 https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/spatial_relationship.py#L68-L70
定位 fd18b3d0，spatial_relationship.py 第 68–70 行 get_position_score。VBench，Apache-2.0（见该仓库根目录 LICENSE）
批注 左右共用一个分支。高亮处只比较横、竖距离的大小。横向更大且两框的交并比低于默认阈值 0.1 时，两种方向都能得 1 分。第 108–114 行还允许两个同类框配对。
~~~
if locality in 'on the right of' or locality in 'on the left of':
    if ⟦abs(x_distance) > abs(y_distance)⟧ and iou < iou_threshold:
        score=1
~~~
