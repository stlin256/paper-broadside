# 3D Diffusion Policy (DP3, RSS 2024) · 公开评估代码 `MultiStepWrapper` 截断 `info` 致 MetaWorld 丢弃 33%–75% 步成功信号，且 Adroit 仅对终末 2 步布尔数组取均值

## 1. 论文与官方代码定位

- **论文**：Yanjie Ze, Gu Zhang, Kangning Zhang, Chenyuan Hu, Muhan Wang, Huazhe Xu, *3D Diffusion Policy: Generalizable Visuomotor Policy Learning via Simple 3D Representations*
  - 正式会议版：Robotics: Science and Systems (RSS) 2024，[`roboticsproceedings.org/rss20/p067.html`](https://www.roboticsproceedings.org/rss20/p067.html)（[PDF](https://www.roboticsproceedings.org/rss20/p067.pdf)）
  - 预印本最新版本：[`arXiv:2403.03954v7`](https://arxiv.org/abs/2403.03954v7)（2024-09-27）
- **原文位置**：
  - §IV.A *Evaluation metric*（RSS 2024 PDF p. 5；arXiv v7 p. 5）：每个随机种子（0, 1, 2）每 200 个训练 epoch 评估 20 个回合，取历史最高 5 次成功率的均值并跨 3 种子报告均值与标准差。
  - Appendix A *Decision*（RSS 2024 PDF p. 14；arXiv v7 p. 14）：主实验采用 $H = 4, N_{\text{obs}} = 2, N_{\text{act}} = 3$。
  - Appendix C Table XV *Ablation on prediction horizon*（RSS 2024 PDF p. 15；arXiv v7 p. 15）：在 3 项 Adroit 与 3 项 MetaWorld 任务上对比短视野（$H = 4, N_{\text{act}} = 3$）与长视野（$H = 16, N_{\text{act}} = 8$）。
  - Table I（RSS 2024 PDF p. 5；arXiv v7 p. 4）与 Appendix C Table XVIII（RSS 2024 PDF p. 16；arXiv v7 p. 16）：72 个仿真任务中 **50 个 MetaWorld 任务**与 **3 个 Adroit 任务（Hammer、Door、Pen）** 合计占全部仿真基准的 **53 / 72（73.6%）**，占官方仓库开源仿真任务的 **53 / 57（93.0%）**。
- **官方代码固定版本**：[`YanjieZe/3D-Diffusion-Policy@47385d9d`](https://github.com/YanjieZe/3D-Diffusion-Policy/tree/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97)（`master` 最新提交，2025-10-17）
  - 动作块超参演变与现状：[`dp3.yaml#L10-L14`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/config/dp3.yaml#L10-L14) 与 [`simple_dp3.yaml#L11-L15`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/config/simple_dp3.yaml#L11-L15) 始终固定 `n_obs_steps: 2`；`n_action_steps` 在首版提交 [`e65e2ae8`](https://github.com/YanjieZe/3D-Diffusion-Policy/commit/e65e2ae8) 为 `4`，于 [`79dd23d3`](https://github.com/YanjieZe/3D-Diffusion-Policy/commit/79dd23d3)（2024-11-09）改为与论文主表一致的 `3`，后于 [`d0508b9d`](https://github.com/YanjieZe/3D-Diffusion-Policy/commit/d0508b9d)（2025-03-07，延续至当前 `HEAD`）改为 `8`（并注释 `# horizon: 4` / `# n_action_steps: 3`）。已逐一核对全部 3 份 `adroit_*.yaml` 与 50 份 `metaworld_*.yaml`，均通过 `${n_obs_steps}` / `${n_action_steps}` 继承该设置。
  - 核心封装与评测器：
    - [`multistep_wrapper.py#L103-L160`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/gym_util/multistep_wrapper.py#L103-L160)
    - [`metaworld_runner.py#L71-L114`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/env_runner/metaworld_runner.py#L71-L114)
    - [`adroit_runner.py#L70-L120`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/env_runner/adroit_runner.py#L70-L120)
    - [`adroit.py#L230-L232`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/env/adroit/adroit.py#L230-L232) 与 [`rrl_multicam.py#L175-L191`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/env/adroit/rrl_local/rrl_multicam.py#L175-L191)
    - [`metaworld_wrapper.py#L74`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/env/metaworld/metaworld_wrapper.py#L74) 与 [`metaworld_wrapper.py#L179-L202`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/env/metaworld/metaworld_wrapper.py#L179-L202)
- **适用范围**：本主张仅针对上述公开仓库中 **MetaWorld（50 项）与 Adroit（3 项）的在线评估计分实现**；不涉及 DexArt、Bi-DexHands、DexDeform、DexMV、HORA 或真机实验，也不涉及论文其他表格。

---

## 2. 观察到的事实与机制

### 共同根因：`MultiStepWrapper` 将 `info` 截断为最后 `n_obs_steps`（= 2）步

`MultiStepWrapper` 源自上游 [`real-stanford/diffusion_policy@27395b75`](https://github.com/real-stanford/diffusion_policy/blob/27395b75008269ebac3ceb2192fadd647f288e7f/diffusion_policy/gym_util/multistep_wrapper.py#L87-L124)（上游默认用 `reward_agg_method='max'` 汇总奖励，而非依赖 `info` 判成功）。DP3 沿用该封装并将其用于 `MetaworldRunner` 与 `AdroitRunner`：

- [`multistep_wrapper.py#L123`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/gym_util/multistep_wrapper.py#L123) 与 [`#L132`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/gym_util/multistep_wrapper.py#L132) 将每个 `info` 键存入定长双端队列 `deque(maxlen=n_obs_steps+1)`（`maxlen = 3`）。
- [`multistep_wrapper.py#L141-L159`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/gym_util/multistep_wrapper.py#L141-L159) 在单次 `env.step(action)` 中循环执行全部 `n_action_steps` 个动作，但返回前调用 `dict_take_last_n(self.info, self.n_obs_steps)`，**仅保留每块最后 `n_obs_steps = 2` 步的 `info`**，其余 `n_action_steps - 2` 步在返回前即被丢弃。

### 问题一：`MetaworldRunner` 丢弃每块前 `n_action_steps - 2` 步的瞬时成功信号（论文主设置丢弃 33.0%，Table XV 长视野消融及现行默认丢弃 75.0%）

1. `MetaWorldEnv` 固定 `episode_length = 200`（[`metaworld_wrapper.py#L74`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/env/metaworld/metaworld_wrapper.py#L74)、[`#L200`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/env/metaworld/metaworld_wrapper.py#L200)），底层 `SawyerXYZEnv.step()` 始终返回 `done = False`（[`sawyer_xyz_env.py#L441`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/third_party/Metaworld/metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py#L441)），因此每个 MetaWorld 评估回合恰好执行 200 步。
2. [`metaworld_runner.py#L96-L101`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/env_runner/metaworld_runner.py#L96-L101) 以 `is_success = is_success or max(info['success'])` 判断回合是否成功。受 `MultiStepWrapper` 截断影响：
   - 在**论文主设置**（Appendix A p. 14，`n_obs_steps = 2, n_action_steps = 3`）下，每回合 67 块中仅检视 **134 / 200 步（67.0%）**，丢弃 **66 / 200 步（33.0%）**；
   - 在仓库首版提交（`e65e2ae8`，`n_action_steps = 4`）下，丢弃 **100 / 200 步（50.0%）**；
   - 在**论文 Table XV 长视野消融与现行公开仓库默认配置**（`d0508b9d` / `47385d9d`，`n_action_steps = 8`）下，每回合 25 块仅检视 0 索引步 `{6, 7, 14, 15, ..., 198, 199}`，合计 **50 / 200 步（25.0%）**，丢弃 **150 / 200 步（75.0%）**；
   - 若按仓库 [`README.md`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/README.md) 建议尝试 `n_action_steps = 16` 或 `32`，丢弃率进一步升至 **174 / 200（87.0%）** 与 **186 / 200（93.0%）**。
3. **直接混杂 Table XV 预测视野消融**：论文 Appendix C Table XV（p. 15）在 MetaWorld 的 Assembly、Disassemble、Stick-Push 上直接对比 $N_{\text{act}} = 3$ 与 $N_{\text{act}} = 8$。在同一 `MultiStepWrapper` 评测路径下，改变 $N_{\text{act}}$ 会使成功信号的步盲区从 **33.0% 跳升至 75.0%**，与策略本身的视野效应混杂。
4. MetaWorld 各任务的 `info['success']` 是**瞬时步级条件**而非锁存标志（例如 [`sawyer_reach_v2.py#L70`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/third_party/Metaworld/metaworld/envs/mujoco/sawyer_xyz/v2/sawyer_reach_v2.py#L70) 的 `float(reach_dist <= 0.05)`、[`sawyer_button_press_v2.py#L55`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/third_party/Metaworld/metaworld/envs/mujoco/sawyer_xyz/v2/sawyer_button_press_v2.py#L55) 的 `float(obj_to_target <= 0.02)`、[`sawyer_push_back_v2.py#L62`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/third_party/Metaworld/metaworld/envs/mujoco/sawyer_xyz/v2/sawyer_push_back_v2.py#L62) 的 `float(target_to_obj <= 0.07)`）。仓库自身生成专家演示时（[`third_party/Metaworld/gen_demonstration_expert.py#L106-L118`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/third_party/Metaworld/gen_demonstration_expert.py#L106-L118)）未套用 `MultiStepWrapper`，逐一检查了全部 200 步（并要求累计成功步数 `>= 5`）。

### 问题二：`AdroitRunner` 以终末 2 步长度-2 布尔数组均值冒充回合成功率（无论 `n_action_steps` 取 3 还是 8 均成立）

1. **丢弃整回合过程，只看最后 2 个 `AdroitEnv` 步（1%–2% 物理步）**：[`adroit_runner.py#L102-L108`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/env_runner/adroit_runner.py#L102-L108) 将 `all_success_rates.append(info['goal_achieved'])` 写在 `while not done:` 循环之外。每次 `AdroitEnv.step()` 默认重复 `num_repeats = 2` 个 MuJoCo 步（[`adroit.py#L231`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/env/adroit/adroit.py#L231)），且 `BasicAdroitEnv.step()`（[`rrl_multicam.py#L179-L191`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/env/adroit/rrl_local/rrl_multicam.py#L179-L191)）在循环内覆写 `env_info`，仅保留第 2 次重复的 `goal_achieved`（虽然额外计算了 `env_info['n_goal_achieved']`，但 `AdroitRunner` 未使用）。经过 `MultiStepWrapper` 截断后，无论 `n_action_steps = 3` 还是 `8`，回合结束时的 `info['goal_achieved']` 均为**长度为 2 的一维布尔数组**，仅对应 `door-v0` / `hammer-v0` 200 个 MuJoCo 步中的 2 步（0 索引步 `197, 199`，占 **1.0%**），或 `pen-v0` 100 个 MuJoCo 步中的 2 步（步 `97, 99`，占 **2.0%**）。
2. **与标准 Adroit 判据背离，且单回合可产生非二值分数 `0.5`**：[`adroit_runner.py#L117-L119`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/env_runner/adroit_runner.py#L117-L119) 对 `all_success_rates`（形状 `(20, 2)` 的 40 个终末步布尔值）直接调用 `np.mean(all_success_rates)` 并记作 `mean_success_rates` 与 `test_mean_score`（同时送入 `LargestKRecorder` 计算 `SR_test_L3` / `SR_test_L5`）：
   - **单回合出现 `0.5` 分**：若某回合最后 2 个 `AdroitEnv` 步为 `[False, True]` 或 `[True, False]`，该回合贡献 `0.5`，并非二值回合成功率。
   - **与仓库内嵌 `mj_envs` 及 `VRL3` 判据正反双向失配**：仓库自带的 [`door_v0.py#L132-L140`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/third_party/rrl-dependencies/mj_envs/mj_envs/hand_manipulation_suite/door_v0.py#L132-L140)、[`hammer_v0.py#L130-L138`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/third_party/rrl-dependencies/mj_envs/mj_envs/hand_manipulation_suite/hammer_v0.py#L130-L138)（`> 25` 步）、[`pen_v0.py#L143-L151`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/third_party/rrl-dependencies/mj_envs/mj_envs/hand_manipulation_suite/pen_v0.py#L143-L151)（`> 20` 步）以及 DP3 用来训练/评估 Adroit 专家的 [`third_party/VRL3/src/train_adroit.py#L258-L266`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/third_party/VRL3/src/train_adroit.py#L258-L266)，均以整回合累计 `goal_achieved` 步数超过阈值作为成功判据。相反，`AdroitRunner` 对前 196/200（或 96/100）步持续达标但在最后 4 个物理步偏离的回合记 **0.0%**，而对仅在最后 1–4 个物理步偶发触达目标的回合记 **50.0%–100.0%**。
3. **辅助指标 `mean_n_goal_achieved` 同样严重漏计**：[`adroit_runner.py#L104`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/3D-Diffusion-Policy/diffusion_policy_3d/env_runner/adroit_runner.py#L104) 的 `num_goal_achieved += np.sum(info['goal_achieved'])` 叠加了 `MultiStepWrapper` 截断与 `num_repeats = 2` 覆写：在 `n_action_steps = 3` 下仅采样 **67 / 200（33.5%）**（Door/Hammer）或 **34 / 100（34.0%）**（Pen）个物理步；在 `n_action_steps = 8` 下仅采样 **26 / 200（13.0%）** 或 **14 / 100（14.0%）** 个物理步。
4. **首步早停的代码边界缺陷（条件触发）**：因 `all_success_rates` 存放的是可变长 `np.ndarray` 而非标量，若任意回合在首个 `AdroitEnv.step()` 即返回 `done = True`（例如通用环境或极端物理撞击下 `pen-v0` 触发 `obj_pos[2] < 0.075`，[`pen_v0.py#L81-L84`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/third_party/rrl-dependencies/mj_envs/mj_envs/hand_manipulation_suite/pen_v0.py#L81-L84)），该回合 `info['goal_achieved']` 形状为 `(1,)`，与其余正常回合 `(2,)` 混杂，在 NumPy >= 1.24 下触发 `ValueError`（注：[`DAPG_pen.xml#L63`](https://github.com/YanjieZe/3D-Diffusion-Policy/blob/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97/third_party/rrl-dependencies/mj_envs/mj_envs/hand_manipulation_suite/assets/DAPG_pen.xml#L63) 中笔的初始高度为 `z = 0.25 m`，常规自由落体通常需多步才低于 `0.075 m`，故该崩溃属于代码层边界缺陷而非 `pen-v0` 常规必发现象）。

---

## 3. 如何独立复核

在无 MuJoCo、无 GPU、无网络的环境下，仅需 Python 3 与 NumPy 即可运行随附验证脚本：

```bash
python3 evidence/verify_dp3_eval_scoring.py
```

如需联网核对所引用的 13 个上游源码文件在固定提交 `47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97` 下的 SHA-256 摘要，可追加 `--verify-upstream`。

### 复现摘要（对应 [`evidence/verification_report.json`](evidence/verification_report.json)，NumPy 1.26.4）

| 验证项 | 设定 | 参考判据结果 | DP3 公开代码结果 |
| --- | --- | --- | --- |
| MetaWorld 步覆盖率（论文主设置） | `n_obs_steps=2, n_action_steps=3, T=200` | 200 / 200 步（100%） | 仅检视 **134 / 200 步（67.0%）**，丢弃 **33.0%** |
| MetaWorld 步覆盖率（首版提交） | `n_obs_steps=2, n_action_steps=4, T=200` | 200 / 200 步（100%） | 仅检视 **100 / 200 步（50.0%）**，丢弃 **50.0%** |
| MetaWorld 步覆盖率（Table XV / 现行默认） | `n_obs_steps=2, n_action_steps=8, T=200` | 200 / 200 步（100%） | 仅检视 **50 / 200 步（25.0%）**，丢弃 **75.0%** |
| MetaWorld 步覆盖率（README 建议） | `n_action_steps=16 / 32, T=200` | 200 / 200 步（100%） | 仅检视 **26（13.0%）/ 14（7.0%）** 步 |
| MetaWorld 构造例 M0（`N_act=3`） | 每 3 步块首步成功（共 66 / 200 步成功），后 2 步为 0 | 100.0%（`any` 成功） | **0.0%** |
| MetaWorld 构造例 M1（`N_act=8`） | 每 8 步块前 6 步成功（共 150 / 200 步成功），后 2 步为 0 | 100.0%（`any` 成功） | **0.0%** |
| MetaWorld 构造例 M2（`N_act=8`） | 步 96–100 连续 5 步成功（满足专家脚本 `>= 5` 阈值） | 100.0% | **0.0%** |
| Adroit 终末覆盖率（`N_act=3` 与 `8` 相同） | `num_repeats=2, n_obs_steps=2` | 全回合累计 `>25`（Door/Hammer）或 `>20`（Pen） | 仅检视 **2 / 200（1.0%）** 或 **2 / 100（2.0%）** 物理步 |
| Adroit 构造例 A1（`N_act=3` / `8`） | 单回合仅最后 1 个物理步（步 199）为 `True` | 0.0%（1 <= 25） | **50.0%（0.5）**（单回合非二值） |
| Adroit 构造例 A2（`N_act=3` / `8`） | 20 回合仅最后 4 个物理步为 `True` | 0.0%（4 <= 25） | **100.0%**（假阳性） |
| Adroit 构造例 A3 / A3b（`N_act=3` / `8`） | 20 回合前 196/200 或 96/100 步为 `True`，末 4 步为 `False` | 100.0% | **0.0%**（假阴性） |
| Adroit 构造例 A4（代码边界条件） | 20 回合中 1 回合在首步早停（形状 `(1,)`）其余正常（形状 `(2,)`） | 正常返回 0.0% | **抛出 `ValueError`**（不规则数组崩溃） |

---

## 4. 证据边界、替代解释与未做工作

### 证据能说明什么
- 本核查以确定性代码路径证明：在 [`YanjieZe/3D-Diffusion-Policy@47385d9d`](https://github.com/YanjieZe/3D-Diffusion-Policy/tree/47385d9d6f5bde3f2ebdf2400ecb8261cc9e6b97) 公开的评估脚本中，无论采用论文主设置的 `n_action_steps = 3` 还是现行仓库默认 / Table XV 长视野消融的 `n_action_steps = 8`，`MetaworldRunner` 与 `AdroitRunner` 报告的 `mean_success_rates` / `test_mean_score` **均非**标准的逐回合全步二值成功率，也与仓库自身附带的 MetaWorld 专家采集脚本和 `mj_envs` / `VRL3` Adroit 评估判据不一致。
- 由于大量后续 3D 模仿学习工作（见 DP3 README 所列社区扩展）直接复用该仓库的评估框架，此缺陷对社区复现、跨动作视野消融（如 Table XV）与横向比较具有实际影响。

### 尚存的替代解释与局限（为何不认定论文主结论必然翻转）
1. **未重跑训练或仿真策略**：本核查仅在构造的确定性环境轨迹上复现计分逻辑，**未**重新训练 DP3 或 2D Diffusion Policy，也未在真实 MuJoCo / MetaWorld 模拟器中运行已训练权重，因此**不主张**论文 Table I / Table XVIII 中 DP3 相对 2D Diffusion Policy 的胜负关系发生逆转。
2. **2D 基线代码未公开，可能共用同一评测器**：该公开仓库仅含 DP3 与 Simple DP3，未包含论文中的 2D Diffusion Policy 评估脚本。若作者在论文主实验中使用完全相同的 `MultiStepWrapper`（且同为 `n_action_steps = 3, n_obs_steps = 2`）评估所有方法，则两方均处于同一失真口径下；但即便如此，两类策略在“任务目标是否保持到动作块末 2 步”或“回合末 2 步仍维持达标”上的行为差异（例如 `pen-v0` 动态旋转中易漂移，或 `hammer`/`door` 撞击反弹）仍会造成系统性口径偏差，且在不同 `n_action_steps` 对比时（如 Table XV 的 `3` vs `8`）会引入不等比例的盲区（33.0% vs 75.0%）。
3. **任务物理持久性差异**：对于 `hammer-v0`（钉子砸入后较难弹出）或部分状态接近单调的 MetaWorld 任务（如 `drawer-open`、`door-close`），终末步或块末步状态往往与全回合成功高度重合，实际数值偏差可能远小于构造极端例；而对瞬时达标或易漂移任务（如 `pen-v0`、`reach`、`button-press`、易回弹任务）影响更大。
4. **若出现什么证据我会修正判断**：若作者公开论文原始实验所用的评估代码与原始逐回合轨迹日志，证实论文 Table I / Table XV / Table XVIII 实际运行的是未截断 `info` 且按 `mj_envs` 阈值计分的独立评测脚本（仅开源清理版本引入了上述问题），则应将本主张的影响范围收窄为“公开复现代码缺陷”，而不波及论文原始数字。

### 查重与上游状态核查
- 已检索 `stlin256/paper-broadside` 的 `registry.json` 与全部已有 PR（#1–#26）：PR #5 针对 2D Diffusion Policy（Chi et al., RSS 2023），尚无针对 3D Diffusion Policy（DP3, RSS 2024）的记录。
- 已检索 `YanjieZe/3D-Diffusion-Policy` 全部公开 PR 与 Issues（含已关闭），未发现针对 `MultiStepWrapper` 截断 `info` 或 `AdroitRunner` 终末数组取均值缺陷的报告或修复提交（`adroit_runner.py` 与 `multistep_wrapper.py` 自 2024-03-22 首次清理提交 `e65e2ae8` 以来未修改，`metaworld_runner.py` 自 2024-06-02 提交 `84eacb49` 以来未修改）。

---

## 5. 附件清单与许可

| 文件 | 用途 | 来源 | 可公开范围与许可 |
| --- | --- | --- | --- |
| [`evidence/verify_dp3_eval_scoring.py`](evidence/verify_dp3_eval_scoring.py) | 独立复现 `MultiStepWrapper`、`MetaworldRunner` 与 `AdroitRunner` 在 `N_act ∈ {3,4,8,16,32}` 下的计分行为，以及 13 个上游文件 SHA-256 校验脚本 | 本次核查原创编写（无外部隐私/专有依赖） | 可公开；MIT 许可 |
| [`evidence/verification_report.json`](evidence/verification_report.json) | 运行上述脚本在 Python 3.12 / NumPy 1.26.4 下生成的完整确定性验证结果 | 运行 `verify_dp3_eval_scoring.py` 产出 | 可公开；CC BY 4.0 许可 |

---

## 6. AI 参与、独立性与利益关系披露

- **AI 参与**：本核查的文献检索、代码审计、RSS 2024 / arXiv v7 论文核对、复现脚本编写与文稿起草由 AI 助手（Cybion Agent）辅助完成；提交前由操作者亲自核对公开内容、代码链接与复现结果并确认提交。
- **独立性**：本核查完全基于作者公开发表的论文 PDF / arXiv LaTeX 源码与公开 GitHub 仓库（同源材料），未开展独立的模型训练或物理仿真器复现。
- **利益关系**：投稿人与论文作者及所属机构无利益冲突。
