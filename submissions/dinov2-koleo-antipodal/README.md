# 新主张 · DINOv2（arXiv:2304.07193v2）

## 一句话标题

DINOv2 的 KoLeo 在点积并列时可能把自己选作最近邻

## 一分钟读懂

DINOv2 用 KoLeo 鼓励同批图像的特征彼此分开，找最近邻时要排除自己。代码把自己的分数改为 −1。若只有两个方向完全相反的单位向量，对方也得 −1。并列时取第一个位置，第一个点就选回了自己。加一个与两者都垂直的点，得分 0 胜出，两者都选新点。

## 原说法

论文 arXiv:2304.07193v2 正文第 6 页定义 d_(n,i)=min_(j≠i)||x_i−x_j||，明确最近邻来自同批次的另一个点，并说明先做 L2 归一化。附录 B.1 第 29 页记载该正则权重为 0.1。

## 动手核对

先取 (1,0)、(0,1)，再把第二点换成 (−1,0)，最后给反向对补上第三点 (0,1)。逐行算点积，把对角线改成 −1，并列取首列。用从 0 开始的索引与对角线改为负无穷的方案比较。

## 核对结果

张量替身执行两版代码，正交对都选 [1,0]。反向对在基线选 [0,0]，对照选 [1,0]，对应损失约 8.4231 和 −0.6931。加第三点后前两行最高点积均为 0，两版都选 [2,2,0]。

## 证据边界

对至少两个精确单位向量，只有该行其余点积都不高于 −1、且自身排在并列首位时才会选回自己。批里存在反向点并不足以触发。未测真实训练中该情况的频率或分数影响。

## 来源定位

论文 https://arxiv.org/abs/2304.07193v2，PDF 第 6 页 KoLeo 定义、第 29 页附录 B.1。固定基线代码 https://github.com/facebookresearch/dinov2/tree/7764ea0f912e53c92e82eb78a2a1631e92725fc8，`dinov2/loss/koleo_loss.py` 第 25–48 行（第 33 行 `fill_(-1)`）。原核查时开放的 PR #603（未合并）https://github.com/facebookresearch/dinov2/pull/603，提交 `a21eb6e76c1962a6419da0777db57b145bd8340b`。

## 调查记录

### 核查对象与版本

- 论文为 *DINOv2: Learning Robust Visual Features without Supervision*，固定为 arXiv:2304.07193v2（32 页，PDF SHA-256 `3add205547f3ece5fb1ac7a91720aa9fabf02d9cde29a096643ff022449f3e91`）。已用 `pdftotext -f 6 -l 6 -layout`、`pdftotext -f 29 -l 29 -layout` 逐页核对公式和附录口径，记录见 [evidence/source-audit.txt](evidence/source-audit.txt)。
- 官方仓库原核查时 `main` 提交为 `7764ea0f912e53c92e82eb78a2a1631e92725fc8`（`dinov2/loss/koleo_loss.py` SHA-256 `ddccd75b7985d5e584f0fe6f3fb1ac474b9cbd9a6fd6fb6c6ae471ca479085d1`）。原核查时开放的 PR #603（标题 “Fix KoLeo self-neighbor selection for antipodal features”，原核查时 `state: open`、`merged: false`）的 head 提交为 `a21eb6e76c1962a6419da0777db57b145bd8340b`（SHA-256 `1c69332550b1a35905481f299a9655784d4847d8206cd78c683b227b4f992b31`）。

### 代码路径与最小反例

`KoLeoLoss.pairwise_NNs_inner`（第 25–36 行）先计算 `dots = torch.mm(x, x.t())`，第 33 行把对角线填为 −1 来排除自身，第 35 行按行 `torch.max(dots, dim=1)`。对 L2 单位向量 `x1=(1,0)`、`x2=(-1,0)`，原始自点积为 1，覆盖对角线后，两行中自身占位值与唯一非自身点积均为 `-1`。PyTorch `torch.max` 并列取首个位置，因此当前主干返回 `[0,0]`，第 1 个点选回自身（欧氏距离 `0.0`），违背论文 `j≠i` 定义。开放 PR #603 将对角线改为 `float("-inf")`，返回 `[1,0]`。

### 标准库 AST 见证

