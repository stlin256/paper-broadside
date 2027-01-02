# 新主张 · FinMME 两道例题单独重算，论文公式约 0.382，公开程序得 0.25

## 一句话标题

FinMME 两道例题单独重算，论文公式约 0.382，公开程序得 0.25

## 一分钟读懂

FinMME 想测 AI 能不能看懂金融图表，也想惩罚它把错误选项一起选上。论文图 11 有道四个选项的看图多选题，答案是 B、C，GPT-4o 还多选了 A。按论文公式，选对两项再扣掉多选的部分，还能得 1/6 分。作者在发表前公开的程序要求答案完全相同，这题得零。把图 11 和图 12 的两份作答单独当成一份小考卷，按论文重算总分约 0.382，实际跑公开程序得到 0.25。照着两份说明会得到不同分数，整套评测受多大影响还不知道。

## 原说法

论文第 4 节定义了总分 FinScore。多选题先算“选对数÷全部选项数”，再减“错选数÷选中数”，最低记零。把各领域平均分再平均，最后乘以“1 减去各题错选比例的平均值”。这里只用附录的两道多选题，每题有四个选项。它们分在同一领域或各占一个领域，算出的均分相同。

## 动手核对

照图 11 和图 12 抄下答案。第一题应选 BC，模型选 ABC。第二题应选 ACD，模型也选 ACD。第一题先算 2/4−1/3，第二题算 3/4−0。把这两分平均，再乘以 1−(1/3＋0)/2。再试公开程序的办法，答全且没错才得 1 分，其他得零。这两题都是多选，程序还会乘以多选题答对的比例。两题有几题全对？把答对比例乘以自身。

## 核对结果

论文两题得 1/6 和 3/4，平均是 11/24，再乘 5/6，得到 55/144，约 0.382。实测代码两题得 0 和 1，平均是 1/2。它把整题答错的比例当作惩罚，这里又乘 1/2，得到 0.25。两道题的给分和最后的扣分办法都不同。

## 证据边界

两道题的选择来自论文，合成小考卷是本次核查设计的。只回放答案，没有重新调用模型。公开脚本可能是简化版，也可能论文对分母描述有误。没拿到主表完整作答或生成主表的内部程序，无法据此修正全榜、判断名次或推断动机。

## 来源定位

https://aclanthology.org/2025.acl-long.1426.pdf#page=6 ACL 2025 第 29470 页式 (1)–(4)，第 29483–29484 页图 11、12
https://github.com/luo-junyu/FinMME/blob/bc37fdf6c85f747bc999a46cc86d93b4b0e14352/eval.py#L52-L177 2025-06-19 判题与汇总
https://huggingface.co/datasets/luojunyu/FinMME/tree/b1f61f299ef8b8aa64eec08ca82ed177ce64edec 2025-05-29 的 train，ID 10481、5451

## 调查记录

### 核查对象

