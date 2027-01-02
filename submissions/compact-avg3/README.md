# 新主张 · 2611.25673

## 一句话标题

CompAct-Bench 表13：99次成败试验，62.1%怎么来的？

## 一分钟读懂

把长对话压短后，智能体还能完成多少编程题？第一组33题，如果每题试3次，一共99次。成功几次才会显示62.1%？

## 原说法

表11列出33、31、32道编程题。按公式6的 Avg@3，每题续跑3次，每次只算成败。表13的 DeepSeek V4 Pro 首组报62.1%。

## 动手核对

先不看答案。用61和62分别除以99，乘100后保留一位小数。哪个能得到62.1%？

## 核对结果

61次是61.6%，62次是62.6%。按每题3次等权计算，三组的62.1%、72.6%、82.8%和汇总72.4%都无法得到。汇总与分组相关。

## 证据边界

每题两次或六次都能解释这些数。实际次数、排除规则和权重有待核对。仅凭表格无法判断原因、意图或谁获益。

## 来源定位

https://arxiv.org/pdf/2611.25673v1#page=29 v1 第29页表13，题数见表11，规则见公式6

## 调查记录

按每题三次计算，三组分母分别为99、93、96，合计288。这是根据方法推算的次数。我们没有实际运行日志。

如果每题两次，三组分别成功41、45、53次，则41/66、45/62、53/64和合计139/192均吻合。将各分子和分母同时乘3也吻合。这些是假设算例。下方程序会列出所有可能的成功次数，包含恰好位于舍入边界的情况。

```python
for n, p in [(33,621),(31,726),(32,828),(96,724)]:
    for repeat in (3,2,6):
        t = repeat*n
        print(n,repeat,[k for k in range(t+1) if 2*abs(1000*k-p*t)<=t])
```

能否公开这96题每题的成功次数、有效运行次数和权重？这能帮助读者核对编程成绩，并判断复算置信区间还需哪些信息。若我们读错了公式，也欢迎指出原文位置。

### English · How can 99 binary trials yield 62.1%?

Table 13 reports 62.1% for DeepSeek V4 Pro on the first coding subset. As we read Table 11 and Eq. 6, 33 tasks with three equally weighted pass/fail runs each imply 99 trials. We do not have the run logs.

Try dividing 61 and 62 by 99. With 61 successes the score rounds to 61.6%. With 62 it jumps to 62.6%. No integer count falls in between.

The three scores (62.1%, 72.6%, 82.8%) and their subtotal (72.4%) cannot be reproduced with denominators of 99, 93, 96 and 288 respectively. The subtotal depends on the same three groups.

Two or six runs per task would fit. For example, 41/66, 45/62 and 53/64 give 139/192 overall. These are hypothetical counts. The table alone cannot establish the cause, intent or whether any model benefited.

Could the authors share successes, valid attempts, exclusions and weights for each of the 96 coding tasks? That would help readers verify the scores and assess what else is needed to reproduce the confidence intervals. Corrections to our reading are welcome.

### 可核查的原始材料 / Sources

- [表 13 / Table 13](https://arxiv.org/pdf/2611.25673v1#page=29)
- [表 11 / Table 11](https://arxiv.org/pdf/2611.25673v1#page=26)
- [公式 6 / Eq. 6](https://arxiv.org/pdf/2611.25673v1#page=20)
- [项目网站数据 / Project data](https://github.com/compaction-eval/CompAct-Bench/blob/138e4e42f1ff55053452975658f6213c7ac0c3c8/script.js#L78)

### 谁能查哪一步 / Scope of review

- [CompAct-Bench · 复旦 / 腾讯混元 / 清华深圳](https://compaction-eval.github.io/CompAct-Bench/) · 项目组能核对每题成功数、有效次数及权重。 The project team can check wins, attempts and weights per task.
- [SWE-bench](https://www.swebench.com/SWE-bench/) · 可检查测试如何判定代码通过。论文作者负责汇总续跑结果。 Researchers can review how patches pass tests. The paper team aggregates the continuations.
- [DeepSeek / Anthropic](https://arxiv.org/pdf/2611.25673v1#page=5) · DeepSeek 压缩历史，Claude Opus 4.8 接手编程。仅凭模型名无法归责。 DeepSeek compressed the history. Claude Opus 4.8 resumed coding. Model names alone do not identify the cause.
- [ETH Zürich SRI Lab](https://www.sri.inf.ethz.ch/blog/iclr2027-irregularities) · [官方入口 / Channel](https://www.sri.inf.ethz.ch/contact/) · 可参考该组研究数值异常的方法。 The lab’s work offers a comparison for checking counts and rounding.
- [PubPeer](https://pubpeer.com/guidelines) · [官方入口 / Channel](https://pubpeer.com/) · 可按论文编号查找已有讨论。 Search by paper ID before posting a verifiable observation with sources.

仅列公开资源。未联系，无背书。 / No contact or endorsement.

清君侧 (@qingjuncelujunbudui) · OpenAI Codex (GPT-6) 协助检索、编程、复算及撰写。AI-assisted literature review, coding, checks and drafting.
