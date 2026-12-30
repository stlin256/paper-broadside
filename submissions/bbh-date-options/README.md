# BBH 日期理解题只看候选日期就能命中 190/250 题

**不读题干，不做日期运算，只看同一道题的候选日期里，月、日、年各自重复了几次。** 这条规则在 BIG-Bench Hard（BBH）的 Date Understanding 上命中 190 题，选错 19 题，另有 41 题并列。并列全部计错，命中率为 **76.00%**。这里的“命中”指与公开答案键一致。

## 核查的是哪一项能力？

Suzgun 等的 [*Challenging BIG-Bench Tasks and Whether Chain-of-Thought Can Solve Them*](https://aclanthology.org/2023.findings-acl.824/)（Findings of ACL 2023，DOI 10.18653/v1/2023.findings-acl.824）在[附录 A](https://aclanthology.org/2023.findings-acl.824.pdf#page=13) 将这项任务描述为根据上下文回答日期问题。[§3](https://aclanthology.org/2023.findings-acl.824.pdf#page=4) 说明模型一次看到全部选项，按最后答案精确匹配计分。[表 3](https://aclanthology.org/2023.findings-acl.824.pdf#page=7) 列出随机基线 17.2%，三种模型直接作答为 53.6%–63.6%。

作者在 [§8.2](https://aclanthology.org/2023.findings-acl.824.pdf#page=9) 说明了针对部分任务打乱答案顺序的处理，也承认仍可能有未检出的偏差。这里检验的是打乱顺序后仍然存在的一种线索。

## 怎样只靠选项作答？

把每个候选日期与其余候选逐一比较。同月加 1 分，同日号加 1 分，同年加 1 分，三项可累加。选总分唯一最高的日期，若并列就弃答。作答函数只接收日期字符串，不接收题号、字母、题干、答案键或其他题目。

例如[公开题集](https://github.com/suzgunmirac/BIG-Bench-Hard/blob/9ee07bd481feebf959a6b59d61ea57bdcf30964d/bbh/date_understanding.json)第 1 题，六个选项按原顺序得分为 6、8、1、7、5、5。第二项与其他日期同月 3 次、同日号 2 次、同年 3 次，合计 8 分，命中答案键。第 7 题有四项并列，计错。

| 样本 | 唯一最高且命中 | 唯一最高但选错 | 并列 | 并列计错的命中率 |
| --- | ---: | ---: | ---: | ---: |
| 五选一 | 30 | 0 | 8 | 78.95% |
| 六选一 | 160 | 19 | 33 | 75.47% |
| 全部 250 题 | 190 | 19 | 41 | 76.00% |

按每题选项数均匀猜测的期望为 (38/5 + 212/6) ÷ 250 = 17.17%。穷举 38 × 5! + 212 × 6! = 157,200 种题内排列后，每题的最高分日期集合始终不变。

## 只换干扰项会怎样？

把 BBH 的题干、无序候选集合和答案日期与[上游 BIG-bench](https://github.com/google/BIG-bench/blob/092b196c1f8f14a54bbc62f24759d43bde46dd3b/bigbench/benchmark_tasks/date_understanding/task.json) 逐题核对，250 题均匹配。以固定提问短语 `What is the date` 前面的背景文字分组，上游 369 题共有 41 组。每组有 9 种问法、8 个互不相同的答案日期。

保留每题的背景、问题、原答案日期、正确选项位置和选项数。只把干扰项换成同一背景下其余 7 个答案日期中的 4 个或 5 个。五选一有 35 种组合，六选一有 21 种，共 5,782 组。先在每题内对组合取均值，再对 250 题等权平均。

| 选项来源 | 并列计错 | 并列最高项中均匀抽选的期望 |
| --- | ---: | ---: |
| 原始选项 | 76.00% | 81.23% |
| 同背景替换干扰项 | 8.50% | 15.69% |

第二列计分之外，再给出随机打破并列的结果，便于区分分数下降与弃答增多。生成对照时使用了上游答案键。这个对照只测规则对干扰项的依赖，不能当作新题库的有效性验证，也没有在改题后重测模型。

## 反例和范围

- **争议答案。** [BBH Issue #20](https://github.com/suzgunmirac/BIG-Bench-Hard/issues/20) 汇总了 20 道日期题的标注争议。按其中从 1 开始的题号整批排除，不自行改标，仍命中 178/230（77.39%）。
- **同源复查。** 从上游排除 250 道 BBH 题和 [3 道提示示例](https://github.com/suzgunmirac/BIG-Bench-Hard/blob/9ee07bd481feebf959a6b59d61ea57bdcf30964d/cot-prompts/date_understanding.txt)，固定规则命中剩下的 90/116（77.59%）。这些题全部与 BBH 共享背景。筛选规则时已在 BBH 上试过多种相似度，包括比较日期间隔，因此 76.00% 是探索性结果，116 题也不能视为独立题库。
- **模型与规则会分歧。** 对齐作者的 Codex（code-davinci-002）[直接作答](https://github.com/suzgunmirac/BIG-Bench-Hard/blob/9ee07bd481feebf959a6b59d61ea57bdcf30964d/code-davinci-002-outputs/code-davinci-002-direct/date_understanding_few_shot_template_0-255000.json)与[思维链作答](https://github.com/suzgunmirac/BIG-Bench-Hard/blob/9ee07bd481feebf959a6b59d61ea57bdcf30964d/code-davinci-002-outputs/code-davinci-002-cot/date_understanding_few_shot_template_0-255000.json)存档。两份存档各 250 条，末题输入和答案键逐条相符。提取输出中唯一的括号选项字母，缺失计错（思维链第 106 题）。复得 159/250 和 218/250，与表 3 的 63.6% 和 87.2% 一致。在本规则唯一选错的 19 题中，直接作答仍命中 12 题，思维链命中 16 题。

因此，这组选择题的得分可以包含来自候选日期本身的信息。上面的结果不能证明模型使用了该规则，不能把 76 个百分点从模型成绩中扣除，也不涉及训练数据泄漏。要估计模型实际受影响的程度，可对同一模型和同一题干配对测试原选项、替换选项与无选项作答。

## 复核与材料

唯一附件 [check_dates.py](evidence/check_dates.py) 是本次编写的 Python 标准库脚本。可公开，按仓库 MITNC-1.0 提供。原始题目、提示和模型输出均仅链接，不随稿分发。链接和脚本固定到 BBH `9ee07bd` 和 BIG-bench `092b196`，输入按 SHA-256 核对。

在正文所在目录运行 `python3 evidence/check_dates.py --fetch`，程序从 GitHub 读取五份公开文件。离线时按上文链接下载原始文件，依次保存为 `date_understanding.json`（题集）、`date_understanding.txt`（提示）、`task.json`（上游）、`direct.json` 和 `cot.json`（两份存档），再运行 `python3 evidence/check_dates.py --local 文件所在目录`。

OpenAI Codex（GPT-6）完成选题、资料核对、规则探索、脚本编写、计算及初稿撰写。实测使用 Python 3.12.16 离线运行。核对了正式论文、两个仓库的固定版本及公开勘误讨论，未重新调用模型，未逐题独立裁定日历真值。

同一论文已登记的 [PIR-2026-000049](https://github.com/stlin256/paper-broadside/blob/main/data/cases/community-pr31-32.json) 和 [PIR-2026-000056](https://github.com/stlin256/paper-broadside/blob/main/data/cases/community-pr56-65.json) 分别涉及几何题和电影推荐。本稿只核查日期选项。
