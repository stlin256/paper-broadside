# 新主张 · https://arxiv.org/abs/1910.10897v2

## 一句话标题

关抽屉的成功阈值：论文写 0.055 米，公开代码实际用 0.065 米

## 一分钟读懂

Meta-World 是 50 个机械臂操作任务基准，附录列出各任务的成功判据。关抽屉一条，arXiv v2 写"距离目标小于 0.055 米"。公开代码写成 self.TARGET_RADIUS + 0.015，该常量取自基类 0.05，实际阈值 0.065 米；类内 _TARGET_RADIUS = 0.04 未被引用，0.04 + 0.015 正是 0.055。实测关节全行程，官方判据早约 1.85 厘米判成功。这只说明判据与论文表述不一致，不能推出论文成功率有误。

## 原说法

arXiv:1910.10897v2 第 40 页 Table 12 列出 50 个任务的成功判据，drawer-close 一行为 ‖o−t‖₂ < 0.055；正文第 4 节称判据形如 ‖o−g‖₂ < ε，ε 是 5 厘米量级的小阈值，并指向该表。CoRL 2019 正式版（PMLR v100）附录 B Table 3 同一行写 0.08。

## 动手核对

公开代码里关抽屉的成功判据是 target_to_obj <= self.TARGET_RADIUS + 0.015，距离为三维欧氏距离。该类定义 _TARGET_RADIUS = 0.04，基类 SawyerXYZEnv 定义 TARGET_RADIUS = 0.05。请先算 0.05 + 0.015 与 0.04 + 0.015，再判断代码实际用哪一个、哪个等于 arXiv v2 的数。

## 核对结果

实测（metaworld 3.1.2、mujoco 3.3.0）：self.TARGET_RADIUS 取基类 0.05，官方阈值 0.065；0.04 + 0.015 = 0.055 即 arXiv v2 的数。扫描关节全行程 1601 点，官方判成功 316 点，0.055 判据 130 点，186 点（58.9%）只在官方判成功，带宽 1.85 厘米。

## 证据边界

论文时期 v2.0.0 代码同为 0.065，实测用 3.1.2；论文两版互不一致（0.055 与 0.08），0.055 也可能是作者私有版本或意图值。关抽屉属 MT10 十项之一。脚本策略回放 50 回合，两种判据结果相同。无逐回合日志，不能推出报告成功率变化。

## 来源定位

https://arxiv.org/abs/1910.10897v2 arXiv v2（2021-06-14 提交）第 40 页 Table 12 的 drawer-close 行，以及第 4 节 Success metrics 段

## 调查记录

### 主张、版本与访问日期

- 主张：论文给出的 drawer-close 成功阈值与公开代码实际使用的阈值不一致。
- 论文：Meta-World: A Benchmark and Evaluation for Multi-Task and Meta Reinforcement Learning，arXiv:1910.10897v2（2021-06-14 提交，v1 为 2019-10-24）；正式版为 CoRL 2019，PMLR v100（yu20a）。两版均已下载并读取，访问日期 2026-12-30。
- 代码：论文配套仓库 rlworkgroup/metaworld（现迁至 Farama-Foundation/Metaworld）。固定版本为 tag v2.0.0，提交 a98086ababc81560772e27e7f63fe5d120c4cc50；实测环境为 PyPI 发布版 metaworld 3.1.2 加 mujoco 3.3.0（Python 3.13）。
- 查重：登记库与开放 PR 中没有 Meta-World 案件；仓库议题中检索 TARGET_RADIUS、0.055、Table 12、drawer close success，没有针对该阈值的公开更正或作者回应。

### 判据复推

论文第 4 节把成功判据写成 ‖o−g‖₂ < ε，Table 12 给出每个任务的 ε。drawer-close 一行是 ‖o−t‖₂ < 0.055，距离为三维欧氏范数。预期：若代码实现该行，则成功条件应为 d < 0.055。

### 代码路径

在 v2.0.0 中：

- `metaworld/envs/mujoco/sawyer_xyz/v2/sawyer_drawer_close_v2.py` 第 10 行定义类属性 `_TARGET_RADIUS = 0.04`；
- 同文件第 59 行 `evaluate_state` 的成功判据为 `float(target_to_obj <= self.TARGET_RADIUS + 0.015)`，第 134 行奖励覆盖用同一阈值；
- `compute_reward` 中 `target_to_obj = np.linalg.norm(obj - target)`，与论文的三维范数一致；
- `metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py` 第 88 行定义基类 `TARGET_RADIUS = 0.05`。

`self.TARGET_RADIUS` 带不带下划线决定了取哪个值：成功判据写的是不带下划线的名字，解析到基类的 0.05，得 0.065；类内带下划线的 0.04 在成功判据里没有被引用，0.04 + 0.015 = 0.055 恰好等于论文 arXiv v2 的数。同一表达式在 metaworld 3.1.2 的 `envs/sawyer_drawer_close_v3.py` 第 16、81、160 行原样保留。

### 最小样例与实测

只改变一个量：抽屉滑动关节位置 q，从 −0.16 扫到 0（1601 点），每点调用环境的 `evaluate_state` 取官方 `success`，同时按论文阈值独立判断。脚本见 `evidence/repro_sweep.py`，数据见 `evidence/sweep_drawer.csv`。

