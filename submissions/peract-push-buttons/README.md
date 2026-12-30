# 新主张 · https://proceedings.mlr.press/v205/shridhar23a.html

## 一句话标题

PerAct 的按键任务里，不读指令也能选对顺序吗？

## 一分钟读懂

PerAct 测试机器人能否按语言指令操作。假设桌上有栗色、绿色和蓝色三个按钮，指令可能只要按栗色，也可能要求再按别的颜色。我们核对公开代码后发现，50 个任务编号的第一键都是栗色，后续顺序也很固定。若每次都能按准，单看任务成功与否，很难区分机器人是在听指令，还是在按颜色优先级操作。

## 原说法

论文补充材料表 3 将 Push Buttons 列为有 50 个颜色变体的任务。附录 A.15 说，场景里有三个按钮，颜色从全部 20 种中选取，机器人要按指定顺序按键。正文规定完成任务即停止。

## 动手核对

试算编号 49 的一种情况。目标是先栗色、后蓝色，另一个按钮是绿色。依次试按栗、绿、蓝。每次只看下一个目标，按对就前进一步，没按对则保留进度。请写下每次按完后已完成几步。再把目标倒过来，保持试按顺序不变，哪一次能完成？

## 核对结果

手算得到 1、1、2，原目标通过。倒序目标得到 0、0、1，未通过。公开代码只用 18 种底座颜色，50 个编号对应 19 种目标顺序。逐键触发时，按栗、绿、蓝优先，其余颜色顺次补齐，跳过缺席的颜色，固定规则通过了全部 4,912 种编号与干扰色组合的顺序检查。

## 证据边界

4,912 是枚举的组合数。倒序是人为对照。这里假设能辨色、记住进度并逐个按准，未做机器人仿真。原实验可能使用不同版本，视觉和控制难度也会影响成绩。无法据此认定模型实际采用了固定规则。

## 来源定位

https://proceedings.mlr.press/v205/shridhar23a/shridhar23a-supp.pdf PMLR 205（2023）补充材料第 1 页表 3、第 4 页 A.15
https://github.com/MohitShridhar/RLBench/blob/ad991951bc53e4f3b73b803a75cf4b7d55295cf7/rlbench/tasks/push_buttons.py RLBench peract 分支 ad991951，第 12–144 行，同版 rlbench/backend/conditions.py 第 146–176 行

## 调查记录

### 论文与代码版本

