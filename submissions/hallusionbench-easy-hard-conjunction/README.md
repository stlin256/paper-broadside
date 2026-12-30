# 新主张 · https://arxiv.org/abs/2310.14566v5

## 一句话标题

HallusionBench 表 2 的 Easy/Hard 准确率实为组内全对率，而非逐题准确率

## 一分钟读懂

做考试统计时，如果“简单题+难题=全部题”，总正确率必然夹在两者之间。HallusionBench 用 1129 道是非题测大模型是否产生幻觉，但表 2 中有 12/18 行总正确率高于简单与难题两者：例如随机猜测为 39.12%、39.06%、45.96%，Qwen-VL 为 31.43%、24.88%、39.15%。核查官方代码发现，Easy/Hard 把同题号多图合并成 455/430 组，只有组内全对才得分，拉低了这两列数值，也影响读者对照随机基线。

## 原说法

arXiv:2310.14566v5 第 4.2 节式 (3) 将 aAcc 定义为逐题准确率；表 2 将三列标为 Easy aAcc、Hard aAcc、aAcc，表注称 Hard 指编辑图像。正文与 README 均未说明 Easy/Hard 实为同题号组内全对口径。

## 动手核对

看表 2 的 Qwen-VL 行：Easy=31.43%、Hard=24.88%、aAcc=39.15%，以及 Random Chance 行：39.12%、39.06%、45.96%。若 Easy 与 Hard 是全部 1129 题的两部分，aAcc 能否同时高于二者？再设一组含 2 道 Easy 题的同题号样本，模型答对 1 题、答错 1 题，算逐题准确率与组内全对率各是多少。

## 核对结果

复算显示，表 2 共 12/18 行 aAcc > max(Easy, Hard)，最大超 7.72 pp。反例 [1, 0] 逐题 1/2=50.0%，组内全对 0/1=0.0%。GRIM 检验：分母 455/430 匹配 18/18 与 17/18（含截断 18/18），而逐题 625/504 仅 0/18 与 1/18。

## 证据边界

不影响 qAcc、fAcc、aAcc 及主榜排序（leaderboard.json 与 VLMEvalKit 无 Easy/Hard）；疑为标签误写，非造假。CVPR 2024 页返回 HTTP 403 未核对；未重跑原始预测；50/50 理论随机期望与表 2 GPT-4 判分随机行口径不同。

## 来源定位

https://arxiv.org/abs/2310.14566v5 arXiv:2310.14566v5 Table 2、Fig. 2、Sec. 4.2 Eq. (3)、Sec. 5.2；https://github.com/tianyi-lab/HallusionBench/tree/744007c232c292942c7f80eb61edb2465482da31 evaluation.py:81-82,113-114,131-132，utils.py:340-402，README.md:107-133

## 调查记录

### 论文与代码版本

- 访问日期：2026-12-30。
- 论文：Guan et al., *HallusionBench: An Advanced Diagnostic Suite for Entangled Language Hallucination and Visual Illusion in Large Vision-Language Models*, arXiv:2310.14566v5（2024-03-25，截至访问日为最新 arXiv 版本；接受于 CVPR 2024，pp. 14375-14385）。CVPR openaccess 页面返回 HTTP 403，未直接核对正式版 PDF 正文。
- 官方代码仓库：`tianyi-lab/HallusionBench`，固定提交 `744007c232c292942c7f80eb61edb2465482da31`。
- 查重：核对 `paper-broadside` `main` 现有登记案例与近期未合并 PR（#137–#166），均无 HallusionBench 相关条目。

### 代码路径与分组结构

- `evaluation.py:81-82` 调用 `get_eval_pair_easy(data)` 与 `get_eval_pair_hard(data)`；`evaluation.py:113-114` 分别除以 `easy["total"]` 与 `hard["total"]`；`evaluation.py:131-132` 将输出表头打印为 `"Acc per easy question (easy aAcc)"`、`"Acc per hard question (hard aAcc)"` 与 `"Acc per question (aAcc)"`。`random_guess.py:89-90,121-122,139-140` 与 `gpt4v_benchmark.py:120-127,239` 复用相同函数与表头。
- `utils.py:340-370`（`get_eval_pair_easy`）与 `utils.py:372-402`（`get_eval_pair_hard`）分别筛选 `visual_input != "2"` 与 `visual_input == "2"`，以 `category_subcategory_set_id_question_id` 分组，仅在 `v[0] == v[1]`（组内全部答对）时计 1 分，且返回字典中写有 `"note": "all accuracy per question pair"`。
- 对官方 `HallusionBench.json`（1129 题，346 张有效图）的分组统计如下（与论文 Fig. 2 的 `178 + 447 = 625`、`504`、`1129` 一致）：
  - Easy（`visual_input != "2"`）：共 **625** 题，聚合为 **455** 组（285 个单题组 + 170 个双题组）。其中 `VD` 含 277 个 `vi=("1",)` 单题组；`VS` 含 8 个 `vi=("0",)` 单题组与 170 个 `vi=("0","1")` 双题组。
  - Hard（`visual_input == "2"`）：共 **504** 题，聚合为 **430** 组（356 个单题组 + 74 个双题组）。其中 `VD` 含 234 个单题组与 40 个 `vi=("2","2")` 双题组；`VS` 含 122 个单题组与 34 个 `vi=("2","2")` 双题组。
  - 答案分布（GT 0=No, 1=Yes）：全集 `0: 645, 1: 484`；Hard 子集 `0: 311, 1: 193`。

