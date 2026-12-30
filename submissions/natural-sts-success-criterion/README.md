# 论文 §3 的 balanced success 判据缺少公开评估代码强制要求的「捕获点在足底支撑凸包内」条件

## 对象与查重

- 论文：Singh, Ashtekar, Dutta, *Natural Sit-to-Stand Motion Synthesis For Humanoids via Guided Assistance Curricula and Staged Rewards*，arXiv:2608.20823v1（2026-08-21 提交），§3 *Results and Discussion* 判据段。固定链接：[abs](https://arxiv.org/abs/2608.20823v1) · [HTML](https://arxiv.org/html/2608.20823v1)
- 对照代码：作者公开仓库 `meetpal644/Sit-to-Stand-Motion-Synthesis-For-Humanoids`，固定提交 `3dddc2d24f80db10464195f47725c49b751e102a`（2026-07-02）：
  - [`g1_sit_eval.py`](https://github.com/meetpal644/Sit-to-Stand-Motion-Synthesis-For-Humanoids/blob/3dddc2d24f80db10464195f47725c49b751e102a/g1_sit_eval.py#L336-L344)（判据常量 L56、L62–64；`held_cp` L340；`balanced` L341–344）
  - [`README.md`](https://github.com/meetpal644/Sit-to-Stand-Motion-Synthesis-For-Humanoids/blob/3dddc2d24f80db10464195f47725c49b751e102a/README.md#L226-L235)：L77 将 `eval_full.json` 标为「`# reference eval used in the paper (97.8%, 50 resets/lane)`」（[L77](https://github.com/meetpal644/Sit-to-Stand-Motion-Synthesis-For-Humanoids/blob/3dddc2d24f80db10464195f47725c49b751e102a/README.md#L77)）；L226–235 为 *Metric Definitions*
  - [`models_g1_sit_gen_best/eval_full.json`](https://github.com/meetpal644/Sit-to-Stand-Motion-Synthesis-For-Humanoids/blob/3dddc2d24f80db10464195f47725c49b751e102a/models_g1_sit_gen_best/eval_full.json)（结果文件）
  - [`models_g1_sit_gen_best/run_meta.json`](https://github.com/meetpal644/Sit-to-Stand-Motion-Synthesis-For-Humanoids/blob/3dddc2d24f80db10464195f47725c49b751e102a/models_g1_sit_gen_best/run_meta.json)
  - [`models_g1_sit_genbest_v2/eval_full_n40.json`](https://github.com/meetpal644/Sit-to-Stand-Motion-Synthesis-For-Humanoids/blob/3dddc2d24f80db10464195f47725c49b751e102a/models_g1_sit_genbest_v2/eval_full_n40.json)
- 查重（2026-12-29）：已登记 `registry.json` 的 30 条为 PLOS ONE 撤稿档案；PR #1/#5/#6/#7/#19 涉及机器人与具身智能，均非本文。未发现同问题投稿。

## 论文具体说了什么

§3 原文：

> A trial is a *balanced success* only if, over the final second, the head stays above the gate, horizontal COM speed < 0.15 m/s, and trunk tilt < 0.4 rad; a fall before timeout is a failure. Success/fall use all 50×8=400 trials; other means exclude early-terminated trials.

据此，成功需满足三项必要条件（头部高度、COM 水平速度、躯干倾角）且未在超时前跌倒。全文未出现「capture point」「convex hull」「1.2706」等判据要素（仅 §2 背景提及 ZMP/COP 应位于支撑多边形内、§2.2 用支撑包络质心做奖励塑形，均未列为成功判据）。

## 公开材料给出什么

同一评估协议下，代码把「捕获点在足底支撑凸包内」作为成功的**必要条件**之一：

- `g1_sit_eval.py` 常量：`GATE = 1.2706`、`HOLD_S = 1.0`、`V_MAX = 0.15`、`TILT_MAX = 0.4`；
- `run_episode()` 中：`cp = com[:2] + com_vel_xy / omega`，`cp_in = point_in_hull(cp, hull)`，其中 `hull = convex_hull_xy(foot_corners(mj_data))`；在最后 `hold_window`（1 s）上计算 `held_cp = np.array(cp_in_hist[-w:], dtype=bool)`；
- 成功判定：`balanced = (bool(np.all(held_head) and np.all(held_v) and np.all(held_tilt) and np.all(held_cp)) and reason == "timeout")`。
- `README.md` 的 *Metric Definitions* 同步列出 5 项条件，第 5 条为「**Capture point in support:** the capture point lies inside the convex hull of the foot contacts」，并给出头部高度门限 `1.2706 m`（站立头高 `1.3236 m` 的 96%）、末端持续 ≥ 1.0 s。

即：在版本 V（arXiv:2608.20823v1）、条件 C（确定性、无力辅助、每椅位 50 次重置、8 椅位、`beta=0.6`）下，论文文字给出的成功判据为 3 项，而同仓库的公开评估代码实际执行 4 项（另加超时未跌倒）。

## 如何核对

1. 读论文 §3 判据句与代码 [`g1_sit_eval.py` L336–344](https://github.com/meetpal644/Sit-to-Stand-Motion-Synthesis-For-Humanoids/blob/3dddc2d24f80db10464195f47725c49b751e102a/g1_sit_eval.py#L336-L344) 的 `balanced = ...`，逐项对照。
2. 核对随附 [`eval_full.json`](https://github.com/meetpal644/Sit-to-Stand-Motion-Synthesis-For-Humanoids/blob/3dddc2d24f80db10464195f47725c49b751e102a/models_g1_sit_gen_best/eval_full.json)（同一提交）：8 条 lane 的 `balanced_success_mean` 分别为 0.92 / 0.96 / 0.96 / 1.00 / 1.00 / 1.00 / 1.00 / 0.98，均值 `overall_success = 0.9775`，`fell_mean` 合计 9/400 = 2.25%；与论文 Table 3 的 97.8% / 2.2% 一致。其余指标按非终止回合（391 次）复算：action jitter 1.535、S_q 0.963、Energy 115.6 J、t_stand 3.54 s、DoF jitter 0.105，也与 Table 3 逐项吻合。**随附汇总与 Table 3 吻合，实际运行版本待确认**：作者在 [`README.md` L77](https://github.com/meetpal644/Sit-to-Stand-Motion-Synthesis-For-Humanoids/blob/3dddc2d24f80db10464195f47725c49b751e102a/README.md#L77) 声明该文件是「reference eval used in the paper (97.8%, 50 resets/lane)」，但公开材料中没有把该次 Table 3 运行与提交 `3dddc2d` 关联的运行日志、校验和或 commit 引用；若要保留确切归因，需作者补充此类记录。
3. 逐 lane 对照 `n_trials × balanced_success_mean` 与 `nonterminated_n`：各 lane 乘积依次为 46、48、48、50、50、50、50、49，与 `nonterminated_n`（46 / 48 / 48 / 50 / 50 / 50 / 50 / 49）逐 lane 相等，合计 391；其余 9 次为 `fell`（4 / 2 / 2 / 0 / 0 / 0 / 0 / 1），合计 400。该代码版本中 `balanced` 要求 `reason == "timeout"`，`fell` 定义为 `reason in ("floor", "roll", "pitch")`，二者互斥，成功集合是非终止集合的子集。逐 lane 基数相等意味着：**若随附汇总由该实现生成，391 次非终止回合全部为成功，400 次中没有「其余条件均通过、仅因 `held_cp` 失败」的回合**。
4. 由此，在上述前提下，捕获点条件在该份评估中没有改变成功/失败计数；论文 §3 与代码的差异属于判据表述不全，不改变该份汇总的 97.8%。

## 证据能说明什么，还有什么解释可能

- 能说明的：论文 §3 只用 `only if` 列出三项必要条件，未提及捕获点；固定版本的公开评估代码还要求末 1 s 内每步 `cp_in` 为真（`np.all(held_cp)`）。仅看 §3 无法还原公开实现的全部判据。按 METHODOLOGY 属于「可复现性 / 数值与统计」的口径问题。
- 影响到什么程度：在「随附 `eval_full.json` 由该代码实现生成」的前提下，400 次试验中无一次因捕获点条件单独失败（391 次非终止全部成功，9 次为跌倒），因此该条件未改变这份汇总的 97.8%；差异限于判据描述与复现说明，不表明结果虚高，也没有证据显示结果有误。
- **仍不能说明的**：原 Table 3 实际运行版本与提交 `3dddc2d` 的对应关系（缺运行日志、校验和或 commit 引用）；上述「0 例」结论不适用于另一 seed 的 `genbest_v2`（40 resets/lane）与 4 组消融实验（其权重与训练代码未公开，未纳入本次核对）。
- 可能的替代解释：作者在论文中简写了判据，或截稿前收紧判据而未同步正文；若作者在后续版本或公开声明中补齐捕获点条件，本主张应相应修正或撤回。若随附汇总并非由该版本代码生成（例如更早版本的判据或落盘逻辑不同），上述「0 例」推算不成立，需以逐回合计数或运行版本记录为准。

## 核对范围、工具参与与许可

- 亲自核对：论文 arXiv HTML 全文（v1）；仓库固定提交 `3dddc2d...` 的文件树、`g1_sit_eval.py`、`README.md`、`models_g1_sit_gen_best/eval_full.json`、`models_g1_sit_gen_best/run_meta.json`、`models_g1_sit_genbest_v2/eval_full_n40.json`；上述逐 lane 对账与复算。
- 未做的实验：未安装 MuJoCo 环境实际重跑 400 次评估；上述数值核对基于随附 `eval_*.json` 与源码静态检查。
- AI 参与：本次调查由 AI 辅助完成检索、源码比对与数值复算，由操作者核对后投稿。
- 利益关系：与论文作者、机构及目标仓库无利益关系；不向第三方举报，不自行合并或批量投递。
- 许可：本投稿为原创文档，按 [MITNC-1.0（No Claude）](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 提供；原创数据按 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 提供。引用的论文与作者仓库材料保留原许可，仅以固定链接引用。
- 附件：无新增附件，全部依据固定提交与 arXiv 版本链接，可公开核验。引用时请一并给出 PIR 编号、相关 EVID、记录链接与访问日期，并直接引用原论文与代码。
