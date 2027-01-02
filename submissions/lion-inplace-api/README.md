# 新主张 · https://arxiv.org/abs/2302.06675v4

## 一句话标题

Lion 旧版把不支持的 inplace 参数传给了 add_

## 一分钟读懂

Lion 用梯度和动量决定参数更新方向。官方旧版在有梯度的第一次更新中，把 inplace 传给了不接受它的 add_。用按文档签名写的 FakeTensor 替身运行时，这一步报 TypeError。上游同时改了两个地方。只去掉这个关键字、保留原来的取符号方式也能更新。

## 原说法

论文《Symbolic Discovery of Optimization Algorithms》第 2 页 Program 1 给出 Lion 的更新顺序。官方仓库 c7392f2 把 inplace 当作 Tensor.add_ 参数。上游随后以 “Fix the inplace sign operation” 提交 b21d6ce 修复。

## 动手核对

查 Tensor.add_ 的文档签名。固定初值和梯度为 1、学习率 0.1、权重衰减 0，用同一替身依次运行旧版、仅删 inplace=True 且保留 torch.sign(update) 的对照、上游修复版。哪组能更新参数？

## 核对结果

旧版在 FakeTensor.add_ 处抛出 TypeError，提示不接受 inplace。仅删除该参数后，参数值从 1 降至 0.9。上游同时改用原地取符号的版本也得到 0.9。

## 证据边界

本次执行的是固定版本的 Lion.step，张量和优化器基类由标准库替身提供。没有安装真实 PyTorch 或复跑训练。自定义张量如果接受额外关键字，表现可能不同。

## 来源定位

论文 https://arxiv.org/abs/2302.06675v4，PDF 第 2 页 Program 1。坏版本 https://github.com/google/automl/blob/c7392f2bab3165244d1c565b66409fa11fa82367/lion/lion_pytorch.py#L79-L83，修复版本 https://github.com/google/automl/blob/b21d6ced9bc9b748e1c8ab9fdebf2c44c57e63ae/lion/lion_pytorch.py#L79-L83。PyTorch 文档 https://docs.pytorch.org/docs/stable/generated/torch.Tensor.add_.html 给出 `Tensor.add_(other, *, alpha=1)`。

## 调查记录

### 核查摘要

对象是 *Symbolic Discovery of Optimization Algorithms* 的 Lion 优化器及其官方 `google/automl` PyTorch 实现。论文精确版本为 arXiv:2302.06675v4，PDF SHA-256 记录在 `evidence/paper-page-check.txt`。使用 `pdftotext -layout -f 2 -l 2` 逐页核对 Program 1，保留了程序标记行而没有保存 PDF 或整页文本。Program 1 的顺序是插值、符号函数、动量插值、解耦权重衰减和学习率缩放。

坏版本固定为提交 `c7392f2bab3165244d1c565b66409fa11fa82367`。其文件 `lion/lion_pytorch.py` 第 79–83 行的 AST 调用在第 81 行向 `Tensor.add_` 传入 `inplace=True`。该文件的 SHA-256 是 `4a318e83db53703a9dfd2a446b931c3eba6eee7561d98d48e6b1901909aa5bde`。坏提交标题已按 git 原文记录在 `evidence/version-check.txt`。

修复版本固定为提交 `b21d6ced9bc9b748e1c8ab9fdebf2c44c57e63ae`，父提交正是坏版本，提交标题逐字为 “Fix the inplace sign operation”。第 81 行改为对更新张量调用 sign_，再传入 `add_` 的合法参数。修复文件 SHA-256 是 `5ea5d205df80a0cf5f4794e50e3ffe27628e036c4d37664554a424f7b186f9fb`。调查时仓库 HEAD 为 `6a54c8741e7c3265d4547c4f35f47a0391122dc5`，已包含修复后的形式。

### 标准库见证

`evidence/witness.py` 只使用 Python 标准库。它默认用 `urllib.request` 在线拉取坏版本和修复版本，检查 SHA-256，解析 AST 并执行两份真实 `Lion.step` 函数。为避免引入第三方依赖，脚本提供了最小 PyTorch API 替身。该替身严格实现文档所列的 `Tensor.add_(other, *, alpha=1)` 接口，并在收到额外 `inplace` 关键字时抛出同类 TypeError。见证输出保存在 `evidence/witness-output.txt`，结果是有梯度的旧版首步由 FakeTensor.add_ 抛出 TypeError，修复版通过。另从旧版第 81 行的调用节点只删掉 inplace 关键字，保留 torch.sign(update) 和学习率参数。初值 1、梯度 1、学习率 0.1、权重衰减 0 时，这组和修复版都更新至 0.9。脚本支持可选 `--repo-path` 读取本地坏版本文件，但本次运行使用在线固定提交。

