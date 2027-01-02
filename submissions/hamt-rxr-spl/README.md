# 新主张 · https://arxiv.org/abs/2110.13309v2

## 一句话标题

HAMT 复跑，沿参考路线走完 21.91 米得满分，按最短路算约得 0.58 分

## 一分钟读懂

机器人听指令到达目的地，怎么判断它走得是否高效？HAMT 论文说要跟最短路比。用公开模型重跑多语言导航任务 RxR，看已见环境的 770 号指令。机器人沿参考路线走了 21.91 米，正好到达终点。原程序拿参考路长作标准，给了满分 1。最短只需 12.73 米。把 12.73 除以 21.91，约得 0.58。固定预测改按最短路算，训练时见过和没见过的环境中，百分制均分分别约降 4.03 和 3.26 分。指令可能要求绕路。本轮未复现论文表中的效率分。

## 原说法

HAMT 第 4.1 节介绍导航效率分 SPL。按引用的公式，失败得零。成功时，用起终点间最短路长除以它和实际行程中的较大值。补充材料表 4 报告 RxR 验证分数，B.2 另为往返任务规定了例外。

## 动手核对

假设机器人已经到达终点。最短路长 6 米，参考路线长 8 米，实际走了 8 米。两种基准都不超过实际行程，所以分母都是 8。先用 6 除以 8，再用 8 除以 8。哪一个会扣掉绕路的分？

## 核对结果

最短路公式给 6÷8＝0.75。HAMT 原程序在这张合成图上给 8÷8＝1，相差 0.25。只把参考路线换成直达，机器人仍走原来的 8 米，两种算法都给 0.75。

## 证据边界

本次用公开检查点重跑 RxR。已见环境 8813 条指令，SPL 从 55.6522 降到 51.6265。未见环境 13652 条，从 52.7220 降到 49.4592。降分按未舍入值算。只换评分基准，成功率不变。原表写的是 58.9 和 56.0。没有当年逐条预测和评测日志，不能认定差异原因或改写测试排名。

## 来源定位

https://arxiv.org/pdf/2110.13309v2 第 7 页 §4.1、第 16 页 B.2、第 17 页表 13（会议补充表 4）。 https://arxiv.org/pdf/1807.06757 第 3 页式（1）。 https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/r2r/env.py#L332-L386 第 344–349 行计分，第 381 行平均。 https://kaldir.vc.in.tum.de/matterport/MP_TOS.pdf 路网与衍生资料条款。

## 调查记录

### 问题和范围

