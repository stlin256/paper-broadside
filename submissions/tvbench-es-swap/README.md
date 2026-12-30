# TVBench 第一人称动作排序题仅凭当题选项可答对 152/200

视频里的动作按什么顺序发生？TVBench 的 Egocentric Sequence（ES）让模型从四条序列中选一条。对作者[推荐的冻结版][card]，**不看视频、题干、文件名或其他题，只找唯一无法通过交换两个动作变成其余任一选项的序列，就能答对 152 题，答错 13 题，弃答 35 题。** 全部 200 题作分母，准确率为 76.0%。

## 核查哪项主张

Cores 等的 [*Lost in Time: A New Temporal Benchmark for VideoLLMs*][bmvc]（BMVC 2025）在[第 8–10 页的策略 2、§5.2 和表 5][paper]讨论如何降低文本偏差。[arXiv:2410.07752v4][abs]（2026-11-26）[§5.1][design] 说明模板旨在让文字本身不足以确定答案，[§5.3][vision] 根据纯文本模型接近随机水平的表现讨论视觉输入的必要性。[表 5][table] 的 ES 列中，均匀随机为 25.0%，五个纯文本模型为 23.5% 至 28.5%。

**ES 选项间的排列关系本身能否识别标注答案？** 即使受测模型的成绩接近随机，选项仍可能包含模型没有利用的线索。

## 如何只用一题作答

[v4 附录 A.2.1 的 ES 段落][appendix]描述了从正确顺序交换两个动作来生成干扰项的做法。[作者的输入模板][template]把四个候选字符串完整展示给模型，按字符串与 `answer` 相等确定正确位置。

1. 只取[冻结版 ES 文件][data]当题的 `candidates`。用英文逗号加一个空格拆分动作。每题四个选项互不相同，包含相同的动作，各动作重复的次数也相同。
2. 逐对比较四条序列。若恰有两个位置不同，且两处动作对调后完全一致，称这两项互为邻居。两处无需相邻。
3. 若恰有一项没有邻居，就选它。否则弃答。生成预测后才用 `answer` 判分。脚本逐题遍历全部 24 种选项顺序，选中的文本或弃答状态均不变。

例如，按 JSON 数组从 1 编号，第 3 题四项的邻居数为 `[0,1,2,1]`，规则答对。第 14 题为 `[0,2,1,1]`，规则答错。第 1 题为 `[3,2,1,2]`，规则弃答。

| 标注答案能通过一次交换变成几个干扰项 | 0 个 | 1 个 | 2 个 | 3 个 |
| --- | ---: | ---: | ---: | ---: |
| 题数 | 152 | 27 | 17 | 4 |

若每个干扰项都从同一正确序列单独交换一次生成，正确项应有三个邻居。实测 600 个干扰项中只有 **73 个**满足这个条件。其余 527 个与这种具体读法不符。附录也概括为随机修改，可能涉及连续交换或后续修订。仅凭成品无法还原生成过程。

## 版本对照和适用范围

- **版本影响很大。** 同一规则在[2024-10-11 初版][first]的 200 行全部弃答。按数组位置对照两版，题干和视频路径末段逐行相同。在 159 行中，只有冻结版正确项所在位置的候选文本发生变化，另外三项原位保留，旧版该位置也与旧答案相符。冻结版的 152 次命中全部出自这 159 行。旧版文件名有重复，这只描述文件差异，不据此认定两版视频相同或哪版标注更准确。
- **跨题统计是另一种条件。** 若可同时读取全部题的选项，在其余 199 题中逐字统计当题各选项出现的题数，选唯一最高者，可答对 200/200。核对标签后可见，25 种正确序列各出现于另外 7 题，任一干扰项最多出现于另外 2 题。这项结果依赖整批选项，单题的 76.0% 无此依赖。重复序列也意味着不能把 200 行视为 200 个独立动作模板。
- **解释限于公开文件。** [2024-12-23 修订版][revision]和[2026-12-21 快照][recent]的 ES 文件均与冻结版逐字节相同。[社区讨论 #4][discussion]涉及其他子任务的重复样本。查阅数据卡、[项目问题列表][issues]及论文更新，未找到对上述 ES 现象的专门说明。若有不同评测快照、动作拆分规则或候选生成代码，可据此重算并调整适用范围。

没有查看原视频、运行模型或复现论文总榜。以上观察不能证明模型实际采用该规则、训练时见过题、论文分数失实或其他子任务也有相同偏差。建议后续版本在发布前用相同的单题规则和跨题统计做对照，并报告重新生成选项后的结果。

## 复核与披露

唯一附件为原创[复算脚本](evidence/check.py)，可按仓库 MITNC-1.0 公开。脚本只用 Python 标准库，下载上述冻结版和初版 JSON，校验 SHA-256 后输出汇总。在本文所在目录任选一种方式运行，实测使用 Python 3.11.9。第三方材料仅链接，未附题库、视频、视频路径清单或逐题答案。原创统计按仓库数据许可 CC BY 4.0 提供。

```sh
python evidence/check.py
# 离线运行
python evidence/check.py frozen.json initial.json
```

OpenAI Codex（GPT-6）完成选题、查重、来源比对、编程、复算与起草。规则是在查看公开数据和标签、试过多种距离及频次规则后选定的，未在独立留出集检验。另用枚举交换的实现交叉核算，所用数据相同，未获独立团队复现。利益关系和操作者核对情况见 PR。

[bmvc]: https://bmvc2025.bmva.org/proceedings/857/
[paper]: https://bmva-archive.org.uk/bmvc/2025/assets/papers/Paper_857/paper.pdf#page=8
[abs]: https://arxiv.org/abs/2410.07752v4
[design]: https://arxiv.org/html/2410.07752v4#S5.I2.i1.p1
[vision]: https://arxiv.org/html/2410.07752v4#S5.SS3.p3
[table]: https://arxiv.org/html/2410.07752v4#S5.T5
[appendix]: https://arxiv.org/html/2410.07752v4#A1.SS2.SSS1.p6
[template]: https://github.com/daniel-cores/tvbench/blob/c3543228c873a56e835221467ff5e3b728d0785c/vqa_dataset.py#L131-L142
[card]: https://huggingface.co/datasets/FunAILab/TVBench/blob/a99b89646068ea4058d5dc3b5c491efa3f9cd9f5/README.md#L106-L117
[data]: https://huggingface.co/datasets/FunAILab/TVBench/resolve/1d933b2aced8da5d6b315bb6a37807d126e05526/json/egocentric_sequence.json
[first]: https://huggingface.co/datasets/FunAILab/TVBench/resolve/4501d2f1152782217d1dc4eaccceb558b067805b/json/egocentric_sequence.json
[revision]: https://huggingface.co/datasets/FunAILab/TVBench/resolve/ad7968f6e376cd1fa70ab344174cc9bd81b042ef/json/egocentric_sequence.json
[recent]: https://huggingface.co/datasets/FunAILab/TVBench/resolve/a99b89646068ea4058d5dc3b5c491efa3f9cd9f5/json/egocentric_sequence.json
[discussion]: https://huggingface.co/datasets/FunAILab/TVBench/discussions/4
[issues]: https://github.com/daniel-cores/tvbench/issues?q=is%3Aissue
