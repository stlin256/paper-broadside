# AdaLoRA 阈值处并列，预算为 2 时掩码只保留 1 项

## 一句话标题

AdaLoRA 阈值处并列，预算为 2 时掩码只保留 1 项

## 一分钟读懂

AdaLoRA 按分数决定保留哪些参数。假设四项分数为 [1,2,2,3]，计划保留两项。程序取第 2 小的分数 2 作阈值，连等于阈值的两项也一起清零，只有分数 3 对应的那一项留下。这里数的是掩码保留项，矩阵的数值秩还取决于参数本身。

## 原说法

AdaLoRA 论文 arXiv:2303.10512v1 第 5 页式(6)把 `b(t)` 定义为保留奇异值的预算，并写明只保留分数集合中的 top-`b(t)`。第 6 页 §3.3 又把它称为所有增量矩阵的总秩。

## 动手核对

预算固定为 2。分别对 [1,2,3,4]、[1,2,2,3] 和 [0,0,0,0] 找到第 2 小的分数，划掉所有小于或等于它的项。每组还剩几项？

## 核对结果

掩码分别保留 2、1、0 项。若要恰好保留两项，第二组需从两个同分项中再选一项，第三组需在四个同分项中选两项。

## 证据边界

论文没有指定同分时如何取舍。若预算只是上限，少留也可符合约定。这里比较恰好保留两项的口径，未测矩阵数值秩，也未统计真实训练中的并列频率。

## 来源定位

https://arxiv.org/pdf/2303.10512v1 第 1 页版本标记、第 5 页式(6)、第 6 页 Algorithm 1 与 §3.3。 https://github.com/QingruZhang/AdaLoRA/blob/d10f5ebee16c478fa2f41a44a237b38e8c9b0338/loralib/loralib/adalora.py#L284-L293 固定提交中的阈值、清零和计数；文件与 PDF 哈希见 `evidence/source-lock.txt`。

## 调查记录

### 固定材料与核对路径

论文固定为 arXiv:2303.10512v1，实际下载后用 `pdftotext -f P -l P` 逐页核对版本标记、式(6)、Algorithm 1 和 §3.3。代码固定为 `QingruZhang/AdaLoRA` 的提交 `d10f5ebee16c478fa2f41a44a237b38e8c9b0338`。`RankAllocator.mask_to_target_rank` 第 284 行用 `torch.kthvalue` 取阈值，第 292 行用 `<=` 清零，第 293 行只统计严格大于阈值的项。论文的 top-`b` 规则与这组三行在并列时不等价。

### 见证与反例

`evidence/witness.py` 只导入 Python 标准库。它通过 `--upstream` 读取外部源码，先校验固定文件 SHA-256，再由 `ast` 提取并执行上游第 284、292、293 行表达式，并提取调度函数。见证用彼此独立的分数向量和全 1 参数向量，逐项对照清零结果与保留计数。预算为 2 时，分数互异、阈值并列、全部并列依次留下 2、1、0 项。另测预算为 1 和 0 的互异分数。这里没有构造或分解更新矩阵。

### 调度与表达式边界

单独向第 284 行传入总数和预算均为 4，得到 k=0，标准库替身拒绝该参数并抛出 ValueError。这只检验表达式，未调用 PyTorch。第 316–319 行要求调度器同时给出启用掩码的标记才会调用。取总数 4、目标 2、总步数 10、首尾预热各 2 步、间隔 2，逐步执行第 0 至 10 步。预算为 4 时标记关闭，实际启用的各步 k 均大于 0。不能由直接调用的异常推出该训练配置会报错。运行命令见 [固定来源](evidence/source-lock.txt)。

### 查重与未做项

动手写稿前完成四重查重。`evidence/dedup-proof.txt` 原样记录了本地 `data/cases` 与 `submissions` 搜索、线上 registry 搜索，以及 `gh api --paginate` 取得的全部上游 PR 标题和零命中过滤。没有发现 AdaLoRA 或 adaptive budget allocation 的既有案件。没有运行论文训练、没有声称主表必然改变，也没有向外部仓库提交或发送材料。

### 附件与许可

上游短摘抄及分享卡中的对应引文保留原许可与语境，不重新授权。原创部分的许可不涵盖这些引文。本版由 Codex GPT-6.3 Astra 补充对照与摘抄，浏览器复测、本人利益关系和附件许可及脱敏确认均待完成。

- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt) 四重查重原始记录，原创整理文档。
- [`evidence/source-lock.txt`](evidence/source-lock.txt) 固定版本、页码、行号、URL 与 SHA-256。
- [`evidence/paper-page-check.txt`](evidence/paper-page-check.txt) 逐页文本核对记录。
- [`evidence/witness.py`](evidence/witness.py) 纯标准库 AST 见证脚本。
- [`evidence/witness-output.json`](evidence/witness-output.json) 见证实跑结果，CC BY 4.0。
- [`evidence/word-counts.json`](evidence/word-counts.json) 八段字数校验，CC BY 4.0。
- [`evidence/metadata.json`](evidence/metadata.json) 结构化元数据，CC BY 4.0。
- [`evidence/reader-card.md`](evidence/reader-card.md) 三步互动证据卡草稿。
- [`evidence/share-card.txt`](evidence/share-card.txt) 本版复制卡由仓库函数生成，浏览器复测待完成。
- [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md) 复制卡校验及待复测说明。
- [`LICENSE-MITNC-1.0.txt`](LICENSE-MITNC-1.0.txt) 本投稿原创代码与文档采用 MITNC-1.0 (No Claude)。

论文与第三方代码列出固定链接、哈希与必要短摘抄，不在包内重新授权。AI 参与检索、版本定位、AST 见证脚本和初稿整理，使用 Codex GPT-6.3 Astra，未使用 Claude。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/QingruZhang/AdaLoRA/blob/d10f5ebee16c478fa2f41a44a237b38e8c9b0338/loralib/loralib/adalora.py#L292
定位 d10f5eb，adalora.py 第 292 行
批注 分数等于阈值的项也被清零。第 293 行只统计分数严格高于阈值的项。
~~~
                    p.data.masked_fill_(⟦is_dict[n]<=mask_threshold⟧, 0.0)
~~~