在同一批多选答案上，[ACL 正式版 §4.1–4.3 的四个公式](https://aclanthology.org/2025.acl-long.1426.pdf#page=6)和作者随论文链接公开的程序，能否算出相同的 FinScore？若只是显示精度、答案格式、分组差异，或后续汇总抵消了单题差异，就不能据此认定两种办法给出不同总分。

按附录 F 的题型选题。图 8 到图 17 共十个例子，其中标为多选的共两题，全部纳入。人工查看原 PDF 的标准答案、选项数和 GPT-4o 的选择。保留原答案字母，按代码提示加上 Answer 前缀与逗号。模型解释和图上的对勾、叉号都不用来倒推分数。

| 来源 | 核对什么 | 选项数 | 题目答案 | 图示作答 | 2025-05-29 第二版数据 ID |
| --- | --- | ---: | --- | --- | ---: |
| [图 11，第 29483 页](https://aclanthology.org/2025.acl-long.1426.pdf#page=19) | 从图中识别哪些指标给出卖出信号 | 4 | BC | ABC | 10481 |
| [图 12，第 29484 页](https://aclanthology.org/2025.acl-long.1426.pdf#page=20) | 找出哪些机构属于图中指定主题 | 4 | ACD | ACD | 5451 |

在[首次上传](https://huggingface.co/datasets/luojunyu/FinMME/tree/342a2364b0e8987fe7348766c29738c8cf68f722)和[第二次上传](https://huggingface.co/datasets/luojunyu/FinMME/tree/b1f61f299ef8b8aa64eec08ca82ed177ce64edec)中核对了题干、选项和答案。两个版本都有 11,099 条。首次的两个 ID 分别为 24 和 1124，改版后编号变过。实读的是公开 Parquet 中的非图像字段。模型选择取自正式论文附录，数据表没有提供全部模型作答。两题单独组成测试集是本次核查的安排，论文没有给出这份小考卷的汇总成绩。

### 手算和独立程序复算

记 c 为选对的个数，n 为可选项总数，i 为错选个数，s 为选中的个数。按式 (1) 的文字定义，单题给 max(0, c/n−i/s)。这里只处理 s 大于零的题。

1. 第一题选 3 个，其中 2 个对、1 个错。原始分为 2/4−1/3=1/6。第二题的 3 个正确选项都选到了，原始分为 3/4。按此定义，即使全对也未必是 1 分。
2. 式 (2) 先按领域取均值，再对领域等权平均。这两题若属于同一领域，分数为 (1/6＋3/4)/2=11/24。若每题各属一个领域，仍是 11/24。这里不需要指定真实领域。
3. 式 (3) 对每题的错选占比求平均，惩罚率为 (1/3＋0)/2=1/6。式 (4) 的总分是 (11/24)×(1−1/6)=55/144≈0.38194。用分数精确计算，只在最后显示近似值。

### 发表前公开的程序实际算了什么

对照 [5 月 30 日的判题函数](https://github.com/luo-junyu/FinMME/blob/a43d051d933e8fd7aa1a3a34d37c7804e6461b0e/eval.py#L52-L68)和 [6 月 19 日加入汇总后的版本](https://github.com/luo-junyu/FinMME/commit/702cb3a1a9a087f10068c77c367562221e43f994)。后者与同日更新 README 的 bc37fdf 版本评分文件一致。两版判题已在会议发表前公开。6 月版晚于预印本。没有证据证明哪一个脚本用于论文原始实验。

按 [README L40–51](https://github.com/luo-junyu/FinMME/blob/bc37fdf6c85f747bc999a46cc86d93b4b0e14352/README.md#L40-L51) 的完整评测命令静态追踪到 [eval.py L180–244](https://github.com/luo-junyu/FinMME/blob/bc37fdf6c85f747bc999a46cc86d93b4b0e14352/eval.py#L180-L244)。默认使用 train 划分。以下路径用两题实际执行。

- [L43–68](https://github.com/luo-junyu/FinMME/blob/bc37fdf6c85f747bc999a46cc86d93b4b0e14352/eval.py#L43-L68) 提取 Answer 后的选项字母，比较两个集合是否完全相同。输入 `Answer: A,B,C` 和 `Answer: A,C,D`，与各自答案比较后得到假、真。换成不带逗号的连续字母，结果相同。
- [L105–137](https://github.com/luo-junyu/FinMME/blob/bc37fdf6c85f747bc999a46cc86d93b4b0e14352/eval.py#L105-L137) 把这两个判断记在 correct_or_not。L225–230 先输出整题正确率 50.00%，并把同一张表送给 [L160–177](https://github.com/luo-junyu/FinMME/blob/bc37fdf6c85f747bc999a46cc86d93b4b0e14352/eval.py#L160-L177) 的 calculate_finscore。这样可以排除“严格判对只影响另一个正确率指标”这一解释。
- 汇总时按领域平均两个真假值，得到 0.5。程序只在多选且答案字符串长度大于 1 的行里，统计整题未完全答对的比例。两题都符合条件，一题没全对，惩罚率为 0.5。程序实际打印 `FinScore: 0.25`。和式 (4) 的差约 0.132，远大于两位小数的显示误差。这个例子里用答对比例乘自身，不能推广到有别的题型或分组的完整题库。

### 最小对照和反证

| 检查 | 按公式或改动后的预期 | 程序实测或判读 |
| --- | --- | --- |
| 自拟正常对照。四个选项，标准 BC 答 AD，另题标准 ABCD 答 ABCD | 两题都是极端情形，原始分 0、1，惩罚率 1/2，总分 0.25 | 同样输出 0.25 |
| 只将图 11 的回答改成 B，图 12 不动 | 漏选 C，没有选错，惩罚率为零，算得 0.5 | 仍有一题不全对，仍输出 0.25 |
| 两题使用同一默认空领域，或分别给两个不同领域 | 均值应不变 | 两次都打印 0.25 |
| 假定式 (1) 的 n 实指正确选项数 | 两题变为 2/3 和 1，式 (4) 得 25/36 | 即使这样理解，仍无法还原 0.25 |

再枚举每题 4 个选项的 15 种非空选择，字母按序不重复。把代码真、假分别记 1、0。图 11 的单题分在 5 种选择上不同，图 12 在 11 种上不同。两版判题函数结果一致。枚举是检查规则的人工输入，不能把 16/30 当成真实模型出错率。

### 实测范围与复核方法

实测 Windows、Python 3.12.14、NumPy 2.3.5、pandas 3.0.1、openpyxl 3.1.5。按固定版本下载 [5 月文件](https://raw.githubusercontent.com/luo-junyu/FinMME/a43d051d933e8fd7aa1a3a34d37c7804e6461b0e/eval.py)和 [6 月文件](https://raw.githubusercontent.com/luo-junyu/FinMME/bc37fdf6c85f747bc999a46cc86d93b4b0e14352/eval.py)，分别保存为 may.py、june.py，保留原始字节。脚本先核对 SHA-256，再从语法树加载所需的原函数。脚本内只有题号和答题字母，测试时以编号替代题干，选项用 A 到 D 占位。评分函数不读取具体题干、选项内容或图像。

```sh
python -m pip install numpy==2.3.5 pandas==3.0.1 openpyxl==3.1.5
python replay.py --may may.py --june june.py --out rerun.json
```

数据迭代器和模型请求被替换成两条固定输入，使用串行执行代替多进程。没有调用付费服务。5 月版调用原判题函数，6 月版进入原 main、逐题处理、写入临时 Excel、汇总和输出。命令行解析、取图、实际推理、缓存续跑都没测试。

[数据集讨论 #3](https://huggingface.co/datasets/luojunyu/FinMME/discussions/3) 已有人询问领域标签，维护者在 2025-08-17 表示将补充。所查版本没有 knowledge_domain 字段。6 月版在新跑时用空字符串作默认组。另有[公开评测目录](https://www.ml4trading.io/agent-lab/evaluation/finmme/)描述完全匹配和字段缺失。这里补的是把论文图示作答送入原函数，并按正文算到最后一项。

公开程序可能是简化工具，内部实验可能用了另一套实现。要判断论文表 3 的 FinScore 哪些数值受影响，需要同版本逐题作答、领域映射、空答等处理和生成表格的代码。此处不把两题差值外推到全表，不评判标注内容，也不推断任何人的意图。

### 版本、查重和公开范围

核查于 2027-01-01（UTC+8）完成。Luo 等，[FinMME: Benchmark Dataset for Financial Multi-Modal Reasoning Evaluation](https://aclanthology.org/2025.acl-long.1426/)，ACL 2025 长文，页码 29465–29489，[DOI](https://doi.org/10.18653/v1/2025.acl-long.1426)。以会议正式 PDF 为准，并核对 [2025-05-30 预印本 v1](https://arxiv.org/abs/2505.24714v1)。正式版增加了附录 F。核查了公开版本、勘误检索、[代码讨论](https://github.com/luo-junyu/FinMME/issues)和[数据讨论](https://huggingface.co/datasets/luojunyu/FinMME/discussions)。未找到能解释本项差异的正式更正或完整逐题作答，检索可能有遗漏。

按题名、FinMME、FinScore、ACL 编号和预印本号，在 [登记库](https://stlin256.github.io/paper-broadside/registry.json) 的 227 个案件、257 条证据及 [210 个开放 PR](https://github.com/stlin256/paper-broadside/pulls) 的标题和正文中未找到同一问题。论文和作者公开材料是共同来源。OpenAI Codex（GPT-6）参与抽选、查阅、推导、脚本、运行、制卡和写作自查。多次计算属于同一次 AI 辅助调查。本人核对、授权和利益关系以投稿人的 PR 记录为准。

只提交本稿及下列原创附件。论文、上游代码和数据只作链接与必要的事实引用，第三方权利及许可不作变更。拟将有权提供的原创代码、文字按 [MITNC-1.0](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 授权，原创结果数据按 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 授权。

- [replay.py](evidence/replay.py) 为本次编写的两题回放、独立公式复算和选择枚举脚本。
- [replay.json](evidence/replay.json) 为本地实测输出，含输入标识、版本摘要、原程序输出和对照结果。未附论文截图、原题、第三方程序或模型的整段回答。

