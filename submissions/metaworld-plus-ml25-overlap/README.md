# 新主张 · https://arxiv.org/abs/2505.11289

## 一句话标题

Meta-World+ ML25_V3 训练与测试任务类型重叠（占 1/5）

## 一分钟读懂

Meta-World+ 是机器人强化学习基准，其元学习划分用于考察算法对新任务的少样本适应能力。核查官方代码发现，ML25_V3 的 25 个训练任务类型与 5 个测试任务类型均包含 basketball-v3，占测试任务类型的 1/5（20%）。同期 ML10 和 ML45 均无此重叠。该现象可通过静态代码复核，具体任务实例及实验得分受到的影响尚未确定。

## 原说法

仓库 README 第 56 行说明 ML10、ML25、ML45 用于测试对新任务类型的少样本适应，分别含 10、25、45 个训练任务类型及各 5 个测试任务类型；metaworld/__init__.py 第 373–381 行的 CustomML 类明确禁止训练集与测试集任务重合（重叠即抛 ValueError）。

## 动手核对

打开固定提交 cb49415fbe2a 的 metaworld/env_dict.py，查看 ML25_V3（L379–L414）：对比 train_env_names L395 与 test_env_names L408 的字符串。也可运行 python3 evidence/check_ml25_overlap.py（离线仅查内部快照一致性）或加 --fetch 联网核对 3 个固定版本。

## 核对结果

静态核查与 AST 计算（非仿真）：ML25_V3 的 train（L395）与 test（L408）均含 "basketball-v3"，占测试任务类型的 1/5（20.0%）。对照：ML10_V3（10/5）与 ML45_V3（45/5）均无重叠。自 2025-04-22 原始 ML25 提交、v3.1.2 至 HEAD 均存在。

## 证据边界

论文 Appendix D 未列 ML25 数值结果表，Figure 4(b) 展示相关曲线。尚未确认该图实验实际使用的代码快照，也未重跑 MAML，因此无法判断具体测试实例是否重复或得分受到何种影响。上游 Issue #647 已披露该问题，PR #668 已提出修复方案。

## 来源定位

https://github.com/Farama-Foundation/Metaworld/blob/cb49415fbe2a0fa44e51e20fbc8e22447764125d/metaworld/env_dict.py#L379-L414 L395（train）与 L408（test）；同仓 __init__.py L373–381、README.md L56、Issue #647、PR #668；论文 arXiv:2505.11289v2（2025-11-21，CC BY 4.0）§5.3、Appendix B/D、Figure 4(b)。

## 调查记录

