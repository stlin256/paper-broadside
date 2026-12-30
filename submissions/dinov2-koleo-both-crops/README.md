# 新主张 · https://arxiv.org/abs/2304.07193v2

## 一句话标题

DINOv2 论文说 KoLeo 只加在第一张全局裁剪上，代码却对两张相加并把日志除二

## 一分钟读懂

DINOv2 在训练时会给每张图生成两张较大的全局裁剪，并用 KoLeo 正则项把同一批图片的特征推开，防止特征挤成一团。附录写明：只对第一张全局裁剪计算该正则项，权重为 0.1。但开源代码实际把两张全局裁剪各自的正则项直接相加再乘 0.1（且两张裁剪的数据增强并不相同），实际反向传播权重变成 2 倍；同时训练日志里却除以 2 再输出。这里只核对公式与代码差异，不涉及造假，也未重跑大模型训练。

## 原说法

论文 arXiv 2304.07193 v1（2023-04-14）与 v2（2024-02-02，TMLR 版）附录 A.1 原话均写明：在单张 GPU 内所有样本第一张全局裁剪的类别令牌之间施加 KoLeo 正则，权重为 0.1，且该步不做跨卡通信。正文第 2 节另提示更多细节可见开源代码。

## 动手核对

假设两张全局裁剪各有 4 个在单位圆上均匀正交的特征点，彼此最近邻距离均为根号 2，此时单张裁剪的 KoLeo 损失约为负 0.3466，配置权重为 0.1。请先手算三个数：按论文只算第一张裁剪（权重 0.1）是多少？代码把两张裁剪相加再乘 0.1 是多少？日志再把该结果除以 2 显示是多少？

## 核对结果

独立复算与静态代码核对一致：按论文口径反向传播值为负 0.0347；官方代码对两张全局裁剪求和，反向传播值为负 0.0693，恰好是论文口径的 2 倍；日志字段除以 2 后显示为负 0.0347，正好掩盖了 2 倍系数。若只微调第二张裁剪使两点距离缩至 0.10，论文值不变且对其梯度为 0，代码对其梯度约为负 0.4971。

## 证据边界

代码日志除二处的注释提示作者可能有意改为双裁剪并保留旧日志尺度（iBOT 损失日志同样除二），且正文指引读者参考开源代码，因此这属于附录文档与代码及日志口径不一致，不是学术不端。我们只做了纯 Python 公式复算，未重跑 ViT 预训练，无法判断 2 倍权重与第二张裁剪梯度对主表精度或检索指标有多大影响。

## 来源定位

https://arxiv.org/abs/2304.07193v2 v2附录A.1（supp-implem.tex:50-51，与v1一致）及正文approach.tex:5；代码facebookresearch/dinov2@7764ea0f912e53c92e82eb78a2a1631e92725fc8：ssl_meta_arch.py:291,311-320,337,340、ssl_default_config.yaml:49、collate.py:16、augmentations.py:73-80,92-93,99-106、koleo_loss.py:18-48、train.py:277-292（访问2026-12-30）

## 调查记录

### 核查对象与固定版本

- 论文：*DINOv2: Learning Robust Visual Features without Supervision*
  - `arXiv:2304.07193v1`（2023-04-14）与 `arXiv:2304.07193v2`（2024-02-02，TMLR 版，访问时为最新版本）
  - 附录 A.1（`supp-implem.tex:50-51`）两版原文完全一致：*"We apply the KoLeo regularizer with a weight of 0.1 between the class tokens of the first global crop, for all samples within a GPU without cross-communication for this step."*
  - 正文 `approach.tex:5` 提示：*"more details can be found in the related papers, or in our open-sourced code."*
- 官方仓库：`https://github.com/facebookresearch/dinov2`，提交 `7764ea0f912e53c92e82eb78a2a1631e92725fc8`（访问日期 2026-12-30）。经 Atom 提交记录核对，`ssl_meta_arch.py` 的损失逻辑自 2023-04-17 初始提交 `fc49f49d734c767272a4ea0e18ff2ab8e60fc92d` 起未改动（后续两次提交分别为 `ebc1cba1096d` xFormers 环境变量与 `81b2b6419385` 许可证更新）。

### 代码路径核对（静态推断）

1. **配置**：`dinov2/configs/ssl_default_config.yaml:49` 设置 `dino.koleo_loss_weight: 0.1`。`vitg14.yaml`、`vitl14.yaml`、`vitl16_short.yaml` 均未覆盖该键，全部继承 `0.1`。
2. **裁剪拼接**：`dinov2/data/collate.py:16` 按 `[crop_0 for all samples, crop_1 for all samples]` 拼接两张全局裁剪，前 `B_gpu` 条为第一张全局裁剪，后 `B_gpu` 条为第二张全局裁剪。
3. **非对称数据增强**：`dinov2/data/augmentations.py:73-80,92-93,99-106` 对两张全局裁剪使用不同增强分布：`global_crop_1` 固定使用 `GaussianBlur(p=1.0)` 且无日晒化（solarize）；`global_crop_2` 使用 `GaussianBlur(p=0.1)` 加 `RandomSolarize(threshold=128, p=0.2)`。两者并非同分布副本。
4. **单裁剪损失实现**：`dinov2/loss/koleo_loss.py:18-48` 对输入做 $\ell_2$ 归一化、通过点积矩阵对角置 `-1` 查找最近邻，再用 `nn.PairwiseDistance(2, eps=1e-8)` 计算距离并取 `-torch.log(distances + eps).mean()`。
5. **双裁剪求和与日志除二**：`dinov2/train/ssl_meta_arch.py:291,311-320`：
   - `loss_scales = 2`（第 291 行）
   - `koleo_loss = self.cfg.dino.koleo_loss_weight * sum(self.koleo_loss(p) for p in student_cls_tokens.chunk(2))`（第 314–316 行），即实际加到 `loss_accumulator`（第 317 行）上的是 $0.1 \times (\mathcal{L}_{\mathrm{koleo}}(c_1) + \mathcal{L}_{\mathrm{koleo}}(c_2))$。
   - `loss_dict["koleo_loss"] = koleo_loss / loss_scales`（第 318–319 行），注释写明 `# this is to display the same losses as before but we can remove eventually`。
   - 同一文件第 337、340 行对 `ibot_loss` 同样做 `loss_dict["ibot_loss"] = ibot_patch_loss / 2`，而 `loss_accumulator` 加的是未除 2 的 `ibot_patch_loss`。`dinov2/train/train.py:277-292` 直接对 `loss_dict` 求和记作 `total_loss`，因此日志中的 `total_loss` 与实际反向传播的 `loss_accumulator` 不相等。

