# 新主张 · https://arxiv.org/abs/2107.09645v1

## 一句话标题

DrQ-v2 声称随机平移叠加双线性平均，官方代码实际退化为整数裁剪

## 一分钟读懂

视觉强化学习直接看画面学控制，常用“随机平移画面”防止模型死记背景。DrQ-v2 论文把“平移后做双线性插值（用相邻四像素均值替换原像素）”列为核心改进，称可带来全面提分。但实测官方代码（84×84 画面、边缘填 4 像素）在全部 81 种偏移下，采样点都刚好落在整数像素中心，单像素权重至少 0.99998，实际等价于纯整数裁剪（仅差 float32 舍入误差 ≤0.004/255），并未做四像素平均。仅凭这份公开代码，无法确认论文中的提分来自四像素平均。

## 原说法

论文 arXiv:2107.09645v1（2021-07-20）p.2 §1、p.4 §3.1 与 p.5 §3.2 将“随机平移加双线性插值”列为五项核心改进之一：84×84 画面四周复制填 4 像素随机裁回后，称叠加双线性插值（将每像素替换为最近四像素均值），以 PyTorch grid_sample 提速 2 倍并称全面提分。

## 动手核对

取 4×4 棋盘（左上起交替为 100、0），四周复制填 2 格得 8×8。按 drqv2.py:24-45 映到 [-1,1]：步长 2/8=0.25，首格 -0.875。对照：半像素移 2.5 格得 g=-0.25；官方：整数移 2 格得 g=-0.375。按 PyTorch align_corners=False 还原式 u=((g+1)×8-1)/2，两边落点 u 和首像素输出各是多少？

## 核对结果

PyTorch 2.16.0 实测 drqv2.py:14-45（合成图）：4×4 棋盘对照 u=2.5 得 50（四像素均值），官方 u=2.0 得 100（裁剪零差）。84×84 填 4 格枚举 81 偏移，偏离整数 ≤7.63e-6、主权重 ≥0.99998；单批 256 个输出均在容差内匹配整数裁剪（归一化差 ≤1.3e-5）。

## 证据边界

drqv2.py 自 2021-07-19 首发未改，仓库 README 与图 9 消融均未单列双线性；未重训原基准任务，不否定原分数，亦认可 grid_sample 的 GPU 提速。他解包括误以为调用双线性模式即混合四像素，或公开前曾试过其他版本。因 OpenReview 反爬拦截，仅直验 arXiv v1，未直验 ICLR 终版。

## 来源定位

https://arxiv.org/abs/2107.09645v1 arXiv v1（2021-07-20）p. 2 §1、p. 4 §3.1、p. 5 §3.2、p. 9–12 §4.4 与图 9；https://github.com/facebookresearch/drqv2/blob/c0c650b76c6e5d22a7eb5f2edffd1440fe94f8ef/drqv2.py 固定提交 c0c650b 的 drqv2.py:14-45,64,153,241-242 与 dmc.py:206、cfgs/config.yaml:7,21；https://pytorch.org/docs/stable/generated/torch.nn.functional.grid_sample.html PyTorch grid_sample 文档

## 调查记录

### 1. 研究对象、固定版本与查重

