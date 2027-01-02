## 一句话标题

MMDetection 过滤掉全部框后，有掩码时可能先报错

## 一分钟读懂

图像增强可能删掉全部目标框。MMDetection 的 Albu 后处理可以跳过没有标注的图片。但当它按空索引筛选掩码，再读取第一张掩码的尺寸时，跳过图片的判断还没执行。相同空索引下，去掉掩码字段就能正常跳过。

## 原说法

固定版源码文档第 1598–1599 行把 skip_img_without_anno 定义为增强后没有标注时跳过图片。MMDetection 论文 arXiv:1906.07155v1 第 1 页把工具箱定位为目标检测与实例分割的训练、推理和基准平台。按该接口约定，全部框被过滤时应返回空结果或跳过图片，而不应先索引不存在的掩码。

## 动手核对

开启 filter_lost_elements 和 skip_img_without_anno。令框和 idx_mapper 都为空。一次提供掩码和原掩码对象，一次省略 masks。按索引筛完后，哪次还会尝试读取第一张掩码的尺寸？

## 核对结果

固定版带掩码时，筛选得到空数组，读取首项抛出 IndexError。省略 masks 时返回 None。旧版两次都返回 None。保留一个框、掩码从 2×3 转为 3×2 时，固定版正确记录 3×2，旧版仍记 2×3。

## 证据边界

仅限存在框字段、开启丢失元素过滤、提供掩码并按空索引重建的路径。测试执行真实后处理函数，数组和掩码对象用替身，未跑完整增强流水线，无法估算触发频率或训练影响。

## 来源定位

论文 https://arxiv.org/abs/1906.07155v1 第1页。源码 https://github.com/open-mmlab/mmdetection/blob/cfd5d3a985b0249de009b67d04f37263e11cdf3d/mmdet/datasets/transforms/transforms.py#L1598-L1775，对照 https://github.com/open-mmlab/mmdetection/blob/dfffb992b5f9cd668f8b813c0e3aeb35e4374187/mmdet/datasets/transforms/transforms.py#L1751-L1777。形状修复见 https://github.com/open-mmlab/mmdetection/pull/11280。SHA-256 见附件。

## 调查记录

### 缺陷链

固定版 Albu 在开启过滤时使用索引还原标注。若框字段存在且提供了掩码，按空索引筛选后没有首项可读。此时读取尺寸会早于无标注图片的跳过判断。

### 前后提交对照

合并前提交 `dfffb992b5f9cd668f8b813c0e3aeb35e4374187` 用原图 `height,width` 包装掩码，因此空列表先包装后能按 `skip_img_without_anno` 返回 None，但矩形图旋转后会保留反向尺寸。PR #11280 将包装尺寸改为当前掩码的 shape，并进入所测提交 `cfd5d3a985b0249de009b67d04f37263e11cdf3d`。改动没有把空列表判断提前，因此在空索引且有掩码时出现回归。

### 见证方法

`evidence/witness.py` 通过 `urllib` 下载两个固定提交的单文件，核对 SHA-256，用 `ast` 提取 `_postprocess_results`，再注入最小替身对象。它分别运行非空旋转掩码、空索引带掩码和空索引无掩码三组输入。原始输出保存在 `evidence/witness-output.txt`。

### 查重与限制

`evidence/dedup-proof.txt` 记录本地 cases 与 submissions、在线 registry.json、GitHub 全量 PR 标题正文的零命中结果，并记录排除清单复核。`evidence/link-status.txt` 记录本案链接均返回 HTTP 200。本文只报告代码异常和控制流边界，不主张已影响已发表结果。

### AI 与许可

选题、源码核对、见证脚本和文字均由当前 Codex（GPT-6.3 Astra）完成，未调用 Claude。原稿载有无利益关系的说明，本轮未代投稿人确认。原创脚本和文档按 MITNC-1.0 提供，原创输出按 CC BY 4.0 提供。

### 附件清单

- [witness.py](evidence/witness.py) 标准库 AST 见证脚本，原创 MITNC-1.0
- [witness-output.txt](evidence/witness-output.txt) 见证原始输出，原创 CC BY 4.0
- [dedup-proof.txt](evidence/dedup-proof.txt) 原稿四重查重记录，原创 CC BY 4.0
- [source-check.txt](evidence/source-check.txt) 固定源码、行号与 SHA-256，原创 CC BY 4.0
- [paper-check.txt](evidence/paper-check.txt) 固定论文 PDF、页码与 SHA-256，原创 CC BY 4.0
- [link-status.txt](evidence/link-status.txt) 公开链接 HTTP 状态记录，原创 CC BY 4.0
- [share-card.txt](evidence/share-card.txt) 本版复制证据卡原文，原创 MITNC-1.0
- [interactive-card-record.md](evidence/interactive-card-record.md) 本版复制卡生成记录，原创 MITNC-1.0

### 对照与复跑

固定两个开关均为真，两个空例都提供空框和空 `idx_mapper`。有掩码时先提供一张变换后的掩码，由第 1766–1767 行筛成空数组。无掩码时省略该键，原掩码参数也置空，从而越过第 1764–1772 行，执行后面的跳过判断。两版各跑一次保留索引与两次空索引。

在投稿目录运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py`。默认联网读取固定源码，校验 SHA-256 后在内存中执行选定部分。标准输出与所附见证结果逐字节比对。

### 摘抄许可与核对范围

上游短摘抄及复制卡中的同一引文保留原许可与语境，不重新授权。未附完整源码或论文。原稿查重记录只对应当时的检索范围。本轮由 Codex（GPT-6.3 Astra）辅助核对、修订和复跑，复制卡由站点函数生成，待主代理浏览器复测。正文、摘抄、全部附件、互动、分享卡和利益关系须由投稿人本人确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/open-mmlab/mmdetection/blob/cfd5d3a985b0249de009b67d04f37263e11cdf3d/mmdet/datasets/transforms/transforms.py#L1768-L1771
定位 cfd5d3a9，transforms.py 第 1768–1771 行
批注 重建掩码要读取首项。空索引检查在下方第 1773 行。
~~~
                    results['masks'] = ori_masks.__class__(
                        results['masks'],
                        ⟦results['masks'][0]⟧.shape[0],
                        results['masks'][0].shape[1],
~~~
