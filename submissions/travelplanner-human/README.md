# 新主张 · https://proceedings.mlr.press/v235/xie24j.html

## 一句话标题

TravelPlanner 的旧版城市检查漏掉了一份人工行程中的 7 个外地景点

## 一分钟读懂

TravelPlanner 用旅行计划考查语言智能体。公开训练集里有一份人工行程，连续两天住在圣安东尼奥，当天也没有转城，却把景点全排在另外两座城市。为什么它能过关？旧版程序只要找到城市名里的任意一个字符就可能放行。上游修复了这个问题。用修复前后的代码检查同一批 45 份人工行程，只有这一份的城市检查结果发生变化。把它用作合格范例时，需要留意评分版本。

## 原说法

论文表 1 要求当天的活动都在当天所在城市。第 3.3 节说明，人工行程须满足评测脚本的全部约束才能入选。附录表 A.1 列出 45 份训练样本（Xie et al. 2024）。

## 动手核对

看第 42 份行程的第 5 天。当天城市是 San Antonio，首个景点写作 Houston Zoo, Houston(Texas)。先在景点这段文字里找 San Antonio 中的小写字母 n，再找完整的 San Antonio。旧版允许任一字符命中，修复版要求完整城名。两次各会怎样判？

## 核对结果

Houston 里有 n，整段却找不到 San Antonio。实际复跑当天城市检查，修复前 45 份都通过，修复后 44 份通过。第 42 份先在第 4 天被拦下。分天复查，第 4 天的 3 个景点都在 San Angelo，第 5 天的 4 个都在 Houston。

## 证据边界

上游已在问题单 #50 解释并修复程序错误。本次补上它对公开人工行程的影响。旧版通过与当年按脚本筛选相容。这里只比较训练集的一项检查，无法推断模型成绩变化，也不能断定这道题无解。

## 来源定位

https://proceedings.mlr.press/v235/xie24j.html ICML 2024 第 4 页表 1、第 5 页 Human Annotation、第 12 页表 A.1（Xie et al. 2024）
https://huggingface.co/datasets/osunlp/TravelPlanner/blob/8736504ecfc31b7f8b7e40122873c337e83fff7c/train.csv 第 42 条 annotated_plan 第 4、5 天
https://github.com/OSU-NLP-Group/TravelPlanner/commit/72d34bca6ae21c05adf4e040bf59f5b6778157c7 城市检查第 249 行

## 调查记录

### 这份行程为什么能通过旧版检查

按 CSV 数据记录从 1 起算，跳过表头。第 42 条对应 Python 下标 41，行程取自 `annotated_plan` 的第二个元素。第 4、5 天的 `current_city` 都是 San Antonio(Texas)，交通栏均填了表示无行程的短横线。两天都走单城分支。将景点按分号拆开，查看各项末尾的城市，分别得到 San Angelo 三处和 Houston 四处。