### 正常对照与最小反例

以下结果由离线复算脚本 [evidence/verify_hallusionbench_easy_hard.py](evidence/verify_hallusionbench_easy_hard.py) 执行得出（按 `utils.py:340-402` 逻辑独立重实现，合成两组 `VS` `vi=0/1` 双题结构，未直接调用依赖 `openai/numpy/tqdm` 的原脚本）。

- 正常对照（组内全对 `[1, 1]`）：逐题 `2/2 = 100.0%`，`get_eval_pair_easy` `1/1 = 100.0%`，二者一致。
- 正常对照（组内全错 `[0, 0]`）：逐题 `0/2 = 0.0%`，`get_eval_pair_easy` `0/1 = 0.0%`，二者一致。
- 最小反例（组内一对其一错 `[1, 0]`）：逐题 `1/2 = 50.0%`，`get_eval_pair_easy` `0/1 = 0.0%`，相差 `-50.0` 个百分点。
- 独立 50/50 抛硬币理论期望：逐题口径 Easy/Hard/All 均为 `50.00%`；按官方组内全对口径，Easy 期望降至 `(285×0.5 + 170×0.25) / 455 = 40.66%`（`-9.34` pp），Hard 期望降至 `(356×0.5 + 74×0.25) / 430 = 45.70%`（`-4.30` pp）。注：表 2 中的 `Random Chance` 行来自 `random_guess.py` 的 GPT-4 判分运行（Easy `39.12%`、Hard `39.06%`、All `45.96%`），与上述独立 50/50 理论期望口径不同，且 GT 本身存在 `No` 多于 `Yes` 的不平衡。

### 全表 GRIM 复算与样本外核对

- **区间不可能检查（Partition-Impossibility）**：表 2 共 18 行（15 个模型 + GPT4V 与 LLaVA-1.5 的人工/GPT4 双行 + Random Chance），其中 **12/18** 行出现 `aAcc > max(Easy, Hard)`，超出幅度为 `+0.14` 至 `+7.72` pp，包括 `Qwen-VL`（31.43 / 24.88 / 39.15，`+7.72` pp）、`Random Chance`（39.12 / 39.06 / 45.96，`+6.84` pp）、`mPLUG_Owl-v1`（39.34 / 29.77 / 43.93，`+4.59` pp）、`MiniGPT5`（36.04 / 28.37 / 40.30，`+4.26` pp）、`MiniGPT4`（31.87 / 27.67 / 35.78，`+3.91` pp）、`LRV_Instruction`（39.78 / 27.44 / 42.78，`+3.00` pp）、`BLIP2-T5`（45.49 / 43.49 / 48.09，`+2.60` pp）、`GIT`（26.81 / 31.86 / 34.37，`+2.51` pp）、`mPLUG_Owl-v2`（44.84 / 39.07 / 47.30，`+2.46` pp）、`Claude 3`（55.16 / 41.40 / 56.86，`+1.70` pp）、`Gemini Pro Vision`（35.60 / 30.23 / 36.85，`+1.25` pp）、`InstructBLIP`（35.60 / 45.12 / 45.26，`+0.14` pp）。
- **GRIM 整数计数检验（表 2 全部 18 行）**：
  - 严格 2 位四舍五入：Easy 匹配 `N=455` 为 **18/18**，匹配 `N=625` 为 **0/18**；Hard 匹配 `N=430` 为 **17/18**，匹配 `N=504` 为 **1/18**。
  - 放宽至四舍五入或 2 位小数截断：Easy 匹配 `N=455` 为 **18/18** vs `N=625` **0/18**；Hard 匹配 `N=430` 为 **18/18** vs `N=504` **1/18**（唯一差异为 `Random Chance` Hard：`168/430 = 39.0698%`，截断为 `39.06%`）。
  - 混合截断/舍入的独立佐证：`InstructBLIP` 的 `fAcc` 为 `35/346 = 10.1156%`，表 2 写为 `10.11`（截断），表 3 写为 `10.12`（四舍五入）。
  - 对照列（舍入或截断）：`qAcc / 455 = 18/18`、`fAcc / 346 = 18/18`、`aAcc / 1129 = 18/18`。
  - 随机命中概率估算：在 2 位舍入或截断下，单行命中 `N=455` 的概率约为 `0.0681`（`681/10001`），18 行全中约 `9.91e-22`；`N=430` 单行约 `0.0641`（`641/10001`），18 行全中约 `3.33e-22`（若按严格四舍五入计概率更低）。
