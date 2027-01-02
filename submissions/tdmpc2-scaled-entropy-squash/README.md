# 新主张 · https://arxiv.org/abs/2310.16828v2

## 一句话标题

先除再乘抵消了动作压缩修正项，TD-MPC2 现行代码的策略熵对动作饱和失灵

## 一分钟读懂

TD-MPC2 用双曲正切（tanh）把机器人动作压进 [-1, 1]，并加入“策略熵”（衡量动作随机性）防止动作锁死在边界。但 2024 年 12 月重构后的官方代码里，优化所用的缩放熵先除以压缩后对数概率、再乘回同一项，约掉了动作压缩的概率修正项。PyTorch 实测 1 维反例（均值 2、标准差 1）：动作贴近边界 0.964 时，真实压缩熵降至 -1.731，代码项却仍为 +0.919、均值梯度为 0。问题在论文发表后引入，未重训模型，得分影响未知。

## 原说法

TD-MPC2（ICLR 2024，arXiv:2310.16828v2 第 3.1 节与附录 A）引用 SAC，以最大熵目标训练策略先验。官方提交 332f19e 在 world_model.py 先算高斯对数概率，经 math.squash 减去 tanh 雅可比项，再将 scaled_entropy 送入 tdmpc2.py 第 226 行策略损失。

## 动手核对

取 1 维动作（d=1），设 μ=2、σ=1、ε=0：压缩前 L0 = -0.5·ln(2π) ≈ -0.919；因 tanh(2) ≈ 0.964，雅可比项 J = ln(1-0.964²+10⁻⁶) ≈ -2.650，压缩后 L1 = L0-J ≈ +1.731。请算两式：真实压缩熵 -L1 是多少？代码式 -L1·L0/(L1+10⁻⁸) 约等于多少？再设 μ=0 对比。

## 核对结果

调官方 math.py（PyTorch float32）按 world_model.py:168-184 实测：μ=0 两项均为 +0.9189；μ=2 时真实压缩熵与旧版 fb07cda 降至 -1.7311（均值梯度 -1.928），现行代码仍为 +0.9189、均值梯度为 0；μ=1.033443 极点附近均值梯度反号至 +28.35。

## 证据边界

该回归由 2024 年 12 月重构（32fc2bd/e452ca7）引入，晚于 ICLR 2024 论文发表，故不能推翻原论文主表成绩；作者在 issue #44 已确认初衷是匹配旧版，上游另有未合并修复 PR #95。若刻意不用压缩雅可比，也不应除以 L1+10⁻⁸ 引入极点。本次未重训完整强化学习，得分影响未知，且不指向不当行为。

## 来源定位

https://arxiv.org/abs/2310.16828v2 ICLR 2024 v2 第 4 页第 3.1 节式(4)与第 16 页附录 A；https://github.com/nicklashansen/tdmpc2/blob/332f19e4aba4bffe2dc736f45ea7f7bdc585903a/tdmpc2/common/world_model.py#L168-L185 提交 332f19e 的 pi()、math.py#L16-L29 与 tdmpc2.py#L219-L226；上游见 https://github.com/nicklashansen/tdmpc2/issues/44 与 https://github.com/nicklashansen/tdmpc2/pull/95

## 调查记录

### 论文、版本与查重

- 核查日期：2027-01-02。
- 论文版本：Nicklas Hansen、Hao Su、Xiaolong Wang，《TD-MPC2: Scalable, Robust World Models for Continuous Control》（ICLR 2024）；`arXiv:2310.16828v1`（2023-10-25）、`arXiv:2310.16828v2`（2024-03-21，ICLR 2024 正式版，全文已下载并核对第 4、16、27–29 页）。
- 官方代码版本：`nicklashansen/tdmpc2` 主分支固定提交 `332f19e4aba4bffe2dc736f45ea7f7bdc585903a`（2026-10-02）；同时核对 2024-12-03 重构提交 `32fc2bdf934004ac2e87ff60debdfd186ae9ed15`、2024-12-24/25 提交 `804f9b39` / `db186533` / `e452ca75` 及重构前提交 `fb07cda`。
- 查重：核对登记库（258 条案件）、`submissions/` 与 175 条开放 PR 及历史 PR 检索（关键词 `tdmpc`、`2310.16828`），均无重复记录。
- 可证伪预期与推翻条件：预期 `WorldModel.pi` 返回并送入 `TDMPC2.update_pi` 的 `info["scaled_entropy"]` 在代数上约去了 `math.squash` 的 `tanh` 雅可比项，且在 `log_prob = -1e-8` 处产生极点。若上游已在默认配置中改用 `info["entropy"]`、或后续代码对 `scaled_entropy` 补回 `tanh` 雅可比且移除 `/(log_prob + 1e-8)`，则推翻本质疑。

