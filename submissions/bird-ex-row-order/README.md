# 新主张 · BIRD（NeurIPS 2023）执行准确率与结果行序

## 一句话标题

BIRD 第 824 题：名单要按字母排，为什么倒着排也得 1 分？

## 一分钟读懂

BIRD 测的是模型能不能把人的问题写成数据库查询。公开开发题 824 要一份按字母排好的英雄名单。名字的首字母各不相同：C、R、T。把这三个名字倒过来交，谁也没漏，却没有按要求排序。我们在真实数据库上试了三人名单的全部六种排法，公开评分器全判对。看它有没有查对人，这个分数有用；看它有没有排对，这一题的分数不够。六种排法是人为对照，不是六个模型的答案。

## 原说法

BIRD 论文第 5 节把执行准确率（EX）定义为：模型查询和参考查询的执行结果相同的题数，占总题数的比例。公式把结果称作集合，没有承诺逐行比顺序。2025 年修订版公开开发题 824 的题面则明确要求按字母排序。

## 动手核对

假设你收到三张名单，只看名字首字母：甲 C→R→T，乙 T→R→C，丙 C→R。先圈出既不漏人又按字母排序的名单；再把三张各自按字母重排，和甲比较。两次分别圈出了谁？再点「揭晓结果」。

## 核对结果

按题意只有甲正确；只比有哪些人，甲和乙都正确。实际运行 BIRD 的 2023 年评分函数，甲、乙、丙分别得 1、1、0 分。穷举同三人的六种顺序，6/6 得 1 分，只有 1/6 符合题意。这是同一题的六次对照，不是六道题。

## 证据边界

题目不要求顺序时，忽略行序是合理的。本例证明公开 EX 评分器不能区分这道排序题的正序和倒序。倒序是人为构造，不是观察到的模型错误；不能据此估计论文总分、隐藏测试集或排行榜受了多少影响。

## 来源定位

https://proceedings.neurips.cc/paper_files/paper/2023/file/83fc8fab1710363050bbd1d4b8cc0021-Paper-Datasets_and_Benchmarks.pdf NeurIPS 2023，第 6 页式 (2)–(3)。
https://github.com/AlibabaResearch/DAMO-ConvAI/blob/dec31ae335d7a5168ee17d5cc40c105e0da66d4e/bird/llm/src/evaluation.py#L17-L28 评分函数。
https://huggingface.co/datasets/birdsql/bird_sql_dev_20251106 版本 3c11fb1，question_id=824。

## 调查记录

### 核查对象和判据

