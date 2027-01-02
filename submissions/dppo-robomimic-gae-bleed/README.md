## 一句话标题

DPPO 的 Robomimic 优势递推未在回合超时处断开，把下局回报与初态估值倒灌进上局

## 一分钟读懂

DPPO（ICLR 2025）用强化学习微调扩散策略，提升机器人在 Robomimic 抓取任务中的表现。其优势估计（GAE，用来衡量每步动作比当前价值评估好多少的倒推打分）按论文应限于单局内。但在公开代码的 Robomimic 每轮连跑 4 局中，封装器硬编码 done=False，超时后立即重置成下一局并只返 truncated=True；全部 5 个 PPO 训练器却只按 terminated 断开递推，使失败局末步倒灌下局初态估值和奖励，扭曲更新。

## 原说法

论文附录 B 算法 1 及式 (A2)(A4)（arXiv:2409.00588v3 第 24–25 页）把优势估计与价值目标定义为单局时域 T 内的折扣回报，明确说明 λ=1 时对应单局蒙特卡洛回报；附录 E.6 与表 A2（第 32、39 页）指出 Robomimic 每轮每环境连续采 4 局，且各局仅在达到最大步数时结束。

## 动手核对

按 Robomimic Can 参数取 γ=0.999、λ=0.95（γλ=0.94905），构造两局共 4 步样例：第 1 局失败（步 0、1 奖励 0），第 2 局成功（步 2 奖励 0、步 3 奖励 1），估值 V 全为 0。两局均超时，故代码得 terminated=[0,0,0,0]、truncated=[0,1,0,1]。请从步 3 倒推至步 1，比较步 1 断开与不断开的优势值。

## 核对结果

静态追踪与纯 Python 复算（未实跑仿真）显示：按单局或 final_obs 自举，失败第 1 局优势均为 0；按代码 1-terminated[t]，步 1 优势达 +0.900696（步 0 为 +0.854805）。4×75 步 Can 模拟（重开初态估值 95.18）中，失败第 1 局末步优势达 +148.48，26.7% 失败步标准化优势翻正。

## 证据边界

仅做静态追踪与纯 Python 复算，未在 GPU 重跑训练，不能推翻论文收益或排名。37/41 份 Robomimic 多局配置局间倒灌，4 份单局仅末步误读重开初态；同仓 Furniture 令 terminated=truncated、D3IL 单局不重置、Gym 透传 done，均无局间倒灌。噪声或被批标准化稀释，且高斯 PPO 基线共享同段代码。

## 来源定位

https://arxiv.org/abs/2409.00588 （v3，2024-12-09，ICLR 2025）附录 B 算法 1 与式 (A2)(A4)（第 24–25 页）、表 A2（第 32 页）、附录 E.6（第 39 页）； https://github.com/irom-princeton/dppo （提交 cc7234ad7ff39a8f32de3af903606723a16f0648）env/gym_utils/wrapper/robomimic_lowdim.py:134、multi_step.py:156-192、agent/finetune/train_ppo_diffusion_agent.py:133-145,243-279

## 调查记录

### 1. SOP 核查摘要

- **调查对象**：Allen Z. Ren 等，*Diffusion Policy Policy Optimization*（ICLR 2025；公开预印本 `arXiv:2409.00588v3`，2024-12-09），官方仓库 `https://github.com/irom-princeton/dppo`（锁定提交 `cc7234ad7ff39a8f32de3af903606723a16f0648`，`main` 分支最新提交，2025-02-04）。
- **查重结论**：截至核查当日，已检索 `stlin256/paper-broadside` 全部公开/已合入/已关闭 PR 及本地 `data/cases/`，未发现针对 DPPO（`2409.00588`）的重复登记或投稿。
- **核查路线**：先独立复推单局 GAE 与时间上限截断自举（Pardo et al., ICML 2018）两种有效强化学习递推形式，再逐行追踪 Robomimic 封装器、多步封装器与全部 5 个 PPO 训练器的实际执行路径，对仓库内全部 83 份 PPO YAML 配置做全量归类，排查同仓对照与 GitHub Issues/PRs 反证，最后以零依赖纯 Python 脚本给出正常对照、最小反例与 Robomimic 尺度复算。
- **验证性质声明**：本记录全部数值结果来自**静态代码追踪与纯 Python 独立复算**，未在本地安装 MuJoCo / Robomimic / PyTorch 或在 GPU 上重跑端到端微调训练。

