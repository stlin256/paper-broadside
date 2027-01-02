## 一句话标题

SASRec 评测抽取负样本时，可能再次抽到目标项

## 一分钟读懂

SASRec 测试推荐能否排进前十。程序把真实目标和随机抽取的 100 项一起排序，却只排除训练项和编号 0。假设目标和验证项都没在训练里出现，它们就可能被抽到，抽过的项也能再抽。目标出现两次时，若恰有九项得分更高，两份目标谁排在前面就会影响计分。

## 原说法

论文第 6 页将最后两次操作留给验证和测试，测试输入包含验证项。第 7 页要求将目标与 100 个随机负样本一起排序，计算前十命中率和归一化折损累计增益。

## 动手核对

假设 101 个不同候选中有 10 项分数高于目标，其余更低。把其中一个高分项换成目标的副本。只给原目标计分，分别让原件和副本在同分时排前，原件各排第几？

## 核对结果

原先排第 11。换后两次都只剩 100 个不同候选。原件优先时排第 10，Hit@10 为 1，NDCG@10 约为 0.289065。副本优先时原件排第 11，两项均为 0。测试和验证函数都复现了这种差异。

## 证据边界

重复目标能进入候选，与并列顺序无关。分数变化取决于替掉哪一项及同分顺序。这里用两种指定排序作对照，未复原当时的 NumPy 排序环境，也未重算论文表 III。

## 来源定位

论文 https://arxiv.org/pdf/1808.09781v1 v1 第 6 页 §IV-A 与 Table II、第 7 页 §IV-D。官方仓库 https://github.com/kang205/SASRec/blob/e3738967fddab206d6eeb4fda433e7a7034dd8b1/util.py 第 55–75 行（`evaluate`）与第 101–120 行（`evaluate_valid`），调用入口见同提交 `main.py` 第 71–72 行。版本、行页定位与 SHA-256 见 `evidence/source-metadata.json`。

## 调查记录

### 版本与核对

论文固定为 `arXiv:1808.09781v1`（共 10 页），用 `pdftotext -f P -l P` 逐页核对第 1、6、7 页，记录见 `evidence/pdf-page-check.txt`。代码固定在 `kang205/SASRec` 所测提交 `e3738967fddab206d6eeb4fda433e7a7034dd8b1`，调用链为 `main.py` 第 37 行调用 `data_partition`，第 71–72 行直接调用 `evaluate` 与 `evaluate_valid`。所有 URL、行号和 SHA-256 汇总在 `evidence/source-metadata.json`。

### 见证与实跑

`evidence/witness.py` 仅使用 Python 标准库。它先核验原始 `util.py` 的 SHA-256（`60d6ad4e4e15986539895b2c9f97b83d0e88afdfdcb20e2bf08302bf13c8be51`），再仅将第 82 与 127 行的 Python 2 进度点语句 `print '.',` 规范化为 `pass`（脚本断言仅此两行变化、保留采样和排序调用，随机数、模型和排序实现由替身提供），随后用 `ast.parse` 提取并执行真实 `evaluate` 与 `evaluate_valid`。实跑 10 组对照与反例均已落盘在 `evidence/results.json`，参考表 II 的 MovieLens-1M 数据，假设可抽取 3,250 项、目标与验证项互异且都能抽到，则单用户 100 次放回抽样命中目标或验证项的概率约 5.97%，出现重复负样本的概率约 78.54%。

### 查重与附件

原稿四重查重记录在 `evidence/dedup-proof.txt`，本地 `data/cases`、`submissions`、线上 `registry.json` 与全部 389 条历史 PR 均为零命中。附件清单如下：

- `evidence/witness.py`：原创标准库 AST 见证脚本，MITNC-1.0 (No Claude)。
- `evidence/results.json`：原创实跑结果与解析碰撞率元数据，CC BY 4.0。
- `evidence/source-metadata.json`：原创论文与代码定位及 SHA-256 元数据，CC BY 4.0。
- `evidence/pdf-page-check.txt`：原创逐页核对记录，MITNC-1.0 (No Claude)。
- `evidence/dedup-proof.txt`：原创四重查重记录，MITNC-1.0 (No Claude)。
- `evidence/word-counts.json`：原创前七段字数核验元数据，CC BY 4.0。
- `evidence/LICENSE.txt`：分层许可声明，MITNC-1.0 (No Claude)。
- `evidence/share-card.txt`、`evidence/interactive-card-record.md`：本版复制卡及生成记录，MITNC-1.0 (No Claude)。

本调查使用 Codex（GPT-6.3 Astra）辅助完成，未使用 Claude。

### 对照与复跑

测试时训练项为 1、2，验证项为 3，目标为 4。把高分项 5 换为 4，保持分数表不变。脚本替代 NumPy 的排序，分别让同分项按候选下标升序和降序排列，第二次排序只对互异下标求逆。验证函数也测试同一边界。另在九项高于目标时用高分验证项换掉低分项，命中由 1 变 0。若目标本就出现在训练历史中，它仍会被排除。

在投稿目录运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py`。默认联网读取固定源码，校验 SHA-256 后在内存中执行选定部分。标准输出与所附见证结果逐字节比对。

### 摘抄许可与核对范围

上游短摘抄及复制卡中的同一引文保留原许可与语境，不重新授权。未附完整源码或论文。原稿查重记录只对应当时的检索范围。本轮由 Codex（GPT-6.3 Astra）辅助核对、修订和复跑，复制卡由站点函数生成，待主代理浏览器复测。正文、摘抄、全部附件、互动、分享卡和利益关系须由投稿人本人确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/kang205/SASRec/blob/e3738967fddab206d6eeb4fda433e7a7034dd8b1/util.py#L63-L65
定位 e3738967，util.py 第 63–65 行
批注 排除集合从训练记录构造，另加编号 0。测试目标单独放在候选首位。
~~~
        rated = ⟦set(train[u])⟧
        rated.add(0)
        item_idx = [test[u][0]]
~~~
