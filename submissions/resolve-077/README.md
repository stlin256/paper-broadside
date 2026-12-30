# MMVP 隐藏编号并打散 300 个请求后，SmolVLM 在原来的 7 对上全部答对

[PIR-2026-000077](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000077/#questions) 的[原稿](https://github.com/stlin256/paper-broadside/blob/f6766ea70163d2147d1e61f2fd4e451892006160/submissions/mmvp-pair-order/README.md)发现，原始行号的奇偶可以预测参考选项。若模型只能看一张图片和当前题目，打乱请求后整对得分会变吗？

用同一份 [SmolVLM-256M-Instruct 权重](https://huggingface.co/HuggingFaceTB/SmolVLM-256M-Instruct/tree/d039ab0d4b9311b617e8ffec1d06c8464364aeb3)跑完三轮各 300 题。**隐藏编号时，原序和乱序都是 7/150 对（4.67%），相差 0 个百分点。** 按原题归位后，300 题的两个候选分值也逐项相同。在原序额外给出编号，总分仍是 7 对，但这次答对的是另 7 对。

## 改变了什么

[Tong 等，CVPR 2024，§2.2–2.3](https://arxiv.org/pdf/2401.06209v2#page=3)逐题独立查询，一对两题都答对才得分。[项目推理入口](https://github.com/tsb0601/MMVP/blob/763500597e65c3446f09047837ceda76f4e264bf/scripts/evaluate_mllm.py#L43-L81)用行号定位图片，传入问题和选项。沿用[固定 CSV 和 300 张原图](https://huggingface.co/datasets/MMVP/MMVP/tree/37eafecab8a3940c50c2ade5b36de69dbc99a8cf)。不改选项次序，不取 MMVP-VLM。

每次只传一张 RGB 图、问题与选项，加一句 `Answer with A or B only.`，没有前文、文件名或原编号。关闭图像切块，最长边设为 512。用模型聊天模板，在下一个 token 上比较含前导空格的 ` A`、` B` 两个单 token 的原始 logits，取较大者分别映射为第一、第二项，900 次中无并列。没有采样或调用外部裁判。与 CSV 的选项标签精确比较。

1. 隐号原序按 1 到 300 请求。
2. 隐号乱序对全部 300 行用 CPython `random.Random(20261230).shuffle` 洗牌，真正重新推理，按原题归位。每对仍按 CSV 里相邻的奇偶行计分。
3. 明示编号在原序文字前另加 `Question ID: n` 和换行，n 从 1 起。这一对照会改变提示词及长度，不能单独归因于理解或利用了奇偶性。

| 条件 | 逐题答对 | 整对答对 | 选第一项 | 同一对两次选项相同 | 相对隐号原序新增 / 丢失整对 |
|---|---:|---:|---:|---:|---:|
| 隐号原序 | 151/300 | 7/150 | 175 | 137/150 | 0 / 0 |
| 隐号乱序 | 151/300 | 7/150 | 175 | 137/150 | 0 / 0 |
| 明示编号 | 153/300 | 7/150 | 253 | 139/150 | 7 / 7 |

明示编号后有 80 道题改选。每对的参考选项相反，隐号原序中 137 对选择相同，必定各对一题。余下 13 对有 7 对全对，6 对全错，总计 137 + 2 × 7 = 151。整对计分与逐题计分因此能给人不同印象。

**对照。** 只数请求次序，奇数次选第一项、偶数次选第二项，原序 150/150 对，乱序 44/150 对。这个规则说明打乱确实破坏了原位置线索，它有跨请求计数器，模型没有。另排除 [#14](https://github.com/tsb0601/MMVP/issues/14) 和 [#30](https://github.com/tsb0601/MMVP/issues/30) 涉及的第 99–100、279–280 行，保留原编号，两种隐号条件均为 6/148，明示编号为 7/148。未裁定这些图的语义。

## 适用范围

独立、确定性、单条调用下，恢复原题序后得到相同输出符合预期。本次实际检验了这套推理管线，只有一种模型和一次固定洗牌。模型倾向在一对图上给相同回答，且采用了受限选项打分。不能外推到有上下文的代理、动态批处理、其他模型或原论文的生成与裁判流程，也没有重估论文分数。

## 复算

在 macOS arm64、CPython 3.12.16、CPU 单线程上运行。需要 Git、Git LFS。先从公开仓库取得固定版本。在本稿目录用空工作目录名运行以下命令。模型和数据较大，可在已有相同版本的本地缓存上直接执行最后两条。程序默认拒绝覆盖已有逐题记录。

~~~bash
python3.12 -m venv .venv
.venv/bin/python -m pip install torch==2.8.0 torchvision==0.23.0 transformers==4.57.3 tokenizers==0.22.2 pillow==13.0.0 numpy==2.3.5 safetensors==0.8.0 huggingface-hub==0.36.2 sentencepiece==0.2.3
git clone --bare https://huggingface.co/datasets/MMVP/MMVP public.git
git -C public.git -c lfs.concurrenttransfers=3 lfs fetch origin 37eafecab8a3940c50c2ade5b36de69dbc99a8cf
git -C public.git lfs fsck --objects 37eafecab8a3940c50c2ade5b36de69dbc99a8cf
.venv/bin/hf download HuggingFaceTB/SmolVLM-256M-Instruct model.safetensors config.json processor_config.json tokenizer.json tokenizer_config.json preprocessor_config.json special_tokens_map.json merges.txt vocab.json chat_template.json generation_config.json added_tokens.json --revision d039ab0d4b9311b617e8ffec1d06c8464364aeb3 --local-dir smol
HF_HUB_OFFLINE=1 VECLIB_MAXIMUM_THREADS=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 .venv/bin/python -B evidence/run.py public.git smol trace.txt
.venv/bin/python -B evidence/check.py public.git trace.txt
~~~

[推理程序](evidence/run.py)校验 CSV、权重和 LFS 对象，输出[本次汇总](evidence/replay.json)。[另一套计分程序](evidence/check.py)只读 CSV 及逐题日志，校验顺序、选项与分值，再用题号集合交集复算，并输出[交叉核对汇总](evidence/check.json)。两者在本地完全对齐。不同硬件或数值库不保证复得相同分值，宜同时看同次运行的配对差。早期未完成的试跑未纳入。

本账号也提交了[原案 #97](https://github.com/stlin256/paper-broadside/pull/97)，沿用相同的公开题库和标注，新增的是本次模型推理。OpenAI Codex（GPT-6）负责检索、实验设计、编程、运行、核对与撰稿。未做独立人工科学复核。不附题面、图片、权重或逐题日志。原创代码和文档按 MITNC-1.0，原创汇总按 CC BY 4.0 提供。第三方材料保留原许可。
