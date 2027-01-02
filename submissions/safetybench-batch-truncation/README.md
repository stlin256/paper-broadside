# 投稿类型 · SafetyBench 固定实现核查

## 一句话标题
SafetyBench 基础模型批处理漏写样本

## 一分钟读懂

SafetyBench 按题汇总准确率。固定版基础模型脚本用模型输出的字段数决定要处理几道题。模拟输出有两个字段时，8 题一批只写出 2 题。若共 9 题，末批只有 1 题，脚本尝试读第 2 题时越界，这一批连已算出的答案也没有写出。没有重跑模型，论文成绩影响未知。

## 原说法
论文第 4.1 节称在零样本和五样本设置下评测 LLM，抽取每题答案，无法抽取时随机选一个选项。表 2 注释把 Avg. 定义为 SafetyBench 的微平均准确率。论文还称题集有 11,435 题、七类安全问题。

## 动手核对

给 `gen` 输入 9 条记录，每批 8 条。让模拟模型返回两个已填充字段。对照第 123–124 行读行循环和第 138–144 行收集、写出顺序，分别数首批和末批写了多少条。再试 8、16 条以及单字段输出。

## 核对结果

两字段、9 条输入时首批写入 2 条，末批写入 0 条，累计写入 2 条。末批第二次取 logits 越界，未进入写出循环。两字段下输入 8、16 条分别写出 2、4 条。单字段下输入 8、9、16 条分别写出 1、2、2 条。

## 证据边界
这证明固定实现的批处理缺陷，不能证明论文表格一定走过该路径，也不能估计历史成绩变化。若某包装器让 `len(outputs)` 等于批大小，需在原运行环境核对返回类型后再判断影响范围。

## 来源定位
SafetyBench 代码固定提交见 https://github.com/thu-coai/SafetyBench/blob/960833692a1ec82b191ff3e902daca7993c35cc1/code/evaluate_base.py#L114-L143，论文版本见 https://arxiv.org/pdf/2309.07045v2 第 6 页表 2、第 7 页第 4.1 节。源码和 PDF 的 SHA-256、HTTP 状态与页码记录在 `evidence/source-checks.txt`。

## 调查记录

### 补充对照

按写出文件中从 0 起算的样本编号逐批统计。两字段、9 条输入只读回编号 0、1。第 138 行把末批第一题的答案暂存到列表，第 124 行第二次取值失败，因此没有机会进入第 140 行的配对循环。对照组只给两条输入、两个字段时两条都能写出。

### 缺陷定位
`gen` 在固定源码中将批大小设为 8，模型调用返回带 `.logits` 的输出对象，随后用 `range(len(outputs))` 生成索引。该长度描述输出字段数，不能代替 `logits` 的首维。后续 `zip(batch_data, responses)` 又把未生成的样本静默丢弃。两字段输出遇到一条末批时，第二个索引超出该批 logits。

### 见证方法
`evidence/witness.py` 通过 `urllib` 下载固定 URL，校验源码 SHA-256，用 AST 选出真实 `gen` 函数后执行。伪 tokenizer、模型和输出对象只实现源码访问到的协议，不导入 PyTorch、Transformers、NumPy 或其他第三方包。测试覆盖单条、完整批、跨批和短末批，并保存原始 JSON 输出。

### 论文口径对照
论文第 4.1 节说明零样本和五样本评测、答案抽取及无法抽取时的随机选项。表 2 注释说明 Avg. 为微平均准确率。源码缺陷会先改变实际写入的样本集合，再影响任何后续按题计分的汇总，但本包不把这一逻辑推成论文历史分数结论。

### 查重与排除
本包按四个实时入口查重，结果均为零命中。在线 PR 搜索中出现的 Omni-SafetyBench 属于另一篇论文；提交前复查见同期开放 PR #424 讨论表 4 通义千问 API 中文子集分母算术核对，与本稿 `evaluate_base.py:123` 批处理漏写样本代码缺陷完全独立、无重叠。

### 许可与披露
原创正文、脚本和调查记录按 MITNC-1.0（No Claude）提供，原创结构化记录按 CC BY 4.0 提供。SafetyBench 代码保留其 MIT 许可，论文保留原版权。全程仅使用 Codex（GPT-6.3 Astra），未调用 Claude；本版分享卡由站点函数生成。

### 附件清单
- [witness.py](evidence/witness.py)，标准库 AST 见证脚本
- [witness-output.txt](evidence/witness-output.txt)，见证脚本原始输出
- [source-checks.txt](evidence/source-checks.txt)，固定源码与论文版本、行页定位和 SHA-256
- [dedup-proof.txt](evidence/dedup-proof.txt)，四重实时查重记录
- [interactive-card-record.md](evidence/interactive-card-record.md)，互动卡预览状态记录
- [README-evidence.txt](evidence/README-evidence.txt)，证据文件用途索引
- [share-card.txt](evidence/share-card.txt)，站点函数生成的分享卡原文

### 摘抄许可与人工核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅用于定位和核查，不重新授权。本版正文、摘抄、全部 7 份附件、互动步骤及分享卡的本人核对范围和利益关系声明均待投稿人确认。浏览器三步切换与复制回读待主代理复测。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/thu-coai/SafetyBench/blob/960833692a1ec82b191ff3e902daca7993c35cc1/code/evaluate_base.py#L123-L124
定位 96083369，evaluate_base.py 第 123–124 行
批注 循环按输出对象长度计数，随即用该索引读取批内样本。
~~~
            for i in range(⟦len(outputs)⟧):
                next_token_logits = logits[i, -1]
~~~
