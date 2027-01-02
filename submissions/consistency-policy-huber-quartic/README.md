# 新主张 · https://doi.org/10.15607/RSS.2024.XX.071

## 一句话标题

Consistency Policy 误把平方误差再平方，大误差不再线性抑制、小误差变四次方

## 一分钟读懂

Consistency Policy 把扩散机器人策略压缩到 1–3 步，让低算力设备也能快速控机械臂。论文式 (4) 用伪胡贝尔损失（小误差按平方、大误差按线性惩罚，防极端误差带偏训练）。但代码先算逐项平方误差 mse，又取 √(mse²+c²)−c，把误差多平方了一次。按 Square 160 维配置独立复算：大误差 2→4 时损失涨 4.01 倍而非 2 倍；小误差 0.01→0.02 时暴涨 15.99 倍（四次方）。未重训或跑仿真，原表成功率影响未知。

## 原说法

论文第 3–4 页式 (3)–(5)、(8) 在教师 EDM 与学生 CTM 训练中均采用伪胡贝尔损失 d(x,y)=√(‖x−y‖₂²+c²)−c，按 iCT 建议设 c=0.00054√D（D 为动作维数）。原文称该损失衔接 l₁ 与 l₂ 范数，比普通 l₂ 更抗离群值。官方四份训练配置均设 delta=-1 启用该公式。

## 动手核对

取 Square 160 维动作（16×10），c=0.00054√160≈0.00683，令第 1 维误差为 e（其余 159 维为 0），代入 e=2 与 e=4。1）论文式 (4)：√(e²+c²)−c；2）代码第 715–717 行：先算 mse=e²，再算 [√(mse²+c²)−c]÷160。c²≈4.7×10⁻⁵ 极小，请估算 e 翻倍时两种算法各扩大几倍？

## 核对结果

静态审查加 Python 独立复算（未跑 PyTorch）：e=2→4 时，论文式 (4) 由 1.993 升至 3.993（2.00 倍，梯度封顶 1）；代码由 0.025 升至 0.100（4.01 倍，同平方误差）。若 160 维均为 0.01→0.02，代码从 7.32e-7 跳至 1.17e-5（15.99 倍，四次方），论文仅涨 2.05 倍。

## 证据边界

即使按“作者本意是逐坐标而非整向量取伪胡贝尔”解释，无多余平方的逐坐标公式在 e=2→4 时仍只涨 2.00 倍，无法解释 4.01 倍与小误差四次方。代码仅在 e=0 或 1 维 |e|=1 时与式 (4) 重合。因未重训 EDM/CTM、未跑仿真器且无原检查点，无法判断表 I–X 成功率或消融结论会如何变化；这属于公式实现错误，不指向学术不端。

## 来源定位

https://www.roboticsproceedings.org/rss20/p071.pdf RSS 2024 正式版（DOI 10.15607/RSS.2024.XX.071）及 https://arxiv.org/abs/2405.07503v2 arXiv v2（2024-06-28）第 3–4 页第 III-B 节式 (3)–(5)、(8)；https://github.com/Aaditya-Prasad/Consistency-Policy/blob/eed0c465d3c1aa6dcf22f10e784df07dec06beac/consistency_policy/diffusion.py#L702-L724 提交 eed0c46 的 Huber_Loss 与同版 configs/edm_square.yaml、ctmp_square.yaml

## 调查记录

### 核查范围与固定版本（访问日期：2026-12-31）

