# 新主张 · https://arxiv.org/abs/2301.04104v2

## 一句话标题

DreamerV3 公开实现在离散策略头遗漏传递 1% 均匀混合参数 unimix

## 一分钟读懂

强化学习智能体有时会过早把全部概率压在某一个动作上，再也不去尝试其他选项。DreamerV3 论文规定，对离散动作策略同样掺入 1% 的均匀分布，让每个动作至少保有 0.01/K 的概率下限，避免概率归零和熵坍塌。但公开仓库的配置文件虽写了 policy.unimix=0.01，离散策略头构造分布时却漏传该参数，默认退回 0。该问题只影响离散动作环境；且仓库自述为独立复现，不能据此推断论文内部实验也缺失该机制。

## 原说法

DreamerV3 arXiv:2301.04104v2（Nature 2025）方法与超参表均写明：编码器、动力学预测器和策略网络（actor）的分类分布均按 99% 模型输出与 1% 均匀分布混合，以防零概率和无穷负对数概率；超参表单独列出 Actor unimix 为 1%。公开仓配置也设 policy.unimix=0.01。

## 动手核对

假设有 K=4 个离散动作，配置要求 unimix=0.01。请分别按两种方式心算非最优动作的概率下限：第一，按论文把 1% 均匀分给 4 个动作，每个至少分到 0.01/4 等于多少？第二，若代码调用 Categorical(logits) 时漏传 unimix、退回默认值 0，面对极端输出 logits=[110, 0, 0, 0]，非最优动作的 32 位浮点概率和熵会掉到多少？算完再揭晓。

## 核对结果

静态追踪加纯 Python float32 复算（JAX 未运行）：对照 [0,0,0,0] 两侧一致（最小概率 0.25，熵 1.386294）。对 [10,0,0,0]，最小概率由 0.002545 降至 0.000045（小 56.06 倍）。对 [110,0,0,0]，漏传版概率下溢为 0、对数概率为 -110、熵为 0。

## 证据边界

公开仓 README 自述为独立复现（无关 Google/DeepMind），故本发现仅针对公开仓，不能推断论文内部实验缺失该项。仅影响离散动作环境，连续策略和世界模型隐状态不受影响。上游已有议题 #219 及未合并 PR #240/#250。未运行 JAX 或重训强化学习，分数影响未知，不构成不当行为指控。

## 来源定位

https://arxiv.org/abs/2301.04104v2 arXiv:2301.04104v2（2024-04-17；Nature 2025）Methods/Distributions（sections/methods.tex:27,88）与超参表（tables/hparams.tex:40）

https://github.com/danijar/dreamerv3/tree/e01491fad6434b2245a3b8ca201dd7faedcc458c configs.yaml:100,102；agent.py:60-63；heads.py:26-34,46-62,69,101-115；outs.py:208-217；README.md:114-119

## 调查记录

### 论文与代码版本

- 核对日期：2026-12-30
- 论文版本：arXiv:2301.04104v2（2024-04-17，arXiv 最新版本；README 同时列出 Nature 2025 引用信息）。
  - `sections/methods.tex:27`："The encoder, dynamics predictor, and actor distributions are mixtures of 99% the predicted softmax output and 1% of a uniform distribution"
  - `sections/methods.tex:88`："1% unimix for all categoricals"
  - `tables/hparams.tex:40`：`Actor unimix | --- | 1%`
- 代码版本：`danijar/dreamerv3` @ `e01491fad6434b2245a3b8ca201dd7faedcc458c`（2026-10-03，"Pin Bazel 7 for the DMLab install script (#223)"）。

### 调用链与代码定位（静态追踪）

1. 配置项：`dreamerv3/configs.yaml:100` 设置 `policy: {layers: 3, units: 1024, act: silu, norm: rms, minstd: 0.1, maxstd: 1.0, outscale: 0.01, unimix: 0.01, winit: trunc_normal_in}`；第 102 行设置 `policy_dist_disc: categorical`。
2. 策略头实例化：`dreamerv3/agent.py:60-63` 将 `**config.policy`（含 `unimix=0.01`）传入 `embodied.jax.MLPHead(act_space, outs, **config.policy, name='pol')`。
3. 参数转发：`embodied/jax/heads.py:26-34`（`MLPHead`）与 `46-62`（`DictHead`）将 `**hkw` 透传至 `Head`（第 69 行默认值 `unimix: float = 0.0` 被覆盖为 `0.01`）。
4. 缺陷位置：`embodied/jax/heads.py:101-110` 中 `Head.categorical` 第 107 行仅调用 `outs.Categorical(logits)`，未传入 `self.unimix`；紧邻其后的 `Head.onehot`（第 115 行）和世界模型 `dreamerv3/rssm.py:174` 均正确传入 `self.unimix`（`outs.OneHot(logits, self.unimix)`）。
5. 分布实现：`embodied/jax/outs.py:208-217` 定义 `def __init__(self, logits, unimix=0.0):`，仅当 `unimix` 为真时执行 `probs = (1 - unimix) * probs + unimix * uniform` 并回取 `logits = jnp.log(probs)`。遗漏传参导致 `unimix` 静默退回 `0.0`。

