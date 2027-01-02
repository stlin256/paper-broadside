# 论文核查 · π³/Pi3 的 PRoPE 内参高宽互换

## 一句话标题

Pi3 旧版把图像高度传给了 PRoPE 的宽度参数

## 一分钟读懂

Pi3 从多张照片重建三维场景。后续加入的 PRoPE 模块可用相机内参描述镜头。旧版把高 480、宽 640 的图像传成宽 480、高 640。如果按这个宽度换算水平焦距，600 像素除以 480 得 1.25，除以 640 则为 0.9375。这是按公式复算的例子。作者已修复调用处的宽高顺序。

## 原说法

代码把 `H`、`W` 作为图像高、宽传入 `forward`。修复前父提交却写成 `image_width=H`、`image_height=W`。公开 issue #116 记录了发现，仓库作者回复确认确实是 bug。

## 动手核对

设 H=480、W=640，比较两版调用处传出的宽 w 和高 h。取焦距 (600,450)、主点 (320,240)，分别代入 (600/w,450/h,320/w−0.5,240/h−0.5)，再与见证输出核对。

## 核对结果

调用处直接捕获的 (宽,高) 由 (480,640) 变为 (640,480)。按所列公式复算，旧版为 (1.25,0.703125,0.1667,−0.125)，修复版为 (0.9375,0.9375,0,0)。这两组数并非 PRoPE 层实测输出。

## 证据边界

替身在调用处停止。非方形输入且启用内参 K 时，换算分母才有区别。作者说明最终 Pi3X 在这一阶段不传内参。未执行完整模型，无法据此推算重建指标。

## 来源定位

https://github.com/yyfz/Pi3/issues/116 公开 issue #116，作者确认 bug；https://github.com/yyfz/Pi3/commit/08d7288aaf4b0c08c8498bea7bafedc4672bb006 修复提交，`pi3/models/layers/attention.py` 第 389–390 行把宽、高改为 W、H；https://github.com/yyfz/Pi3/commit/f4e1ca6f6efe1fb1cf24e70e972cee29999e60ca 同文件旧版第 389–390 行及 prope.py 第 260–263 行；https://arxiv.org/pdf/2507.13347v2 arXiv 2507.13347v2 第 3 页定义输入图像为 H×W×3。

## 调查记录

### 版本与调用链

研究对象为公开仓库 `yyfz/Pi3`。修复前父提交为 `f4e1ca6f6efe1fb1cf24e70e972cee29999e60ca`，修复提交为 `08d7288aaf4b0c08c8498bea7bafedc4672bb006`，当前主干快照仍保留修复。调用链是 `PRopeFlashAttention.forward` → `_prepare_apply_fns` → `Ks` 归一化。同一父提交 `pi3/models/layers/prope.py` 第 260–263 行明确用 `Ks[...,0,0] / image_width`、`Ks[...,1,1] / image_height`，所以参数名不是装饰性标签。

### 最小反例与见证

`evidence/witness.py` 仅使用 Python 标准库。它用 `urllib.request` 下载两个固定 raw URL，校验文件 SHA-256，将 `PRopeFlashAttention.forward` 的完整 AST 编译运行到上游 `_prepare_apply_fns` 调用并捕获关键字。见证输入 H=480、W=640、patch_h=3、patch_w=4，stub 只记录调用关键字，不导入 torch，也不复制第三方源码文件到交付目录。原始 JSON 输出见 `evidence/witness-output.txt`。

输出 snapshots 记录调用参数，formula_recalculation 记录手写 normalize 根据捕获值复算的结果。独立算术核对取 K=[[600,0,320],[0,450,240],[0,0,1]]。正确规则是 fx、cx 除 W，fy、cy 除 H，再对主点减 0.5。修复前实际传参把两种分母交换，得到的四个数与修复后不同。这个反例只证明几何预处理偏差，未运行神经网络，也未声称指标下降幅度。

### 论文原件与查重

已下载 arXiv 2507.13347v2 PDF，按 `pdftotext -f 3 -l 3` 核对第 3 页的 H×W×3 输入定义并记录 SHA-256。论文 v2 没有后续 PRoPE 内参注入公式，故结论严格限定为仓库代码缺陷及作者修复记录。四重查重结果见 `evidence/dedup-proof.txt`，四个入口均无本选题同题命中。

### 调查边界与披露

核对过修复提交 diff、修复前父提交、当前主干快照、公开 issue 和论文 PDF。没有运行完整模型或重新训练，没有推断主表变化。可能的替代解释是实际部署始终使用正方形图像或不传 K，这会掩盖数值差异。本调查仅使用 Codex（GPT-6.3 Astra）完成公开材料检索、AST 见证与文字整理，未使用 Claude；本版复制文案由站点格式化函数生成，待主代理浏览器复测。

### 附件清单

- [`evidence/witness.py`](evidence/witness.py)　标准库在线下载、哈希校验和 AST 见证脚本，原创，MITNC-1.0。
- [`evidence/witness-output.txt`](evidence/witness-output.txt)　见证原始 JSON 输出，原创运行记录，CC BY 4.0。
- [`evidence/source-check.txt`](evidence/source-check.txt)　公开链接、版本、行号、页码和 SHA-256，原创调查记录，CC BY 4.0。
- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)　四重查重命令与结果，原创调查记录，CC BY 4.0。
- [`evidence/share-card.txt`](evidence/share-card.txt)　站点格式化函数生成的复制文案，原创部分按 MITNC-1.0，摘抄保留原许可。
- [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md)　本版复制文案校验与待复测项，原创核验记录，MITNC-1.0。

### 本版许可与核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅供核对，不重新授权。本次由 Codex 修订、复算并生成分享卡。正文、摘抄、全部附件、互动步骤和分享卡的本人核对范围及利益关系以投稿人实际声明为准，本记录不代为确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/yyfz/Pi3/blob/f4e1ca6f6efe1fb1cf24e70e972cee29999e60ca/pi3/models/layers/attention.py#L389-L390
定位 f4e1ca6f，attention.py 第 389–390 行
批注 调用者把 H 赋给宽度，把 W 赋给高度。
~~~
            ⟦image_width=H⟧,
            image_height=W,
~~~
