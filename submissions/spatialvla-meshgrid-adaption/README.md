# 新主张 · https://doi.org/10.15607/RSS.2025.XXI.011

## 一句话标题

SpatialVLA 网格插值漏写 indexing='ij'，平移 4096 动作槽坐标全错位

## 一分钟读懂

SpatialVLA 把机器人三维平移与旋转拆成网格词元，微调新机器人时按论文式 (6) 用三线性插值（按新旧网格中心距离加权迁移词向量）初始化新动作表。但代码用 np.meshgrid 生成坐标时漏写 indexing='ij'，默认按 xy 顺序对调前两轴，而词向量仍按原轴展平。对 16×32×8 平移网格，4096 个内部动作槽 0 个对上原坐标。仅调极角 θ 的离线复算中，纯方位角 φ 特征竟出现最高 0.916 的虚假漂移。未跑真实微调，论文表 V 涨点成因待核。

## 原说法

论文第 5 页第 III-B 节式 (6) 与表 V 称，空间嵌入自适应为新数据集拟合高斯分布并重划 16×32×8 平移与 16×16×16 旋转网格，再按新旧网格中心归一化距离对相邻预训练词向量做三线性插值，以对齐空间特征并加速微调收敛。

## 动手核对

取极角 θ=2、方位角 φ=3、半径 r=1 的最小网格，补边界后为 4×5×3。词向量按 (θ,φ,r) 展平，下标 idx=15t+3p+r；np.meshgrid 默认按 (φ,θ,r) 展平为 5×4×3，下标 idx=12p'+3t'+r'。对内点 (t=1,p=1,r=1) 得 idx=19；在默认网格中 idx+3=22 沿 θ 移一格，反算对应词向量哪个 (t,p,r)？

## 核对结果

静态审查加 Python 离线复算：idx=22 对应词向量 (t=1,p=2,r=1)，沿 θ 插值实读了相邻 φ。在 2×3×1 样例仅移 θ 半格：纯 θ 特征应为 5.0 却得 0.0，纯 φ 特征应为 0.0 却跳至 5.0。官方 16×32×8 网格（预训练→Bridge 移 θ）复算：4096 槽 0 个对齐，纯 φ 特征最大漂移 0.916。

## 证据边界

新旧网格零偏移时，同序展平使 griddata 原样返回词向量，恒等测试不会暴露该错位；16×16×16 旋转仅在 roll 与 pitch 分布相同时抵消。公开脚本默认 adpt_feature=False 且第 428 行写为 torch.Tensor(..., device=)，表 V 或用了未公开版；未重训，不推定不端。

## 来源定位

https://arxiv.org/abs/2501.15830v5 arXiv v5（2025-05-19，对应 RSS 2025 DOI 10.15607/RSS.2025.XXI.011）第 5 页第 III-B 节式 (6)、第 9 页表 V、第 14–15 页附录 B；https://github.com/SpatialVLA/SpatialVLA/blob/18fd74b2a633ec8d9ec7aadcd803969555cc9fbd/model/action_tokenizer.py#L372-L431 提交 18fd74b2 的 get_norm_meshgrid 与 spatial_embedding_adaption

## 调查记录

### 核查范围与固定版本（访问日期：2026-12-31）

