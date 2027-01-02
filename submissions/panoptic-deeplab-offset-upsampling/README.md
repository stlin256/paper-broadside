# 新主张 · Panoptic-DeepLab（CVPR 2020）多尺度偏移缩放轴向失配

## 一句话标题

裁切尺寸与目标尺寸决定 Panoptic-DeepLab 偏移单位

## 一分钟读懂

多尺度 helper 先把 33×65 在 scale=.5 下裁成 16×32，再补齐到 65×97，然后把两个 offset 都乘 2。`align_corners=True` 按轴端点映射应分别乘 64/15≈4.2667 与 96/31≈3.0968。补齐和缩放是两步，不能混为一谈。scale=1 对照仍是 33×65→65×97，统一乘 1，而端点映射是 2 与 1.5。见证只锁定几何关系，不推断 PQ/AP。

## 原说法

论文第 4 页用 `argmin_k ||C_k−((i,j)+O(i,j))||²` 定义分组。代码的 `group_pixels` 在最终张量上建立 y、x 坐标并直接相加 offset，因此两个量必须使用同一目标网格的轴向单位。

## 动手核对

分别运行两个对照：scale=.5 时原图 33×65 先裁为 16×32，再映到目标 65×97；scale=1 时仍由 33×65 映到 65×97。对 offset `[1,1]`，按 `align_corners=True` 计算每轴端点因子，与 helper 的统一乘数 `1/scale` 比较。运行 `python3 evidence/witness.py`。

## 核对结果

scale=.5 时上游为 `[2,2]`，按轴参考为 `[4.2666667,3.0967742]`；scale=1 时上游为 `[1,1]`，按轴参考为 `[2,1.5]`。正常 3×5→5×9 对照两法均为 `[2,2]`，semantic 值均为 7。

## 证据边界

这是多尺度后处理的轴向坐标失配，反例不等于所有图像都会错，也没有量化 PQ 或 AP 的变化。若目标与源两轴比例恰好相同，统一 `1/scale` 可以等价。还需锁定该提交、配置、checkpoint 和评测集，统计最近中心发生改变的像素及最终指标。

## 来源定位

论文：https://arxiv.org/abs/1911.10194v3 v3 PDF第4页§3.2，SHA-256 `78528a5a91f1f98b34138e145f91589f10315ddd405aa6c8a5889abe9a2c822e`；代码：https://github.com/bowenc0221/panoptic-deeplab 合并提交 d79a357（与当前 master 字节一致，`test_utils.py:26-34`、`instance_post_processing.py:53-75`）；已合并 PR #29 https://github.com/bowenc0221/panoptic-deeplab/pull/29。

## 调查记录

### 公式与实现

论文第 4 页的分组式为 `k̂_i,j = argmin_k ||C_k − ((i,j) + O(i,j))||²`。合并提交的 `upsample_predictions` 先执行 `F.interpolate(..., align_corners=True)`，再对含 `offset` 的张量统一执行 `out *= 1.0 / scale`。同一提交的 `group_pixels` 在最终高宽上用 `torch.arange(height)` 和 `torch.arange(width)` 建立坐标，并把 `(offset_y, offset_x)` 直接加到坐标。其多尺度补齐公式在原图 33×65、scale=.5 时给出裁切后源 16×32、目标 65×97。双线性插值的 align-corners 坐标映射要求 y 乘 `(H_t−1)/(H_s−1)`，x 乘 `(W_t−1)/(W_s−1)`。新增 scale=1 对照保持 33×65→65×97，helper 统一乘数为 1，而端点因子为 2 与 1.5，说明补齐尺寸与偏移缩放是两件事。

### 固定版本与执行

`evidence/witness.py` 只用 Python 标准库在线拉取 `d79a357a4861aec68f24abc4ec4c4c72d7321c5c` 的 `test_utils.py`，校验 SHA-256 `b9ff106bf3b3c10447030fd915df07271cbbf3d37f86d837cecf2dbe0340cfce`，再用 AST 提取 `upsample_predictions` 并配合最小插值 stub 执行。参考值按 per-axis align-corners 比例独立计算，输出同时记录 scale=.5 的 16×32→65×97 和 scale=1 的 33×65→65×97 对照。`evidence/witness-output.txt` 保存原始输出，运行过程中不落第三方源码文件。本次批次修订的 `witness.py`、`witness-output.txt`、`share-card.txt` SHA-256 分别为 `70e70d97b46c977449b389cdd5a674ca3ca7cf45da99f0f06f782f203564dc28`、`640c38cbf3868a5cdd2175187b472c50f3ddc60f22a2503ee5047973b59eb113`、`9a353336764b88c5eaede2fbbc140f2a2c24715986cf4e55ea2870accfe90303`。变更范围覆盖 README 与现有 6 份附件；本人核对、公开同意与利益关系未代签。

### 上游核实、互动卡预览与边界

PR #29 的逐字标题为 “Implements multi-scale and flip test”，作者 `author_association=OWNER`，状态 closed 且已合并，合并时间为 2020-07-22，合并提交为 `d79a357`，且与当前 `master`（`cf8e20bb`）的 `segmentation/utils/test_utils.py` 字节完全一致（SHA-256 均为 `b9ff106b...`）。相关 Issue #25 的提问者 `author_association=NONE`，维护者回复为 `OWNER`；本稿没有把普通评论者称为维护者。未做全量 Cityscapes、Mapillary 或 COCO 重跑。此前版本此前版本已在 Paper Broadside 构建后的 `/contribute/` 页面完成真实 GenUI 互动卡解析、步骤切换与复制文本校验，结果见 [evidence/share-card.txt](evidence/share-card.txt) 与 [evidence/interactive-card-record.md](evidence/interactive-card-record.md)。

OpenAI Codex（GPT-6.3 Astra）协助完成资料检索、AST 见证、独立复核与互动卡实测，未调用 Claude。原创代码与文档按 MITNC-1.0（No Claude）提供，原创数据按 CC BY 4.0 提供；Panoptic-DeepLab 第三方代码保留其原许可，仅保留链接与哈希；末尾摘抄只保留固定提交的短代码片段，保留其原许可与上下文。本人核对、公开同意与签名未代签，待操作者实际确认。

### 附件清单

- [evidence/dedup-proof.txt](evidence/dedup-proof.txt)　四路实时查重精简记录，允许公开。
- [evidence/upstream-proof.txt](evidence/upstream-proof.txt)　Issue/PR 作者关联、标题和状态核验，允许公开。
- [evidence/witness.py](evidence/witness.py)　纯 Python 标准库 AST 见证脚本，允许公开。
- [evidence/witness-output.txt](evidence/witness-output.txt)　见证脚本原始输出，允许公开。
- [evidence/share-card.txt](evidence/share-card.txt)　Astro `/contribute/` 互动卡导出的完整分享文本，允许公开。
- [evidence/interactive-card-record.md](evidence/interactive-card-record.md)　`/contribute/` 页面三步切换与复制文本实测记录，允许公开。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/bowenc0221/panoptic-deeplab/blob/d79a357a4861aec68f24abc4ec4c4c72d7321c5c/segmentation/utils/test_utils.py#L30-L32
定位 d79a357a，test_utils.py 第 30–32 行
批注 双线性插值后，旧 helper 对 y、x 两个偏移分量都使用同一个 `1/scale`，矩形端点映射需要分别核对两轴。
~~~
        out = F.interpolate(pred[key], size=input_shape, mode='bilinear', align_corners=True)
        if 'offset' in key:  #The order of second dim is (offset_y, offset_x)
            out *= ⟦1.0 / scale⟧
~~~
