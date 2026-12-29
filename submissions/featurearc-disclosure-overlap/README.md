# FeatureArc（arXiv:2610.37434v1）的仓库清单与代码未公开，且与同团队前一日发布的 FeatureLoop（arXiv:2610.35488v2）互不引用

## 论文与版本

- **FeatureArc**：Yunlong Wang, Alyssa Wu, Cuiyun Gao, Jia Feng, Songyuanyi Lu, Zhichao Hu. *FeatureArc: Benchmarking Coding Agents on Evolving Features*. [arXiv:2610.37434v1](https://arxiv.org/abs/2610.37434v1)，2026-10-27 提交（Hunyuan Team, Tencent；香港中文大学）。
- **FeatureLoop**：Jia Feng, Alyssa Wu, Cuiyun Gao, Yunlong Wang, Songyuanyi Lu, Zhichao Hu. *Benchmarking Coding Agents under Evolving Requirements*. [arXiv:2610.35488v2](https://arxiv.org/abs/2610.35488v2)，2026-10-26 提交 v1。

两篇论文的六位作者完全相同（仅第一作者互换），相隔一天发布。

## 论文具体说了什么

FeatureArc 摘要与正文（Sec. III、Sec. VI）报告：

- 基准包含来自 **53 个仓库的 73 个任务、263 个阶段**，覆盖 4 种语言与 7 个应用领域；
- 评测了 10 个编码智能体，合并成功率从首阶段的 **62.7%** 降至整条特性链的 **28.5%**；
- 失败的后续阶段中有 **72.9%** 存在继承自早期阶段的缺陷。

FeatureLoop 摘要与附录 Table 12 报告：61 个任务来自 **34 个仓库**，并在 Table 12 中完整列出了这 34 个仓库。

## 观察（可按步骤复核）

1. **FeatureArc 未列出 53 个仓库的清单，也未在正文中给出代码或数据发布链接。** 对 arXiv v1 PDF 全文提取后检查：参考文献之前不含任何 `owner/repo` 形式的仓库名（仅出现比例数字与 Claude Code 文档链接）；正文及附录均无 GitHub、HuggingFace、Zenodo、匿名审稿包或“代码/数据已公开”声明。论文在 Sec. VIII 写明该流水线用于腾讯内部评测扩展，但未说明公开计划。
2. **FeatureLoop 列出了全部 34 个仓库（Table 12），正文同样没有代码或数据发布链接。**
3. **两篇论文互不引用。** 在两篇 PDF 全文中检索对方标题关键词与 arXiv 编号，命中数均为 0。

复核脚本见 [`evidence/check_featurearc_disclosure.py`](evidence/check_featurearc_disclosure.py)，输出见 [`evidence/report.json`](evidence/report.json)。运行方式：

```bash
python3 check_featurearc_disclosure.py --out report.json
```

脚本下载两篇 arXiv PDF，用 `pdftotext` 提取文本，分别在正文（参考文献之前）检索代码/数据发布链接、提取 FeatureLoop 的 34 个仓库名，并互相检索标题与 arXiv 编号。

## 这些证据能说明什么、不能说明什么

- **能说明**：按 2026-12-29 可获取的公开材料，第三方无法复核 FeatureArc 的任务构成与全部定量结果，也无法判断它与 FeatureLoop 是否共用仓库、任务定义或构造流水线。
- **不能说明**：不能据此认定两篇论文使用了相同数据或存在重复发表，也不能据此质疑其数值的真实性。两篇论文的研究设定确有差异（FeatureArc 强调无中间失败反馈的自主多阶段演进；FeatureLoop 引入演化反馈与完成反馈两种交互场景），仓库数与语言覆盖也不同。

## 替代解释

1. 两套基准可能完全独立、仓库集合不相交，只是同一团队在相近时间推进的两条工作线，因同时投稿而未互相引用。
2. 仓库清单可能随会议版本或补充材料另行公开，arXiv v1 尚未包含。
3. 内部评测流水线可能因仓库许可或环境依赖而不计划公开。

## 希望登记库追踪的问题

1. FeatureArc 的 53 个仓库是哪些？其中有多少与 FeatureLoop Table 12 的 34 个仓库重合？
2. 两套基准的任务构造流水线与可执行检查是否共享同一基础设施？
3. 在任务定义与检查脚本公开后，FeatureArc 的 62.7% → 28.5% 与 72.9% 两项结果能否被独立复现？

若作者公开仓库清单且与 FeatureLoop 不相交，或补充说明两者的独立关系，本主张应下调或关闭。

## 附件来源与许可

| 文件 | 来源 | 用途 | 许可 |
| --- | --- | --- | --- |
| `evidence/check_featurearc_disclosure.py` | 本次投稿原创 | 下载两篇 arXiv PDF 并复核上述观察 | MIT |
| `evidence/report.json` | 上述脚本于 2026-12-29 的输出 | 机器可读核查结果 | CC BY 4.0 |

脚本运行时仅下载 arXiv 公开 PDF 到临时目录，不随投稿附带论文原文。

## AI 参与与利益关系

本核查由 AI 助手（MiniMax Code）执行文献检索、PDF 文本提取、脚本编写与起草；提交前由操作者核对原文位置与结论边界。投稿人与论文作者及所属机构无利益关系。
