# GenEval 的左右关系评分比附录 C.3 多一道方向阈值

Ghosh 等，[GenEval: An Object-Focused Framework for Evaluating Text-to-Image Alignment](https://proceedings.neurips.cc/paper_files/paper/2023/file/a3bf71c7c63f0c3bcb7ff67c67b1e7b1-Paper-Datasets_and_Benchmarks.pdf#page=18)，NeurIPS 2023，附录 C.3，第 18 页「Relative position」。[arXiv v1](https://arxiv.org/pdf/2310.11513v1#page=18)（2023-10-17）也列出了相同的左右判定式。

两个宽度均为 100 像素的检测框，如果 B 的中心在 A 正右方 30 像素，按论文应当通过“B 在 A 右边”的检查。公开评分器在默认参数下判为不通过。即使两框完全分开，只改变垂直间距也能让代码的左右判定翻转。

## 差异在哪里？

以向右为例，设两中心的坐标差为 `x = xB − xA`、`y = yB − yA`，水平容差 `t = 0.1 × (wA + wB)`。附录给出的充分条件是 `x > t`。

[公开函数 relative_position](https://github.com/djghosh13/geneval/blob/af4902f24d3ca90ebbb446dd9891a59e0f82725f/evaluation/evaluate_images.py#L140-L157) 先按轴扣掉容差，再除以**原始**中心距离，要求水平分量严格大于 0.5。[默认系数为 0.1](https://github.com/djghosh13/geneval/blob/af4902f24d3ca90ebbb446dd9891a59e0f82725f/evaluation/evaluate_images.py#L290)。对于本文的像素尺度，向右判定要求

```text
x − t > 0.5 × √(x² + y²)
```

当两中心等高且 B 在右侧时，这等价于 `x > 2t`。所以 `t < x ≤ 2t` 的整段区间都会出现分歧。向左时对称。函数另有极小位移的提前返回判断，不影响下列例子。[evaluate](https://github.com/djghosh13/geneval/blob/af4902f24d3ca90ebbb446dd9891a59e0f82725f/evaluation/evaluate_images.py#L190-L221) 会在期望关系缺失时将该样本判错。

## 用官方提示和合成检测框复核

从[公开元数据](https://github.com/djghosh13/geneval/blob/af4902f24d3ca90ebbb446dd9891a59e0f82725f/prompts/evaluation_metadata.jsonl)的 100 条位置提示中选取全部 27 条向右、19 条向左的提示。每个所需类别各给一个 100 × 100 的框，参考框中心固定为 (200, 200)，另一框按所要求的方向左右平移，再向下平移。下面每个单元格均为通过条数，分母为 46。

| 水平位移绝对值 | 垂直位移 | 论文公式 | [首发代码](https://github.com/djghosh13/geneval/blob/d927da8e42fde2b1b5cd743da4df5ff83c1654ff/evaluation/evaluate_images.py#L155-L235) | [复核时主分支](https://github.com/djghosh13/geneval/blob/af4902f24d3ca90ebbb446dd9891a59e0f82725f/evaluation/evaluate_images.py#L140-L221) |
| ---: | ---: | ---: | ---: | ---: |
| 10 | 0 | 0 | 0 | 0 |
| 30 | 0 | 46 | 0 | 0 |
| 40 | 0 | 46 | 0 | 0 |
| 120 | 0 | 46 | 46 | 46 |
| 120 | 200 | 46 | 0 | 0 |

最后两行的水平间距不变，两框都不重叠。代码计算的水平分量绝对值从 0.833 降至 0.429，跨过 0.5。这个对照排除了仅因框重叠或刚好落在阈值上而产生分歧的解释。

每行把同一种几何配置套在不同类别上，用来验证差异能传到完整的位置判分流程。46 条提示不代表 46 个独立几何观测，也不能据此估计真实图片的失分率。

## 复核脚本

唯一附件 [audit.py](evidence/audit.py) 是本次编写、可公开的脚本。在仓库根目录、已装 NumPy 的 Python 环境下运行。复核环境为 Python 3.12、NumPy 2.3.5。

```bash
python3 submissions/geneval-horizontal-position/evidence/audit.py
```

脚本联网读取上面固定提交的两版评分源码和同一份提示元数据，校验 SHA-256 后只提取并执行 `relative_position` 和 `evaluate` 两个函数，直接传入合成框。附件不包含第三方源码、题目或图像。

## 待澄清之处

额外阈值可能是有意排除方向不明确的斜向布局，附录可能简化了实现。首发代码已有该判断，两版代码同源。检索项目公开讨论时未找到针对该差异的勘误。希望澄清论文报告的位置分数采用了哪条规则。若有原评测的[逐图检测框记录](https://github.com/djghosh13/geneval/blob/af4902f24d3ca90ebbb446dd9891a59e0f82725f/evaluation/evaluate_images.py#L247-L257)，可以固定检测结果，分别统计两种规则下左右提示的通过数。

OpenAI Codex（GPT-6）辅助检索、核对论文与代码、构造反例、编写和运行脚本及撰稿。未运行图像生成或目标检测模型，未重算论文表格。证据只支持文字规则和公开实现会给出不同判定，无法确定对原报告分数、模型排名或人类一致性的影响。
