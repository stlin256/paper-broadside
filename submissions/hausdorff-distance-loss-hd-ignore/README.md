# 新主张 · How Distance Transform Maps Boost Segmentation CNNs: An Empirical Study（PMLR 121, 2020）

## 一句话标题

HD Loss 忽略类会重复累加上一类损失。

## 一分钟读懂

论文 Eq.(4) 将预测与真值差平方乘以真值、预测距离变换图平方之和，再做逐体素平均。MMSegmentation 的多类实现支持 `ignore_index`，但旧提交把累加放在跳过类的 `if` 外。AST 见证实跑显示，`ignore=2` 时旧/修复为 2.666666666667/1.333333333333，`ignore=1` 时旧函数报 `UnboundLocalError`、修复为 3.0。无忽略类时两者同为 4.333333333333。

## 原说法

论文第 4 页 Eq. (4) 定义 L_HD 为预测与真值差平方和两张距离变换图平方之和的逐体素平均，第 5 页说明同时使用真值与预测的距离变换图。MMSegmentation 的类说明把该损失归于这篇论文，并以 `ignore_index` 支持被忽略类别。

## 动手核对

取 `seg_soft=(1,3,1,1)=[0,2,3]`、`gt=[0]`、`seg_dtm=[0,1,1]`、`gt_dtm=[0,0,0]`，不传 `class_weight`。在旧提交逐字执行 `hd_loss`，再换固定提交，分别设 `ignore_index=255`、`2`、`1`。

## 核对结果

AST 抽取并执行两个固定提交的 `hd_loss`。`ignore=255` 旧/修复均为 4.333333333333，`ignore=2` 为 2.666666666667/1.333333333333，`ignore=1` 为 `UnboundLocalError`/3.0。差异来自跳过类仍执行第 70–72 行，与 PR #3869 描述一致。

## 证据边界

这证明固定提交在 `ignore_index` 分支上有可复现控制流错误，不证明训练结果或论文表格必然全部改变。输入未运行 PyTorch、未重训数据集，也未判断 `class_weight` 其他路径。默认 `ignore_index=255` 且类别编号小于 255 时缺陷通常不触发。PR #3869 仍 open，尚未合并。

## 来源定位