Li 等人的 *Can LLM Already Serve as A Database Interface? A BIg Bench for Large-Scale Database Grounded Text-to-SQLs*，以 NeurIPS 2023 正式论文为准。第 5 节式 (2)–(3) 比较执行结果；[同年项目说明的 Execution (EX) Evaluation](https://github.com/AlibabaResearch/DAMO-ConvAI/tree/dec31ae335d7a5168ee17d5cc40c105e0da66d4e/bird#evaluation) 指向 `bird/llm/src/evaluation.py`。该文件第 17–28 行分别执行两条查询，取出全部结果行，再转成 Python `set` 比较。这一步保留成员，不保留谁排第一。本稿不以“实现违反论文公式”为主张；要检验的是：**这条公式在明确要求排序的问题上，能否区分排对和排错？**

选用 `birdsql` 在 2025-11-06 修订的公开开发集，而不是把新版标注当作 2023 年实验现场。核对 `superhero` 库的题面，选择 `question_id=824`：它明确要求按字母列名，参考查询也在最外层按名字排序。实际返回三行，名字首字母分别为 C、R、T，无同名或首字母并列。按完整姓名逐行比较，和按首字母比较，在这道题上给出相同的判断。不逐项公开题库、SQL 原文或数据库。

### 实跑结果与对照

在同一份 SQLite 数据库上运行参考查询、只加 `DESC` 的倒序查询、只加 `LIMIT 2` 的漏人查询。另在不改变成员的前提下，给三行指定六种先后次序。每个候选都交给作者的 `execute_sql` 与同一参考查询比对，不是抄写 `set` 公式估分。另行记录完整结果行是否与参考逐行相同。

| 输入 | 实际首字母 | 逐行相同 | 作者函数 EX |
|---|---|---:|---:|
| 参考查询 | C、R、T | 是 | 1 |
| 只把排序改为降序 | T、R、C | 否 | 1 |
| 漏掉最后一人 | C、R | 否 | 0 |
| 同三人全部排列 | 各一种，共六种 | 1/6 | 6/6 |

**反过来查真实预测。** 从同一 2023 提交的两份已发布开发集预测各取键 `824`；都查询同库、同类能力、同一名字字段，也都显式升序。在本稿固定的数据库与参考下，`turbo_output` 返回空表，得 0；`turbo_output_kg` 返回正确的 C、R、T，得 1。这两份档案都不是“模型答反仍得分”的实例。本次没有重新调用模型，也没有重算任何模型的整套成绩。

### 怎样重做

把以下五份公开输入放在同一个目录（括号内为本地文件名）。附件脚本先核对每个文件的 SHA-256，再导入固定版本的作者函数。无须模型、密钥或网络服务。

1. [BIRD 团队的修订开发题 JSON](https://huggingface.co/datasets/birdsql/bird_sql_dev_20251106/resolve/3c11fb193e5439b338e23677fa0aae11e8b85db9/data/dev_20251106-00000-of-00001.json)（`dev.json`；只取 ID 824）。
2. [公开数据库镜像](https://huggingface.co/datasets/target-benchmark/bird-corpus/resolve/0015d9be3187199ed45c2fc291c41dd5f2d335b2/validation_database/superhero/superhero.sqlite)（`superhero.sqlite`；此处用的是第三方固定快照，不将它计为独立证据）。
3. [作者评分器原文件](https://raw.githubusercontent.com/AlibabaResearch/DAMO-ConvAI/dec31ae335d7a5168ee17d5cc40c105e0da66d4e/bird/llm/src/evaluation.py)（`evaluation.py`；导入后运行单题记分函数，不运行并行评测入口）。
4. [作者公开预测，无外部知识版](https://raw.githubusercontent.com/AlibabaResearch/DAMO-ConvAI/dec31ae335d7a5168ee17d5cc40c105e0da66d4e/bird/llm/exp_result/turbo_output/predict_dev.json)（`turbo_dev.json`）。
5. [作者公开预测，带外部知识版](https://raw.githubusercontent.com/AlibabaResearch/DAMO-ConvAI/dec31ae335d7a5168ee17d5cc40c105e0da66d4e/bird/llm/exp_result/turbo_output_kg/predict_dev.json)（`turbo_kg_dev.json`）。

本次环境：Python 3.14.6，SQLite 3.53.4。安装作者脚本导入时需要的 `func-timeout==4.3.5`，在本文目录运行 `python evidence/replay.py /path/to/inputs`；应逐行得到 [result.tsv](evidence/result.tsv)。第四列是作者函数的得分；第三列是本稿的有序对照。脚本判断完整名字和结果行，仅展示首字母。

### 找过的反证、后续版本和适用限度

- 不是所有题都应逐行比较：没要求顺序时，数据库以另一种顺序列出相同成员并不损害答案；排序键有并列时，简单照抄参考行序也可能误判。本题明确要求字母序，三个不同首字母消除了这一歧义。
- 检查了后续 [BIRD Mini-Dev EX 代码第 18–22 行](https://github.com/bird-bench/mini_dev/blob/1c49a375e76c471e218564da3f4617513d33e371/evaluation/evaluation_ex.py#L18-L22)，其中同样比较集合。这里只做了源码对照，未运行 Mini-Dev，也不主张在线评分服务一定使用上述版本或其他指标也有相同性质。
- [BIRD 上游已有公开讨论 #57](https://github.com/bird-bench/mini_dev/issues/57)，报告了其他开发题上的排序问题。本稿不主张首发现象，也未复验该讨论中的数字。新增的是第 824 题的六种排列、漏人反例和两份原始预测对照。登记库及目标仓库已有 PR 按 BIRD、论文标题和 `2305.03111` 查重，未见同案。

### 读者卡自查

在仓库公开投稿表单载入后断网填稿，实际切换「原说法 → 动手核对 → 揭晓结果」，返回第一步再走一遍。读者题的两种圈法分别是「只圈甲」和「圈甲、乙」；揭晓的 1、1、0 与脚本逐行一致。三步中来源与边界均可见。按「复制证据卡」后，从浏览器剪贴板取回文本，单独重读并回查论文第 6 页、评分函数及开发题 824。仅凭卡片也能分清是**同一题的六种人工排列**，不是六道题、六次模型失败或一次排行榜重算。

### 附件、授权与参与

拟公开附件仅两份：[replay.py](evidence/replay.py) 是本次编写的复算脚本；[result.tsv](evidence/result.tsv) 是该脚本实际输出的顺序与判分记录。附件不含第三方代码副本、完整题面、数据库或模型文件，仅使用公开输入的固定位置、校验值及本次派生结果。原创脚本和文档适用仓库 MITNC-1.0，原创结果数据适用 CC BY 4.0；第三方材料只作链接，保留原许可。

OpenAI Codex 辅助选题、读论文和代码、编写脚本、运行对照、起草中文和自查。论文、代码、题目及公开预测部分同源；本次实跑和卡片核对是一次自查，不是第二位研究者的独立复核。投稿人的利益关系和公开授权在 PR 清单中单独声明。
