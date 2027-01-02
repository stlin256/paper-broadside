# 新主张 · https://aclanthology.org/P19-1181/

## 一句话标题

两站走反，合成图仍得满分，真实路网的 1215 种交换按米计均未满分

## 一分钟读懂

机器人走遍了指定地点，怎样判断它有没有按要求走？《Stay on the Path》用导航评分 CLS 看地点和路长。论文说，若参考路线不重访同一点、双方同起点，只有照走才满分。用作者的程序在真实路网上生成路线。看拼接路线集 R4R 的第 23805 条训练记录。交换第 5、6 个点，地点全到，两路都约 19.38 米。再看小数，长度差约 0.45 毫米。按米计约得 0.999977，按段数计却满分。若两路真的等长呢？下面的自造地图让你算一次。原实验用的权重还不确定。

## 原说法

《Stay on the Path》第 3.1 节第 3 项要求，拿满分的走法必须与参考路线完全相同。表 2 把 CLS 标为满足这项要求。第 3.3 节式（4）后列出两个条件，参考路线无环，实走路线与它同起点。

## 动手核对

假设 A 是起点，B 是柜台，C 是门口，D 是终点。参考走法是 A→B→C→D，实走是 A→C→B→D。两种走法的三段分别都是 5 米、2 米、5 米。先检查有没有漏点，再把三段相加。没漏点，覆盖分就是 1。在这个前提下，若总长相同，长度分也是 1。两项相乘是多少？

## 核对结果

没有漏点，两条路线都是 12 米。覆盖分和长度分都为 1，两版原程序在合成图上都给满分。若只把 A 到 C 的路加长 1 米，实走变为 13 米，参考仍为 12 米，得分变成 12÷13，约为 0.923。

## 证据边界

参考无环，地图仍可有环。固定首末和途经点，只交换中间两站。训练和两组验证集里，原始路线集 R2R 的 5798 条都换不成。R4R 共 31062 条，其中 7771 条不重访，1045 条能换。在本次加载的图上，程序默认每段算 1，1215 种交换全满分。按米计，没有一种拿到满分。未测模型走反的频率或排名。

## 来源定位

https://aclanthology.org/P19-1181.pdf ACL 2019 第 1864 页表 1、第 1865 页第 3 项、第 1866 页表 2 和式（1）（2）、第 1867 页式（3）（4）及后文。 https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/r4r/cls.py#L45-L84 距离、覆盖与长度。同目录 graph_utils.py 第 28–57 行、r4r_generate_data.py 第 49–118 行，训练与两组验证集。 https://kaldir.vc.in.tum.de/matterport/MP_TOS.pdf 路网与衍生资料使用条款。

## 调查记录

### 检验的命题

