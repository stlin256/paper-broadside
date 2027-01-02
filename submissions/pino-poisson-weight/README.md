## 一句话标题

PINO 旧版非字典分支在权重为零时仍计入内部损失

## 一分钟读懂

PINO 训练时会合并方程内部和边界上的误差。假设内部损失是 100，边界损失是 0，想暂时关掉内部项，就把它的权重设成 0。旧版 PoissonEqnLoss 对非字典输入用加法，结果仍是 100。字典输入和修复版都得到 0。

## 原说法

论文第 4 页式（3）组合内部残差和带权边界项。内部权重要乘到内部损失上这一具体约定，来自 PoissonEqnLoss 的参数说明。

## 动手核对

固定内部损失 100、边界损失 0、边界权重 1。内部权重先取 0，再取 0.01。分别把权重与内部损失相加、相乘。两种输入分支能否都关掉内部项？

## 核对结果

权重为 0 时，旧版非字典分支算出 100，修复版及两版字典分支均为 0。权重改成 0.01 时，非字典分支旧版为 100.01，修复版为 1。

## 证据边界

上游已把加法改成乘法。这里用固定损失替身执行两版调用函数，验证数值组合。若始终传字典就不会触发该差异。未运行训练或测量梯度，也不能据此推算论文成绩。

## 来源定位

论文 https://arxiv.org/pdf/2111.03794v2 arXiv v2，PDF 第 4 页 §2.2 式 (3)(4)。旧代码 https://github.com/neuraloperator/neuraloperator/blob/c974096a91fe484ae4059810f6bdddc0c8922b0d/neuralop/losses/equation_losses.py#L217-L224，固定提交 c974096。修复代码 https://github.com/neuraloperator/neuraloperator/blob/33c5f944e1575fe41927c0f2f0c9f9a4813df68c/neuralop/losses/equation_losses.py#L217-L224，固定提交 33c5f94。

## 调查记录

### 证据清单与AI说明
- [`evidence/witness.py`](evidence/witness.py) 只用 Python 标准库下载固定源码、校验哈希、解析 AST 并执行原始 `__call__`。原创脚本按 MITNC-1.0 提供。
- [`evidence/witness-output.txt`](evidence/witness-output.txt) 是见证脚本原始输出，含正常例、最小反例、零权重、零内部残差边界和字典分支对照。原创实验记录按 CC BY 4.0 提供。
- [`evidence/source-hashes.txt`](evidence/source-hashes.txt) 记录 PDF、缺陷提交、修复提交和所测版本的 SHA-256。
- [`evidence/pdf-page4-check.txt`](evidence/pdf-page4-check.txt) 记录用 `pdftotext -f 4 -l 4` 逐页核对的页码、公式和原创摘要，未粘贴整页文本。
- [`evidence/sources.json`](evidence/sources.json) 汇总公开来源、版本、行号、用途和许可说明。
- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt) 记录本地、在线登记库和 GitHub 全量 PR 的四重查重结果。
- [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md) 与 [`evidence/share-card.txt`](evidence/share-card.txt) 分别记录生成校验与复制卡原文。

本次仅使用 Codex（GPT-6.3 Astra）辅助检索、复算和写作，未调用 Claude。未使用私人数据，未复制整页 PDF 文本。

### 对照与复跑

旧版第 219 行按权重乘内部损失，第 222 行在非字典分支改用加法。修复提交将后者也改为乘法。零权重实验只改变输入类型和版本，内部损失固定 100、边界损失固定 0。另保留内部损失本身为零的对照，区分损失为零与权重为零。两种分支都用固定返回值替代实际残差计算。

在投稿目录运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py`。默认联网读取固定源码，校验 SHA-256 后在内存中执行选定部分。标准输出与所附见证结果逐字节比对。

### 摘抄许可与核对范围

上游短摘抄及复制卡中的同一引文保留原许可与语境，不重新授权。未附完整源码或论文。原稿查重记录只对应当时的检索范围。本轮由 Codex（GPT-6.3 Astra）辅助核对、修订和复跑，复制卡由站点函数生成，待主代理浏览器复测。正文、摘抄、全部附件、互动、分享卡和利益关系须由投稿人本人确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/neuraloperator/neuraloperator/blob/c974096a91fe484ae4059810f6bdddc0c8922b0d/neuralop/losses/equation_losses.py#L222
定位 c974096a，equation_losses.py 第 222 行
批注 非字典分支将权重与内部损失相加。第 219 行的字典分支使用乘法。
~~~
            interior_loss = ⟦self.interior_weight +⟧ self.interior_loss(out, **kwargs)
~~~
