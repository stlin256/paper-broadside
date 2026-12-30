# 新主张 · LoCoMo (ACL 2024, aclanthology 2024.acl-long.747)

## 一句话标题

LoCoMo 对抗题：一句固定拒答为何拿满 100%？

## 一分钟读懂

LoCoMo 10 段长对话含 446 道对抗题，计入总分。复算发现，对抗题命中“not mentioned”或“no information available”两种短语之一即得分。1,986 题全答“Not mentioned in the conversation”，对抗题得 100%，总分 23.30%，高于 ACL 2024 正式版表 2 的 Mistral-7B（18.7）和 Llama-2-70b（18.4）。这是复算，非模型实测；其余四类几乎全错，强模型另看。

## 原说法

论文 ACL 2024 正式版 §4.1 把第五类定为对抗题：问题故意诱导错误回答，期望模型识别为不可答。第 7 页表 2 将 Adversarial 与 Overall 两列作为正式结果并列报告，人类在对抗题为 89.4，各模型该列从 2.5 到 80.0 不等。

## 动手核对

看固定提交 evaluation.py 第 216–221 行：第五类只凭命中“not mentioned”或“no information available”两种短语之一就得 1 分。取 1,986 道题，把回答全都设为同一句“Not mentioned in the conversation”。先自己算：446 道对抗题各得几分？其余四类几乎全错时，总分能到多少？再运行附件脚本核对。

## 核对结果

在内存中补上 444 道对抗题缺失的 answer 字段后，未改动的官方评分分支给出：对抗题 446/446 得 1，均值 100.000%；单跳 1.044%、多跳 0.458%、时间 1.371%、开放域 2.288%，微平均总分 462.672/1986 = 23.297%（约 23.30%）。

## 证据边界

这是评分函数的常量基线复算，不是模型实测，也不证明论文 ACL 2024 正式版表 2 的模型分数算错。恒定拒答在其余四类几乎不得分，只高于第 7 页表 2 十个模型行中的两行；不能据此推断强模型、排行榜或人类对比失效。公开脚本另缺 answer 字段，本文只为运行评分分支在内存补值，未改仓库。

## 来源定位

https://github.com/snap-research/locomo/blob/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/task_eval/evaluation.py#L189-L221 固定提交 3eb6f2c 的 eval_question_answering 第 216–221 行；同提交 data/locomo10.json（10 段对话、1,986 题、446 道类别 5）、evaluation_stats.py 第 94–108 行（Overall 微平均）、task_eval/gpt_utils.py 第 245–252 行；论文 ACL 2024 正式版 https://aclanthology.org/2024.acl-long.747.pdf §4.1、第 7 页表 2、第 15 页表 5。

## 调查记录

### 固定版本与公开讨论

