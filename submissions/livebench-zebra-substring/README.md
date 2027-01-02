## 一句话标题

LiveBench Zebra 把 10 算作 1，还会给全对奖励

## 一分钟读懂

LiveBench 的 Zebra 题会逐项给分，全部正确还有额外奖励。假设两项答案是 alpha 和 1，模型答 alpha 和 10。因为 10 里有 1，评分器把第二项也算对，连全对奖励一起给了。只按完整答案比较时，这一题只能得四分之一。

## 原说法

论文摘要称 LiveBench 按客观 ground truth 自动评分。Zebra Puzzles 要求返回单个词，题目由唯一解生成。按这个口径，数值答案应按完整词项匹配。

## 动手核对

合成两项真值 alpha、1，提交 alpha、10。分数等于答对比例的一半，全对再加 0.5。分别按完整相等和允许包含真值两种规则算分。再把 10 换成 20，看看还有没有差别。

## 核对结果

严格比较答对 1/2，得 0.25。上游子串比较答对 2/2，基础分 0.5 加全对奖励 0.5，得 1。把 10 改成 20 后，两种规则都得 0.25。

## 证据边界

允许包含可能是为了兼容带说明的答案，但该分支没检查数字边界。双项和四项都用合成答案，仅对照匹配方式，未用真实模型日志重算排行榜。

## 来源定位

论文 https://arxiv.org/pdf/2406.19314v2，v2，摘要第 1 页、Zebra Puzzles 第 4 页、生成说明第 27 页。代码 https://raw.githubusercontent.com/livebench/LiveBench/1d1006a0d10ece52c2e706f8a208a659b5bbb96f/livebench/process_results/reasoning/zebra_puzzle/utils.py，commit 1d1006a0d10ece52c2e706f8a208a659b5bbb96f，函数第 103–122 行。公开题包仅提供结构参照。

## 调查记录

固定材料为 LiveBench arXiv:2406.19314v2 和 GitHub tag v1-final 指向的 commit 1d1006a0d10ece52c2e706f8a208a659b5bbb96f。论文第 1 页强调客观 ground-truth 评分，第 4 页给出单词格式，第 27 页说明生成器保证唯一解。代码第 103–116 行逐项计数，第 115 行把 `gt_word in llm_word` 与完整相等并列，第 122 行整题计分。见证脚本仅用 Python 标准库下载固定文件，校验 SHA-256 后用 AST 提取并运行真实函数。正常全对输入返回 1.0；首项从 1 改成 10、其余保持正确时仍返回 1.0；单项从 2 改成 20 时仍返回 1.0。最强替代解释是作者有意容忍带说明词的答案，但当前实现没有词边界、数字边界或单位规则，因而无法把这种解释扩展到 10 与 1 的前缀关系。调查使用当前 Codex（GPT-6.3 Astra）完成，未调用 Claude。原创代码与文档按 MITNC-1.0 提供，原创数据按 CC BY 4.0 提供。

### 附件清单

- [witness.py](evidence/witness.py)　标准库 AST 见证脚本，固定源码下载与五组合成测试及严格匹配对照。
- [witness-output.json](evidence/witness-output.json)　见证脚本原始 JSON 输出。
- [dataset-check.txt](evidence/dataset-check.txt)　公开题包版本、哈希与实际四项题结构摘要，不含题目全文。
- [dedup-proof.txt](evidence/dedup-proof.txt)　本地案例、在线登记库、GitHub 全量 PR 标题正文四重查重结果。
- [source-integrity.txt](evidence/source-integrity.txt)　固定 commit、源码链接、行号与 SHA-256。
- [pdf-integrity.txt](evidence/pdf-integrity.txt)　arXiv v2 PDF 链接、页码定位与 SHA-256。
- [url-status.txt](evidence/url-status.txt)　公开来源链接 HTTP 状态检查。
- [share-card.txt](evidence/share-card.txt)　本版复制证据卡原文。
- [interactive-card-record.md](evidence/interactive-card-record.md)　本版复制卡生成记录。

### 对照与复跑

双项对照只在内存中去掉第 115 行的子串条件，保留原解析、归一化和第 122 行的汇总式。匹配比例占一半，全对另得一半。四项例中三项全等、另一项真值 1 答 10，严格得分为 0.375，上游为 1。单项真值 2 答 20 时分别为 0 和 1。公开题包记录只用来说明四项和数字答案的结构，五组测试均为合成输入。

在投稿目录运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py`。默认联网读取固定源码，校验 SHA-256 后在内存中执行选定部分。标准输出与所附见证结果逐字节比对。

### 摘抄许可与核对范围

上游短摘抄及复制卡中的同一引文保留原许可与语境，不重新授权。未附完整源码或论文。原稿查重记录只对应当时的检索范围。本轮由 Codex（GPT-6.3 Astra）辅助核对、修订和复跑，复制卡由站点函数生成，待主代理浏览器复测。正文、摘抄、全部附件、互动、分享卡和利益关系须由投稿人本人确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/livebench/LiveBench/blob/1d1006a0d10ece52c2e706f8a208a659b5bbb96f/livebench/process_results/reasoning/zebra_puzzle/utils.py#L115-L116
定位 1d1006a0，utils.py 第 115–116 行
批注 只要预测项包含真值，该项就会被计入正确数，第 122 行还会据此判断是否全对。
~~~
        if i < len(solution_text) and (gt_word == llm_word or ⟦gt_word in llm_word⟧):
            num_correct += 1
~~~
