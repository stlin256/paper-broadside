## 一句话标题

MDM 旧版评估把只有一个词的动作描述记成了 22 个位置

## 一分钟读懂

MDM 要判断生成动作是否符合文字描述。假设描述只有一个词，连同开头和结尾标记共占 3 个位置，随后补到 22。旧版把填充也算进送给文本编码器的长度。修复后，普通生成记录按截至并包含结束标记 EOS 的长度计数，另存的多次生成记录仍写 22。

## 原说法

论文第 5、7 页介绍 HumanML3D 的文本与动作匹配指标。数据加载器给短句加上起止标记，记录有效长度，再填充到固定长度。普通生成记录应传递同样的有效长度。

## 动手核对

依次放入起始标记、一个词、结束标记 EOS，再补 19 个填充符。分别数完整数组和截至并包含 EOS 的长度。把词数改成 20，不再填充，再算一次。

## 核对结果

一个词时，旧版普通记录写 22，修复版写 3，修复版多次生成记录仍写 22。20 个词时三者都写 22。零词时分别为 22、2、22。缺少 EOS 时修复版普通记录抛出 ValueError。

## 证据边界

核实了句长表达式和普通记录的传递路径，未重跑模型或表 1。多次生成记录另存重复动作，仅凭该字段还写 22，不能断言它也进入同一文本编码路径或改变多样性指标。

## 来源定位

论文 https://arxiv.org/pdf/2209.14916v2 第 5、7 页。旧实现 https://github.com/GuyTevet/motion-diffusion-model/blob/af061ca7c7077fb144c0094a5a72932b967647b6/data_loaders/humanml/motion_loaders/comp_v6_model_dataset.py#L209-L215。修复提交 https://github.com/GuyTevet/motion-diffusion-model/commit/63edacf84e0fe2961ce8def9019d870f558a4df3。问题记录 https://github.com/GuyTevet/motion-diffusion-model/issues/182。

## 调查记录

### 判断与复核

- 方向为扩散模型评估，选定一条可证伪主张，即生成动作数据集的 `cap_len` 是否等于有效 caption 长度。
- 论文固定为 arXiv `2209.14916v2`。实际下载 PDF 后用 `pdftotext -f P -l P -layout` 逐页核对，第 5 页 Section 4.1、第 6 页 Quantitative evaluation、第 7 页 Table 1 均已记录在 [evidence/paper-page-check.txt](evidence/paper-page-check.txt)。PDF SHA-256、版本与页码核对见 [evidence/source-lock.json](evidence/source-lock.json)。
- 旧代码固定在 commit `af061ca7c7077fb144c0094a5a72932b967647b6`。`data_loaders/humanml/data/dataset.py` 的短 caption 分支先记录 EOS-inclusive `sent_len`，再补到 `max_text_len + 2`。`data_loaders/humanml/motion_loaders/comp_v6_model_dataset.py` 却在第 214 行写入 `len(tokens[bs_i])`。`eval/eval_humanml.py` 随后把该字段作为 `sent_lens` 传给文本编码器，并汇总 Matching Score 与 R-precision。
- 修复固定在 commit `63edacf84e0fe2961ce8def9019d870f558a4df3`。第 218 行改为查找 `eos/OTHER` 的位置加一。GitHub issue 182 已关闭，修复提交在第 215–218 行注释中明确引用该 issue。
- [evidence/witness.py](evidence/witness.py) 只用 Python 标准库。它校验旧文件 SHA-256，用 AST 提取并执行真实旧表达式，并校验修复版、执行两处表达式。运行结果覆盖短句、零词短句、批次首尾、等长对照、缺少 EOS 和越界索引，见 [evidence/witness-results.json](evidence/witness-results.json)。这是实测的局部见证，不是完整模型复现。
- 四重查重原样记录在 [evidence/dedup-proof.txt](evidence/dedup-proof.txt)。本地 `paper-broadside/data/cases` 与 `paper-broadside/submissions`、线上 registry 根路径、上游全部 PR 标题均零命中。

### 证据清单与许可

- [evidence/witness.py](evidence/witness.py) 是原创标准库见证脚本，MITNC-1.0 (No Claude)。
- [evidence/witness-results.json](evidence/witness-results.json) 与 [evidence/word-counts.json](evidence/word-counts.json) 是原创结构化元数据，CC BY 4.0。
- [evidence/source-lock.json](evidence/source-lock.json)、[evidence/paper-page-check.txt](evidence/paper-page-check.txt) 和 [evidence/dedup-proof.txt](evidence/dedup-proof.txt) 是原创核查记录，MITNC-1.0 (No Claude)。
- [evidence/share-card.txt](evidence/share-card.txt) 与 [evidence/interactive-card-record.md](evidence/interactive-card-record.md) 是本版复制卡及生成记录，MITNC-1.0 (No Claude)。
- AI 参与披露。使用 Codex GPT-6.3 Astra 完成检索、AST 见证脚本和文字整理，未使用 Claude。

### 对照与复跑

修复版第 218、220 行将截至并包含 EOS 的长度存入普通 `generated_motion`，第 246–248、266 行从这一路取出并返回句长。第 227–233 行只在 `is_mm` 时另存多次生成结果，`mm_generated_motions` 第 231 行仍取整个数组长度。见证单独提取第 231 行作为第三组对照，不把这一字段等同于普通记录的编码器输入。

在投稿目录运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py`。默认联网读取固定源码，校验 SHA-256 后在内存中执行选定部分。标准输出与所附见证结果逐字节比对。

### 摘抄许可与核对范围

上游短摘抄及复制卡中的同一引文保留原许可与语境，不重新授权。未附完整源码或论文。原稿查重记录只对应当时的检索范围。本轮由 Codex（GPT-6.3 Astra）辅助核对、修订和复跑，复制卡由站点函数生成，待主代理浏览器复测。正文、摘抄、全部附件、互动、分享卡和利益关系须由投稿人本人确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/GuyTevet/motion-diffusion-model/blob/af061ca7c7077fb144c0094a5a72932b967647b6/data_loaders/humanml/motion_loaders/comp_v6_model_dataset.py#L214
定位 af061ca7，comp_v6_model_dataset.py 第 214 行
批注 旧版普通生成记录取整个数组的长度，包含结束标记之后的填充。
~~~
                                    'cap_len': ⟦len(tokens[bs_i])⟧,
~~~
