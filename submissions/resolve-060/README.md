# PIR-2026-000060 · 等量抽取正例较短、等长和较长的 ADD 题后，两个模型的准确率如何变化？

[原问题](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000060/#questions) · [原稿 EVID-000064](https://github.com/stlin256/paper-broadside/blob/691967bf30d0a507f0494f4ec93067480096e82d/submissions/sugarcrepe-add-length/README.md) · Hsieh 等，[SugarCrepe，NeurIPS 2023，§4.2](https://proceedings.neurips.cc/paper_files/paper/2023/file/63461de0b4cb760fc498e85b18a7fe81-Paper-Datasets_and_Benchmarks.pdf#page=5) 和[表 6](https://proceedings.neurips.cc/paper_files/paper/2023/file/63461de0b4cb760fc498e85b18a7fe81-Paper-Datasets_and_Benchmarks.pdf#page=9)

**按三种长度关系等量抽样，GPT-4V 公开存档的期望准确率由 91.63% 降到 90.55%，本次运行的 CLIP ViT-B/32 由 75.13% 升到 76.70%。** 两者都没有长度规则那样的大幅下降。等长题只有 8 道，删去其中一道便可能改变前者的变化方向，不能从这批题推断总体提升或退化。

## 如何配平

合并 [ADD-OBJ](https://github.com/RAIVNLab/sugar-crepe/blob/0047054b243992f0fad63d6f64f7544862daf846/data/add_obj.json) 和 [ADD-ATT](https://github.com/RAIVNLab/sugar-crepe/blob/0047054b243992f0fad63d6f64f7544862daf846/data/add_att.json)。沿用原稿的 Unicode 字符数，保留空格与标点。以正确描述相对错误描述较短、等长、较长分层，各有 2,726、8、20 题。

主对照是在三层内各均匀无放回抽取 8 题。每层抽出的平均命中率的期望就是整层命中率，因此三层命中率的算术平均给出所有等量抽样的精确期望，不需要挑一次有利的随机抽样。另固定一个可重建的 24 题样本，按字符串 `PIR060/子集名/JSON键` 的 SHA-256 升序在每层取前 8 个，选择时不看模型结果。下表最后一列是这一次的实际得分，和期望是两种不同的量。

| 答题方式 | 较短 /2726 | 等长 /8 | 较长 /20 | 原分布 | 等量期望 | 变化（百分点） | 固定样本得分 /24 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 总选短句，平局计错 | 2726 | 0 | 0 | 98.98% | 33.33% | −65.65 | 8 |
| GPT-4V 正例在前 | 2439 | 6 | 18 | 89.43% | 84.82% | −4.61 | 20 |
| GPT-4V 负例在前 | 2557 | 8 | 19 | 93.83% | 96.27% | +2.44 | 24 |
| GPT-4V 两顺序均值 | 2498 | 7 | 18.5 | 91.63% | 90.55% | −1.08 | 22 |
| GPT-4V 两顺序都答对 | 2361 | 6 | 17 | 86.56% | 82.20% | −4.36 | 20 |
| CLIP ViT-B/32 | 2047 | 6 | 16 | 75.13% | 76.70% | +1.57 | 15 |

变化用未舍入的准确率相减。GPT-4V 两种顺序取平均时每题可能贡献半分。严格的短句规则在等长层全部失败，若改为平局随机选，三层等权期望为 50%。

## 哪些比较最不稳定？

1. 每次只从等长层去掉一题，再对三层均值赋同样权重。GPT-4V 两顺序均值的范围是 89.95%–92.33%，CLIP 为 75.51%–80.27%。这只是逐题敏感性范围。
2. 按子集分别配平，ADD-OBJ 上 GPT-4V 从 91.59% 变为 89.66%，CLIP 从 77.01% 变为 77.25%。ADD-ATT 上分别从 91.76% 变为 97.24%、从 69.51% 变为 73.17%。后者只有一题等长、两题正例较长，不能当作稳定的模型差异。
3. 合并后配平还会改变两个子集各自的权重。原题、原图和两种顺序共用，观察结果无法隔离长度本身的因果效应，也不表示模型没有利用长度。

## 来源、复核及附件

GPT-4V 使用作者的[两种顺序存档](https://github.com/RAIVNLab/sugar-crepe/tree/0047054b243992f0fad63d6f64f7544862daf846/gpt-4v-results)，核对题号、文件名、两条描述和选择结果与存档布尔值的一致性，没有重新调用该模型。CLIP 使用[公开权重转换版本](https://huggingface.co/openai/clip-vit-base-patch32/tree/c237dc49a33fc61debc9276459120b7eac67e7ef)和 [COCO 2017 验证集](https://cocodataset.org/#download)，按[公开打分方式](https://github.com/RAIVNLab/sugar-crepe/blob/0047054b243992f0fad63d6f64f7544862daf846/main_eval.py#L45-L68)用归一化图文向量比较余弦相似度，正例严格胜出才得分。本次用 Transformers 在 CPU 上推理，未使用论文的 OpenCLIP 环境，不能推断其他模型的变化。另一次 ViT-B/16 运行未完成，未计入表格。

- [audit.py](evidence/audit.py) 为原创分层核查脚本，从固定提交获取六份公开输入并逐一校验。只重算表格时，在本投稿目录用 Python 3.11+ 标准库运行以下命令。
- [clip32.csv](evidence/clip32.csv) 是本次推理派生的全量二值判定，只含子集、公开记录键和命中标志，不含文字或图像。
- [infer.py](evidence/infer.py) 是本次原创推理脚本。复核包采用与本次运行相同的相似度比较，将保存字段从浮点差值改成是否大于零。原始运行最近于零的差值绝对值约 0.0000121，不同硬件和库版本可能影响临界值。

```bash
python3 evidence/audit.py inputs evidence/clip32.csv
```

如需重新推理，先运行上面的命令缓存公开题集。在独立 Python 3.12 环境继续执行以下命令。仅加载本地 safetensors 权重。COCO 压缩包直接读取，无需解压。

```bash
python3 -m pip install torch==2.8.0 torchvision==0.23.0 transformers==4.57.3 tokenizers==0.22.2 pillow==13.0.0 safetensors==0.8.0
mkdir -p models/clip32
curl -fsSL 'https://s3.amazonaws.com/images.cocodataset.org/zips/val2017.zip' -o models/val2017.zip
for f in config.json preprocessor_config.json tokenizer.json tokenizer_config.json special_tokens_map.json vocab.json merges.txt model.safetensors; do
  curl -fsSL "https://huggingface.co/openai/clip-vit-base-patch32/resolve/c237dc49a33fc61debc9276459120b7eac67e7ef/$f" -o "models/clip32/$f"
done
HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false python3 evidence/infer.py inputs models 32
python3 evidence/audit.py inputs inputs/clip32.csv
```

两模型与辅助工具均与 OpenAI 有关。本次调查由 OpenAI Codex（GPT-6）辅助检索、编写脚本、复算和起草，未作独立人工复核。原创文档与代码按 [MITNC-1.0](../../LICENSE) 提供，原创数据按 [CC BY 4.0](../../DATA-LICENSE.md) 提供。第三方材料保留原许可。
