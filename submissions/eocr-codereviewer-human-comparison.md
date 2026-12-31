# 新主张 · arXiv:2606.13175v1

## 一句话标题

称AI评审不输人类，所引论文没给出人类评论得分

## 一分钟读懂

AI 能否代替人审查代码？《The End of Code Review》认为可以，并举 CodeReviewer 为例，称它的评论质量至少可与受过训练的人类审查者相比。核对所引原论文：6 名程序员给 100 个挑选出的样本打分，参考评论和各模型评论都打了，但结果表只列 4 个模型，没有人类评论那一行。读者因此无法从所引论文判断模型与人谁高谁低。这不表示模型一定不如人，也不涉及后来更强的模型。

## 原说法

第 III-B 节称，Li 等人证明 CodeReviewer 能写出可操作的行内评论，在评测集相当一部分样本上，质量至少可与受过训练的人类审查者相比。

## 动手核对

原论文第 6.2 节写明：6 名程序员给参考评论和各模型评论打分。表 5 的人工评测共 4 行：Transformer、T5、CodeT5、CodeReviewer。请找出代表人类评论得分的那一行，再想一想：CodeReviewer 的信息量 3.60、相关性 3.20（满分 5），是和谁比出来的？

## 核对结果

转录自原表：没有人类评论那一行，也没有逐样本对比人机的比例。正文的比较对象是基线模型，称两项分数约高 20%。v1、v2 均如此。所引论文不支持“至少可与人类相比”这句话。

## 证据边界

人类参考评论打过分，作者可能有未公开的数据；若该分数不高于模型且覆盖相应样本，判断需修改。同句还引了别处的工作时另当别论；本稿只核对单引此文的这一句，未重做实验，也不评价全文结论。

## 来源定位

https://arxiv.org/abs/2606.13175v1 第 III-B 节（PDF 第 3 页），单引文献 [11] 的 “Li et al. demonstrate … significant fraction of the evaluation set” 一句；原论文 https://arxiv.org/abs/2203.09095v2 第 6.2 节与表 5

## 调查记录

### 版本与访问

2026-12-31 读取。被查论文 arXiv:2606.13175v1（仅有 v1），PDF SHA-256 `952939dd96198ee9c9d1814f0b55ee669dc96cc777820932db11641b9cee8d8d`。所引论文 arXiv:2203.09095v2，PDF SHA-256 `f858a316fc7699e6ba4c5c030c8183c11eb5e3364413ab1fe8e1e01c791273b1`；另查 v1（含附录）。

### 原文

被查句子：“Li et al. demonstrate that CodeReviewer produces actionable inline comments at quality that is at least comparable to those of trained human reviewers on a significant fraction of the evaluation set [11].”

所引论文第 6.2 节：“we invite 6 professional sophisticated programmers to score the reference comment and generated comments of each model”。表 5 人工评测列（信息量 / 相关性）：Transformer 3.08 / 2.50，T5 2.54 / 1.62，CodeT5 3.03 / 2.40，CodeReviewer 3.60 / 3.20。

样本是先从测试集随机取 300 条，再人工挑出 100 条代码改动和评论质量高的样本。

### 查过的反证

- v2 正文、v1 正文与附录中检索 human、reference comment、Table 5、Appendix，未见参考评论得分。v1 附录是评分细则和生成示例。
- 被查论文引言与第 IV-B 节也有类似说法，并同时引 [11] 和 [12]。本稿不对 [12] 下结论。
- 未查 ACM 正式版是否另附数据，未查代码仓库，未联系两篇论文作者。

### 推翻条件

所引论文任一版本、附录或配套材料给出同一批样本上的人类评论得分或逐样本对比，且支持该句。

### AI 参与与利益关系

由投稿人发起，Anthropic 的 Claude（Claude Code）完成检索、阅读、核对与起草。投稿人尚未逐项核对原文，因此本 PR 以 Draft 提交。Claude 的开发方 Anthropic 提供 AI 代码评审产品，对“AI 能否代替人工评审”这一话题可能有利益关系。

### 互动核对记录

2026-12-31 在站点投稿页本地预览：依次切换“原说法”“动手核对”“揭晓结果”，内容与上文一致，局限和来源三步都可见；点击“复制证据卡”（拦截剪贴板读取内容），得到标题、导读、三步、证据边界和来源定位。由 AI 操作，操作者未复看。预览时“调查记录”栏用的是占位文字。