### 2. 论文定义与独立公式复推

论文附录 B（`arXiv:2409.00588v3` 第 24–25 页）算法 1 与式 (A2)(A4) 给出环境步级广义优势估计（GAE）及价值函数回归目标：

$$\hat{A}^{\lambda}_{\bar{t}(t, k=0)} = \sum_{l=0}^{\infty} (\gamma \lambda)^l \bar{\delta}_{\bar{t}(t+l, k=0)}, \quad \bar{\delta}_{\bar{t}(t, k)} = \bar{R}_{\bar{t}(t, k)} + \gamma_{\mathrm{ENV}} V_\phi(\bar{s}_{\bar{t}(t+1, k)}) - V_\phi(\bar{s}_{\bar{t}(t, k)})$$

$$\mathcal{L}_\phi = \mathbb{E}^{\mathcal{D}_{\mathrm{itr}}}\left[\left\|\sum_{l=0}^{T-t} \gamma_{\mathrm{ENV}}^l \bar{R}_{\bar{t}(t+l, k)} - V_\phi(s_t)\right\|^2\right]$$

且第 25 页正文明确说明，当 $\lambda = 1$ 时 GAE 退化为**单局蒙特卡洛回报**减基线（$\sum_{l=0}^{T-t} \gamma_{\mathrm{ENV}}^l \bar{R}_{\bar{t}(t+l,k)} - V_\phi(\bar{s}_{\bar{t}(t,k)})$）。表 A2（第 32 页）和附录 E.6（第 39 页）说明 Robomimic 每轮迭代在每个并行环境中连续采集 4 局（Lift/Can 为 $300 \times 4 = 1200$ 环境步，Square 为 $400 \times 4 = 1600$ 步，Transport 为 $800 \times 4 = 3200$ 步），每局仅在达到最大步数时结束。

当环境在时间上限 $t = T_m - 1$（$T_m$ 为单局宏观动作块步数）截断并自动重置至下一独立回合初态 $s_0^{(k+1)}$ 时，强化学习文献中存在且仅存在两种数学上自洽的边界处理：

1. **有限时域单局 GAE（对应论文式 A2/A4 及同仓 Furniture-Bench 做法）**：令 $\text{done}_t = \text{terminated}_t \lor \text{truncated}_t$，边界处自举项与递推项均乘 $(1 - \text{done}_t) = 0$，即 $\delta_t = r_t - V(s_t)$、$A_t = \delta_t$，下一回合不向本回合回传任何项。
2. **无限时域时间上限自举 GAE（Pardo et al., ICML 2018）**：若把时间上限视作截断而非真正终止，则必须在边界处使用**本局实际终态** $s_{\mathrm{final}}^{(k)}$（即 `info["final_obs"]`）计算自举 $\delta_t = r_t + \gamma V(s_{\mathrm{final}}^{(k)}) - V(s_t)$，同时**依然必须在人工重置处切断 GAE 递推**（`lastgaelam` 乘 $1 - \text{done}_t = 0$），避免将下一独立回合的优势 $A_0^{(k+1)}$ 沿重置边反向传播。

对照可见，如果代码在超时重置步 $t$ 既不读取 `info["final_obs"]`、也不在 `truncated=True` 处切断 `lastgaelam`，则边界步同时引入两项误差：

$$A_t^{\mathrm{code}} - A_t^{\mathrm{timelimit}} = \underbrace{\gamma\big(V(s_0^{(k+1)}) - V(s_{\mathrm{final}}^{(k)})\big)}_{\text{错误初态自举误差}} + \underbrace{\gamma\lambda \, A_{t+1}^{\mathrm{code}}}_{\text{跨回合 GAE 递推倒灌}}$$

