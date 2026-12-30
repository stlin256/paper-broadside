# 一手来源、附件出处与核验命令索引

所有在线核验均基于 `2026-12-30`（UTC）可公开访问的一手来源。论文 `arXiv:2505.11289v1/v2` 为 **`CC BY 4.0`**，代码仓库 `Farama-Foundation/Metaworld` 为 **`MIT License`**（`Copyright (c) 2019 Meta-World Team`）。本文件仅保留简短归属引文、中文概述与固定版本定位链接。

## 1. 论文（arXiv，`CC BY 4.0`）

| 标识 | 标题与版本 | 提交/修订时间（UTC） | 固定链接 | 许可 | 核验要点 |
|---|---|---|---|---|---|
| `arXiv:2505.11289v1` | *Meta-World+: An Improved, Standardized, RL Benchmark*（Reginald McLean 等 12 人；NeurIPS 2025 Datasets & Benchmarks） | `2025-05-16T14:24:03Z` | https://arxiv.org/abs/2505.11289v1 | `CC BY 4.0` | `v1` 晚于 `Metaworld` 原始 `ML25` 提交（`2025-04-22`）`24` 天。 |
| `arXiv:2505.11289v2` | 同上（最新 `v2`） | `2025-11-21T15:53:08Z` | https://arxiv.org/abs/2505.11289v2 <br> https://arxiv.org/html/2505.11289v2 | `CC BY 4.0` | §5.3 将 `MT25/ML25` 定位为 `MT10/ML10` 与 `MT50/ML45` 之间的中等规模基准（约节省 50% 计算成本）；Appendix B 仅列 25 个训练任务，未列 5 个测试任务；Appendix D Tables 3–10 **无** `ML25` 数值表；HTML 中 `ML25_V3`、`basketball`、`soccer` 均为 `0` 次出现；Figure 4(b)（`figs/ML_Tasks.png`）绘制了 `ML10` / `ML25` / `ML45` 曲线（纵轴仅标 `Success Rate`，未显式标 `Test`）。 |

## 2. 官方代码仓库（`Farama-Foundation/Metaworld`，`MIT License`）

| 固定提交 / 标签 | 日期（UTC） | 完整 40 位 SHA | 文件与行号 | 固定链接 | 核验要点 |
|---|---|---|---|---|---|
| `main` HEAD | `2026-12-28T11:58:13Z` | `cb49415fbe2a0fa44e51e20fbc8e22447764125d` | `LICENSE` L1–L3 | https://github.com/Farama-Foundation/Metaworld/blob/cb49415fbe2a0fa44e51e20fbc8e22447764125d/LICENSE | `MIT License`，`Copyright (c) 2019 Meta-World Team`。 |
| `main` HEAD | `2026-12-28T11:58:13Z` | `cb49415fbe2a0fa44e51e20fbc8e22447764125d` | `metaworld/env_dict.py` L352–L477 | https://github.com/Farama-Foundation/Metaworld/blob/cb49415fbe2a0fa44e51e20fbc8e22447764125d/metaworld/env_dict.py#L379-L414 | `ML10_V3`（L352–372）：`10/5`，无重叠；`ML25_V3`（L379–414）：`train` **L395** 与 `test` **L408** 均为 `"basketball-v3"`（`1/5 = 20.0%`）；`ML45_V3`（L422–477）：`45/5`，无重叠；`MT25_V3` 亦含 `"basketball-v3"`。 |
| `main` HEAD | `2026-12-28T11:58:13Z` | `cb49415fbe2a0fa44e51e20fbc8e22447764125d` | `metaworld/__init__.py` L328–L338, L373–L381 | https://github.com/Farama-Foundation/Metaworld/blob/cb49415fbe2a0fa44e51e20fbc8e22447764125d/metaworld/__init__.py#L373-L382 | `ML25` 加载 `_env_dict.ML25_V3["train"]`/`["test"]`（L330 注释误写 `"The ML10 benchmark."`）；`CustomML` 显式校验训练与测试任务必须不相交，重叠时抛出 `ValueError`。 |
| `main` HEAD | `2026-12-28T11:58:13Z` | `cb49415fbe2a0fa44e51e20fbc8e22447764125d` | `README.md` L55–L56 | https://github.com/Farama-Foundation/Metaworld/blob/cb49415fbe2a0fa44e51e20fbc8e22447764125d/README.md#L55-L56 | 说明 `ML10`/`ML25`/`ML45` 测试对**新任务**（new tasks）的少样本适应，分别包含 `10`/`25`/`45` 个训练任务与各 `5` 个测试任务。 |
| `main` HEAD | `2026-12-28T11:58:13Z` | `cb49415fbe2a0fa44e51e20fbc8e22447764125d` | `tests/metaworld/test_gym_make.py` L158 | https://github.com/Farama-Foundation/Metaworld/blob/cb49415fbe2a0fa44e51e20fbc8e22447764125d/tests/metaworld/test_gym_make.py#L158-L164 | 仅参数化测试 `ML10_V3` 与 `ML45_V3`，未覆盖 `ML25_V3`。 |
| Tag `v3.1.2` | `2026-11-30T18:01:56Z` | `b9839f6210b68c38feb2ad92df33f8fd7c38d689` | `metaworld/env_dict.py` L363–L398 | https://github.com/Farama-Foundation/Metaworld/blob/b9839f6210b68c38feb2ad92df33f8fd7c38d689/metaworld/env_dict.py#L363-L398 | `"basketball-v3"` 同时出现在 `train` **L379** 与 `test` **L392**（与 `HEAD` 任务列表逐项相同）。 |
| 原始 `ML25` 提交 | `2025-04-22T16:57:59Z` | `cc3464c0d1371ff9326ebde091f971ca44755de3` | `metaworld/env_dict.py` L363–L398 | https://github.com/Farama-Foundation/Metaworld/blob/cc3464c0d1371ff9326ebde091f971ca44755de3/metaworld/env_dict.py#L363-L398 | 早于 `arXiv:2505.11289v1`（`2025-05-16`）`24` 天；`"basketball-v3"` 同时位于 `train` **L379** 与 `test` **L392**。 |