2026-12-30 核对 Chen 等的 [History Aware Multimodal Transformer for Vision-and-Language Navigation](https://proceedings.neurips.cc/paper/2021/hash/2e5c2cb8d13e8fba78d95211440ba326-Abstract.html)。[会议正文第 7 页 §4.1](https://proceedings.neurips.cc/paper/2021/file/2e5c2cb8d13e8fba78d95211440ba326-Paper.pdf#page=7)用最短路描述 SPL。[补充材料第 4 页表 4](https://proceedings.neurips.cc/paper/2021/file/2e5c2cb8d13e8fba78d95211440ba326-Supplemental.pdf#page=4)中，Multilingual HAMT 的 RxR 已见、未见环境验证集 SPL 为 58.9、56.0，成功率为 59.4%、56.5%。这些均值没有给出每次成功绕了多远。

如果算法只看起终点间最短路，固定地图、起终点和实际行程，只改参考路线的中间点不该改变 SPL。若数据加载时已把参考路线换成最短路、评分后另有修正，或论文明确对 RxR 改了定义，就应缩小或撤回对应的质疑。原稿已有五个例子和一批真人记录的计数。[本轮事前方案](evidence/plan.txt)是先于本轮新实测的本地记录，未做第三方时间认证。下文另标出看过数据后增加的检查。

### 一条路线的差值从哪里来

按 [Anderson 等第 3 页式（1）](https://arxiv.org/pdf/1807.06757#page=3)，D 是起终点的最短距离，P 是实走长度，S 是成功标记。标准分为 S×D/max(D,P)。参考点为 g₀ 到 gₘ，用相邻参考点之间的最短距离求和，得到 R。把这些段接起来也是一条可走的路，所以 R≥D。程序把式中的 D 换成了 R。两次执行都保留程序的 0.01 米分母下限，先讨论 D≥0.01 米。

| 成功时的行程 | 最短路基准 | 参考长度基准 |
|---|---:|---:|
| P≤D | 1 | 1 |
| D＜P≤R | D/P | 1 |
| P＞R | D/P | R/P |

失败时都给零。参考基准只在成功、R＞D 且 P＞D 时严格更高，差值最大为 1−D/R，在 P＝R 时取得。允许在离目标很近处停下，P 可以小于 D。以上说的是固定轨迹换评分，不包括重新选检查点的效应。

### 固定版本和实际调用

固定 [VLN-HAMT c8b9ee1](https://github.com/cshizhe/VLN-HAMT/tree/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd)。下面先按文件追踪，后文再列实际运行结果。

1. [run_rxr.sh 第 2–51 行](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/scripts/run_rxr.sh#L2-L51)的推理段设置 rxr、单进程、种子 0、批量 8、最多 20 步和 250 个输入标记。[parser.py 第 109–126 行](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/r2r/parser.py#L109-L126)定位特征、路网和标注。[main.py 第 26–86 行](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/r2r/main.py#L26-L86)只有 r2r_back 选往返类，rxr 使用普通类 R2RBatch。
2. [data_utils.py 第 42–66 行](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/r2r/data_utils.py#L42-L66)读入已编码的 guide，保留原路线。[env.py 第 90–147 行](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/r2r/env.py#L90-L147)保存每条参考序列，另建图上最短距离表。[data_utils.py 第 86–111 行](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/r2r/data_utils.py#L86-L111)按三维距离给边赋权。
3. [main.py 第 225–269 行](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/r2r/main.py#L225-L269)先加载检查点，再跳过已有预测文件的划分。对其余划分关闭 dropout，逐步选得分最高的动作。本地只对名称不含 test 的划分调用 eval_metrics。[env.py 第 332–386 行](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/r2r/env.py#L332-L386)第 344、346 行分别把预测、参考的相邻段距离相加。第 348 行要求末点误差严格小于 3 米，第 349 行给 S×R/max(P,R,0.01)，第 381 行按指令平均再乘 100。
4. 训练期间还会用验证集选模型。[第 136–139 行](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/r2r/main.py#L136-L139)和[第 187–210 行](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/r2r/main.py#L187-L210)比较未见环境的 SPL 与成功率之和。这里没有重训或重选。

### 实测一，固定走法，只改基准

三点 A＝(0,0)、B＝(3,√7)、C＝(6,0)，两两连通。把合成标注交给原加载器和图计算。对同一组轨迹先跑原版 eval_metrics，再在内存中只把第 346 行的 gt_lengths 改为参考起终点间的最短距离。其余指标逐条比较不变。下表前两行只改参考序列，实走都是 ABC。

| 参考 | 实走 | D、R、P（米） | 原版实测 | 单行改版实测 |
|---|---|---|---:|---:|
| AC | ABC | 6、6、8 | 0.75 | 0.75 |
| ABC | ABC | 6、8、8 | 1 | 0.75 |
| ABC | AC | 6、8、6 | 1 | 1 |
| ABC | AB | 6、8、4 | 0 | 0 |
| ABC | ABABC | 6、8、16 | 0.5 | 0.375 |

前两条均分从 87.5 到 75，五条从 65 到 57.5。边长改为原来的 75% 和 60% 后，第四条末点误差分别为 3、2.4 米，先失败再成功。又把三个尺度交给 [R2R 官方评测器第 47–106 行](https://github.com/peteanderson80/Matterport3DSimulator/blob/589d091b111333f9e9f9d6cfd021b2eb68435925/tasks/R2R/eval.py#L47-L106)。官方脚本取首尾最短距离，三个五例均分为 57.5、57.5、77.5，与单行改版一致。R2R 的输入格式每例重复三份，分母仍按五种走法报告。此交叉检查没有调用 RxR 服务器。

另查边界。将 D、R 缩至 0.006、0.008 米，P＝D 时原程序和改版仍分别得 0.8、0.6，这是分母下限的作用。闭合路线 ABA、原地不动时，普通类只查末点，原程序给 1，单行改版给 0。D＝P＝0 时标准式本身无定义。[补充材料 B.2](https://proceedings.neurips.cc/paper/2021/file/2e5c2cb8d13e8fba78d95211440ba326-Supplemental.pdf#page=2)给往返任务改用全程。实跑[往返专用类第 441–461 行](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/r2r/env.py#L441-L461)，原地不动、报错中点、只到 4 米外的中点均失败，正确往返成功。专用类允许恰好 3 米。未见 B.2 将往返规则扩展到 RxR。

### 实测二，同一批模型预测，两种基准

从[作者共享目录](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/README.md#L28)取运行脚本第 50 行指定的 best_val_unseen。按[原加载函数第 624–645 行](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/r2r/agent_cmt.py#L624-L645)处理分布式前缀。返回迭代号 92000，策略网络 387 个、价值网络 4 个张量与文件逐个一致。先用 8 条人工输入接通推理，再对真实验证集各做 8 条小批检查。以下结果全部用完整划分，未按试跑挑选。

- 用 [Matterport3DSimulator 固定版](https://github.com/peteanderson80/Matterport3DSimulator/tree/589d091b111333f9e9f9d6cfd021b2eb68435925)和原项目分发的图像特征与编码指令。90 份图和索引与作者分发文件逐字节一致。推理使用 58 个已见、11 个未见环境。按编号同公开 RxR 标注对照，路径、朝向、指令和语言均对应。只用公开预提取特征，未取原图。
- 按运行脚本的参数，种子 0、批量 8、最多 20 步、输入截到 250 个标记。虽然脚本第 30 行写了 sample，[验证时第 250–252 行](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/r2r/main.py#L245-L254)显式传入 argmax，[测试入口第 531–540 行](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/r2r/agent_cmt.py#L531-L540)覆盖选项并切到评估模式。[批次循环第 25–47 行](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/r2r/agent_base.py#L25-L47)遇到重复编号保留第一次结果。两划分逐一核对覆盖，没有缺号、重复计分、错起点或越过图上连边。
- 用同一份公开检查点走两条验证路径，一次直接用原 Agent 的 test 和 get_results，另一次调用原 main.valid。两份已见文件、两份未见文件各自逐字节一致。 两路首次运行都在未见划分中断。恢复时，原验证入口在已见划分、轻量入口在未见划分各中断一次，也未用这些部分输出。最终各取各自首次跑完的已见文件，按同一配置各重跑整个未见划分。没有跨入口借用预测或拼接批次。此项与 R2R 原类复评、按路线等权是[补充检查](evidence/entry-plan.txt)。先跑的轻量入口关闭梯度，后跑的原验证入口使用原有梯度设置。都从本地构造两个验证划分所需的环境，未启动整份含训练部分的脚本。两路共用数据、代码及设备，不能算作两次独立复现。

**本轮重跑结果** 按指令等权，各列从未舍入数分别计算。降分条数按单项之差大于 10⁻⁸ 统计。SPL 和差值均用百分制。

| RxR 验证 | 指令 | 成功 | 原版用 R | 只改一行用 D | 平均降分 | 降分条数 |
|---|---:|---:|---:|---:|---:|---:|
| 已见 | 8813 | 5232 | 55.6522 | 51.6265 | 4.0257 | 1697 |
| 未见 | 13652 | 7714 | 52.7220 | 49.4592 | 3.2627 | 1956 |

按 10⁻⁸ 的同一门槛，没有反向升分。直接比较未舍入浮点数，已见 95 条、未见 145 条的改版分数略高，最大约 3.33×10⁻¹⁶。逐条看，这些记录里算出的 D 比 R 最多多约 7.11×10⁻¹⁵ 米，处在数值舍入量级。把门槛换成 10⁻¹² 或 10⁻⁵，升降条数均不变。这个精度检查是在读过两组结果后追加的。

所有 D 都超过 0.01 米，末点误差没有恰为 3 米的记录。固定预测换计分时，成功率、nDTW、SDTW 等其他输出均未变。另用 R2R 官方评测器复算同样的模型、真人和照走轨迹，得到的分组均值与单行改版相符。原类不直接返回逐条 SPL，表中对应列由原类记录的距离计算。再用不依赖两套评测器的脚本，从路网逐条核对距离和分数，最大绝对差小于 10⁻⁹。

再把降分的指令按原版是否给足 1 分拆开。这是看过已见结果后追加的描述。原版满分而改版扣分的，已见 814 条、未见 980 条，D＜P≤R。两版都扣分的，已见 883 条、未见 976 条，D＜R＜P。每组两类加起来就是上表的降分条数。

看一条实测记录。按指令编号升序，已见环境第一条降分的是 354，见[已见分表 1](evidence/seen-1.csv)第 15 条数据。末点误差 1.2760 米，已经成功。最短路 4.8875 米，参考路线 16.2387 米，实走 16.9538 米。原版给 0.95782 分，换成最短路后约为 4.8875÷16.9538，用未舍入距离得 0.28828 分。这里只展示编号最小的一条，不能代表平均差值。

再查与合成例最贴近的情形。模型逐点照走参考的，已见 1253 条、未见 2198 条，原版全给 1。换成最短路后，分别有 213、250 条降分。这是看过完整结果后的分组。比如已见组内第一条这样降分的指令 770，见[已见分表 1](evidence/seen-1.csv)第 25 条。终点误差为零，沿指令走了 21.9073 米，最短只需 12.7258 米。换口径得约 0.58089 分。用参考长度就能让这种绕行免扣分。

同一条参考路线可配多条指令，不能把它们当作独立的地图样本。先在每条路线内平均，再对路线等权，已见 1244 条路线的平均降分为 4.1140，未见 1517 条为 3.2625。按四个语言地区标签分别计分，见[分组表](evidence/summary.csv)。这些都是有限验证集的描述，没有重训或估算跨任务效果。

### 能否解释论文表 4

[论文的验证表](https://proceedings.neurips.cc/paper/2021/file/2e5c2cb8d13e8fba78d95211440ba326-Supplemental.pdf#page=4)和本轮原版输出如下。SR 看是否成功，SPL 还要看效率，nDTW 看路线接近程度，SDTW 是后者只在成功时给分。

| 来源 | 验证集 | SR | SPL | nDTW | SDTW |
|---|---|---:|---:|---:|---:|
| 表 4 | 已见 | 59.4 | 58.9 | 65.3 | 50.9 |
| 本轮原版 | 已见 | 59.3668 | 55.6522 | 65.4110 | 50.8391 |
| 表 4 | 未见 | 56.5 | 56.0 | 63.1 | 48.3 |
| 本轮原版 | 未见 | 56.5045 | 52.7220 | 63.3306 | 48.3727 |

本轮原版取一位小数，两组均只有成功率与表 4 一致，SPL、nDTW 和 SDTW 都未对上。固定预测只改第 346 行可以隔离评分影响。拿重跑结果与论文相减还混合了权重版本、输入、推理和记录方式等差异，不能把两种差值相加或直接从原表扣除。

[补充材料第 3 页 B.3、C.2](https://proceedings.neurips.cc/paper/2021/file/2e5c2cb8d13e8fba78d95211440ba326-Supplemental.pdf#page=3)提到消融实验重复两次，方法对比采用未见验证集上表现最好的结果，RxR 用预提取的 CLIP 特征。文中没有把表 4 的行与公开检查点哈希绑定，也不能据此判断表 4 是两次平均。单个发布模型不一定对应论文选中的那一轮。

**看过已见环境结果后追加的检查。** 若沿用原程序、同一批指令等权、两列都按一位小数四舍五入，表中两组的 SR 减 SPL 都只有 0.5 分，即使各容许 0.05 分舍入误差，差也至多 0.6 分。本次原版的差分别是 3.7146、3.7826 分。这能靠个别记录的变化解释吗？

对每条取成功标记减原版 SPL，得到非负数。要让均差尽可能快地降到 0.6 分以内，允许把最大的几项直接抹成零。这比要求满足所有指标宽松。按此办法，至少要改变已见 1103 条、未见 1538 条的计分贡献，见[舍入与下界表](evidence/gaps.csv)。这是同一规则下的必要条件，不是对当年有多少条实际预测不同的估计。若公式或汇总办法换了，不能据此倒推预测变化。

### 真人对照和按指令照走

[Ku 等的 RxR 论文第 3–4 页](https://arxiv.org/pdf/2010.07954#page=3)提到 44.5% 的路线并非全图最短。这个比例不等于模型成功且受影响的比例。用 [RxR 原始标注第 121–197 行的字段说明](https://github.com/google-research-datasets/RxR/blob/d22df5940a0486a42b703cd445937210ce21e9f5/README.md#L121-L197)，按 instruction_id 对齐给出指令的 guide 和执行指令的真人 follower。两组分别有 1161、2679 条真人走法与参考逐点相同，其中存档 SPL 低于 1−10⁻⁶ 的有 207、447 条。换成 1−10⁻³ 计数不变。对应的低分路线去重后为 116/483、222/854 条。原稿计数经复查保留。

以下不再筛选，分别跑所有真人轨迹，再人为令实走等于参考。这两类只核对评分定义。

| 轨迹 | 验证集 | 指令 | 原版 | 单行改版 | 平均降分 | 降分条数 |
|---|---|---:|---:|---:|---:|---:|
| 真人 | 已见 | 8813 | 81.5426 | 73.7429 | 7.7997 | 3351 |
| 真人 | 未见 | 13652 | 82.8910 | 75.5303 | 7.3607 | 4501 |
| 直接照走 | 已见 | 8813 | 100 | 89.1983 | 10.8017 | 3810 |
| 直接照走 | 未见 | 13652 | 100 | 90.0507 | 9.9493 | 5012 |

照走时 S＝1、P＝R，正好取到推导的分差上界。真人存档自己的 SPL 均分为 73.7276、75.5095。对照同图改版，均值接近，逐条却不相同。已见编号 9142、19356、116704 和未见编号 8479、13681、61575 在两处的末点误差跨过 3 米，导致成功标记不同。图距、精度或生成版本可能有别，原因未查明。因而主结果只在相同数据、同一张图内相减。

### 反证搜索和局限

- [预印本 v1](https://arxiv.org/pdf/2110.13309v1#page=7)、[v2](https://arxiv.org/pdf/2110.13309v2#page=7)和会议版均提到最短路。用认证 GitHub API 检查了[作者库的 9 条提交](https://github.com/cshizhe/VLN-HAMT/commits/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/)、19 个议题及 22 条讨论，未见 PR、发布或解释 RxR 口径的更正。[议题 18](https://github.com/cshizhe/VLN-HAMT/issues/18)问的是测试集输出。[最初实现](https://github.com/cshizhe/VLN-HAMT/commit/e52c45fa818fb75ef4bb4599249c67a266e976d8)已含这一计分路径。[议题 6 的答复](https://github.com/cshizhe/VLN-HAMT/issues/6#issuecomment-1104124198)指向安装说明，[议题 7 的答复](https://github.com/cshizhe/VLN-HAMT/issues/7#issuecomment-1104122131)说明所用 CLIP 为 ViT/B-32。两处未给表 4 的原始预测。另查项目页、RxR 与模拟器库，未找到逐条输出。代码搜索不覆盖全部存档。OpenReview 论坛和接口有访问验证，未核完评审讨论。
- [后续 DELAN 论文表 2](https://aclanthology.org/2024.lrec-main.411.pdf#page=7)列出相同的 HAMT 验证数字，没有给出这行对应的轨迹。重复列示不能替代复跑。表 4 其他模型的 SPL 栏为空，表 3 则是测试集。这里没有把两张表拼在一起比较名次。
- 指令可能要求绕路。用 R 作预算，能奖励照着指令走的人。[Kurita 与 Cho 第 14 页](https://arxiv.org/pdf/2009.07783v3#page=14)在另一个任务 R4R 讨论过这种替代定义和可比性。它提供了一种解释，不能证明 HAMT 使用者的意图。最需要澄清的是表 4 的实际评分入口。若历史评测另有处理，只保留对这版公开代码的描述。

### 复核材料与许可

在完整的 evidence 目录运行 python3 -I verify.py。它验算附件数字和 SHA-256，不加载模型。另有[复跑说明及字段](evidence/GUIDE.md)，列出从授权输入得到这些表的命令、环境和需保密的中间文件。

- 先看[模型汇总](evidence/summary.csv)、[官方 R2R 返回值](evidence/official.csv)和[舍入边界](evidence/gaps.csv)。每条数字记录并排给出模型、真人、照走及交叉评分值。已见 8813 条分为 [1](evidence/seen-1.csv)、[2](evidence/seen-2.csv)、[3](evidence/seen-3.csv)、[4](evidence/seen-4.csv)、[5](evidence/seen-5.csv)、[6](evidence/seen-6.csv)，未见 13652 条分为 [1](evidence/unseen-1.csv)、[2](evidence/unseen-2.csv)、[3](evidence/unseen-3.csv)、[4](evidence/unseen-4.csv)、[5](evidence/unseen-5.csv)、[6](evidence/unseen-6.csv)、[7](evidence/unseen-7.csv)、[8](evidence/unseen-8.csv)、[9](evidence/unseen-9.csv)。按公开指令编号升序，每份至多 1600 条。
- [输入预检](evidence/inputs.py)、[检查点推理](evidence/predict.py)、[原验证入口](evidence/entry.py)、[原版及单行改版复评](evidence/replay.py)、[R2R 外部评测器](evidence/official.py)、[标准库从路网与预测另算](evidence/trace.py)、[制表](evidence/tables.py)和[离线核验](evidence/verify.py)覆盖各步。预测仅提供[本机文件摘要](evidence/predictions.sha256)。
- 保留原[核对脚本](evidence/check.py)和[五例表](evidence/cases.tsv)。另有[三个尺度的十五例](evidence/toy.csv)、[九条边界结果](evidence/limits.csv)、[R2R 合成调用](evidence/benchmark.py)和[运行值](evidence/benchmark.csv)。[人造输入](evidence/fixture.py)的[八例](evidence/fixture.csv)只检查加载与推理能否接通。
- [来源与权重](evidence/sources.sha256)、[HAMT 源码](evidence/hamt.sha256)、[模拟器与评测器](evidence/sim.sha256)、[特征与已编码验证输入](evidence/inputs.txt)、[路网文件核对](evidence/graphs.py)、[匿名地图摘要](evidence/maps.txt)、[RxR 标注](evidence/rxr.sha256)和[全部附件摘要](evidence/SHA256SUMS.txt)供逐件比对。

自写代码和文档按 MITNC-1.0，原创数据按 CC BY 4.0 授权。真人对照由 Ku 等 [RxR 团队的 CC BY 4.0 标注](https://github.com/google-research-datasets/RxR/blob/d22df5940a0486a42b703cd445937210ce21e9f5/LICENSE)配对、重排并重算，保留原署名和许可。第三方资料和相关衍生信息保留原有权利与限制，使用及分享相关研究结果请附 [Matterport3D 学术使用协议](https://kaldir.vc.in.tum.de/matterport/MP_TOS.pdf)。附件不含原始扫描、地图、坐标、特征、轨迹、指令、人员资料、论文图、权重或第三方源码。

OpenAI Codex（GPT-6）参与选题、读文、推导、运行、交叉检查、写稿与互动自查。HAMT 论文和代码同源，RxR 真人标注仅作外部对照。自查不算独立人工复核。初稿时操作者未另行声明利益关系。

本轮增补由 OpenAI Codex（GPT-6）执行。推理用 AMD Ryzen AI Max+ 395 的 Radeon 8060S 集成显卡（gfx1151、ROCm 7.2、PyTorch 2.9.1），路网复算和表格核对用 CPU。两个入口和多套计分程序共用输入。AI 运行和自查未经过独立人工科学复核。

### 摘抄复查与许可

2027-01-01（UTC）用两套入口先前保存且逐字节一致的 8813 条已见、13652 条未见验证预测，重跑原评分、仅改第 346 行的对照和 R2R 交叉检查。逐条分表与汇总均与附件一致。第 452 行也有相同的求和，但它属于往返任务的专用类，RxR 没走这条路径。复查上游议题、提交和论文版本，仍未找到表 4 当年的逐条输出。

本次由 OpenAI Codex（GPT-6）用 CPU 复评、核对来源和自查互动卡。沿用上次在 AMD Radeon 8060S（ROCm 7.2）环境生成的预测，未重新推理。AI 自查不计作独立人工复核。[操作者对 c4dbb4fa 的声明](https://github.com/stlin256/paper-broadside/pull/189#issuecomment-8270104598)只覆盖当时的版本。

下方摘自 [env.py 第 346 行](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/r2r/env.py#L346)。只去掉行首缩进并标出重点。原代码沿用[上游 MIT 许可](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/LICENSE)，批注由本稿添加。

~~~text
MIT License

Copyright (c) 2021 Shizhe Chen

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
~~~

## 证据摘抄

### 原文 · 代码
来源 https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/finetune_src/r2r/env.py#L346
定位 c8b9ee12，env.py 第 346 行，R2RBatch._eval_item。Copyright (c) 2021 Shizhe Chen，MIT
批注 高亮处把参考路线上相邻的点配成对。程序把各段的最短距离相加，得到参考路长。第 349 行用它给成功的行程打分。参考路线绕路时，这个和会比起终点间的最短距离大。
~~~
gt_lengths = np.sum([shortest_distances[a][b] for a, b in ⟦zip(gt_path[:-1], gt_path[1:])⟧])
~~~
