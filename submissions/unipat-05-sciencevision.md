# 新主张 · https://arxiv.org/abs/2611.04087

## 一句话标题

ScienceVision 开跑车打单车，附录表 14 自证换同款工具榜一变第 4？

## 一分钟读懂

完整复核与存档见 https://bigbenchera.linklyai.page/#p05 。主榜把 GPT-6 Astra 捧上第一，细看配置直接乐了：12 选手里只有 2 款 GPT-6 配 Codex，其余 10 个全发 Claude Code——相当于前两名开跑车、后十名骑单车。附录表 14 早就测穿：换同款工具榜一暴跌 13.4 分掉至第 4；都开跑车冠军是 Claude Opus 5.5。官网还挂着附录 D.2 自承复现不了的旧高分。

## 原说法

主榜报告 GPT-6 Astra（0.5291 / 0.5282）居第一；官网博客沿用更高基线分展示对比排名。

## 动手核对

第一步，看主榜 12 个模型各自配的脚手架（Codex vs Claude Code）。第二步，翻附录表 14 的 8 组同工具配对实验，看控制变量后谁是第一。第三步，核对官网博客分数与附录 D.2 说明。

## 核对结果

1）主榜仅 2 款 GPT-6 用 Codex，其余 10 款用 Claude Code；2）附录表 14 证 Codex 自带 +4.56–13.40 分红利，同工具下原榜一跌至第 4、Claude Opus 5.5 夺冠；3）官网仍挂附录 D.2 亲口承认无法复现的旧高分（+3.2 分），另有 3 处跨页矛盾。

## 证据边界

直接引用论文自身附录表 14 与附录 D.2 数据，不猜动机；把主榜换成控制变量的同工具排名即可澄清。

## 来源定位

https://bigbenchera.linklyai.page/#p05 完整复核与存档汇总；https://arxiv.org/abs/2611.04087 v1 主榜、附录表 14、附录 D.2；https://github.com/UniPat-AI/ScienceVision 官方仓库；https://web.archive.org/web/20270101123124/https://unipat.ai/benchmarks/ScienceVision 官网存档

## 调查记录

- **完整复核专题（含双语对照）**：https://bigbenchera.linklyai.page/#p05
- **附录自己拆穿主榜**：主榜的「榜一」高度依赖 Codex 工具红利，控制同一工具后榜首当场翻转；官网至今舍不得撤下被附录 D.2 否定的虚高旧分。