Shridhar、Manuelli 和 Fox 的 [*Perceiver-Actor: A Multi-Task Transformer for Robotic Manipulation*](https://proceedings.mlr.press/v205/shridhar23a.html)（CoRL 2022，PMLR 205，2023）在[正文 §4.1](https://proceedings.mlr.press/v205/shridhar23a/shridhar23a.pdf#page=6)介绍了语言条件任务，每项用 25 个回合评测，完成即停，最多 25 步。[补充材料第 1 页表 3](https://proceedings.mlr.press/v205/shridhar23a/shridhar23a-supp.pdf#page=1)给 Push Buttons 列了 50 个颜色变体。[第 4 页 §A.15](https://proceedings.mlr.press/v205/shridhar23a/shridhar23a-supp.pdf#page=4)说明场景有三个按钮，颜色从全部 20 种中抽取，须按指定顺序按键。[arXiv v2](https://arxiv.org/abs/2209.05451v2)（2022-11-11）第 16、19 页也有相同描述。

[PerAct 的安装说明](https://github.com/peract/peract/blob/02fb87681c5a47be9dbf20141bedb836ee2d3ef9/README.md#L84-L92)和 [2022 年的说明](https://github.com/peract/peract/blob/dec59a55e0263062e7907fc9ac2ae9899e58a032/README.md#L5-L8)均指向 MohitShridhar/RLBench 的 `peract` 分支。下文以提交 `ad991951` 为准。[2022 年 9 月的版本](https://github.com/MohitShridhar/RLBench/blob/924433405d595f20270ad58ebd20ab0a6c89964f/rlbench/tasks/push_buttons.py)与该提交的任务文件、条件判定、任务基类和环境接口逐文件具有相同的 Git blob ID。尚不能据此确认原实验运行时的全部文件及参数。

### 为什么 50 个编号只有 19 种目标序列

[底座色表与排列](https://github.com/MohitShridhar/RLBench/blob/ad991951bc53e4f3b73b803a75cf4b7d55295cf7/rlbench/tasks/push_buttons.py#L12-L39)只有 18 种颜色，相比论文的 20 种少了 red 和 lime。这里区分指令指向的底座和另行着色的顶板。色表前三项依次是栗色（maroon）、绿色、蓝色。

[任务初始化](https://github.com/MohitShridhar/RLBench/blob/ad991951bc53e4f3b73b803a75cf4b7d55295cf7/rlbench/tasks/push_buttons.py#L73-L112)与[编号上限](https://github.com/MohitShridhar/RLBench/blob/ad991951bc53e4f3b73b803a75cf4b7d55295cf7/rlbench/tasks/push_buttons.py#L142-L144)决定了编号 `i = 0…49` 先取第 `i // 3` 个三色排列（从零计数），再取该排列的前 `1 + i % 3` 项。排列按色表顺序生成，前 16 个都是“栗、绿、另一色”，第 17 个是“栗、蓝、绿”。编号 49 就已到上限，最后一个排列只用了前两种长度。

| 目标长度 | 编号数 | 不同目标序列数 | 目标颜色顺序 | 编号与干扰色组合数 |
| --- | ---: | ---: | --- | ---: |
| 1 | 17 | 1 | 栗 | 17 × 17 × 16 = 4,624 |
| 2 | 17 | 2 | 16 个栗→绿，1 个栗→蓝 | 17 × 16 = 272 |
| 3 | 16 | 16 | 栗→绿→其余 16 色之一 | 16 |
| 合计 | 50 | 19 | 首个目标均为栗色 | 4,912 |

[干扰按钮](https://github.com/MohitShridhar/RLBench/blob/ad991951bc53e4f3b73b803a75cf4b7d55295cf7/rlbench/tasks/push_buttons.py#L114-L140)从目标以外的颜色中无放回抽取。表中按不同的按钮槽位计数，交换两个干扰色计两次。4,912 是离散组合总数，未计入位置、姿态、措辞，不能当成等概率回合或独立测试样本。50 个编号确实存在，19 只数去重后的有序颜色目标。

### 固定按键规则与对照

规则只接收无序的三个底座颜色，按栗、绿、蓝优先，其余颜色按色表次序补齐。跳过不在场的颜色，每个按钮至多按一次。规则不读取变体编号、对象编号、指令或目标长度。按完一个就换下一个，直到环境结束或按完三个。

[任务注册的条件](https://github.com/MohitShridhar/RLBench/blob/ad991951bc53e4f3b73b803a75cf4b7d55295cf7/rlbench/tasks/push_buttons.py#L95-L101)只含按顺序排列的目标关节。[单个按键](https://github.com/MohitShridhar/RLBench/blob/ad991951bc53e4f3b73b803a75cf4b7d55295cf7/rlbench/backend/conditions.py#L30-L40)在关节相对初始位置的变化绝对值超过 [0.001](https://github.com/MohitShridhar/RLBench/blob/ad991951bc53e4f3b73b803a75cf4b7d55295cf7/rlbench/tasks/push_buttons.py#L65-L68) 时触发。[顺序检查](https://github.com/MohitShridhar/RLBench/blob/ad991951bc53e4f3b73b803a75cf4b7d55295cf7/rlbench/backend/conditions.py#L146-L176)只在下一个目标满足时推进，未满足就保留进度。该任务没有为多按干扰键注册失败条件。可沿[任务成功判定](https://github.com/MohitShridhar/RLBench/blob/ad991951bc53e4f3b73b803a75cf4b7d55295cf7/rlbench/backend/task.py#L287-L300)、[环境返回值](https://github.com/MohitShridhar/RLBench/blob/ad991951bc53e4f3b73b803a75cf4b7d55295cf7/rlbench/task_environment.py#L94-L103)和 [PerAct 评测调用](https://github.com/peract/peract/blob/02fb87681c5a47be9dbf20141bedb836ee2d3ef9/helpers/custom_rlbench_env.py#L314-L330)核对。

在每次判定至多一个按键触发、各次触发均能被观察的假设下，目标按顺序出现在按键串中即可。用[附件脚本](evidence/check_button_order.py)逐项枚举得到以下结果。

- 公开顺序条件下，**4,912 / 4,912** 个组合通过。等价地，50 个编号各自的所有干扰色分配都能通过。
- 若额外要求完成前不能多按，**4,911 / 4,912** 个组合通过。唯一例外是编号 49 的目标栗→蓝且干扰色为绿。
- 保持三个底座颜色不变，将全部三键目标倒序，固定规则从 **16 / 16** 降至 **0 / 16**。这是人为构造的对照。
- 若等概率选择编号，每次按随机顺序试遍三个按钮，长度为 `k` 的目标通过概率为 `1/k!`，总体为 `(17 + 17/2 + 16/6) / 50 = 56.33%`。这里只比较理想按键次序，不能用这个数作为实际机器人得分的基准。

### 能得出什么结论

[表 1](https://proceedings.mlr.press/v205/shridhar23a/shridhar23a.pdf#page=7)已经报告，在 10 和 100 条演示的设置下，去掉语言的模型在此项得分为 60% 和 68%，完整模型为 56% 和 48%。这些数字与存在非语言线索相容，但无法说明任何模型实际采用了上述规则。规则预先知道任务类型和色表优先级，还需要记住按键进度。[作者在 #14 的回应](https://github.com/peract/peract/issues/14#issuecomment-1427160217)也谈到无记忆策略难以跟踪进度。识别底座、到达按钮、准确施力和在步数上限内完成仍有难度。

[作者在 #44 的回应](https://github.com/peract/peract/issues/44#issuecomment-2075679941)说明随机抽样可能没有覆盖所有编号。[数据生成器](https://github.com/MohitShridhar/RLBench/blob/ad991951bc53e4f3b73b803a75cf4b7d55295cf7/tools/dataset_generator.py#L356-L386)确实会随机抽号并重试。本次遍历了全部编号，仍得到上述顺序偏差。未找到针对这一排列截断的公开勘误。若原实验使用不同生成器，建议核对该版本和评测回合的目标序列直方图。要单测语言顺序理解，可在同样的三个按钮和位置上配对测试正序与逆序，并报告多按干扰键的处理方式。

### 复核与公开范围

唯一附件 [check_button_order.py](evidence/check_button_order.py) 是为本次核查独立编写的组合枚举脚本，使用 Python 3.9+ 标准库。在本文目录运行 `python3 evidence/check_button_order.py` 即可离线复算。脚本将 18 种底座色抽象为序号，按上面的公开参数构造目标，逐步检查进度，并对每个组合的六种按键次序用另一种方法交叉检查，即去掉非目标色后比较顺序。参数和判定逻辑需对照上述固定版本人工核对。

OpenAI Codex（GPT-6）协助选题、查重、比对论文与公开源码、查找回应、编写和运行脚本及起草。另按公开色表逐项核对了计数。论文与作者指定的代码按同源材料处理。投稿人声明无相关利益关系。本次研究只做静态核查和抽象枚举，未运行 RLBench、重训模型或重放原先 25 个回合。

正文及脚本可全文公开，原创文档和代码采用 MITNC-1.0（No Claude），原创数据采用 CC BY 4.0。论文、PerAct 及 [RLBench](https://github.com/MohitShridhar/RLBench/blob/ad991951bc53e4f3b73b803a75cf4b7d55295cf7/LICENSE) 等第三方材料保留原许可，未附带其代码、图像或数据集。