## 3. 上游公开披露（`parents`/`group` 去重参考）

| 类型 | 链接 | 时间（UTC） | 状态 | 摘要 |
|---|---|---|---|---|
| Issue `#647` | https://github.com/Farama-Foundation/Metaworld/issues/647 | `2026-12-24T16:09:59Z` | `OPEN`（0 评论） | 公开报告 `ML25_V3` 训练/测试任务重叠。 |
| PR `#668` | https://github.com/Farama-Foundation/Metaworld/pull/668 | `2026-12-26T23:31:40Z`（更新 `2026-12-27T20:56:44Z`） | `OPEN`（未合并） | 作者 `@Guntas07`；diff（https://github.com/Farama-Foundation/Metaworld/pull/668.diff ）将 `ML25_V3` 测试集 `"basketball-v3"` 替换为 `"soccer-v3"`，并新增 `test_ml_held_out_tasks` 检查 `ML10_V3`/`ML25_V3`/`ML45_V3` 键值不相交。 |

## 4. 附件来源与许可说明表

| 附件（相对路径） | 来源 | 用途 | 许可与公开范围 | 核验命令 |
|---|---|---|---|---|
| [`./check_ml25_overlap.py`](./check_ml25_overlap.py) | 原创 Python 3 纯标准库脚本，内嵌任务名列表取自 `Farama-Foundation/Metaworld`（`cb49415fbe2a...`） | 默认离线校验**内部快照一致性**并逐行比对 `split_manifest.csv`；`--fetch` 额外抓取并 AST 解析 3 个固定 commit 核对实时一致性（零 `assert`，兼容 `python3 -O`） | 脚本原创部分拟按 `MITNC-1.0 (No Claude)` 贡献；内嵌任务名列表归属 `Farama-Foundation/Metaworld`（`MIT License`） | `python3 ./evidence/check_ml25_overlap.py`（及 `-O` / `--fetch`） |
| [`./split_manifest.csv`](./split_manifest.csv) | 由 live `metaworld/env_dict.py`（`cb49415fbe2a...`）经 Python `ast` 程序化生成 | 列出 `ML10_V3`（10+5）、`ML25_V3`（25+5）、`ML45_V3`（45+5）共 `95` 条任务项、精确行号与重叠标记 | 原创结构化整理（拟按 `CC BY 4.0` 贡献）；上游任务定义归属 `MIT License` | 见第 5 节 |
| [`./sources.md`](./sources.md) | 原创索引与简短中文概述 | 固定论文/仓库/Issue/PR 版本 URL、UTC 时间戳、许可边界与复核命令 | 原创说明文档（拟按 `MITNC-1.0 (No Claude)` 贡献） | 见第 5 节 |

## 5. 独立复核命令

```bash
# 1. 离线内部快照一致性校验（默认）与联网比对 3 个固定 commit（--fetch）；兼容 python3 -O
python3 ./evidence/check_ml25_overlap.py
python3 -O ./evidence/check_ml25_overlap.py
python3 ./evidence/check_ml25_overlap.py --fetch
python3 -O ./evidence/check_ml25_overlap.py --fetch

# 2. 校验 split_manifest.csv（预期 95 行 × 8 列，拒绝 None 键、None 值与空字符串，不使用 assert）
python3 -c "import csv, sys; r=list(csv.DictReader(open('./evidence/split_manifest.csv', encoding='utf-8', newline=''))); sys.exit('CSV CHECK FAILED') if len(r)!=95 or any(None in x or len(x)!=8 or any(v is None or v=='' for v in x.values()) for x in r) else print('CSV OK:', len(r))"

# 3. 直接查看 HEAD 行号（L395 vs L408）与 CustomML 校验
curl -sSL https://raw.githubusercontent.com/Farama-Foundation/Metaworld/cb49415fbe2a0fa44e51e20fbc8e22447764125d/metaworld/env_dict.py | nl -ba | sed -n '393,413p'
curl -sSL https://raw.githubusercontent.com/Farama-Foundation/Metaworld/cb49415fbe2a0fa44e51e20fbc8e22447764125d/metaworld/__init__.py | nl -ba | sed -n '373,382p'

# 4. 核验 arXiv 最新版本与许可（v1/v2 均为 CC BY 4.0）
curl -sSL 'https://export.arxiv.org/api/query?id_list=2505.11289' | grep -E '<id>|<updated>'
curl -sSL 'https://arxiv.org/abs/2505.11289v2' | grep -oE 'creativecommons\.org/licenses/[^"'\'']+' | sort -u
```
