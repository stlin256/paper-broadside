# KTO 两进程各取一条时，两条样本都会配回自身

## 一句话标题

KTO 两进程各取一条时，两条样本都会配回自身

## 一分钟读懂

KTO 用别的输入对应的回答估计训练参考值。两条样本放在同一个进程时，程序会交换回答。把它们分到两个进程，各自只有一条，也能通过总数检查。但两个进程都只在自己的列表里移位，结果各自取回了原回答。

## 原说法

论文 v2 §4.1（PDF 第 6 页 KL Estimate 段）明确用同批中不对应的 yj 估计 KL，要求 i≠j。HALOs 的注释也说要取后继样本，并在第 465 行用 `microbatch_size * num_processes <= 1` 作为批大小检查条件。

## 动手核对

把 (x0,y0) 和 (x1,y1) 分给两个进程，各自在本地从第 0 项开始编号，取下一项，越过末尾就回到第 0 项。再把两条放到同一个进程里重复操作。

## 核对结果

模拟进程 0 和 1 的本地索引都是 [0]，配对分别为 (x0,y0) 和 (x1,y1)。合在一个批次时索引为 [1,0]，配对为 (x0,y1) 和 (x1,y0)。总样本数始终为 2。

## 证据边界

用两次本地迭代模拟两个进程，未启动分布式训练。其他进程的样本没有进入本地列表。若每进程微批始终大于 1，本例不适用。未量化参考值或模型成绩变化。

## 来源定位

论文 [arXiv:2402.01306v2](https://arxiv.org/abs/2402.01306v2) v2，PDF 第 5–6 页 §4.1（式（7）在第 5 页，KL Estimate 段在第 6 页）。代码 [HALOs train/dataloader.py](https://github.com/ContextualAI/HALOs/blob/4831988636b4cbc1c30c0bce78df568cf0f8103b/train/dataloader.py#L465-L555) 固定提交 `4831988636b4cbc1c30c0bce78df568cf0f8103b`，第 465、547–555 行。附件脚本只读 `--upstream` 文件并先验哈希。

## 调查记录

### 复现方法

- 论文与版本：KTO: Model Alignment as Prospect Theoretic Optimization，arXiv v2，访问日期 2026-12-31。PDF 页码由下载文件核对，相关内容位于 PDF 第 5–6 页 §4.1（式（7）在 PDF 第 5 页，KL Estimate 段及 `i≠j` 定义在 PDF 第 6 页）。
- 固定代码：ContextualAI/HALOs 提交 `4831988636b4cbc1c30c0bce78df568cf0f8103b`。`train/dataloader.py` SHA-256 为 `f98dd994ac039e2aea23f4f78f07aed5dfe557aeb3a25b8d92286cffdf04648a`。官方文件许可为 Apache-2.0，本稿未收录完整源文件。
- 动手核对：运行目录为 `submissions/kto-ddp-self-pair`。命令为 `python3 -S evidence/reproduce_kto_pair.py --upstream "$HALOS_ROOT/train/dataloader.py"`，其中 `HALOS_ROOT` 指向固定提交的外部检出目录。脚本仅用 Python 标准库，读取参数文件，校验 SHA-256，通过 AST 提取上游守卫和 `UnpairedPreferenceDataLoader.__iter__` 后原样执行。
- 正常对照：微批 2、进程 1，`indices=[1,0]`，记录 `(x0,y1),(x1,y0)`。
- 最小反例：微批 1、进程 2，守卫值为 2，允许继续；第 529 行取本地数据，第 550 行构造移位索引。用同一对样本分别模拟两个独立迭代器，在第 559 行产出时从生成器读取本地索引。进程 0 为 [0]，调用 (x0,y0)。进程 1 也为 [0]，调用 (x1,y1)。另一条样本只影响全局数量，未参与本地移位。
- 边界与跳过：`num_skip=1` 的分支无 KL 调用且不产出。未把此分支当主缺陷。

### 结论与替代解释

直接观察是合法分布式配置下的自配。推断是 KL 参考点由跨样本估计变成同样本比值，后续梯度与指标影响尚未量化。最强替代解释是部署约束始终禁止每进程微批 1，需用实际启动参数和日志区分。

### 查重与许可

上游短摘抄及分享卡中的对应引文保留原许可与语境，不重新授权。原创部分的许可不涵盖这些引文。本版由 Codex GPT-6.3 Astra 补充对照与摘抄，浏览器复测、本人利益关系和附件许可及脱敏确认均待完成。

四重查重原样命令与输出见 [evidence/dedup-proof.txt](evidence/dedup-proof.txt)，四处均为零命中。原创脚本、Markdown 和证据说明采用 `MITNC-1.0 (No Claude)`。原创 JSON 元数据（如 `evidence/sources.json`）采用 `CC BY 4.0`，依据项目 `DATA-LICENSE.md`。HALOs 代码列出固定链接、哈希与必要短摘抄，不重新授权。Codex GPT-6.3 Astra 完成核查，未使用 Claude。

### 附件清单

以下完整附件清单覆盖 `evidence/` 内全部文件。

- [reproduce_kto_pair.py](evidence/reproduce_kto_pair.py) 标准库 AST 见证脚本，原创，MITNC-1.0。
- [reproduce-output.json](evidence/reproduce-output.json) 正常、反例和跳过分支的实测输出，原创 JSON，CC BY 4.0。
- [dedup-proof.txt](evidence/dedup-proof.txt) 四重查重命令和原样输出，原创文档，MITNC-1.0。
- [pdf-page-check.txt](evidence/pdf-page-check.txt) PDF 版本、页码和链接核对，原创文档，MITNC-1.0。
- [sources.json](evidence/sources.json) 来源、版本、哈希和许可元数据，原创 JSON，CC BY 4.0。
- [word-counts.json](evidence/word-counts.json) 八段字符数和上限核对，原创 JSON，CC BY 4.0。
- [LICENSE.txt](evidence/LICENSE.txt) 本稿许可拆分声明，原创文档，MITNC-1.0。
- [share-card.txt](evidence/share-card.txt) 可独立传播的证据卡文案，原创解说，MITNC-1.0。
- [interactive-card-record.md](evidence/interactive-card-record.md) 复制卡校验及待复测说明。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/ContextualAI/HALOs/blob/4831988636b4cbc1c30c0bce78df568cf0f8103b/train/dataloader.py#L550
定位 4831988，dataloader.py 第 550 行
批注 移位只按当前进程的批长度构造，本地仅一条时索引为 [0]。
~~~
                    indices = ⟦list(range(1, len(batch))) + [0]⟧
~~~