### 关键公式复推

令策略网络对压缩前动作 $u = \mu + \sigma \odot \epsilon$（$\epsilon \sim \mathcal{N}(0, I_D)$）输出维度为 $D$ 的均值 $\mu$ 与对数标准差 $\log\sigma$，经 $a = \tanh(u) \in (-1, 1)^D$ 映射到有界动作空间。按 Haarnoja 等（2018，SAC 式 21）与 `tdmpc2/common/math.py` 第 16–29 行：

1. 压缩前高斯对数密度（`math.gaussian_logprob`）：
   $$L_0 = \sum_{i=1}^{D}\left(-\frac{1}{2}\epsilon_i^2 - \log\sigma_i - \frac{1}{2}\log(2\pi)\right)$$
   注意 $L_0$ **不依赖均值 $\mu$**（$\partial L_0 / \partial \mu_i = 0$）。
2. `tanh` 压缩雅可比对数行列式与压缩后对数密度（`math.squash`）：
   $$J = \sum_{i=1}^{D}\log\!\left(\operatorname{ReLU}(1 - \tanh^2(u_i)) + 10^{-6}\right) \le 0, \qquad L_1 = L_0 - J$$
   真实压缩高斯单样本熵估计（即日志项 `info["entropy"]`）为 $H_{\text{squash}} = -L_1 = -L_0 + J$，其对均值 $\mu_i$ 的偏导为：
   $$\frac{\partial H_{\text{squash}}}{\partial \mu_i} = \frac{\partial J}{\partial \mu_i} = \frac{-2\tanh(u_i)\,(1 - \tanh^2(u_i))}{1 - \tanh^2(u_i) + 10^{-6}}$$
   当 $u_i > 0$ 时该偏导严格为负，在最大化熵时把 $\mu_i$ 拉离边界，抑制 `tanh` 饱和。
3. 现行代码实际优化项（`world_model.py` 第 171–184 行，设有效动作维为 $d$，$\varepsilon = 10^{-8}$）：
   $$H_{\text{code}} = -L_1 \cdot \frac{d \cdot L_0}{L_1 + \varepsilon} = -d \cdot L_0 \cdot \frac{L_1}{L_1 + \varepsilon}$$
   由此直接推出两点差异：
   - ==雅可比项抵消==：凡 $|L_1| \gg 10^{-8}$，$\frac{L_1}{L_1+\varepsilon} \approx 1$，故 $H_{\text{code}} \approx -d \cdot L_0$，刚在 `world_model.py:176` 算出的 `tanh` 雅可比修正项 $J$ 被约去。其对 $\mu_i$ 的解析导数为
     $$\frac{\partial H_{\text{code}}}{\partial \mu_i} = \frac{d \cdot L_0 \cdot \varepsilon}{(L_1 + \varepsilon)^2}\frac{\partial J}{\partial \mu_i}$$
     在 `float32` 常规训练精度下，当 $|L_1| \sim O(1)$ 时 `L1 + 1e-8` 舍入为 `L1`，自动微分结果精确为 `0.0`；在 `float64` 下亦衰减 8 个数量级，且当 $L_0 < 0$ 时符号反转。
   - ==内点极点奇异==：由于 $L_0$ 可取负值而 $-J \ge 0$ 随 $|u|$ 连续递增，常规动作内部存在 $L_1 = -\varepsilon$ 的零点。对 $d=1, \sigma=1, \epsilon=0$，$L_0 = -0.91893852$，解 $1 - \tanh^2(u^*) + 10^{-6} = e^{L_0 + 10^{-8}}$ 得 $u^* \approx 1.03342853$（对应执行动作 $\tanh(u^*) \approx 0.775280$，远未贴边）。在该点附近 $H_{\text{code}}$ 穿过垂直渐近线，梯度按 $(L_1 + 10^{-8})^{-2}$ 发散且与真实压缩熵梯度反号。

### 代码调用路径（固定提交 `332f19e4`）