- **样本外 `README.md` 额外模型核对（未出现在表 2）**：
  - `GUA_VL`（`README.md:122`，2 位小数）：Easy `53.63` 精确匹配 `244/455 = 53.6264%`（不匹配 `N=625`）；Hard `39.77` 精确匹配 `171/430 = 39.7674%`（不匹配 `N=504`）。
  - `ViLT`（`README.md:133`，4 位小数）：Easy `37.8022` 精确匹配 `172/455 = 37.8022%`（不匹配 `N=625`）；Hard `45.3488` 精确匹配 `195/430 = 45.3488%`（不匹配 `N=504`）。四位小数精确命中是排除巧合的强证据。

### 反向核查与替代解释

- **检索论文与文档反证**：在 `arXiv:2310.14566v5` 全文检索 `430`、`625`、`easy question`、`Easy Accuracy`、`Hard Accuracy`，未见任何处披露 Easy/Hard 采用按题号分组的全对口径。`README.md:107-112` 也将其表头写作 `Easy Question Acc` 与 `Hard Question Acc`。`leaderboard.json` 与 `VLMEvalKit/vlmeval/dataset/utils/yorn.py:103`（`Hallusion_rating`）均不报告 Easy/Hard 两列。
- **最强替代解释**：`utils.py:358,390` 的 `"note"` 字段均写有 `"all accuracy per question pair"`，`evaluation.py:90` 的内部表注释为 `# question pair level`，说明作者可能本意就是把 `qAcc` 拆成 Easy/Hard 两组计算，随后在终端表头（`"Acc per easy question (easy aAcc)"`）、`README.md` 与论文表 2（`Easy aAcc` / `Hard aAcc`）中误沿用了 `aAcc` 与“每题”命名。该解释能说明缺陷来源，但不能消除表 2 读者将两列误读为 `aAcc` 子集的风险。
- **推翻条件**：若 CVPR 2024 正式版或官方勘误已将表 2 列名与说明改为 `Easy qAcc` / `Hard qAcc` 并解释分母为 `455` / `430`，则本条目应转为“仅限 arXiv v5 旧版差异”。

### 结论边界与未做项

- 本发现**不影响** `qAcc`、`fAcc`、`aAcc` 三项核心指标，也**不改变**主榜单模型排序。
- 本发现**不构成**造假、篡改或学术不端证据。
- 未做项：（1）CVPR 2024 openaccess 页面返回 HTTP 403，未直接核对正式版 PDF；（2）各模型原始 GPT-4 判分 JSON 托管在外部 Google Drive，未下载重跑；（3）`utils.py:420` `yes_ratio_stats` 将 `"uncertain"`（`2`）输出折算为 `gt_answer` 或反极性的行为系独立问题，因缺乏表 3 原始判分文件量化影响，未并入本单主张。

### 附件清单

- [evidence/verify_hallusionbench_easy_hard.py](evidence/verify_hallusionbench_easy_hard.py)：自包含 Python 3.9+ 标准库离线脚本，无外部下载、无硬编码本地路径。内嵌 `HallusionBench.json` 汇总分组计数、表 2 公开数值及 `README.md` 的 `GUA_VL`/`ViLT` 数值，用于复现分组对照、最小反例、50/50 期望、12/18 区间检查、GRIM 整数检验与样本外核对；可选 `--data-path` 直接从官方 `HallusionBench.json` 重算分组。不含受版权保护的图像或完整数据集文件。许可：原创脚本按 MITNC-1.0（No Claude）提供。

### AI 参与与利益关系声明

- 本调查、脚本编写与文案起草由 Google Antigravity 及 Gemini 模型协助完成，**未使用 Claude**，关键数据与逻辑经另一 AI 会话交叉自查（不计作人工独立复核）。
- 投稿人为独立研究者，与 HallusionBench 作者及被测模型方无利益冲突。
- 许可声明：原创代码和文档按 MITNC-1.0（No Claude）提供，原创数据按 CC BY 4.0 提供，第三方材料（论文文本、仓库代码片段与公开表格数值）保留原许可。
