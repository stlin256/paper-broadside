# 新主张 · FEDformer（ICML 2022）

## 一句话标题

FEDformer 频域核固定成 8 头，非 8 头配置会在官方代码中崩溃。

## 一分钟读懂

FEDformer 用频域运算预测长时序。论文式（4）把每个频率的核写成 D×D 通道矩阵，代码却把它拆成固定 8 组。入口仍允许设置 n_heads。标准 8 头的形状对照能通过，d_model=12、n_heads=6 的最小实测在 einsum 处报头数不匹配。这证明实现没有兑现可配置头数，也和式（4）的全通道核不同；没有重算论文主表，不能据此宣称默认成绩失效。

## 原说法

论文第 6 页式（4）定义 FEB-f 的参数 R∈C^(D×D×M)，输出通道对全部 D 个输入通道求和。官方实现的 FourierBlock 与 FourierCrossAttention 却都把第一维写成 8，并按输入的 H 维分组。命令行还公开了 n_heads 参数。

## 动手核对

固定官方 commit，打开 FourierCorrelation.py 第 41–58 行。用 d_model=12、n_heads=6、M=2 构造 q=(1,8,6,2)，先记录权重形状，再执行 forward。对照 d_model=16、n_heads=8、q=(1,8,8,2)。两次都运行 evidence/witness.py，不改上游文本。

## 核对结果

标准对照的权重为 (8,2,2,2)，forward 通过。6 头反例的期望形状是 (6,2,2,2)，代码实际给 (8,1,1,2)，执行到原始 einsum 时得到 H=6 对 H=8 的 ValueError。交叉注意力类也保留同一硬编码。

## 证据边界

上游 Issue 92 仍是 open，标题直接指出 FourierBlock 的 8 头问题，作者关联为 NONE。没有合并修复可供对照。此证据没有训练数据或主表重算，也不能排除作者只打算支持 8 头的解释；但该限制未在入口声明，且式（4）的 D×D 核与实现结构仍不相同。

## 来源定位

[论文 PDF](https://proceedings.mlr.press/v162/zhou22g/zhou22g.pdf) PMLR 162 第 6 页 §4.2 式（4）与式（6）–（7）。[固定 commit](https://github.com/MAZiqing/FEDformer/commit/c0f6b972def125691434d62be1ecadf710ae921a) 的 FourierCorrelation.py L40–58、AutoCorrelation.py L149–166、run.py L56–60。[Issue 92](https://github.com/MAZiqing/FEDformer/issues/92) 的标题与状态。PDF 与源码哈希见附件。

## 调查记录

### 复核路径

固定代码 commit 为 `c0f6b972def125691434d62be1ecadf710ae921a`。在线下载三个源码文件并核对 SHA-256，记录在 `evidence/source-sha256.txt`。固定 PDF 下载后以 `pdftotext` 逐页检查，临时 PDF 已删除，摘要信息在 `evidence/pdf-info.txt`，哈希在 `evidence/pdf-sha256.txt`。四路查重覆盖本地 `data/cases`、本地 `submissions`、在线 registry 和所有 GitHub pulls，记录见 `evidence/dedup-proof.txt` 与 `evidence/dedup-local.txt`，均无 FEDformer 命中。

### 代码见证

`evidence/witness.py` 是纯 Python 标准库脚本。它在线拉取固定 commit，先校验源码 SHA-256，再用 `ast` 提取并执行上游 `get_frequency_modes`、`FourierBlock` 和 `FourierCrossAttention`。形状桩只模拟张量形状与 `einsum` 的真实兼容条件，没有改写上游类或注入错误。`evidence/witness-output.txt` 保存了 8 头正常对照和 6 头触发反例的原始输出。

### 结论、互动卡预览与未做项

直接观察是固定第一维 8、非 8 头触发形状错误。公式对照显示论文要求的频域核是 D×D，而代码是按头分块的参数。推断限于实现契约和最小输入，未声称影响论文已报告的默认 8 头训练结果，也未运行完整数据集训练。本稿已在 Paper Broadside 构建后的 `/contribute/` 页面完成真实 GenUI 互动卡解析、步骤切换与复制文本校验，结果见 [`evidence/share-card.txt`](evidence/share-card.txt) 与 [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md)。

### AI 与许可

OpenAI Codex（GPT-6.3 Astra）与操作者协作完成检索、源码核对、独立复验与互动卡实测，未调用 Claude。拟公开的原创代码与文档按 MITNC-1.0，原创数据按 CC BY 4.0。

上游代码摘抄仅保留固定提交中三行原文并置于其原有 MIT 许可语境，链接与批注用于核对，不重新授权上游代码。

### 附件清单

- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt) 四路查重的精简记录，可公开。
- [`evidence/dedup-local.txt`](evidence/dedup-local.txt) 本地两目录查重输出，可公开。
- [`evidence/pdf-sha256.txt`](evidence/pdf-sha256.txt) 固定论文 PDF 哈希，可公开。
- [`evidence/pdf-info.txt`](evidence/pdf-info.txt) PDF 页数和元信息，可公开。
- [`evidence/source-sha256.txt`](evidence/source-sha256.txt) 固定 commit 源码哈希，可公开。
- [`evidence/formula-code-map.txt`](evidence/formula-code-map.txt) 公式、代码位置和最小输入映射，可公开。
- [`evidence/issue-92-metadata.txt`](evidence/issue-92-metadata.txt) Issue 标题、状态和作者关联元数据，可公开。
- [`evidence/url-head-check.txt`](evidence/url-head-check.txt) 提交前 URL `curl -fsSI` 结果，可公开。
- [`evidence/checks.txt`](evidence/checks.txt) 复核范围与未做项，可公开。
- [`evidence/witness.py`](evidence/witness.py) 纯标准库 AST 见证脚本，可公开。
- [`evidence/witness-output.txt`](evidence/witness-output.txt) 见证脚本原始输出，可公开。
- [`evidence/validate_readme.py`](evidence/validate_readme.py) 七段字数、标题和敏感字段硬校脚本，可公开。
- [`evidence/share-card.txt`](evidence/share-card.txt) Astro `/contribute/` 互动卡导出的完整分享文本，可公开。
- [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md) `/contribute/` 页面三步切换与复制文本实测记录，可公开。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/MAZiqing/FEDformer/blob/c0f6b972def125691434d62be1ecadf710ae921a/layers/FourierCorrelation.py#L40-L42
定位 c0f6b972，FourierCorrelation.py 第 40–42 行
批注 FourierBlock 的权重张量首维固定为 8，入口传入其他头数时会与 H 维分组不匹配。
~~~
        self.scale = (1 / (in_channels * out_channels))
        self.weights1 = nn.Parameter(
            self.scale * torch.rand(⟦8, in_channels // 8⟧, out_channels // 8, len(self.index), dtype=torch.cfloat))
~~~
