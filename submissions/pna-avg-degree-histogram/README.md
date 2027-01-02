# PNA 旧版多加一个空桶，算出的平均度就从 1 降到 0.75

## 一句话标题

PNA 旧版多加一个空桶，算出的平均度就从 1 降到 0.75

## 一分钟读懂

图中三个节点的度数为 1、1、2，平均度应为 4/3。按度数分桶，计数是 [0,2,1]。PNA 的旧版示例把这种直方图交给图网络，后者直接平均各桶计数。只多预留一个空桶，平均值就从 1 变成 0.75，连用于缩放的对数均值也随之变化。

## 原说法

论文 v5 第 4 页公式 5 把 δ 定义为训练集所有节点的 `log(d_i+1)` 平均值。代码示例第 21–25 行明确构造度数直方图，再把它传入 PNA 层的 `deg` 参数。

## 动手核对

把假设的度数直方图 [0,2,1] 扩为 [0,2,1,0]。分别把计数相加除以桶数，再按每个度数乘以该桶节点数，求和除以节点总数。把度数换成 log(度数+1) 后再比较。

## 核对结果

两组计数总和都是 3，直接除以桶数分别得 1 和 0.75。按节点求平均都得 4/3。代码的对数均值从约 0.5973 变成 0.4479，按论文公式 5 都应约为 0.8283。

## 证据边界

公式 5 定义的是对数均值，普通平均度用于解释分母。示例预留 10 个桶，三桶和四桶是模拟对照。若传入逐节点度数，原表达式适用。后续版本已改为加权，未重跑训练。

## 来源定位

https://arxiv.org/pdf/2004.05718v5 论文 v5 PDF 第 4 页公式 5、第 5 页公式 7。 https://github.com/lukecavabarrett/pna/tree/0eb37d5802ffbc0ed933bab0b075473da5d78ecc 固定提交，`models/pytorch_geometric/pna.py` 第 79–84、210–215 行。`example.py` 第 21–25 行。修复见 https://github.com/lukecavabarrett/pna/commit/b97c08a24e6f30de20ca1481f6c513fbee28cf68。

## 调查记录

### 对照与复跑

示例第 22 行预分配 10 个桶，第 25 行累加计数。模拟例只在末尾多留一个度数为 3 的空桶，三名节点没有变化。直接取计数平均的分母从 3 变成 4。见证执行 PNAConv 第 79–84 行，并将两组加权结果与逐节点列表 [1,1,2] 的独立计算比较。第 210–215 行为静态对照。

从对应固定提交取得外部文件后，在投稿目录运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py --upstream pna.py`。

### 发现与复核

论文 v5 第 4 页 Equation 5 的分母是训练节点数。固定提交 `0eb37d5802ffbc0ed933bab0b075473da5d78ecc` 的 `pna.py` 第 79–84 行和第 210–215 行对 `deg` 直接调用 `mean()`、`log().mean()`、`exp().mean()`。同一提交的 `example.py` 第 21–25 行用 `torch.bincount` 累加每个度数桶的节点数，所以这里的 `deg` 是计数直方图。正确复算应为 `sum_k count[k] * f(k) / sum_k count[k]`。

### 固定材料与实跑

论文 PDF v5 SHA-256 为 `92c6697d7068366c1546cf8c88721dd4b67514c9a6eef0816579c454f871757b`。上游 `pna.py` SHA-256 为 `abe4c33cbc35c05585831a22e081569d9a53e4668e1d6adde4c1c8f50bffc26b`，`example.py` SHA-256 为 `45b2999e57c1a53545db6779dd1ed426b30f3432aedee6ac1bac445132f03cc3`。`witness.py` 只用 Python 标准库，校验上游哈希后用 AST 抽取并执行原始赋值表达式。实跑覆盖混合直方图 `[0,2,1]`、追加空桶的 `[0,2,1,0]`、单一度数 `[0,3]`、零度数 `[5]`、空直方图 `[0,0]` 以及逐节点度数列表对照 `[1,2,2]`。完整数值在 `evidence/witness-output.json`。

### 反向检查与查重

后续修复提交 `b97c08a24e6f30de20ca1481f6c513fbee28cf68` 新增 `total_no_vertices` 和 `bin_degrees`，按直方图桶加权。四重查重记录见 `evidence/dedup-proof.txt`，本地案例与投稿、线上 registry、上游全部 PR 标题均为零命中。页码复核见 `evidence/paper-page-check.txt`。未据此计算完整训练指标，也未声称所有后端都受影响。

### 证据附件与许可

- [`evidence/witness.py`](evidence/witness.py) 是原创标准库 AST 见证脚本，MITNC-1.0 (No Claude)。
- [`evidence/witness-output.json`](evidence/witness-output.json) 是原创结构化实跑结果，CC BY 4.0。
- [`evidence/word-counts.json`](evidence/word-counts.json) 是原创字数校验元数据，CC BY 4.0。
- [`evidence/source-metadata.json`](evidence/source-metadata.json) 是原创来源与哈希元数据，CC BY 4.0。
- [`evidence/share-card.md`](evidence/share-card.md)、[`evidence/share-card.txt`](evidence/share-card.txt) 与 [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md) 是证据卡及复制卡与待测步骤，MITNC-1.0 (No Claude)。
- [`evidence/LICENSE.txt`](evidence/LICENSE.txt) 是分层许可声明，MITNC-1.0 (No Claude)。
- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)、[`evidence/paper-page-check.txt`](evidence/paper-page-check.txt)、[`evidence/hash-check.txt`](evidence/hash-check.txt) 和 [`evidence/fetch-upstream.sh`](evidence/fetch-upstream.sh) 是原创核查记录与复现辅助，MITNC-1.0 (No Claude)。
- 上游材料沿用原许可。AI 披露为 Codex GPT-6.3 Astra，未使用 Claude。

### 短摘抄许可与卡片核验

上游短摘抄保留原许可与语境，不重新授权。复制卡中的同一摘抄也遵循原许可。正文和附件的原创许可仅适用于原创部分。本版由 Codex 复核，复制卡由仓库函数生成，待主代理浏览器复测。原稿查重和页码记录沿用原核查日期。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/lukecavabarrett/pna/blob/0eb37d5802ffbc0ed933bab0b075473da5d78ecc/models/pytorch_geometric/pna.py#L81-L82
定位 0eb37d58，pna.py 第 81–82 行
批注 输入为直方图时，直接平均的是各桶的节点数。下一行也对计数做对数变换。
~~~
            'lin': ⟦deg.mean().item()⟧,
            'log': (deg + 1).log().mean().item(),
~~~
