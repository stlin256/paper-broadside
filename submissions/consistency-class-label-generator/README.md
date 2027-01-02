# 新主张 · Consistency Models（arXiv:2303.01469v1）· Diffusers 类标签采样

## 一句话标题

类标签采样忽略 generator，重复生成不稳定

## 一分钟读懂

Diffusers 的类条件管线省略 `class_labels` 时会随机采样标签。旧版 `__call__` 虽接受 `generator`，实际调用 `prepare_class_labels` 时没传它；修复版透传。见证从两版源码提取并执行这条真实调用表达式，给两次调用各传新建的同种子 generator，旧版标签不同，修复版均为 `[0,4,1,6]`。显式 `[3]` 两版不变，未重跑完整 UNet。

## 原说法

论文 v1 第 4 页 Algorithm 1 规定采样随机噪声。Diffusers 管线的 `generator` 应控制随机性，因此省略 `class_labels` 时的随机类标签也应使用它。

## 动手核对

运行 `evidence/witness.py`。脚本校验两版完整 SHA-256，AST 提取 `prepare_class_labels` 和 `__call__` 中真实调用表达式。对两版各传两个独立新建、同种子 `Generator(123)`，再传显式 `[3]`。

## 核对结果

旧版两次为 `[0,1,1,6]`、`[6,7,7,4]`；修复版两次均为 `[0,4,1,6]`。AST 还显示旧调用在 L245 未传 `generator`，修复调用在 L275 透传。两版显式 `[3]` 均为 `[3]`。

## 证据边界

结论只覆盖固定提交的类标签采样路径。见证执行真实 `prepare_class_labels` 与 `__call__` 调用表达式，但用标准库假 torch 代替框架边界，没有完整 UNet、图像或论文分数重跑，不能外推整条管线。

## 来源定位

论文 https://arxiv.org/pdf/2303.01469v1 第 4 页 Algorithm 1。旧代码 https://github.com/huggingface/diffusers/blob/a3159a1/src/diffusers/pipelines/consistency_models/pipeline_consistency_models.py#L132-L146（`__call__` L245）。修复代码 https://github.com/huggingface/diffusers/blob/40ce4fd2/src/diffusers/pipelines/consistency_models/pipeline_consistency_models.py#L123-L162（`__call__` L275）。SHA、Issue/PR 状态见附件。

## 调查记录

### 固定版本与论文核对

论文固定为 [arXiv:2303.01469v1](https://arxiv.org/abs/2303.01469v1)，PDF SHA-256、页码和 `pdftotext` 记录见 [`evidence/pdf-page-check.txt`](evidence/pdf-page-check.txt)。第 4 页 Algorithm 1 先用初始噪声调用一致性模型，再在每轮抽取高斯噪声、注入噪声并再次调用模型。该背景支持随机状态应可控，但本稿只验证类标签这一局部路径。

### 代码差异与真实调用路径

旧提交 `a3159a156ea2e7de15ec981de18517ead8ba8a36` 的 `prepare_class_labels` L132–146 没有 `generator` 参数，`class_labels=None` 时直接执行全局 `torch.randint`。旧 `__call__` L245 的真实调用表达式是 `self.prepare_class_labels(batch_size, device, class_labels=class_labels)`，因此接受到的 `generator` 没有进入标签函数。

修复提交 `40ce4fd2e77af6d2d1a41f30453824202d5469cb` 的 `prepare_class_labels` L123–162 接收 `generator`，修复 `__call__` L275 的真实表达式是 `self.prepare_class_labels(batch_size, device, generator=generator, class_labels=class_labels)`。两份源码均通过完整 SHA-256 校验，记录在 [`evidence/sources.json`](evidence/sources.json)。

### AST witness 与边界替身

[`evidence/witness.py`](evidence/witness.py) 只导入 Python 标准库。它从已校验的两版源码 AST 提取 `prepare_class_labels`，再从各自 `__call__` AST 提取上述真实调用表达式，编译为只保留该调用的边界函数。边界对象只提供上游调用实际访问的 `unet.config.num_class_embeds`、`prepare_class_labels` 和标准库假 torch 随机源，未伪造未执行的 scheduler、latent 或 UNet 代码。

脚本为旧版和修复版各创建两个独立的 `Generator(123)` 对象并真正传入边界 `__call__`。旧版调用表达式不带 `generator`，两次消耗全局 RNG，得到 `[0,1,1,6]` 与 `[6,7,7,4]`。修复表达式透传对象，两次均得到 `[0,4,1,6]`。显式 `class_labels=[3]` 的两版均保持 `[3]`。最新 stdout 已写入 [`evidence/witness-output.txt`](evidence/witness-output.txt)。

### 上游更正、查重与互动卡

`evidence/upstream-meta.json` 记录 Issue #13643 和 PR #13679 仍为 open、`merged=false`、作者身份为 `CONTRIBUTOR`，不能写成维护者确认或已合并修复。四路查重记录在 [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)，链接状态在 [`evidence/link-status.txt`](evidence/link-status.txt)。互动卡已同步真实调用路径、两次同种子传入和显式标签对照，Astro 页面实测已在正式入口完成。

### 附件清单

- [`evidence/witness.py`](evidence/witness.py)　源码哈希、AST 提取、真实调用表达式和边界实跑。
- [`evidence/witness-output.txt`](evidence/witness-output.txt)　最新 stdout。
- [`evidence/pdf-page-check.txt`](evidence/pdf-page-check.txt)　固定论文版本与页码核对。
- [`evidence/sources.json`](evidence/sources.json)　论文、两版源码、行号与哈希。
- [`evidence/upstream-meta.json`](evidence/upstream-meta.json)　Issue/PR 状态与作者归属。
- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)　四路查重记录。
- [`evidence/link-status.txt`](evidence/link-status.txt)　README 外链状态。
- [`evidence/check_word_counts.py`](evidence/check_word_counts.py)　七个必填区块字符数校验脚本。
- [`evidence/word-counts.json`](evidence/word-counts.json)　字符数校验结果。
- [`evidence/LICENSE.txt`](evidence/LICENSE.txt)　许可与 AI 参与披露。
- [`evidence/share-card.txt`](evidence/share-card.txt)　同步后的复制证据卡。
- [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md)　互动卡同步记录。

### AI 参与与声明边界

本稿由 OpenAI Codex（GPT-6.3 Astra）参与检索、PDF 核对、固定提交校验、标准库 AST witness 编写和文字整理，未调用 Claude。原创 Markdown、脚本与结构化记录按 MITNC-1.0（No Claude）提供，原创结构化数据按 CC BY 4.0 提供；Diffusers 代码仍按 Apache-2.0 处理，论文仅引用公开链接。操作者确认声明发布在对应 PR 讨论中。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/huggingface/diffusers/blob/a3159a156ea2e7de15ec981de18517ead8ba8a36/src/diffusers/pipelines/consistency_models/pipeline_consistency_models.py#L141-L142
定位 a3159a15，pipeline_consistency_models.py 第 141–142 行
批注 旧版 prepare_class_labels 未接收 generator，调用 torch.randint 时直接使用全局 RNG，忽略外部传入的随机种子。
~~~
# TODO: should use generator here? int analogue of randn_tensor is not exposed in ...utils
class_labels = ⟦torch.randint(0, self.unet.config.num_class_embeds, size=(batch_size,))⟧
~~~
