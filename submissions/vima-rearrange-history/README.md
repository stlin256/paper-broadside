# 新主张 · https://arxiv.org/abs/2210.03094v2

## 一句话标题

VIMA 重排任务里，三块方块从未同时摆对也能判成功

## 一分钟读懂

VIMA 测试机器人能否按图片摆好物体。重排任务要求桌面布局与目标图相符。本次自建三方块场景中，先把 A 放对再移走，然后摆好 B、C，公开评分器仍判成功。终态只有两块到位，三块从未同时到位。原因是 A 首次到位后被永久移出待检查清单。同样的终态换用全新目标清单后，仍有一项待完成，此时尚未判成功。两类实验都重现了这个差异，但未运行论文策略或完整机械臂动作，无法据此改写论文成功率。

## 原说法

ICML 2023 正式版及 arXiv v2 附录 B.2 的任务 04 要求目标物体的布局匹配提示图。第 3 节说明，每个任务采用二元成功判据，多回合成功比例用于计算成功率。

## 动手核对

用米作单位，A、B、C 的目标分别是 (0.35,−0.25)、(0.65,0.25)、(0.50,0)，位置容差为 0.10。先把 A 放到目标，再移至 (0.35,0.25)，最后依次摆好 B、C。计算 A 的终态误差，再判断终态几块到位？若到位一次就划去且不再检查，清单还剩几项？

## 核对结果

A 的平面误差为 0.50 米，终态只有 2/3 到位，清单却为空。原评分方法在九个平移布局中均判成功。另用模拟器验证五种摆放过程，也重现了这条反例。物理反例与新清单对照的终态坐标完全相同。换用新清单后，A 仍待完成，此时尚未判成功，也未触发失败。正向、逆序正常摆放均成功。

## 证据边界

这是自建布局、直接摆放方块后调用原评分方法的受控检查，未执行完整环境、机械臂动作或论文模型。若任务有意只要求各物体曾经到位，这种实现符合该解释，与终态布局要求仍有区别。真实回合的发生频率、论文分数及排名影响未知。

## 来源定位

https://arxiv.org/abs/2210.03094v2 2023-05-28，第 24 页附录 B.2 任务 04，第 4 页第 3 节。
https://github.com/vimalabs/VIMABench/blob/97e0af11e126fd477c9d81eeabfb6c739021c680/vima_bench/tasks/task_suite/rearrangement/rearrange.py#L64-L110 摆放后更新目标。
https://github.com/vimalabs/VIMABench/blob/97e0af11e126fd477c9d81eeabfb6c739021c680/vima_bench/tasks/task_suite/rearrangement/rearrange_base.py#L478-L489 成功判定。

## 调查记录

### 对象、版本与预期

访问日期为 2026-12-31。本稿只判断 VIMABench 的 `rearrange` 重排任务，不扩展到有意要求依次访问不同位置的任务。

