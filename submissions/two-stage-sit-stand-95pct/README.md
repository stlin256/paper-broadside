# 正文「坐下任务成功率 95%」无法由表 3 复算（总体为 55/60 = 91.7%）

## 对象与查重

- 论文：Jiang, X.; Zhao, S.; Zhu, Y.; Li, Q.; Zhang, H. *A Two-Stage Reinforcement Learning Framework for Humanoid Robot Sitting and Standing-Up*. **Biomimetics** 2025, 10(11), 783，DOI [10.3390/biomimetics10110783](https://doi.org/10.3390/biomimetics10110783)，2025-11-17 在线发表。
  - 出版商页面：[mdpi.com/2313-7673/10/11/783](https://www.mdpi.com/2313-7673/10/11/783)
  - 开放全文：[PMC12650239](https://pmc.ncbi.nlm.nih.gov/articles/PMC12650239/) · [Europe PMC 全文 XML](https://www.ebi.ac.uk/europepmc/webservices/rest/PMC12650239/fullTextXML)
  - 涉及位置：§5 *Real-World Results* 中「(1) Standing to Sitting」段（页面锚点 `sec5-biomimetics-10-00783`）；表 3（页面锚点 `biomimetics-10-00783-t003`）。
- 版本核对（2026-12-30）：出版商页面未见更正标注；Crossref 该 DOI 的 `updated-by` 为空。以下核对均针对上述在线版本。
- 查重（2026-12-30）：登记库 `registry.json`（78 条）与全部 PR 均无本论文或该 DOI。

## 论文具体说了什么

正文「Standing to Sitting」段原文：

> In general, the sitting task is easier than the sit-to-stand task. Our policy achieves a success rate of 95% on this task.

表 3 的 Sit-down 三行（其余列为 Completion Time，此处略）：

| Environment | Trials | Contact Impulse (N) | Success |
| --- | --- | --- | --- |
| Base environment | 20/10 | 0/37 ± 5 | 18/7 |
| Terrain A | 20/10 | 0/37 ± 5 | 18/9 |
| Terrain B | 20/10 | 0/37 ± 5 | 19/9 |

表 3 表注：「Real-world experimental results across different environments. Contact impulse refers to the estimated impulse applied to the robot's body during external interactions (0–43 N). Completion time is reported as mean ± standard deviation.」

表注与正文都没有说明「A/B」中两个数各指什么。正文称对比对象有三个（本文方法、HoST、Stage II 不含 tracking factor 的变体），并称 HoST 在坐下任务上失败；表 3 没有方法列。

## 如何核对

1. 打开出版商页面，在 §5 找到「Our policy achieves a success rate of 95% on this task」，再对照表 3 的 Sit-down 三行。
2. 表 3 的「A/B」更可能是「无外部扰动 / 有外部扰动」：相邻的 Contact Impulse 一列在六行里都是 0/37 ± 5，对应无扰动时 0 N、有扰动时约 37 N。按此读法，本文方法无扰动 (18 + 18 + 19) / 60 = **55/60 = 91.7%**；有扰动 (7 + 9 + 9) / 30 = 83.3%；合计 80/90 = 88.9%。
3. 若把「A/B」读成「本文方法 / 对照方法」，本文方法同样是 55/60 = 91.7%。无论哪种读法，总体都不是 95%。
4. 逐行看第一个数：18/20 = 90%，18/20 = 90%，19/20 = 95%。表 3 中唯一等于 95% 的是 Terrain B 一行的 19/20。

## 证据能说明什么，还有什么解释可能

- 能说明的：在当前在线版本中，正文给出的 95% 与表 3 的任何一种汇总口径都不一致。若指三种环境的总体，按表 3 应为 91.7%（若把第二个数也计入则为 88.9%）；若只指 Terrain B，正文没有写明。
- 不能说明的：这不表明真机实验本身有误或成功率不可靠。95% 也可能来自表 3 之外的另一批试验（例如未列入表格的重复或不同条件），公开材料无法判断。
- 局限：表 3 的「A/B」记法未定义，分母本身存在歧义；Data Availability Statement 仅写明「原始贡献均包含在文中」，没有逐次试验记录可供核对。
- 修正条件：若作者说明 95% 的计算口径（试验次数、环境、是否含扰动），或提供可复算为 95% 的原始记录，本主张应修正或撤回；若发布更正，按更正后的版本更新。

## 核对范围、工具参与与许可

- 亲自核对：出版商 HTML 全文、Europe PMC 全文 XML（PMC12650239）、Crossref 元数据；上述复算。
- 未做的事：未联系作者；没有可运行的代码或逐次试验记录，未做任何复现实验。
- AI 参与：检索、文本比对与复算由 AI 辅助完成（工具 WorkBuddy，模型 DeepSeek-V4.1-Flash），公开内容由提交人核对确认。
- 利益关系：与论文作者、机构及目标仓库无利益关系；不向第三方举报。
- 许可：本投稿为原创文档，按 MITNC-1.0提供；原创数据按 CC BY 4.0 提供。原论文为 CC BY 4.0，此处仅引用短句与表格数值并附固定链接。
- 附件：无新增附件。