- 入口与默认配置：`tdmpc2/train.py:27` → `tdmpc2/trainer/online_trainer.py:122`（或 `offline_trainer.py:78`）→ `TDMPC2.update()`（`tdmpc2/tdmpc2.py:349`）→ `TDMPC2._update()`（`tdmpc2/tdmpc2.py:313`）→ `TDMPC2.update_pi()`（`tdmpc2/tdmpc2.py:219,226`）。默认 `tdmpc2/config.yaml:45-47` 设 `log_std_min: -10`、`log_std_max: 2`、`entropy_coef: 1e-4`。
- 策略损失：`tdmpc2/tdmpc2.py:226` 执行 `pi_loss = (-(self.cfg.entropy_coef * info["scaled_entropy"] + qs).mean(dim=(1,2)) * rho).mean()`。日志记录的 `info["entropy"]`（`tdmpc2.py:234`）不参与反向传播，参与优化的是 `info["scaled_entropy"]`。
- 抵消位置：`tdmpc2/common/world_model.py:168` 计算压缩前 `log_prob`；第 171–172 行计算 `scaled_log_prob = log_prob * size`；第 176 行经 `math.squash` 将局部变量 `log_prob` 覆写为压缩后 $L_1$；第 178 行计算 `entropy_scale = scaled_log_prob / (log_prob + 1e-8)`；第 184 行写入 `"scaled_entropy": -log_prob * entropy_scale`。

### 正常对照、最小反例与实测核查

本环境已安装 PyTorch `2.11.0+cu128`（未安装 `tensordict`/`torchrl`），因此验证脚本 [`evidence/verify_tdmpc2_entropy.py`](evidence/verify_tdmpc2_entropy.py) 直接导入官方仓 `tdmpc2/common/math.py` 的 `gaussian_logprob` 与 `squash` 函数，并断言校验 `world_model.py:168-184` 源码行后按原式执行前向与反向传播（静态追踪覆盖 `train.py` 到 `update_pi` 的调用链；数值与梯度为真实 PyTorch 实测，并在 `float64` 下用步长 $h=10^{-7}$ 的中心差分复核自动微分，完全一致）。完整结果见 [`evidence/verify_results.csv`](evidence/verify_results.csv)：

| 样例（均为 `float32`，除标注外） | `tanh(u)` | 真实压缩熵 `info["entropy"]` | 旧版 `fb07cda` | 现行 `scaled_entropy` | `∂(真实熵)/∂μ` | `∂(现行代码)/∂μ` | `∂(真实熵)/∂log_std` | `∂(现行代码)/∂log_std` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 正常对照（`d=1, μ=0, log_std=0, ε=0`） | `0.0000` | [[蓝\|`+0.9189`]] | `+0.9189` | [[蓝\|`+0.9189`]] | `0.0000` | `0.0000` | `+1.0000` | `+1.0000` |
| 反例 A：饱和均值（`d=1, μ=2, log_std=0, ε=0`） | `0.9640` | `-1.7311` | `-1.7311` | [[橙\|`+0.9189`]] | `-1.9280` | [[橙\|`0.0000`]] | `+1.0000` | `+1.0000` |
| 反例 B：强饱和（`d=1, μ=5, log_std=0, ε=0`） | `0.9999` | `-7.6895` | `-7.6895` | [[橙\|`+0.9189`]] | `-1.9889` | [[橙\|`0.0000`]] | `+1.0000` | `+1.0000` |
| 反例 C：大方差采样（`d=1, μ=0, log_std=1, ε=1`） | `0.9913` | `-1.6400` | `-1.6400` | [[橙\|`+2.4189`]] | `-1.9825` | [[橙\|`0.0000`]] | `-4.3891` | [[橙\|`+1.0000`]] |
| 反例 D：极点附近（`d=1, μ=1.033443, log_std=0, ε=0`） | `0.7753` | `-0.00002` | `-0.00002` | `+0.9185` | `-1.5506` | [[橙\|`+28.346`]] | `+1.0000` | [[橙\|`-17.282`]] |
| 高维任务维数（`d=38, μ=2, log_std=0, ε=0`） | `0.9640` | `-65.7800` | `-65.7800` | [[橙\|`+1326.95`]] | `-1.9280` | [[橙\|`0.0000`]] | `+1.0000` | `+38.0000` |

注：`float64` 中心差分复核（$h=10^{-7}$）：在 $\mu=2.0$ 处，自动微分得 `+5.912608e-09`、中心差分得 `+5.551115e-09`（受 `float64` 尾数抵消影响同量级）；在 $u^* - 10^{-5}$ 处，自动微分得 `+5.926511e+01`、中心差分得 `+5.927104e+01`。在 $u^* \pm 10^{-6}$（`float64`）处，`∂(scaled_entropy)/∂μ` 升至 `+5.9265e+03`。