- **论文**：Adyasha Maharana et al., *Evaluating Very Long-Term Conversational Memory of LLM Agents*, ACL 2024，第 13851–13870 页，DOI `10.18653/v1/2024.acl-long.747`，[ACL 2024 正式版 PDF](https://aclanthology.org/2024.acl-long.747.pdf)（第 7 页表 2、第 15 页表 5）。§4.1 定义五类问题，称对抗题“designed to trick the agent into providing wrong answers, with the expectation that the agent will correctly identify them as unanswerable”；第 7 页表 2 列出 Adversarial 与 Overall，人类对抗题为 89.4，Mistral-7B-Instruct-v0.2 总分 18.7，Llama-2-70b-chat 总分 18.4；第 15 页表 5 给出总计 1,986 题与各类题数（对抗 446，22.4%）。
- **代码**：[snap-research/locomo](https://github.com/snap-research/locomo) 固定提交 [`3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376`](https://github.com/snap-research/locomo/tree/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376)（2024-08-12），也是 2026-12-30 查询到的 `main` 最新提交。仓库许可为 CC BY-NC 4.0；本稿只链接并按固定提交读取公开文件，不再分发其源码或数据。
- **上游讨论**：issue [#11](https://github.com/snap-research/locomo/issues/11)（2025-08-27）与 [#41](https://github.com/snap-research/locomo/issues/41)（2026-05-30）已报告 `adversarial_answer` 与 `answer` 的字段错配，以及评分、生成两处 `KeyError`；#41 给出 444/446 和修复补丁。#27、#35、#43、#44 等另有标注审计。**本稿不把缺字段或 `KeyError` 当新发现**；主题是类别 5 的子串判分在完整 1,986 题上允许何种常量基线，并核对它与 ACL 2024 正式版第 7 页表 2 已印数字的关系。2026-12-30 在仓库 issue 中检索 “Not mentioned”“constant baseline”“23.3”，未找到同一 23.30% 基线；社区已有对类别 5 关键词判分的讨论，因此本稿定位为可复算的评估补充，而非声称首次发现关键词判分。
- **查重**：2026-12-30 在 paper-broadside 登记库（83 案全部字段）和全部 PR（196 条标题/URL）中检索 `LoCoMo`、`Long-term memory` 等，均无匹配；相关长上下文案件是 LongBench #174/#175、RULER #138/#170，基准与机制不同。

### 官方评分与最小复算

1. [`task_eval/evaluation.py`](https://github.com/snap-research/locomo/blob/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/task_eval/evaluation.py#L189-L221) 的 `eval_question_answering` 第 197–202 行先执行 `answer = line['answer']`，随后才按 category 分支。类别 5 分支（第 216–221 行）为：
   ```python
   elif line['category'] in [5]:
       if 'no information available' in output.lower() or 'not mentioned' in output.lower():
           all_ems.append(1)
       else:
           all_ems.append(0)
   ```
   它不读取 `answer`，只做子串判定。类别 4、1、2、3 分别进入单跳 F1、多跳 F1、时间 F1、开放域 F1。
2. `data/locomo10.json` 共 10 段对话、1,986 道题：类别 4 单跳 841、类别 1 多跳 282、类别 2 时间 321、类别 3 开放域 96、类别 5 对抗 446。类别 5 中 444 道只有 `adversarial_answer`、没有 `answer`，另 2 道两者都有。为了在公开数据上运行未改动的评分分支，证据脚本只在内存副本中把缺失的 `answer` 设为 `adversarial_answer`；类别 5 分支根本不用这个值。该补值与上游 #41 描述的字段错配是同一已知问题，不是本稿主张。
3. 题面确实要求短答案，而非只选字母：`gpt_utils.py` 第 31–35 行是“Short answer”，第 128–142 行 `get_cat_5_answer` 对长度不为 1 或 3 的回答原样返回；因此整句“Not mentioned in the conversation”是合法输出。选项随机放在 (a)/(b) 不会阻止该常量，因为评分不看选了哪个字母。
4. 复算使用固定提交的真实 `eval_question_answering`（`bert_score` 仅被模块导入、在 F1 分支不会被调用，缺失时以桩代替），输入是 1,986 条同句回答。实测输出：

   | 论文表 2 列（ACL 2024 正式版） | 代码类别 | 题数 | 分数和 | 均值 |
   | --- | ---: | ---: | ---: | ---: |
   | Single Hop | 4 | 841 | 8.782 | 1.044% |
   | Multi Hop | 1 | 282 | 1.292 | 0.458% |
   | Temporal | 2 | 321 | 4.402 | 1.371% |
   | Open Domain | 3 | 96 | 2.196 | 2.288% |
   | Adversarial | 5 | 446 | 446.000 | 100.000% |

   `evaluation_stats.py` 第 94–108 行以所有题的分数和除以总题数报告 Overall：`462.672 / 1986 = 0.2330`，即 **23.297%（约 23.30%）**。同一测试中，含“not mentioned”的三种写法都得 1，“no information available”得 1，普通答案“Paris”得 0。
5. 与 ACL 2024 正式版第 7 页表 2（印出值）对照：常量拒答的 23.30% 高于 Mistral-7B-Instruct-v0.2 的 18.7 和 Llama-2-70b-chat 的 18.4，低于其余八个模型行（最低的 Llama-3-70B-Instruct 为 30.1）；人类总分为 87.9。该比较是论文印值与本次评分函数复算的并列对照，不是重跑这些模型。

### 影响、替代解释与边界

- **可确认**：在公开 1,986 题和官方类别 5 子串分支上，一个完全不看问题、不看对话、只输出固定拒答句的策略，在 446 道对抗题上得 100%，Overall 为 23.30%，高于 ACL 2024 正式版第 7 页表 2 中两行已发表模型总分。它揭示了 Overall 中约 22.4% 的对抗题份额可以被退化策略全部拿走，且 Adversarial 列单独看不能区分“识别了不可答”与“永远说不可答”。
- **不能推出**：不能推断任何已发表模型使用了这种策略；不能据此改写其分数或榜单排序；也不能说 23.30% 高于多数模型（它低于多数模型）。本文没有跑模型、没有取得作者内部训练/推理日志，不能解释表 2 各模型数字如何产生。
- **替代解释**：类别 5 原本就只含不可答题，设计上允许“拒答”得满分；作者可能认为 Overall 明显低于强模型已足以说明问题，不把常量拒答列入基线无伤大雅。这个解释能说明为何论文未报告该基线，但不能消除一个可核对的观察：仅凭 446/1,986 的固定子串命中，Overall 就有 22.46% 的份额，且超过该表两个基线。建议把类别 5 的通过率与 Overall 分开解读，报告恒定拒答基线；若要衡量“知道何时不知道”，可加入可答对照题或要求给出证据，而不只检查一个短语。
- **版本与数据边界**：上游 `main` 仍是 2024-08-12 的提交，评分函数未被修复；公开脚本在类别 5 上因缺 `answer` 会在读取字段时崩溃，论文表 2 的数字应来自作者可运行的内部版本。本文的报告口径是“按官方评分分支在公开数据上复算”，不是“用当前仓库原样复现论文表 2”。仅使用 10 段公开对话；其他版本、隐藏集、后续派生集未核对。没有隐私、密钥或未公开试题。
- **未做**：没有运行任何真实 LLM、RAG 或记忆系统；没有修改上游仓库；没有独立第三方人工复核。对该表的比较只到已印数值，未重新生成模型回答。

### 复核方式

```bash
git clone https://github.com/snap-research/locomo.git
git -C locomo checkout 3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376
python evidence/verify_constant_abstention.py --repo ../locomo
```

依赖 Python 3.10+、`regex`、`numpy`、`nltk`；`bert_score` 仅在模块导入时出现，F1 路径不调用，缺失时脚本用桩代替。本次运行环境为 Windows / Python 3.11.9。脚本只读固定提交和数据，输出不含完整对话或答案正文。

### 附件清单

| 文件 | 用途 | 来源与许可 | 可公开范围 |
| --- | --- | --- | --- |
| [evidence/verify_constant_abstention.py](evidence/verify_constant_abstention.py) | 核对固定提交；统计类别与字段；用真实官方评分函数对 1,986 道题运行同一个常量回答并输出分类与 Overall | 本次独立编写的原创脚本，按仓库规则以 MITNC-1.0 提供；不内嵌或再分发 LoCoMo 源码/数据 | 完全公开，不含隐私、密钥或未公开题目 |
| [evidence/verify_output.txt](evidence/verify_output.txt) | 固定提交上的完整运行输出，含文件 SHA-256、题数、分类得分和探针 | 本次运行生成，按 CC BY 4.0 提供 | 完全公开，仅含汇总数字、公开短语和哈希 |

### AI 参与与利益关系

本调查的选题、源码阅读、脚本编写、复算与草稿撰写由 AI 助手（DeepSeek）完成；与论文作者、Snap 或 LoCoMo 维护者无利益关系。公开 PR 前由操作者核对正文、附件与预览并确认公开；尚未经过独立第三方人工科学复核。上游代码与数据按 CC BY-NC 4.0 提供，本稿只链接和动态读取，不再分发；论文为 CC BY-NC-SA 4.0。
