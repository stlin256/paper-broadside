# 一手来源、附件出处与核验命令索引

所有在线核验均基于 `2026-12-31`（UTC）可公开访问的一手来源。

- 论文 `arXiv:2406.04770v1/v2` 采用 **`CC BY 4.0`** 许可。
- 官方代码仓库与榜单数据 `allenai/WildBench` 采用 **`Apache-2.0`** 许可（`LICENSE` L1–L4）。

## 1. 论文（arXiv，`CC BY 4.0`）

| 标识 | 标题与版本 | 提交/修订时间（UTC） | 固定链接 | 许可 | 说明 |
|---|---|---|---|---|---|
| `arXiv:2406.04770v1` | *WildBench: Benchmarking LLMs with Challenging Tasks from Real Users in the Wild*（Bill Yuchen Lin 等 9 人；ICLR 2025，OpenReview `MKEHCx25xp`） | `2024-06-07T09:15:44Z` | https://arxiv.org/abs/2406.04770v1 | `CC BY 4.0` | 历史版本 `v1`。 |
| `arXiv:2406.04770v2` | 同上（最新 `v2`） | `2024-10-05T22:39:51Z` | https://arxiv.org/abs/2406.04770v2 | `CC BY 4.0` | 主论文；本稿核查仓库榜单 JSON 合并管线（`all_stat_wildbench.{K}.json`），**不**主张论文 `Table 1` 或 `WB_Elo` 有误。 |

## 2. 官方代码与榜单数据（`allenai/WildBench`，`Apache-2.0`）

- 固定 `main` HEAD SHA：`d6b8dcaf377d173d031980f97c16e1a82618c03d`。

| 文件与行号 | 固定链接 | 核验要点 |
|---|---|---|
| `LICENSE` L1–L4 | https://github.com/allenai/WildBench/blob/d6b8dcaf377d173d031980f97c16e1a82618c03d/LICENSE | `Apache License Version 2.0`（`January 2004`）。 |
| `README.md` L160–L172 | https://github.com/allenai/WildBench/blob/d6b8dcaf377d173d031980f97c16e1a82618c03d/README.md#L160-L172 | L161–L169 定义单次两两比较 5 档结果（`+100`/`+50`/`0`/`-50`/`-100`，`0` 为 `Tie`）；L170 定义三参考模型为 `GPT-4-turbo-0429`、`Claude-3-Haiku`、`Llama-2-70B-chat`。 |
| `leaderboard/show_table.py` L15–L31 | https://github.com/allenai/WildBench/blob/d6b8dcaf377d173d031980f97c16e1a82618c03d/leaderboard/show_table.py#L15-L31 | `main`（L16–L18）与 `taskwise_score`（L19–L22）均按 **`WB_Elo`** 排序（`main` 仍展示 `RewardScore_Avg` 与 `task_macro_reward.K={K}`）；仅 `taskwise_reward`（L23–L25）按 `task_macro_reward.K={K}` 排序。 |
| `leaderboard/data_dir/_merge_results.py` L24–L64, L69–L89, L103–L135, L143 | https://github.com/allenai/WildBench/blob/d6b8dcaf377d173d031980f97c16e1a82618c03d/leaderboard/data_dir/_merge_results.py#L24-L143 | L24–L35 缺失 pairwise 文件时保留 `{}` 不报错；L37–L60 先载入 `all_stat.json`（50 项）再追加 `score.json`（61 项）中缺失的模型（41 保留 + 20 追加）；L103–L108 删除 9 个 `elo_only_models`；L62–L64、L69–L80、L87–L89 将缺失奖励填 `0`；L119–L125 稳定排序写入 `Rank_TaskMacroReward.K`；L128–L129 并入 `Rank_Avg` 与 `RewardScore_Avg`；L143 遍历全部 8 个 `K`（`-1, 100, 300, 500, 1000, 1500, 2000, 3000`）。 |
| `leaderboard/data_dir/score.json` & `all_stat.json` | https://github.com/allenai/WildBench/blob/d6b8dcaf377d173d031980f97c16e1a82618c03d/leaderboard/data_dir/all_stat.json | `score.json` 共 `61` 项、`all_stat.json` 共 `50` 项；两者合并删除 9 项后形成 `merged_order`（精确复现全部 8 个 `K` 的 61 个名次）。 |
| `leaderboard/data_dir/pairwise-{haiku,llama,gpt4t}-K={K}.json` | https://github.com/allenai/WildBench/tree/d6b8dcaf377d173d031980f97c16e1a82618c03d/leaderboard/data_dir | `K in {-1, 500, 1000, 1500}` 存在 `3/3` 文件（12 个非参考模型均为 `0/3`，3 个参考模型各 `2/3`）；`K in {100, 300, 2000, 3000}` 全部 `0/3`（12 次 HTTP `404`）。 |
| `leaderboard/data_dir/all_stat_wildbench.{K}.json` | https://github.com/allenai/WildBench/tree/d6b8dcaf377d173d031980f97c16e1a82618c03d/leaderboard/data_dir | 全部 8 个配置均含 `61` 项且分配 `61` 个不同名次；`K in {100, 300, 2000, 3000}` 全部 `61` 个模型 `task_macro_reward` 为 `0.0`（详情见 `./k_coverage.csv`）。 |