并且该误差继续以 $(\gamma\lambda)^{\Delta t}$ 的速率反向穿透第 $k$ 局的每一步，同时直接加到价值函数目标 `returns_trajs[t] = advantages_trajs[t] + values_trajs[t]` 上。当 $\gamma = 0.999, \lambda = 0.95$ 时，$\gamma\lambda = 0.94905$，即使向前回溯 20 个宏观步（相当于 Can/Lift 中的 80 个环境步），倒灌衰减因子仍有 $0.94905^{20} \approx 0.3514$。

### 3. 代码执行路径精确追踪

在 `irom-princeton/dppo` 提交 `cc7234ad7ff39a8f32de3af903606723a16f0648` 下，Robomimic 微调路径逐环如下：

1. **Robomimic 封装器硬编码 `done = False`**：
   - `env/gym_utils/wrapper/robomimic_lowdim.py:134`：`return obs, reward, False, info`
   - `env/gym_utils/wrapper/robomimic_image.py:163`：`return obs, reward, False, info`
2. **多步封装器发出 `terminated=False, truncated=True` 并立即重置环境**：
   - `env/gym_utils/wrapper/multi_step.py:156-166`：因 Robomimic 的 `info` 不含 `"TimeLimit.truncated"` 且下层返回 `done=False`，当步数 `self.cnt >= self.max_episode_steps` 时，代码只置 `truncated = True`，而 `terminated` 始终保持 `False`。
   - `env/gym_utils/wrapper/multi_step.py:177-192`：全部 41 份 Robomimic PPO 配置均设 `reset_within_step: True`（如 `cfg/robomimic/finetune/can/ft_ppo_diffusion_mlp.yaml:43`）。因此封装器在步末把本局终态存入 `info["final_obs"] = observation`（第 180–181 行，注释写明 `# need to save old observation in the case of truncation only, for bootstrapping`），随即执行 `observation = self.reset()`（第 184–185 行），把**下一局初始观测** $s_0^{(k+1)}$ 作为返回值 `obs_venv` 交回训练器。
3. **全部 5 个 PPO 训练器在 GAE 中丢弃 `truncated_venv` 与 `info["final_obs"]`**：
   - 在 `agent/finetune/train_ppo_diffusion_agent.py` 中：
     - 第 133 行计算 `done_venv = terminated_venv | truncated_venv`，第 145 行写入 `firsts_trajs[step + 1] = done_venv`，用于分段统计单局成功率（第 154–186 行）并在第 243–247 行传给 `RunningRewardScaler(reward=reward_trajs.T, first=firsts_trajs[:-1].T)` 以在每局边界清零缩放递推。
     - 但第 144 行仅记录 `terminated_trajs[step] = terminated_venv`（在 Robomimic 整段 300 或 400 步缓冲内恒为 `0`），**从未记录 `truncated_venv`，也从未读取 `info_venv[i]["final_obs"]`**。
     - 第 257–279 行 GAE 递推令 `nonterminal = 1.0 - terminated_trajs[t]`（恒为 `1.0`），对内部回合边界 $t \in \{74, 149, 224\}$（Lift/Can）或 $\{99, 199, 299\}$（Square/Transport）既以 `values_trajs[t + 1]` $= V_\phi(s_0^{(k+1)})$ 自举，又把 `lastgaelam` 无阻隔地倒传进上一局；在缓冲最后一步 $t = n_{\mathrm{steps}} - 1$，因 `obs_venv` 同样已被 `MultiStep.step` 自动重置为下一局初态，第 258–264 行同样错误地用 $V_\phi(s_0^{(5)})$ 自举。
   - 完全相同的 `nonterminal = 1.0 - terminated_trajs[t]` 且忽略 `truncated`/`final_obs` 的实现出现在全部 5 个 PPO 训练器中：
     - `agent/finetune/train_ppo_diffusion_agent.py:133,144,267,279`
     - `agent/finetune/train_ppo_diffusion_img_agent.py:119,124,263,275`
     - `agent/finetune/train_ppo_gaussian_agent.py:102,113,231,243`
     - `agent/finetune/train_ppo_gaussian_img_agent.py:112,117,251,263`
     - `agent/finetune/train_ppo_exact_diffusion_agent.py:118,122,230,242`