- **论文正式版**：Aaditya Prasad, Kevin Lin, Jimmy Wu, Linqi Zhou, Jeannette Bohg，《Consistency Policy: Accelerated Visuomotor Policies via Consistency Distillation》，*Robotics: Science and Systems (RSS) 2024*，DOI `10.15607/RSS.2024.XX.071`，[RSS 2024 正式版 PDF](https://www.roboticsproceedings.org/rss20/p071.pdf)（共 11 页；第 III-B 节式 (3)–(4) 位于第 3 页，式 (5)–(8) 位于第 4 页）。
- **预印本版本**：[arXiv:2405.07503v2](https://arxiv.org/abs/2405.07503v2)（`v1` 发布于 2024-05-13，`v2` 发布于 2024-06-28，共 13 页含附录 A–C）。已直接对照两版 PDF 第 3–4 页原图，确认式 (3)–(8) 与文字表述完全一致，无 OCR 错读或脚注例外。
- **官方代码仓库**：[Aaditya-Prasad/Consistency-Policy](https://github.com/Aaditya-Prasad/Consistency-Policy) 分支 `main`，固定提交 `eed0c465d3c1aa6dcf22f10e784df07dec06beac`（2024-07-20；全仓库共 14 次提交）。`consistency_policy/diffusion.py` 自 2024-05-14 初始提交 `6abffd8b51` 后从未修改，SHA-256 为 `1adf30786f5fd48933674db316602a8893ebf6b744db286216b7969a37db8dac`。
- **查重结果**：在 Paper Broadside 登记库（`registry.json`）、本地 `data/`、`submissions/` 及仓库 PR 检索 `Consistency Policy`、`2405.07503`、`RSS.2024.XX.071`、`Aaditya-Prasad`，均未见同题登记。
- **聚焦主张与推翻条件**：仅核查论文第 III-B 节式 (4) 所声明的伪胡贝尔损失 $d(\boldsymbol{x}, \boldsymbol{y}) = \sqrt{\|\boldsymbol{x}-\boldsymbol{y}\|_2^2 + c^2} - c$ 是否在官方训练代码 `Huber_Loss` 中被等价实现。**什么结果会推翻质疑**：若 `F.mse_loss(..., reduction="none")` 返回绝对误差而非平方误差、或默认配置不触发 `Huber_Loss`、或上下游存在等价抵消变换使实际梯度在大小误差区均与伪胡贝尔一致，则撤回或收窄本判断。

### 独立数学推导与预期结果

记单条动作序列的预测误差向量为 $\boldsymbol{e} = \boldsymbol{x} - \boldsymbol{y} \in \mathbb{R}^D$，其中 Robomimic Square 与 Tool Hang 均设预测时域 $T = 16$、单步动作维数 $D_a = 10$，故 $D = T \cdot D_a = 160$，阈值常数按 Song & Dhariwal (2023) iCT（论文引文 [29]）设为
$$c = 0.00054\sqrt{D} = 0.00054\sqrt{160} \approx 0.0068305197$$

1. **论文式 (4)（整向量伪胡贝尔损失）**：
   $$d_{\text{paper}}(\boldsymbol{e}) = \sqrt{\|\boldsymbol{e}\|_2^2 + c^2} - c, \qquad \nabla_{\boldsymbol{e}} d_{\text{paper}}(\boldsymbol{e}) = \frac{\boldsymbol{e}}{\sqrt{\|\boldsymbol{e}\|_2^2 + c^2}}$$
   - 小误差区（$\|\boldsymbol{e}\|_2 \ll c$）：$d_{\text{paper}}(\boldsymbol{e}) \approx \frac{1}{2c}\|\boldsymbol{e}\|_2^2$（二次 $L_2$）。
   - 大误差/离群区（$\|\boldsymbol{e}\|_2 \gg c$）：$d_{\text{paper}}(\boldsymbol{e}) \approx \|\boldsymbol{e}\|_2 - c$（线性 $L_1$ 增长，梯度范数严格有界 $\|\nabla_{\boldsymbol{e}} d_{\text{paper}}\|_2 < 1$）。
   - 极限 $c \to 0^+$：$d_{\text{paper}}(\boldsymbol{e}) \to \|\boldsymbol{e}\|_2$（欧氏范数，而非均方误差）。

2. **最强替代约定（无多余平方的逐坐标伪胡贝尔损失）**：
   $$d_{\text{elem}}(\boldsymbol{e}) = \frac{1}{D}\sum_{i=1}^{D}\left(\sqrt{e_i^2 + c^2} - c\right), \qquad \frac{\partial d_{\text{elem}}}{\partial e_i} = \frac{1}{D}\cdot\frac{e_i}{\sqrt{e_i^2 + c^2}}$$
   - 即使改为逐坐标取均值，只要不把平方误差再次平方，其小误差仍为 $L_2$（$\approx \frac{1}{2c}e_i^2$）、大误差仍为 $L_1$（$\approx |e_i| - c$，每维梯度绝对值封顶 $1/D$），且 $c \to 0^+$ 退化为平均绝对误差（MAE）。

3. **官方实现 `Huber_Loss`（`consistency_policy/diffusion.py` 第 702–724 行）**：
   代码先算 `mse = F.mse_loss(pred, target, reduction="none")`（即逐坐标平方误差 $e_i^2$），随后又算 `torch.sqrt(mse**2 + delta**2) - delta`，再对全部 $(B, T, D_a)$ 元素取 `.mean()`。对单样本而言，实际计算的公式为：
   $$d_{\text{code}}(\boldsymbol{e}) = \frac{1}{D}\sum_{i=1}^{D}\left(\sqrt{e_i^4 + c^2} - c\right), \qquad \frac{\partial d_{\text{code}}}{\partial e_i} = \frac{1}{D}\cdot\frac{2e_i^3}{\sqrt{e_i^4 + c^2}}$$
   - **大误差区失效（$e_i^2 \gg c \iff |e_i| \gg \sqrt{c} \approx 0.08265$）**：$d_{\text{code}}$ 每项渐近于 $e_i^2 - c$，梯度为 $\frac{2}{D}e_i$，随误差线性发散，完全丧失论文声称的 $L_1$ 离群值抑制能力。
   - **小误差区退化为四次方（$e_i^2 \ll c \iff |e_i| \ll \sqrt{c} \approx 0.08265$）**：每项渐近于 $\frac{1}{2c}e_i^4$，梯度按 $\frac{2}{Dc}e_i^3$ 立方级衰减；同时过渡阈值从 $|e_i| \approx c \approx 0.00683$ 被拉宽逾 12 倍至 $|e_i| \approx \sqrt{c} \approx 0.08265$（覆盖归一化动作区间 $[-1, 1]$ 内近 8.3% 半径的精细控制区）。
   - **默认参数 `delta = 0`**：代码文档第 706 行写明 `"At delta = 0, this is just MSE loss."`。确实 $\sqrt{(e_i^2)^2 + 0} - 0 = e_i^2$ 等于 MSE，但这恰恰说明实现把已平方的 `mse` 当作未平方误差代入了伪胡贝尔公式。

### 代码执行路径追踪（固定提交 `eed0c465d3`）

1. **官方训练命令**：[README.md 第 48–50 行](https://github.com/Aaditya-Prasad/Consistency-Policy/blob/eed0c465d3c1aa6dcf22f10e784df07dec06beac/README.md#L48-L50) 给出 `python train.py --config-dir=configs/ --config-name=edm_square.yaml`，经 [train.py 第 20–31 行](https://github.com/Aaditya-Prasad/Consistency-Policy/blob/eed0c465d3c1aa6dcf22f10e784df07dec06beac/train.py#L20-L31) 实例化对应 Workspace 并执行 `workspace.run()`。
2. **生效配置**：官方全部四份 EDM 教师与 CTM 学生配置均显式设置 `delta: -1`（以及 `horizon: 16`、`action.shape: [10]`）：
   - [configs/edm_square.yaml 第 69 行](https://github.com/Aaditya-Prasad/Consistency-Policy/blob/eed0c465d3c1aa6dcf22f10e784df07dec06beac/configs/edm_square.yaml#L69)
   - [configs/edm_th.yaml 第 69 行](https://github.com/Aaditya-Prasad/Consistency-Policy/blob/eed0c465d3c1aa6dcf22f10e784df07dec06beac/configs/edm_th.yaml#L69)
   - [configs/ctmp_square.yaml 第 67 行](https://github.com/Aaditya-Prasad/Consistency-Policy/blob/eed0c465d3c1aa6dcf22f10e784df07dec06beac/configs/ctmp_square.yaml#L67)（同行注释 `#0.0068305197 # sqrt(160) * .00054` 直接印证预期阈值 $c$）
   - [configs/ctmp_th.yaml 第 68 行](https://github.com/Aaditya-Prasad/Consistency-Policy/blob/eed0c465d3c1aa6dcf22f10e784df07dec06beac/configs/ctmp_th.yaml#L68)
3. **教师与学生损失调用**：
   - 教师 EDM：[edm_workspace.py 第 196–198 行](https://github.com/Aaditya-Prasad/Consistency-Policy/blob/eed0c465d3c1aa6dcf22f10e784df07dec06beac/consistency_policy/teacher/edm_workspace.py#L196-L198) 调用 `self.model.compute_loss(batch)` 后直接反传；[edm_policy.py 第 324–329 行](https://github.com/Aaditya-Prasad/Consistency-Policy/blob/eed0c465d3c1aa6dcf22f10e784df07dec06beac/consistency_policy/teacher/edm_policy.py#L324-L329) 调用 `Huber_Loss(pred, target, delta = self.delta, weights = weights)`（Karras 标量时间权重）。
   - 学生 CTM：[ctm_workspace.py 第 221–234 行](https://github.com/Aaditya-Prasad/Consistency-Policy/blob/eed0c465d3c1aa6dcf22f10e784df07dec06beac/consistency_policy/student/ctm_workspace.py#L221-L234) 累加 `raw_loss["ctm"]` 与 `raw_loss["dsm"]` 后直接反传；[ctm_policy.py 第 491、511 行](https://github.com/Aaditya-Prasad/Consistency-Policy/blob/eed0c465d3c1aa6dcf22f10e784df07dec06beac/consistency_policy/student/ctm_policy.py#L491-L511) 两项均调用同一个 `Huber_Loss`。
4. **核心实现**：[diffusion.py 第 702–724 行](https://github.com/Aaditya-Prasad/Consistency-Policy/blob/eed0c465d3c1aa6dcf22f10e784df07dec06beac/consistency_policy/diffusion.py#L702-L724) 中第 715 行为 `mse = F.mse_loss(pred, target, reduction = "none")`，第 717 行为 `loss = torch.sqrt(mse**2 + delta**2) - delta`，上下游均无开方还原或非线性补偿。

### 最小对照、反例与梯度复算（静态审查 + Python 标准库离线复算）

以下全部数值由 [evidence/repro_huber_loss.py](evidence/repro_huber_loss.py) 在 Python 3.14.7（仅使用标准库，float64；**未在本地安装 PyTorch 运行原张量对象**，属于静态代码路径审查加独立复算）生成，完整日志见 [evidence/results.txt](evidence/results.txt)。其中一维样例消除向量与逐坐标聚合的差异，160 维样例对应 Square / Tool Hang 配置（$c \approx 0.0068305197$）。

| 样例（`delta=-1`，无权重） | 论文式 (4) | 无多余平方逐坐标 | 代码 `Huber_Loss` | 说明 |
| --- | ---: | ---: | ---: | --- |
| 正常对照：`D=1, e=0` | `0.000000` | `0.000000` | `0.000000` | 零误差三者一致 |
| 正常对照：`D=1, e=1` | `0.999460` | `0.999460` | `0.999460` | 因 $1^2=1^4=1$，三者精确重合 |
| 最小反例：`D=1, e=2 → 4` | `1.999460 → 3.999460`（`2.00×`） | `1.999460 → 3.999460`（`2.00×`） | `3.999460 → 15.999460`（`4.00×`） | 代码退化为二次增长 |
| 最小反例：`D=1, e=0.01 → 0.02` | `9.47e-3 → 1.95e-2`（`2.05×`） | `9.47e-3 → 1.95e-2`（`2.05×`） | `9.18e-6 → 1.32e-4`（`14.38×`） | 代码进入四次方区 |
| 160 维单维离群：`e₀=2 → 4` | `1.993181 → 3.993175`（`2.00×`） | `0.012457 → 0.024957`（`2.00×`） | `0.024957 → 0.099957`（`4.01×`） | 代码随离群值平方增长 |
| 160 维均匀小误差：`e=0.01 → 0.02` | `0.119845 → 0.246244`（`2.05×`） | `0.005280 → 0.014304`（`2.71×`） | `7.32e-7 → 1.17e-5`（`15.99×`） | 代码呈 $2^4=16$ 四次方 |
| 默认 `delta=0`（160 维 `e₀=2`） | `2.000000`（$L_2$ 范数） | `0.012500`（$L_1$ MAE） | `0.025000`（精确等于 MSE） | 印证文档误将 MSE 当极限 |

**梯度与中心差分核对（`D=160, delta=-1`）**：在步长 $h \in \{10^{-5}, 10^{-6}, 10^{-7}\}$ 下，三类损失解析偏导 $\partial L / \partial e_0$ 与中心差分最大误差均 $< 5 \times 10^{-9}$：
- 均匀小误差 `e=0.01`：论文式 (4) 梯度 `7.894e-2`，逐坐标伪胡贝尔 `5.161e-3`，代码 `Huber_Loss` 仅 `1.830e-6`（比论文式 (4) 小 43,000 余倍，比逐坐标伪胡贝尔小 2,800 余倍）。
- 单维离群 `e₀=2.0 → 4.0`：论文式 (4) 梯度封顶在 `1.000`（`0.999994 → 0.999999`），逐坐标伪胡贝尔封顶在 `1/160 = 0.006250`，代码 `Huber_Loss` 梯度翻倍增长（`0.025000 → 0.050000`），与普通 MSE 梯度 `2e₀/160` 完全一致。
- **Karras 权重核查**：在 `t=0.5, data_std=0.5`（$w = 8.0$）时，`torch.einsum("b T D, b -> b T D", loss, weights)` 仅做样本级常数缩放，离群翻倍比仍精确为 `4.0051×`，不改变上述差异。

### 反向核查、既有讨论与限制

- **排查既有勘误与仓库讨论**：核查了官方仓库全部 14 次提交及全部 13 条 Issue/PR（2026-12-31 抓取）。其中 [Issue #4](https://github.com/Aaditya-Prasad/Consistency-Policy/issues/4) 曾报告学生 `pred` 误入 `torch.no_grad()`（已由提交 `3faa563` 修复），作者与社区在该讨论中均未提及 `Huber_Loss` 的 `mse**2` 问题；其余 12 条 Issue/PR 亦无相关记录，RSS 2024 正式版与 arXiv v2 亦无修改式 (4) 的勘误。
- **最强替代解释与区分**：最合理的替代解释是“代码只是采用逐坐标伪胡贝尔而非整向量伪胡贝尔”。如上表所示，这一解释只能解释 `1/160` 缩放，无法解释 `mse**2` 导致的离群值 `4.01×` 二次增长与小误差 `15.99×` 四次方衰减。另一可能是作者发表论文的私有训练代码与公开仓库提交 `6abffd8b51` 不同；但在公开仓库与配置文件中未见此类说明，历史私有版本无法核验。
- **未做项与影响边界**：本次未安装 PyTorch/MuJoCo/Robomimic 环境，未重训 EDM 教师或 CTM 学生模型，也未取得论文原实验检查点或训练曲线日志。因此**无法判断**修复 `mse**2` 后论文表 I–X 的任务成功率、推理速度或消融结论会上升、下降还是保持相近。下一步需在固定随机种子、数据划分与超参下，将 `Huber_Loss` 替换为严格式 (4)（以及仅去掉多余 `**2` 的逐坐标版本）做配对重训与 200 次在线评估对照。

### 复核命令、附件清单、许可与披露

在提交目录离线复算（仅依赖 Python 3.9+ 标准库；可选传入本地 `diffusion.py` 校验哈希与行号）：

```sh
python evidence/repro_huber_loss.py
```

| 附件路径 | 来源 | 用途 | 可公开范围与许可 |
| --- | --- | --- | --- |
| [evidence/repro_huber_loss.py](evidence/repro_huber_loss.py) | 本次调查原创编写 | 校验固定版本 `diffusion.py` 哈希与行号，离线复算全部对照、反例与中心差分梯度 | 全部原创，允许公开；代码按 `MITNC-1.0（No Claude）` 授权 |
| [evidence/results.txt](evidence/results.txt) | 本地运行上述脚本生成 | 留存完整复算数值与断言通过记录，不含本机路径或个人信息 | 全部原创数据，允许公开；按 `CC BY 4.0` 授权 |

- **第三方材料**：论文 PDF 与官方仓库代码仅以固定 HTTPS 链接引用，未转载原文件，沿用各自原许可（官方代码仓库为 MIT 许可）。
- **AI 参与与独立性声明**：本调查由 **Google Antigravity（Gemini 模型）** 辅助完成选题查重、公式推导、源码路径追踪、复算脚本编写与稿件起草（**未使用 Claude**）。当前仅完成作者/AI 自查，尚未进行第三方人工独立复核。操作者与论文作者及所属机构之间的利益关系待操作者本人在确认声明中如实披露。
