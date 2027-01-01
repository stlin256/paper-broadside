# 支持 · PIR-2026-000107 · TAT-QA 判分复算

## 一句话标题

同一笔亏损，Qwen 写负号得零分，写会计括号得满分

## 一分钟读懂

TAT-QA 用财报考查 AI 的数字理解能力。2019 年，Advanced Energy 境内业务税前亏损 2,059.7 万美元。公开记录里，Qwen 两次都答对了金额和单位，一次用负号，一次用财报的括号。评分器只认后者，甚至给同金额的正数满分。核对这批 288 条回答后，统一识别括号里的千分位逗号，完全匹配数从 92 变成 93。这个差异只适用于这批第三方回答，原论文模型的分数还无法重算。

## 原说法

Zhu 等人在 ACL 2021 论文 TAT-QA 第 4.2 节说明，完全匹配率（EM）与 F1 两项评分都保留数字的正负号。预测值按单位换算后与参考值不同，数值题的 F1 应为零。

## 动手核对

翻到 Advanced Energy 2019 年报附注 5。单位为千美元，境内外税前利润合计 67,194，境外 87,791。用合计减去境外，判断境内是盈是亏。两次回答分别为 -20,597 和 $(20,597)。如果改答正数 20,597，三种写法各应得几分？

## 核对结果

境内为 −20,597 千美元。原评分下，第一次回答的 EM 和 F1 都为 0，第二次都为 1。人工构造的正数也得双满分。只在判断正负时去掉括号数字内的千分位逗号，前两种写法都得满分，正数得零分。

## 证据边界

有些题问减少了多少，回答正的数量可能合理。这道题问税前利润，符号可用合计核实。第三方记录来自 Qwen 的 144 题各两次作答，无法据此重算原论文 TAGOP 的排名或认定作者造假。

## 来源定位

https://aclanthology.org/2021.acl-long.254.pdf 第 3282 页 §4.2
https://www.sec.gov/Archives/edgar/data/927003/000155837020001892/R36.htm 2019 年 Domestic 行
https://github.com/mantzaris/OverseeingManyLLMs/blob/dab30024fc2ff3adc53055aac53c32884b5b436d/artifacts/adaptive_correction_transfer/analysis/initial_answers.csv 第 182、188 行

## 调查记录

### 本次增加了哪些证据

