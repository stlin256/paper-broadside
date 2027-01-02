# 新主张 · GPTQ（arXiv:2210.17323v2）

## 一句话标题

GPTQ 的 C4 采样把最后窗口排除，等长文本直接崩溃

## 一分钟读懂

GPTQ 论文用 C4 校准量化器，说明取 128 段、每段 2048 token。官方固定代码却把随机起点写成 `randint(0, token_count-seqlen-1)`。由于两端都包含，长度刚好等于窗口时会调用 `randint(0,-1)` 并抛错，长度更长时也永远取不到最后一个合法窗口。标准库 AST 见证在真实函数体上复现了两种边界。证据只说明校准加载器的确定性边界缺陷，不统计真实 C4 中命中边界的频率，也不改写论文表格分数。

## 原说法

论文第 6 页 §5 的 Setup 写明，GPTQ 使用 C4 的 128 个随机 2048-token 片段，并把该校准描述为通用、零任务数据。第 14 页 §A.3 的 Table 11/12 注释再次说明校准数据来自 C4 训练集。

## 动手核对

运行 `python3 evidence/witness.py`。脚本在线下载固定 commit 的 `datautils.py`，校验 SHA-256，用 AST 执行真实 `get_c4` 并沿用标准库 `random`。分别对 `length=5,6,4`、`seqlen=4` 运行多次采样，观察起点集合与等长异常。

## 核对结果

`length=5` 采样 8 次均返回起点 `0`、窗长 `4` 正常；`length=6` 采样 32 次起点集合为 `{0,1}`，合法最大起点 `2` 永不可达；`length=4` 通过第 73 行 `>= seqlen` 过滤后在第 75 行抛 `ValueError: empty range in randrange(0, 0)`。

## 证据边界

这证明固定版本 `get_c4` 的索引边界错误，不能证明作者实际抽到过等长样本，也不能量化 C4 真实文本触发率或校准后模型分数变化。`get_c4_new`、其他数据集入口和完整 GPU 量化流程没有在本稿中宣称已复核。若 C4 文本始终远长于 2048 token，影响可能只表现为末窗口分布缺失。

## 来源定位

论文 https://arxiv.org/pdf/2210.17323v2 （v2）第 6 页 §5 Setup、第 14 页 §A.3 表 11/12 注释；源码 https://github.com/IST-DASLab/gptq/blob/2d65066eeb06a5c9ff5184d8cebdf33662c67faf/datautils.py#L54-L100 （第 73–75、89–91 行）；Issue https://github.com/IST-DASLab/gptq/issues/59 （open）。哈希见附件。

## 调查记录

### 缺陷推导

Python `randint(a,b)` 包含 `a` 和 `b`。要从长度 `n` 的序列截取长度 `s` 的窗口，切片起点范围是 `0..n-s`。固定代码把上界写成 `n-s-1`，因此漏掉 `n-s`。当 `n=s` 时上界为 `-1`，闭区间为空，标准库会抛出 `ValueError`。训练和验证两处表达式均有此问题。

### AST 见证

[evidence/witness.py](evidence/witness.py) 只使用 Python 标准库。它在线拉取固定 commit，先校验源码 SHA-256，再从 AST 提取 `get_c4` 并执行真实函数体。见证给出低端正常对照、高端末窗口缺失和等长崩溃三种输出，原始结果保存在 [evidence/witness-output.txt](evidence/witness-output.txt)。替身只提供函数所需的无状态接口，没有复制或改写上游函数。

### 固定材料与链接核验

[evidence/source-verification.txt](evidence/source-verification.txt) 记录 commit、行号、文件 SHA-256 与 Issue 状态。[evidence/paper-verification.txt](evidence/paper-verification.txt) 记录 PDF SHA-256、逐页 `pdftotext` 命令和章节定位。[evidence/link-status.txt](evidence/link-status.txt) 记录正文所用 HTTPS 地址均由 `curl -fsSI` 实测 HTTP 200。临时 PDF 已删除，交付目录没有第三方 PDF、上游 `.py` 源码或整页文本。

### 四路查重

[evidence/dedup-proof.txt](evidence/dedup-proof.txt) 记录本地 `data/cases`、本地 `submissions`、在线 registry.json 和 `gh api --paginate --slurp` 全量 PR 标题正文的精简结果，GPTQ、arXiv 编号和固定仓库候选均零命中。

### 互动卡预览与披露

本稿已在 Paper Broadside 构建后的 `/contribute/` 页面完成真实 GenUI 互动卡解析、步骤切换与复制文本校验，导出的完整分享文本与实测记录见 [evidence/share-card.txt](evidence/share-card.txt) 与 [evidence/interactive-card-record.md](evidence/interactive-card-record.md)。本稿由 OpenAI Codex（GPT-6.3 Astra）与操作者协作完成检索、核对、独立复验与互动卡实测，未调用 Claude。原创代码与文档采用 MITNC-1.0（No Claude），原创 JSON 元数据采用 CC BY 4.0；第三方材料仅保留固定链接与哈希，不重新授权。

上游代码摘抄仅保留固定提交中三行原文并置于其原有许可语境，链接与批注用于核对，不重新授权 GPTQ 源码。

### 附件清单

- [evidence/dedup-proof.txt](evidence/dedup-proof.txt)　四路实时查重精简记录。
- [evidence/paper-verification.txt](evidence/paper-verification.txt)　固定 PDF 版本、页码与 SHA-256。
- [evidence/source-verification.txt](evidence/source-verification.txt)　固定 commit、代码行与文件 SHA-256。
- [evidence/link-status.txt](evidence/link-status.txt)　正文链接 HTTP 200 核验。
- [evidence/witness.py](evidence/witness.py)　标准库 AST 见证脚本。
- [evidence/witness-output.txt](evidence/witness-output.txt)　见证原始输出。
- [evidence/share-card.txt](evidence/share-card.txt)　Astro `/contribute/` 互动卡导出的完整分享文本。
- [evidence/interactive-card-record.md](evidence/interactive-card-record.md)　`/contribute/` 页面三步切换与复制文本实测记录。
- [evidence/word-counts.json](evidence/word-counts.json)　七段字数硬校结果。
- [evidence/LICENSE.txt](evidence/LICENSE.txt)　原创文件许可和 AI 披露。
- [evidence/sha256-manifest.txt](evidence/sha256-manifest.txt)　自排除的交付文件 SHA-256 清单。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/IST-DASLab/gptq/blob/2d65066eeb06a5c9ff5184d8cebdf33662c67faf/datautils.py#L73-L75
定位 2d65066e，datautils.py 第 73–75 行
批注 长度检查允许等长文本，但随机起点上界仍减一，长度等于窗口时闭区间为空且最后合法起点永远不会被抽到。
~~~
            if trainenc.input_ids.shape[1] >= seqlen:
                break
        i = random.randint(0, ⟦trainenc.input_ids.shape[1] - seqlen - 1⟧)
~~~