[上游问题单 #50](https://github.com/OSU-NLP-Group/TravelPlanner/issues/50) 已指出单城分支把城市名当作字符串迭代。维护者确认更新了代码。这里核查的是公开训练标注里能否找到受影响的真实行程。对照[修复前](https://github.com/OSU-NLP-Group/TravelPlanner/blob/da7c1d41d51bf1d6e8592099bc109c9368b2dfe4/evaluation/commonsense_constraint.py#L236-L317)和[修复后](https://github.com/OSU-NLP-Group/TravelPlanner/blob/72d34bca6ae21c05adf4e040bf59f5b6778157c7/evaluation/commonsense_constraint.py#L236-L317)的文件，仅第 249 行有改动。

旧版先去掉州名括注，再逐字符遍历 San Antonio。第 302 至 306 行检查命中任一字符便认可该景点。7 条记录的城市后缀里都有小写 n。修复版把城市名放在只有一个元素的列表里，循环便拿完整城名做子串匹配。它仍然在整段景点文字中查找，其他可能的同名情形需要另查。

### 版本和分母

[2024 年 7 月训练文件](https://huggingface.co/datasets/osunlp/TravelPlanner/blob/8736504ecfc31b7f8b7e40122873c337e83fff7c/train.csv)和[复核使用的较新版本](https://huggingface.co/datasets/osunlp/TravelPlanner/blob/c0edcef5486863c597a7a070c0fa1860430c6343/train.csv)的 SHA-256 完全相同。对每个代码版本分别传入全部 45 份原始行程，统计 `is_valid_information_in_current_city` 首个返回值为真的份数。

| 结果列 | 公开代码提交 | 通过当天城市检查 |
| --- | --- | --- |
| early | [2024 年 1 月版本](https://github.com/OSU-NLP-Group/TravelPlanner/blob/3038ffd4aae5266cf5595c905f8bb4011cb39f86/evaluation/commonsense_constraint.py#L236-L317) | 45/45 |
| before | 修复的父提交 da7c1d41 | 45/45 |
| after | 修复提交 72d34bca | 44/45 |
| recent | [复核版本 98f73a46](https://github.com/OSU-NLP-Group/TravelPlanner/blob/98f73a461676cec96ee24eaf28476e6a0e5bf91e/evaluation/commonsense_constraint.py#L236-L317) | 44/45 |

同一条记录在多个版本下的结果属于一次配对比较。这里的分母是 45 份训练行程。论文所述 1,225 对问题与行程还包括其他划分（Xie et al. 2024）。没有取得当年内部执行记录，无法确认作者实际运行的提交版本。

### 排除只错了一天的解释

因为整份行程遇到首个错误便返回，脚本还逐日调用同一检查。再从本条 `reference_information` 中的 Attractions in San Antonio 取两个未用景点，在副本中把第 4 天的景点栏换成 San Antonio River Walk，第 5 天换成 SeaWorld San Antonio，均带上本市后缀。其余字段保持原样。

| 修改副本中的景点栏 | 修复后检查整份行程 |
| --- | --- |
| 保持原样 | 首次失败在第 4 天 |
| 只换第 4 天 | 首次失败在第 5 天 |
| 只换第 5 天 | 首次失败在第 4 天 |
| 两天都换 | 当天城市检查通过 |

这些替换仅用来定位失败原因。它们未计入 45 份原始行程的统计，也没有检验替换后行程的全部约束。没有重跑语言模型或用验证集、测试集估算受影响的比例。

### 复核方式与材料

在稿件目录使用可联网的 Python 3.10 或以上版本执行以下命令。复核时使用 Python 3.12.16。

```sh
python3 evidence/check.py > reproduced.csv
diff -u evidence/results.csv reproduced.csv
```

[check.py](evidence/check.py) 是本次编写的复算脚本。它从 GitHub 和 Hugging Face 下载固定版本的公开文件，先核对 SHA-256，再从源码提取当天城市检查和两个解析函数执行。早期与较新版本的城市辅助函数文件逐字节相同。脚本将替换对照与汇总打印到标准错误流，逐份结果写到标准输出。

[results.csv](evidence/results.csv) 是脚本生成的 45 行结果，1 表示通过，0 表示未通过。末列按天记录景点所属城市和数量。文件未收录完整行程或试题。原创脚本与文稿拟按 MITNC-1.0 提供，衍生核对数据拟按 CC BY 4.0 提供。上游代码与数据保留原许可。

### 既有记录与披露

2026 年 12 月 30 日查阅登记库和已有投稿，按 TravelPlanner、2402.01622、xie24j 和 Within Current City 检索，未找到同一条训练行程的复核稿。上游已披露代码问题，本文不主张首次发现该错误。

OpenAI Codex（GPT-6）检索公开材料、检查版本差异、编写并运行脚本、核对结果和起草本文。各轮运行共用上游数据和代码，不能当作多份独立证据。投稿人的利益关系和授权见 PR 声明。
