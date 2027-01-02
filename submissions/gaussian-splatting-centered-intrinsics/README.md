# 新主张 · 3D Gaussian Splatting · 离中心主点被投影为中心主点

## 一句话标题

3D Gaussian Splatting 的对称视锥忽略了偏离中心的主点

## 一分钟读懂

三维高斯投影到照片上时，需要知道镜头光轴落在图像哪里，这个点叫主点。固定版本读取针孔相机时只取焦距，投影默认主点居中。在宽 1000、高 800 的图像里，只把主点向右移 100 像素，横向归一化偏移应增加 0.2，基线却仍为零。这个对照不涉及纵轴方向。

## 原说法

论文 v1 第 4 页 §3 说输入图像配有 SfM 校准相机，第 4 页式 (5) 用投影变换的雅可比得到二维协方差。官方固定 commit 的 `readColmapCameras` 对 PINHOLE 只读取 `params[0:2]`，再以对称视锥建立投影矩阵。这个实现隐含 `cx=W/2, cy=H/2`。

## 动手核对

固定宽高 (1000,800)、焦距 (500,600)。把主点从 (500,400) 移到 (600,400)，再移到 (600,350)。按 (2cx/W−1,2cy/H−1) 算偏移，与矩阵的 P[0,2] 和 P[1,2] 比较。

## 核对结果

矩阵替身上，基线三次都是 (0,0)。按公式预期依次为 (0,0)、(0.2,0)、(0.2,−0.125)。单改横坐标就能看到偏差。把算出的偏移传给 PR #568 的投影函数，三组输出均与预期一致。

## 证据边界

只执行了视场角和投影函数，读取相机的分支做静态核对。主点已居中时两者一致。对照方案未验证 CUDA 协方差计算，不能推算渲染质量、训练或论文排名变化。

## 来源定位

论文 https://arxiv.org/pdf/2308.04079v1 v1，第4页§3–§4式(5)。源码 https://github.com/graphdeco-inria/gaussian-splatting/tree/54c035f7834b564019656c3e3fcc3646292f727d，`dataset_readers.py:92-96`、`graphics_utils.py:51-70`。Issue https://github.com/graphdeco-inria/gaussian-splatting/issues/399（原核查时 open）。PR https://github.com/graphdeco-inria/gaussian-splatting/pull/568（原核查时 open）。

## 调查记录

### 固定材料与发现

- 论文：`3D Gaussian Splatting for Real-Time Radiance Field Rendering`，arXiv v1。临时 PDF SHA-256、下载与删除说明见 [`evidence/pdf-sha256.txt`](evidence/pdf-sha256.txt)。
- 基线 commit：`54c035f7834b564019656c3e3fcc3646292f727d`。源码文件 SHA-256、Issue/PR 状态与逐字标题见 [`evidence/source-status.txt`](evidence/source-status.txt)。
- 直接观察：`readColmapCameras` 的 PINHOLE 分支只取 `params[0]`、`params[1]`，`getProjectionMatrix` 以 `left=-right`、`bottom=-top` 强制 `P[0,2]=P[1,2]=0`。
- 反例推导：针孔投影在图像尺寸为 `W,H` 时，主点项为 `P[0,2]=2cx/W-1`、`P[1,2]=2cy/H-1`。示例 `cx=600,cy=350` 给出 `0.2,-0.125`。

### AST 见证与反向检查

[`evidence/witness.py`](evidence/witness.py) 只用 Python 标准库在线拉取四份固定 commit 文件，逐份校验 SHA-256，通过 `ast` 提取并执行基线与 PR #568 的 `getProjectionMatrix`、`focal2fov`，并解析两版 `readColmapCameras`。[`evidence/witness-output.txt`](evidence/witness-output.txt) 保存了中心、单轴和双轴三组结果。焦距与尺寸不变，主点从 (500,400) 向右移至 (600,400)，归一化横向偏移增加 2×100/1000=0.2。基线左右边界相反，分子相加为零，故横向项仍为零。这一差值与纵轴符号无关。PR 版本的偏移参数由见证按公式算出后传入，未运行读取器全链路。中心主点时实现等价，离中心时只有 PR 对照带入预期偏移。未执行 CUDA 光栅化和全量训练。

### 上游回应与状态

Issue #399（`question about camera intrinsic`，原核查时 open）中社区用户指出当前实现假设主点始终居中。PR #568（逐字标题 `fix camera intrinsics`，截至核对时仍 open、未合并）中，仓库维护者兼共同作者（COLLABORATOR `grgkopanas`）明确回复 “Indeed that is true, but we cannot accept this pull request...”，一方面确认离中心主点未被处理，另一方面指出完整修复还须检查 CUDA 计算二维协方差的前后向雅可比。因此本文只把 PR #568 用作投影矩阵修复对照，不宣称已被上游合并。

### 四路查重

[`evidence/dedup-proof.txt`](evidence/dedup-proof.txt) 记录了本地 `data/cases`、本地 `submissions`、在线 `registry.json` 和 `gh api --paginate --slurp repos/stlin256/paper-broadside/pulls?state=all&per_page=100` 的精简查重。候选论文、短名与问题词四路均零命中，未转储 registry 或 PR JSON。

### 复制文案与公开范围

本版复制文案由站点格式化函数生成，待主代理浏览器复测。记录见 [`evidence/share-card.txt`](evidence/share-card.txt) 与 [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md)。附件包括自写脚本、核验记录、来源索引和带摘抄的分享卡，不含论文 PDF 或上游源码文件。

### AI 与许可披露

本稿由 OpenAI Codex（GPT-6.3 Astra）与操作者协作完成调查、脚本编写、复算与复制文案核验，未调用 Claude。原创脚本与文字按 MITNC-1.0 提供，原创证据卡数据按 CC BY 4.0 提供；论文、GitHub 源码和 Issue/PR 仍以各自公开许可和页面为准。

### 附件清单

- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)　四路实时查重精简记录，可公开。
- [`evidence/pdf-sha256.txt`](evidence/pdf-sha256.txt)　论文版本、页码和 PDF SHA-256，可公开。
- [`evidence/source-status.txt`](evidence/source-status.txt)　固定 commit、文件哈希、Issue/PR 标题与状态，可公开。
- [`evidence/witness.py`](evidence/witness.py)　标准库 AST 见证脚本，可公开。
- [`evidence/witness-output.txt`](evidence/witness-output.txt)　见证运行原始输出，可公开。
- [`evidence/share-card.txt`](evidence/share-card.txt)　站点格式化函数生成的完整分享文本，可公开。
- [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md)　本版复制文案校验与待复测项，可公开。

### 本版许可与核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅供核对，不重新授权。本次由 Codex 修订、复算并生成分享卡。正文、摘抄、全部附件、互动步骤和分享卡的本人核对范围及利益关系以投稿人实际声明为准，本记录不代为确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/graphdeco-inria/gaussian-splatting/blob/54c035f7834b564019656c3e3fcc3646292f727d/utils/graphics_utils.py#L66-L67
定位 54c035f7，graphics_utils.py 第 66–67 行
批注 左右边界互为相反数，横向偏移的分子为零。上下边界也对称。
~~~
    P[0, 2] = (⟦right + left⟧) / (right - left)
    P[1, 2] = (top + bottom) / (top - bottom)
~~~
