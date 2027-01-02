# 本站编辑示例 · PIR-2026-000032 · EVID-000036

## 一句话标题

要求写 10 次 sneaker，写成 sneakers 算吗？

## 一分钟读懂

IFEval 测试模型能否按指令写作。公开的 GPT-4 回答中，有一条要求至少写 10 次 sneaker（运动鞋）。单数出现了 3 次，复数出现了 14 次。评分程序怎么数，会改变这条指令的结果。

## 原说法

论文表 1 用单词出现次数描述这项任务。第 1219 题要求 sneaker 至少出现 10 次。

## 动手核对

在 sneakers 里找 sneaker。按连续字母匹配，3 次单数加 14 次复数能否达标？如果两侧必须是单词边界呢？

## 核对结果

按子串计数是 17 次，只算完整单词是 3 次。复算全部 42 条同类指令，通过数从 38 条降至 35 条，差异均来自复数。

## 证据边界

表 1 没写复数算不算。若允许词形变化，计入复数有合理解释。这里数单条指令，不能据此改写整题成绩、论文总分或模型排名。

## 来源定位

https://arxiv.org/pdf/2311.07911v1#page=3 Zhou 等，v1 表 1。https://github.com/stlin256/paper-broadside/blob/40699ef8828ffdde8031c2430bb2a368065746cc/submissions/ifeval-keyword-frequency.md @Hyatzy 整理，原核查稿第 1219 题与复算步骤，原创统计 CC BY 4.0。

## 调查记录

### 计数依据

按完整题目匹配 541 份公开回答，保留 39 道题里的 ==42 条词频指令==。两次复算只改变单词边界，阈值、比较方向和大小写处理保持一致。

| 题号 | 要求 | 子串 | 完整单词 |
| --- | --- | ---: | ---: |
| 1203 | war 至少 8 次 | 15 | 7 |
| 1219 | sneaker 至少 10 次 | [[蓝\|17]] | [[橙\|3]] |
| 3345 | robber 至少 2 次 | 2 | 0 |

### 为什么还要看复数

三处差异都来自复数。[[绿|若允许词形变化，原判定有合理解释。]] 同一题可能有多项指令，不能从这三处变化推出整题成绩。

本站用 AI 根据 @Hyatzy 的已有核查稿制作样例，核对 Google Research 提交 b7f2223 并复算。未重新运行模型。图按两种判定组合重绘，代码和题目归原作者。

## 证据摘抄

### 原文 · 文本
来源 https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/data/input_data.jsonl#L40
定位 Google Research · b7f2223 · 输入文件第 40 行，题号 1219
批注 这条要求给出了词形和次数。它没有说明复数是否也算一次。
~~~
The word ⟦sneaker⟧ should appear 10 or more times in your response.
~~~

### 对照 · 代码
来源 https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/instructions.py#L804-L805
定位 Google Research · b7f2223 · instructions.py 第 804–805 行
批注 这里传入关键词本身。对本例的英文字母串，查找不会要求词尾紧跟空格或标点。
~~~
    actual_occurrences = len(re.findall(
        ⟦self._keyword⟧, value, flags=re.IGNORECASE))
~~~

### 差异 · 图片
来源 https://github.com/stlin256/paper-broadside/blob/40699ef8828ffdde8031c2430bb2a368065746cc/submissions/ifeval-keyword-frequency.md
定位 @Hyatzy · 40699ef · 同一批回答，两种计数
批注 框内三条从通过变为未通过，分别涉及 war、sneaker 和 robber。另有 35 条均通过，4 条均未通过。
配图 evidence/counts.png
选区 77.3 33 5.4 39

## 互动配图

![全程显示 · 每格一条指令，按判定组合重排。本站据 @Hyatzy 核查统计重绘，CC BY 4.0。](evidence/counts.png)