### 反向验证、版本演进与上游回应

1. **Git 历史回溯**：在 2024-12-03 重构提交 `32fc2bdf`（"refactor policy"）之前的旧版 `fb07cda` 中，`math.gaussian_logprob` 先将压缩前项乘以动作维数 `size`，随后 `math.squash` 减去 `tanh` 雅可比项，再把完整 `log_pi` 送入 `pi_loss`，因此 [[绿|ICLR 2024 论文发表时的旧代码保留了 tanh 雅可比修正项]]。`32fc2bdf` 拆分日志熵与缩放熵时引入 `scaled_log_prob / log_prob`；2024-12-25 提交 `db186533` 曾短时改为 `"scaled_entropy": -scaled_log_prob`，6 分钟后 `e452ca75` 又改回 `entropy_scale = scaled_log_prob / (log_prob + 1e-8)` 与 `-log_prob * entropy_scale`，并沿用至 `HEAD 332f19e4`。
2. **上游讨论与作者回应**：`nicklashansen/tdmpc2#76`（"Question about the entropy term in the policy loss"，已关闭）与 `#44`（"Log prob computation in TDMPC2"）讨论了同一公式。第一作者 Nicklas Hansen 在 `#44` 回复确认：`I indeed intended for the updated pytorch implementation to match the original. If that is not the case then it definitely should be fixed :-) That said, I suspect that any performance difference should be relatively small.`。另社区贡献者于 2026-10-06 提交了修复 PR `#95`（"Preserve the tanh Jacobian in the dimension-scaled policy entropy"），截至 2027-01-02 仍为开放未合并状态。
3. **最强替代解释**：是否可能作者本就不希望在 `scaled_entropy` 中保留 `tanh` 雅可比？此解释与两处直接证据冲突：（a）作者在 `#44` 明确表示重构目标与保留雅可比的旧版一致；（b）即使刻意去掉雅可比，也只需写 `-scaled_log_prob`，先除以 `log_prob + 1e-8` 再乘回 `-log_prob` 毫无必要且引入了 `L1 = -1e-8` 极点。
4. **排除的次要观察（不混入本主张）**：（a）论文 v2 第 4 页式 (4) 在“maximize”语境下将熵项写为 `- βH`，与文字“maximum entropy”及代码最大化的符号相反，属独立排版符号问题；（b）多任务模式下 `world_model.py:160-168` 将未用动作维置零后仍传入 `gaussian_logprob`，每条未用维贡献常数 `-0.9189385`。两项均不纳入本稿主主张。

### 结论边界与未做项

- 本发现仅说明 `nicklashansen/tdmpc2` 自 2024-12-03（`32fc2bdf`）至 `332f19e4` 的官方代码中，`scaled_entropy` 的代数抵消会消除 `tanh` 雅可比修正项并引入 `L1 = -1e-8` 极点。
- **未做项**：未安装 `tensordict`/`torchrl` 及 MuJoCo/DMControl 环境重跑多随机种子强化学习训练，因此无法量化修复前后各基准任务的回报差异；且由于原论文发表早于 2024-12 重构，本发现不构成对原论文主表成绩或排名的推翻。

### 附件清单

- [`evidence/verify_tdmpc2_entropy.py`](evidence/verify_tdmpc2_entropy.py)：PyTorch 最小复现脚本（支持 `--repo-path` 导入官方 `math.py` 并校验 `world_model.py` 行号，也支持离线复算）。来源：本次调查自编；用途：复现正常对照、反例 A–D、高维对照与中心差分复核；许可：MITNC-1.0（No Claude），允许公开。
- [`evidence/verify_results.csv`](evidence/verify_results.csv)：由上述脚本在官方 `332f19e4` 代码上实测生成的 9 组数值与梯度记录。来源：脚本实测输出；用途：表格与曲线数据依据；许可：CC BY 4.0，允许公开。
- [`evidence/make_figure.py`](evidence/make_figure.py)：绘图脚本，基于相同 PyTorch `float32` 实测数据生成配图并输出选区坐标。来源：本次调查自编；用途：复现配图；许可：MITNC-1.0（No Claude），允许公开。
- [`evidence/entropy_cancellation.png`](evidence/entropy_cancellation.png)：策略熵值与均值梯度对比图（已去除元数据）。来源：投稿人自绘，原创数据；用途：展示 `μ=0` 对照、`μ=2` 抵消差异与 `μ*≈1.033` 极点；许可：CC BY 4.0，允许公开。