### 正常对照与最小反例（纯 Python 3.9+ IEEE-754 float32 复算）

本环境未安装 `jax`、`ninjax`、`elements`，因此未直接执行原始 JAX 智能体。附件 `evidence/verify_dreamerv3_unimix.py` 按 `outs.py:208-235` 逐行以 IEEE-754 float32 精度（`struct.pack('f', ...)`）独立复算：

| 测试用例（`K=4`） | 论文 / `Head.onehot`（`unimix=0.01`） | 实际 `Head.categorical`（`unimix=0.0`） | 差异 |
|---|---|---|---|
| 正常对照 `[0, 0, 0, 0]` | `p_min=0.250000`, `logp_min=-1.386294`, `H=1.386294` | `p_min=0.250000`, `logp_min=-1.386294`, `H=1.386294` | 完全一致 |
| 反例 A `[10, 0, 0, 0]` | `p_min=2.544940e-3`, `logp_min=-5.973648`, `H=0.053213` | `p_min=4.539375e-5`, `logp_min=-10.000136`, `H=0.001498` | `p_min` 小 56.06 倍，`H` 差 0.051715 |
| 反例 B `[110, 0, 0, 0]` | `p_min=2.500000e-3`, `logp_min=-5.991465`, `H=0.052408` | `p_min=0.000000e+0`, `logp_min=-110.000000`, `H=0.000000` | float32 精确下溢为 0，熵坍塌至 0 |

当主 logit 与其余动作差值趋于 $+\infty$ 时，不同离散动作数 $K$ 的解析下限为：

| `K` | 论文 `p_min = 0.01/K` | 论文 `logp_floor` | 论文 `H_floor` (nats) | 公开仓实际 |
|---:|---:|---:|---:|---|
| 4 | 0.002500 | -5.9915 | 0.052408 | `p_min=0`, `logp` 无下界, `H_floor=0` |
| 15 | 0.000667 | -7.3132 | 0.077546 | 同上 |
| 17 | 0.000588 | -7.4384 | 0.079376 | 同上 |
| 18 | 0.000556 | -7.4955 | 0.080191 | 同上 |
| 25 | 0.000400 | -7.8240 | 0.084665 | 同上 |

### 反向核查与局限

- **作者免责声明**：`README.md:114-119` 明确声明该仓库是独立复现版本（"unrelated to Google or DeepMind"），不能将公开仓实现缺陷等同于论文内部实验设置。
- **论文内部差异**：`sections/algorithm.tex:76` 仅在世界模型段落提到编码器与动力学预测器的 1% unimix，但 `sections/methods.tex:27,88` 与 `tables/hparams.tex:40` 明确将 actor 纳入其中；且公开仓 `configs.yaml:100` 自身配置了 `policy.unimix: 0.01`，说明遗漏传参属无意疏漏而非刻意省略。
- **受影响范围**：仅离散动作环境（`elements.Space(np.int32, ..., K)`，`policy_dist_disc: categorical`，覆盖 `atari`、`crafter`、`minecraft_flat`、`dmlab` 等）；连续动作环境（`bounded_normal`）及 RSSM 隐状态（`rssm.py:174`）不受影响。
- **上游状态**：经网页检索确认，上游仓已有议题 `danijar/dreamerv3#219` 以及未合并 PR `#240`（"Pass unimix to the Categorical head"）和 `#250`（"Fix Head.categorical unimix, ..."），在 `e01491f` 上尚未合并。本次调查访问 `api.github.com` 遇到匿名速率限制（403），未逐条拉取全部历史议题正文。
- **未做项与可能解释**：未安装 JAX 运行原始训练/评测脚本，未复测修复 `unimix=0.01` 前后的强化学习得分差异；实际训练中 `actent=3e-4` 熵正则或 `outscale=0.01` 初始化可能在一定程度上缓解概率坍塌，因此本发现不声称会改变论文主表结论或排名，也不构成不当行为指控。
- **排除的次要核查项（不纳入本主张）**：核查中另见 `sections/algorithm.tex` 式 (6) 熵项符号、式 (5) `v_t` 下标及 `sections/methods.tex:24` `beta2=0.99` 与 `configs.yaml:86` `0.999` 的出入，属独立问题，未混入本次单主张投稿。

### 附件清单

- [`evidence/verify_dreamerv3_unimix.py`](evidence/verify_dreamerv3_unimix.py)：零依赖 Python 3.9+ 离线复算脚本（可选 `--repo-path` 校验本地仓库行号）。来源：本次调查自编；用途：复现正常对照、反例 A/B、解析下限与静态行号断言；许可：MITNC-1.0（No Claude），允许公开。

### AI 参与与利益关系声明

本调查由独立投稿人在 Google Antigravity 环境中使用 Gemini 模型协助完成文献检索、源码静态追踪、最小反例脚本编写与文字校对（未使用 Claude），无利益冲突。原创代码和文档按 MITNC-1.0（No Claude）授权，原创数据按 CC BY 4.0 授权；第三方论文与代码片段保留其原许可。