- **论文**：Denis Yarats, Rob Fergus, Alessandro Lazaric, Lerrel Pinto, *Mastering Visual Continuous Control: Improved Data-Augmented Reinforcement Learning*（ICLR 2022），公开预印本固定为 `arXiv:2107.09645v1`（2021-07-20，arXiv 上仅 1 个版本；官方仓库 `README.md` 顶部及 BibTeX 均直接链接该 arXiv 条目）。
- **版本核查说明（缺口披露）**：经 OpenAlex 元数据检索，该文在 ICLR 2022 对应的 OpenReview 条目为 `https://openreview.net/forum?id=_SJ-_yyes8`。本次调查尝试访问 OpenReview 时触发反机器人浏览器校验（HTTP 403），按规范未绕过该校验，因此本稿所有页码与逐字引文均直接核自 `arXiv:2107.09645v1` PDF 及 LaTeX 源码，未直接核验 OpenReview 终版 PDF 是否修改了对应表述。
- **官方代码**：`https://github.com/facebookresearch/drqv2` 固定提交 `c0c650b76c6e5d22a7eb5f2edffd1440fe94f8ef`（2022-03-21，当前默认分支最新提交）。核查提交历史确认 `drqv2.py` 自 2021-07-19 首次提交（`7ad7e05fa443`）起从未修改；`drqv2.py` 文件的 SHA-256 为 `e946bf201f6bb3587d0fba20a88b8afca407c5eb6099f7a2283596ae7b6c6273`（262 行）。
- **仓库查重与社区检索**：检索 `stlin256/paper-broadside` 主分支既有登记与全部 Issue/PR（关键词 `drqv2`、`drq-v2`、`2107.09645`），结果均为 0 条。检索 `facebookresearch/drqv2` 全部 32 条 Issue/PR，仅见未关闭的 [Issue #30](https://github.com/facebookresearch/drqv2/issues/30)（0 条回复）发问“Why using `F.grid_sample()` in class `RandomShiftsAug`?”并猜测是为了插值，未见任何公开 Issue 或 PR 推导或验证该实现实际上退化为纯整数裁剪。

### 2. 原文主张与可证伪判据

论文 `arXiv:2107.09645v1` 在三处将“随机平移叠加双线性插值”作为方法贡献之一提出：

1. **§1 Introduction（p. 2）**：列举 DrQ-v2 相对 DrQ 的五项算法改进，其中第 (iii) 项为 `"adding bilinear interpolation to the random shift image augmentation"`。
2. **§3.1 Algorithmic Details — Image Augmentation（p. 4）**：描述将 $84 \times 84$ 观测四周用边界复制填充 4 像素并随机裁回后，明确写道：`"We also find it useful to apply bilinear interpolation on top of the shifted image (i.e, we replace each pixel value with the average of the four nearest pixel values). In our experience, this modification provides an additional performance boost across the board."`
3. **§3.2 Implementation Details — Faster Image Augmentation（p. 5）**：解释用 PyTorch `grid_sample` 替代 Kornia `RandomCrop` 的第二个原因即 `"using grid_sample allows straightforward addition of bilinear interpolation"`（第一个原因是避免 Kornia 的 CPU-GPU 往返，带来约 2× 吞吐提升）。

**可证伪判据**：若官方 `RandomShiftsAug` 实现了论文所述“将每像素替换为最近四像素均值”（或任何非退化的亚像素双线性插值），则在论文默认设置（$h = w = 84,\ \text{pad} = 4$）及棋盘格等高频测试图上，其采样像素坐标 $u$ 应落在相邻像素之间（例如 $k + s + 0.5$），四个相邻像素权重应为非退化正数，输出应显著不同于纯整数切片裁剪 `x_pad[:, :, sy:sy+h, sx:sx+w]`。反之，若所有偏移下的反归一化坐标均精确落在整数格点 $k + s$，使主像素权重等于 $1$（受 float32 舍入限制极接近 $1$），则实际并未执行四像素均值插值。

### 3. 公式复推与代码执行路径追踪

#### 3.1 调用路径追踪（静态核查）

1. `train.py:55-58` 调用 `dmc.make(task_name, frame_stack, action_repeat, seed)`；`dmc.py:206-211` 将观测渲染为 `height=84, width=84` 的 uint8 RGB 图像，再经 `FrameStackWrapper` 按 `cfgs/config.yaml:7`（`frame_stack: 3`）堆叠为 `(9, 84, 84)`。
2. `train.py:68-71` 与 `cfgs/config.yaml:21` 以默认 `batch_size: 256` 从回放缓冲区采样，并在 `train.py:181` 调用 `self.agent.update(self.replay_iter, self.global_step)`。
3. `drqv2.py:153` 在 `DrQV2Agent.__init__` 中固定实例化 `self.aug = RandomShiftsAug(pad=4)`（全局无配置项覆盖 `pad` 或替换增强类）。
4. `drqv2.py:241-242` 在 `DrQV2Agent.update` 中执行 `obs = self.aug(obs.float())` 与 `next_obs = self.aug(next_obs.float())`，将增强后的 float32 张量送入 `Encoder.forward`（`drqv2.py:64` 执行 `obs = obs / 255.0 - 0.5`）。

#### 3.2 关键坐标公式复推（静态推导）

检查 `drqv2.py:14-45` 的 `RandomShiftsAug.forward(self, x)`，记原图边长为 $h$、单侧填充为 $p = \text{self.pad}$，则填充后边长为 $H = h + 2p$（默认 $84 + 8 = 92$）：

1. **基础网格（`drqv2.py:24-32`）**：设 $\varepsilon = \frac{1}{H}$，调用 `torch.linspace(-1 + eps, 1 - eps, H)[:h]`。等差数列总跨度为 $(1 - \frac{1}{H}) - (-1 + \frac{1}{H}) = 2 - \frac{2}{H} = \frac{2(H-1)}{H}$，共 $H-1$ 个间隔，因此步长恒为 $\frac{2}{H}$。第 $k \in \{0, 1, \dots, h-1\}$ 个网格点坐标为：
   $$a_k = \left(-1 + \frac{1}{H}\right) + k \cdot \frac{2}{H} = \frac{2k + 1}{H} - 1.$$
2. **随机平移（`drqv2.py:34-41`）**：`shift = torch.randint(0, 2*p + 1, ...)` 采样**整数** $s \in \{0, 1, \dots, 2p\}$，再乘以步长 $\frac{2}{H}$，叠加到 `base_grid` 上：
   $$g(k, s) = a_k + s \cdot \frac{2}{H} = \frac{2(k + s) + 1}{H} - 1.$$
3. **PyTorch `F.grid_sample(..., align_corners=False)` 反归一化（`drqv2.py:42-45`）**：按 PyTorch 官方文档与 `aten/src/ATen/native/GridSampler.h:26-35`，当 `align_corners=False` 时，归一化坐标 $g \in [-1, 1]$ 还原到像素索引 $u$ 的精确公式为：
   $$u = \frac{(g + 1) H - 1}{2}.$$
   代入 $g(k, s)$，分子为 $(g + 1)H - 1 = \big(2(k + s) + 1\big) - 1 = 2(k + s)$，从而：
   $$u(k, s) = k + s \in \{0, 1, \dots, H - 1\}.$$

因为 $u(k, s)$ 对每个像素 $k$ 和每个允许的整数位移 $s$ 都是**精确整数**，双线性插值在两个维度上的小数部分均为 $0$，四个最近像素权重退化为 $(1, 0, 0, 0)$。尽管 `F.grid_sample` 默认 `mode='bilinear'`，它只在精确的像素中心取样，**不会把四邻域像素做均值混合**，数学上与整数索引切片 `x_pad[:, :, sy:sy+h, sx:sx+w]` 完全等价。

### 4. 最小对照与原代码实测（区分静态推导与实测）

为验证静态推导在真实 PyTorch 浮点内核中的表现，编写了验证脚本 [evidence/verify_random_shifts.py](evidence/verify_random_shifts.py)（既支持加载固定提交的 `drqv2.py` 经 AST 原样提取 `RandomShiftsAug` 在 PyTorch 中直接执行，也支持无第三方依赖的纯 Python 3 IEEE 754 float32 回退复核）。

实际运行环境为 Python 3.14.10 + PyTorch `2.16.0+cpu`（CPU），命令为直接校验本地 `drqv2.py` SHA-256 后原样执行 `drqv2.py:14-45`，完整终端输出见 [evidence/verify-output.txt](evidence/verify-output.txt)，结构化数据见 [evidence/results.json](evidence/results.json)。输入均为人工构造的合成测试图（棋盘格与固定种子随机 uint8 张量），非 DMC 环境实际渲染帧。

| 测试项 | 输入与设置 | 实测关键指标 | 结论 |
| --- | --- | --- | --- |
| 1a. 最小对照（半像素平移） | $4\times 4$ 棋盘（0/100），$\text{pad}=2$（$H=8$），人工给半像素位移 $s=2.5$ | `grid[0,0] = [-0.25, -0.25]` → $u = [2.5, 2.5]$；首像素输出 `50.0`；内部 $3\times 3$ 全为 `50.0`；与精确四邻域均值最大差 `0.000e+00` | 当位移含半像素小数时，`F.grid_sample` 确实精确执行四像素均值 |
| 1b. 最小反例（DrQ-v2 整数平移） | 同上 $4\times 4$ 棋盘，按 `drqv2.py` 取整数位移 $s=2$ | `grid[0,0] = [-0.375, -0.375]` → $u = [2.0, 2.0]$；首像素输出 `100.0`；与纯整数裁剪最大差 `0.000e+00`；与四邻域均值最大差 `50.0` | 2 的幂次尺寸下无浮点误差，与纯整数裁剪逐位一致 |
| 2. 论文 DMC 参数全遍历 | $84\times 84$，$\text{pad}=4$（$H=92$），遍历全部 $9\times 9 = 81$ 种整数位移（棋盘 0/255 与 9 通道随机 uint8） | float32：$\max \lvert u - (k+s) \rvert = 7.629 \times 10^{-6}$，二维主像素最小权重 `0.99998474`；棋盘相对整数裁剪最大差 `0.003891`（float64 降至 `7.248e-12`），随机 9 通道相对整数裁剪最大差 `0.003281`（经 `obs/255-0.5` 后 `1.287e-5`）；棋盘内部与四像素均值相差 `127.5`（归一化后 `0.5000`） | 仅因 $1/92$ 在 binary32 无法精确表示而产生 $\sim 10^{-5}$ 量级舍入微扰，非四像素平均 |
| 3. 未改原类单批实测 | 将同一张 `(9, 84, 84)` 随机 uint8 合成图（seed=2021）重复 256 份组成单批，调用一次原样提取的 `RandomShiftsAug(pad=4)` | 单批 `256/256` 个输出均在容差内匹配精确整数裁剪（实见 `79/81` 种位移，全 81 种覆盖由第 2 项枚举验证），最大像素差 `0.003281`（归一化后 `1.287e-5`）；输出 `requires_grad = False` | 单批 256 个输出均未执行四像素平均 |

同时在无 PyTorch 环境的纯 Python 3.14.10 下独立运行了同一脚本，复现了 $4\times 4$ 棋盘 `50.0` vs `100.0` 以及 $84\times 84,\ \text{pad}=4$ 下 float32 坐标最大误差 `7.629e-6`、最小主像素权重 `0.99998474`。

### 5. 反证查找、其他解释与局限

1. **是否改用 `align_corners=True` 就能实现论文所述的“四像素均值”？** 实测检验（脚本第 `[4]` 项）：若保持 `drqv2.py` 网格不变而把 `align_corners` 改为 `True`（在 $s=4$ 时），边缘像素还原坐标为 $u = 4.4511$（棋盘输出 `128.72`），而中心像素为 $u = 45.0054$（输出 `252.24`）。这会产生随空间位置变化的非均匀缩放畸变，并非论文 §3.1 所述的“将每像素替换为最近四像素均值”。要触发一致的亚像素双线性混合，必须让 `shift` 取非整数偏移（例如脚本第 `[4]` 项实测的连续均匀平移 `torch.rand`，其在 0/255 棋盘上与任何整数裁剪的最小偏差达 `36.03`）。
2. **使用 `F.grid_sample` 是否另有合理动机？** 确实有：如 §3.2 首条所述，PyTorch `grid_sample` 能直接在 GPU 上对整批张量并行执行带复制填充的随机偏移裁剪，避免旧版 DrQ 中 Kornia `RandomCrop` 的 CPU-GPU 传输瓶颈，从而实现约 2× 数据增强吞吐加速。另外实测 `batch_out.requires_grad` 为 `False`（回放缓冲区取出的 `obs` 与内部构造的 `grid` 均不需要梯度），因此也不涉及“为反向传播提供可微重采样”的机制。
3. **对论文主实验分数与消融的影响边界**：
   - `drqv2.py` 自 2021-07-19（论文 arXiv 提交前一日）起未改动，因此如果公开代码与论文实跑代码一致，则论文报告的 24 项 DMC 学习曲线与 Humanoid 像素控制突破**本身正是在未做双线性平均的纯整数平移下取得的**；本调查**不质疑**这些曲线的真实性或加速效果。
   - 论文 §4.4 图 9（p. 12）的消融仅包含 4 项（SAC→DDPG、n-step 回报、回放缓冲区容量、探索噪声衰减），并未展示双线性插值的消融曲线；官方仓库 `README.md` 的 Method 要点列表也已省略“双线性插值”一项。
   - 最可能的合理解释包括：（a）作者在改用 `F.grid_sample` 时看到其默认模式为 `bilinear`，误以为调用该函数即自动在结果上叠加了四像素双线性平均；（b）或作者在公开代码前曾尝试过带亚像素/双线性插值的原型，后在整理发布代码时改为整数平移而论文 §1/§3.1/§3.2 文本未同步修订。
   - 本调查未在 MuJoCo/DMC 环境中重训 DrQ-v2，因此不判断“真正打开四像素双线性插值（如连续偏移或半像素偏移）”会让 DMC 分数上升、持平还是下降。
4. **次要发现（仅作背景记录，不与主主张混为一谈）**：复核论文式 (3)（`arXiv:2107.09645v1` p. 5）的探索噪声线性衰减公式 $\sigma(t) = \sigma_{\text{init}} + (1 - \min(t/T, 1))(\sigma_{\text{final}} - \sigma_{\text{init}})$ 时发现，代入 $\sigma_{\text{init}}=1.0,\ \sigma_{\text{final}}=0.1$ 后得到 $\sigma(0)=0.1,\ \sigma(T)=1.0$（首尾写反）；而官方代码 `utils.py:137` 实际实现为 `(1.0 - mix) * init + mix * final`，正确实现了从 $1.0$ 衰减到 $0.1$。

### 6. 公开来源索引

- 论文 `arXiv:2107.09645v1`（2021-07-20）：`https://arxiv.org/abs/2107.09645v1`（PDF：`https://arxiv.org/pdf/2107.09645v1`；核查位置：p. 2 §1、p. 4 §3.1、p. 5 §3.2 与式 (3)、p. 9–12 §4.4 与图 9、p. 18 表 2）
- 官方代码固定提交 `c0c650b76c6e5d22a7eb5f2edffd1440fe94f8ef`：
  - `drqv2.py`：`https://github.com/facebookresearch/drqv2/blob/c0c650b76c6e5d22a7eb5f2edffd1440fe94f8ef/drqv2.py`（L14-45 `RandomShiftsAug`、L63-64 `Encoder.forward`、L153 `RandomShiftsAug(pad=4)`、L241-242 `update`）
  - `dmc.py`：`https://github.com/facebookresearch/drqv2/blob/c0c650b76c6e5d22a7eb5f2edffd1440fe94f8ef/dmc.py`（L206 `height=84, width=84`、L211 `FrameStackWrapper`）
  - `cfgs/config.yaml`：`https://github.com/facebookresearch/drqv2/blob/c0c650b76c6e5d22a7eb5f2edffd1440fe94f8ef/cfgs/config.yaml`（L7 `frame_stack: 3`、L21 `batch_size: 256`）
  - `train.py`：`https://github.com/facebookresearch/drqv2/blob/c0c650b76c6e5d22a7eb5f2edffd1440fe94f8ef/train.py`（L55-58、L68-71、L181）
  - `utils.py`：`https://github.com/facebookresearch/drqv2/blob/c0c650b76c6e5d22a7eb5f2edffd1440fe94f8ef/utils.py`（L129-137 `schedule`）
  - `README.md`：`https://github.com/facebookresearch/drqv2/blob/c0c650b76c6e5d22a7eb5f2edffd1440fe94f8ef/README.md`
  - 相关未决提问：`https://github.com/facebookresearch/drqv2/issues/30`
- PyTorch `grid_sample` 官方文档与内核公式：`https://pytorch.org/docs/stable/generated/torch.nn.functional.grid_sample.html`；`https://github.com/pytorch/pytorch/blob/main/aten/src/ATen/native/GridSampler.h`（L26-35 `grid_sampler_unnormalize`）

### 7. 附件清单与授权

| 文件 | 用途 | 原创/第三方与许可 | 元数据与脱敏 |
| --- | --- | --- | --- |
| `evidence/verify_random_shifts.py` | 复核脚本（支持原样 AST 加载 `drqv2.py:14-45` 于 PyTorch 实测，以及无依赖纯 Python float32 复核） | 原创代码，按 MITNC-1.0（No Claude）授权 | 纯文本 UTF-8，无本地绝对路径或个人信息 |
| `evidence/verify-output.txt` | Python 3.14.10 + PyTorch 2.16.0+cpu 原样运行 `drqv2.py:14-45` 的完整控制台输出 | 原创运行日志数据，按 CC BY 4.0 授权 | 纯文本 UTF-8，已核查无本机用户名、绝对路径或隐私字段 |
| `evidence/results.json` | 同次实测的结构化数值汇总 | 原创实验输出数据，按 CC BY 4.0 授权 | 纯文本 JSON，已核查无本地路径或隐私字段 |

### 8. AI 参与、独立性与利益关系披露

- **AI 参与**：本稿的文献定位、公式推导、验证脚本编写、实测运行及文案起草由 AI 助手 Google Antigravity（Gemini）辅助完成；全过程**未使用** Claude 模型或 Claude 工具。
- **独立性与复核边界**：本阶段结果为投稿方自查与自动化验证脚本产出，不构成独立第三方人类复核。
- **利益关系**：与 DrQ-v2 作者及所属机构（NYU / FAIR）无已知利益冲突。

## 证据摘抄

### 原文 · 文本
来源 https://arxiv.org/pdf/2107.09645v1#page=4
定位 Yarats 等，arXiv:2107.09645v1（2021-07-20）第 4 页 §3.1 Image Augmentation
批注 论文在此将双线性插值明确定义为“把每个像素替换为最近四像素的均值”，并声称这一修改带来全面性能提升。
~~~
In the settings of visual continuous control by DMC, this augmentation can be instantiated by first padding each side of 84 × 84 observation rendering by 4 pixels (by repeating boundary pixels), and then selecting a random 84 × 84 crop, yielding the original image shifted by ±4 pixels. We also find it useful to ⟦apply bilinear interpolation on top of the shifted image (i.e, we replace each pixel value with the average of the four nearest pixel values)⟧. In our experience, this modification provides an additional performance boost across the board.
~~~

### 对照 · 代码
来源 https://github.com/facebookresearch/drqv2/blob/c0c650b76c6e5d22a7eb5f2edffd1440fe94f8ef/drqv2.py#L24-L32
定位 facebookresearch/drqv2 · c0c650b · drqv2.py 第 24–32 行（RandomShiftsAug.forward 基础网格）
批注 eps=1/H 使基础网格落在填充后每个像素的精确中心 (2k+1)/H-1，相邻格点步长为 2/H，尚未引入任何亚像素偏移。
~~~
eps = 1.0 / (h + 2 * self.pad)
arange = ⟦torch.linspace(-1.0 + eps,
                        1.0 - eps,
                        h + 2 * self.pad,
                        device=x.device,
                        dtype=x.dtype)[:h]⟧
arange = arange.unsqueeze(0).repeat(h, 1).unsqueeze(2)
base_grid = torch.cat([arange, arange.transpose(1, 0)], dim=2)
base_grid = base_grid.unsqueeze(0).repeat(n, 1, 1, 1)
~~~

### 差异 · 代码
来源 https://github.com/facebookresearch/drqv2/blob/c0c650b76c6e5d22a7eb5f2edffd1440fe94f8ef/drqv2.py#L34-L45
定位 facebookresearch/drqv2 · c0c650b · drqv2.py 第 34–45 行（RandomShiftsAug.forward 随机平移与采样）
批注 第 34 行 torch.randint 仅采样整数位移，第 39 行乘以单像素步长 2/(h+2*pad) 后叠加到像素中心网格，再经第 45 行 align_corners=False 反归一化恰好落回整数格点 k+s，退化为整数裁剪而非四像素平均。
~~~
shift = ⟦torch.randint⟧(0,
                      2 * self.pad + 1,
                      size=(n, 1, 1, 2),
                      device=x.device,
                      dtype=x.dtype)
shift *= 2.0 / (h + 2 * self.pad)

grid = base_grid + shift
return F.grid_sample(x,
                     grid,
                     padding_mode='zeros',
                     align_corners=False)
~~~
