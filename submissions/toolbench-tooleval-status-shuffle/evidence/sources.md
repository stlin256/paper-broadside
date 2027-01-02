# 一手来源、附件出处与核验命令索引

所有在线核验均基于 `2026-12-31`（UTC）可公开访问的一手来源。

- 论文 `arXiv:2307.16789v1/v2` 采用 `arXiv` **nonexclusive-distrib/1.0** 许可：本文件**不包含**任何论文正文原文摘录，仅记录版本信息与定位。
- 官方代码仓库 `OpenBMB/ToolBench` 采用 **`Apache-2.0`** 许可（`LICENSE` L1–L4）。

## 1. 论文（arXiv，`nonexclusive-distrib/1.0`）

| 标识 | 标题与版本 | 提交/修订时间（UTC） | 固定链接 | 许可 | 说明（零原文摘录） |
|---|---|---|---|---|---|
| `arXiv:2307.16789v1` | *ToolLLM: Facilitating Large Language Models to Master 16000+ Real-world APIs*（Yujia Qin 等 19 人；ICLR 2024 Spotlight，OpenReview `dHng2O0Jjr`） | `2023-07-31T15:56:53Z` | https://arxiv.org/abs/2307.16789v1 | `nonexclusive-distrib/1.0` | 历史版本 `v1`。 |
| `arXiv:2307.16789v2` | 同上（最新 `v2`） | `2023-10-03T14:45:48Z` | https://arxiv.org/abs/2307.16789v2 | `nonexclusive-distrib/1.0` | 主论文；配套公开实现位于 `OpenBMB/ToolBench` 的 `toolbench/tooleval/`。 |

## 2. 官方代码仓库（`OpenBMB/ToolBench`，`Apache-2.0`）

- 固定 `master` HEAD SHA：`d56fdd89faf8c91fa135090b212bb9057ee5cfc2`（`2025-05-21T15:46:57Z`）。

