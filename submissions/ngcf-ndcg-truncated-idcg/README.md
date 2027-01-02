# 新主张 · https://arxiv.org/abs/1905.08108v2

## 一句话标题

NGCF 的 nDCG 理想分母随 top-100 截断而变

## 一分钟读懂

固定代码先截断 top-Kmax，再用截断列表算“理想”分母。4 候选示例设 `Kmax=K=2`、两正例分列第 1、3 位，上游 nDCG@2 为 1.0，标准复算为 0.6131；同一排名仅把 `Ks=[2]` 改为 `[2,4]`，上游 nDCG@2 即变为 0.6131。默认 `Ks=[20,40,60,80,100]`、`test_flag=part` 走 `ranklist_by_heapq`，两分支均截到 100。不据此改写论文表 2。

## 原说法

arXiv v2 第 6 页 §4.2.1 的脚注 3 说，先前 NGCF nDCG 实现与标准定义略有不同，作者已重写指标并重跑所有方法。第 1 页脚注又说 v2 更新并修正了 nDCG 实验结果。论文默认 K=20，并对测试用户取平均。

## 动手核对

取 4 个候选、两正例排第 1、3 位（正、负、正、负）：先设 `Ks=[2]`（`Kmax=K=2`）算截断列表 `[1,0]` 的 nDCG@2，再只改 `Ks=[2,4]` 重算并与标准值 0.6131 对照；另用 101 候选默认配置对照正例排第 1、100 位与第 1、101 位。

## 核对结果

4 候选反例中，`Ks=[2]` 上游 nDCG@2 为 1.0，改 `Ks=[2,4]` 降为 0.6131471928（与标准复算一致），正常对照均为 1.0。101 候选默认配置下，正例排第 1、100 位时两分支 nDCG@20 均为 0.6131471928，移到第 1、101 位均升至 1.0，全候选标准值仍为 0.6131471928。

## 证据边界

这只证明固定代码路径与论文 v2 的修订口径不一致，未重跑三套数据或重算 Table 2。作者也可能用未公开的修订脚本生成表格，仓库只是未同步。要判断榜单或结论影响，还需取得作者实际评测脚本和逐用户预测。

## 来源定位

论文 https://arxiv.org/pdf/1905.08108v2 的 p.1 脚注、p.6 §4.2.1/脚注 3、p.7 Table 2。固定提交 `parser.py` 第 57–64 行，`batch_test.py` 第 24–80 行两条截断分支，`metrics.py` 第 43–71 行；固定链接、页码和哈希见 evidence/sources.json。

## 调查记录

### 论文与版本

核对对象是 Wang、He、Wang、Feng、Chua 的《Neural Graph Collaborative Filtering》。固定 arXiv v2（2020-07-03），下载 PDF SHA-256 见 [evidence/upstream-sha256.txt](evidence/upstream-sha256.txt)。PDF 第 1 页脚注称 ACM 版本有小错误，v2 更新并修正 Yelp2018 预处理和 nDCG。第 6 页 §4.2.1 说测试时排除训练正例，对所有未交互项目评分，默认 K=20，对测试用户取平均。该段脚注 3 明说旧 nDCG 与标准定义略有不同，已重写并重跑所有方法。第 7 页 Table 2 是修订后主表。

### 真实代码路径

固定官方仓库提交 `a718a4f2df7c3942ca0df6759926975762c61eed`。`NGCF/utility/batch_test.py` 第 56–69 行的 `ranklist_by_sorted` 用 `heapq.nlargest(K_max, ...)` 只生成前 Kmax 个 0/1 相关性，第 73–80 行的 `get_performance` 把同一截断数组交给 `metrics.ndcg_at_k`。`NGCF/utility/metrics.py` 第 61–71 行先对收到的 `r` 排序再算 `dcg_max`。因此理想分母只包含落在 top-Kmax 内的正例数量，不再由完整测试正例集合决定。

标准 nDCG@K 的对照独立写为 `DCG(pred[:K]) / DCG(sorted(full_relevance, reverse=True)[:K])`，其中 `full_relevance` 包含所有候选项目的相关性。这个对照没有从上游复制实现。

### 动手核对与实跑

见证脚本 [evidence/check.py](evidence/check.py) 只用 Python 标准库。它先校验两个上游文件的 SHA-256，再用 `ast.parse` 和 `compile` 直接加载上游的 `dcg_at_k`、`ndcg_at_k`、`ranklist_by_heapq`、`ranklist_by_sorted`、`get_performance`，用小型标准库数组桩代替 numpy，并用桩函数隔离未涉及的 AUC。它没有把上游 `.py` 复制到交付目录。

```sh
python3 evidence/check.py --upstream <UPSTREAM_ROOT>
```

