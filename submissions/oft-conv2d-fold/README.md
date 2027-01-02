# 新主张 · Controlling Text-to-Image Diffusion by Orthogonal Finetuning（arXiv:2306.07280v3）

## 一句话标题

PEFT 2f01ee66 Conv2d 轴错位导致重叠求和

## 一分钟读懂

这是 PEFT 特定旧提交 `2f01ee66` 的 Conv2d 前向反例。4×4 输入、3×3 核、中心权重为 1 时，正确旋转权重得 `[6,7,10,11]`；窗口正确排列后重叠求和得 `[24,28,40,44]`；旧版轴未交换又 `view`，得 `[32,32,36,36]`。这是标准库替身见证，未重跑论文实验。

## 原说法

论文 v3 式(2) 用列向量时，一般应写 `(Rw)·p = w·(Rᵀp)`。只有恒等旋转 `R=I` 等限定条件才能省略 `R`。第 6–7 页正文是注意力权重实验，附录 D 才是卷积初探。

## 动手核对

固定旧提交 `2f01ee66`，运行 `evidence/witness.py`。用 4×4 输入 `[1…16]`、3×3 中心权重和恒等旋转，手算正确排列的 `6×4=24`，再核对旧版首项 `11+7+9+5=32`，并比较三路四项输出。

## 核对结果

AST 实跑的旧版为 `[32,32,36,36]`，正确排列的重叠求和为 `[24,28,40,44]`，直接旋转权重及修复版为 `[6,7,10,11]`。3×3 单滑窗两版均为 `[5]`，见证断言全过。

## 证据边界

结论限于 PEFT `2f01ee66` 的这条 Conv2d 路径、恒等初始化和标准库替身张量。没有重跑论文第 6–7 页注意力实验或附录 D 卷积实验，也没有外推训练曲线、扩散样本或全部 stride、padding 组合。

## 来源定位

论文 https://arxiv.org/pdf/2306.07280v3 p.5 式(1)(2)、p.6–7 与附录 D。旧版 https://github.com/huggingface/peft/commit/2f01ee6 `layer.py` L908–929；修复版 https://github.com/huggingface/peft/commit/3e8f605 L861–889；Issue https://github.com/huggingface/peft/issues/3829，PR https://github.com/huggingface/peft/pull/4157。

## 调查记录

### 主张与推导

论文 v3 式 (2) 的一般列向量记法是 `(Rw)·p = w·(Rᵀp)`。将 `R` 省去只适用于已声明的恒等旋转等条件。第 6–7 页的正文实验讨论注意力权重，卷积只在附录 D 作初探，不能把两段实验混为一谈。

在固定 `2f01ee66` 的 4×4 输入和 3×3 中心权重例子中，四个窗口中心像素是 6、7、10、11。直接旋转权重或标准卷积保持窗口位置，输出 `[6,7,10,11]`。若把窗口按正确位置折回后直接求和，每个中心像素被四个窗口覆盖，所以得到 `6×4=24`，四项是 `[24,28,40,44]`。旧版连续的“窗口位置、核内位置”轴没有交换，就 `view` 成“核内位置、窗口位置”，第一项实际取 `11+7+9+5=32`，因此得到 `[32,32,36,36]`。这里的 32 是排列错位产生的结果。

### 固定版本与代码路径

旧版固定为 Hugging Face PEFT commit `2f01ee6681b164efa52d8be7d21831eb3e113cbe`。`Conv2d.forward` L908–929 调用 `oft_R(x)`，旧 `OFTRotationModule.forward` 先 `_unfold`，旋转后 `_fold`。修复提交 `3e8f605975c56dd0dba6c3ed85563458e8c4c5e0` 的 `Conv2d.forward` L861–889 改为旋转展平卷积权重再调用 `_conv_forward`。提交、Issue #3829 和 PR #4157 的哈希与状态见 `evidence/source-lock.txt`。

### Witness 设计与实测

`evidence/witness.py` 只用 Python 标准库，在线拉取两版固定 `layer.py`，核对 SHA-256，以 AST 提取并执行真实 `OFTRotationModule` 和 `Conv2d.forward`。替身张量实现 `unfold`、`view`、`permute`、`bmm`、`einsum` 与重叠 `F.fold`，恒等旋转由替身 Cayley 矩阵返回。脚本同时计算并断言三路结果，stdout 已覆盖写入 `evidence/witness-output.txt`。

### 反向核查与未做项

3×3 单滑窗对照两版均为 `[5]`，排除了仅有一个窗口时的差异。4×4 反例明确记录排列错位 `[32,32,36,36]`、正确排列的重叠求和 `[24,28,40,44]` 和直接旋转权重 `[6,7,10,11]`。未重新训练 Stable Diffusion，未重算论文表格，未覆盖多适配器顺序、分组卷积、量化后端或所有 stride、padding 组合。

### 查重、来源与附件

候选论文、标题和 arXiv 编号的本地与在线查重记录在 `evidence/dedup-proof.txt`。PDF、两版源码哈希、行号和公开 URL 在 `evidence/source-lock.txt`。附件如下。

- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)　查重记录，MITNC-1.0
- [`evidence/source-lock.txt`](evidence/source-lock.txt)　论文页码、源码哈希和上游状态，MITNC-1.0
- [`evidence/witness.py`](evidence/witness.py)　纯标准库 AST witness，MITNC-1.0
- [`evidence/witness-output.txt`](evidence/witness-output.txt)　最新 witness stdout，CC BY 4.0
- [`evidence/share-card.txt`](evidence/share-card.txt)　同步后的互动卡文本，MITNC-1.0
- [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md)　互动卡记录，MITNC-1.0

本调查由 OpenAI Codex（GPT-6.3 Astra）参与检索、AST witness 编写和文字整理，未调用 Claude。原创代码与文档按 MITNC-1.0（No Claude）提供，原创实验记录按 CC BY 4.0 提供。互动卡文本已同步三路数值与 24/32 手算，Astro 实测已在正式入口完成。操作者确认声明发布在对应 PR 讨论中。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/huggingface/peft/blob/2f01ee6681b164efa52d8be7d21831eb3e113cbe/src/peft/tuners/oft/layer.py#L236-L241
定位 2f01ee66，layer.py 第 236–241 行
批注 第 233 行把轴排成 [B, C, H_out, W_out, K_H, K_W] 后未交换窗口与核内维就直接 view 进 F.fold，导致重叠滑窗错位累加。
~~~
x_folded = F.fold(
    ⟦x_reshaped.view(batch_size, in_channels * kernel_height * kernel_width, out_height * out_width)⟧,
    output_size=(in_height, in_width),
    kernel_size=(kernel_height, kernel_width),
    stride=(1, 1),
)
~~~
