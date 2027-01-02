# 新主张 · https://arxiv.org/abs/1904.06690v2

## 一句话标题

BERT4Rec 的 Python 3 评测把交互过的物品抽进了负样本

## 一分钟读懂

推荐系统要从 101 个候选里找出用户下一次选择的物品。论文要求其余 100 个都来自用户从未交互过的物品。在 Python 3 下运行作者的评测函数，电影数据的 604,000 个干扰项里有 28,675 个来自用户的既往记录，涉及 1,516 人。原因是模型只能看最近一段历史，代码原想补查更早的记录，却没真正遍历。让它查完整段历史后，误抽降为零。旧版 Python 行为不同，不能由此反推原论文成绩。

## 原说法

论文第 4.2 节说，每人留出最后一个物品作为目标，再按热门程度抽 100 个本人从未交互过的物品。第 4.3 节规定电影数据最多输入 200 项。评测函数另有一份完整历史，理论上能把窗口以外的旧物品也排除。

## 动手核对

一条真实电影序列有 202 项，最后一项是目标。输入只取末尾 200 项，并用一个占位符盖住目标。前面有几项旧物品不在输入中？假如 100 个干扰项中抽中了其中 1 件，它符合论文要求吗？再用 28,675 除以 604,000 算全量误抽比例。

## 核对结果

前 2 项在窗口外。这条序列中确有 1 项被抽回，全量约占 4.75%。采用第一种测试顺序时，1,578 条长序列中有 1,516 条受影响，4,462 条未截断序列中为零。让同一函数完整遍历历史后，两组均降至或保持零。

## 证据边界

这是原评测函数在 Python 3 下的实测。旧数据生成入口有 Python 2 语法，旧版会立即执行遍历。这里用已发布的完整序列单独构造评测输入，未还原当年环境、训练权重或原始题序。不能把 4.75% 当作准确率损失。

## 来源定位

https://arxiv.org/abs/1904.06690v2 2019 年 8 月 21 日版，第 5 页表 1、第 6 页第 4.2 和 4.3 节

https://github.com/FeiSun/BERT4Rec/blob/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/run.py#L176-L211 原始候选过滤、抽样与排名

https://github.com/FeiSun/BERT4Rec/blob/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/gen_data_fin.py#L232-L238 测试窗口截取

## 调查记录

### 区分输入窗口与候选过滤集合

