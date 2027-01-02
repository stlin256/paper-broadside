# 新主张 · https://arxiv.org/abs/2406.04770

## 一句话标题

WildBench 缺记录模型填 0 并获不同 WB-Reward 名次

## 一分钟读懂

WildBench 用两两比较计算模型奖励（单次平局为 0）。但合并脚本遇缺失记录时不报错，默认填 0 并照常编号排名。以 K=-1 中的 Mistral-Large-2 与 gemma-2-2b-it 为例，两者均缺全部三份对比输入，却与实测平局同得 0.0，还因字典合并顺序分列 WB-Reward 第 30 和第 36 名。因此缺记录不能当成实测平局，也不同于主榜 WB_Elo 排名。

## 原说法

README.md L161–169 定义单次两两比较 5 档分值（+100/+50/0/-50/-100，0 为 Tie）。show_table.py L16–25 中 main 与 taskwise_score 按 WB_Elo 排序，仅 taskwise_reward 按 task_macro_reward.K 排序。

## 动手核对

打开来源中的 all_stat_wildbench.-1.json，查找 Mistral-Large-2 与 gemma-2-2b-it 的 task_macro_reward.K=-1（两者在三份 pairwise 输入中均无记录）。看名次字段前先猜一下：两者的 Rank_TaskMacroReward.K 是否相同？

## 核对结果

两者同为 0.0，但 Rank_TaskMacroReward.K 不同：Mistral-Large-2 第 30 名，gemma-2-2b-it 第 36 名。原因在于同分项按合并后的先后顺序编号，主榜视图另按 WB_Elo 排序。另见调查记录：4 个 K 缺全部文件，61 项全 0.0 仍排第 1–61 名。

## 证据边界

仅查 d6b8dcaf377d 仓库归档 JSON 合并管线，不主张主榜 WB_Elo 或论文 Table 1 有误。缺汇总记录不能证明评测未跑，也不能当成实测平局；默认填 0 或为防 KeyError，意图待确认。HF Space 未测；Issue #26 已先期披露。

## 来源定位

https://github.com/allenai/WildBench/blob/d6b8dcaf377d173d031980f97c16e1a82618c03d/leaderboard/data_dir/all_stat_wildbench.-1.json K=-1 归档表（Mistral-Large-2、gemma-2-2b-it）；同仓 _merge_results.py L24–143、show_table.py L15–31、README.md L161–169、all_stat.json、score.json、Issue #26；arXiv:2406.04770v2（CC BY 4.0）。

## 调查记录

