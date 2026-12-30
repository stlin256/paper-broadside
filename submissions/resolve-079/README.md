# PIR-2026-000079 · 固定公开检测框，GenEval 左右关系有 597/4,278 条从不通过变为通过

[任务](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000079/#questions) · [原投稿 #98，EVID-000083](https://github.com/stlin256/paper-broadside/pull/98) · [GenEval，NeurIPS 2023，附录 C.3 第 18 页](https://proceedings.neurips.cc/paper_files/paper/2023/file/a3bf71c7c63f0c3bcb7ff67c67b1e7b1-Paper-Datasets_and_Benchmarks.pdf#page=18)

原案用合成框证明两种规则可能分歧。本次回答固定真实检测框后相差多少。使用 **Bonsai Image 4B 后续独立评测**的[公开存档说明](https://github.com/OnePunchMonk/bonsai-image-eval/blob/5ce9976ed7d2649a08bd909e6c0d3f5ffc6c8b57/README.md)、[评分入口](https://github.com/OnePunchMonk/bonsai-image-eval/blob/5ce9976ed7d2649a08bd909e6c0d3f5ffc6c8b57/code/score.py)和[46 份逐图结果](https://github.com/OnePunchMonk/bonsai-image-eval/tree/5ce9976ed7d2649a08bd909e6c0d3f5ffc6c8b57/results/runs)。这些数据不属于 GenEval 论文的原始实验。论文制表时使用了哪个判据，仍待作者的版本或日志确认。

## 一个可以单独复核的运行

在 [ref_fp16_r512](https://github.com/OnePunchMonk/bonsai-image-eval/blob/5ce9976ed7d2649a08bd909e6c0d3f5ffc6c8b57/results/runs/ref_fp16_r512/results.jsonl) 中，100 道位置提示各有 4 条记录。只看其中 46 道左右关系提示，**代码通过 103/184 条，附录公式通过 134/184 条，增加 31 条**。两边均保留缺失目标的 20 条失败记录。

以[文件第 1516 行](https://github.com/OnePunchMonk/bonsai-image-eval/blob/5ce9976ed7d2649a08bd909e6c0d3f5ffc6c8b57/results/runs/ref_fp16_r512/results.jsonl#L1516)为例，目标框与参照框在垂直方向相隔 70 像素。目标中心在参照中心左方 69 像素，水平容差是 0.1 × (512 + 170) = 68.2 像素，符合附录向左条件。两中心纵向差为 268 像素，扣完容差的水平余量只有 0.8 像素，除以中心距离后约为 0.0029，未达到代码要求的严格大于 0.5。

## 全部公开运行

固定上述提交，取 `results/runs/*/results.jsonl` 全部 46 个文件。每份都含同样的 100 道位置提示，27 份每题 1 条、5 份每题 2 条、14 份每题 4 条。先将每条提示的元数据与 [GenEval 官方清单](https://github.com/djghosh13/geneval/blob/af4902f24d3ca90ebbb446dd9891a59e0f82725f/prompts/evaluation_metadata.jsonl) 对齐，读取已经过滤和排序的 `details`，逐条回放[公开评分器](https://github.com/djghosh13/geneval/blob/af4902f24d3ca90ebbb446dd9891a59e0f82725f/evaluation/evaluate_images.py#L140-L221)。全部 9,300 条位置记录的判定与各自存档 `correct` 一致。

横向统计只保留每组的 19 道向左和 27 道向右提示。两套判据都取每类首框，任一所需类别缺失则均记失败。只将公开代码的方向条件替换成附录的水平不等式；不改变框、标签、目标筛选或阈值系数。没有将上下关系纳入差值。

| 方向 | 记录数 | 代码通过 | 附录通过 | 新增通过 | 反向变化 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 左 | 1,767 | 789 | 1,014 | 225 | 0 |
| 右 | 2,511 | 824 | 1,196 | 372 | 0 |
| 合计 | 4,278 | 1,613 | 2,210 | 597 | 0 |

按记录等权，分别为 37.70% 和 51.66%，差约 13.96 个百分点。1,300 条缺失至少一类目标，均留在分母。新增通过的 597 条中有 34 条的两个首框完全分开（至少一轴的投影严格分离）。这不证明新判定更符合人的视觉判断。

46 份记录里 40 份通过数上升，6 份不变。先在各自文件内计算变化、再对文件等权平均，增加 11.33 个百分点。两种均值回答的问题不同。多次运行共用题目，部分还共享模型和种子，不能合称 4,278 个独立样本，也不能视为原论文分数的校正量。

## 交叉核验与重现

从期望的水平方向看，令 x 为有符号水平位移，y 为垂直位移，w 为两框宽度和。附录条件为 `x > 0.1w`。代码还要求 `x − 0.1w > 0.5√(x²+y²)`。本批所用框的像素边界都是整数，因此可将条件改写成整数运算，先要求 `s = 5(2x) − w > 0`，再比较 `4s² > 25((2x)²+(2y)²)`。两目标都存在的 2,978 条中，整数式与实际评分器没有一处不符。反向变化为零也符合条件的包含关系。

- [audit.py](evidence/audit.py) 是本次原创脚本。下载两个固定版本的官方文件及选定的公开结果，核验摘要后只执行 GenEval 的 `relative_position` 和 `evaluate` 定义，不运行第三方仓库的模型或云端作业。
- [counts.csv](evidence/counts.csv) 是本次逐文件统计，含源文件 SHA-256、覆盖、通过数和判定变化。用 `gain` 列之和除以 `horizontal` 列之和得按记录等权的比例变化；逐行计算两列比值再取平均得按文件等权的变化。未附原图、逐图结果、提示或第三方代码。

在本投稿目录用 Python 3.12 与 NumPy 2.3.5 执行。可先核对一份；完整运行读取约 29 MB 的结果文件。

```bash
python3 -m pip install numpy==2.3.5
python3 evidence/audit.py --only ref_fp16_r512
python3 evidence/audit.py > reproduced.csv
diff -u evidence/counts.csv reproduced.csv
```

本次沿用原案的判据和官方代码，新增第三方逐图输出。未重跑图像生成、目标检测或人工标注。投稿账号也提交了原案，不能计作不同投稿人的独立复核。本次调查由 OpenAI Codex（GPT-6）辅助检索、编写脚本、复算和起草，未作独立人工复核。原创文档与代码按 [MITNC-1.0](../../LICENSE) 提供，原创数据按 [CC BY 4.0](../../DATA-LICENSE.md) 提供。第三方材料保留原许可。
