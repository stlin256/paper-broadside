# 新主张 · Optimizing Language Models for Inference Time Objectives using Reinforcement Learning（arXiv:2503.19595v2）

## 一句话标题

EasyR1 旧版 Pass@k 把非最佳回报带入优势

## 一分钟读懂

论文只让组内最佳生成有非零优势。EasyR1 旧版把每行 2 个有效位置、掩码全为 1 的 `scores` 直接返回，输入每个有效 token 为 `1.309/0.5/0.25`，所以行和是 `2.6186/1/0.5`；修复版仅最佳行保留 `1.309`，其余行清零。固定提交见证证明路径差异，不等同成绩变化。

## 原说法

论文 §3.1 第 3 页的 Pass@k 段落将优势定义为 `max(r1:k)−max(r−i)`，明确只有最佳生成有非零优势，最佳与次佳相等时不更新。EasyR1 旧函数文档字符串亦写着 “Only the best response per group gets a non-zero advantage”。

## 动手核对

在本目录运行 `python3 evidence/witness.py`。输入三行各 2 个有效位置，`response_mask` 全为 1，逐有效 token 回报为 `1.309/0.5/0.25`。脚本抓取旧、修复提交，校验整文件 SHA-256，用 AST 执行同一函数并比较每行和。

## 核对结果

实测旧提交每行优势和为 `[2.6186078257, 1.0, 0.5]`，对应逐 token 的 `[1.3093039129, 0.5, 0.25]`；修复提交为 `[2.6186078257, 0.0, 0.0]`。旧实现带入非最佳原始回报，PR #586 的零初始化修复消除了该差异。

## 证据边界

这证明固定旧提交与论文公式不一致，也复核了上游已合并修复。它没有重跑语言模型训练，不能单独推断历史成绩下降幅度，也不能证明所有实验都使用该旧提交。若另有未公开的调用方先清零优势，影响需另查。

## 来源定位

论文 https://arxiv.org/pdf/2503.19595v2 第 3 页 §3.1 Pass@k 段；旧码 https://github.com/hiyouga/EasyR1/blob/4d13ebe55ad75230305e58a3e9cf48cd58042258/verl/trainer/core_algos.py ；修复 https://github.com/hiyouga/EasyR1/blob/4c04e9d68a1882fe7ddcd6e853cb414017d9e247/verl/trainer/core_algos.py ；Issue #585 与已合并 PR #586（https://github.com/hiyouga/EasyR1/pull/586）。

## 调查记录

### 核查方法

论文固定为 arXiv:2503.19595v2，PDF SHA-256 为 `735eb7e29c1313af341c4d38292d90b27cfd9788c074b2a6e51f9492c5a88dbf`。`pdftotext -layout` 逐页核对了第 3 页 §3.1 Pass@k 段落（不带编号的 `(r_(k) − r_(k−1)) ∇_θ log π_θ(y_(k)|x)` 推导式及“advantage is non-zero only for the best generation”原文）。旧代码固定在 `4d13ebe55ad75230305e58a3e9cf48cd58042258`，修复提交为 `4c04e9d68a1882fe7ddcd6e853cb414017d9e247`。见证脚本在线校验两个 `core_algos.py` 整文件哈希，并只 AST 提取 `core_algos.py#L220-L266` 的 `compute_grpo_passk_outcome_advantage` 执行，未保存上游源文件。

旧函数把 `scores = token_level_rewards.sum(dim=-1)` 直接作为输出缓冲，只给最佳索引赋 `(r_max-r_second_max)/(std+eps)`。修复函数新增 `advantages = torch.zeros_like(scores)`，只给最佳索引赋值，再用 `advantages` 乘 `response_mask`。Issue #585 的标题、作者关联和关闭状态，以及 PR #586 的标题、OWNER 关联、合并状态，均通过 GitHub API 核实，逐字记录在附件。本次批次修订的 `witness.py`、`witness-output.txt`、`share-card.txt` SHA-256 分别为 `542c9bd194103b5ea4fcca5bf09de6feda7fd96fbae2f055db828cf9a9106ee2`、`235e755b3576d407a2d89bf976b385b3eb358488ae2278bc4e9b1ab80640217a`、`a42149d431ee2cd21bee2f6fd0d81543c18deee4a6cb996fec6c758bbbbacf2b`。变更范围覆盖 README 与现有 10 份附件；本人核对、公开同意与利益关系未代签。

### 四路查重、互动卡预览与未做项

候选选定后立即查了本地 `data/cases`、本地 `submissions`、在线 registry 和全部历史 PR 的 title/body，关键词零命中，记录见 `evidence/dedup-proof.txt`。此前版本此前版本已在 Paper Broadside 构建后的 `/contribute/` 页面完成真实 GenUI 互动卡解析、步骤切换与复制文本校验，结果见 `evidence/share-card.txt` 与 `evidence/interactive-card-record.md`。未重跑 GPU 训练、未测模型成绩变化，也未把 Issue 作者的个人判断当作论文作者背书，结论依赖论文公式、固定源码和已合并代码修复。

### 附件清单

- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt) 四路查重精简记录，CC BY 4.0。
- [`evidence/paper-sha256.txt`](evidence/paper-sha256.txt) 论文 PDF 哈希与临时文件清理说明，CC BY 4.0。
- [`evidence/paper-locations.txt`](evidence/paper-locations.txt) 逐页、章节和公式定位，CC BY 4.0。
- [`evidence/source-sha256.txt`](evidence/source-sha256.txt) 两个固定提交源码哈希，CC BY 4.0。
- [`evidence/easyr1-refs.txt`](evidence/easyr1-refs.txt) 拉取时的分支与 PR 引用，CC BY 4.0。
- [`evidence/issue-pr-record.txt`](evidence/issue-pr-record.txt) Issue/PR 标题、状态和作者关联核验，CC BY 4.0。
- [`evidence/witness.py`](evidence/witness.py) 纯 Python 标准库 AST 见证脚本，MITNC-1.0。
- [`evidence/witness-output.txt`](evidence/witness-output.txt) 本次实跑原始输出，CC BY 4.0。
- [`evidence/share-card.txt`](evidence/share-card.txt) Astro `/contribute/` 互动卡导出的完整分享文本，CC BY 4.0。
- [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md) `/contribute/` 页面三步切换与复制文本实测记录，CC BY 4.0。

### 透明披露

OpenAI Codex（GPT-6.3 Astra）协助完成检索、代码核对、独立复验与互动卡实测，未调用 Claude。本文不代表 EasyR1 作者立场，与论文作者无利益关系。原创代码与文档按 MITNC-1.0（No Claude）提供，原创数据按 CC BY 4.0 提供，EasyR1 源码沿用其原许可；末尾摘抄只保留固定提交的短代码片段，保留其原许可与上下文。本人核对、公开同意与签名未代签，待操作者实际确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/hiyouga/EasyR1/blob/4d13ebe55ad75230305e58a3e9cf48cd58042258/verl/trainer/core_algos.py#L261-L263
定位 4d13ebe5，core_algos.py 第 261–263 行
批注 旧版只改最佳索引，其他行沿用 `scores` 的逐行和；随后把同一行值复制到每个有效位置。
~~~
        scores[i_max] = (r_max - r_second_max) / (torch.std(torch.tensor(id2score[idx])) + eps)

        returns = ⟦scores.unsqueeze(-1)⟧ * response_mask
~~~
