# 新主张 · https://openreview.net/forum?id=ry9igOb4j3

## 一句话标题

SaaS-Bench 同场考办公，有的给本地全权、有的连文件都不让读写？

## 一分钟读懂

完整复核与存档见 https://bigbenchera.linklyai.page/#p08 。号称公平横评 AI 操作真实办公软件，翻开开源代码 v1.1 直接看傻：Codex 留着完整本地命令行权限，Kimi 却被禁掉全部本地文件读写；浏览器操作里 Playwright 放行网页脚本、Browser-Use 被禁；连步数上限都把「一整个回合」和「单点一下」混着算。早期判分脚本还被截断了一半，官网博客案例 2 甚至把 7+3 算成 9。

## 原说法

论文与官网宣称在同一真实办公基准上跨多框架公平比较前沿模型的工作流能力。

## 动手核对

第一步，对比公开仓库 v1.1 中 Codex 与 Kimi 适配器的工具权限（本地命令行、文件读写）。第二步，对比 Playwright 与 Browser-Use 的脚本执行权限与各适配器步数计数单位。第三步，核对官网博客案例 2 的 `7 + 3`。

## 核对结果

1）Codex 拥有本地命令行全权，Kimi 适配器屏蔽全部本地文件读写；2）Playwright 允许网页脚本执行，Browser-Use 禁止；3）步数上限混用「多动作轮次」与「单次工具调用」；4）早期 v1.0 判分脚本被截断，官网博客案例 2 把 `7 + 3` 算成了 `9`。

## 证据边界

只审计公开仓库代码与博客正文，未重跑闭源商业 API，但各选手起跑线权限与预算不对等已由公开代码直接坐实。

## 来源定位

https://bigbenchera.linklyai.page/#p08 完整复核与存档汇总；https://openreview.net/forum?id=ry9igOb4j3 NeurIPS 2026 论文；https://github.com/UniPat-AI/SaaS-Bench 公开 v1.1 适配器与 v1.0 判分脚本；https://web.archive.org/web/20261212120430/https://unipat.ai/benchmarks/SaaS-Bench 官网存档

## 调查记录

- **完整复核专题（含双语对照）**：https://bigbenchera.linklyai.page/#p08
- **起跑线画歪三米**：不同模型在本地文件读写、命令行、网页脚本与步数口径上全不对等，横向比较缺乏基本控制变量；另官网博客案例 2 出现 `7 + 3 = 9` 的算术硬伤。