[evidence/witness.py](evidence/witness.py) 仅使用 Python 标准库：在线拉取当前主干与开放 PR #603 两版 `koleo_loss.py`、校验 SHA-256，使用 `ast` 提取真实 `KoLeoLoss` 类并在最小张量替身（含按 PyTorch `nn.PairwiseDistance(2, eps=1e-8)` 语义实现的距离层）上直接执行 `pairwise_NNs_inner` 与 `forward`。未附上游源码文件或 PDF。原始输出保存在 [evidence/witness-output.json](evidence/witness-output.json)。

- 正交对照 `[[1,0],[0,1]]`：当前主干与开放 PR #603 均返回 `[1,0]`，前向损失均为 `-0.3465735973510405`。
- 反向反例 `[[1,0],[-1,0]]`：当前主干返回 `[0,0]`（欧氏距离 `[0.0, 2.0]`），`KoLeoLoss.forward` 输出 `8.423079988186439`；开放 PR #603 返回 `[1,0]`（欧氏距离 `[2.0, 2.0]`），输出 `-0.6931471855599453`。

- 三点对照在反向对后加入 (0,1)，前两行各有一个点积 0 胜过 −1。第三行与前两点并列，取首个。两版索引均为 [2,2,0]，与排除自身后按欧氏距离选择的结果一致。输出单列原始欧氏距离，计算损失时距离层另加微小偏移。

### 查重、同论文区分与复制文案

[evidence/dedup-proof.txt](evidence/dedup-proof.txt) 记录了本地 `data/cases`、`submissions`、在线 `registry.json` 与 GitHub 全量 438 条 PR 标题正文的实时查重，本案六个唯一指纹均零命中。仓库中 DINOv2 已有 1 项不同主张（`PIR-2026-000134` / PR #224 / `dinov2-koleo-both-crops`，针对 `ssl_meta_arch.py` 双全局裁剪求和与日志除以 2），与本案 `dinov2/loss/koleo_loss.py` 对角线 `-1` 自身最近邻缺陷属于独立文件与独立数学问题。本版复制文案由站点格式化函数生成，待主代理浏览器复测。记录见 [evidence/share-card.txt](evidence/share-card.txt) 与 [evidence/interactive-card-record.md](evidence/interactive-card-record.md)。

最强替代解释是实际批次特征很少严格反向，因此影响可能有限；要估计历史预训练影响需在同等数据与种子下重跑 GPU 预训练，超出本稿范围。

### 附件与许可

- [evidence/witness.py](evidence/witness.py) 原创标准库 AST 见证脚本，按 MITNC-1.0（No Claude）提供。
- [evidence/witness-output.json](evidence/witness-output.json) 见证脚本原始 JSON 输出（含正交、反向和三点样例），按 CC BY 4.0 提供。
- [evidence/source-audit.txt](evidence/source-audit.txt) 论文页码、代码行号、固定提交与 SHA-256 记录。
- [evidence/dedup-proof.txt](evidence/dedup-proof.txt) 四路实时查重结果与同论文不同主张说明。
- [evidence/share-card.txt](evidence/share-card.txt) 站点格式化函数生成的完整分享文本。
- [evidence/interactive-card-record.md](evidence/interactive-card-record.md) 本版复制文案校验与待复测项。
- [evidence/manifest.sha256](evidence/manifest.sha256) 附件自校验哈希清单（不含自身）。

AI 参与披露：本稿由 OpenAI Codex（GPT-6.3 Astra）与操作者协作完成检索、AST 见证、复算与复制文案核验，未调用 Claude。

### 本版许可与核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅供核对，不重新授权。本次由 Codex 修订、复算并生成分享卡。正文、摘抄、全部附件、互动步骤和分享卡的本人核对范围及利益关系以投稿人实际声明为准，本记录不代为确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/facebookresearch/dinov2/blob/7764ea0f912e53c92e82eb78a2a1631e92725fc8/dinov2/loss/koleo_loss.py#L33-L35
定位 7764ea0f，koleo_loss.py 第 33–35 行
批注 填入 −1 后仍对整行求最大值，包含被填过的对角线。
~~~
        dots.view(-1)[:: (n + 1)].⟦fill_(-1)⟧  # Trick to fill diagonal with -1
        # max inner prod -> min distance
        _, I = torch.max(dots, dim=1)  # noqa: E741
~~~