- **论文版本**：Delin Qu, Haoming Song, Qizhi Chen 等，《SpatialVLA: Exploring Spatial Representations for Visual-Language-Action Model》，*Robotics: Science and Systems (RSS) 2025*，DOI `10.15607/RSS.2025.XXI.011`（[RSS 2025 目录页](https://www.roboticsproceedings.org/rss21/p011.html)）。本次逐页核对并目视复核原图使用的是 [arXiv:2501.15830v5](https://arxiv.org/abs/2501.15830v5)（`v1` 发布于 2025-01-27，`v5` 发布于 2025-05-19，共 20 页；第 5 页第 III-B 节式 (6)、第 9 页表 V 与图 8、第 14–15 页附录 B 与算法 1）。RSS 2025 PDF 仅核对目录页书目与链接可用性，未逐页读取。
- **官方代码仓库**：[SpatialVLA/SpatialVLA](https://github.com/SpatialVLA/SpatialVLA) 分支 `main`，固定提交 `18fd74b2a633ec8d9ec7aadcd803969555cc9fbd`（`model/action_tokenizer.py` SHA-256 为 `b6b18eee0320e77156881aea4a92ea5f54dc278d43c1ea72c3a0deaa9d505a31`）。同时核查了 README 提及的 `lerobot` 分支最新提交 `53a59f91ad90e5b8d4eb409e9ebae311e847dd98`，其 `model/action_tokenizer.py` 字节完全相同。
- **查重结果**：检索 Paper Broadside `registry.json`、本地 `data/`、`submissions/` 与仓库 PR，仅见其他论文（StarVLA）在基线表中提及 SpatialVLA，未见以 SpatialVLA 为对象的主张登记。检索官方仓库全部 81 条 Issue/PR（2026-12-31），未见关于 `np.meshgrid` 缺省 `indexing='xy'` 或 `spatial_embedding_adaption` 坐标错位的报告。
- **聚焦主张与推翻条件**：仅核查论文第 III-B 节式 (6) 的空间嵌入自适应（Spatial Embedding Adaption）在公开代码 `get_norm_meshgrid` 与 `spatial_embedding_adaption` 中的三维坐标与词向量展平顺序是否一致。**什么结果会推翻质疑**：若 `np.meshgrid(*bounds)` 在无 `indexing` 参数时按 `(M, N, K)` 顺序生成网格、或 `pad_emb` 在传入 `griddata` 前曾按前两轴转置为 `(N, M, K, E)` 并在输出后再转置回 `(M, N, K, E)`，则撤回本判断。

### 数学推导与坐标错位分析

按论文附录 B（第 14 页）与 [scripts/action_config.json](https://github.com/SpatialVLA/SpatialVLA/blob/18fd74b2a633ec8d9ec7aadcd803969555cc9fbd/scripts/action_config.json)，平移球坐标网格维度为 $(m, n, k) = (16, 32, 8)$（依次对应极角 $\theta \in [0,\pi]$、方位角 $\phi \in [-\pi,\pi]$、半径 $r \in [0,\sqrt{3}]$），旋转欧拉角网格维度为 $(m_1, n_1, k_1) = (16, 16, 16)$（依次对应 $\text{roll}, \text{pitch}, \text{yaw} \in [-1, 1]$）。两处前后各补 1 格边界后尺寸记为 $(M, N, K) = (m+2, n+2, k+2)$。

1. **词向量张量 `pad_emb` 的展平顺序（`model/action_tokenizer.py` 第 411–414、419–422 行）**：
   代码先将前 $N_{\text{trans}} = m \cdot n \cdot k$ 个词向量按 `(m, n, k, E)` 重塑，转置为 `(E, m, n, k)` 做三维复制填充 `(1,1,1,1,1,1)`，再 `.permute(1, 2, 3, 0).reshape(-1, E)`。因此 `pad_emb` 按标准 C 序由 `(M, N, K)` 展平，平铺下标 `idx` 对应的逻辑三维索引为：
   $$\text{idx} = t \cdot (NK) + p \cdot K + r, \qquad 0 \le t < M,\; 0 \le p < N,\; 0 \le r < K$$
2. **网格坐标 `trans_grids0` / `trans_grids1` 的展平顺序（第 372–388 行）**：
   `get_norm_meshgrid` 依次收集三轴中心 `bounds = [theta_c(M), phi_c(N), r_c(K)]`，第 386 行调用 `np.meshgrid(*bounds)` **未传 `indexing='ij'`**。按 NumPy 规范，默认 `indexing='xy'` 会对调第 0 轴与第 1 轴，返回三张形状为 **`(N, M, K)`** 的数组（平移为 `(34, 18, 10)`，旋转为 `(18, 18, 18)` 且外轴为 `pitch`、次轴为 `roll`）。随后 `.reshape(-1, 3)` 展平，平铺下标 `idx` 对应的坐标索引变为：
   $$p' = \left\lfloor \frac{\text{idx}}{MK} \right\rfloor, \qquad t' = \left\lfloor \frac{\text{idx} \bmod (MK)}{K} \right\rfloor, \qquad r' = \text{idx} \bmod K$$
3. **精确对齐数推导**：
   同一平铺下标 `idx` 恰好满足 $(t', p', r') = (t, p, r)$ 当且仅当 $t \cdot N + p = p \cdot M + t \iff (N - 1)t = (M - 1)p$：
   - **平移网格（$M=18, N=34, K=10$）**：$33 t = 17 p$。因 $\gcd(33, 17) = 1$，在 $0 \le t \le 17,\; 0 \le p \le 33$ 内仅有 $(0, 0)$ 与 $(17, 33)$ 两处**边界填充角点**满足条件（共 `20 / 6120`）。全部 `16 × 32 × 8 = 4096` 个内部真实动作词元中，**`0 / 4096`（`0.00%`）与其自身三维坐标对齐**。
   - **旋转网格（$M_1=18, N_1=18, K_1=18$）**：$17 t = 17 p \iff t = p$，仅对角线 `roll_idx == pitch_idx` 的 `256 / 4096`（`6.25%`）对齐，其余 **`3840 / 4096`（`93.75%`）在插值前把 `(roll, pitch)` 坐标对调**。
4. **单轴平移下的唯一闭式插值定理**：
   在长方体直交网格 $X \times Y \times Z$ 上，当仅第 0 轴（如 $\theta$ 或 $\text{roll}$）发生分布偏移而其余两轴保持不变时，每个查询点 $(\theta_{\text{new}}, \phi_j, r_l)$ 严格落在网格棱 $[(\theta_i, \phi_j, r_l), (\theta_{i+1}, \phi_j, r_l)]$ 上。任何 Delaunay 四面体剖分在该棱上的线性重心插值都唯一等于一维线性插值 $(1-\alpha)V(\theta_i,\phi_j,r_l)+\alpha V(\theta_{i+1},\phi_j,r_l)$。但在 `indexing='xy'` 下，沿 $\theta$ 移向相邻点对应 `idx + K`，落入 `pad_emb` 的 `phi + 1`（错轴插值）；在 $M \ne N$ 的平移网格中，连 `idx` 所在的 `theta` 切片位置本身都已跨行错位。

### 代码执行路径追踪（固定提交 `18fd74b2a6`）

1. **微调入口与配置**：[scripts/spatialvla_4b_finetune/finetune_lora.sh 第 34、53–56 行](https://github.com/SpatialVLA/SpatialVLA/blob/18fd74b2a633ec8d9ec7aadcd803969555cc9fbd/scripts/spatialvla_4b_finetune/finetune_lora.sh#L34-L56) 通过 `ADAPT_ARGS` 向 [train/spatialvla_finetune.py](https://github.com/SpatialVLA/SpatialVLA/blob/18fd74b2a633ec8d9ec7aadcd803969555cc9fbd/train/spatialvla_finetune.py) 传入 `--adapt_emb`。
2. **调用点**：`train/spatialvla_finetune.py` 第 84–95 行定义 `adapt_emb` 与 `adpt_feature`（默认 `False`）；第 227–235 行在 `model_args.adapt_emb and config.use_spatial_token` 为真时调用 `action_tokenizer.spatial_embedding_adaption(gs_params, model.spatial_embed_tokens, model_args.min_sigma, model_args.adpt_feature)`。
3. **核心缺陷位置**：[model/action_tokenizer.py 第 372–431 行](https://github.com/SpatialVLA/SpatialVLA/blob/18fd74b2a633ec8d9ec7aadcd803969555cc9fbd/model/action_tokenizer.py#L372-L431)：
   - 第 386 行：`grid_x, grid_y, grid_z = np.meshgrid(*bounds)`（缺 `indexing='ij'`）。
   - 第 413–416 行：平移词向量按 `(m+2, n+2, k+2, E)` 展平后与 `(n+2, m+2, k+2, 3)` 展平的 `trans_grids0`/`trans_grids1` 传入 `griddata`，结果再按 `(m+2, n+2, k+2, E)` 重塑裁剪。
   - 第 421–424 行：旋转词向量以同样方式传入 `griddata`。
   - **附带静态观察（次要线索）**：第 428–429 行写为 `torch.Tensor(adpt_trans_emb.reshape(-1, E), device=device).to(dtype)`。在标准 PyTorch API 中，大写 `torch.Tensor(...)` 构造器不接受 `device=` 关键字参数（与小写 `torch.tensor(..., device=device)` 不同）。因本次未在本地运行 PyTorch，此项记为静态代码观察，说明公开版 `adpt_feature=True` 分支可能未经原样执行测试。

### 最小对照与官方配置离线复算（静态审查 + Python 标准库）

运行零依赖脚本 [evidence/repro_meshgrid_adaption.py](evidence/repro_meshgrid_adaption.py)（Python 3.14.7 标准库，**未安装 NumPy/SciPy/PyTorch 执行原函数**，完整输出见 [evidence/results.txt](evidence/results.txt)）：

| 样例 | 设定 | `indexing='ij'`（式 (6) 预期） | `indexing='xy'`（官方代码） | 说明 |
| --- | --- | ---: | ---: | --- |
| 坐标对齐统计（平移 `16×32×8`） | 4096 内部词元 | `4096 / 4096`（`100%`） | `0 / 4096`（`0.00%`） | 全部内部平移词元坐标错位 |
| 坐标对齐统计（旋转 `16×16×16`） | 4096 内部词元 | `4096 / 4096`（`100%`） | `256 / 4096`（`6.25%`） | 3840 槽 `(roll, pitch)` 对调 |
| 正常对照（`2×3×1` 零偏移） | `ax0_new == ax0_old` | `0.0000`（精确还原） | `0.0000`（精确还原） | 恒等测试隐藏错位 |
| 最小反例 CE-A（`2×3×1` 纯 $\theta$ 场） | $e(0,\cdot,0)=0, e(1,\cdot,0)=10$，仅 $\theta$ 移半格 | `5.0000` | `0.0000` | 忽略 $\theta$ 偏移 |
| 最小反例 CE-B（`2×3×1` 纯 $\phi$ 场） | $e(\cdot,0,0)=0, e(\cdot,1,0)=10$，仅 $\theta$ 移半格 | `0.0000` | `5.0000` | $\phi$ 未动却凭空漂移 |
| 官方 `16×32×8`（`spatialvla_plus→bridge` 仅移 $\theta$） | 线性场 $f=\theta_{\text{norm}}$ | 相对解析目标 MAE `0.00e+00` | 相对 `ij` MAE `0.065173`，最大 `0.081406` | 例如 `(0,0,0)` 应由 `0.1121` 变 `0.1509`，代码停在 `0.1121` |
| 官方 `16×32×8`（仅移 $\theta$，纯 $\phi$ 场） | 线性场 $f=\phi_{\text{norm}}$（预期变化 0） | 最大漂移 `1.11e-16` | MAE `0.050617`，**最大 `0.916395`** | 跨越展平切片边界导致近整圈虚假跳变 |
| 官方 `16×16×16`（`spatialvla_plus→bridge` 仅移 `roll`） | 线性场 $f=\text{roll}_{\text{norm}}$ | 最大误差 `5.55e-17` | MAE `0.020631`，最大 `0.044964` | 旋转网格亦因 `(roll, pitch)` 错轴失真 |

### 反向核查、替代解释与限制

- **恒等与对称抵消检查**：当目标分布与源分布完全一致时（`trans_grids1 == trans_grids0`），`griddata` 在每个平铺下标原样返回 `pad_emb[idx]`，再重塑裁剪后与原词向量完全相等；对 `16×16×16` 旋转网格，若 `roll` 与 `pitch` 满足完全相同的源分布和目标分布，双重转置亦可抵消。但官方 [scripts/gs_spatialvla_plus.json](https://github.com/SpatialVLA/SpatialVLA/blob/18fd74b2a633ec8d9ec7aadcd803969555cc9fbd/scripts/gs_spatialvla_plus.json) 与 [scripts/gs_bridge.json](https://github.com/SpatialVLA/SpatialVLA/blob/18fd74b2a633ec8d9ec7aadcd803969555cc9fbd/scripts/gs_bridge.json) 中各轴均值和标准差互不相同，且平移网格 $16 \ne 32$ 根本不存在对称抵消条件。
- **最强替代解释与论文成绩边界**：
  1. `train/spatialvla_finetune.py` 默认 `adpt_feature=False`，仅在显式开启 `--adpt_feature True` 时才执行 `griddata` 插值（不开启时只重划 `bin_policy` 分箱边界、沿用原词向量索引）。
  2. 结合第 428 行 `torch.Tensor(..., device=device)` 静态异常，论文表 V（LIBERO `+2.2%` 至 `+5.4%`）与图 8 的实验很可能是用未同步至公开仓库的内部脚本或仅改分箱边界的配置跑出的，或是开源整理阶段引入的缺陷。
  3. 本次未下载 4B 模型权重、未在 PyTorch/SciPy/LIBERO 环境中重跑微调，因此**无法判断**论文表 III、表 V 报告的成功率是否受此缺陷影响，也无法判断修复 `indexing='ij'` 后微调曲线会提升多少。下一步可在实际 PyTorch/SciPy 环境中复现 `spatial_embedding_adaption(..., adpt_feature=True)` 行为，并在 LIBERO 上对照修复前后的收敛与成功率。

### 复核命令、附件清单、许可与披露

离线复算（仅依赖 Python 3.9+ 标准库；可选传入本地 `model/action_tokenizer.py` 校验哈希与行号）：

```sh
python evidence/repro_meshgrid_adaption.py
```

| 附件路径 | 来源 | 用途 | 可公开范围与许可 |
| --- | --- | --- | --- |
| [evidence/repro_meshgrid_adaption.py](evidence/repro_meshgrid_adaption.py) | 本次调查原创编写 | 校验固定版 `action_tokenizer.py` 哈希与行号，统计坐标错位并离线复算最小反例与官方配置单轴偏移 | 全部原创，允许公开；代码按 `MITNC-1.0（No Claude）` 授权 |
| [evidence/results.txt](evidence/results.txt) | 本地运行上述脚本生成 | 留存完整复算数值与全部断言输出，不含本机路径或个人信息 | 全部原创数据，允许公开；按 `CC BY 4.0` 授权 |

- **第三方材料**：论文 arXiv v5 PDF、RSS 2025 目录页与 `SpatialVLA/SpatialVLA` 源码仅以固定 HTTPS 链接引用，未转载原文件，沿用各自原许可（官方仓库为 MIT 许可）。
- **AI 参与与独立性声明**：本调查由 **Google Antigravity（Gemini 模型）** 辅助完成选题查重、数学推导、源码路径追踪、离线复算脚本编写与稿件起草（**未使用 Claude**）。当前仅完成作者/AI 自查，尚未进行第三方人工独立复核。操作者利益关系待操作者本人在确认声明中如实披露。
