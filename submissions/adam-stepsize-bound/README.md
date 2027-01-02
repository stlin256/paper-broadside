# 纠错 · arXiv:1412.6980（Adam: A Method for Stochastic Optimization）

## 一句话标题

Adam 原论文 §2.1 步长上界断言失效：闭式推导与数值反例证明可超出设置上限 α

## 一分钟读懂

Adam 是深度学习最常用的优化器。原论文 §2.1 说：设 ε=0 时每步的有效步长（真正改变参数的那一步）有个上界，常见配置下不超过学习率 α。数学推导与数值核对表明这句不成立：在 β1=0.9、β2=0.98 时，可构造的梯度序列让有效步长达到约 1.70α，即超出所设上限约七成。这意味着论文所说的“以 α 为半径的信任域”并非总成立。

## 原说法

v9 §2.1：设 ε=0，有效步长 |Δt|=α·m̂t/√v̂t 有两个上界——Case A（(1−β1)>√(1−β2)）为 α(1−β1)/√(1−β2)，否则（Case B，含等号）为 |Δt|<α。并称这使 α 设出参数空间里的信任域。

## 动手核对

打开 arxiv.org/pdf/1412.6980v9 第 2–3 页 §2.1，找到“当 (1−β1)=√(1−β2) 时 |m̂t/√v̂t|<1 因此 |Δt|<α”这句。取 β1=0.9、β2=0.99（正好满足等号），梯度取 g1=10/11、g2=1，手算第 2 步的 m̂、v̂ 与 |Δ2|/α，看是否超过 1。

## 核对结果

实测与有理数精确复算一致：|Δ2|/α=√(3980/3971)≈1.00113>1，Case B 上界被证伪。延长序列越界更明显：β1=0.9、β2=0.98 时 t=300 步达 1.696α；β1=0.95、β2=0.9 时 t=1000 步达 11.63α。

## 证据边界

反例是按柯西不等式构造的最坏梯度序列，未在真实训练中出现，不能据此推断 Adam 的收敛性或性能。ε>0 只按梯度尺度略缩小比值，不改变结论。若作者原意是“常见情形约等于 α”而非严格上界，这可归为措辞而非算法错误。

## 来源定位

https://arxiv.org/abs/1412.6980v9 v9（2017-01-30）第 2–3 页 §2.1 “Adam’s Update Rule”；https://arxiv.org/pdf/1412.6980v1 v1 第 2 页旧版界限公式；https://github.com/pytorch/pytorch/blob/main/torch/optim/adam.py 参考实现第 404–412 行；https://math.stackexchange.com/questions/2306528 相关公开讨论。

## 调查记录

### 主张与预期

选定主张：论文 §2.1 断言有效步长在 Case B（即 $(1-\beta_1) \le \sqrt{1-\beta_2}$，含等号）下满足 $|\Delta_t| < \alpha$；在 Case A 下满足 $|\Delta_t| \le \alpha(1-\beta_1)/\sqrt{1-\beta_2}$。论文未对梯度序列加任何限制。

推翻条件：若存在任何梯度序列 $g_1,\dots,g_t$ 使 $|\Delta_t|$ 超过对应上界，则该断言不成立。反过来，若所有梯度序列都满足上界，则我的质疑撤回。事先写下：反例必须满足论文的前提（$\varepsilon=0$、偏置修正、同一组 $\beta$），且结论只针对“有效步长”这一步长，不涉及收敛性。

### 公式复推与闭式上确界（自写推导，未抄论文）

把含偏置修正的一阶、二阶动量展开成加权平均：
$$\hat m_t = \sum_{i=1}^{t} w_i g_i,\quad w_i=\frac{\beta_1^{\,t-i}}{S_1},\quad S_1=\sum_{j=1}^{t}\beta_1^{\,t-j};\qquad \hat v_t = \sum_{i=1}^{t} z_i g_i^2,\quad z_i=\frac{\beta_2^{\,t-i}}{S_2},\quad S_2=\sum_{j=1}^{t}\beta_2^{\,t-j}$$

于是
$$\frac{|\Delta_t|}{\alpha}=\frac{\left|\sum_i w_i g_i\right|}{\sqrt{\sum_i z_i g_i^2}}\le \sqrt{\sum_i \frac{w_i^2}{z_i}}$$
（Cauchy-Schwarz；等号条件 $g_i\propto w_i/z_i$，即“每步都按比例放大”的梯度）。因此
$$\sup_{g}\frac{|\Delta_t|}{\alpha}=\sqrt{\sum_{k=0}^{t-1}\left(\frac{\beta_1^2}{\beta_2}\right)^{k}\frac{S_2}{S_1^2}},\qquad \lim_{t\to\infty}\sup=\sqrt{\frac{(1-\beta_1)^2\beta_2}{(1-\beta_2)(\beta_2-\beta_1^2)}}$$
（$\beta_1^2<\beta_2$ 时有限；若 $\beta_1^2>\beta_2$ 级数发散，上确界为 $+\infty$。）

### 最小反例与正常对照（实测）

