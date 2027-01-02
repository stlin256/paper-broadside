# DAVIS 缩小边界图时，首个边界点就可能写到图外

## 一句话标题

DAVIS 缩小边界图时，首个边界点就可能写到图外

## 一分钟读懂

DAVIS 用边界匹配衡量视频分割质量。把一张 4 行 8 列的图缩成 2 行 4 列，只让第 0 行第 4 列为 1。从零编号时，第 3 和第 4 列都是边界。程序先把第 3 列映到输出列 4，已经超出 0 到 3 的范围。默认同尺寸评测不走这条路径。

## 原说法

论文第 3 节把 F 定义为边界像素的匹配 F 值，并把 J 与 F 的平均作为整体指标。代码 `_seg2bmap` 的注释写明 `width`、`height` 不应大于输入尺寸，并在不同尺寸时生成目标边界图。

## 动手核对

把第 0 行写成 00001000，其余行全为 0。比较每个像素和右、下、右下邻居，任一不同就标边界。这组尺寸下输出列等于源列加 1。从左到右，哪一次写入先越界？

## 核对结果

源点 (0,3) 右边是 1，源点 (0,4) 右边是 0，两点都满足写入条件。完整缩放循环先在 (0,3) 写目标 (0,4) 时抛出 IndexError。单独计算 (0,4) 才得到目标 (0,5)。

## 证据边界

默认同尺寸的边界评测不触发缩放。全零图没有边界点，缩放循环也不会写入。这里验证一种合法输入能触发越界，未复算历史排行榜。

## 来源定位

论文 https://arxiv.org/abs/1704.00675v3 ，PDF v3 第 3 页的 J、F 定义和整体均值公式。代码 https://github.com/davisvideochallenge/davis2017-evaluation/blob/ac7c43fca936f9722837b7fbd337d284ba37004b/davis2017/metrics.py#L122-L178 ，固定提交 `ac7c43fca936f9722837b7fbd337d284ba37004b`，文件 SHA-256 见 `evidence/source-check.txt`。论文下载哈希和逐页核对见 `evidence/paper-page-check.txt`。

## 调查记录

### 固定版本与证据

- 论文固定为 arXiv:1704.00675v3。实际下载后用 `pdftotext -f 3 -l 3` 核对 PDF 第 3 页，确认第 3 节写出区域 J、边界 F、以及 `M(S)=[m(J,S)+m(F,S)]/2`。
- 代码固定为 `davisvideochallenge/davis2017-evaluation` 提交 `ac7c43fca936f9722837b7fbd337d284ba37004b`。`davis2017/metrics.py` 的原始 SHA-256 为 `a71bfb6d2da563ebf50251bda9876cf0b4b6193842543b0a3a286190529e26be`。相关行是 122–178，尤其是注释 129–130、断言 150–152、分支 167–170、索引计算 174–176。
- 未收录全文。

### AST 见证与最小反例

运行命令如下，`<fixed-checkout>` 指向该提交的外部只读检出目录。

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py \
  --upstream <fixed-checkout>/davis2017/metrics.py \
  --out evidence/results.json
```

`witness.py` 只使用 Python 标准库。它先校验上游文件 SHA-256，再用 `ast` 提取 `_seg2bmap` 的断言、同尺寸分支、`j` 和 `i` 表达式，以及第 176 行的真实写入语句。见证执行了同尺寸对照、合法等比例缩放、缩放写入异常和高度越界控制样例。`evidence/results.json` 记录了 `i=5`、目标列范围 0–3、实际 `IndexError`，以及断言在 `height=5>h` 的控制样例中错误通过。

指定点单独求值的条件为：源 `(h,w)=(4,8)`，目标 `(2,4)`，`x=4`。源码把 `width` 除以 `h`，并在 0-based 循环中保留 1-based 偏移，得到 `i=5`。目标数组按 0-based 访问时列 5 不存在。这个结论来自固定源码表达式的实跑，不是手工改写后的替代实现。

第 81–82 行的 f_measure 对两张掩码均使用默认尺寸，因此不会进入本例的缩放分支。

### 完整缩放循环

4×8 二值图只有 (0,4) 为 1。按第 154–161 行构造右、下、右下邻居，逐像素执行第 162 行异或表达式并处理末行末列。第 0 行第 3 列与右邻不同，第 4 列与三个邻居都不同，只有这两处为真。执行第 171–176 行原循环，先按列再按行，第一次写入来自 (0,3)，目标 (0,4) 已越界。完整循环未到达源点 (0,4)，该点的 i=5 是分开求值的结果。全零图走同一循环而不写入。数组由标准库网格替代，未执行整套 NumPy 评测。

### 四重查重

`evidence/dedup-proof.txt` 在写稿前完成并记录了三处实时结果：本地 `data/cases` 与 `submissions` 零命中，线上 registry 根路径零命中，`gh api --paginate` 拉取的全部 366 个历史 PR 标题零命中。搜索词收窄为 `seg2bmap`、`davis2017`、`boundary map`、`resize-index` 和本案中文标题，排除了普通机构名中的 “Davis”。

### 附件清单、许可与披露

上游短摘抄及分享卡中的对应引文保留原许可与语境，不重新授权。原创部分的许可不涵盖这些引文。本版由 Codex GPT-6.3 Astra 补充对照与摘抄，浏览器复测、本人利益关系和附件许可及脱敏确认均待完成。

- `evidence/witness.py`：原创标准库 AST 见证脚本，MITNC-1.0（No Claude）。
- `evidence/results.json`：本案实跑结果，原创结构化证据元数据，CC BY 4.0。
- `evidence/word-counts.json`：按 `len(body.strip())` 生成的八段字数核验，原创结构化元数据，CC BY 4.0。
- `evidence/dedup-proof.txt`、`evidence/source-check.txt`、`evidence/paper-page-check.txt`：原创调查记录，MITNC-1.0（No Claude）。
- `evidence/reader-card.md`、`evidence/LICENSE.txt`、`evidence/share-card.txt`、`evidence/interactive-card-record.md`：证据卡草稿、分层许可声明及复制卡校验记录（待复测）。
- 第三方论文和代码列出固定链接、哈希与必要短摘抄，未把第三方完整源码或 PDF 放入包内。

AI 参与工具为 Codex GPT-6.3 Astra，未使用 Claude。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/davisvideochallenge/davis2017-evaluation/blob/ac7c43fca936f9722837b7fbd337d284ba37004b/davis2017/metrics.py#L173-L176
定位 ac7c43f，metrics.py 第 173–176 行
批注 只写入边界点。横向公式用目标宽度除以源高度，示例中输出列比源列大 1。
~~~
                if b[y, x]:
                    j = 1 + math.floor((y - 1) + height / h)
                    i = 1 + math.floor((x - 1) + ⟦width / h⟧)
                    bmap[j, i] = 1
~~~
