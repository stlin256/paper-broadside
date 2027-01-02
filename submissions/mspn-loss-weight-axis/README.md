# 新主张 · MMPose MSPN 多尺度权重错维

## 一句话标题

MSPN 旧版拼接多层权重时把监督层混进样本轴

## 一分钟读懂

姿态估计训练要为每个样本选出对应层的关键点权重。把三个样本的两层权重分别标记后，旧版选首层时混入了另一层，得到六行，选下一层时又越界。修复版每次取回三行，样本和层都对得上。这里用带数值标记的替身执行损失函数，未跑完整训练。

## 原说法

论文第 4 页 §3.3 说明每阶段四个尺度都用 L2 热图损失。实现注释也把权重标成 [B×N,L,K]，应按实例合并后再选尺度。

## 动手核对

取 3 个样本，每个有 2 层、1 个实例、3 个关键点。层索引 0 的三份权重分别填 11、12、13，索引 1 分别填 21、22、23。分别用两版代码拼接，再按索引 0 和 1 各取一次。逐样本检查选到了哪一层。

## 核对结果

旧版拼出 [6,1,3]，取索引 0 时每行首值依次为 11、21、12、22、13、23，取索引 1 越界。修复版得到注释要求的 [3,2,3]，两次分别取回 11、12、13 和 21、22、23。单层对照通过。

## 证据边界

这证明旧实现的张量轴契约在多层输入下不成立，不证明论文表格数值必然全部受影响。若实际训练只用单层或外部预处理已转置，反例不触发。需固定训练配置和数据再量化 AP 变化。

## 来源定位

论文 https://arxiv.org/pdf/1901.00148v1 v1，PDF 第 4 页 §3.3。旧实现 https://github.com/open-mmlab/mmpose/blob/de67839c2748bada18605ddfd283838f674acdc1/mmpose/models/heads/heatmap_heads/mspn_head.py#L395-L416。修复 PR https://github.com/open-mmlab/mmpose/pull/2993，合并提交 e0eb5d4f4dd9844ad1bd1bc7caa3251f7c9eec60。问题记录 https://github.com/open-mmlab/mmpose/issues/2991。

## 调查记录

### 补充对照

对 B=3、L=2、N=1、K=3，旧版第 397 行注释写的是 [B×N,L,K]，实际沿轴 0 拼成 [B×L,N,K]。分别单独执行两次选层，直接检查送入损失函数的每个值。索引 0 的六行混入两层，索引 1 在进入损失函数前已越界。这两项观察都不依赖损失函数是否允许广播。

### 固定版本与主张

对象是 MMPose 的 `MSPNHead.loss`。旧代码固定在提交 `de67839c2748bada18605ddfd283838f674acdc1`，修复代码固定在合并提交 `e0eb5d4f4dd9844ad1bd1bc7caa3251f7c9eec60`。旧文件 SHA-256 为 `a7d51bd36f55a367d712d5538c55e85aca4c6f50ad4cec953e44799fd05d59ec`，修复文件 SHA-256 为 `e0d0aeadba81d61ffc7bbaf6763127344ac9aed15478872220546ef8c73b2600`。原核查时主干同文件与修复文件哈希一致。

### 论文口径

arXiv `1901.00148v1` 的 PDF SHA-256 为 `63d878e73cd2137dcc3b926df1aa579fb2092166301dd8e9e6db6a22b6b7979e`。逐页使用 `pdftotext -f 4 -l 4 -layout` 核对第 4 页 §3.3。论文写明每阶段使用四种尺度的中间监督，所有尺度的热图使用 L2 损失。该口径要求权重按实例批次与尺度分开索引。

### 代码路径与反例

官方 MSPN COCO 配置启用 `GenerateTarget` 的 `multilevel=True`。旧版第 395–397 行对每个样本的 `[L,N,K]` 权重调用默认 `torch.cat`，结果为 `[B×L,N,K]`，随后第 416 行把轴 1 当作尺度索引。对两个样本、两层、一个实例、三个关键点，首层权重成为 `[4,3]`，而 `torch.stack` 得到的目标批次需要 `[2,3]`。PR #2993 在第 395–399 行改为沿第 1 轴拼接再交换前两轴，得到 `[B×N,L,K]`。

### 实跑方法

`evidence/witness.py` 通过标准库 `urllib` 下载两个固定提交，使用 `ast` 提取并执行上游 `MSPNHead.loss` 函数。见证脚本提供携带形状与权重标记的最小 Tensor 桩，不运行 PyTorch、MMPose、COCO 或模型推理。正常对照是单层监督，旧版通过。最小反例是两层监督，旧版在损失接口前两维契约处失败，修复版通过。原始输出在 `evidence/witness-output.json`。

### 上游更正与影响

上游 PR #2993 标题为 `[Fix] fix loss computation in MSPNHead`，并把该变更合入当前主干。Issue #2991 的公开复现记录为 `target_weights` 与 `target` 形状不匹配，示例形状是 `torch.Size([128, 6])` 对 `torch.Size([32, 6, 64, 48])`。本文只主张多层输入下的确定性形状缺陷，不估计 COCO AP、训练收敛或排名变化。单层设置是反例不触发的已跑对照。

### 查重与限制

本地 cases、submissions、在线 registry.json 和 GitHub 全量 PR 标题正文均以五组字符串查重，结果为零命中。MSPN、MMPose 不在用户给定排除清单。未运行完整训练或下载 COCO 数据，本版分享卡由站点函数生成。原创正文、脚本与核验记录按 MITNC-1.0（No Claude），原创结构化输出按 CC BY 4.0，第三方论文与代码按原许可引用。本调查仅使用 Codex（GPT-6.3 Astra），未调用 Claude。

### 附件清单

- [witness.py](evidence/witness.py)　标准库 AST 见证脚本，执行两个固定提交的真实函数
- [witness-output.json](evidence/witness-output.json)　见证脚本原始输出
- [source-check.txt](evidence/source-check.txt)　源码版本、行号、哈希和上游修复定位
- [pdf-page-check.txt](evidence/pdf-page-check.txt)　PDF 版本、SHA-256 和逐页核对记录
- [dedup-proof.txt](evidence/dedup-proof.txt)　四重查重结果
- [link-check.txt](evidence/link-check.txt)　公开链接状态核对
- [share-card.txt](evidence/share-card.txt)　站点函数生成的分享卡原文
- [interactive-card-record.md](evidence/interactive-card-record.md)　分享卡校验与互动复测状态

### 摘抄许可与人工核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅用于定位和核查，不重新授权。本版正文、摘抄、全部 8 份附件、互动步骤及分享卡的本人核对范围和利益关系声明均待投稿人确认。浏览器三步切换与复制回读待主代理复测。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/open-mmlab/mmpose/blob/de67839c2748bada18605ddfd283838f674acdc1/mmpose/models/heads/heatmap_heads/mspn_head.py#L395-L397
定位 de67839c，mspn_head.py 第 395–397 行
批注 拼接未指定维度，按轴 0 合并，注释预期层数位于轴 1。
~~~
        keypoint_weights = ⟦torch.cat⟧([
            d.gt_instance_labels.keypoint_weights for d in batch_data_samples
        ])  # shape: [B*N, L, K]
~~~