- [ICML 正式版](https://proceedings.mlr.press/v202/jiang23b/jiang23b.pdf) 见第 24 页附录 B.2 任务 04 及第 4 页第 3 节。
- [arXiv v2](https://arxiv.org/abs/2210.03094v2)（2023-05-28）第 24 页的任务 04 与正式版定义一致。
- [arXiv v1](https://arxiv.org/abs/2210.03094v1)（2022-10-06）第 26 页的任务 04 也要求匹配目标布局。
- [评分库固定提交](https://github.com/vimalabs/VIMABench/tree/97e0af11e126fd477c9d81eeabfb6c739021c680) 的提交日期为 2023-09-26。本次使用精确提交和四个源文件 SHA-256，哈希见结果文件。

如果程序在 A 离位时把它放回清单，或者最终复核全体目标并拒绝反例，就能推翻这里的判断。本次检查前即以“已到位物体离开后，整幅布局不再成立”为对照预期。原位置容差为 0.1 米。反例离位约 0.5 米，不依赖缩紧容差、物体高度或旋转判定。

### 实际代码路径

1. [RearrangeIntoSceneBase.reset 第 261—276 行](https://github.com/vimalabs/VIMABench/blob/97e0af11e126fd477c9d81eeabfb6c739021c680/vima_bench/tasks/task_suite/rearrangement/rearrange_base.py#L261-L276) 为每个目标物体分别建立一个目标记录。[重置时实际抽取](https://github.com/vimalabs/VIMABench/blob/97e0af11e126fd477c9d81eeabfb6c739021c680/vima_bench/tasks/task_suite/rearrangement/rearrange_base.py#L165-L179) 1、2 或 3 个目标物，配置概率依次为 0.4、0.4、0.2。本次取其中三件、无干扰物的分支，沿用 0.1 米位置容差。该配置概率不能推算出反例频率。
2. [Rearrange.update_goals 第 64—110 行](https://github.com/vimalabs/VIMABench/blob/97e0af11e126fd477c9d81eeabfb6c739021c680/vima_bench/tasks/task_suite/rearrangement/rearrange.py#L64-L110) 遍历所有尚存目标，命中后从清单移除。这是重排任务自己的重写方法，本稿未以基础类的逐项检查替代它。
3. [RearrangeIntoSceneBase.check_success 第 478—532 行](https://github.com/vimalabs/VIMABench/blob/97e0af11e126fd477c9d81eeabfb6c739021c680/vima_bench/tasks/task_suite/rearrangement/rearrange_base.py#L478-L532) 在清单为空且干扰物检查通过时成功，不重新检查已移除的目标。本次没有干扰物。
4. [环境 step 第 437—452 行](https://github.com/vimalabs/VIMABench/blob/97e0af11e126fd477c9d81eeabfb6c739021c680/vima_bench/env/base.py#L437-L452) 先更新目标，再检查成功。脚本静态核对该调用顺序，并以相同顺序直接调用评分方法。没有声称执行完整环境。
5. [BaseTask.is_match 第 476—498 行](https://github.com/vimalabs/VIMABench/blob/97e0af11e126fd477c9d81eeabfb6c739021c680/vima_bench/tasks/task_suite/base.py#L476-L498) 是实际位置匹配方法。实验运行固定源文件的原始函数体，通过 Python 抽象语法树提取，不改写评分逻辑。

[重排任务的默认限步参数](https://github.com/vimalabs/VIMABench/blob/97e0af11e126fd477c9d81eeabfb6c739021c680/vima_bench/tasks/task_suite/rearrangement/rearrange.py#L20-L29) 为 5，[位置泛化配置](https://github.com/vimalabs/VIMABench/blob/97e0af11e126fd477c9d81eeabfb6c739021c680/vima_bench/tasks/partition_files/placement_generalization.yaml#L159-L162) 没有覆盖它。公开[示例入口](https://github.com/vimalabs/VIMA/blob/8449837aa453f8ec9ba229cb956e3bbef5c796ea/scripts/example.py#L83-L98)通过[限步包装器](https://github.com/vimalabs/VIMA/blob/8449837aa453f8ec9ba229cb956e3bbef5c796ea/scripts/example.py#L494-L496)再加两步。下述四次直接摆放在数量上没有超过这个上限。把每次直接摆放转成一步成功的抓放动作是否可行，仍要另外验证。

### 输入、实跑与反向对照

A、B、C 初始平面位置分别为 (0.65,−0.25)、(0.50,0.30)、(0.50,−0.30)。目标位置见“动手核对”，每块方块边长 0.04 米。反例在首次摆好 A 后，将其移至 (0.35,0.25)，再摆好 B、C，全程没有一次三块同时达标。

| 原创受控场景 | 原评分成功 | 终态到位块数 | 作用 |
| --- | --- | --- | --- |
| A、B、C 依次到位并保持 | 是 | 3/3 | 正常对照 |
| A 到位、A 移走、B 到位、C 到位 | 是 | 2/3 | 反例 |
| A 从未到位，B、C 到位 | 否 | 2/3 | 排除只要两块即可成功 |
| C、B、A 逆序到位并保持 | 是 | 3/3 | 排除固定摆放顺序要求 |
| 用反例相同终态和全新目标清单开始 | 否 | 2/3 | 隔离历史状态的影响 |

几何实跑覆盖 x 偏移 −0.02、0、0.02 米与 y 偏移 −0.05、0、0.05 米的九种平移，各跑五项，共 45 项。九个反例均成功，终态均只有 2/3 到位。全部断言通过。这些是人为选定的稳健性对照，不是随机回合成功率估计。

另外实跑五个 PyBullet 3.2.7 动态方块场景。方块落在平面上，重力 −9.81 米/秒²，时间步 1/240 秒，每次直接设置一个方块姿态后运行 240 步，使其落下并稳定。反例最终 A 的平面误差约 0.500380 米，B、C 的误差分别约 0.000546 与 0.000528 米。反例与全新目标清单场景的终态坐标逐项差为 0。沿用历史清单时判成功。换用全新目标清单时，`remaining_goals=1`、`success=false`、`failure=false`，仍有一项待完成。[环境第 452 行](https://github.com/vimalabs/VIMABench/blob/97e0af11e126fd477c9d81eeabfb6c739021c680/vima_bench/env/base.py#L452)用成功或失败标志决定是否结束，此时两个标志均为假，单凭这次判定不会结束回合。

物理场景使用直接姿态摆放，没有运行抓取控制器，也没有用论文模型生成动作。它验证评分方法对可稳定物理状态序列的处理，不证明指定动作预算下真实机械臂必能产生同样轨迹。几何和物理运行共享同一评分源码与脚本，属于同源对照，不是两次独立复现。

### 最强替代解释与未做项

若设计意图只是每块物体曾经到位，移除完成目标就符合这种定义。反例区分的正是这种历史口径与“当前整幅布局匹配”。论文的重排任务描述与目标图支持后者，而本次未找到作者对前者的明确说明。该差异也可能在常规专家轨迹中从不触发。即使所有方法共用同一评分器，其受影响比例是否相同仍未知。

没有读取私有日志、重跑学习策略、重新计算论文主表、测试真实机械臂，或估计该机制的自然发生概率。没有把 9/9 人工反例解释为真实任务 100% 受影响。

### 历史、先报与更正检查

截至访问日，三个评分相关文件的公开提交历史均只列出 [2022-10-07 首次发布](https://github.com/vimalabs/VIMABench/commit/706adb7fed079401a58805137cfa006ddf78a59f)，未见后续修订。论文两版和正式版的任务定义未改变本项判断。

查重使用 paper-broadside 主分支 `f62c24268783c739c3020f597926923e3dc7a01d` 的登记与 PR 清单，以论文名、VIMABench 与 arXiv 编号检索，没有检出同项。本次还查看了 VIMABench 的 28 条及 VIMA 的 60 条公开 issue/PR 标题与正文，以及与成功判据直接相关的评论。作者在 [VIMA #15](https://github.com/vimalabs/VIMA/issues/15#issuecomment-1614922017) 和 [#31](https://github.com/vimalabs/VIMA/issues/31#issuecomment-1712576826) 说明采用环境返回的成功标志。这些说明没有解释已完成目标移走后的处理。[VIMA #34](https://github.com/vimalabs/VIMA/issues/34) 讨论了重跑分数和多步任务，复查评论未见对本例中目标清单的说明。公开网络检索也未找到针对本机制的勘误或先报，但本稿不宣称穷尽所有公开报告或全球首次。

### 复跑与附件

在本稿目录中安装依赖并运行以下命令，即可按固定版本取源并生成本地结果。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install numpy==1.26.4 pybullet==3.2.7
.venv/bin/python evidence/audit.py --physics --out rerun-results.json
```

无需模拟器图形界面、模型权重、账号或密钥。也可用 `--source-dir` 指定同一提交的本地源码目录，仍会核对四份文件哈希。省略 `--physics` 时仅跑 45 项几何检查。源文件不可获取或哈希不符会停止，而不会改用其他版本。结果末尾汇总应为几何 45 项、物理 5 项、全部断言通过。

- [audit.py](evidence/audit.py)为原创复算程序，运行时读取并校验上游源码，逐步输出原方法判定及重新检查全体目标的对照。不包含第三方源码、模型或资产。
- [results.json](evidence/results.json)保存本次实跑结果，包括运行版本、源文件哈希、逐步坐标、当前误差、待完成目标数和成功标志。仅含原创受控实验数据。

OpenAI Codex（GPT-6、gpt-6.1-sol、gpt-6.1-terra）参与资料检索、版本核对、实验设计、执行、脚本编写、写作及网页验收。各次复算使用同源代码。原创代码和文档适用 MITNC-1.0，原创结果数据适用 CC BY 4.0。第三方论文及代码只提供公开链接，保留原许可。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/vimalabs/VIMABench/blob/97e0af11e126fd477c9d81eeabfb6c739021c680/vima_bench/tasks/task_suite/rearrangement/rearrange_base.py#L480
定位 97e0af11，rearrange_base.py 第 480 行（vimalabs/VIMABench，MIT）
批注 这里查剩余目标数。相同终态换用新清单时 A 未完成，成功和失败标记都为假。清单为空后还要检查干扰物。
~~~
all_achieved = ⟦len(self.goals) == 0⟧
~~~
