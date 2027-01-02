# PEFT 旧版 OLoRA 按错误方向分解 Conv1D 权重，补回后仍有偏差

## 一句话标题

PEFT 旧版 OLoRA 按错误方向分解 Conv1D 权重，补回后仍有偏差

## 一分钟读懂

OLoRA 初始化时会先减去一部分权重，再由适配器加回来。GPT-2 的 Conv1D 按转置方向存权重。旧版直接分解存储矩阵，矩形例中适配器尺寸不符。方形例能相加，却在两个位置各偏差 0.2。修复版和普通 Linear 对照都恢复了原权重。

## 原说法

论文 v1 第 3 页第 III.B 节公式（3）至（5）把 W 写成输出×输入矩阵，取 Q 的前 r 列与 R 的前 r 行，初始化减去该乘积，适配前向再加回同一乘积。第 4 页 Algorithm 1 第 3 至 5 行重复这一约定。

## 动手核对

取逻辑权重 [[1,2],[3,4]]，存储矩阵为 [[1,3],[2,4]]。令秩和缩放都为 1。旧版分解所得乘积 BA 在第 1 行第 2 列为 2.2，在第 2 行第 1 列为 2。试从存储矩阵减去 BA，再加回 BA 的转置。

## 核对结果

从 1 开始编号，(1,2) 处为 3−2.2+2=2.8，(2,1) 处为 2−2+2.2=2.2。两处并列最大绝对误差 0.2。修复版分解前转到逻辑方向，写回时再转回存储方向，两处都恢复原值。

## 证据边界

矩形例的形状检查由见证替身在赋值时执行。真实框架可能到前向乘法才报错。这里只核对非量化 Conv1D 的初始化和 Linear 对照，未运行完整模型或重算训练成绩。

## 来源定位

https://arxiv.org/abs/2406.01775v1 论文 v1 第 3 页 III.B 公式（3）至（5）、第 4 页 Algorithm 1 第 3 至 5 行。 https://github.com/huggingface/peft/blob/a055c371cb7d233dcff5cef0041c70e48abd156e/src/peft/tuners/lora/layer.py#L387-L412 旧版 `olora_init`。 https://github.com/huggingface/peft/blob/99dfc7021c8c743780502713621d7666c4009a63/src/peft/tuners/lora/layer.py#L387-L413 修复提交。

## 调查记录

### 对照与复跑

逻辑矩形权重为 3×2，存储形状为 2×3。旧版第 408 行产生 1×3 的 A，见证按预期的 1×2 检查。方形例记录所有最大误差位置，行列均从 1 起算。修复版第 404 行先转置以使 QR 生成正确形状的因子，第 413 行再把残差转回存储方向，使扣除和补回的增量一致。可用 `sh evidence/run-witness.sh` 重放。

从对应固定提交取得外部文件后，在投稿目录运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py --upstream layer.py --fixed layer_fixed.py`。

### 方法与推导

论文的矩阵约定是逻辑 Linear 布局，W 的行是输出维度，列是输入维度。对 GPT-2 风格 Conv1D，底层参数存储为 Wᵀ，`fan_in_fan_out=True` 只是在前向和增量权重之间负责转置。旧版的 `olora_init` 在第 403 至 404 行直接对存储张量做 QR，在第 411 行直接减去 B A。随后正常的增量路径会把 B A 转置后加回存储权重。于是矩形层的 A、B 形状与适配器定义不一致，方形层则留下 `Wᵀ−BA+(BA)ᵀ`，除非 BA 恰好对称，否则不能恢复原函数。修复提交在 QR 前转到 Linear 布局，在残差写回前转回存储布局。

### 覆盖与复核

`evidence/witness.py` 通过 AST 从外部文件提取并执行旧版和修复提交的真实 `olora_init`。它只实现了测试所需的最小矩阵、QR、参数和转置 helper，不导入 torch、numpy 或其他第三方包。见证覆盖普通 Linear 对照、矩形 Conv1D 形状异常、方形 Conv1D 静默数值差异、修复后的矩形和方形路径，以及显式不支持 dtype 的 TypeError 分支。输出保存在 `evidence/witness-output.txt`，运行时使用 `PYTHONDONTWRITEBYTECODE=1`，包内没有 `__pycache__`。

上游 issue #3996 给出完整 Transformers/PyTorch 复现，记录了矩形 GPT-2 投影的矩阵乘法错误和方形 `c_proj` 初始输出不相等。上游 PR #4012 以转置修复 OLoRA，并同时修复三个同类 Conv1D 初始化路径。该 PR 的说明与本包的最小见证相互独立，但本包没有把 issue 的代码片段或论文整页复制进附件。

### 反证、替代解释与未做项

若调用方从未启用 `fan_in_fan_out=True`，或只适配普通 Linear，这条路径不会触发。若某个具体封装把 Conv1D 先转成 Linear，再调用该方法，结果也可能正常。PEFT 已把 Conv1D 作为明确支持的 LoRA 目标，且修复提交通过对应方向的改动，因此“该层不在支持范围内”不能解释旧版的已记录行为。未测任务级 loss、GPU 精度差异、量化权重分支和其他初始化策略，也没有据此改写任何论文实验结果。

### 附件清单、来源与许可

- `evidence/witness.py` 是原创标准库 AST 见证脚本，读取外部固定源码并输出可重做结果。
- `evidence/run-witness.sh` 只下载两个固定 raw HTTPS 文件后调用见证脚本。
- `evidence/witness-output.txt` 是上述命令的实跑输出。
- `evidence/dedup-proof.txt` 记录本地 cases、submissions、实时 registry 和全部上游 PR 标题的四重查重。
- `evidence/page-check.txt` 记录 arXiv v1 PDF 下载哈希与逐页核对位置，不含 PDF 副本。
- `evidence/source-check.txt` 记录源码与 PDF 的 SHA-256、固定提交和行号。
- `evidence/source-metadata.json` 是原创结构化元数据，列出固定 HTTPS 来源、版本、位置、哈希与披露。
- `evidence/sha256-manifest.txt` 是自排除的交付文件哈希清单。
- `evidence/word-counts.json` 是正文七段严格字符数核验（CC BY 4.0）。
- `evidence/share-card.txt` 与 `evidence/interactive-card-record.md` 记录复制卡与待测步骤。
- `LICENSE-MITNC-1.0.txt` 是仓库 MITNC-1.0（No Claude）许可文本。

本 README、见证脚本、Shell 辅助脚本和记录文本按 MITNC-1.0（No Claude）提供。`source-metadata.json` 按 CC BY 4.0 提供。AI 披露为 Codex GPT-6.3 Astra 参与检索、AST 见证构造和初稿整理，未使用 Claude。

### 短摘抄许可与卡片核验

上游短摘抄保留原许可与语境，不重新授权。复制卡中的同一摘抄也遵循原许可。正文和附件的原创许可仅适用于原创部分。本版由 Codex 复核，复制卡由仓库函数生成，待主代理浏览器复测。原稿查重和页码记录沿用原核查日期。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/huggingface/peft/blob/a055c371cb7d233dcff5cef0041c70e48abd156e/src/peft/tuners/lora/layer.py#L403-L404
定位 a055c371，layer.py 第 403–404 行
批注 旧版只转换数据类型，直接对存储方向的权重做 QR 分解。
~~~
        weight_tensor = weight_tensor.to(torch.float32)
        Q, R = torch.linalg.qr(⟦weight_tensor.data⟧)
~~~