| 文件与行号 | 固定链接 | 核验要点（中文概述） |
|---|---|---|
| `LICENSE` L1–L4 | https://github.com/OpenBMB/ToolBench/blob/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/LICENSE | `Apache License Version 2.0`（`January 2004`）。 |
| `toolbench/tooleval/README.md` L75–L105 | https://github.com/OpenBMB/ToolBench/blob/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/toolbench/tooleval/README.md#L75-L105 | 文档示例对 `eval_pass_rate.py` 传入 `--evaluate_times 4`，对 `eval_preference.py` 传入 `--use_pass_rate true --evaluate_times 4`。 |
| `toolbench/tooleval/run_pass_rate.sh` L6–L12 | https://github.com/OpenBMB/ToolBench/blob/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/toolbench/tooleval/run_pass_rate.sh#L6-L12 | 批处理脚本设 `--evaluate_times 7`（奇数避开平局）。 |
| `toolbench/tooleval/run_preference.sh` L8–L17 | https://github.com/OpenBMB/ToolBench/blob/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/toolbench/tooleval/run_preference.sh#L8-L17 | 设 `--use_pass_rate true --evaluate_times 7`（多轮运行触发 Bug E `KeyError('round_1')`）。 |
| `toolbench/tooleval/convert_to_answer_format.py` L182–L192 | https://github.com/OpenBMB/ToolBench/blob/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/toolbench/tooleval/convert_to_answer_format.py#L182-L192 | 仅遍历目录中存在的 `.json` 文件（且文件名含 `method`）写入 `answer_dict`，不对缺失的 `test_ids` 补空记录。 |
| `toolbench/tooleval/evaluators/registered_cls/base.py` L78–L95 | https://github.com/OpenBMB/ToolBench/blob/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/toolbench/tooleval/evaluators/registered_cls/base.py#L78-L95 | **Bug A（`#387`）**：L80–L82 随机打乱 `indexs` 并重排 `answers_projected`，L91 却原样传入未打乱的 `answer_statuss`，L94 以 `indexs.index(preferred_index)` 映射回原索引。 |
| `toolbench/tooleval/evaluators/registered_cls/rtl.py` L99–L107 | https://github.com/OpenBMB/ToolBench/blob/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/toolbench/tooleval/evaluators/registered_cls/rtl.py#L99-L107 | `check_task_solvable` 在 `has_been_solved=True` 时立即返回 `TaskStatus.Solvable`（防止单次评估中出现 `Solved` + `Unsolvable`）。 |
| `toolbench/tooleval/evaluators/registered_cls/rtl.py` L131–L154 | https://github.com/OpenBMB/ToolBench/blob/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/toolbench/tooleval/evaluators/registered_cls/rtl.py#L131-L154 | `Solved` 返回 `Passed`；`Unsolved`/`Unsure` 在 `TaskStatus.Unsolvable` 下均返回 `Passed`。 |
| `toolbench/tooleval/evaluators/registered_cls/rtl.py` L202–L226 | https://github.com/OpenBMB/ToolBench/blob/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/toolbench/tooleval/evaluators/registered_cls/rtl.py#L202-L226 | **Bug A（`#387`）与反向对照**：L203–L205 在 `answer_statuss[0] is None`（`--use_pass_rate false`）时对已打乱的 `answers` 重算状态；否则 L207–L225 在 `len(solves)==1` 或 `len(unsures)==1` 时直接返回索引，不调用 LLM。 |
| `toolbench/tooleval/eval_preference.py` L45–L47, L172–L186, L198–L207, L209–L243 | https://github.com/OpenBMB/ToolBench/blob/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/toolbench/tooleval/eval_preference.py#L170-L243 | 默认评估器 `tooleval_gpt-3.5-turbo_default`；**L46 `--use_pass_rate` 默认 `'false'`**，L198–L207 仅在 `'true'` 且解析未抛异常时传入预设 `answer_statuss`，否则传 `[None, None]`。**Bug E（`PR #178`）**：L176–L179 首次插入仅初始化 `round_i`，第 2 轮 `i=1` 索引 `round_1` 触发 `KeyError('round_1')`，且 L181–L186 短路未标记 `round_i="complete"`。**Bug B**：L209 与 L232 `if i % 2 == 0 or i >= 0:` 恒真，`else` 分支不可达。 |
| `toolbench/tooleval/eval_pass_rate.py` L25–L47, L77–L91, L104–L132, L152–L175 | https://github.com/OpenBMB/ToolBench/blob/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/toolbench/tooleval/eval_pass_rate.py#L25-L175 | **Bug D**：`write_results` L34–L38（制表符 `\t` 分隔）平票随机标 `passed`/`failed`，与 L173 控制台 `pass_rate`（`failed <= passed` 计通过）口径不一致。L77–L91 传递 `has_been_solved`。L152–L165 累计票数并覆盖 `is_solved`/`task_solvable`。**Bug C（`#384`）**：L130–L131 与 L175 排除缺失 `test_ids` 出分母。 |

## 3. 上游与目标仓库先期公开披露（`parents`/`group`）

| 仓库与编号 | 链接 | 时间（UTC） | 状态 | 摘要 |
|---|---|---|---|---|
| `OpenBMB/ToolBench` Issue `#387` | https://github.com/OpenBMB/ToolBench/issues/387 | `2026-11-02T15:31:45Z` | `OPEN`（0 评论，无修复 PR） | 先期公开报告 `base.py` 未同步打乱 `answer_statuss`（Bug A）。 |
| `OpenBMB/ToolBench` Issue `#384` | https://github.com/OpenBMB/ToolBench/issues/384 | `2026-09-25T01:20:39Z` | `OPEN`（0 评论，无修复 PR） | 先期公开报告 `eval_pass_rate.py` 分母遗漏未作答查询（Bug C）。 |
| `OpenBMB/ToolBench` PR `#178` | https://github.com/OpenBMB/ToolBench/pull/178 | `2023-10-13T07:23:48Z` | `OPEN`（未合并） | `@realgump` 先期公开报告第 2 轮 `KeyError('round_1')` 及短路分支未标记 `complete` 的重复计数问题（Bug E）。 |
| **`stlin256/paper-broadside` PR `#344` / `PIR-2026-000191`** | https://github.com/stlin256/paper-broadside/pull/344 | 合并于 `2026-12-31T06:11:04Z` | **`MERGED`** | `@ledondev520`：`[新主张] ToolLLM · 缺失回答未计入 pass rate 分母`（正式登记为 **`PIR-2026-000191`**，`data/cases/community-dec31-review.json:213`，`E2`，`评测口径`，`upstream/main` `d77b775dc3eeb3617988e9bf4e5c6a0451c5bc3a`）。已确认目标仓库存在同论文投稿 PR `#344`（`PIR-2026-000191`），涉及缺失回答未计入通过率分母；经核对其正文与证据范围，未涉及本稿核心主张的答案与状态标签错位问题。 |

