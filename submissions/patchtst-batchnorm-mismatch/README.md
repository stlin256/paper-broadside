# 新主张 · https://arxiv.org/abs/2211.14730v2

## 一句话标题

PatchTST 复现库只改了编码器末端的归一化层

## 一分钟读懂

PatchTST 论文提到注意力块采用批归一化。Time-Series-Library 的一次修补把编码器末端从层归一化改成批归一化。沿代码再往里查，两版每个编码层内部的两处归一化仍是 LayerNorm。这个改动能说明末端结构发生变化，不能据此判断整个注意力块已符合论文或预测误差变了多少。

## 原说法

论文第 5 页 §3.1 提到多头注意力块含 BatchNorm。PR #429 讨论了归一化差异。要判断它具体改到哪里，需要区分传给 Encoder 的末端归一化参数和 EncoderLayer 内部的归一化。

## 动手核对

对照两版 `models/PatchTST.py` 第 56 行与第 64 行，记录传给 `Encoder` 的 `norm_layer`。再看两版 `layers/Transformer_EncDec.py` 第 34–35、47、51、59、77–78 行。哪些调用使用了这个参数？

## 核对结果

旧版构造 Encoder 时，`norm_layer` 为 LayerNorm，修复版为转置、BatchNorm1d、再转置。两版都在编码器末端调用传入的层。各 EncoderLayer 内部的两处 LayerNorm 保持不变。

## 证据边界

只验证这两版的构造参数及其调用位置。没有运行完整前向计算，未判断整网与原论文实现是否等价。要量化预测误差，仍需同数据、随机种子和训练预算下的对照实验。

## 来源定位

论文 https://arxiv.org/pdf/2211.14730v2.pdf，PDF 第 5 页 §3.1。旧版 https://github.com/thuml/Time-Series-Library/tree/77f11ea4bd3b32b42ff16e4f59f311fb78a08a6e 的 `PatchTST.py` 第 56–57 行。修复 PR https://github.com/thuml/Time-Series-Library/pull/429，PR 名 “correct the normalization in PatchTST”，head commit https://github.com/thuml/Time-Series-Library/tree/4b919c9d0ec376d999a36a9e5c21205044cacb7c 第 7–13、64 行。

## 调查记录

### 补充对照

脚本以替身执行两版模型构造函数，另对两份 `layers/Transformer_EncDec.py` 做静态核对。Encoder 第 59 行把参数保存为 `self.norm`，第 77–78 行在末端调用。EncoderLayer 第 34–35 行另建两处 LayerNorm，第 47、51 行分别调用，均未随该参数改变。两版该文件哈希相同，详见附件。

本稿仅核对 PatchTST 复现库的编码器末端。论文原件固定为 arXiv v2，SHA-256、逐页核对记录和所有源码 SHA-256 见附件。旧版与修复版文件内容分别固定在 PR #429 的 base 与 head commit，调用链是 `Model.__init__` 传入 `Encoder` 的 `norm_layer`。`evidence/witness.py` 只用 Python 标准库下载固定 raw URL、解析 AST，并以最小替身执行真实 `Model.__init__`，未附第三方源码全文。原始输出已落盘。四重查重均为零命中，细节见 `dedup-proof.txt`。本版分享卡由站点函数生成。原创正文、脚本与核验记录按 MITNC-1.0（No Claude）提供，原创结构化记录按 CC BY 4.0 提供，第三方论文与代码按原许可引用。本调查仅使用 Codex（GPT-6.3 Astra），未调用 Claude。

### 附件清单

- [evidence/dedup-proof.txt](evidence/dedup-proof.txt) 四重查重总记录
- [evidence/dedup-local-search.txt](evidence/dedup-local-search.txt) 本地两目录搜索结果
- [evidence/dedup-registry-search.txt](evidence/dedup-registry-search.txt) 在线 registry 搜索结果
- [evidence/dedup-prs-search.txt](evidence/dedup-prs-search.txt) GitHub 全量 PR 标题与正文搜索结果
- [evidence/source-and-paper.txt](evidence/source-and-paper.txt) 论文、源码、提交、行号和 SHA-256
- [evidence/paper-check.txt](evidence/paper-check.txt) `pdftotext -f 5 -l 5` 逐页核对记录
- [evidence/pr-verification.txt](evidence/pr-verification.txt) PR 标题、正文要点、base/head 和变更定位
- [evidence/witness.py](evidence/witness.py) 标准库 AST 见证脚本
- [evidence/witness-output.txt](evidence/witness-output.txt) 见证脚本原始输出
- [evidence/http-status.txt](evidence/http-status.txt) 原件链接状态记录
- [evidence/current-head-check.txt](evidence/current-head-check.txt) 原核查时的主干状态
- [evidence/sha256-manifest.txt](evidence/sha256-manifest.txt) 交付文件自排除 SHA-256 清单
- [evidence/format-check.txt](evidence/format-check.txt) 八段正文字符数
- [evidence/share-card.txt](evidence/share-card.txt) 站点函数生成的分享卡原文
- [evidence/interactive-card-record.md](evidence/interactive-card-record.md) 分享卡校验与互动复测状态

### 摘抄许可与人工核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅用于定位和核查，不重新授权。本版正文、摘抄、全部 15 份附件、互动步骤及分享卡的本人核对范围和利益关系声明均待投稿人确认。浏览器三步切换与复制回读待主代理复测。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/thuml/Time-Series-Library/blob/77f11ea4bd3b32b42ff16e4f59f311fb78a08a6e/models/PatchTST.py#L56
定位 77f11ea4，PatchTST.py 第 56 行
批注 这里指定传给 Encoder 的末端归一化层，内部子层另行构造。
~~~
            norm_layer=⟦torch.nn.LayerNorm(configs.d_model)⟧
~~~