[CIKM 2019 论文](https://doi.org/10.1145/3357384.3357895)的核对位置按 [arXiv v2 第 6 页](https://arxiv.org/pdf/1904.06690v2#page=6) 标示。论文按用户留出最后一项做下一物品预测，希望负样本从未交互的物品中按热门程度抽出。该条件针对候选资格，和模型最多能读多长的序列是两件事。PDF 的 SHA-256 为 `1e673114bbfa757a949f884c545e9548c4faa37e2cd70e6933eede8198ec4fb9`。

可推翻的预期是，只要抽样前确实补入全部历史，候选中的 100 个负样本与该用户之前的交互集合应当没有交集。若只有短历史也出现问题，或实际抽到的只是重复目标、填充符或窗口内的物品，就不能归因于未查窗口以外的记录。

### 固定版本与实际执行范围

[项目仓库](https://github.com/FeiSun/BERT4Rec/blob/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/README.md#L4-L18)固定在 `615eaf2004abecda487a38d5b0c72f3dcfcae5b3`。本次只用作者发布的两个完整处理后文件，保留行序。用户数和不同物品数与论文表 1 相符。

| 数据与命令 | 交互行 | 用户 | 物品 | 窗口宽度 | 含目标的序列长于窗口 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [MovieLens-1M](https://github.com/FeiSun/BERT4Rec/blob/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/data/ml-1m.txt) · [启动脚本](https://github.com/FeiSun/BERT4Rec/blob/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/run_ml-1m.sh) | 999,611 | 6,040 | 3,416 | 200 | 1,578 |
| [Beauty](https://github.com/FeiSun/BERT4Rec/blob/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/data/beauty.txt) · [启动脚本](https://github.com/FeiSun/BERT4Rec/blob/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/run_beauty.sh) | 353,962 | 40,226 | 54,542 | 50 | 244 |

先执行原 [data_partition](https://github.com/FeiSun/BERT4Rec/blob/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/util.py#L9-L42)。按[数据生成入口](https://github.com/FeiSun/BERT4Rec/blob/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/gen_data_fin.py#L544-L564)把倒数第二项放回历史，拼回最后一项形成完整测试序列。用原 [FreqVocab](https://github.com/FeiSun/BERT4Rec/blob/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/vocab.py#L12-L47) 得到词表与物品频次。再执行原 `create_training_instances` 的 `force_last=True` 路径、测试实例构造函数与[末项遮盖函数](https://github.com/FeiSun/BERT4Rec/blob/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/gen_data_fin.py#L396-L413)。因此电影数据的 200 个输入位置中至多有 199 个未遮盖的历史位置。这里所谓交互是文件中的一次记录，不推断用户是否喜欢或看完影片。

原始 `run.py` 能在 Python 3 解析。[EvalHooks.begin](https://github.com/FeiSun/BERT4Rec/blob/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/run.py#L127-L159) 设定 NumPy 种子 12345，按词表计数计算概率。[after_run](https://github.com/FeiSun/BERT4Rec/blob/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/run.py#L176-L229) 排除输入中可见的物品、0 和真实目标，再尝试加入历史。它把添加操作交给 `map`，但没有遍历返回对象。[Python 3 迁移说明](https://docs.python.org/3/whatsnew/3.0.html#views-and-iterators-instead-of-lists)解释了依赖此类副作用的区别。默认分支分轮按流行度无放回抽样，过滤以后保留 100 个不同候选。

本稿对两个评测方法实际执行原函数体。以已构造的内存对象替代文件反序列化，给未使用的 TensorFlow 基类、日志与回调结果提供轻量接口。按[原序列化逻辑](https://github.com/FeiSun/BERT4Rec/blob/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/gen_data_fin.py#L132-L175)对输入及目标补零。用数组索引记录器读取评分器真正选中的候选，不重写抽样循环或替换随机函数。所有候选均逐人检查，包括目标排除、负样本去重、窗口内物品排除及与更早记录的交集。

### 两套顺序的全量实测

主实验用新建的 `random.Random(12345)` 调用测试样本构造函数，保留其洗牌结果。原始命令会先生成训练样本，随机状态可能已经推进。这里没有复原那一份测试顺序。另将同一批实例按数值编号升序重跑，检查顺序依赖。每种顺序均重新运行原初始化，分别比较默认 Python 3 语义和强制遍历 `map` 返回对象的诊断对照。

| 数据与顺序 | 负样本总数 | 来自本人更早历史 | 受影响用户 | 短序列受影响用户 | 强制遍历后误抽 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 电影，测试函数洗牌 | 604,000 | 28,675 | 1,516 | 0 | 0 |
| 电影，升序 | 604,000 | 28,810 | 1,510 | 0 | 0 |
| Beauty，测试函数洗牌 | 4,022,600 | 98 | 66 | 0 | 0 |
| Beauty，升序 | 4,022,600 | 89 | 62 | 0 | 0 |

所有误抽都能在窗口之前的记录中找到。电影主实验中，出现误抽的最短序列共有 202 项，其中被截掉的 2 项里有 1 项进入负样本。同一人的 100 个负样本中，最多有 81 个来自已交互物品。Beauty 的长序列更少，误抽远少于电影数据。两项对照中，没有一个原始目标本身被重复抽为负样本。

### 能否影响计分

为检验候选更换能否传到排名，给所有用户提供相同的诊断打分。按两份数据各自不含最后目标的交互计数降序，同次数时物品数值编号较小者在前。实际运行原始排名与前十命中代码，并逐人用分数严格高于目标的物品个数复核名次。该探针只供对照，未运行 BERT4Rec 网络。

在电影主顺序下，前十命中数从 765 变为 825，逐人命中状态改变 248 次。Beauty 主顺序从 2,622 变为 2,632，升序却从 2,634 变为 2,603。过滤改变后每人所需的抽样轮数可能不同，后续用户收到的随机序列也可能改变。因此这些变化包括后续随机流的连带影响，不能逐一归因于某个负样本，也没有一致的分数变化方向。

### 版本、反面证据与已知记录

README 列出 Python 2.7+ 和 TensorFlow 1.12。[数据生成命令的入口](https://github.com/FeiSun/BERT4Rec/blob/615eaf2004abecda487a38d5b0c72f3dcfcae5b3/gen_data_fin.py#L498-L521) 含 Python 2 的打印语句，训练分支还向 `range` 结果追加元素。不能把原始整条命令当成未经改动就能在 Python 3 上运行的流程。本次只抽出该文件入口之前语法兼容的测试构造函数。Python 2 的 `map` 会立即执行，这能排除同一原因。强制遍历只模拟这个差别，没有运行 Python 2。论文原始环境若采用立即执行语义，这个问题就不一定存在。结论只适用于复用原评测代码的 Python 3 路径。

截至 2026 年 12 月 31 日，按题名、编号和候选机制查了登记库、历史投稿及原项目公开议题。上游 [#12](https://github.com/FeiSun/BERT4Rec/issues/12) 提出的是训练数据是否包含测试数据。本稿只核查测试候选中过去交互物品的资格。本站 [#398](https://github.com/stlin256/paper-broadside/pull/398) 针对另一模型 SASRec 的目标与验证项。本次两套数据均明确排除了真实目标本身。没有发现本项已登记，不主张全球首报。

### 复算与材料

从稿件所在目录执行。核查环境为 Python 3.12.12 与 NumPy 1.26.4。程序使用固定文件、命令中的窗口和批量参数，重新运行两份完整输入及两种对照。种子与版本都会影响具体计数。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install numpy==1.26.4
.venv/bin/python evidence/audit.py --cache .bert4rec-cache --out recomputed.json
cmp recomputed.json evidence/results.json
```

[程序](evidence/audit.py)和[汇总](evidence/results.json)只含原创分析、校验值、计数和无标识的样本长度，不附任何用户编号、交互历史、模型文件或第三方源码。第三方数据与代码按原有条件使用。OpenAI Codex（GPT-6）完成核查、实跑、分析、撰稿与自查，不作独立第三方复核。利益关系待投稿人声明。原创代码和文档采用 MITNC-1.0，原创统计采用 CC BY 4.0。
