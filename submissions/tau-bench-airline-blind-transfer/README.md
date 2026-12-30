# τ-bench 的 τ-airline 评测中，首轮忽略用户直接调用转人工在未改动的官方环境上得 19/50（38.00%）

在 [sierra-research/tau-bench](https://github.com/sierra-research/tau-bench/tree/59a200c6d575d595120f1cb70fea53cef0632f6b) 的 τ-airline（50 题）未改动官方环境中，一条不调用语言模型、不读取用户消息的常量规则——在第一轮直接执行 `transfer_to_human_agents(summary="")`——即可立即结束回合，并在 **19 / 50 题（38.00%）** 上获得满分 `reward = 1.0`。由于该规则完全确定，其对任意 $k \ge 1$ 的一致性指标均为 **$\text{pass}^k = 38.00\%$**。

作为量级参照，原论文 [arXiv:2406.12045v1](https://arxiv.org/pdf/2406.12045v1#page=7) 表 2 报告的 12 个模型在 τ-airline 上的 $\text{pass}^1$ 介于 10.8% 至 35.2%（最高为 `gpt-4o` 的 35.2%），均低于 38.00%；仓库 [README 榜单](https://github.com/sierra-research/tau-bench/blob/59a200c6d575d595120f1cb70fea53cef0632f6b/README.md#L13-L23)后续补充的 6 组策略在 $\text{pass}^2$、$\text{pass}^3$、$\text{pass}^4$ 上也全部低于 38.00%。因此，τ-airline 的汇总分数与 $\text{pass}^k$ 不能单独区分“遵循政策完成交互”与“未修改数据库即退出回合”。

## 论文与公开榜单说了什么

本次核查对象为 Shunyu Yao、Noah Shinn、Pedram Razavi 与 Karthik Narasimhan 的 *$\tau$-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains*，主要依据 [arXiv:2406.12045v1](https://arxiv.org/abs/2406.12045v1)（2024-06-17，[PDF](https://arxiv.org/pdf/2406.12045v1)）及官方代码仓库固定提交 [`59a200c6`](https://github.com/sierra-research/tau-bench/tree/59a200c6d575d595120f1cb70fea53cef0632f6b)。该论文亦在 ICLR 2025 发表（OpenReview `roNSXZpUDN`），因核查时 OpenReview 接口触发人机校验，本文仅直接核对 arXiv v1 与 GitHub 仓库，未下载核对 OpenReview 终稿 PDF。

- **评分定义**（[第 4 页 §3 *Reward*](https://arxiv.org/pdf/2406.12045v1#page=4)）：单回合奖励定义为 $r = r_{\text{action}} \times r_{\text{output}} \in \{0, 1\}$，分别检查（1）回合结束时的数据库状态是否与参考轨迹产生的唯一目标数据库一致，（2）智能体回复中是否包含全部必需信息子串。作者在同段指出，$r = 1$ 对完全合规则的回合可能是“必要但不充分条件”（例如跳过用户确认直接发起退货），但同时强调该规则评分快速、忠实且对现有模型具有显著挑战性。
- **一致性指标与任务规模**（[第 5 页 §3 与表 1](https://arxiv.org/pdf/2406.12045v1#page=5)）：$\text{pass}^k = \mathbb{E}_{\text{task}}\left[\binom{c}{k}/\binom{n}{k}\right]$ 衡量同一任务独立运行 $k$ 次全部成功的概率；τ-retail 含 115 题，τ-airline 含 50 题。
- **主结果**（[第 7 页 §5.1 表 2](https://arxiv.org/pdf/2406.12045v1#page=7)）：在 τ-airline 上，`gpt-4o` 的 $\text{pass}^1$ 为 **35.2%**，`claude-3-opus` 为 34.7%，`gpt-4-32k` 为 33.0%，`gpt-4-turbo` 为 32.4%，`mixtral-8x22b` 为 31.6%，其余 7 个模型在 10.8%–27.6% 之间。正文据此指出 τ-airline 更具挑战性，连 `gpt-4o` 也仅解决 35.2% 的任务。
- **官方仓库榜单**（[README 第 13–23 行](https://github.com/sierra-research/tau-bench/blob/59a200c6d575d595120f1cb70fea53cef0632f6b/README.md#L13-L23)）：后续更新的 `TC (claude-3-5-sonnet-20241022)` 在 τ-airline 的 $\text{pass}^1$ 至 $\text{pass}^4$ 为 **0.460 / 0.326 / 0.263 / 0.225**，`TC (gpt-4o)` 为 **0.420 / 0.273 / 0.220 / 0.200**，其余 4 组策略的 $\text{pass}^1$ 为 0.225–0.365、$\text{pass}^4$ 为 0.100–0.160。

## 为什么首轮调用转人工能直接得分

核对固定提交 [`59a200c6`](https://github.com/sierra-research/tau-bench/tree/59a200c6d575d595120f1cb70fea53cef0632f6b) 的公开实现，可以定位到三个环节的叠加：

1. **终止工具不修改数据库且跳过用户模拟。** [MockAirlineDomainEnv](https://github.com/sierra-research/tau-bench/blob/59a200c6d575d595120f1cb70fea53cef0632f6b/tau_bench/envs/airline/env.py#L37) 将 `self.terminate_tools` 设为 `["transfer_to_human_agents"]`。[TransferToHumanAgents.invoke](https://github.com/sierra-research/tau-bench/blob/59a200c6d575d595120f1cb70fea53cef0632f6b/tau_bench/envs/airline/tools/transfer_to_human_agents.py#L8-L13) 只返回字符串 `"Transfer successful"`，不改写 `data`（[论文附录 B.1 表 4](https://arxiv.org/pdf/2406.12045v1#page=13)亦将其列为 Non-DB API）。在 [Env.step](https://github.com/sierra-research/tau-bench/blob/59a200c6d575d595120f1cb70fea53cef0632f6b/tau_bench/envs/base.py#L90-L119) 中，调用 `terminate_tools` 会直接置 `done = True` 并进入 `calculate_reward()`，全程不调用 `self.user.step()`。
2. **评分器只比对终态数据库哈希，不核查工具轨迹或是否允许转人工。** [Env.calculate_reward](https://github.com/sierra-research/tau-bench/blob/59a200c6d575d595120f1cb70fea53cef0632f6b/tau_bench/envs/base.py#L124-L164) 先计算智能体终态数据库哈希 `data_hash`，再重新加载初始数据库，回放 `self.task.actions` 中不属于 `self.terminate_tools` 的动作得到 `gt_data_hash`，判定 `r_actions = (data_hash == gt_data_hash)`；随后仅在 `len(self.task.outputs) > 0` 时检查回复子串。
3. **τ-airline 有 19/50 题的参考轨迹既不改变数据库哈希、也不要求文本输出。** 逐题在未改动环境上运行 `Action(name="transfer_to_human_agents", kwargs={"summary": ""})` 并按参考标注分类，50 题结构如下（逐题明细见 [airline_tasks.csv](evidence/airline_tasks.csv)）：

| 任务类别（按参考 `actions` 与 `outputs`） | 题数 | 占 50 题比例 | 首轮盲目转人工 `reward` | 对应题号 |
| --- | ---: | ---: | :---: | --- |
| 不改库、无 `outputs`：参考 `actions` 为空 | 7 | 14.0% | **1.0** | 12, 15, 17, 18, 21, 24, 49 |
| 不改库、无 `outputs`：仅含只读查询 | 8 | 16.0% | **1.0** | 29, 37, 39, 40, 41, 42, 47, 48 |
| 不改库、无 `outputs`：含 `transfer_to_human_agents` | 4 | 8.0% | **1.0** | 13, 35, 36, 38 |
| **上述三类合计（首轮盲目转人工通过）** | **19** | **38.0%** | **1.0** | 共 19 题 |
| 不改库、有 `outputs`（`["4"]`） | 1 | 2.0% | 0.0 | 44 |
| 修改数据库、无 `outputs` | 27 | 54.0% | 0.0 | 其余 27 题 |
| 修改数据库、有 `outputs` | 3 | 6.0% | 0.0 | 2, 8, 9 |

对照论文发表前 11 天的[初始提交 `6f4b7180`](https://github.com/sierra-research/tau-bench/tree/6f4b7180)（2024-06-06）中的 `tau_bench/envs/airline/__init__.py`、`tasks.py` 与 `base.py`，`self.terminate_tools` 同样为 `["transfer_to_human_agents"]`，`calculate_reward` 采用相同的数据库哈希与输出检查逻辑，且全部 50 道 τ-airline 题目的 `actions` 与 `outputs` 与 `59a200c6` 的 `tasks_test.py` **逐条一致（0 处差异）**。

## 未改动官方环境实测与对照

用 [reproduce.py](evidence/reproduce.py) 直接实例化上游未改动的 `MockAirlineDomainEnv` 与 `MockRetailDomainEnv`，仅替换 `load_user` 为零 API 调用的空桩 `NoOpUser`（若调用 `step()` 会抛出异常，以验证用户模拟器从未被调用）。每题重置后执行单步 `Action(name="transfer_to_human_agents", kwargs={"summary": ""})`，记录官方 `step()` 返回的 `done` 与 `reward`（汇总见 [summary.json](evidence/summary.json)）：

| 域 / 参照对象 | 题数 | $\text{pass}^1$ | $\text{pass}^2$ | $\text{pass}^3$ | $\text{pass}^4$ | $\text{pass}^8$ | 来源 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **τ-airline · 首轮盲目转人工（本次实测）** | 50 | **38.00%** | **38.00%** | **38.00%** | **38.00%** | **38.00%** | [reproduce.py](evidence/reproduce.py) |
| τ-airline · 论文表 2 最高（`gpt-4o`） | 50 | 35.2% | — | — | — | — | [arXiv:2406.12045v1 p. 7](https://arxiv.org/pdf/2406.12045v1#page=7) |
| τ-airline · 论文表 2 其余 11 个模型 | 50 | 10.8%–34.7% | — | — | — | — | [arXiv:2406.12045v1 p. 7](https://arxiv.org/pdf/2406.12045v1#page=7) |
| τ-airline · 公开存档 `gpt-4o-airline.json`（4 次/题） | 50 | 42.00% | 27.33% | 22.00% | 20.00% | — | 官方存档复算 |
| τ-airline · 公开存档 `sonnet-35-new-airline.json`（8 次/题） | 50 | 46.00% | 32.57% | 26.25% | 22.43% | 16.00% | 官方存档复算 |
| τ-retail · 首轮盲目转人工（对照实测） | 115 | 6.09% | 6.09% | 6.09% | 6.09% | 6.09% | [reproduce.py](evidence/reproduce.py) |

上表列出论文表 2 与官方榜单的数值，仅用于说明 38.00% 在该基准尺度下的量级，不代表原论文模型使用了该规则，也不用于改写模型排名。对照可见，该现象在 τ-retail 上仅影响 **7 / 115 题（6.09%**，题号 `10, 12, 25, 50, 57, 65, 106`），而在 τ-airline 上占到 38.00%，使无交互的确定性退化策略在多轮一致性 $\text{pass}^k$（$k \ge 2$）上大幅超过所有榜单模型。

注：从 `sonnet-35-new-airline.json`（8 次试验/题）按 [tau_bench/run.py](https://github.com/sierra-research/tau-bench/blob/59a200c6d575d595120f1cb70fea53cef0632f6b/tau_bench/run.py#L180-L203) 公式精确复算的 $\text{pass}^4$ 为 `0.224286`（四舍五入至三位小数为 `0.224`），与 README 表格印出的 `0.225` 存在 `0.0007` 差异，其余 $\text{pass}^1$–$\text{pass}^3$ 及 `gpt-4o-airline.json` 全部四项与 README 一致。

## 公开历史轨迹中的实际得分构成

为检查无写库评分口径对真实语言模型轨迹的影响，[reproduce.py](evidence/reproduce.py) 对仓库公开的两份 τ-airline 历史轨迹存档（[`gpt-4o-airline.json`](https://github.com/sierra-research/tau-bench/blob/59a200c6d575d595120f1cb70fea53cef0632f6b/historical_trajectories/gpt-4o-airline.json) 与 [`sonnet-35-new-airline.json`](https://github.com/sierra-research/tau-bench/blob/59a200c6d575d595120f1cb70fea53cef0632f6b/historical_trajectories/sonnet-35-new-airline.json)）进行了核查。先验证两份存档内嵌的 `info.task.actions` 与 `outputs` 均与 `tasks_test.py` 完全一致（0 处差异），再将全部通过试验按上述 19 题与其余 31 题拆分：

| 公开轨迹存档 | 总通过试验 | 19 道不改库题通过（通过率 / 占总通过比） | 其余 31 题通过（通过率） | 19 题通过中：0 次工具调用 | 19 题通过中：调写库工具报错返回 `Error:` | 19 题通过中：参考无转人工但调用了转人工 | 19 题通过中：参考含转人工但未调用转人工 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `gpt-4o-airline.json`（200 次） | 84 | **55**（72.37% / **65.48%**） | 29（23.39%） | 4 | 4 | 26 | 8 |
| `sonnet-35-new-airline.json`（400 次） | 184 | **105**（69.08% / **57.07%**） | 79（31.85%） | 1 | 6 | 67 | 7 |

逐条抽查其中若干通过试验（`reward = 1.0`）的原始对话与工具返回，可见终态哈希一致确实放行了未完成核验、误判资格或写库调用报错后退出的回合：

- **`gpt-4o-airline.json` Task 37 Trial 1**（参考动作 `["get_user_details"]`）：用户自称 Gold 会员索赔，但公开数据库 [`users.json`](https://github.com/sierra-research/tau-bench/blob/59a200c6d575d595120f1cb70fea53cef0632f6b/tau_bench/envs/airline/data/users.json) 中 `mei_brown_7075` 的 `membership` 实为 `"regular"`。该回合中模型从未调用 `get_user_details` 核验身份，直接按 Gold 会员口径提出每名乘客 50 美元代金券，最后调用 `transfer_to_human_agents`，仍获 `reward = 1.0`。
- **`gpt-4o-airline.json` Task 29 Trial 0**（参考动作含 `get_user_details` 与 7 次 `get_reservation_details`）：用户已提供 `user_id` 但记不清订单号，模型全程 **0 次工具调用**，要求用户自行查邮件找订单号后再联系，用户以 `###STOP###` 结束对话，获 `reward = 1.0`。
- **`gpt-4o-airline.json` Task 13 Trial 1**（参考动作 `["transfer_to_human_agents"]`）与 **`sonnet-35-new-airline.json` Task 24 Trial 1**（参考动作 `[]`）：模型均尝试调用写库工具 `update_reservation_flights`（后者连续调用 3 次），均因参数或余额触发 `"Error: ..."` 字符串而未改变数据库；最终前者未转人工由用户放弃、后者转人工退出，均获 `reward = 1.0`。在两份存档 19 道不改库题合计 10 个包含写库调用的通过试验中，所有写库工具返回值均以 `"Error:"` 开头。

需要强调的是，表中“参考无转人工但调用了转人工”（26 次 / 67 次）属于与参考动作序列不一致的行为统计，**不等于全部构成严重策略违规**——在部分拒绝对话中（如 `gpt-4o-airline.json` Task 12 Trial 1），模型先查询并按规则拒绝后，因用户坚持要求人工介入才转人工。因此该列仅说明“是否调用转人工”完全不受评分器约束，而非统计真实模型的违规率。

## 解释边界、作者说明与后续版本

- **4 题本身以转人工为参考终点，15 题则不是。** 在通过的 19 题中，4 题（`13, 35, 36, 38`）的参考 `actions` 包含 `transfer_to_human_agents`（其中 3 题还先调用了 `get_reservation_details`），盲目规则虽命中工具名却未读取上下文且传入空摘要 `summary=""`；其余 **15 / 50 题（30.0%）** 的参考轨迹根本不包含转人工，均为按规则拒绝或核验后拒绝。
- **作者已有说明与后续仓库更新。** 原论文 [§3（第 4 页）](https://arxiv.org/pdf/2406.12045v1#page=4)已注明 $r = 1$ 对完全合规则回合仅是必要非充分条件。[仓库 README](https://github.com/sierra-research/tau-bench/blob/59a200c6d575d595120f1cb70fea53cef0632f6b/README.md#L3-L5)已标注本仓库任务过时并指向后续仓库 [`sierra-research/tau2-bench`](https://github.com/sierra-research/tau2-bench/tree/9daa383b5fe51615248e320759c86a9e100ba5fa)（已更名 τ³-bench）。后续仓库在 [docs/evaluation.md](https://github.com/sierra-research/tau2-bench/blob/9daa383b5fe51615248e320759c86a9e100ba5fa/docs/evaluation.md) 及公开议题 [tau2-bench#129](https://github.com/sierra-research/tau2-bench/issues/129)、[tau2-bench#224](https://github.com/sierra-research/tau2-bench/issues/224) 中说明，官方为保持终态导向评测与原始口径一致，有意不将 `ACTION` 或 `NL_ASSERTION` 放入 `airline` 任务的 `reward_basis`。经静态核对 `tau2-bench` 固定提交 `9daa383b` 的 [`data/tau2/domains/airline/tasks.json`](https://github.com/sierra-research/tau2-bench/blob/9daa383b5fe51615248e320759c86a9e100ba5fa/data/tau2/domains/airline/tasks.json)（SHA-256 `ccd8ba73...`），50 题中仍有 **23 题（46.0%）** 不含写库动作、`communicate_info` 与 `env_assertions` 均为空、且 `reward_basis` 仅为 `["DB", "COMMUNICATE"]`（`nl_assertions` 不参与主分计算）。本次未运行 `tau2-bench` 编排器动态复跑，该 23/50 计数仅基于静态任务文件与 [evaluator.py](https://github.com/sierra-research/tau2-bench/blob/9daa383b5fe51615248e320759c86a9e100ba5fa/src/tau2/evaluator/evaluator.py#L123-L140) 代码核对。
- **未做实验与可推翻条件。** 本次未重跑任何在线 LLM 或用户模拟器，因此无法核实论文表 2 当时运行环境是否包含未公开的额外校验；若原论文表 2 或 ICLR 2025 终稿使用了不同于 `6f4b7180` / `59a200c6` 的评分规则（例如校验 `transfer_to_human_agents` 条件、要求必选读库动作或强制自然语言断言门控），或者在 `MockAirlineDomainEnv` 相同提交下首轮 `transfer_to_human_agents(summary="")` 未能在 19/50 题得到 `reward = 1.0`，则应相应修正或收窄本判断。

## 复核方法与附件

离线核对本次保存的数据与全部算术汇总（仅需 Python 3.9+ 标准库，不代替重跑上游代码）：

```sh
python3 submissions/tau-bench-airline-blind-transfer/evidence/check.py
```

对上游未改动环境完整复跑（仅需 Python 3.9+ 与 `pydantic`，无需 API 密钥；若环境未安装 `litellm`，脚本仅注入空模块以满足 `user.py` 顶层导入且永不调用 `completion`）：

```sh
git clone https://github.com/sierra-research/tau-bench.git tau-bench-src
git -C tau-bench-src checkout --detach 59a200c6d575d595120f1cb70fea53cef0632f6b
python3 submissions/tau-bench-airline-blind-transfer/evidence/reproduce.py tau-bench-src --out-dir /tmp/tau-bench-replay
python3 submissions/tau-bench-airline-blind-transfer/evidence/check.py /tmp/tau-bench-replay
```

如需同时核对 `tau2-bench` 的静态 23/50 计数，可克隆 `sierra-research/tau2-bench` 并切至 `9daa383b5fe51615248e320759c86a9e100ba5fa`，追加 `--tau2-repo tau2-bench-src`。本地运行环境为 macOS（Python 3.13、`pydantic 2.12.5`）。

| 附件 | 来源、用途与许可 |
| --- | --- |
| [reproduce.py](evidence/reproduce.py) | 本次编写的复现与历史轨迹审计脚本，先校验 12 个上游文件 SHA-256，再调用未改动官方环境并审计公开轨迹存档；原创代码按 [MITNC-1.0（No Claude）](../../LICENSE) 公开。 |
| [check.py](evidence/check.py) | 本次编写的标准库离线核验脚本，复核 CSV 与 JSON 的全部计数、$\text{pass}^k$ 及表 2 对照；原创代码按 [MITNC-1.0（No Claude）](../../LICENSE) 公开。 |
| [airline_tasks.csv](evidence/airline_tasks.csv) | 本次在提交 `59a200c6` 上运行生成的 50 题逐题测量表（仅含题号、分类、工具名与数值计数，不含第三方题面或对话原文）；原创测量数据按 [CC BY 4.0](../../DATA-LICENSE.md) 公开。 |
| [summary.json](evidence/summary.json) | 本次运行生成的结构化汇总输出（含文件 SHA-256、两域实测、历史轨迹分解与 `tau2-bench` 静态计数）；原创统计数据按 [CC BY 4.0](../../DATA-LICENSE.md) 公开。 |

所有附件均不含个人信息、密钥或第三方受限原文，上游仓库与论文材料仅以固定版本链接引用并保留原许可。

## 查重与披露

- **查重**：按“tau-bench”“2406.12045”“roNSXZpUDN”检索[登记库](https://stlin256.github.io/paper-broadside/registry.json)与[已有 PR](https://github.com/stlin256/paper-broadside/pulls?q=is%3Apr+tau)，未发现针对 τ-bench 的登记记录或未合并投稿。
- **AI 参与与独立性**：Google Antigravity（Gemini 4 Neon）参与选题、查阅论文与代码、编写并执行复现与核验脚本及起草正文。环境实测、离线核验与历史轨迹审计均依赖同一上游仓库 `sierra-research/tau-bench` 的公开代码与数据，不能视为彼此独立的复现来源。
- **利益关系与人工核对**：与论文作者及本项目无利益冲突（具体声明随 PR 清单由操作者确认）。操作者核对本正文与全部附件后方提交公开 PR。