> **先期披露与定性说明**：本投稿整理并独立复核了上游 Issue [`#647`](https://github.com/Farama-Foundation/Metaworld/issues/647) 已公开披露的问题，补充历史版本追溯、对照划分核验及论文证据边界分析，**不主张首次发现**。训练集与测试集出现相同的任务类型，会削弱对未见任务类型适应能力的考察；具体任务实例是否重复，仍需进一步核验。本稿为待人工复核草稿，**未分配**任何 `PIR` / `EVID` / `EVT` 编号，亦**不**构成学术不端指控或动机推断。

### 一、基本信息与许可边界

| 项目 | 信息 |
|---|---|
| 论文 | *Meta-World+: An Improved, Standardized, RL Benchmark*（Reginald McLean 等 12 人；NeurIPS 2025 Datasets & Benchmarks）<br>• `arXiv:2505.11289v1`：`2025-05-16T14:24:03Z`（许可：**`CC BY 4.0`**）<br>• `arXiv:2505.11289v2`：`2025-11-21T15:53:08Z`（最新；许可：**`CC BY 4.0`**） |
| 官方代码仓库 | `Farama-Foundation/Metaworld`（许可：**`MIT License`**，`Copyright (c) 2019 Meta-World Team`）<br>• `main` HEAD：`cb49415fbe2a0fa44e51e20fbc8e22447764125d`（`2026-12-28T11:58:13Z`）<br>• Tag `v3.1.2`：`b9839f6210b68c38feb2ad92df33f8fd7c38d689`（`2026-11-30T18:01:56Z`）<br>• 原始 `ML25` 提交：`cc3464c0d1371ff9326ebde091f971ca44755de3`（`2025-04-22T16:57:59Z`） |
| 上游公开披露 | Issue [`#647`](https://github.com/Farama-Foundation/Metaworld/issues/647)（`OPEN`，`2026-12-24T16:09:59Z`，0 评论）；PR [`#668`](https://github.com/Farama-Foundation/Metaworld/pull/668)（`OPEN` 未合并，`2026-12-26T23:31:40Z`） |
| 目标仓库查重 | `stlin256/paper-broadside` @ `1f0362b1ec18595731ae3803dafb79ecf387739f`（共 `244` PR、`5` Issue）：`2505.11289`、`ML25`、`basketball-v3` 均 **`0` 命中**（已合并 `PR #202` 仅涉及 `arXiv:1910.10897v2` 的 `drawer-close` 成功阈值，与本稿无关） |
| 关联证据附件 | [`./evidence/check_ml25_overlap.py`](./evidence/check_ml25_overlap.py)、[`./evidence/split_manifest.csv`](./evidence/split_manifest.csv)、[`./evidence/sources.md`](./evidence/sources.md) |

### 二、核心代码核查（`cb49415fbe2a`）

| 划分 | `env_dict.py` 行号范围 | `train`（去重） | `test`（去重） | 重叠任务类型 | 占测试任务类型比例 |
|---|---|---:|---:|---|---:|
| `ML10_V3` | `L352–L372` | `10`（`10`） | `5`（`5`） | 无（`[]`） | `0.0%`（`0/5`） |
| **`ML25_V3`** | **`L379–L414`** | **`25`（`25`）** | **`5`（`5`）** | **`basketball-v3`（`L395` & `L408`）** | **`20.0%`（`1/5`）** |
| `ML45_V3` | `L422–L477` | `45`（`45`） | `5`（`5`） | 无（`[]`） | `0.0%`（`0/5`） |

- **内部契约与覆盖缺口**：
  - `metaworld/env_dict.py`：`MT25_V3` 亦包含 `"basketball-v3"`（与 `ML25_V3` 训练列表一致）；`"soccer-v3"` 未出现在 `ML25_V3` 的训练或测试列表中。
  - `metaworld/__init__.py` L328–L338：`ML25` 类直接读取 `_env_dict.ML25_V3["train"]` 与 `["test"]`（不经过不相交校验；另见 L330 文档字符串误留 `"The ML10 benchmark."` 的微小复制痕迹，仅作背景附注）。
  - `metaworld/__init__.py` L373–L381：`CustomML` 类显式执行 `set(train_envs).intersection(set(test_envs))`，一旦非空即抛出 `ValueError("The test tasks cannot contain any of the train tasks.")`。
  - `README.md` L55–L56：写明 `ML10`、`ML25`、`ML45` 均用于测试对新任务类型（new tasks）的少样本适应，分别含 `10`、`25`、`45` 个训练任务类型与各 `5` 个测试任务类型。
  - `tests/metaworld/test_gym_make.py` L158：仅对 `("ML10", ML10_V3)` 与 `("ML45", ML45_V3)` 进行参数化测试，**未覆盖** `ML25_V3`。
  - 训练集与测试集出现相同的任务类型，会削弱对未见任务类型适应能力的考察；具体任务实例是否重复，仍需进一步核验。

### 三、与论文 `arXiv:2505.11289v2` 的准确关系

- **§5.3**：将 `MT25/ML25` 定位为 `MT10/ML10` 与 `MT50/ML45` 之间的中等规模基准（约减少 50% 计算成本）。
- **Appendix B**：仅描述如何从 `MT50` 结果选出 `25` 个训练任务（`12` 个已解 + `13` 个未解），**未列出** `ML25` 的 `5` 个测试任务。
- **Appendix D（Tables 3–10）**：仅列出 `MT10`、`MT50`、`ML10`、`ML45`，**没有 `ML25` 的数值结果表**。HTML 全文中 `ML25_V3`、`basketball`、`soccer` 均为 `0` 次出现。
- **Figure 4(b)（`figs/ML_Tasks.png`）**：该图绘制了 `MAML` 在 `ML10`、`ML25`、`ML45` 上的曲线；§5.3 称不同任务集规模下表现近似。*精确限定*：Figure 4(b) 纵轴仅印 `Success Rate`（未显式标注 `"Test"`），尽管 `ML10`/`ML45` 末段高度与 Appendix D 的 MAML 测试结果相近。
- **论文实验与公开代码快照的边界**：公开代码在论文投稿前已包含该重叠，但尚未获得 Figure 4(b) 对应实验的确切代码快照、运行配置或原始日志，故无法确认论文实验实际采用了该重叠划分。

### 四、历史时间线与上游公开披露（`parents`/`group`）

1. **`2025-04-22T16:57:59Z`**（commit `cc3464c0d1371ff9326ebde091f971ca44755de3`）：首次合入 `ML25_V3`，`"basketball-v3"` 已同时位于 `train`（L379）与 `test`（L392）——早于 `arXiv:2505.11289v1` 发布 `24` 天。
2. **`2025-05-16T14:24:03Z`**：提交 `arXiv:2505.11289v1`（`CC BY 4.0`）。
3. **`2025-11-21T15:53:08Z`**：修订 `arXiv:2505.11289v2`（`CC BY 4.0`）。
4. **`2026-11-30T18:01:56Z`**（tag `v3.1.2`，commit `b9839f6210b68c38feb2ad92df33f8fd7c38d689`）：`"basketball-v3"` 仍同时位于 `train`（L379）与 `test`（L392）。
5. **`2026-12-24T16:09:59Z`**：上游 Issue [`#647`](https://github.com/Farama-Foundation/Metaworld/issues/647) 公开指出该重叠（`OPEN`，0 评论）。
6. **`2026-12-26T23:31:40Z`**：上游 PR [`#668`](https://github.com/Farama-Foundation/Metaworld/pull/668)（`@Guntas07`，`OPEN` 未合并，更新于 `2026-12-27T20:56:44Z`）提议将 `ML25_V3` 测试集 `"basketball-v3"` 替换为 `"soccer-v3"`，并新增 `test_ml_held_out_tasks` 检验 `ML10_V3`/`ML25_V3`/`ML45_V3` 键值不相交。*历史可比性提示*：若后续修改测试任务类型组成，新旧 `ML25` 历史成绩将不直接可比。
7. **`2026-12-28T11:58:13Z`**（HEAD `cb49415fbe2a0fa44e51e20fbc8e22447764125d`）：`"basketball-v3"` 仍同时位于 `train`（L395）与 `test`（L408）。

### 五、可能解释、已核实项与核查缺口

- **可能解释**：一种可能解释是划分构造时遗漏了互斥检查。现有测试文件未覆盖 `ML25_V3`，具体成因尚待维护者确认。
- **已直接核实**：`arXiv:2505.11289v1/v2` 提交时间与 `CC BY 4.0` 许可；HTML 全文关键词检索与 §5.3/Appendix B/D/Figure 4(b) 核查；`cb49415fbe2a`、`b9839f6210`（`v3.1.2`）与 `cc3464c0d1` 三个固定 commit 下 `env_dict.py` 的 AST 逐项一致性；`__init__.py`、`README.md`、`test_gym_make.py`、`LICENSE` 及 PR `#668` diff；本地运行 `check_ml25_overlap.py`（普通与 `-O` 模式、离线与 `--fetch` 模式均退出 `0`）。
- **未执行 / 核查缺口**：本环境未安装 `numpy` 与 `mujoco`，故未执行 `gym.make` 或 `metaworld.ML25()` 运行时导入；未核验 `basketball-v3` 在训练与测试时的具体任务实例（目标/物体位置采样）是否重复；未获得 Figure 4(b) 对应实验的精确代码快照/配置/原始日志；未重跑 MAML，得分影响未量化；未使用 `pdftotext` 提取 PDF 全文（仅核验 HTML 正文与 `figs/ML_Tasks.png` 图像）。

### 六、确定性复核输出（`./evidence/check_ml25_overlap.py`）

离线默认执行命令：`python3 ./evidence/check_ml25_overlap.py`（纯 Python 3 标准库，零 `assert` 语句，兼容 `python3 -O`，退出码 `0`）。**注意**：默认离线模式仅核验**内部快照与 `split_manifest.csv` 的一致性**；加 `--fetch` 会额外联网抓取并 AST 解析 `HEAD`、`v3.1.2` 与 `cc3464c0d1` 三个固定 commit 并逐行核对 `split_manifest.csv`（已验证普通与 `-O` 模式下均退出 `0`）。

```text
=== OFFLINE Snapshot Check (internal consistency only; use --fetch for live GitHub) ===
- ML10_V3: train=10 (uniq=10) | test=5 (uniq=5) | overlap=[] (0/5 = 0.0% of test task types)
- ML25_V3: train=25 (uniq=25) | test=5 (uniq=5) | overlap=['basketball-v3'] (1/5 = 20.0% of test task types)
- ML45_V3: train=45 (uniq=45) | test=5 (uniq=5) | overlap=[] (0/5 = 0.0% of test task types)
- Total task entries across ML10_V3/ML25_V3/ML45_V3: 95
- soccer-v3 present in ML25_V3 train or test: False
- split_manifest.csv check: 95 rows x 8 cols, 0 empty/None fields, matched embedded snapshot.

ALL CHECKS PASSED.
```

### 七、附件来源与许可说明表

| 附件（相对路径） | 来源 | 用途 | 许可与公开范围 | 核验命令 |
|---|---|---|---|---|
| [`./evidence/check_ml25_overlap.py`](./evidence/check_ml25_overlap.py) | 原创 Python 3 脚本，内嵌任务名取自 `Farama-Foundation/Metaworld`（`cb49415fbe2a...`） | 离线内部快照一致性校验、`split_manifest.csv` 逐行比对及 `--fetch` 联网核对 3 个固定 commit（无 `assert`） | 原创脚本拟按 `MITNC-1.0 (No Claude)` 贡献；内嵌任务名列表归属 `MIT License` | `python3 ./evidence/check_ml25_overlap.py`（及 `-O` / `--fetch`） |
| [`./evidence/split_manifest.csv`](./evidence/split_manifest.csv) | 由 live `env_dict.py`（`cb49415fbe2a...`）经 AST 程序化生成 | 记录 `ML10_V3`/`ML25_V3`/`ML45_V3` 共 `95` 条任务项、精确行号与重叠标记 | 原创结构化数据（拟按 `CC BY 4.0` 贡献）；上游定义归属 `MIT License` | 见 `./evidence/sources.md` 第 5 节 |
| [`./evidence/sources.md`](./evidence/sources.md) | 原创索引与简短中文概述 | 固定论文/仓库/Issue/PR 版本 URL、UTC 时间戳、许可边界与复核命令 | 原创说明文档（拟按 `MITNC-1.0 (No Claude)` 贡献） | 见 `./evidence/sources.md` 第 5 节 |

### 八、AI 参与披露、共享依赖与利益冲突声明

- **多阶段 AI 辅助与复核披露**：
  - **Multi-agent Gemini Helium XHigh workflow**：`embodied-scout` 在 `stlin256/paper-broadside` 查重并筛选出 `Meta-World+ ML25_V3`；`verifier-embodied` 独立联网核验 `arXiv:2505.11289v2`（含 Figure 4(b) 图像检查）、`Metaworld` 三个固定 commit、Issue `#647` 与 PR `#668`；`author` 程序化生成 `split_manifest.csv`，编写并加固 `check_ml25_overlap.py`，撰写本稿件与 `sources.md`。
  - **GPT/Codex 预审复核**：审查任务类型与具体实例的证据边界、论文实验代码快照的可追溯性、先期公开披露及复核脚本的健壮性，并提出修改建议（二轮复审通过）。多次 AI 审查不等同于独立实验复现。
- **局限与共享依赖**：本稿仅完成静态代码与元数据核查，未运行仿真或训练；本发现与上游已公开的 Issue `#647`（`2026-12-24`）及未合并 PR `#668`（`2026-12-26`）指向同一事实，请维护者按 `parents`/`group` 标注该先期公开披露，不应重复计为独立发现。提交前已在 `stlin256/paper-broadside`（`1f0362b`，`244` 条 PR、`5` 条 Issue）完成实时查重（`0` 命中），操作者已亲自核对全文、附件、GenUI 卡片交互及复制证据卡并确认同意公开。
- **利益冲突披露**：无已知利益冲突（操作者提交前已本人确认）。

### 九、结案与更新条件

若上游合并 PR `#668` 或其他修复提交使 `ML25_V3` 训练集与测试集不相交，或发布说明解释该重复设计及对应修订版本，应据此更新本记录（既有历史版本 `cc3464c0d1` 至 `v3.1.2` 中的重叠仅作为历史版本差异保留）。若后续有独立研究在修复后的不相交 `ML25` 划分上复现 `MAML` 并公布对照结果，亦应补充登记。
