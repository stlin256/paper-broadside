# 新主张 · RAFT（arXiv:2003.12039v3）

## 一句话标题

RAFT 论文 Eq.2 的 L1 邻域，官方代码实测成了方形网格

## 一分钟读懂

RAFT 用相关体查找光流。论文 §3.2 Eq. (2) 及正文把半径 r 的邻域定义为 L1 距离不超过 r 的菱形；固定作者提交的 `CorrBlock.__call__` 却用 `(2r+1)²` 方形（L∞）采样。无状态实测 r=0 一致，r=2 发出 25 个偏移（公式为 13），默认 r=4 为 81（公式为 41）。第一作者在 Issue #122 确认论文公式笔误、代码为预期实现，不据此推翻论文 EPE。

## 原说法

论文 §3.2 Eq. (2) 写明 `||dx||₁ ≤ r`，并称每层按 `N(x′/2ᵏ)ᵣ` 查找后拼接。论文首页同时给出作者代码仓库链接。

## 动手核对

令半径 `r=2`，横纵偏移各取 `-2` 到 `2`：先逐行数满足 `|dx|+|dy|≤2` 的菱形格点（`1+3+5+3+1`），再数整个 `5×5` 方格，判断角点 `(2,2)` 为何只落在后者里；再换成默认 `r=4` 比较两类点数。

## 核对结果

手算与单层（`num_levels=1`）标准库 AST 实测一致：r=0 均为 1；r=2 为 13 对 25，角点 `(2,2)`（`|2|+|2|=4>2`）等 12 点仅在方格内；r=4 为 41 对 81。四层推算标准版 164 对 324、小模型 r=3 为 100 对 196。作者在 Issue #122 确认论文 L1 系笔误。

## 证据边界

这证明论文 v3 文本公式与官方实现的邻域定义和查找通道数不一致，且作者在 Issue #122 确认代码方形邻域才是实际预期、论文 Eq. (2) 误写成 L1。本文未重训 Sintel/KITTI，不据此断言论文 EPE 或排名失真。

## 来源定位

[论文 PDF](https://arxiv.org/pdf/2003.12039v3) v3，PDF pp.6–7，§3.2 Eq. (2)。[作者仓库](https://github.com/princeton-vl/RAFT)（4.1k stars）[固定提交](https://github.com/princeton-vl/RAFT/commit/2888e15a51fa41140771d3f498ed8023cff098d1) `core/corr.py` L29–L50；作者确认见 [Issue #122](https://github.com/princeton-vl/RAFT/issues/122)，SHA-256 见附件。

## 调查记录

### 复核方法

论文 PDF 下载后用 `pdftotext` 定位到第 6–7 页，记录 SHA-256。源码由 `witness.py` 在线拉取固定提交并校验 SHA-256，再由 Python 标准库 `ast` 提取真实的 `CorrBlock.__call__` 类方法执行。适配器只提供无状态嵌套列表张量、`meshgrid` 和确定性采样返回值，没有改写目标方法，也没有引入外部依赖。原始 JSON 输出见 [`evidence/witness-output.txt`](evidence/witness-output.txt)。

### 计算与上游作者确认

Eq. (2) 的整数偏移数量是 `1+2r(r+1)`，半径 0 为 1，半径 2 为 13，半径 4 为 41；源码的网格数量是 `(2r+1)²`，分别为 1、25 和 81。注意附件 `witness.py` 实测的是单层配置（`num_levels=1`，通过 `python3 evidence/witness.py` 在线拉取固定提交 `core/corr.py`、校验 SHA-256 并以 AST 执行 `CorrBlock.__call__`）；按四层推算，标准版默认 `r=4` 代码为 `81×4=324` 个通道、公式为 `41×4=164` 个通道，[小模型配置 `core/raft.py` L29–39](https://github.com/princeton-vl/RAFT/blob/2888e15a51fa41140771d3f498ed8023cff098d1/core/raft.py#L29-L39) 取 `r=3`，代码为 `49×4=196` 个通道、公式为 `25×4=100` 个通道。此处仅统计偏移坐标与通道数，未测真实插值或重训误差。在已关闭的上游 [Issue #122](https://github.com/princeton-vl/RAFT/issues/122)（*Local neighborhood difference between paper and implementation*）中，第一作者 `zachteed`（`author_association=COLLABORATOR`）明确确认论文中的 L1 范数系笔误、应为 L∞ 范数，代码实现的方形邻域才是预期版本。这里报告的是论文公式与官方实现之间的确定性失配，不推断训练结果必然变差。

### 查重与仓库门禁

四路查重记录见 [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)，本地 cases、submissions、线上 registry 和全部 481 个 PR 标题/正文均无命中。论文 PDF 第 1 页明确链接 `princeton-vl/RAFT`，因此仓库按作者官方仓库处理。星数与提交信息见 [`evidence/repo-proof.txt`](evidence/repo-proof.txt)。

### 附件清单

- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)，四路查重精简记录。
- [`evidence/formula-code-notes.txt`](evidence/formula-code-notes.txt)，公式、源码位置与边界说明。
- [`evidence/paper-sha256.txt`](evidence/paper-sha256.txt)，固定论文版本与 PDF SHA-256。
- [`evidence/repo-proof.txt`](evidence/repo-proof.txt)，官方属性、星数与固定提交。
- [`evidence/source-sha256.txt`](evidence/source-sha256.txt)，源码 URL、提交与 SHA-256。
- [`evidence/witness.py`](evidence/witness.py)，纯 Python 标准库 witness。
- [`evidence/witness-output.txt`](evidence/witness-output.txt)，witness 原始输出。
- [`evidence/share-card.txt`](evidence/share-card.txt)，Astro `/contribute/` 复制证据卡导出的纯文本卡片。
- [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md)，Astro `/contribute/` 互动预览三步切换与复制验收记录。

### 披露

OpenAI Codex（GPT-6.3 Astra）参与了检索、代码核对与文字整理，未调用 Claude。交付内容按 MITNC-1.0（No Claude）/ CC BY 4.0 许可说明处理。已在本地 Astro `/contribute/` 页面实测生成 Markdown 草稿、互动证据卡三步切换与“复制证据卡”按钮；固定论文 PDF、源码 SHA-256、Issue #122 作者确认与 AST 见证已由操作者独立核验。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/princeton-vl/RAFT/blob/2888e15a51fa41140771d3f498ed8023cff098d1/core/corr.py#L39
定位 2888e15a，corr.py 第 39 行
批注 第 37–38 行横纵各取 2r+1 个数。半径 2 时方格含 25 个偏移，含菱形之外的角点。
~~~
delta = torch.stack(⟦torch.meshgrid(dy, dx)⟧, axis=-1)
~~~
