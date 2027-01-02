# 新主张 · https://arxiv.org/abs/2504.00711

## 一句话标题

GraphMaster 旧版生成提示包含测试节点的真实标签

## 一分钟读懂

节点分类实验用已有节点生成新训练样本，最后用测试节点评分。GraphMaster 2025 年 12 月的公开代码在自动选类时读取全图标签。在 SubChildren 上，生成提示里有一条带答案的测试记录。只交换两个测试标签，提示选中的节点也跟着变了。后续代码已有训练集过滤，还需要原实验记录才能判断论文分数受了多大影响。

## 原说法

NeurIPS 2025 正式版第 5 页式（7）及下文在拓扑模式中从训练节点选种子，并用训练节点确定最少类别。表 7 另列出 SubCora 语义增强示例的类别统计。

## 动手核对

在旧版 SubChildren 自动模式首轮，类别 23 有 2 个训练节点、1 个验证节点、1 个测试节点。旧版管理器按类别筛选，最多取 30 个，不足就全取。算一算提示会收到几个节点，其中有几个测试节点？再把筛选条件改成仅 Train，对照结果。

## 核对结果

原路径取 4 个，其中测试节点 1 个。加 Train 条件后取 2 个，测试节点 0 个。将测试节点 2993 和 4 的标签互换，保持类别总数不变，提示中的测试节点由 2993 换成了 4。

## 证据边界

复算截取旧版函数，在调用模型前停止。式（8）未限制所有扩散邻居，关键在于直接读取了测试标签。表 7 是另一数据集的案例。现有材料无法确定主表 50 次运行用的版本，也无法量化分数偏差。后续版本已改用训练标签。

## 来源定位

https://proceedings.neurips.cc/paper_files/paper/2025/file/95afdae06ae8d4ef6f82406ca5b4972d-Paper-Conference.pdf 第 5 页式（7）至（8）、表 3、表 7

https://github.com/EnjunDu/GraphMaster/tree/dc27a6e7fc7264f99ff109dd9ba92f1215cbeea0 旧版 src/manager_agent.py 第 184 至 245 行与 data

https://github.com/EnjunDu/GraphMaster/blob/d5b857bf1306579eff102e9ab75809f9dd434f21/src/perception_agent.py 第 91 至 136 行

## 调查记录

由 Codex 辅助查阅、编写脚本并运行，尚待人工复核。附件为本次核查编写的[脚本](evidence/audit.py)及其[输出](evidence/result.txt)，供读者复算。附件不含原始图数据、论文或第三方源码副本。两个附件均为本次核查材料。操作者的亲自核对及利益关系声明待本人补充。

下载并解压[旧版源码](https://codeload.github.com/EnjunDu/GraphMaster/zip/dc27a6e7fc7264f99ff109dd9ba92f1215cbeea0)，保持原换行符。使用 Python 3.12 执行以下命令。

```
python evidence/audit.py /path/to/GraphMaster-dc27a6e7fc7264f99ff109dd9ba92f1215cbeea0
```

脚本校验三个源文件的 SHA-256，仅读取指定行并在内存中运行。用节点字典替代图对象，用真实标签计数替代完整环境报告，省略摘要、社区计算和模型加载。自动选类只用标签计数。截获传给生成函数的提示，未运行语言模型、后处理和分类器。试验随机种子 0 为核查者指定。

- src/main.py 第 84 至 96、230 至 239、278 行。自动模式参数默认为 None。README 另有显式 semantic 示例，不把它当作自动模式。
- src/perception_agent.py 第 128 至 154、178 至 190、205 至 213、229 至 239 行。先把每个节点的标签存入图，统计全图。另一个函数 decide_label_sampling 有训练过滤，但这里的管理器直接读数据文件。
- src/manager_agent.py 第 159 至 207、239 至 245、294 至 329 行。最大与最小类数量之比大于 3 时按最小类抽样，整条记录序列化。src/enhancement_agent.py 第 35 至 45、124、166 行将记录插入提示。SubWikics 目标类 0 在模板选择时为假值，走语义模板，仍插入记录。
- 按训练、验证、测试顺序，SubChildren 的 4 条记录分布为 2、1、1。SubWikics 候选分布为 2、8、30，抽 30 条至少含 20 条测试记录。SubCora 候选分布为 54、18、18，无放回等概率抽 30 条，至少一条测试记录的概率为 1−C(72,30)/C(90,30)，约 99.976%。SubHistory 和 Subarxiv2023 该轮含验证记录、没有逐条测试记录。SubCiteseer 转入语义分支，旧版缺少调用的 sample_high_ppr_nodes，跳过。
- 正式版第 44 页表 7 的 SubCora 标签 0 至 6 计数为 147、208、410、214、110、90、175。合计 1354，等于表 3 的 815+267+272。类别 2 的训练子图有 246 个节点、193 条类内边，加入验证集后为 327、333，加入测试集后为 410、518。只有最后一项同时复现表中的节点数、边数和平均度 2×518/410。该数据与[早期公开文件](https://huggingface.co/datasets/EnjunDu/GraphMaster/blob/21f9de1fe74efaeddffcf5096352ebcf52a5aa11/SubCora.json)的 SHA-256 相同。
- 表 7 只能佐证全图统计。若作者仅为展示生成该表，或主实验另用严格遮蔽的版本，应以当时的运行代码、提示及逐次日志重新判断。新版从建图、计数到知识记录都过滤了非训练标签。验证影响需要同一编码器、划分与种子下，重新生成训练数据并比较屏蔽前后的结果。
- 反向核查还包括 [2025 年 5 月版本](https://github.com/EnjunDu/GraphMaster/blob/f3bccf7ac99f5d409e217b0a8e61f2ec9dc3e5f3/src/perception_agent.py#L509-L510)，其中拓扑采样有训练过滤。12 月路径不能外推至投稿前。公开 [issue 1](https://github.com/EnjunDu/GraphMaster/issues/1) 讨论编码器，未用作标签问题的证明。
