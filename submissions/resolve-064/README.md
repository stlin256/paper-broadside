# PIR-2026-000064 · 在真实模型的拒答分数上，分组搜索能否复得最佳 F1？

[待解问题](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000064/#questions) · [原证据 EVID-000068](https://github.com/stlin256/paper-broadside/blob/26ef5fbaf5f7a16482eeed9513a69b5b291bd51a/submissions/squad2-threshold-ties/README.md) · [Rajpurkar 等，ACL 2018，§5.1，第 787 页](https://aclanthology.org/P18-2124.pdf#page=4)

**这次推理的原始精度下可以复得。** 11,873 个拒答分数中有 17 对并列，按相同概率整组更新和官方逐题搜索都得到 50.430221。把同一份模型分数保留两位小数时则不能复得。保持开发集原顺序，逐题搜索报告 50.440088，穷举阈值只能达到 50.410890。两次比较都固定模型输出的答案文本。

## 数据与一次实际推理

在 [SQuAD 2.0 完整开发集](https://raw.githubusercontent.com/rajpurkar/SQuAD-explorer/eee5fdbf62f8613a7812b03419e6b29617b74fd1/dataset/dev-v2.0.json)上，用公开的 [BERT Tiny 问答权重](https://huggingface.co/mrm8488/bert-tiny-finetuned-squadv2/tree/89ff7e027bc8f66536628ebe6b51c43bbc56f8a2)在 CPU 上重新推理。输入只取问题和段落。原案人工将所有分数设为 0.5，本次使用每道题的模型输出。没有取得原论文的历史概率文件。

分词最大长度 384，窗口重叠 128，批量 32。每个窗口枚举段落中不超过 30 个词元的连续跨度。取全窗口最佳非空跨度作为预测，对应的起止 logit 之和记为 S。各窗口 [CLS] 起止 logit 之和的最小值记为 U。拒答分数取 `1/(1+exp(S−U))`，是本实验定义的两候选相对分数，未经概率校准。原始组保存 Python 浮点值，不预先取整。其余组在读回文件后用 Python 的 `round` 改变精度，不再运行模型。

## 固定开发集题序，分开检查“最优值”和“阈值回代”

[官方脚本的逐题搜索](https://github.com/rajpurkar/SQuAD-explorer/blob/eee5fdbf62f8613a7812b03419e6b29617b74fd1/evaluate-v2.0.py#L202-L220)按概率从小到大处理，遇到并列按文件顺序处理。[应用阈值](https://github.com/rajpurkar/SQuAD-explorer/blob/eee5fdbf62f8613a7812b03419e6b29617b74fd1/evaluate-v2.0.py#L102-L110)时仅分数严格高于阈值才拒答。表中 F1 均按 0–100 报告。

| 保存精度 | 不同分数个数 | 官方报告最佳 F1 | 官方阈值 | 该阈值回代 F1 | 整组最优 F1 | 整组阈值 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 原始 | 11856 | 50.430221 | 0.0711019137716448 | 50.430221 | 50.430221 | 0.0711019137716448 |
| 4 位小数 | 5756 | 50.430221 | 0.0711 | 50.421799 | 50.430221 | 0.0723 |
| 2 位小数 | 101 | 50.440088 | 0.04 | 50.410890 | 50.410890 | 0.04 |
| 1 位小数 | 11 | 50.408072 | 0.1 | 50.133271 | 50.344072 | 0.0 |

四位小数时，两个程序的最优值相同，但官方选出的 0.0711 在回代时少了约 0.00842 分。只对比最优值会遗漏这一点。两位小数时，仅改变概率文件键顺序，题号升序和降序分别报告 50.613030 和 50.410890，整组结果不变。这两种题序是诊断对照。

## 交叉核查

从全部拒答开始，同一概率的所有题更新完再比较分数。每题增量取保留预测时的官方单题 F1 减去拒答时的得分。所有组的最优阈值都用官方函数回代。对一位和两位小数的情况，另枚举全部不同阈值及全部拒答状态，结果一致。

官方逐题更新还会用预测字符串是否非空来处理无答案题。本次有一条非空预测经官方文本规范化后在无答案题上得到满分。为隔离这一差异，脚本也保留官方增量、只改成并列整组更新，四种精度下最优值均与表中整组结果一致。

## 复现与限制

仅附本次编写、可公开的 [predict.py](evidence/predict.py) 和 [audit.py](evidence/audit.py)。前者生成本地预测和概率，后者对照两种更新方式、三种题序和阈值回代，执行前校验官方脚本摘要。未附第三方模型、题目或逐题预测。以下命令在本投稿目录的独立 Python 3.12 环境中运行。

```bash
python3 -m pip install torch==2.8.0 transformers==4.57.3 numpy==2.3.5 safetensors==0.8.0 tokenizers==0.22.2
mkdir -p inputs/tiny
curl -fsSL 'https://raw.githubusercontent.com/rajpurkar/SQuAD-explorer/eee5fdbf62f8613a7812b03419e6b29617b74fd1/dataset/dev-v2.0.json' -o inputs/dev.json
curl -fsSL 'https://raw.githubusercontent.com/rajpurkar/SQuAD-explorer/eee5fdbf62f8613a7812b03419e6b29617b74fd1/evaluate-v2.0.py' -o inputs/evaluator.py
curl -fsSL 'https://huggingface.co/mrm8488/bert-tiny-finetuned-squadv2/resolve/89ff7e027bc8f66536628ebe6b51c43bbc56f8a2/model.safetensors' -o inputs/tiny/model.safetensors
curl -fsSL 'https://huggingface.co/mrm8488/bert-tiny-finetuned-squadv2/resolve/89ff7e027bc8f66536628ebe6b51c43bbc56f8a2/config.json' -o inputs/tiny/config.json
curl -fsSL 'https://huggingface.co/mrm8488/bert-tiny-finetuned-squadv2/resolve/89ff7e027bc8f66536628ebe6b51c43bbc56f8a2/vocab.txt' -o inputs/tiny/vocab.txt
HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false python3 evidence/predict.py inputs inputs/tiny
python3 evidence/audit.py inputs
```

本次在 macOS arm64 上运行，原始 `answers.json` 与 `prob.json` 的 SHA-256 分别为 `745437a5a612d3fa1a1ae54b48622f774ed1fcd7180df69b1cec4d53c1231a84` 与 `2b2e22e45dd03309cd7fcf6ca44eb8a78fe7003b9f73b01486fc7e63de9ef98a`。浮点实现、硬件和分词版本可能改变末位或并列关系。

以上是一次独立推理，沿用了原案的数据和评分脚本。降精度是额外施加的对照，不代表论文或榜单实际采取这种保存方式。不能据此估算历史成绩偏差或推断各模型普遍受影响。本次调查由 OpenAI Codex（GPT-6）辅助检索、编写脚本、复算和起草，未作独立人工复核。原创文档与代码按 [MITNC-1.0](../../LICENSE) 提供，原创数据按 [CC BY 4.0](../../DATA-LICENSE.md) 提供。第三方材料保留原许可。
