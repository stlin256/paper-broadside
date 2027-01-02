# 新主张 · SuperGlue（arXiv:1911.11763v2）

## 一句话标题

SuperGlue 固定版焦距归一化取值有差异

## 一分钟读懂

两张照片估计相对姿态时要把 1 像素换算成阈值。固定版 `estimate_pose` 在分母重复取 `fx0、fy1`。构造示例 `(100,200)、(300,900)` 交换顺序后，代码阈值由 `0.002` 变 `0.004`，四项均值两次皆 `1/375`；`fx0+fy1=fy0+fx1`（如 `(100,200)、(300,400)`）时相同。论文未规定这个均值公式，不能据此判断 5°、10°、20° 下的姿态成绩会改变。

## 原说法

论文 v2 第 6 页在室内姿态实验中称，相对姿态由本质矩阵的 RANSAC 估计，并报告 5°、10°、20° 的 AUC。代码入口把重采样图像上的 1 像素阈值传给 `estimate_pose`。

## 动手核对

查看固定提交 `models/utils.py` 第 288–300 行 `f_mean` 的四个下标。用构造示例 `(100,200)、(300,900)` 算代码阈值 `1/((fx0+fy1+fx0+fy1)/4)` 与四项均值 `1/375`，再交换两图顺序重算；另试等焦距 500 及满足 `fx0+fy1=fy0+fx1` 的构造示例 `(100,200)、(300,400)`。

## 核对结果

标准库 AST 实测与手算一致：等焦距 500 及示例 `(100,200)、(300,400)` 两种算法相同（`0.002`、`0.004`）；示例 `(100,200)、(300,900)` 代码得 `0.002`，交换顺序后变成 `0.004`，而四项均值两次均为 `0.002666666667`（`1/375`）。

## 证据边界

论文未规定这个均值公式，不能据此判断 5°、10°、20° 下的姿态成绩会改变。固定代码确有可复核的重复下标与交换不对称性，但是否有意采用该标尺及对全量 AUC 的影响未知，需作者说明或用同批匹配重跑评测，不能据此断言论文造假。

## 来源定位

论文 https://arxiv.org/abs/1911.11763v2 v2，第 6 页第 5.2 节。代码 https://github.com/magicleap/SuperGluePretrainedNetwork/blob/ddcf11f42e7e0732a0c4607648f9448ea8d73590/models/utils.py#L288-L312 固定提交，`estimate_pose` 第 288–312 行。入口同一提交的 `match_pairs.py` 第 321–322 行传入 1 像素阈值。上游 Issue https://github.com/magicleap/SuperGluePretrainedNetwork/issues/145 标题为 “Bug in relative pose estimation?”，状态 open，作者关联均为 NONE。

## 调查记录

### 固定材料

论文 PDF v2 的 SHA-256、源码 SHA-256、提交、行号和 Issue 元数据见 [paper-meta.txt](evidence/paper-meta.txt)、[source-meta.json](evidence/source-meta.json) 与 [issue-145.txt](evidence/issue-145.txt)。仓库公开星数为 4121。四路查重结果见 [dedupe.txt](evidence/dedupe.txt)。

### AST witness

[evidence/witness.py](evidence/witness.py) 只用标准库，在线读取固定提交，校验 SHA-256，用 `ast.parse` 提取并执行 `estimate_pose`（注意：运行该脚本会在线下载并执行 Magic Leap 上游 `models/utils.py`，请在原仓库学术/非营利非商业研究许可范围内使用）。它以确定性记录对象代替 NumPy、OpenCV 边界，不改动函数体。原始输出见 [witness-output.txt](evidence/witness-output.txt)。构造示例覆盖等焦距 500、满足 `fx0+fy1=fy0+fx1` 的 `(100,200)、(300,400)`、非对称 `(100,200)、(300,900)` 及交换顺序 `(300,900)、(100,200)`。代码的 `f_mean` 等于 `(fx0+fy1+fx0+fy1)/4`，而四项平均应等于 `(fx0+fy0+fx1+fy1)/4`。独立的 Niantic Labs Map-Free Relocalization 实现也在同类 RANSAC 阈值中使用四个对角焦距，交叉核对见 [cross-check.txt](evidence/cross-check.txt)。本次修订的 `witness.py`、`witness-output.txt`、`share-card.txt` Git 文件原始字节 SHA-256 分别为 `1e291ee8eeaf03304b4b0ee83be7210a4398508f3fb7502f1aa38a267f8c0dcf`、`e06b7461517c38c597169559a603086c5b8557dc829e82b5df543ab39310dd0a`、`0d70bef559e52a5036b9f00230ac201d28cd215cee9617dbf2c47dd02261d8bb`。变更范围覆盖 README 与现有 10 份附件；本人核对、公开同意与利益关系未代签。

### 反向核查与互动卡

本次 AI 运行检查了论文 v2、固定源码、入口阈值、全量登记库和 482 条历史 PR。Issue 145 是 NONE 用户的公开提示，不把它称为作者或维护者回应。没有发现修复提交。此前版本已在本地 Astro `/contribute/` 页面实测生成 Markdown 草稿、互动证据卡三步切换与“复制证据卡”按钮，导出卡片见 [share-card.txt](evidence/share-card.txt)，验收记录见 [interactive-card-record.md](evidence/interactive-card-record.md)；固定论文、源码 SHA-256、入口行号、Issue #145 状态与 AST 见证已由本次 AI 运行核验；本人核对范围、公开同意与利益关系未代签。

### 链接与许可

README 外链状态见 [link-check.txt](evidence/link-check.txt)。原创代码与文档按 MITNC-1.0（No Claude）交付，原创数据按 CC BY 4.0 交付；SuperGlue 上游代码保留其学术/非营利非商业研究许可，论文只保留公开链接与哈希。由 OpenAI Codex（GPT-6.3 Astra）参与，未调用 Claude。投稿前本地自查时点未发送邮件、提交或创建 PR。本人核对、公开同意与签名未代签，待操作者实际确认。

### 附件清单

- [witness.py](evidence/witness.py)　标准库 AST 复现脚本，可公开
- [cross-check.txt](evidence/cross-check.txt)　独立实现的四焦距交叉核对，可公开
- [witness-output.txt](evidence/witness-output.txt)　脚本原始 stdout，可公开
- [paper-meta.txt](evidence/paper-meta.txt)　论文版本、页码和 PDF 哈希，可公开
- [source-meta.json](evidence/source-meta.json)　仓库提交、行号、哈希与 Issue 元数据，可公开
- [issue-145.txt](evidence/issue-145.txt)　上游 Issue 核查，可公开
- [dedupe.txt](evidence/dedupe.txt)　四路查重摘要，可公开
- [link-check.txt](evidence/link-check.txt)　README 外链 HTTP 头核验，可公开
- [share-card.txt](evidence/share-card.txt)　Astro `/contribute/` 复制证据卡导出的纯文本卡片，可公开
- [interactive-card-record.md](evidence/interactive-card-record.md)　Astro `/contribute/` 互动预览三步切换与复制验收记录，可公开

## 证据摘抄

### 原文 · 代码
来源 https://github.com/magicleap/SuperGluePretrainedNetwork/blob/ddcf11f42e7e0732a0c4607648f9448ea8d73590/models/utils.py#L292-L293
定位 ddcf11f4，utils.py 第 292–293 行
批注 均值中两个下标组合各出现两次。把两台相机互换后，再对照下方归一化阈值。
~~~
f_mean = np.mean([⟦K0[0, 0], K1[1, 1], K0[0, 0], K1[1, 1]⟧])
norm_thresh = thresh / f_mean
~~~