### 4. 反证排查、同仓对照与 83 份配置影响范围

为排除“跨回合递推系作者有意设计”或“该问题已在仓库内修补/讨论”的可能，我们进行了三类核查：

1. **同仓直接反证（作者在其它模块明确避免了同类问题）**：
   - **Furniture-Bench 封装器**（`env/gym_utils/wrapper/furniture.py:135-138`）：作者明确注释掉 `terminated = np.zeros_like(truncated)`，改为返回 `truncated, truncated`，并注记 `# since we only assign reward at the timestep where one stage is finished, and reward does not accumulate, we consider the final step of the episode as terminal`，且每轮仅采 1 局（`reset_within_step=False`）。
   - **全部 8 个离策略基线训练器**（`train_sac_agent.py`、`train_rlpd_agent.py`、`train_calql_agent.py`、`train_ibrl_agent.py`、`train_dql_diffusion_agent.py`、`train_idql_diffusion_agent.py`、`train_qsm_diffusion_agent.py`、`train_dipo_diffusion_agent.py`）：均显式检查 `if "final_obs" in info_venv[i]:` 并写入本局终态观测，唯独 5 个 PPO 训练器全部遗漏。
   - **同文件内的分段逻辑**：`train_ppo_diffusion_agent.py` 在第 154–186 行与第 243–247 行均按 `done_venv = terminated_venv | truncated_venv` 切分回合，仅第 267 行 GAE 漏用 `truncated_venv`。
2. **GitHub Issues / PRs 检索**：全量检索 `irom-princeton/dppo` 全部 47 个 Issue（最高编号 `#62`）、14 个 PR 及 107 条评论（包括提及 `done=False` 的 Issue #32 与 Issue #51），未见任何针对 PPO GAE 跨回合泄漏或忽略 `info["final_obs"]` 的报告或修复（在 Issue #32 中，社区用户尝试改用真实 `done` 后观察到评测成功率上升，作者当时回复尚未查明原因）。
3. **全仓 83 份 PPO YAML 配置的逐项静态归类**（可由附件脚本 `--repo-path` 自动复核）：

| 任务簇 | PPO 配置数 | 封装器与重置设置 | 每轮局数（$n_{\mathrm{steps}} / T_m$） | GAE 边界影响判定 |
| --- | ---: | --- | --- | --- |
| Robomimic 多步（Lift / Can / Square / Transport，`act_steps=4` 或 `8`） | 37 | `robomimic_*` 返 `done=False`；`reset_within_step=True` | 4 局/轮（75 或 100 宏观步/局） | **3 处局间边界错误初态自举 + 跨回合递推倒灌，且末步误读重开初态** |
| Robomimic 单步（Can / Square `ta1`，`act_steps=1`） | 4 | `robomimic_lowdim` 返 `done=False`；`reset_within_step=True` | 1 局/轮（300 或 400 步/局） | 无内部局间边界，但**末步仍误用自动重置的下局初态自举** |
| Furniture-Bench（One-leg / Lamp / Round-table） | 18 | `furniture.py` 返回 `(truncated, truncated)`；`reset_within_step=False` | 1 局/轮 | **无跨回合泄漏**（与单局 GAE 一致） |
| D3IL（Avoid M1 / M2 / M3） | 9 | `d3il_lowdim` 返 `done=False`；`reset_within_step=False` | 1 局/轮（25 宏观步/局） | **无跨回合泄漏**；末步自举本局真实终态而非重开初态 |
| Gym Locomotion & Franka Kitchen | 15 | `mujoco_locomotion_lowdim` 透传 Gym `done`；`reset_within_step=True` | 多局或跨轮 | 静态追踪显示 Gym `TimeLimit` 触发时 `done=True`，`multi_step.py:157-165` 置 `terminated=True`，故**无跨回合倒灌**（按零自举切段；未安装 MuJoCo/D4RL 实跑） |

