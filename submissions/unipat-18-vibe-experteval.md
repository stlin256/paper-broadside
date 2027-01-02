# 新主张 · https://unipat.ai/blog/Vibe-Coding-Arena

## 一句话标题

640 题只抽 14 题匿名样就敢吹排名反转？ExpertEval 8 倍采样不对等

## 一分钟读懂

完整复核与存档见 https://bigbenchera.linklyai.page/#p18 。两篇全闭源商业博客一个比一个敢吹：Vibe-Coding-Arena 号称 640 题推翻主流编程排名，主榜却只测 14 题（2.2%）和 4 个匿名模型（A–D），没公式没盲测没开源；隔壁 ExpertEval 标准微调打不过 Claude-Opus-4.6，自家开 8 倍采样聚合反超却不给对手同等待遇，实验三漏放自家底座基线，还少了约 623 条数据。

## 原说法

Vibe-Coding-Arena 称 640 题基准推翻主流编程排名；ExpertEval 称微调方案全面超越闭源旗舰模型。

## 动手核对

第一步，看 Vibe-Coding-Arena 主表实际测了几题（14/640）、模型是否全匿名、有无合成公式与盲测。第二步，核对 ExpertEval 实验 I/II 中标准微调与 8 倍聚合对比条件、实验 III 缺底座基线，并算 3213−90−2500≈623 条未交代语料。

## 核对结果

1）Vibe-Coding-Arena 仅凭 2.2%（14/640）匿名样本且无公式/置信区间/盲测就宣布排名反转；2）ExpertEval 仅靠不对等 8 倍采样反超对手，实验 III 漏报自家底座基线，约 623 条语料去向不明。

## 证据边界

两篇均为全闭源无公开数据代码，只基于博客正文与表格指出其证据远不足以支撑核心宣称。

## 来源定位

https://bigbenchera.linklyai.page/#p18 完整复核与存档汇总；https://unipat.ai/blog/Vibe-Coding-Arena 官网博客主表与第 2.3 节（及同站 ExpertEval 实验 I–III）；https://web.archive.org/web/20260814080857/https://unipat.ai/blog/Vibe-Coding-Arena 网页存档

## 调查记录

- **完整复核专题（含双语对照）**：https://bigbenchera.linklyai.page/#p18
- **2.2% 匿名样本 + 8 倍不对等算力**：两篇全闭源商业博客均无法支撑其核心排名反转或因果超越宣称。
