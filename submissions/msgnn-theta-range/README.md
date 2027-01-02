# 新主张 · MSGNN（LoG 2022 / PMLR 198）

## 一句话标题

MSGNN 相位可为负，单位边在上限处失去方向

## 一分钟读懂

MSGNN 用复数相位区分一条边的两个方向。论文写相位在 0 到 π 之间，上游已更正为 −π 到 π。对单条单位边，按论文上限取值时，正、反方向分别转了半圈，落在同一个点。把上限减半后各转四分之一圈，虚部一正一负，又能区分方向。

## 原说法

LoG 论文第 4 页第 3.2 节定义 `q₀=1/[2 maxᵢⱼ(Aᵢⱼ−Aⱼᵢ)]`，声称 `Θ⁽q⁾` 元素属于 `[0,π]`，同时又声明 `Θ⁽q⁾` 反对称并用 `Θᵢⱼ⁽q⁾=2πq(Aᵢⱼ−Aⱼᵢ)` 编码边方向。

## 动手核对

取单条单位边，两个方向的权重分别为 1 和 0，故 q₀=1/2。把 q=0、q₀/2、q₀ 代入相位公式 2πq(±1)。比较两个方向的复指数，再核对见证里的拉普拉斯矩阵非对角项。

## 核对结果

两版函数在替身上结果一致。q=0 时虚部为零。上游建议的 q₀/2 正是 0.25，相位 ±π/2，非对角项虚部为 (−0.5,+0.5)，可区分方向。q₀=0.5 时相位 ±π，复指数同为 −1，虚部绝对值约 6.12×10⁻¹⁷。

## 证据边界

在 0<q≤q₀、方向权重差非零时，正反相位只有达到 ±π 才会这样重合。取 q₀ 时只有绝对权重差最大的边达到端点。q=0 则根本不编码方向。未重训或比较论文成绩。

## 来源定位

论文 https://proceedings.mlr.press/v198/he22c/he22c.pdf （PMLR 198）PDF 第 4 页 §3.2 `q₀` 与式 (1)–(2)；代码 https://github.com/SherylHYX/MSGNN/blob/da5cfd40ba10f21d3843b6c00e3ab29773d5f042/src/get_magnetic_signed_Laplacian.py#L80 ；更正 https://github.com/SherylHYX/MSGNN/blob/da5cfd40ba10f21d3843b6c00e3ab29773d5f042/README.md#L115 。

## 调查记录

### 选题与查重

候选方向为图神经网络，未命中已覆盖论文清单。选定后完成四路实时查重（本地 `data/cases`、`submissions`、在线 `registry.json` 与 GitHub 全量 PR 标题正文），均为零命中，完整命令和结果见 [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)。

### 复核方法与数学后果

固定下载 PMLR 198 官方 PDF（共 39 页，SHA-256 `b4b9614e84d2a31a8d1a35e74f28e6ccfae85d10e39336ee7cb759a54c4351b2`），用 `pdftotext -f 4 -l 4 -layout` 逐页核对第 4 页后删除临时文件。`evidence/witness.py` 仅使用 Python 标准库，在线拉取并校验官方初始提交 `9b944c4b432d3cea5d5995fa65b8235a0edd686d` 与后续固定提交 `da5cfd40ba10f21d3843b6c00e3ab29773d5f042` 的 `src/get_magnetic_signed_Laplacian.py` SHA-256，使用 `ast` 提取真实函数并在最小 Tensor/torch stub 上执行：

- `q=0` 正常对照：两条对称边实部 `[-0.5, -0.5]`、虚部 `[0.0, 0.0]`。
- `q=q₀/2=0.25` 对应上游减半方案：两条对称边相位为 `[+π/2, -π/2]`，虚部为 `[-0.5, +0.5]`，负半圈相位直接证伪论文 `[0,π]` 区间声明。
- `q=q₀=0.5`（按论文第 4 页公式对单条单位边计算）：两条对称边相位为 `[+π, -π]`，由于 `exp(iπ) = exp(-iπ) = -1`，实跑输出实部 `[0.5, 0.5]`、虚部 `[-6.12e-17, +6.12e-17]`（数值零），在该单边图上 `H^(q₀)` 退化为实对称矩阵，最大差值边的方向信息被完全消去。

### 上游更正与复制文案

官方仓库 [README.md 第 115 行](https://github.com/SherylHYX/MSGNN/blob/da5cfd40ba10f21d3843b6c00e3ab29773d5f042/README.md#L115)（SHA-256 `e0daf314164228cf0098d1be02d09493f7d7cd4dce40f51a1b241b238bb23ccf`）已明确承认 LoG 发表版将 `[−π,π]` 错印为 `[0,π]`，并说明若需半圆区间需将 `q₀` 分母中的 `2` 替换为 `4`（即 `q₀/2` 对应 `[−π/2, π/2]`）。本版复制文案由站点格式化函数生成，待主代理浏览器复测。记录见 `evidence/share-card.txt` 与 `evidence/interactive-card-record.md`。

### 附件清单

- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt) 四路查重的完整命令与零命中结果。
- [`evidence/paper-location.txt`](evidence/paper-location.txt) 固定 PDF 版本、页码、SHA-256 和逐页核对摘要，不含 PDF。
- [`evidence/source-integrity.txt`](evidence/source-integrity.txt) 两个固定代码提交、哈希和提交历史检查，不含上游源码。
- [`evidence/witness.py`](evidence/witness.py) 纯标准库 AST witness 与最小 stub，按 MITNC-1.0 提供。
- [`evidence/witness-output.txt`](evidence/witness-output.txt) witness 原始 JSON 输出。
- [`evidence/check-lengths.py`](evidence/check-lengths.py) 正文七段字数与敏感路径硬校脚本。
- [`evidence/length-check.txt`](evidence/length-check.txt) 字数硬校结果。
- [`evidence/share-card.txt`](evidence/share-card.txt) 站点格式化函数生成的完整分享文本。
- [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md) 本版复制文案校验与待复测项。

本稿只引用公开论文、公开仓库和本次复算，不附第三方 PDF 或上游源码文件。正文和 witness 由 OpenAI Codex (GPT-6.3 Astra) 与操作者协作完成并复算，未调用 Claude。原创文档和脚本按 MITNC-1.0 提供，原创数据说明按 CC BY 4.0；第三方论文与代码仍以各自公开许可为准。

### 本版许可与核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅供核对，不重新授权。本次由 Codex 修订、复算并生成分享卡。正文、摘抄、全部附件、互动步骤和分享卡的本人核对范围及利益关系以投稿人实际声明为准，本记录不代为确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/SherylHYX/MSGNN/blob/da5cfd40ba10f21d3843b6c00e3ab29773d5f042/src/get_magnetic_signed_Laplacian.py#L80
定位 da5cfd40，get_magnetic_signed_Laplacian.py 第 80 行
批注 复指数中的相位随 q 和两个方向的边权差共同变化。
~~~
    edge_weight_q = torch.exp(1j * ⟦2* np.pi * q * edge_attr[:, 1]⟧)
~~~
