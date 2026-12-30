# ALFRED 公开验证脚本如何处理加载异常，表 3 的数值能否区分两种权重？

[PIR-2026-000034](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000034/#questions) 的[原稿](https://github.com/stlin256/paper-broadside/blob/361e2885fd1226b4c41fdd62a77799e89152c560/submissions/alfred-goal-condition-weighting.md)已经证明，论文的回合等权和公开脚本的条件等权可能给出相反排序。这次直接检查[表 3 的两折验证列](https://arxiv.org/pdf/1912.01734v2#page=7)，并在论文同期的公开验证程序中模拟加载失败。

**2020 年 3 月 28 日公开本地入口会跳过在入表前加载失败的回合。用表 3 中 16 组普通 Task 和 Goal-Cond 印值，即使同时约束两项指标，也无法在计数层面区分两种权重，或判断是否计入一个得零分的回合。** 这里不涉及括号内的路径加权指标和测试服务器。

## 加载异常会不会当成一次失败

[公开入口 run](https://github.com/askforalfred/alfred/blob/cd2364252b146361e4cc860faeecdec5888a1eb0/models/eval/eval_task.py#L15-L40)在取走任务后才调用加载器。加载抛出异常时打印错误并继续。[入表位置](https://github.com/askforalfred/alfred/blob/cd2364252b146361e4cc860faeecdec5888a1eb0/models/eval/eval_task.py#L137-L144)在评估中，[get_metrics](https://github.com/askforalfred/alfred/blob/cd2364252b146361e4cc860faeecdec5888a1eb0/models/eval/eval_task.py#L170-L206)的两个分母都取自已记录列表。[2019 年 12 月的早期版本](https://github.com/askforalfred/alfred/blob/821d51b72c9c4192140164c1276a3903335f9908/models/eval/eval_task.py#L23-L41)已有这一加载路径。

[附件程序](evidence/audit.py)从锁定文件中只载入经核对的 run 和 get_metrics。模拟环境、一条本地队列、可控加载器和写记录的替身代替模型与 THOR。三条记录依次为完成 2/2、0/1、1/3 个条件。第二次让中间记录在加载时抛错，最后一条仍写入。程序同时断言队列已空和错误已打印。

| 中间回合 | 成功回合 / 记入回合 | 已完成 / 记入条件 |
|---|---:|---:|
| 正常记录零分 | 1/3 | 3/6 |
| 入表前加载失败 | 1/2 | 3/5 |

这个结论只适用于该异常位置。执行超时、环境崩溃、入表后抛错、所有回合都失败加载等情形均未检验。没有证据表明论文运行中发生过加载异常。

## 为什么看表中同时印出的两项也不能判定

采用[同期 oct21.json](https://github.com/askforalfred/alfred/blob/cd2364252b146361e4cc860faeecdec5888a1eb0/data/splits/oct21.json)的验证部分。该文件和原稿核查的后版字节一致。沿用原稿已对照轨迹的路径计数，依据[同期七类任务定义](https://github.com/askforalfred/alfred/blob/cd2364252b146361e4cc860faeecdec5888a1eb0/env/tasks.py#L150-L449)复算。

| 验证集 | 1 条件 | 2 条件 | 3 条件 | 4 条件 | 回合数 N | 条件数 D |
|---|---:|---:|---:|---:|---:|---:|
| Seen | 142 | 212 | 321 | 145 | 820 | 2,109 |
| Unseen | 100 | 239 | 386 | 96 | 821 | 2,120 |

对每个模型和划分，构造同一组整数记录。令 $s$ 个二条件回合全部完成，另有 $x$ 个二条件回合和 $y$ 个三条件回合各完成一个条件，其余全部为零。$k=0$ 表示全量记录，$k=1$ 表示少记一个单条件零分回合。三个分数分别为

$$
T=\frac{s}{N-k},\qquad
G_{\mathrm{episode}}=\frac{s+x/2+y/3}{N-k},\qquad
G_{\mathrm{condition}}=\frac{2s+x+y}{D-k}.
$$

限制 $s+x$ 和 $y$ 不超过真实回合数。按表 3 的一位小数百分比，要求两个 $k$ 取值下的 $T$ 同时落在所印 Task 的舍入区间内，另四个 $G$ 同时落在同一 Goal-Cond 区间内。全程用整数严格比较，不接纳舍入边界。八个模型各两折均找到可行三元组。再展开成回合列表，分别传给原 get_metrics 和独立的有理数回合均值计算。

例如 Seen 的 +PM Both 一行印为 3.7% 和 10.0%。取 $s=30,x=10,y=140$ 即可同时得到以下数值。

| 记录方式 | Task | 回合等权 | 条件等权 |
|---|---:|---:|---:|
| 全部 820 回合 | 3.658537% | 9.959350% | 9.957326% |
| 保留 819 回合 | 3.663004% | 9.971510% | 9.962049% |

这给出了一个不可区分的具体例子。完整的 [16 组构造和异常对照](evidence/metrics.json)按表 3 非人类行原顺序排列。各行可以选择同一条单条件零分记录作为缺失项。这些数只用于证明汇总信息不足，没有生成能在模拟器中达到这些计数的策略，也未证明路径加权各列可同时实现。

## 复算与尚待核对的材料

用 CPython 3.12.16 标准库在本稿目录运行。表格百分数按 [Shridhar 等，CVPR 2020，§5.1–5.2](https://arxiv.org/pdf/1912.01734v2#page=6)中的 v2 表 3 转录。脚本校验输入摘要，仅读取公开验证划分并运行两个方法，不加载模型、环境或服务器。

~~~bash
curl -fLsS https://raw.githubusercontent.com/askforalfred/alfred/cd2364252b146361e4cc860faeecdec5888a1eb0/models/eval/eval_task.py -o eval_2020.py
curl -fLsS https://raw.githubusercontent.com/askforalfred/alfred/cd2364252b146361e4cc860faeecdec5888a1eb0/data/splits/oct21.json -o original_oct21.json
python3.12 evidence/audit.py .
~~~

[官方榜单](https://github.com/askforalfred/askforalfred.github.io/blob/782990b6d8c18bcbb9058f79e1436b01db5b1abc/leaderboard/leaderboard.html#L407)有测试侧基线的更多小数位，不能替代验证回合记录。确定表 3 当时的实际汇总方法还需要有效回合清单、完成与总条件数及制表版本。

OpenAI Codex（gpt-6.1-sol、GPT-6）核对版本及模型包目录、设计并运行异常对照与计数检验、起草和复核。数据和脚本与原案同源，未获得实际预测或独立人工复核。仅附原创脚本和构造汇总，文档及代码按 MITNC-1.0、原创数据按 CC BY 4.0 提供，第三方材料保留原许可。