复算脚本见 `evidence/stepsize_bounds.py`（随本投稿附上），只按论文算法 1 的定义逐步递推，不改动任何一步；结果同时用有理数（Fraction）与双精度两种方式给出。

**最小反例（两步，精确有理）**：$\beta_1=0.9,\ \beta_2=0.99$，此时 $1-\beta_1=\sqrt{1-\beta_2}=0.1$，属 Case B 边界。取 $g_1=10/11,\ g_2=1$：
- 第 1 步：$m_1=1/11$，$v_1=1/121$，$\hat m_1=10/11$，$\hat v_1=100/121$；
- 第 2 步：$m_2=2/11$，$v_2=1/55$，$\hat m_2=200/209$，$\hat v_2=2000/2189$；
- 故 $|\Delta_2|/\alpha=\sqrt{3980/3971}\approx 1.0011325745>1$，**严格超过**论文声称的 Case B 上界 1（超出 0.113%）。

**正常对照（论文叙述的情形成立）**：
| 情形 | 梯度序列 | 实测 $|\Delta_t|/\alpha$ | 论文上界 | 是否越界 |
|---|---|---|---|---|
| 最稀疏情形（论文自述：只有当前步非零） | 前 49 步为 0，第 50 步为 1（$\beta_1=0.9,\beta_2=0.999$） | 0.7021 | 3.1623（Case A） | 否 ✔ |
| 常数梯度 | 恒为 1 | 1.0000 | 3.1623（Case A） | 否 ✔（正好取等） |
| 随机梯度（固定种子，200 步） | N(0,1) | 最大 0.2262 | 3.1623（Case A） | 否 ✔ |

即：论文的直觉（常见情形 $|\hat m_t|/|\hat v_t|^{1/2}\approx\pm1$，步长约等于 $\alpha$）成立，但它写出的“严格上界”不成立。

### 越界幅度扫描（实测，$t$ 取最坏梯度序列）

| $\beta_1$ | $\beta_2$ | 论文分类 | 论文上界 | 有限步实测最大比值 | 渐近上确界 |
|---|---|---|---|---|---|
| 0.9 | 0.99 | Case B（等号） | 1 | 1.00113（$t=2$） | 2.34521 |
| 0.9 | 0.98 | Case B | 1 | 1.69577（$t=300$） | 1.69775 |
| 0.95 | 0.9 | Case B | 1 | 11.62725（$t=1000$） | 无界（$\beta_1^2>\beta_2$） |
| 0.9 | 0.999 | Case A | 3.16228 | 3.16488（$t=210$） | 7.27029 |
| 0.99 | 0.999 | Case B | 1 | 2.29907（渐近） | 2.29907 |

配图 `evidence/adam-stepsize-counterexample.png` 的每一点是“在该步长下对梯度序列取上确界”的包络线，不是某一条固定轨迹。

### 代码执行路径追踪（静态推断）

论文本身没有官方实现，这里以 PyTorch 的 Adam 为参考实现（本地留档副本，取自 pytorch/pytorch 主分支 `torch/optim/adam.py`，共 803 行；按 BSD-3-Clause 使用，本投稿不转发该文件，仅在 `evidence/sha256.txt` 记录其哈希并给出官方链接）。单张量路径在第 416–432 行：
```python
bias_correction1 = 1 - beta1**step
bias_correction2 = 1 - beta2**step
step_size = lr / bias_correction1
bias_correction2_sqrt = bias_correction2**0.5
denom = (exp_avg_sq.sqrt() / bias_correction2_sqrt).add_(eps)
param.addcdiv_(exp_avg, denom, value=-step_size)
```
即 $|\Delta|=\text{lr}\cdot\hat m/(\sqrt{\hat v}+\varepsilon)$，与论文算法 1 同形；本次环境未安装 PyTorch，未执行该实现，故记为静态推断。反例针对的是论文算法本身，与具体实现无关。

### $\varepsilon>0$ 的敏感性（实测）

论文的断言以 $\varepsilon=0$ 为前提。实测在反例 3（$\beta_1=0.9,\beta_2=0.98$，$t=300$，梯度尺度归一）下：$\varepsilon=10^{-8}$ 时比值 1.69577、$10^{-4}$ 时 1.69527、$10^{-2}$ 时 1.64731——即 $\varepsilon$ 只能按梯度尺度压低比值，不能把越界抹平（除非梯度尺度远小于 $\varepsilon$）。

### 反证与替代解释（主动查找）

