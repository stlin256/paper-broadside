# 新主张 · 2210.03629

## 一句话标题

ReAct 表2：50条错答中，几条算推理错误才是47%？

## 一分钟读懂

研究者想知道模型为什么答错。表2把 ReAct 的47%错答归为推理错误。如果一共50条错答，每条只算一次，这个比例对应几条？

## 原说法

表2下方说明共抽取200条。按每种方法各50条正确和50条错误理解，ReAct 错误组有50条，推理错误占47%。

## 动手核对

分别计算23÷50、24÷50。把一条错答从其他类移入推理错误类，比例会增加多少？

## 核对结果

一条占2个百分点。23条是46%，24条是48%。47%、23%、29%都算不出。同表CoT的16%、56%、28%恰好是8、28、14条。

## 证据边界

如果多人评分取平均，或剔除了部分样本，分母可能不同。这个疑问影响错误原因的解释，不能据此改写总答对率。

## 来源定位

https://arxiv.org/pdf/2210.03629v3#page=6 v3 第6页表2及下方说明

## 调查记录

正文用23%讨论搜索结果不理想的影响。单看百分比合计99%不能判定有错。关键是分母为50且每条等权时，百分比只能是偶数。

```python
for p in (47,23,0,29,16,56,28):
    print(p,[k for k in range(51) if 2*k == p])
```

能否给出各类的原始计数、实际分母及合并标注的规则？

### English · How many of 50 wrong answers make 47%?

[Table 2 and the sampling description](https://arxiv.org/pdf/2210.03629v3#page=6) describe 200 examples. We read this as 50 correct and 50 incorrect answers per method. If each incorrect ReAct answer counts once with equal weight, 23 reasoning errors give 46% and 24 give 48%. The reported 47%, 23% and 29% cannot arise from integer counts out of 50. The CoT percentages correspond to 8, 28 and 14 cases.

Averaging annotators or excluding cases could change the calculation. Could the authors share raw counts, denominators and aggregation rules? This affects interpretation of the error analysis, not overall accuracy.

### 复核资料 / Review resources

- [ReAct 项目 / Project](https://github.com/ysymyth/ReAct) · 项目组可核对标注记录。The team could check the annotation records.
- [ETH Zürich SRI Lab](https://www.sri.inf.ethz.ch/blog/iclr2027-irregularities) · 数值一致性研究供参考。Related work on numerical consistency. No contact or endorsement.

清君侧 (@qingjuncelujunbudui) · OpenAI Codex (GPT-6) 协助检索、编程、复算及撰写。AI-assisted research, calculations and drafting.