2026-12-30 核对 Jain 等 [Stay on the Path](https://doi.org/10.18653/v1/P19-1181)。[第 1865 页](https://aclanthology.org/P19-1181.pdf#page=4)把路线写成按顺序访问的点，第 3 项要求恰好只有参考序列能得满分。[表 2](https://aclanthology.org/P19-1181.pdf#page=5)和[式（4）后文](https://aclanthology.org/P19-1181.pdf#page=6)把这项性质赋予 CLS，条件是参考无环、起点相同。本文把无环理解为参考序列不重复节点。若还要求整张图无环、参考是唯一最短路，或评分另查顺序，结论应相应调整。

[本轮事前方案](evidence/plan.txt)是看过原稿算例与文档规模后、跑真实地图前的本地记录，没有第三方时间认证。主检查固定首末，交换两个不同的中间位置。每一步都要有直接连边，没有跳步、加点、删点。另查相邻交换和任意重排。表中把“有办法换序的参考条数”和“可行换法数”分列。一条参考可能有几种换法，也可能有多条配套指令。

### 从公式看，满分要求哪两件事

取有限连通无向图，边长全为正，只允许沿边移动。R 是参考序列，P 是同起点的实走序列，参考长度 L(R)＞0，阈值 t＞0。d(r,P) 是参考点 r 到 P 中最近一点的图上最短距离。第 3.3 节式（1）至（4）给出以下关系。

1. 覆盖分 C 是各参考点 exp(−d(r,P)/t) 的平均。每项至多为 1，只有距离为零才等于 1。所以 C＝1 当且仅当 P 访问了所有参考点，先后不影响这一步。
2. 预计长度 E＝C×L(R)。长度分 H＝E/(E＋|E−L(P)|)。因 E＞0，H 至多为 1，只有 L(P)＝E 才等于 1。
3. CLS＝C×H。两项同时为 1 就要求全部覆盖且两路等长，反之也成立。调换 ABCD 中的 B、C，先要有 AC 和 BD 两条路。BC 的长度可抵消，所以等长还要求 AB＋CD＝AC＋BD。

**更强的反向检查。** 只要 R 是起终点之间的一条最短路，满分就排除参考点换序，即使最短路不唯一。P 必须到达 R 的终点，第一次到达时已至少走了 L(R)。总长相等且边长为正，故到达即结束，P 也是最短路。最短路上任一前缀若能缩短，全路也能缩短，所以沿两条路，从起点到每个参考点的最短距离都严格递增。共同的点只能按同一次序经过。

这比“只能完全照走”弱。例如 AC 直达 6 米，AB、BC 各 3 米，参考 AC、实走 ABC 也能满分，因为可以多经过一个点。若 R 是唯一最短路，则满分必有 P＝R。树上的简单参考满足这一条件。零代价停留或重复记点不属于此证明的正边长假设。

### 作者程序实际给几分

两个版本分别是 [2019 年初版](https://github.com/google-research/google-research/blob/86ed230af7c03db1d50e06c3ecfd4ee4227b87b5/r4r/cls.py#L45-L84)和[固定快照 b58316b](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/r4r/cls.py#L45-L84)。差异只在年份与一处文档。第 45–58 行选择权重并算图距。调用时先传预测再传参考，第 71–75 行加沿途边长，第 77–81 行计算覆盖，第 82–84 行算预计长度、长度分和乘积。没有额外顺序项。

设 AB、AC、BD、CD 各 5 米，BC 为 2 米，均可双向通行，阈值取 3 米。四点是固定首末且互换两个中间点所需的最少节点数。原程序的两版输出一致，以下保留六位小数。

| 参考 | 实走 | 条件 | 参考与实走（米） | 覆盖分复算 | 原版 CLS 实测 |
|---|---|---|---|---:|---:|
| ABCD | ABCD | 照走 | 12、12 | 1 | 1 |
| ABCD | ACBD | 两站互换 | 12、12 | 1 | 1 |
| ABCD | ABD | 漏 C | 12、10 | 0.878354 | 0.835528 |
| ABCD | AB | 提前停 | 12、5 | 0.675573 | 0.488399 |
| ABCD | ABCBCD | 多走两段 | 12、16 | 1 | 0.750000 |
| ABCD | ACBD | 仅加长 AC 至 6 米 | 12、13 | 1 | 0.923077 |

若把两条额外连边 AC、BD 分别拆为 AX＋XC＝2＋3、BY＋YD＝3＋2，参考点 A、B、C、D 之间只剩一条链。实走 AXCBYD 仍长 12 米，实测也得 1。整张路网有环。

又只改当前版第 84 行作为诊断。两序列不同时，把输出的上限设成双精度下紧邻 1 的较小数 0.9999999999999999。八个算例和两个拼接对照共十行，其中四个异序或加点的满分变为该值，照走及所有原本低于 1 的分数不变。这检验的是精确等号，四舍五入后仍可显示为 1，不能当成实用的顺序奖励。

### 可拼接不保证等长

[当前生成器第 49–118 行](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/r4r/r4r_generate_data.py#L49-L118)按场景分组，用三维米制最短路连接两段。实跑公开示例的 3 米门槛，不设朝向限制。在四点例子两端各延伸三条长 2 米的边。输入 UVWAB 和 CDXYZ，原生成器输出 UVWABCDXYZ 一条，最短路 22 米，参考 24 米。把中间两站换成 CB，实走仍为 24 米。

[图加载器第 28–57 行](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/r4r/graph_utils.py#L28-L57)从布尔邻接矩阵建图，再写入平面和三维距离。显式选择 weight3d 才对应这里的三维米数。直接用 CLS 的默认参数 weight，在这些图上每段算 1。特意轻微或较大地扰动坐标，三种输入的两段原路线都保持最短。实测如下。

| 自造几何条件 | 参考长度 | 换序长度 | 米制 CLS | 默认 CLS | 米制 nDTW |
|---|---:|---:|---:|---:|---:|
| 对称 | 24 | 24 | 1 | 1 | 0.87517 |
| 轻微扰动 | 23.999999994 | 23.999999982 | 0.9999999995 | 1 | 0.87517 |
| 较大扰动 | 25.077626 | 25.569095 | 0.980779 | 1 | 0.82469 |

另用[原 nDTW 实现](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/r4r/dtw.py#L51-L84)做顺序敏感对照。后两行用文件中的十进制坐标计算每边长度的上下界，确认等长不成立。[2019 年生成器第 66–89 行](https://github.com/google-research/google-research/blob/86ed230af7c03db1d50e06c3ecfd4ee4227b87b5/r4r/r4r_generate_data.py#L66-L89)曾把米数写进 weight。没有历史评测配置，不能认定论文按段数打分。

### 先用单位边长小图校验枚举

穷举 2 至 5 点的有标号连通简单无向图，边长均为 1。固定最小、最大标号为起终点，枚举两条不同简单路径组成的有序对。两版原类逐对运行，另用标准库重建图和全部路线复算。

| 点数 | 图数 | 不同路线有序对 | 参考最短的对数 | 全部异序满分 | 有异序满分的图 |
|---:|---:|---:|---:|---:|---:|
| 2 | 1 | 0 | 0 | 0 | 0 |
| 3 | 4 | 2 | 1 | 0 | 0 |
| 4 | 38 | 88 | 34 | 4 | 2 |
| 5 | 728 | 7692 | 1830 | 564 | 134 |

共 7782 对，568 对异序满分。参考最短的 1865 对中为 0。这些都来自单位边长小图。

### 先固定真实路线的分母

[模拟器固定版](https://github.com/peteanderson80/Matterport3DSimulator/tree/589d091b111333f9e9f9d6cfd021b2eb68435925)的[下载脚本第 3–5 行](https://github.com/peteanderson80/Matterport3DSimulator/blob/589d091b111333f9e9f9d6cfd021b2eb68435925/tasks/R2R/data/download.sh#L3-L5)给出 R2R 训练、已见验证、未见验证三个文件。已见指环境在训练时出现过。按划分分别运行原生成器，连接距离上限 3 米，不设朝向门槛。总计用到 72 张图。参考长度和最短距离在同一张图上重算，用坐标的三维欧氏距离作边权。先运行两版作者评分器，再运行只改返回表达式的诊断版。

| 数据与划分 | 全部路线记录 | 指令数 | 不重访的参考 | 按完整序列去重后 |
|---|---:|---:|---:|---:|
| R2R 训练 | 4675 | 14039 | 4675 | 4675 |
| R2R 已见 | 340 | 1021 | 340 | 340 |
| R2R 未见 | 783 | 2349 | 783 | 783 |
| R4R 训练 | 25921 | 233532 | 6483 | 6122 |
| R4R 已见 | 115 | 1035 | 32 | 32 |
| R4R 未见 | 5026 | 45234 | 1256 | 1133 |

**版本差异会改变分母。** [论文第 1864 页表 1](https://aclanthology.org/P19-1181.pdf#page=3)给出 R4R 指令数 233613、1035、45162。[作者目录示例第 57–98 行](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/r4r/README.md#L57-L98)的指令数相同，路线数为 25930、115、5018。本次训练少 9 条路线，未见多 8 条。表 1 的 R2R 未见样本数为 2249，当前文件实数为 2349。没有调整阈值去凑表。

另用标准库重新计算各划分的全部可拼接对。论文 §2.2 用严格小于，[程序第 83–89 行](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/r4r/r4r_generate_data.py#L83-L89)只排除大于门槛的情况。距离恰为 3 米的对数为零，最近的也差约 0.00004449 米。Python 3.8.20 与 NetworkX 2.3、Python 3.12.3 与 NetworkX 3.4.2 生成的路线序列及计数一致。两种环境的米制 CLS 最大绝对差约 3.33×10⁻¹⁶，不影响任何阈值统计。

在[2019 年版说明第 60–101 行](https://github.com/google-research/google-research/blob/86ed230af7c03db1d50e06c3ecfd4ee4227b87b5/r4r/README.md#L60-L101)中已经有以上示例，早期程序读房屋文件中的位置，后来[改用路网里的坐标](https://github.com/google-research/google-research/commit/a3ac436c44944efd0c17dfbc43459985bff3c994)。未取原始扫描和房屋文件，不能据此认定差异原因。作为事后交叉检查，另读 [HAMT 团队发布的 R4R 编码文件](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/README.md#L28)。三个划分按文件顺序对场景、路线编号、两段来源编号、完整节点序列、指令条数计算摘要，31062 条全部对上，也与其[补充材料表 1](https://proceedings.neurips.cc/paper/2021/file/2e5c2cb8d13e8fba78d95211440ba326-Supplemental.pdf#page=2)的规模相同。两套材料可能共用生成方法，不能据此还原 ACL 2019 的具体输入。

### 实际有多少条能交换两站

逐条保留不重访的参考，在其节点间找出所有固定首末、逐段连通的排列。去掉原序，比较发生改变的位置。另直接枚举所有中间位置对做交换，两种办法找到的交换集合逐条完全相同。再从 HAMT 分发的序列出发，按已访问集合和末点做动态规划，独立计算每条能走通的重排数。两套程序对 5798＋7771 条参考逐条相符。以下每个参考在同一列至多计一次，换法列才按候选数计。

| 数据与划分 | 不重访的参考 | 可相邻互换 | 可换两站 | 两站换法 | 可换序 | 重排换法 |
|---|---:|---:|---:|---:|---:|---:|
| R2R 三个划分合计 | 5798 | 0 | 0 | 0 | 0 | 0 |
| R4R 训练 | 6483 | 614 | 884 | 1044 | 1014 | 2261 |
| R4R 已见 | 32 | 0 | 0 | 0 | 3 | 3 |
| R4R 未见 | 1256 | 128 | 161 | 171 | 176 | 262 |
| R4R 合计 | 7771 | 742 | 1045 | 1215 | 1193 | 2526 |

R4R 三组共 31062 条，其中 23291 条重访某点，不满足命题前提。主分母是剩下的 7771 条，能换两站的占 1045/7771，约 13.45%。把这些适用且可交换的记录放到全部路线中，占 1045/31062，约 3.36%。按同一划分内同场景、同序列去重后为 1036/7287，约 14.22%。若给每条配套指令同一权重，对应的是 9405/69978。都没有观察模型实际怎么走。

**对“最短路”前提的反向检查。** [R2R 第 4.2 节](https://arxiv.org/pdf/1711.07280#page=5)、[模拟器议题 32 的答复](https://github.com/peteanderson80/Matterport3DSimulator/issues/32#issuecomment-427602882)和 [R4R 说明第 3–9 行](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/r4r/README.md#L3-L9)都描述按最短路构造。在这版图上 5790/5798 条的参考长度与最短路之差小于 10⁻⁸ 米。另 8 条都在未见验证集，长出 0.565 至 3.714 米，记录中的两位小数距离与参考长度吻合。7 条删去一个点就能走最短路。删点会改变点集，不能当成换序。这里的零换序来自枚举，不能只套最短路的推导。

**事后换图核查。** 这 8 条记录的路长没有变，地图更新会让起终点间出现更短的走法。固定这 5798 条 R2R 记录和三米拼接门槛，按时间顺序把[复跑程序](evidence/replay.py)的 --graphs 换成模拟器 2017 年 10 月的四份路网 [c1ec4f0d](https://github.com/peteanderson80/Matterport3DSimulator/tree/c1ec4f0d4d411201453e06e6039c66edd7f83501/connectivity)、[362fb487](https://github.com/peteanderson80/Matterport3DSimulator/tree/362fb487e9c75f97d824cb0f98e57d2ab30e8baf/connectivity)、[31e93ac1](https://github.com/peteanderson80/Matterport3DSimulator/tree/31e93ac18f32664450cd2c15a59a1b56c8a91882/connectivity)、[ee6bd7dd](https://github.com/peteanderson80/Matterport3DSimulator/tree/ee6bd7ddd9a68b591bfbdad5f562de4c3e529feb/connectivity)。末版的 90 个路网文件与主检查逐字节相同。对照输出 references.csv 的 meters 与 shortest，用差值大于 10⁻⁸ 米判定较长。四版分别有 0、4、4、8 条，均无可换两站的 R2R 路线。

重跑原生成器和评分器。按时间最早的一版生成 31067 条 R4R 路线，其中 7776 条不重访，1047 条可交换，共 1217 种。后三版各为 31062、7771、1045、1215。看 alternatives.csv 中 moved 为 2 的行，各版按默认权重都得满分，按三维米数都未满分。四版分开计数。换图足以改变这些统计量，仍不能确定作者当年的采样图，也没复现表 1 的全部规模。

### 可行的换法中，有没有满分

同一条路线上的所有候选覆盖分都为 1。下表按每种换法计一次，各档累计。米制用两版原程序显式传三维权重，默认调用直接使用当前图加载器的输出。

| R4R 范围 | 候选数 | 米制＝1 | 米制≥0.999999 | 米制≥0.999 | 米制≥0.99 | 默认＝1 |
|---|---:|---:|---:|---:|---:|---:|
| 仅交换两个位置 | 1215 | 0 | 0 | 10 | 162 | 1215 |
| 任意重排，含上一行 | 2526 | 0 | 0 | 13 | 218 | 2526 |

仅换两站时，162 种达到 0.99，涉及 161 条参考。任意重排时 218 种达到 0.99，涉及 207 条。照走原路线两版均为 1。诊断版没有改变任何米制换序分数，默认口径的换序满分都降到双精度下紧邻 1 的数。

最接近满分的是按生成顺序从 1 计数的训练第 23805 条，交换第 5、6 个点。参考约 19.381682 米，换序后约 19.381232 米，相差约 0.45 毫米。得分为 0.9999767504，保留四位小数会显示成 1.0000，nDTW 为 0.902410。坐标本身的测量精度不由小数位保证。

还要防止浮点舍入掩盖真正的等长。把文件中的十进制坐标当作有理数，每段欧氏距离乘 10²⁴ 再用整数平方根向下取整。两条路线各有 m 段，各自总误差都在 0 到 m 之间且不含 m。若两组整数和相差至少 m，就能排除相等。2526 对都过了这个检验。结论仅针对文件里的三维坐标，不推断实地距离。

还有两种可能影响计分的设置。[原程序第 33–39 行的例子与第 60–65 行的签名](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/r4r/cls.py#L33-L65)对两个实参的先后次序相反。主结果按函数签名，先实走、后参考。事后把全部 2526 对反过来再打分，或保持原顺序只把三维距离换成水平距离，两次仍都没有满分。只看 1215 种交换，达到 0.99 的数量分别从 162 变为 163、172。覆盖为 1 时，即使反过来比较，总长相等仍是满分的必要条件。

### 再追一步，能否靠绕路凑出相同长度

这是看过结果后追加的反证检查。上面只枚举了保留首末和节点集合的走法。能不能用别的边、重复走某段或换个终点，把路长凑得一模一样？

对这 72 张图，有一个更强但只限**精确三维距离**的结论。每张图单独算。把坐标小数同时放大为整数，一条边的长度就成了某个正整数的平方根。若两条边对应整数 a、b，则两边长度之比为 √(ab)/b。只需判断 ab 是不是完全平方数，就能确定两边长度之比是否为有理数。17563 条无向边，同图内共 3125394 对不同边，边长之比为有理数的有 0 对。再用作者加载器取边，把两条边长的平方之比约到最简，分别检查分子和分母是否为完全平方数，逐图得到相同结果。

为什么检查两两比值就够？这里的边长都是有理数的正平方根。由 [Carr 与 O’Sullivan 第 2 页定理 1.1](https://fsw01.bcc.cuny.edu/cormac.osullivan/Research/LinearIndependence5.pdf#page=2)，这类实数若两两之比都不是有理数，则全体在有理数上也线性无关。取两条等长路线相减，每条边的系数是两条路线走这条边的次数之差，是整数。只有所有差都为零才可能等长。

因此，若参考不重访，等长就要求把这条简单链上的每条边各走一次，别的边一次也不能走。同一起点只能顺着链走完。对本次文件、正长度边、逐边行走和精确计算，便排除了其他满分路线。这不证明测量前的实地距离具有同样性质，也不排除浮点计算把不同长度舍入到相同值。对称图、默认段数或不移动却重复记点的规则未必满足前提。

### 反证搜索与复核边界

[后续 nDTW 论文附录 A](https://vigilworkshop.github.io/static/papers-2019/33.pdf#page=8)也指出覆盖分不辨顺序，例子会回到起点，不能独自推翻无环条件。[预印本 v1](https://arxiv.org/pdf/1905.12255v1)、[v2](https://arxiv.org/pdf/1905.12255v2)、[v3](https://arxiv.org/pdf/1905.12255v3)第 3.3 节均保留相关条件。复查 ACL 版和 Crossref 更新关系，用认证 GitHub API 查 r4r 路径 12 次提交、其中评分器 9 次，按题名、文件名与术语查议题和 PR，未见相关勘误、发布说明或额外限制。大型仓库检索不保证穷尽。[最近一次触及该目录的提交](https://github.com/google-research/google-research/commit/5b09c22d73a9d35eb6c5d2a99b95677a45053466)中五个文件与固定快照逐字节一致。

应收窄为对“满分只能照走”的反例。对称合成图能推翻普遍命题。这版真实路网没有找到通过米制评分的满分重排。额外的推导只排除了同起点下按文件精确米数计算的其他走法。实际程序没有枚举改变终点、删点、插点或重复访问的所有轨迹。未重算论文模型成绩、训练效果或排名。若给定评测另限唯一最短路、整图为树或额外要求序列一致，应按其限制重判。

### 复核材料与许可

在完整的 evidence 目录中运行 python3 -I verify.py。标准库程序重建手算例、检查逐条分数和分母，核对文件摘要。有权使用原数据者可按[复跑说明](evidence/GUIDE.md)另行生成路线并验证枚举。代码和结果按用途分组如下。

- [旧脚本](evidence/check.py)和[八例表](evidence/cases.tsv)原样保留。[原类与单行诊断](evidence/replay.py)输出[十例](evidence/toy.csv)，[小图程序](evidence/small.py)的 7782 对结果分[上](evidence/small-1.csv)、[下](evidence/small-2.csv)两表。[扰动程序](evidence/structure.py)和[三次拼接得分](evidence/structure.csv)检验米制、段数及 nDTW。
- 先看[各划分汇总](evidence/counts.csv)，再按数据集、划分、参考行号连接[全部候选](evidence/alternatives.csv)。[另一路计算](evidence/cross.py)核对[拼接数量与距离门槛](evidence/joins.csv)及[八条长度例外](evidence/longer.csv)。[制表程序](evidence/tables.py)把长表拆成可在网页打开的小表。[跨环境比较](evidence/compare.py)检查顺序、列值及阈值判断。
- [改用平面距离或颠倒两条路线](evidence/sensitivity.py)所得的[逐项对照](evidence/sensitivity.csv)用于排查调用顺序和距离设置的影响。[精确边长核对](evidence/geometry.py)和[逐图计数](evidence/geometry.csv)用于判断换序以外的走法能否有完全相同的总长。
- R2R 逐条结果分为 [1](evidence/r2r-1.csv)、[2](evidence/r2r-2.csv)。R4R 训练分为 [1](evidence/r4r-train-1.csv)、[2](evidence/r4r-train-2.csv)、[3](evidence/r4r-train-3.csv)、[4](evidence/r4r-train-4.csv)、[5](evidence/r4r-train-5.csv)、[6](evidence/r4r-train-6.csv)、[7](evidence/r4r-train-7.csv)、[8](evidence/r4r-train-8.csv)，验证分为 [1](evidence/r4r-val-1.csv)、[2](evidence/r4r-val-2.csv)。例如最接近满分的第 23805 条在训练分表 8。
- [离线核验](evidence/verify.py)、[附件摘要](evidence/SHA256SUMS.txt)、[资料及代码摘要](evidence/sources.txt)、[输入与生成结果摘要](evidence/inputs.txt)、[路网文件核对](evidence/graphs.py)和[按序号记录的路网摘要](evidence/maps.txt)供逐项对照。

自写程序与文档按 MITNC-1.0、原创数据按 CC BY 4.0 授权。地图、路线及相关衍生信息保留原有权利和限制。本次研究依据 [Matterport3D 学术使用协议](https://kaldir.vc.in.tum.de/matterport/MP_TOS.pdf)，请随相关结果保留此链接。数据附件只提供复核所需编号、统计量和摘要，不含地图、坐标、节点名、路线序列、指令、图像、人员资料或第三方源码。

OpenAI Codex（GPT-6）参与选题、读文、推导、运行、构造对照、撰稿及互动自查。论文、预印本和作者程序同源，复算及重复运行不算独立人工核查。初稿时操作者未另行声明利益关系。

本轮增补也由 OpenAI Codex（GPT-6）完成。全部计分和枚举在 AMD Ryzen AI Max+ 395 的 CPU 上运行，未动用本机 Radeon 8060S 集成显卡。代码与互动复查均为 AI 自查。

### 摘抄复查与许可

2027-01-02（UTC）复查。用原程序和仅改第 84 行的诊断版重跑两套环境。主检查的 36860 条参考、2526 种换序与此前各自环境的结果逐字节一致。[第 71–84 行](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/r4r/cls.py#L71-L84)从图中读取边权。两套环境中，图加载器给 72 张图的 17563 条无向边都写入布尔值 True 作为 weight，求和时等于每段 1。这里没有触发缺少权重时的备用值。两版评分器也都重现了合成图的满分和加长后的 12/13。

本次由 OpenAI Codex（GPT-6）用 AMD Ryzen AI Max+ 395 的 CPU 换图复算，并自查互动卡，未用 GPU。未使用 Claude。AI 自查不计独立人工复核。[操作者对 b0c96292 的声明](https://github.com/stlin256/paper-broadside/pull/203#issuecomment-8270108391)只覆盖当时的版本。

下方三行摘自 [cls.py 第 82–84 行](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/r4r/cls.py#L82-L84)，Copyright 2026 The Google Research Authors。只去掉共同缩进，添加重点标记和批注。摘抄保留[上游 Apache-2.0 许可](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/LICENSE)，不随本稿重新授权。以下是许可全文。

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
来源 https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/r4r/cls.py#L82-L84
定位 b58316bf，cls.py 第 82–84 行 CLS.__call__。Copyright 2026 The Google Research Authors，Apache-2.0（见该仓库根目录 LICENSE）
批注 第 77–81 行按最近距离算覆盖。若覆盖为 1、两路等长且长度大于 0，高亮的差值就是 0。这里比较总长，没有核对访问次序。
~~~
expected = coverage * length(reference)
score = expected / (expected + ⟦np.abs(expected - length(prediction))⟧)
return coverage * score
~~~