固定 PDF [PMLR v121](https://proceedings.mlr.press/v121/ma20b/ma20b.pdf)，PDF 第4页（印刷页482）§2.2 Eq.(4) 与第6页（印刷页484）§3.2 Eq.(6)。代码路径为 `mmseg/models/losses/huasdorff_distance_loss.py`，旧提交 `b040e147`、修复提交 `2e5fcb7e`。上游 [PR #3869](https://github.com/open-mmlab/mmsegmentation/pull/3869) 标题为 `[Fix] Fix indentation bug in hd_loss that mishandles ignore_index`，open 且 `merged=false`。完整 SHA-256 和源码链接见附件。

## 调查记录

### 关键推导

Eq. (4) 的空间平均已经由 `multiplied.mean()` 完成。旧提交在 `for i in range(1, num_class)` 中只在 `i != ignore_index` 时计算 `hd_loss`，但第 70 行的权重乘法和第 72 行的 `total_loss += hd_loss` 退到保护块外。于是 `i=2` 被忽略时会再次使用 `i=1` 的局部值，`i=1` 首次就被忽略时则没有局部值可用。固定提交只移动这两行，非忽略类路径保持不变。

### 见证执行

[evidence/witness.py](evidence/witness.py) 只用 Python 标准库。它在线拉取两个固定 commit 的源码，校验 SHA-256，用 `ast` 抽取真实 `hd_loss` 函数，并以无状态张量双实现切片、逐元素运算、`einsum` 和 `mean`。输入不含人工异常注入，输出保存在 [evidence/witness-output.txt](evidence/witness-output.txt)。正常对照是 `ignore_index=255`，两个触发反例是 `2` 和 `1`。

### 上游核对与局限

[evidence/upstream-proof.txt](evidence/upstream-proof.txt) 记录了源码行号、两个 blob 摘要、PR 状态与未引用评论的说明。[evidence/paper-pdf-sha.txt](evidence/paper-pdf-sha.txt) 记录固定 PMLR v121 PDF、SHA-256 与逐页核对。[evidence/http-checks.txt](evidence/http-checks.txt) 记录正文全部论文、commit 和 PR 链接均以 `curl -fsSI` 得到 HTTP 200。没有把第三方 PDF、上游 `.py` 源码或整页文本放入交付目录。

### 查重、互动卡预览与披露

[evidence/dedup-proof.txt](evidence/dedup-proof.txt) 记录本地 `data/cases`、本地 `submissions`、在线 registry 和全量 GitHub PR title+body 四路均为 0 命中。本稿已在 Paper Broadside 构建后的 `/contribute/` 页面完成真实 GenUI 互动卡解析、步骤切换与复制文本校验，结果见 [evidence/share-card.txt](evidence/share-card.txt) 与 [evidence/interactive-card-record.md](evidence/interactive-card-record.md)。本次由 OpenAI Codex（GPT-6.3 Astra）与操作者协作完成核查、独立复验与互动卡实测，未调用 Claude。文字与见证脚本按 MITNC-1.0 提供，引用数据按 CC BY 4.0 标注。

上游代码摘抄仅保留两个固定提交各五行原文并置于其原有许可语境，链接与批注用于核对，不重新授权 MMSegmentation 源码。

### 附件清单

| 附件 | 用途 | 许可或状态 |
| --- | --- | --- |
| [evidence/dedup-proof.txt](evidence/dedup-proof.txt) | 四路查重精简记录 | 本次原创记录，MITNC-1.0 |
| [evidence/http-checks.txt](evidence/http-checks.txt) | 正文 URL 的 HTTP 200 检查 | 本次原创记录，MITNC-1.0 |
| [evidence/paper-pdf-sha.txt](evidence/paper-pdf-sha.txt) | 固定 PDF SHA-256 与页码定位 | 引用元数据，CC BY 4.0 |
| [evidence/upstream-proof.txt](evidence/upstream-proof.txt) | 固定源码、PR 与行号证据 | 本次原创记录，MITNC-1.0 |
| [evidence/witness.py](evidence/witness.py) | 标准库 AST 见证脚本 | 本次原创脚本，MITNC-1.0 |
| [evidence/witness-output.txt](evidence/witness-output.txt) | 见证原始输出 | 本次运行记录，CC BY 4.0 |
| [evidence/share-card.txt](evidence/share-card.txt) | Astro `/contribute/` 互动卡导出分享文本 | 本次实测输出，CC BY 4.0 |
| [evidence/interactive-card-record.md](evidence/interactive-card-record.md) | `/contribute/` 三步切换与复制文本实测记录 | 本次实测记录，MITNC-1.0 |

## 证据摘抄

### 原文 · 代码
来源 https://github.com/open-mmlab/mmsegmentation/blob/b040e147adfa027bbc071b624bedf0ae84dfc922/mmseg/models/losses/huasdorff_distance_loss.py#L68-L72
定位 b040e147，huasdorff_distance_loss.py 第 68–72 行
批注 旧提交把累加与权重处理留在忽略类判断之外，跳过当前类时仍会复用上一轮 hd_loss。
~~~
            multiplied = torch.einsum('bxy, bxy->bxy', delta_s, dtm)
            hd_loss = multiplied.mean()
        if class_weight is not None:
            hd_loss *= class_weight[i]
            ⟦total_loss += hd_loss⟧
~~~

### 对照 · 代码
来源 https://github.com/open-mmlab/mmsegmentation/blob/2e5fcb7e524e5afde5119b70c9af3d0c8f02f6ff/mmseg/models/losses/huasdorff_distance_loss.py#L68-L72
定位 2e5fcb7e，huasdorff_distance_loss.py 第 68–72 行
批注 修复提交把权重处理和累加缩进到非忽略类分支内，忽略类不再重复累加或读取未赋值变量。
~~~
            multiplied = torch.einsum('bxy, bxy->bxy', delta_s, dtm)
            hd_loss = multiplied.mean()
            if class_weight is not None:
                hd_loss *= class_weight[i]
            ⟦total_loss += hd_loss⟧
~~~
