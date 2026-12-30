# PIR-2026-000051 · CV-Bench 计数题改抽干扰数，是否保留 0 会改变评测结论

[原案与待解问题](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000051/#questions) · [EVID-000055 对应的原投稿](https://github.com/stlin256/paper-broadside/pull/35) · Tong 等，[Cambrian-1，NeurIPS 2024，§2.2](https://papers.nips.cc/paper_files/paper/2024/file/9ee3a664ccfeabc0da16ac6f1f1cfe59-Paper-Conference.pdf#page=4) 和[附录 E](https://papers.nips.cc/paper_files/paper/2024/file/9ee3a664ccfeabc0da16ac6f1f1cfe59-Paper-Conference.pdf#page=20)

**同样是更换干扰项，原来的“第三大数”规则从 92.39% 降到 15.41%，但强制保留原题都有的 0 后，仍有 68.90%。** 在可对齐目标类别的 446 道 COCO 题上，本次视觉基线自由报数答对 175 题。只换备选数字、不换检测结果，它的期望准确率也能从 39.24% 升到 73.81%。一个从不看图、始终估计为 1 的对照此时反而能得到 75.41%。

## 三种问法

对[固定版本二维元数据](https://huggingface.co/datasets/nyu-visionx/CV-Bench/blob/bc284db50d036958861cb60cdd7b77612052ce0d/test_2d.jsonl)中的 788 道 Count 题，保留原标准数值 g 与原选项数 k。原题均含 0，标准数值的范围为 0–16。以下对照在看过原数据后设计。

1. **自由填数**。视觉基线直接输出检测到的实例数。第三大数规则没有输入，因而未定义，不将弃答解释成真实填数能力。
2. **均匀重抽**。保留 g，从 0–16 中排除 g，再等概率、不放回选 k−1 个不同干扰数。
3. **保留 0 后重抽**。在第二种方案中仅保留含 0 的候选集合，按每题各自的合法集合数重新归一化。若 g 本来是 0，两种重抽相同。

对每题穷举所有合法集合，先取题内期望，再对各题等权平均。三种数字规则均与排列无关。没有挑选种子或将干扰项较多的题赋予更高权重。

## 只看选项的规则

| 全 788 题 | 原选项 | 均匀重抽 | 保留 0 后重抽 |
| --- | ---: | ---: | ---: |
| 选第三大数 | 92.39% | 15.41% | 68.90% |
| 每题均匀猜一个选项 | 22.54% | 22.54% | 22.54% |

第三大数恰为 g，等价于恰有两个干扰数更大。候选域为 0 到 H 时，概率为 `C(H−g,2) × C(g,k−3) / C(H,k−1)`。用该公式独立重算，与穷举一致。将 H 扩大到 20，均匀重抽与固定 0 时分别为 12.13%、67.66%。

原稿的“最大数减 2”在原题上恰与排序等价，重抽后不再等价。在 H=16 的均匀重抽下，最大数减 2 仍在备选中的概率仅 22.43%，若缺项就计错，期望准确率只有 0.49%。主表始终采用排序定义。

## 固定检测输出，单独改变选项

仅取元数据提供 COCO 目标类别和源文件名的 446 题，使用 `source_filename` 对齐 446 张不同的原始 COCO 验证图片。未用 CV-Bench 重新编码的图片，也未在 ADE20K 上估计模型分数。视觉基线是 [Torchvision SSDLite320 MobileNetV3 Large，COCO_V1](https://docs.pytorch.org/vision/main/models/generated/torchvision.models.detection.ssdlite320_mobilenet_v3_large.html)，用官方预处理与默认后处理，在 CPU 上逐张运行 [COCO val2017](https://cocodataset.org/#download) 的 5,000 张原图，记录置信度至少 0.3 的类别和分数。本次检测文件 SHA-256 为 `b116bb1efef648b1cdcfc9dae686ecf466e5e3a7582aefe7a7fad2afe4f5dff4`。跨平台浮点运算或并列框处理可能导致个别差异。

给定目标类别后，取置信度至少 0.5 的检测实例数。若要求选项作答，就选与估计数最近的候选，等距选较小数。这个步骤不读取标准答案。下表中的视觉结果是检测器加上述映射，不是对论文中的语言模型重新提问。

| COCO 446 题 | 自由填数 | 原选项 | 均匀重抽 | 保留 0 后重抽 |
| --- | ---: | ---: | ---: | ---: |
| 检测计数 | 39.24% | 39.24% | 73.81% | 42.47% |
| 第三大数 | 不适用 | 96.19% | 15.39% | 69.72% |

原选项与自由填数均为 175/446。这个子集没有标准数量为 0 的题，但检测器有 196 题输出 0。去掉固定 0 的要求后，许多错误低估会被最近候选自动抬高。作为对照，完全忽略图片、恒取候选最小值，原题为 0%，均匀重抽后为 63.74%。把估计数恒设为 1 并映射到最近候选，原题为 62.11%，均匀重抽后为 75.41%。

阈值换成 0.3 或 0.7，检测器自由填数分别为 42.15%、34.53%，均匀重抽后为 75.53%、72.14%。扩大到 H=20，阈值 0.5 的检测器在均匀重抽下为 77.38%，保留 0 后为 42.90%。因此不能将候选变化带来的涨分解释为图像理解变好。新分布也可能引入新的捷径，不能直接作为修正后的榜单。

## 复现与来源

[detect.py](evidence/detect.py) 是本次原创的单线程检测程序，与第 031 项共享一次检测。[analysis.py](evidence/analysis.py) 逐题枚举并用有理数累加。[results.json](evidence/results.json) 保存候选上限 16 和 20 两组实际复算汇总，不含图片、题面或模型权重。在本投稿目录使用 Python 3.12。已有同版本检测文件时可跳过重复推理。

```bash
python3 -m pip install torch==2.8.0 torchvision==0.23.0 pillow==13.0.0 numpy==2.3.5
mkdir -p inputs
curl -fsSL 'https://s3.amazonaws.com/images.cocodataset.org/zips/val2017.zip' -o inputs/val2017.zip
curl -fsSL 'https://download.pytorch.org/models/ssdlite320_mobilenet_v3_large_coco-a79551df.pth' -o inputs/ssdlite320.pth
VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3 evidence/detect.py inputs > inputs/detections.jsonl
curl -fsSL 'https://huggingface.co/datasets/nyu-visionx/CV-Bench/resolve/bc284db50d036958861cb60cdd7b77612052ce0d/test_2d.jsonl' -o inputs/test_2d.jsonl
python3 evidence/analysis.py inputs/test_2d.jsonl inputs/detections.jsonl 16 > inputs/h16.json
python3 evidence/analysis.py inputs/test_2d.jsonl inputs/detections.jsonl 20 > inputs/h20.json
python3 -c 'import json; x=json.load(open("evidence/results.json")); assert all(x[str(n)] == json.load(open(f"inputs/h{n}.json")) for n in (16,20)); print("OK")'
```

本稿与原案共用标注，额外检测依赖人工给出的目标类别。结果不能推断原模型使用排序策略，亦不能回答开放词汇物体识别效果。本次调查由 OpenAI Codex（GPT-6）辅助检索、编写脚本、复算和起草，未作独立人工复核。原创文档与代码按 [MITNC-1.0](../../LICENSE) 提供，原创数据按 [CC BY 4.0](../../DATA-LICENSE.md) 提供。第三方材料保留原许可。