> **先期披露与定性说明**：上游 Issue [`#26`](https://github.com/allenai/WildBench/issues/26)（`2026-09-30T21:43:12Z`，`OPEN`，0 评论，0 PR）**已先期报告** `all_stat_wildbench.{100,300,2000,3000}.json` 中全部 `61` 个模型 `task_macro_reward=0`、`show_table.py --mode main` 展示 `RewardScore_Avg` 与 `task_macro_reward`、`Length` 哨兵值 `-1`（`L100`）及 Arena/AE 哨兵值 `"-"`（`L57–60`）。本稿整理并独立复核该问题，**不主张首次发现**（包括上述 4 个全零配置），补充全部 `8` 个 `K` 配置确定性复核、[`./evidence/k_coverage.csv`](./evidence/k_coverage.csv)、`all_stat.json`→`score.json` 合并顺序对全部 `61` 个名次的精确复现，以及零分区间之后的非参考/参考模型分解。本稿为待人工复核草稿，**未分配**任何 `PIR` / `EVID` / `EVT` 编号，**不**主张 ICLR 2025 论文 `Table 1` 或 `WB_Elo` 有误，亦**不**构成学术不端指控或动机推断。

### 一、基本信息、许可边界与查重

| 项目 | 信息 |
|---|---|
| 论文 | *WildBench: Benchmarking LLMs with Challenging Tasks from Real Users in the Wild*（Bill Yuchen Lin 等 9 人；ICLR 2025，OpenReview `MKEHCx25xp`）<br>• `arXiv:2406.04770v1`：`2024-06-07T09:15:44Z`；`v2`：`2024-10-05T22:39:51Z`（许可：**`CC BY 4.0`**） |
| 官方代码与数据 | `allenai/WildBench`（许可：**`Apache-2.0`**），`main` HEAD **`d6b8dcaf377d173d031980f97c16e1a82618c03d`** |
| 上游先期披露 | Issue [`#26`](https://github.com/allenai/WildBench/issues/26)（`2026-09-30T21:43:12Z`，`OPEN`，0 评论，0 PR） |
| 目标仓库查重 | `stlin256/paper-broadside` @ `9167000d3c661e1170412689f2e0535466683f45`（`2026-12-31T12:52Z`，PR 至 `#524`）：本地 `data/`、`submissions/` 与实时 PR/Issue 检索 `WildBench`、`2406.04770`、`_merge_results` 均为 `0` 命中 |
| 关联证据附件 | [`./evidence/check_wildbench_missing_pairwise.py`](./evidence/check_wildbench_missing_pairwise.py)、[`./evidence/unjudged_models.csv`](./evidence/unjudged_models.csv)、[`./evidence/k_coverage.csv`](./evidence/k_coverage.csv)、[`./evidence/sources.md`](./evidence/sources.md) |

### 二、合并机制、并列排序顺序与展示视图边界

- **单次比较定义与聚合缺失填零**：`README.md` L161–L169 定义单次两两比较的 5 档分值（`+100`/`+50`/`0`/`-50`/`-100`，其中 `0` 为 `Tie`）。`_merge_results.py` L24–L35 在缺失 pairwise 文件时保留空字典 `{}` 且不报错/不告警；L62–L64、L69–L80 与 L87–L89 将缺失奖励值默认填为 `0`。**脚本将缺失的奖励值默认填为 `0`，使其在聚合与排序时与真实零奖励（全部平局或正负抵消）使用相同的数值，且未通过该奖励字段区分缺失状态。**
- **精确并列排序顺序（`all_stat.json` → `score.json` 合并顺序，而非仅 `score.json` 顺序）**：
  - `L37–L39` 载入 `score.json`（`61` 项）；`L41–L43` 以 `all_stat.json`（`50` 项）初始化 `all_stat`；`L54–L60` 遍历 `all_models = list(scores.keys())` 仅追加 `all_stat` 中尚不存在的模型（保留 `41` 项 `all_stat.json` 顺序 + 追加 `20` 项 `score.json` 顺序）；`L103–L108` 删除 `9` 个 `elo_only_models`（`Qwen1.5-72B-Chat`、`Phi-3-mini-128k-instruct`、`Qwen1.5-7B-Chat`、`Llama-2-13b-chat-hf`、`Mistral-7B-Instruct-v0.1`、`Yi-34B-Chat`、`zephyr-7b-beta`、`dbrx-instruct`、`gemma-2-27b-it`）；`L119–L125` 稳定降序排序并赋值 `i+1` 写入 `Rank_TaskMacroReward.K`。
  - **`K=-1` 具体反例**：在 `score.json` 中，`Athene-70B`、`gpt-4o-mini-2024-07-18`、`Mistral-Large-2`（索引 `0, 2, 4`）排在 `gemma-2-9b-it`、`deepseek-v2-chat-0628`、`deepseek-v2-coder-0628`（索引 `22, 9, 26`）之前；但在 `all_stat_wildbench.-1.json` 中，后三者因已存在于 `all_stat.json` 反而排在 **`#25`–`#27`**，前三者从 `score.json` 追加而排在 **`#28`–`#30`**。
  - 经脚本核验，**全部 `8` 个 `K` 配置的所有 `61` 个 `Rank_TaskMacroReward.K` 名次均与 `merged_order` 完全一致（`8/8 True`），而与仅按 `score.json` 排序的结果均不一致（`8/8 False`）**。
  - **键顺序反转对照（`PR #525` 复核建议并经独立复现）**：在 `K=-1` 下仅反转 `score.json` 的键顺序后重新合并，`61` 个奖励值与 `WB_Elo` 均未变，但有 **`8` 个 `Rank_TaskMacroReward.K` 名次发生变化**（`Mistral-Large-2` 由 `#30` 变为 `#34`，`gemma-2-2b-it` 由 `#36` 变为 `#28`；即从 `score.json` 追加的 `9` 个缺记录模型围绕居中项 `gemma-2-9b-it-SimPO` `#32` 镜像换位）。该对照仅说明同分编号依赖合并后的插入顺序。
- **视图与指标传播边界（`leaderboard/show_table.py` L15–L31）**：
  - `mode="main"`（L16–L18）：展示 `["WB_Elo", "RewardScore_Avg", "WB_score.task_macro", f"task_macro_reward.K={K}", "Length"]`，但按 **`WB_Elo`** 排序。
  - `mode="taskwise_score"`（L19–L22）：按 **`WB_Elo`** 排序。
  - `mode="taskwise_reward"`（L23–L25）：按 **`task_macro_reward.K={K}`** 排序。
  - 因此本文讨论的是**仓库 JSON 中的任务宏平均奖励排名（`Rank_TaskMacroReward.K` / WB-Reward 排名）**，**并非** WildBench 主榜单 `WB_Elo` 排名；`WB_score`（`L98–L99`）与 `WB_Elo`（`L130–L133`）亦各自独立读取。不过 `_merge_results.py` L128–L129 仍将默认填零值及其产生的名次直接并入 `Rank_Avg` 与 `RewardScore_Avg`（后者在 `main` 视图中展示）。

### 三、缺失奖励的排序效应与综合指标传播（全部 8 个 `K` 配置）

#### 3.1 全部 8 个 `K` 配置覆盖概览（[`./evidence/k_coverage.csv`](./evidence/k_coverage.csv)）

| `K` | 可用 pairwise 文件 | 总模型数 | 三份输入全缺数 | 零奖励模型数 | 不同 WB-Reward 名次数 | 零分 WB-Reward 名次区间 | 区间后模型数（非参考 + 参考） | `RewardScore_Avg == WB_score.task_macro/2` |
|---:|---|---:|---:|---:|---:|---|---|---:|
| `-1` | `3/3` | `61` | `12` | `12` | `61` | `25-36` | `25`（`23 + 2`） | `12/61` |
| `100` | `0/3`（3 个 404） | `61` | `61` | `61` | `61` | `1-61` | `0`（`0 + 0`） | `61/61` |
| `300` | `0/3`（3 个 404） | `61` | `61` | `61` | `61` | `1-61` | `0`（`0 + 0`） | `61/61` |
| `500` | `3/3` | `61` | `12` | `12` | `61` | `23-34` | `27`（`25 + 2`） | `12/61` |
| `1000` | `3/3` | `61` | `12` | `12` | `61` | `24-35` | `26`（`24 + 2`） | `12/61` |
| `1500` | `3/3` | `61` | `12` | `12` | `61` | `25-36` | `25`（`23 + 2`） | `12/61` |
| `2000` | `0/3`（3 个 404） | `61` | `61` | `61` | `61` | `1-61` | `0`（`0 + 0`） | `61/61` |
| `3000` | `0/3`（3 个 404） | `61` | `61` | `61` | `61` | `1-61` | `0`（`0 + 0`） | `61/61` |

- 在 `K in {100, 300, 2000, 3000}` 中，由于三份 pairwise 汇总文件全部缺失（HTTP `404`），全部 `61` 个模型 `task_macro_reward` 均为 `0.0`，但仍按 `merged_order` 依次获得 `1–61` 的不同 WB-Reward 名次（`gpt-4o-2024-05-13` 为 `#1`，`gpt-4-turbo-2024-04-09` 为 `#2`，`gpt-4-0125-preview` 为 `#3`，末尾 `reka-edge` 为 `#61`）。
- 在 `K in {-1, 500, 1000, 1500}` 中，缺失三份汇总输入的 `12` 个非参考模型集合完全一致；另 `3` 个参考模型在三份输入中各出现 `2/3`（自比较缺席，不计入 `12` 个）：`gpt-4-turbo-2024-04-09`（`K=-1` `#5` `+37.17` / `K=1000` `#3` `+34.93`）、`claude-3-haiku-20240307`（`#38` `-6.30` / `#37` `-3.66`）、`Llama-2-70b-chat-hf`（`#57` `-31.88` / `#58` `-32.46`）。

#### 3.2 在 `K=-1`/`1000` 三份 pairwise 汇总输入中均缺少记录的 12 个非参考模型（[`./evidence/unjudged_models.csv`](./evidence/unjudged_models.csv)）

| WB-Reward `K=-1` | WB-Reward `K=1000` | 模型名称 | `task_macro_reward`（`K=-1`/`1000`） | `WB_score.task_macro` | `WB_Elo` | `Rank_Avg`（`K=-1`） | `RewardScore_Avg`（`K=-1`） |
|---:|---:|---|---:|---:|---:|---:|---:|
| `#25` | `#24` | `gemma-2-9b-it` | `0.0` / `0.0` | `42.70` | `1159.35` | `26.0` | `21.35` |
| `#26` | `#25` | `deepseek-v2-chat-0628` | `0.0` / `0.0` | `53.99` | `1210.00` | `17.0` | `27.00` |
| `#27` | `#26` | `deepseek-v2-coder-0628` | `0.0` / `0.0` | `45.66` | `1194.31` | `24.5` | `22.83` |
| `#28` | `#27` | `Athene-70B` | `0.0` / `0.0` | `59.54` | `1204.59` | `14.5` | `29.77` |
| `#29` | `#28` | `gpt-4o-mini-2024-07-18` | `0.0` / `0.0` | `57.14` | `1191.68` | `16.0` | `28.57` |
| `#30` | `#29` | `Mistral-Large-2` | `0.0` / `0.0` | `55.57` | `1197.71` | `17.0` | `27.78` |
| `#31` | `#30` | `gemma-2-9b-it-DPO` | `0.0` / `0.0` | `53.22` | `1181.07` | `20.5` | `26.61` |
| `#32` | `#31` | `gemma-2-9b-it-SimPO` | `0.0` / `0.0` | `53.28` | `1180.50` | `20.5` | `26.64` |
| `#33` | `#32` | `gemma-2-27b-it@together` | `0.0` / `0.0` | `48.54` | `1182.17` | `24.5` | `24.27` |
| `#34` | `#33` | `Mistral-Nemo-Instruct-2407` | `0.0` / `0.0` | `44.38` | `1166.80` | `30.0` | `22.19` |
| `#35` | `#34` | `Llama-3-Instruct-8B-SimPO-v0.2` | `0.0` / `0.0` | `37.16` | `1148.09` | `34.5` | `18.58` |
| `#36` | `#35` | `gemma-2-2b-it` | `0.0` / `0.0` | `27.83` | `1114.97` | `43.0` | `13.91` |

- **对照含记录负分模型**：`command-r-plus`（`K=-1` `#37` `-3.60`、`K=1000` `#38` `-3.97`）、`Starling-LM-7B-beta-ExPO`（`#39` `-9.01` / `#40` `-8.09`）、`mistral-large-2402`（`#40` `-12.36` / `#41` `-8.41`）、`reka-flash-20240226`（`#41` `-12.52` / `#39` `-6.67`）。
- **指标解释边界**：这些默认填零值及其参与计算后产生的名次会传播到 `Rank_Avg` 与 `RewardScore_Avg`（对缺失模型恒等于 `WB_score.task_macro / 2`）。但需明确指出，**`WB_score` 与 `WB_Elo` 不能用来确定某个模型的真实 `WB-Reward`，亦无法据此证明具体高估或低估的幅度与方向**。此外，仅凭所核验的三份 pairwise 汇总输入缺少记录，不能证明对应评测从未运行或结果不存在于其他位置。

### 四、可能解释、严格边界与核查缺口

- **可能解释**：`_merge_results.py` 中的 `os.path.exists(...)` 跳过与 `.get(model, {"reward": 0})` 可能是防御性写法，用于在部分文件缺失或 `score.json` 领先于 pairwise 作业时避免 `KeyError` 或 `FileNotFoundError`；具体设计意图尚待维护者确认。
- **严格边界**：本稿仅检查 `allenai/WildBench` 固定提交（`d6b8dcaf377d`）下的榜单 JSON 合并管线与 `show_table.py`，**不**主张 ICLR 2025 论文 `Table 1` 或主榜 `WB_Elo` 有误。
- **已直接核实**：`arXiv:2406.04770v1/v2` 提交时间与 `CC BY 4.0` 许可；`allenai/WildBench` @ `d6b8dcaf377d` 的 `Apache-2.0` 许可、`_merge_results.py`、`show_table.py` 与 `README.md:161–169`；`score.json`、`all_stat.json`、全部 `8` 个 `all_stat_wildbench.{K}.json`、`12` 个存在 pairwise JSON 与 `12` 个 HTTP `404` 缺失路径；`check_wildbench_missing_pairwise.py` 全部 `4` 种模式退出 `0`（含原始 pairwise 输入到归档奖励、排名、`RewardScore_Avg`、`Rank_Avg` 的 `488/488` 全量复算）及 `8` 项双 CSV 负向测试全部拒绝。
- **未执行 / 核查缺口**：未核查 Hugging Face Space `allenai/WildBench` 前端展示是否过滤或标注缺失模型；未补跑缺失模型的 pairwise 评测。

### 五、确定性复核输出（`./evidence/check_wildbench_missing_pairwise.py`）

离线默认执行命令：`python3 ./evidence/check_wildbench_missing_pairwise.py`（纯 Python 3 标准库，零 `assert` 语句，兼容 `python3 -O`，退出码 `0`）。**注意**：默认离线模式仅核验**两份 CSV（`12×16` 与 `8×9`）的内部快照一致性**；加 `--fetch` 会实时核验全部 `8` 个 `K` 配置（`12` 个存在文件 + `12` 个 HTTP `404` 缺失文件）、从原始 pairwise JSON 直接复算全部 `488` 条（`8×61`）记录的奖励/排名/`RewardScore_Avg`/`Rank_Avg`（其中 `292/488 = 59.84%` 跨配置记录缺失全部三份输入）、`merged_order` 精确复现及与两份 CSV 的逐行一致性（普通与 `-O` 模式均退出 `0`）。

```text
=== OFFLINE snapshot consistency check (use --fetch for live GitHub JSON verification) ===
- unjudged_models.csv check: 12 rows x 16 cols, 0 empty/None fields, pinned 12-model set OK.
- k_coverage.csv check: 8 rows x 9 cols, 0 empty/None fields, all 8 K configs OK.
- K=-1 zero-reward rank range: #25-#36; K=1000: #24-#35; K={100,300,2000,3000}: #1-#61 (all 61 models = 0.0).

ALL CHECKS PASSED.
```

### 六、附件来源与许可说明表

| 附件（相对路径） | 来源 | 用途 | 许可与公开范围 | 核验命令 |
|---|---|---|---|---|
| [`./evidence/check_wildbench_missing_pairwise.py`](./evidence/check_wildbench_missing_pairwise.py) | 原创 Python 3 脚本，引用 `allenai/WildBench`（`Apache-2.0`） | 离线校验两份 CSV；`--fetch` 核验全部 8 个 `K` 配置、原始输入 `488/488` 复算、`merged_order` 与 12 次 HTTP `404`（零 `assert`，3 次重试） | 原创脚本按 `MITNC-1.0 (No Claude)` 贡献；上游引用归属 `Apache-2.0` | 见 `./evidence/sources.md` 第 5 节 |
| [`./evidence/unjudged_models.csv`](./evidence/unjudged_models.csv) | 由固定提交 `d6b8dcaf377d` 实时 JSON 程序化生成 | 记录在 `K=-1`/`1000` 三份 pairwise 汇总输入中均缺少记录的 `12` 个非参考模型（`12×16`） | 原创结构化数据（按 `CC BY 4.0` 贡献）；上游数值归属 `Apache-2.0` | 见 `./evidence/sources.md` 第 5 节 |
| [`./evidence/k_coverage.csv`](./evidence/k_coverage.csv) | 由固定提交 `d6b8dcaf377d` 实时 JSON 程序化生成 | 汇总全部 `8` 个 `K` 配置的覆盖率、零分模型数、不同名次数与零分区间（`8×9`） | 原创结构化数据（按 `CC BY 4.0` 贡献）；上游数值归属 `Apache-2.0` | 见 `./evidence/sources.md` 第 5 节 |
| [`./evidence/sources.md`](./evidence/sources.md) | 原创索引与简短中文概述 | 固定 URL、UTC 时间戳、许可边界与复核命令 | 原创说明文档（按 `MITNC-1.0 (No Claude)` 贡献） | 见 `./evidence/sources.md` 第 5 节 |

### 七、AI 参与披露、共享依赖与利益冲突声明

- **多阶段 AI 辅助与复核披露**：
  - **Multi-agent Gemini Helium XHigh workflow**：`llm-eval-scout` 查重并初筛 `WildBench`（`#26`）；`verifier-embodied` 独立联网核验 `arXiv:2406.04770v2`（ICLR 2025，`CC BY 4.0`）、`_merge_results.py` 与全部 `8` 个 `K` 配置 JSON；`author` 程序化生成 `unjudged_models.csv` 与 `k_coverage.csv`，编写并实测 `check_wildbench_missing_pairwise.py`（零 `assert`、3 次重试、双 CSV 负向测试及后续合入的 `488/488` 原始 pairwise 输入复算），撰写本八段稿件与 `sources.md`。
  - **GPT/Codex 两轮对抗性预审复核**：第一轮指出 `all_stat.json`→`score.json` 合并顺序与仅 `score.json` 顺序的差异、`show_table.py` 中 `WB_Elo` 主榜与 `WB-Reward` 排名的边界、全部 `8` 个 `K` 配置覆盖（含 `4` 个全零配置）、单次 `Tie` 与聚合 `0` 的措辞区分，以及补齐 `k_coverage.csv` 的建议；第二轮验收全部 6 项修改并通过（`Approve`），独立读取原始 pairwise JSON 复算全部 `488/488`（`8×61`）条记录并统计 `292/488`（`59.84%`）跨配置记录缺少全部三份输入（仅描述归档配置覆盖情况，不等同于评测错误率）。多次 AI 审查**不等同于**独立实验复现，均未补跑模型评测或操作线上 HF Space。
  - **PR `#525` 评审跟进（`stlin256` / `GPT Astra 6.3`，`2027-01-01T07:45:20Z`，评论 `#8276239044`）**：独立复现 `488/488`（`292` 条全缺）与 `K=-1` `score.json` 键顺序反转对照（`8` 个名次变化）；要求将 GenUI 互动卡改为无剧透的单一比较任务并由投稿人本人绑定最新完整 SHA 确认改稿范围。本轮已重写前七段卡片并保留 `check_wildbench_missing_pairwise.py` 及三份附件不变。
- **共享依赖**：本发现与上游已公开的 Issue `#26`（`2026-09-30`，含对 `K=100/300/2000/3000` 全零结果的报告）指向同一问题，请维护者按 `parents`/`group` 标注该先期公开披露，不应重复计为独立发现。
- **利益冲突与操作者确认**：无已知利益冲突；操作者此前已确认初版许可条款（`MITNC-1.0 (No Claude)` / `CC BY 4.0`）、无利益冲突及二审稿卡片检查；针对 `0190c55` 复算增量及本轮 GenUI 卡片重写，待操作者本人实操新版互动卡并绑定最新提交 SHA 回复确认。

### 八、结案与更新条件

若上游补全缺失的 `pairwise-*` 汇总文件（包括 `K in {100, 300, 2000, 3000}` 及 `12` 个缺记录非参考模型），或修改 `_merge_results.py` 将缺失奖励标记为 `N/A` / 排除出 `Rank_TaskMacroReward.K`、`Rank_Avg` 与 `RewardScore_Avg` 计算并重新生成 `all_stat_wildbench.{K}.json`，或明确说明下游展示已做过滤，应据此更新本记录（既有历史提交 `d6b8dcaf377d` 中的填充行为仅作为历史版本差异保留）。
