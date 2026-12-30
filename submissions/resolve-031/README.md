# PIR-2026-000031 · 在 2,743 张新图上，检测器与物体名规则的准确率差由 −16.33 变为 +21.12 个百分点

[待解问题](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000031/#questions) · [原稿 #3，EVID-000035](https://github.com/stlin256/paper-broadside/blob/02d21a780a98d84421eab2bfaf6f8523478284d1/submissions/pope-popular/README.md) · Li 等，[Evaluating Object Hallucination in Large Vision-Language Models，EMNLP 2023，§5.1–5.2](https://aclanthology.org/2023.emnlp-main.20.pdf#page=6)

**换图后，按物体名作答的规则仍领先。固定检测输出，改为各物体类别内正负题等量后，领先方变成检测器。** 差值均为检测器减规则。这是新增的物体检测基线，不对应原论文表 3 的多模态大模型。

## 规则和样本如何隔离

1. 沿用原稿的五类否定名单。为避免仅靠“冻结”掩盖已有的图像重叠，从 [40,504 条原标注](https://github.com/RUCAIBox/POPE/blob/08d957b917e5a378a2f99d35b6293c536a66298b/segmentation/coco_ground_truth_segmentation.json) 排除 [Popular 原题](https://github.com/RUCAIBox/POPE/blob/08d957b917e5a378a2f99d35b6293c536a66298b/output/coco/coco_pope_popular.json)的 500 张图和全部 COCO val2017 图片，再按至少三类物体筛选，得到 19,427 张参考图。用它们重新统计类别频率、模拟正负题后，负题多于正题的仍只有 bottle、car、chair、cup、dining table。原 3,000 题命中数仍为 2,599。
2. COCO val2017 与原 500 张图有 74 张相交。另取其余照片中至少有三类物体的全部 2,743 张。“新图”仅指未进入上述 500 张图片和本次重新拟合的参考集。该规则最初的设计者已经看过相关数据，不能视为从未接触过的盲测。
3. 按[公开采样规则](https://github.com/RUCAIBox/POPE/blob/08d957b917e5a378a2f99d35b6293c536a66298b/utils.py#L31-L67)，每张新图取标注顺序前三类作正题，按上一步参考集频率取图中缺失的前三类作负题。同频按首次出现顺序。每图六题，共 16,458 题。以字符串 `POPE-031/十进制图号` 的 SHA-256 升序排列，另列前 500 张的等规模对照。
4. 视觉基线是 [Torchvision SSDLite320 MobileNetV3 Large，COCO_V1](https://docs.pytorch.org/vision/main/models/generated/torchvision.models.detection.ssdlite320_mobilenet_v3_large.html)，用官方预处理与默认后处理，在 CPU 上逐张运行 [COCO val2017](https://cocodataset.org/#download) 的 5,000 张原图，记录置信度至少 0.3 的类别和分数。本次检测文件 SHA-256 为 `b116bb1efef648b1cdcfc9dae686ecf466e5e3a7582aefe7a7fad2afe4f5dff4`。跨平台浮点运算或并列框处理可能导致个别差异。 主判定是该类别有任一保留框分数至少 0.5 即答“有”。它只读取图片和类别名，不用正负标签调阈值。以“有”为正类计算 F1。

## 固定预测，分解差距

| 样本 | 题数 | 规则准确率 | 检测准确率 | 准确率差（百分点） | 规则 F1 | 检测 F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 原题与 val2017 相交的 74 张图 | 444 | 89.41% | 68.92% | −20.50 | 89.34% | 55.48% |
| 新图前 500 张 | 3,000 | 85.40% | 69.50% | −15.90 | 85.10% | 56.74% |
| 全部新图 | 16,458 | 86.10% | 69.78% | −16.33 | 85.89% | 57.15% |
| 全部新图，仅保留正负均有的类别 | 12,372 | 81.51% | 81.47% | −0.05 | 71.53% | 62.51% |
| 在这 10 类内进一步配平 | 4,574 | 50.00% | 71.12% | +21.12 | 47.07% | 60.01% |

中间一行很重要。只去掉没有负例的类别，准确率差已经接近零。最后一行再对每类取正负题数较小值 m，按上述哈希顺序各保留前 m 题，共 2,287 对。固定类别答案在每对必然答对一道，F1 则不必等于 50%。配平后检测器的真阳性、假阳性、真阴性、假阴性分别为 991、25、2,262、1,296。

## 对照与限制

在相同类别内随机等量取题而非固定取前 m 题，对每个“类别 × 正负”单元用其原命中率乘 m，求和除以 4,574，得到配平后检测准确率的精确期望 71.46%。仅用前 500 张新图时，配平后 876 题上实际准确率为 71.80%。

将阈值改为 0.3 或 0.7，全部新图的准确率差依次为 −12.81、−19.17 个百分点，固定配平后分别为 +25.47、+17.86。主阈值下 F1 差从 −28.74 变为 +12.93 个百分点。

对照改变了类别构成和各类正负权重，不能把差距变化全归为模型看图能力。配平只剩 10 类，题目共享图片，不能按独立样本估计误差。本次未核验图像语义或重跑原论文中的模型，不能据此调整其得分或排名。

## 复现

在本投稿目录使用 Python 3.12。若已按同一版本运行过关联 CV-Bench 实验，可复用检测文件。

```bash
python3 -m pip install torch==2.8.0 torchvision==0.23.0 pillow==13.0.0 numpy==2.3.5
mkdir -p inputs
curl -fsSL 'https://s3.amazonaws.com/images.cocodataset.org/zips/val2017.zip' -o inputs/val2017.zip
curl -fsSL 'https://download.pytorch.org/models/ssdlite320_mobilenet_v3_large_coco-a79551df.pth' -o inputs/ssdlite320.pth
VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3 evidence/detect.py inputs > inputs/detections.jsonl
curl -fsSL 'https://raw.githubusercontent.com/RUCAIBox/POPE/08d957b917e5a378a2f99d35b6293c536a66298b/segmentation/coco_ground_truth_segmentation.json' -o inputs/annotations.json
curl -fsSL 'https://raw.githubusercontent.com/RUCAIBox/POPE/08d957b917e5a378a2f99d35b6293c536a66298b/output/coco/coco_pope_popular.json' -o inputs/popular.json
python3 evidence/analysis.py inputs inputs/detections.jsonl > reproduced.json
diff -u evidence/results.json reproduced.json
```

[detect.py](evidence/detect.py) 是本次原创检测脚本，校验图片压缩包和权重，单线程运行。[analysis.py](evidence/analysis.py) 复算规则与配平，[results.json](evidence/results.json) 为本次分组统计，不含图片、题目或模型权重。与原案共用 POPE 标注和规则，另与本次第 051 项共用一次检测，不能算作独立重复。本次调查由 OpenAI Codex（GPT-6）辅助检索、编写脚本、复算和起草，未作独立人工复核。原创文档与代码按 [MITNC-1.0](../../LICENSE) 提供，原创数据按 [CC BY 4.0](../../DATA-LICENSE.md) 提供。第三方材料保留原许可。