### 独立复算与最小对照

附件脚本 [evidence/verify_dinov2_koleo.py](evidence/verify_dinov2_koleo.py) 仅使用 Python 3 标准库（无 PyTorch、无网络访问），按公式复算 `KoLeoLoss`（含 `nn.PairwiseDistance(2, eps=1e-8)` 的精确定义 `||a - b + eps||_2`），并做中心差分梯度核对。运行 `python3 -I evidence/verify_dinov2_koleo.py` 结果如下（Python 3.12.9，退出码 0）：

| 场景 | 口径 | 数值 | 相对说明 |
|---|---|---|---|
| 正常对照（`c1 == c2`，单位圆 4 正交点） | 单裁剪解析值 $-\ln\sqrt{2}$ | `-0.34657359` | 与脚本一致 |
| 正常对照 | 论文反向传播 $0.1 L_1$ | `-0.03465736` | 基准 |
| 正常对照 | 代码反向传播 $0.1 (L_1+L_2)$ | `-0.06931472` | 论文口径的 **2.000000 倍** |
| 正常对照 | 代码日志 `backprop / 2` | `-0.03465736` | 反向传播值的 **0.500000 倍** |
| 最小反例（仅将 `c2[1]` 移至角 `0.1 rad`，$d=0.09995834$） | 论文反向传播 $0.1 L_1$ | `-0.03465736` | 不变 |
| 最小反例 | 代码反向传播 $0.1 (L_1+L_2)$ | `+0.06316405` | 相对论文差 `+0.09782141` |
| 最小反例 | 代码日志 `backprop / 2` | `+0.03158202` | 较反向传播低报 `+0.03158202` |
| 最小反例对 `c2[1].y` 中心差分梯度（`h=1e-5/1e-6/1e-7`） | 论文 / 代码 / 日志 | `0.00000000` / `-0.49708738` / `-0.24854369` | 代码解析值 `-0.49708743`（误差 $\le 4.97\times 10^{-8}$） |

说明：上述数值均为独立公式复算，并非执行原 PyTorch 分布式训练所得。

### 反向核查与未做项

- **最强替代解释**：`ssl_meta_arch.py:319` 的行内注释表明作者可能有意将单裁剪/均值实现重构为双裁剪求和，并保留除以 `loss_scales` 的旧日志尺度以便与历史实验曲线对齐；同时 `approach.tex:5` 已提醒读者参考开源代码。即便如此，TMLR 正式版 `v2` 附录仍保留“第一张全局裁剪、权重 0.1”的表述，按论文复现者会得到一半的正则权重且对第二张非对称增强裁剪无 KoLeo 梯度。
- **公开讨论检索**：通过网页检索到 `facebookresearch/dinov2#101` 与 `facebookresearch/dinov2#143`（均为关于 `koleo_loss` 出现负值的问答），未见针对双裁剪求和或 2 倍权重/日志除二的 issue 或 PR。因匿名访问 `api.github.com` 触发 60 次/小时的 403 限流，未能遍历仓库全部 issue。
- **查重**：在登记库及检索到的开放 PR 中均无 DINOv2 相关记录（已排除既有 SimCLR 与 ciFAIR 案件）。
- **同期检查但未并入本主张的次要观察**：`approach.tex` 中将教师端操作口语误写为“先 softmax 再 centering”（代码实际为先减去 center 再 softmax）；`iBOTPatchLoss` 按图平均而非按掩码块等权，系直接沿用 `bytedance/ibot`（`main_ibot.py:544-545`）。
- **未做项**：未在 GPU 上执行 ViT-L/g 预训练与下游评测，因此无法断言该差异是否改变论文主表分数或排序。本报告仅指出文档、实际优化目标与日志口径之间的可复核差异，不构成学术不端指控。

### 附件说明、AI 披露与许可

- 附件：[evidence/verify_dinov2_koleo.py](evidence/verify_dinov2_koleo.py)（纯标准库 Python 3.9+ 离线复算脚本，来源为本次核查原创，无外部数据与隐私信息，允许公开，按 `MITNC-1.0（No Claude）` 许可发布；数据口径说明按 `CC BY 4.0`）。
- AI 参与与独立性声明：本稿由 Google Antigravity + Gemini（未使用 Claude）协助文献核对、代码路径梳理、复算脚本编写与稿件起草；AI 交叉自查不计作人工独立复核。提交前需由操作者核对全文与附件并决定是否公开。
- 利益关系：无利益冲突，与 DINOv2 作者或相关机构无关联。