### AI 参与与利益关系

本调查由操作者在 Google Antigravity 环境中使用 Gemini 模型协助完成文献核对、源码追踪、Git 历史回溯、PyTorch 验证脚本编写、绘图与行文校对（未使用 Claude），拟公开内容须经操作者亲自核对确认。投稿人与 TD-MPC2 论文作者及仓库维护者无利益关系。

## 证据摘抄

### 原文 · 文本
来源 https://arxiv.org/abs/2310.16828v2
定位 arXiv:2310.16828v2（ICLR 2024）第 16 页附录 A，Policy prior 段
批注 论文将策略先验明确定义为引用 SAC（Haarnoja 等 2018）的最大熵策略，在有界连续动作空间中依赖 tanh 压缩后的策略熵。
~~~
The policy prior of TD-MPC2 is trained with ⟦maximum entropy RL (Ziebart et al., 2008; Haarnoja et al., 2018)⟧, whereas the policy prior of TD-MPC is trained as a deterministic policy with Gaussian noise applied to actions.
~~~

### 对照 · 代码
来源 https://github.com/nicklashansen/tdmpc2/blob/332f19e4aba4bffe2dc736f45ea7f7bdc585903a/tdmpc2/tdmpc2.py#L219-L226
定位 nicklashansen/tdmpc2 · 332f19e · tdmpc2/tdmpc2.py 第 219–226 行（update_pi）
批注 策略损失实际优化的是 info["scaled_entropy"]，而非仅用于日志记录的压缩熵 info["entropy"]。
~~~
		action, info = self.model.pi(zs, task)
		qs = self.model.Q(zs, action, task, return_type='avg', detach=True)
		self.scale.update(qs[0])
		qs = self.scale(qs)

		# Loss is a weighted sum of Q-values
		rho = torch.pow(self.cfg.rho, torch.arange(len(qs), device=self.device))
		pi_loss = (-(self.cfg.entropy_coef * ⟦info["scaled_entropy"]⟧ + qs).mean(dim=(1,2)) * rho).mean()
~~~

### 差异 · 代码
来源 https://github.com/nicklashansen/tdmpc2/blob/332f19e4aba4bffe2dc736f45ea7f7bdc585903a/tdmpc2/common/world_model.py#L168-L185
定位 nicklashansen/tdmpc2 · 332f19e · tdmpc2/common/world_model.py 第 168–185 行（WorldModel.pi）
批注 scaled_log_prob 在 squash 前算出；第 178 与 184 行先除以压缩后 log_prob+1e-8 再乘回 -log_prob，抵消了第 176 行的 tanh 雅可比修正项并引入极点。
~~~
		log_prob = math.gaussian_logprob(eps, log_std)
		size = eps.shape[-1] if action_dims is None else action_dims
		scaled_log_prob = log_prob * size
		action = mean + eps * log_std.exp()
		mean, action, log_prob = math.squash(mean, action, log_prob)

		⟦entropy_scale = scaled_log_prob / (log_prob + 1e-8)
		info = TensorDict({
			"mean": mean,
			"log_std": log_std,
			"action_prob": 1.,
			"entropy": -log_prob,
			"scaled_entropy": -log_prob * entropy_scale,
		})⟧
~~~

### 差异 · 图片
来源 https://github.com/nicklashansen/tdmpc2/blob/332f19e4aba4bffe2dc736f45ea7f7bdc585903a/tdmpc2/common/world_model.py#L168-L185
定位 基于 332f19e 官方 math.py 与 world_model.py 实测重绘（d=1, σ=1, ε=0, float32）
批注 框内为 μ=2 饱和区对照：动作 tanh(2)=0.964 时真实压缩熵降至 -1.731，而代码优化项仍停在 +0.919，tanh 雅可比项被完全抵消。
配图 evidence/entropy_cancellation.png
选区 25.5 30.9 19.5 33.0

## 互动配图

![全程显示 · TD-MPC2 官方代码 332f19e 中 scaled_entropy 与真实压缩熵及均值梯度对比，PyTorch float32 实测数据，投稿人自绘，CC BY 4.0，允许公开](evidence/entropy_cancellation.png)
