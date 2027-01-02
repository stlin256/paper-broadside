# 新主张 · RAGAS: Automated Evaluation of Retrieval Augmented Generation（arXiv:2309.15217v2）

## 一句话标题

RAGAS 旧版把一次含糊回答误判成整题零分

## 一分钟读懂

这篇论文用生成问题与原问题的余弦相似度均值衡量回答是否切题。模型每次根据同一条回答反推一个问题，同时判断这条回答有没有明确作答。三次里只有一次判为含糊时，旧版 `any` 把整题清零，修复版 `all` 保留约 0.8。纯标准库 witness 覆盖全部 8 种组合。

## 原说法

论文第 3 页公式 (1) 定义相似度均值。旧版提示词与示例（固定提交 `8b943a77` 的 L26–60）要求判断给定回答是否含糊或回避问题，不是判断生成问题本身。

## 动手核对

固定同一条 `row["response"]`，构造三个相似度均为 0.8 的生成问题和三次二元标记。运行 `evidence/witness.py`，逐一核对 `000` 到 `111` 的 8 种组合，并对照旧版 `any` 与修复版 `all`。

## 核对结果

8 种组合实测全过：`000` 两版约 0.8，`111` 两版为 0；其余 6 种混合组合旧版均为 0，修复版均约 0.8。这里的 6/8 只是构造组合计数，不能估计真实评测出现率。

## 证据边界

这是固定评分函数和三次采样标记的确定性反例，未重跑论文 WikiEval，也没有历史日志来估计含糊回答的实际比例。结论只覆盖同一回答的多次采样评分路径，不外推模型质量或整篇论文结果。

## 来源定位

论文 v2 https://arxiv.org/abs/2309.15217v2 p.3 §3 公式(1)。旧版提示词 https://github.com/vibrantlabsai/ragas/blob/8b943a7/src/ragas/metrics/_answer_relevance.py#L26-L60，调用同一 `response` https://github.com/vibrantlabsai/ragas/blob/8b943a7/src/ragas/metrics/_answer_relevance.py#L137-L146，评分函数 L114–129。修复版 https://github.com/vibrantlabsai/ragas/blob/4026f4f/src/ragas/metrics/_answer_relevance.py#L114-L129。

## 调查记录

### 判断对象与固定来源

维护者指出，原稿把判断对象误写成“每个生成问题是否非承诺”。固定旧提交 `8b943a77` 的提示词和示例（L26–60）实际要求模型判断给定的回答是否含糊或回避问题。调用处（L137–146）把同一条 `row["response"]` 传给多次采样。准确表述是：模型每次根据同一条回答反推一个问题，同时判断这条回答有没有明确作答。假设三次里只有一次判为含糊，旧版 `np.any` 会把整题乘成 0，修复版 `np.all` 只在三次都含糊时清零。

论文公式 (1) 给出 n 个相似度的算术平均。仓库旧版第 119 行用 `np.any([answer.noncommittal ...])`，第 127 行按 `not committal` 乘均值；修复提交只把 `np.any` 改为 `np.all`，保留全含糊时归零的行为。

### 实测见证

`evidence/witness.py` 只导入 Python 标准库，在线拉取固定旧、修复提交，核对源码 SHA-256，以 AST 提取真实 `ResponseRelevancy._calculate_score` 并执行。三个非空生成问题的相似度固定为 `[0.8,0.8,0.8]`，脚本遍历 `000`、`001`、`010`、`011`、`100`、`101`、`110`、`111` 八种标记组合，逐项断言旧版与修复版结果，并覆盖写入 `evidence/witness-output.txt`。六种混合组合的旧版均为 `0.0`、修复版均约 `0.8`；全 0 两版约 `0.8`，全 1 两版为 `0.0`。`6/8` 只描述构造组合，不能估计真实评测中的出现率。

### 上游回应、查重与交接

Issue #2326 与 PR #2327 的状态、标题和作者归属见 `evidence/upstream-check.txt`。论文、仓库和本地候选的四路查重见 `evidence/duplicate-check.txt`，链接状态见 `evidence/link-check.txt`。正文与 witness 由 OpenAI Codex（GPT-6.3 Astra）参与整理，未调用 Claude；原创材料按 MITNC-1.0（No Claude）与 CC BY 4.0 提供，第三方论文与源码仅作链接引用。互动卡文本已同步判断对象和 8 种组合，Astro 实测已在正式入口完成。

### 附件清单

- [witness.py](evidence/witness.py)　标准库 AST 见证脚本与 8 种组合断言。
- [witness-output.txt](evidence/witness-output.txt)　最新 stdout，含全量真值表。
- [paper-check.txt](evidence/paper-check.txt)　论文版本、哈希和公式定位。
- [source-metadata.txt](evidence/source-metadata.txt)　提示词、调用处、评分函数行号和固定链接。
- [upstream-check.txt](evidence/upstream-check.txt)　Issue/PR 状态与作者归属。
- [duplicate-check.txt](evidence/duplicate-check.txt)　四路查重记录。
- [link-check.txt](evidence/link-check.txt)　README 外链状态记录。
- [share-card.txt](evidence/share-card.txt)　同步后的复制证据卡。
- [interactive-card-record.md](evidence/interactive-card-record.md)　互动卡同步记录。

操作者确认声明发布在对应 PR 讨论中。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/vibrantlabsai/ragas/blob/8b943a778cea56fdd1df7d3e44dff207a21e68bf/src/ragas/metrics/_answer_relevance.py#L119
定位 8b943a77，_answer_relevance.py 第 119 行
批注 多次反推问题对同一条回答打 noncommittal 标记时，旧版用 np.any 汇总，只要有一次判为含糊就会在第 127 行整题清零。
~~~
committal = ⟦np.any([answer.noncommittal for answer in answers])⟧
~~~