## 3. 上游先期公开披露（`parents`/`group`）

| 类型 | 链接 | 时间（UTC） | 状态 | 摘要 |
|---|---|---|---|---|
| Issue `#26` | https://github.com/allenai/WildBench/issues/26 | `2026-09-30T21:43:12Z` | `OPEN`（0 评论，0 PR） | 已先期报告 `all_stat_wildbench.{100,300,2000,3000}.json` 中全部 61 个模型 `task_macro_reward=0`、`show_table.py --mode main` 展示 `RewardScore_Avg` 与 `task_macro_reward`、`Length` 哨兵值 `-1`（L100）及 Arena/AE 哨兵值 `"-"`（L57–60）。本稿在此基础上补充全部 8 个 `K` 配置确定性复核、`k_coverage.csv`、`all_stat.json`→`score.json` 顺序复现及非参考/参考模型分解，不主张首次发现。 |

## 4. 附件来源与许可说明表

| 附件（相对路径） | 来源 | 用途 | 许可与公开范围 | 核验命令 |
|---|---|---|---|---|
| [`./check_wildbench_missing_pairwise.py`](./check_wildbench_missing_pairwise.py) | 原创 Python 3 纯标准库脚本，引用 `allenai/WildBench`（`Apache-2.0`） | 离线校验两份 CSV；`--fetch` 实时核验全部 8 个 `K` 配置、12 个存在文件与 12 个 HTTP `404` 缺失文件、原始 pairwise 输入 `488/488` 全量复算、`merged_order` 名次复现及 `show_table.py`（零 `assert`，3 次重试） | 原创脚本按 `MITNC-1.0 (No Claude)` 贡献；上游引用归属 `Apache-2.0` | 见第 5 节 |
| [`./unjudged_models.csv`](./unjudged_models.csv) | 由固定提交 `d6b8dcaf377d` 实时 JSON 程序化生成 | 记录在 `K=-1`/`1000` 三份 pairwise 汇总输入中均为 `0/3` 的 12 个非参考模型明细（`12×16`） | 原创结构化数据（按 `CC BY 4.0` 贡献）；上游数值归属 `Apache-2.0` | 见第 5 节 |
| [`./k_coverage.csv`](./k_coverage.csv) | 由固定提交 `d6b8dcaf377d` 实时 JSON 程序化生成 | 汇总全部 8 个 `K` 配置的文件可用性、缺失数、零分模型数、不同名次数与零分区间（`8×9`） | 原创结构化数据（按 `CC BY 4.0` 贡献）；上游数值归属 `Apache-2.0` | 见第 5 节 |
| [`./sources.md`](./sources.md) | 原创索引与简短中文概述 | 固定 URL、UTC 时间戳、许可边界、先期披露与复核命令 | 原创说明文档（按 `MITNC-1.0 (No Claude)` 贡献） | 见第 5 节 |

## 5. 独立复核命令

```bash
# 1. 离线双 CSV 一致性校验（默认）与联网全量 8 个 K 配置复算（--fetch）；兼容 python3 -O
python3 ./evidence/check_wildbench_missing_pairwise.py
python3 -O ./evidence/check_wildbench_missing_pairwise.py
python3 ./evidence/check_wildbench_missing_pairwise.py --fetch
python3 -O ./evidence/check_wildbench_missing_pairwise.py --fetch

# 2. 校验两份 CSV（拒绝 None 键、None 值与空字符串，不使用 assert）
python3 -c "import csv, sys; r=list(csv.DictReader(open('./evidence/unjudged_models.csv', encoding='utf-8', newline=''))); sys.exit('CSV CHECK FAILED') if len(r)!=12 or any(None in x or len(x)!=16 or any(v is None or v=='' for v in x.values()) for x in r) else print('unjudged CSV OK:', len(r))"
python3 -c "import csv, sys; r=list(csv.DictReader(open('./evidence/k_coverage.csv', encoding='utf-8', newline=''))); sys.exit('CSV CHECK FAILED') if len(r)!=8 or any(None in x or len(x)!=9 or any(v is None or v=='' for v in x.values()) for x in r) else print('k_coverage CSV OK:', len(r))"

# 3. 直接核查 _merge_results.py、show_table.py 与 README.md 关键行
curl -sSL https://raw.githubusercontent.com/allenai/WildBench/d6b8dcaf377d173d031980f97c16e1a82618c03d/leaderboard/data_dir/_merge_results.py | nl -ba | sed -n '24,64p;69,89p;103,135p;143p'
curl -sSL https://raw.githubusercontent.com/allenai/WildBench/d6b8dcaf377d173d031980f97c16e1a82618c03d/leaderboard/show_table.py | nl -ba | sed -n '15,31p'
curl -sSL https://raw.githubusercontent.com/allenai/WildBench/d6b8dcaf377d173d031980f97c16e1a82618c03d/README.md | nl -ba | sed -n '161,170p'
```