- 官方判成功 316 点，q ∈ [−0.0315, 0]；arXiv v2 阈值判成功 130 点，q ∈ [−0.0129, 0]。
- 仅官方判成功 186 点，占官方成功点的 58.9%，q ∈ [−0.0315, −0.0130]，带宽 0.0185 米。
- 全行程最小距离 0.0510（q = 0，完全关闭），因此 0.055 只在最后 1.29 厘米行程内可达。
- 官方判成功时奖励被覆盖为 10.0，训练信号使用同一阈值。

回放（`evidence/repro_rollout.py`、`evidence/rollout_drawer.csv`）：用仓库自带脚本化策略 SawyerDrawerCloseV3Policy，50 个任务各 1 回合、每回合最多 500 步。官方判据 50/50 触发，首次触发时 d 为 0.0616–0.0647（中位 0.0632），全部落在分歧带内；50 回合最终都达到 d = 0.0503，因此两种阈值在"任一步成功"口径下结果相同。

### 普查：Table 12 其余 49 条

`evidence/repro_census_v2.py` 对 v2.0.0 的 50 个任务逐条解析成功判据并解析常量，结果见 `evidence/census_v2.csv`：45 条阈值与 Table 12 一致，1 条阈值不同（drawer-close），4 条需人工判读（assembly、disassemble、hammer、lever-pull）。人工判读结果：lever-pull 为 π/24，与论文一致；disassemble 为 `obs[6] > target_z` 且目标高度为初始高度加 0.15，与论文一致；assembly 用二维水平距离小于 0.02 加高度条件，hammer 在钉子行程大于 0.09 之外多一个奖励大于 5 的门槛，这两条与论文表述不完全相同，但未纳入本稿结论。

另有三处判据形式与 Table 12 的写法不同，同样未纳入本稿结论：door-open 只比较 x 坐标；reach-wall 用夹爪到物体的距离；stick-pull 的附加条件是"棍子插入把手"而非"已抓住"。

### 反向核查与替代解释

1. 版本漂移：Table 12 整体对应 2021-03-09 提交 ffe2cd3 之后的代码。π/24、钉子行程 0.09、stick-push 的 0.12 加抓取条件、handle-press 的 0.02、dial-turn 的 0.07 都只在该提交之后出现，而 Table 12 写的正是这些值。更早的 2020-09-18 版本里 drawer-close 的判据是 `pullDist <= 0.03`。因此 0.055 既不匹配提交时的公开代码，也不匹配更早的公开代码。
2. 论文自身不一致：CoRL 2019 正式版 Table 3 同一行写 0.08，arXiv v2 改写为 0.055。代码的 0.065 介于两者之间，相对 CoRL 版本更严格，相对 arXiv v2 更宽松。
3. 意图值或私有版本：0.055 恰为类内 `_TARGET_RADIUS` 加 0.015，可能来自作者私有版本或未同步的意图值。公开仓库中 `_TARGET_RADIUS + 0.015` 这一写法在历史上从未出现。
4. 几何是否一致：v2.0.0 与 metaworld 3.1.2 的 `sawyer_drawer.xml`、`objects/assets/drawer.xml` 逐行一致（仅换行符不同），`_get_pos_objects`、`reset_model` 的目标偏移与最大行程一致，实测可迁移到论文时期的几何。
5. 公开更正：仓库议题 #36、#37 是 v1 的目标位置修复，与本条阈值无关；议题 #640 报告 lever-pull 与四个 button-press 的阈值超出关节限位，属另一类问题，未覆盖本条。

### 未做项与影响边界

- 没有重跑论文实验，也没有训练策略，无法给出论文报告的成功率会变化多少。
- 论文未公开逐回合日志或逐任务成功率原始数据。
- drawer-close 是 MT10 十项之一、MT50 五十项之一。若该任务成功率因阈值偏松而偏高 Δ，任务等权平均最多变化 Δ/10 与 Δ/50；这是算术推断，不是实测。
- 脚本化策略不是论文训练的策略，回放只说明分歧带在实际轨迹中会被触及。

### 附件

- `evidence/sweep_drawer.csv`：抽屉关节全行程 1601 点的实测距离、官方判据、两种论文阈值与奖励。来源：投稿人运行 `repro_sweep.py` 生成，原创数据，CC BY 4.0。
- `evidence/rollout_drawer.csv`：50 回合脚本化策略回放记录。来源同上，原创数据，CC BY 4.0。
- `evidence/census_v2.csv`：Table 12 与 v2.0.0 代码的 50 条判据对照。来源：投稿人运行 `repro_census_v2.py` 生成，原创数据，CC BY 4.0。
- `evidence/fig_sweep.png`：实测距离曲线与三条阈值线。投稿人自绘，原创图像，CC BY 4.0。
- `evidence/repro_sweep.py`、`evidence/repro_rollout.py`、`evidence/make_fig.py`、`evidence/repro_census_v2.py`：复现脚本，原创代码，MITNC-1.0。`repro_census_v2.py` 需要先把 rlworkgroup/metaworld 克隆到 `mw_orig` 并 checkout `v2.0.0`。

### AI 参与与利益关系

本稿由 AI 助手（WorkBuddy）完成检索、代码阅读、最小样例设计与实测运行，操作者逐项核对后决定公开内容。投稿人与论文作者、Meta-World 维护者无利益关系，未获授权转载论文原文或原图，附件均为投稿人自行生成的数据与图像。

## 互动配图

![核对结果 · 蓝线为抽屉关节全行程的实测距离，红、绿、紫虚线分别是公开代码 0.065、arXiv v2 0.055、CoRL 2019 0.08 三条阈值，橙色带是仅官方判成功的 1.85 厘米行程；投稿人自绘，原创数据，允许公开](evidence/fig_sweep.png)