这项见证验证的是 API 调用能否进入一次优化步骤，不是完整训练复现。论文的 Program 1 不包含 `inplace` 这个框架级关键字，因而该错误不会改变算法公式，会在按文档签名建模的替身上阻止更新。

### 反向核查与未做项

PyTorch 一手文档给出的 `Tensor.add_` 签名只含 `other` 和 `alpha`。坏提交与修复提交的链接、行号、标题和哈希均记录在 `evidence/version-check.txt`。四重查重覆盖本地 `data/cases`、`submissions`、在线根路径 `registry.json` 和 GitHub 全量 PR 标题与正文，均为零命中，详见 `evidence/dedup-proof.txt`。

可能改变判断的条件是某个非标准张量对象实现了自定义 `add_` 并接受 `inplace`。要区分这种情况，需要在对应运行环境中实测该对象的调用签名。没有做旧版 PyTorch 的完整安装、训练或论文表格重算，因此不报告性能、收敛或排名影响。

### 附件清单

| 文件 | 来源 | 用途 | 可公开范围与许可 |
|---|---|---|---|
| [`evidence/witness.py`](evidence/witness.py) | 投稿人自编标准库脚本 | 在线取源、哈希校验、AST 定位和真实 `Lion.step` 见证 | 原创代码，可公开，MITNC-1.0（No Claude） |
| [`evidence/witness-output.txt`](evidence/witness-output.txt) | 运行见证脚本生成 | 保存原始运行输出 | 原创运行记录，可公开，CC BY 4.0 |
| [`evidence/paper-page-check.txt`](evidence/paper-page-check.txt) | arXiv PDF 的页码与哈希核对 | 记录第 2 页 Program 1 和 PDF SHA-256 | 仅含链接、页码、短摘要与哈希，不含 PDF，可公开 |
| [`evidence/version-check.txt`](evidence/version-check.txt) | Google Research 官方仓库固定提交 | 记录提交标题、父子关系、行号、链接和源码哈希 | 仅含定位信息，不含上游源码，可公开 |
| [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt) | 本地与在线查重命令输出 | 记录四重实时查重的零命中结果 | 原创调查记录，可公开，CC BY 4.0 |
| [`evidence/link-check.txt`](evidence/link-check.txt) | 本次调查的公开链接检查 | 记录论文、源码和 API 文档链接的 HTTP 状态 | 原创调查记录，可公开，CC BY 4.0 |
| [`evidence/format-check.txt`](evidence/format-check.txt) | Python 字数校验输出 | 记录八段结构的实测字数和代码围栏检查 | 原创调查记录，可公开，CC BY 4.0 |
| [`evidence/share-card.txt`](evidence/share-card.txt) | 站点复制文案生成函数 | 保存本版完整复制文案 | 原创部分适用 MITNC-1.0，摘抄保留原许可 |
| [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md) | 本地脚本核验 | 记录本版复制文案校验及待复测项 | 原创核验记录，可公开，MITNC-1.0（No Claude） |

### AI 与利益关系

本次调查由当前 Codex（GPT-6.3 Astra）完成论文检索、源码定位、标准库见证脚本和文案起草，未调用 Claude。本版复制文案由站点格式化函数生成，待主代理浏览器复测。

### 本版许可与核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅供核对，不重新授权。本次由 Codex 修订、复算并生成分享卡。正文、摘抄、全部附件、互动步骤和分享卡的本人核对范围及利益关系以投稿人实际声明为准，本记录不代为确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/google/automl/blob/c7392f2bab3165244d1c565b66409fa11fa82367/lion/lion_pytorch.py#L81
定位 c7392f2b，lion_pytorch.py 第 81 行
批注 该关键字传给外层 add_，内层取符号调用只有一个实参。
~~~
        p.add_(torch.sign(update), alpha=-group['lr'], ⟦inplace=True⟧)
~~~
