# 新发现 · https://arxiv.org/abs/2010.04159v1

## 一句话标题

Deformable DETR 发布版在二维参考点分支用反了宽高

## 一分钟读懂

Deformable DETR 在参考点附近采样来检测物体。把像素偏移换成比例时，横向应除以宽，纵向应除以高。发布版对二维参考点把这两个分母用反了。以高 2、宽 3 的特征图为例，同样向右、向下各移 0.2，横向比例本应增加约 0.067，却增加了 0.1。传入带宽高的四维框时，代码走另一条路径。

## 原说法
论文第 4.1 节公式 (3) 定义采样位置为归一化参考点经过各层缩放后加上二维偏移，并把坐标写成 x、y。源码文档同时把 input_spatial_shapes 定义为 (H,W)。因此二维偏移的 x 分量应除以 W，y 分量应除以 H。

## 动手核对

在高 2、宽 3 的特征图上，从 (0.5,0.5) 出发，偏移为 (0.2,0.2)。把偏移分别除以 (2,3) 和 (3,2)，再加到参考点上。运行见证，对比两个版本，再把参考点换成 (0.5,0.5,0.4,0.2) 的框，每头每层采样一次。

## 核对结果

张量替身捕获的首层采样位置在二维分支由 (0.6,0.5667) 变为 (0.5667,0.6)。四维框分支按框宽高缩放偏移，两版都得到 (0.54,0.52)。

## 证据边界

只有 reference_points 最后一维为 2 才走这条表达式，方形层无法区分两种顺序。官方说明论文实验使用的版本未含该问题，未复跑训练或 COCO 评测。

## 来源定位
https://arxiv.org/abs/2010.04159v1 p.5 Eq.(3); https://github.com/fundamentalvision/Deformable-DETR/blob/dc33c7de943647fb306baed46105293dbefb589b/models/ops/modules/ms_deform_attn.py L102-L107; https://github.com/fundamentalvision/Deformable-DETR/blob/11169a60c33333af00a4849f1808023eba96a931/models/ops/modules/ms_deform_attn.py L102-L108.

## 调查记录
### 固定版本与最小反例
发布版父提交为 `dc33c7de943647fb306baed46105293dbefb589b`，修复合并提交为 `11169a60c33333af00a4849f1808023eba96a931`。两份上游文件均由见证脚本在线拉取并核验 SHA-256，未把第三方源码文件或 PDF 放入交付目录。输入层为 `(H,W)=(2,3)` 和 `(1,2)`，以满足上游长度断言。发布版表达式使用 `(H,W)` 作为 `(x,y)` 偏移分母，修复版显式构造 `(W,H)`。纯标准库 AST 直接抽取并执行两版真实 `MSDeformAttn.forward`，张量运算由替身完成，捕获第一层采样位置。另用末维为 4 的框，宽 0.4、高 0.2，每层每头一个采样点。两版分别在第 105–107、106–108 行按框尺寸和 0.5 缩放，故得到 (0.54,0.52)。输出保存在 `evidence/witness-output.json`。

### 反向检查与更正
论文 PDF v1 临时下载后以 SHA-256 `1f67b0e8394bbd67e20f7d1099cc24ec0c557cf702ecc14dd441c8bfbd368e27` 固定，使用 `pdftotext -f 5 -l 5` 和 `-f 10 -l 10` 逐页核对章节与公式。官方 PR 标题是 “Fix offset norm hw order bug in MSDeformAttn module.”。官方 changelog 写明这是 released version 的 sampling offset normalization bug，并说明论文原实现未含该错误。最强替代解释是论文和发布包确实来自不同代码版本，已被官方记录支持，因此结论限定为发布包缺陷。

### 互动与 AI 参与
`evidence/witness.py` 是可复跑的证据脚本，在线下载代码后仅依赖标准库。本版复制文案由站点格式化函数生成，待主代理浏览器复测。原创正文、脚本与核验记录按 MITNC-1.0（No Claude），原创结构化输出按 CC BY 4.0。调查、复算和文字仅由当前 Codex（GPT-6.3 Astra）完成，未调用 Claude。

### 附件清单
- [evidence/witness.py](evidence/witness.py)　在线拉取、哈希核验、AST 直跑见证脚本，可公开。
- [evidence/witness-output.json](evidence/witness-output.json)　见证脚本原始 JSON 输出，可公开。
- [evidence/source-check.txt](evidence/source-check.txt)　论文页码、代码行号、版本链接与 SHA-256 摘要，可公开。
- [evidence/dedup-proof.txt](evidence/dedup-proof.txt)　四重查重命中记录，可公开。
- [evidence/format-check.txt](evidence/format-check.txt)　八段字数与附件清单的 Python 门禁输出，可公开。
- [evidence/link-check.txt](evidence/link-check.txt)　正文及文字证据中的公开 HTTPS 链接状态，可公开。
- [evidence/share-card.txt](evidence/share-card.txt)　站点格式化函数生成的复制文案，可公开。
- [evidence/interactive-card-record.md](evidence/interactive-card-record.md)　本版复制文案校验与待复测项，可公开。

### 本版许可与核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅供核对，不重新授权。本次由 Codex 修订、复算并生成分享卡。正文、摘抄、全部附件、互动步骤和分享卡的本人核对范围及利益关系以投稿人实际声明为准，本记录不代为确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/fundamentalvision/Deformable-DETR/blob/dc33c7de943647fb306baed46105293dbefb589b/models/ops/modules/ms_deform_attn.py#L102-L104
定位 dc33c7de，ms_deform_attn.py 第 102–104 行
批注 参考点末维为 2 时，偏移直接除以按高、宽排列的特征图尺寸。
~~~
        if reference_points.shape[-1] == 2:
            sampling_locations = reference_points[:, :, None, :, None, :] \
                                 + sampling_offsets / ⟦input_spatial_shapes⟧[None, None, None, :, None, :]
~~~