### 5. 正常对照、最小反例与 Robomimic 尺度复算结果

下表全部数值由附件脚本 `evidence/verify_dppo_robomimic_gae.py`（纯 Python 3 标准库独立复算，零外部依赖）生成，并同步写入 `evidence/gae_bleed_summary.csv`：

1. **正常对照（Experiment 3）**：
   - **对照 3A（模拟 Furniture-Bench，`terminated = done`）**：DPPO 递推与单局 GAE 最大绝对误差为 `0.000000e+00`。
   - **对照 3B（模拟 D3IL 单局不重置，`reset_within_step=False`，25 步，$\gamma=0.99, \lambda=0.95$）**：DPPO 递推与时间上限自举 GAE 最大绝对误差为 `0.000000e+00`。
2. **最小可手算反例（Experiment 1，2 局 × 2 步，$\gamma=0.999, \lambda=0.95, V \equiv 0$）**：
   - 第 1 局失败（$r = [0, 0]$），第 2 局成功（$r = [0, 1]$）；`terminated=[0,0,0,0]`，`truncated=[0,1,0,1]`。
   - 单局 GAE 与时间上限自举 GAE 在失败第 1 局均给出 $A_0 = A_1 = 0, R_0 = R_1 = 0$。
   - DPPO 代码给出 $A_3 = 1.000000$、$A_2 = 0.949050$、**$A_1 = R_1 = +0.900696$**、**$A_0 = R_0 = +0.854805$**。
3. **非零估值双机制分解（Experiment 2，重开初态 $V(s_0)=5.0$、失败终态 $V(s_{\mathrm{final}})=0.0$）**：
   - 失败第 1 局末步（$t=1$）：单局 GAE 与时间上限自举 GAE 均为 `0.000000`；DPPO 代码给出 **`+5.886447`**，精确分解为错误初态自举 `+4.995000`（$\gamma \cdot 5.0$）加跨回合递推倒灌 `+0.891447`（$\gamma\lambda A_2^{\mathrm{code}}$）。
   - 缓冲末步（$t=3$）：因 `obs_venv` 已被重置为第 3 局初态（$V=5.0$），DPPO 代码把优势从 `-4.000000` 错算为 `+0.995000`。
   - **$\lambda$ 敏感性扫描（Experiment 5）**：即便取 $\lambda = 0$（纯单步 TD，无跨回合递推项），$t=1$ 处错误初态自举误差仍为 `+4.9950`；随 $\lambda$ 从 `0.0` 增至 `0.95`，总误差升至 `+5.8864`。
4. **Robomimic Can/Lift 4 局尺度模拟（Experiment 4，$n_{\mathrm{steps}}=300$，$4 \times 75$ 宏观步，$\gamma=0.999, \lambda=0.95$）**：
   - 构造“失败—成功—失败—成功”交替序列（成功局在宏观步 25–74 每步获奖励 `4.0`，与 `act_steps=4` 稀疏奖励一致）：
   - **情形 4A（初始价值网络 $V \equiv 0$）**：失败第 1 局末步（$t=74$）本应 $A_{74}=0$，DPPO 代码给出 $A_{74} = R_{74} = +18.6893$；回溯 20 步（$t=54$）仍倒灌 $+6.5671$；第 1 局首步（$t=0$）仍有 $+0.3899$。
   - **情形 4B（平滑已学价值网络，$V(s_{0,\mathrm{reset}}) = 95.18, V(s_{\mathrm{final}}) = 0$）**：失败第 1 局末步（$t=74$）从 $A_{\mathrm{epi}} = A_{\mathrm{tl}} = 0.0000$ 飙升至 **`+148.4817`**（价值目标 $R_{74}$ 从 `0.0000` 升至 **`148.4817`**）；失败第 1 局倒数第 20 步（$t=54$）从 `-16.5573` 翻转为 **`+35.6168`**；按 `PPODiffusion.loss`（`model/diffusion/diffusion_ppo.py:127`）执行批次优势标准化后，全部 150 个失败局步骤中有 **40 步（26.7%）的标准化优势由负翻正**。