[岸舰导弹原记录](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000107/)已指出测试集第 17 表的符号问题（EVID-000134，[原投稿 #219](https://github.com/stlin256/paper-broadside/pull/219)）。本次另写脚本运行作者的公开评分器，查回三份财报，并从第三方模型的两次原始回答追到逐题评分。研究对象是评分过程，无法从这些证据判断动机。

核查日期为 2026 年 12 月 31 日（美国太平洋时间）。使用 OpenAI Codex（GPT-6）检索、编写脚本、复算和起草。投稿人尚未确认逐项人工复核、利益关系与原创材料许可，暂作草稿。

### 从报表到分数

测试集第 17 张表第 1 题，题号 `8672c940043ce90c4ab20460bcd7d856`，问 2019 年境内税前利润，单位是千美元。原表是 [2019 年 10-K 附注 5](https://www.sec.gov/Archives/edgar/data/927003/000155837020001892/aeis-20191231x10k136eb2.htm)（印刷页 75）。67,194 − 87,791 = −20,597。相同算法对照 2018 年和 2017 年，分别得到正数 22,325 和 29,088，与表内一致。

| 输入（千美元） | 性质 | 原 EM / F1 | 对照 EM / F1 |
| --- | --- | --- | --- |
| `-20,597` | Qwen 第一次 | 0 / 0 | 1 / 1 |
| `$(20,597)` | Qwen 第二次，也是参考答案 | 1 / 1 | 1 / 1 |
| `20,597` | 人工反号对照 | 1 / 1 | 0 / 0 |
| `$(20597)` | 人工去逗号对照 | 0 / 0 | 1 / 1 |
| `$(20,598)` | 人工改金额对照 | 0 / 0 | 0 / 0 |

两次真实回答均来自 Qwen2.5-7B-Instruct 的已存档输出。两次均引用了境内项目和对应年份的单元格。原始请求要求保留单位，未要求逐字符复制格式。核对了两次调用的标识、请求摘要、原始回复、处理后的答案和 CSV 分数。没有重新请求模型。

- [第一次回复](https://github.com/mantzaris/OverseeingManyLLMs/blob/dab30024fc2ff3adc53055aac53c32884b5b436d/artifacts/adaptive_correction_transfer/raw/evaluation_c15_r0_q00_initial.json)与[第二次回复](https://github.com/mantzaris/OverseeingManyLLMs/blob/dab30024fc2ff3adc53055aac53c32884b5b436d/artifacts/adaptive_correction_transfer/raw/evaluation_c15_r1_q00_initial.json)的种子分别为 862500 和 862510。
- [第三方实验说明](https://github.com/mantzaris/OverseeingManyLLMs/blob/dab30024fc2ff3adc53055aac53c32884b5b436d/research/adaptive_correction_transfer/REPORT.md)记载了样本选取方式。这里只重算初始回答。后续核查和修正策略的效果不在本次实验内。

### 哪一行改变了结果

固定 [TAT-QA 代码版本 870accc](https://github.com/NExTplusplus/TAT-QA/tree/870accc41953dcde885aabeb963d94aabdc0fbc3)。[评分入口](https://github.com/NExTplusplus/TAT-QA/blob/870accc41953dcde885aabeb963d94aabdc0fbc3/tatqa_eval.py#L8-L20)将预测和单位传给评分器。[金额换算](https://github.com/NExTplusplus/TAT-QA/blob/870accc41953dcde885aabeb963d94aabdc0fbc3/tatqa_metric.py#L145-L172)作用于[答案和参考值两侧](https://github.com/NExTplusplus/TAT-QA/blob/870accc41953dcde885aabeb963d94aabdc0fbc3/tatqa_metric.py#L261-L275)。

[数字工具](https://github.com/NExTplusplus/TAT-QA/blob/870accc41953dcde885aabeb963d94aabdc0fbc3/tatqa_utils.py#L20-L96)先清除逗号和括号等字符以提取数值，再对原始字符串单独判断正负。第 62 行只接受括号内的数字、小数点和空白，所以遇到逗号，判负步骤失败。参考值变成正 20,597。原样复制时两侧同时读错，仍然匹配。作者提供的无逗号括号测试可以通过，无法覆盖这一情况。

对照实验只在判负这一步，将标准三位分组的括号数字内的逗号移除，参考答案与预测接受同一处理。其余逻辑保持原样。若原实现能同时接受两种负数、拒绝正数，或年报合计不能确定方向，质疑就不成立。实测排除了这两种解释。错单位、错金额以及同表正常正数对照的分数均保持不变。

### 有多大影响

| 输入 | 原 EM | 对照 EM | 原平均 F1 | 对照平均 F1 |
| --- | ---: | ---: | ---: | ---: |
| 第三方初始回答，288 条 | 92/288（31.94%） | 93/288（32.29%） | 37.89% | 38.24% |
| 作者开发集示例，1,668 条 | 766/1,668（45.92%） | 765/1,668（45.86%） | 58.88% | 58.82% |

第三方记录含 24 张表、144 个不同题号，每题两个初始回答。原评分器逐条得到的 EM、F1 均与存档相同。唯一变化是税前利润题第一次回答由 0 变 1。EM 提高 0.3472 个百分点。这批题按实验条件筛选过，不能用它估计整个测试集的错误率。

[官方说明](https://nextplusplus.github.io/TAT-QA/)把另一份预测称为开发集示例。其唯一变化是开发集第 275 表第 3 题。问 2019 年有多少未归属股份被没收，参考值为 12,632，回答照抄了括号。核对[股数变动表](https://www.sec.gov/Archives/edgar/data/1158324/000110465920026777/R63.htm)，1,187,586 + 473,550 − 365,223 − 12,632 = 1,283,281。括号表示持股余额扣减，而题目问数量，答正数有道理。机械统一格式后此题丢分，不能据此断言评分一定更准确。

### 还有哪些题可用财务关系验证

遍历 1,668 道开发题和 1,663 道测试题，只选参考答案中至少一整段是带标准千分位逗号的括号数字（可带货币符号）。得到开发集 5 题、测试集 8 题。对这 13 题分别构造四种格式，原样复制和去掉括号时全部双满分，改为显式负号和只去逗号时全部双零。这里只数实际存在的参考答案格式，与原记录从其他数值构造测试的口径不同。52 次格式试验不能当作 52 次模型作答。

为了排除“问的是绝对数量”的解释，从这 13 题里另挑了两道可以用财务关系验证符号的损益题。和第 17 表一样，人工改答相反的正数时，公开评分器仍给双满分。

| 测试集表序号（从 1 起） | 交叉验证 | 原始凭据 |
| --- | --- | --- |
| 170，2019 年净损益 | −52,982 ÷ 47,836 ≈ −1.11，和基本每股亏损一致 | [SEC 附注 17](https://www.sec.gov/Archives/edgar/data/926282/000156459020006425/R25.htm) |
| 257，2018 年未实现持有损益 | 投资净损益减已实现收益再减股息利息，即 −867 − 10 − 635 = −1,512 千美元 | [SEC 投资损益明细](https://www.sec.gov/Archives/edgar/data/1010612/000156459020007363/R99.htm) |

其余十题未逐一裁定经济含义。未获得原论文表 3 的逐题预测和历史评分环境，无法确认论文当年的分数变化。未找到针对该题的作者更正。项目原案及本次复核共用 TAT-QA 数据和评分代码，新增的模型作答来自另一个公开项目。

### 复现与材料

[复算脚本](evidence/reproduce.py)只读取本地的两个项目副本。请分别取 [TAT-QA 870accc](https://github.com/NExTplusplus/TAT-QA/tree/870accc41953dcde885aabeb963d94aabdc0fbc3) 和 [OverseeingManyLLMs dab3002](https://github.com/mantzaris/OverseeingManyLLMs/tree/dab30024fc2ff3adc53055aac53c32884b5b436d) 的固定版本。进入本文所在目录，按下列顺序传入两个仓库的根目录和一个新的输出目录。

```bash
python3 evidence/reproduce.py /path/to/TAT-QA /path/to/OverseeingManyLLMs results
```

运行环境为 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0、pandas 2.2.3。脚本按[来源清单](evidence/sources.json)核对上游文件的 Git 对象标识，随后在内存中切换判负函数，导出五份 CSV。只对已存档的回答评分，无需模型调用。上游代码在 Python 3.12 下提示正则表达式转义警告，不影响本次运行结果。

- [汇总](evidence/summary.csv)和[两条分数变化记录](evidence/changed.csv)来自逐条复算。完整逐条分数由脚本写入 rescored.csv。
- [正反对照](evidence/controls.csv)与[格式实验](evidence/format_probes.csv)记录人为构造的输入及双侧判分结果。答题形式取自 Fengbin Zhu 等人的 [TAT-QA 数据](https://github.com/NExTplusplus/TAT-QA/tree/870accc41953dcde885aabeb963d94aabdc0fbc3/dataset_raw)，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 标注来源并作格式变换。
- 本次附自写复算代码、公开文件定位与派生 CSV。第三方模型日志、数据集、财报及评分代码均保留原链接和原许可，不随稿分发。原论文 TAGOP 逐题预测仍未取得，建议将材料作为已有记录的支持证据，保留原问题待查。