Python 3.12.16 实跑结果保存于 [evidence/results.json](evidence/results.json)。正常对照为完整 top-2 正例，两个实现均为 1.0。反例评分顺序为正、负、正、负，`ranklist_by_sorted` 返回 `[1,0]`，官方路径为 1.0，独立标准结果为 0.6131471928。同时验证同一 4 候选排名（两正例在第 1、3 位）仅把 `Ks=[2]` 改为 `[2,4]` 时，公开代码的 nDCG@2 由 1.0 变为 0.6131471928（见 `results.json` 中 `ks_2_vs_ks_2_4_contrast`）；并断言 101 候选、正例排第 1/100 与第 1/101 的 `ranklist_by_heapq` / `ranklist_by_sorted` 两分支对照。无正例、空数组、零长度截断、method=0 和非法 method 的分支也已执行并断言。

### 反向检查与替代解释

把第二个正例移回 top-2 后，动态分母与标准分母都只含两个正例，差异消失。把 top-2 全设为负例，两者都返回 0，说明不是所有输入都会触发问题。这个见证只改变一个排序条件，未把局部差异外推成 NGCF 全部用户或论文排名变化。

固定提交日期为 2020-04-07，早于论文 v2 的 2020-07-03。最强替代解释是作者在论文修订时使用了未提交的评测脚本，或提交之后另有未标记分支。当前固定仓库没有能证明该替代解释的文件，因此结论限定为“公开代码与 v2 论文口径未对齐”，而不是“Table 2 必然错误”。未做项包括完整数据集重跑、作者内部脚本核对、不同 Kmax 与测试正例数的敏感性统计，也无法推算表 2 变化。

### 投稿人确认、查重、许可与参与

四重查重命令和原样无匹配输出见 [evidence/dedup-proof.txt](evidence/dedup-proof.txt)，查重词为 `NGCF` 与 `Neural Graph Collaborative Filtering`，四处均无命中。已明确避开既有/在审清单中的 D4RL、OmniAnomaly、Natural Questions、SparseGPT、PointNet、APPS、SEED-Bench、PPO、PDEBench、TFB、IFEval-Audio、MLVU、SWE-bench、TIFA、RDT-1B、PolyMath、MultiMedEval、LIBERO-Plus、MMTEB/WebLINX、PhysioWave、Geom-GCN、Informer、DLinear、Anomaly Transformer、DCDetector、TranAD、Source Matters、DBRouting 等。

原创代码与文档（README.md、`*.py`、`*.txt`、`*.md`）按 MITNC-1.0 (No Claude)。原创数据与结构化元数据 JSON（`results.json`、`sources.json`、`word-counts.json`）按 CC BY 4.0（DATA-LICENSE.md）。第三方论文和代码仅保留固定 HTTPS 链接、位置与 SHA-256，不重新授权。调查由 OpenAI Codex（GPT-6.3 Astra）完成，未使用 Claude；交互式证据卡已在本地 Astro `/contribute/` 页面实测三步切换与复制回读。与论文及评测项目的利益关系、附件来源、公开权限、元数据、脱敏和本人最终公开确认未代填，需由投稿人本人完成。

### 附件清单

- [evidence/check.py](evidence/check.py)：标准库 AST 见证脚本，读取外部固定提交，覆盖默认配置与 101 候选对照。
- [evidence/results.json](evidence/results.json)：结构化实跑结果与断言。
- [evidence/upstream-sha256.txt](evidence/upstream-sha256.txt)：论文和上游文件哈希。
- [evidence/dedup-proof.txt](evidence/dedup-proof.txt)：四重查重命令与原样输出。
- [evidence/sources.json](evidence/sources.json)：来源、版本、位置、许可拆分与哈希。
- [evidence/LICENSE.txt](evidence/LICENSE.txt)：原创代码/文档与原创 JSON 的双许可声明。
- [evidence/word-counts.json](evidence/word-counts.json)：七项必填区的 Python `len(body.strip())` 字符数。
- [evidence/share-card.txt](evidence/share-card.txt)：本地 Astro `/contribute/` 导出的带名称原始复制文本（遮蔽名称仅用于另行回读）。
- [evidence/interactive-card-record.md](evidence/interactive-card-record.md)：本地 Astro `/contribute/` 三步互动与复制实测记录。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/xiangwang1223/neural_graph_collaborative_filtering/blob/a718a4f2df7c3942ca0df6759926975762c61eed/NGCF/utility/metrics.py#L68
定位 a718a4f2，metrics.py 第 68 行
批注 只重排传入的 r。若候选已按最大 K 截断，截掉的正例不会进入这个理想排序。
~~~
dcg_max = dcg_at_k(⟦sorted(r, reverse=True)⟧, k, method)
~~~