1. **“作者原意是近似说法”**：论文同段确实写“more common scenarios, we will have that $\hat m_t/\sqrt{\hat v_t}\approx\pm1$”，也写了 trust region 的比喻。若把 §2.1 读作经验性描述而非严格上界，则问题属措辞不严谨，而不是算法错误。本稿按字面（$\le$、$<$）判定，仍以“断言按字面不成立”定性。
2. **最强替代解释：Case A 上界只在“最稀疏”情形成立**。论文说“The first case only happens in the most severe case of sparsity”，若按此理解，Case A 的 $\alpha(1-\beta_1)/\sqrt{1-\beta_2}$ 只针对“除当前步外梯度恒为 0”的序列——实测该情形为 0.7021α，确实不越界；我的 Case A 反例用的是几何递减序列，不属于该稀疏情形，因此不能用来反驳“稀疏情形下的上界”，只能反驳“作为一般上界的写法”。
3. **已有公开讨论**：Stack Exchange 有两处相关讨论——math.stackexchange.com/questions/2306528（2017 年的回答给出 $g_1=2,g_2=1,\beta_1=\beta_2=0.5$ 的反例）与 math.stackexchange.com/questions/3325577（2019 年提问，答者认为第二个上界应为假）。**对前者的复核结果**：该回答的算术有误——其称 $v_1=1$，实际 $v_1=0.5\times 2^2=2$；按论文公式复算该例第 2 步得 $|\Delta_2|/\alpha=0.9428<1$，并不越界（该 $(\beta_1,\beta_2)$ 在 $t=2$ 的上确界恰为 1.0000）。因此既有公开反例并不成立，本稿不依赖它，改用自己的有理数反例；相关公开讨论仍如实披露，不主张首发。另有第三方仓库/博客讨论同一断言（其中给出 7.27η 的最坏情形，与本稿 Case A 渐近上确界 7.27029 一致），同样如实披露。
4. **查重**：登记库 250 个案件、开放 PR 与 issue 检索均未见 arXiv:1412.6980 §2.1 步长上界的相关案件（检索日 2027-01-02）；唯一相关条目是 BERT 预训练使用 Adam 的 PR #184，与本主张不同。

### 版本演化（实测）

- **v1（2014-12-22）**：含数学上无效的界限 $-\alpha\beta_1/\beta_2 \le \Delta_t \le \alpha\beta_1/\beta_2$（无偏置修正时该式不成立）。
- **v2–v8（2015-01 至 2017-01）**：改写为现行分段上界。
- **v9（2017-01-30，现行版）**：分段上界原样保留，未加修正。

### 结论边界与未做项

- 直接观察：两条反例的 $|\Delta_t|/\alpha$ 数值、闭式上确界公式、历版公式差异。
- 推断：由闭式公式推出的“多数 (β1,β2) 组合下上界偏松或不成立”。
- 未知：真实训练中触发该情形的频率、是否影响收敛；本稿**未重训任何模型**，也未做大规模统计。
- 未做项：未与作者联系；未在 PyTorch/TensorFlow 上实际执行反例（环境未安装，仅静态核对）；未核对 AdamW 等衍生算法的对应表述。

### 附件清单

- `evidence/stepsize_bounds.py`、`evidence/stepsize_check.py`：最小复算脚本（原创代码，按 MITNC-1.0 授权）。
- `evidence/bounds-results.json`：本次复算与扫描的原始输出（原创数据，按 CC BY 4.0 授权）。
- `evidence/version-comparison.json`：历版公式与复算结果比对（原创数据，按 CC BY 4.0 授权）。
- `evidence/adam-v9-sec21-claim.png`、`evidence/adam-v9-sec21-bound.png`：arXiv 公开 PDF 第 2–3 页 §2.1 局部截图，pdftoppm 150dpi 渲染，用于学术核查，已检查无个人元数据。
- `evidence/adam-stepsize-counterexample.png`：本稿自绘曲线图（原创数据，CC BY 4.0）。
- `evidence/sha256.txt`：所引 PDF、参考实现与附件的哈希，便于复核固定版本。

### AI 参与与利益关系

本调查由 AI 助手（Claude 系列模型，经 Codex CLI）执行检索、下载、公式推导、代码复算与撰稿；操作者人工核对后决定是否公开。调查人与论文作者无已知利益关系。

## 证据摘抄

### 原文 · 文本
来源 https://arxiv.org/abs/1412.6980v9
定位 v9 第 2–3 页 §2.1 “Adam’s Update Rule” 第一段末
批注 论文在此处断言有效步长存在分段上界，其中 Case B 断言其严格小于学习率 α。
~~~
the effective stepsize has two upper bounds: $|\Delta_t| \le \alpha \cdot (1-\beta_1)/\sqrt{1-\beta_2}$ in the case $(1-\beta_1) > \sqrt{1-\beta_2}$, and $|\Delta_t| \le \alpha$ otherwise. When $(1-\beta_1) = \sqrt{1-\beta_2}$ we have that $|\hat{m}_t/\sqrt{\hat{v}_t}| < 1$ therefore $|\Delta_t| < \alpha$.
~~~

## 互动配图

![原说法 · v9 第 2 页 §2.1：有效步长两个上界的原文句，arXiv 公开 PDF 截图，学术核查用途](evidence/adam-v9-sec21-claim.png)

![动手核对 · v9 第 3 页 §2.1：等号情形下“因此 |Δt| < α”那一句，arXiv 公开 PDF 截图，学术核查用途](evidence/adam-v9-sec21-bound.png)

![核对结果 · 最坏梯度序列下的有效步长包络线：Case B 三条曲线均越过论文上界 1，arXiv 公开 PDF 复核＋自绘，学术核查用途](evidence/adam-stepsize-counterexample.png)