### 6. 局限、替代解释与对原论文结论的影响边界

- **为何公开结果仍能显著微调提分**：Robomimic 微调从已有一定成功率的预训练扩散策略出发，每轮同一并行环境中的 4 局是同策略独立采样。当失败局后随机接续成功局或失败局时，跨回合倒灌对策略梯度的平均效应表现为方差增大与局末系统性偏置，但前中段步数仍保留较多本局信号，且 PPO 采用极小裁剪阈值（`clip_ploss_coef=0.01`）与批次优势标准化，因而不会必然导致训练发散。
- **对基线对比的潜在非对称性**：在 Robomimic 基准中，DPPO 与高斯/GMM PPO 基线共享同一套忽略 `truncated`/`final_obs` 的 GAE 代码；而同仓的 8 个离策略基线（RLPD、Cal-QL、IBRL、IDQL、DQL、QSM、SAC、DIPO）均显式使用 `info["final_obs"]`，不受此缺陷影响。该差异对实际收敛速度、方差及最终成功率的真实影响大小，必须通过在 GPU 上重跑修复前后的 Robomimic 训练来实测；本文未执行实机训练，因此不主张推翻论文的总体方法有效性或排名结论。
- **关于 `last_itr_eval` 的旁注**：在静态审读 `train_ppo_diffusion_agent.py:64-70`（及其它 4 个 PPO 训练器）时，我们还顺带注意到 `last_itr_eval = eval_mode` 写在 `if self.reset_at_iteration or eval_mode or last_itr_eval:` 判断之前，使注释中“评测后下一轮重置环境”的分支实际成为死代码；但 Robomimic 默认 `reset_at_iteration=True`（`agent/finetune/train_agent.py:72`），该行不影响 Robomimic，仅影响设 `reset_at_iteration: False` 的 Gym/Kitchen 路径，故不作为本稿主结论展开。

### 7. 复核附件清单、许可与脱敏说明

| 文件路径 | 来源 | 用途 | 许可 | 复核方式 |
| --- | --- | --- | --- | --- |
| [verify_dppo_robomimic_gae.py](evidence/verify_dppo_robomimic_gae.py) | 本次调查原创编写 | 零依赖纯 Python 复算 5 组对照/反例/敏感性实验，并支持 `--repo-path` 自动审计 `irom-princeton/dppo` 源码与全部 83 份 PPO 配置 | MITNC-1.0（No Claude） | `python3 submissions/dppo-robomimic-gae-bleed/evidence/verify_dppo_robomimic_gae.py` |
| [gae_bleed_summary.csv](evidence/gae_bleed_summary.csv) | 由上述脚本确定性生成 | 记录 Experiment 1、2、4A、4B 关键时间步的优势、回报与差值表（16 行） | CC BY 4.0 | 重新运行上述脚本可逐字节复现 |

- **隐私与脱敏检查**：正文与两份附件均不含个人邮箱、手机号、本机绝对路径、访问密钥、未授权原图或整篇论文文件，已通过仓库 `src/sensitive.mjs` 规则预检。

### 8. AI 工具披露与利益关系说明

- **AI 工具与模型**：本次文献查重、公式复推、代码静态追踪、复算脚本编写、八段正文起草及本地 GenUI 卡片预览均由 **Google Antigravity（Gemini 模型）** 辅助完成，**未使用任何 Claude 模型或相关工具**。
- **独立性与利益关系**：AI 助手与 DPPO 论文作者、所属机构及相关评测基准无任何利益关系；投稿人本人的核对结论与利益关系声明将在公开前由操作者亲自核对并明确确认。