## 4. 附件来源与许可说明表

| 附件（相对路径） | 来源 | 用途 | 许可与公开范围 | 核验命令 |
|---|---|---|---|---|
| [`./repro_tooleval_bugs.py`](./repro_tooleval_bugs.py) | 原创 Python 3 纯标准库脚本，引用 `OpenBMB/ToolBench`（`Apache-2.0`） | 离线最小快照与 `17×7` `pinned_artifacts.csv` 校验；`--fetch` 抓取固定源码并运行隔离 AST 提取逻辑（Bugs A–E 含 `--use_pass_rate false` 反向对照，零 `assert`，兼容 `python3 -O`） | 原创脚本拟按 `MITNC-1.0 (No Claude)` 贡献；参考逻辑归属 `Apache-2.0` | 见第 5 节 |
| [`./pinned_artifacts.csv`](./pinned_artifacts.csv) | 原创结构化清单（`d56fdd89faf8`） | 记录 `17` 项关键代码定位、许可与缺陷标签（无完整源码转储） | 原创结构化数据（拟按 `CC BY 4.0` 贡献） | 见第 5 节 |
| [`./sources.md`](./sources.md) | 原创索引与简短中文概述 | 固定 URL、UTC 时间戳、许可边界、先期披露与复核命令 | 原创说明文档（拟按 `MITNC-1.0 (No Claude)` 贡献） | 见第 5 节 |

## 5. 独立复核命令

```bash
# 1. 离线最小快照校验（默认）与联网 AST 提取隔离复现（--fetch）；兼容 python3 -O
python3 ./evidence/repro_tooleval_bugs.py
python3 -O ./evidence/repro_tooleval_bugs.py
python3 ./evidence/repro_tooleval_bugs.py --fetch
python3 -O ./evidence/repro_tooleval_bugs.py --fetch

# 2. 校验 pinned_artifacts.csv（预期 17 行 × 7 列，拒绝 None 键、None 值与空字符串，不使用 assert）
python3 -c "import csv, sys; r=list(csv.DictReader(open('./evidence/pinned_artifacts.csv', encoding='utf-8', newline=''))); sys.exit('CSV CHECK FAILED') if len(r)!=17 or any(None in x or len(x)!=7 or any(v is None or v=='' for v in x.values()) for x in r) else print('CSV OK:', len(r))"

# 3. 直接查看固定 commit 的关键代码行
curl -sSL https://raw.githubusercontent.com/OpenBMB/ToolBench/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/toolbench/tooleval/evaluators/registered_cls/base.py | nl -ba | sed -n '78,95p'
curl -sSL https://raw.githubusercontent.com/OpenBMB/ToolBench/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/toolbench/tooleval/evaluators/registered_cls/rtl.py | nl -ba | sed -n '99,107p;131,154p;202,226p'
curl -sSL https://raw.githubusercontent.com/OpenBMB/ToolBench/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/toolbench/tooleval/eval_preference.py | nl -ba | sed -n '45,47p;172,186p;198,243p'
curl -sSL https://raw.githubusercontent.com/OpenBMB/ToolBench/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/toolbench/tooleval/eval_pass_rate.py | nl -ba | sed -n '25,47p;77,91p;104,132p;152,175p'
curl -sSL https://raw.githubusercontent.com/OpenBMB/ToolBench/d56fdd89faf8c91fa135090b212bb9057ee5cfc2/toolbench/tooleval/convert_to_answer_format.py | nl -ba | sed -n '182,192p'
```
