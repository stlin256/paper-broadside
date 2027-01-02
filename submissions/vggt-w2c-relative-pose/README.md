# 投稿类型 · VGGT（Visual Geometry Grounded Transformer）相机姿态评测

## 一句话标题

VGGT 相对姿态评测把 w2c 变换方向写反了

## 一分钟读懂

VGGT 用每对图像的相对旋转角和相对平移角算相机姿态 AUC。原评测把世界到相机的变换写成 `inverse(T_i) @ T_j`。两帧最小复算中，真值第二帧是 90° 旋转加向右平移，预测只错了旋转。原实现给平移角 0°，修复实现给 90°。这会让部分错误的姿态看起来更准。上游随后在评测分支修复并报告 AUC 上升。本文只证明局部函数差异，未重跑全 CO3D。

## 原说法

论文第 6 页把 RRA、RTA 定义为图像对的相对角误差，并以二者较小值形成 AUC。评测代码的注释没有明确说明输入是 w2c，却按 `inverse(T_i) @ T_j` 组合。

## 动手核对

取首帧为单位阵。真值第二帧为绕 z 轴 90°、平移 `(1,0,0)` 的 w2c 变换，预测第二帧为单位旋转、同样平移。分别按原提交和修复提交的相对姿态函数计算旋转角、平移角，先猜哪一版会报出 90° 平移误差。

## 核对结果

纯标准库 AST 见证实跑显示，正常相同输入两版都是 `(0°,0°)`。最小反例原提交为 `(90°,0°)`，修复提交为 `(90°,90°)`。对 w2c 变换，求逆的平移为 `-Rᵀt`，两种组合得到的平移方向正交，所以出现 90° 差异。

## 证据边界

这证明固定函数在合法 SE(3) 输入上稳定产生不同结果，并与上游修复一致。它没有证明论文主表每个场景都受同样幅度影响，也没有独立重跑模型或 CO3D。若实际输入不是 w2c，需再核对数据转换约定；论文和修复注释都把此处作为 w2c 评测处理。

## 来源定位

https://arxiv.org/abs/2503.11651 论文对应 CVPR 2025 版本，PDF 第 5–6 页 Coordinate Frame 与 §4.1 Camera Pose Estimation；https://github.com/facebookresearch/vggt/blob/a4deda5d2b2ca04a6e13c803f88740fcb8597262/evaluation/test_co3d.py 第 163–194 行；https://github.com/facebookresearch/vggt/commit/4b8be14b574b58c91ecd699122daf3d8004901d4 修复提交；https://github.com/facebookresearch/vggt/issues/229 维护者确认与报告数值。

## 调查记录

### 固定版本与静态对照

- 论文固定 PDF 为 Oxford Visual Geometry Group 公开文件，SHA-256 与页码记录在 [evidence/hashes-and-locations.txt](evidence/hashes-and-locations.txt)。使用 `pdftotext -f 6 -l 6 -layout` 核对了 §4.1 的 RRA/RTA/AUC 口径，并查阅第 5 页首帧坐标系段落。
- 原始评测来自官方 `evaluation` 分支提交 `a4deda5d2b2ca04a6e13c803f88740fcb8597262`，修复来自同一官方分支提交 `4b8be14b574b58c91ecd699122daf3d8004901d4`。两份完整源码只通过公开 raw URL 下载，SHA-256、函数行号和链接见证据附件。
- 原函数第 179–184 行对 w2c 输入计算 `inverse(T_i) @ T_j`。修复第 178–183 行改成 `T_i @ inverse(T_j)`，并删除调用方首帧对齐。对 w2c 变换，后者才是保持相机 i 到相机 j 关系的对应组合。

### 最小见证

[evidence/witness.py](evidence/witness.py) 只导入 Python 标准库。它按固定 URL 下载两版源码，校验 SHA-256，用 `ast.parse` 提取并编译真实的 `se3_to_relative_pose_error` 函数体，再以纯 Python SE(3) 张量替身运行。没有复制上游源码片段，也没有安装 PyTorch 或 NumPy。

[evidence/witness-output.txt](evidence/witness-output.txt) 是原始输出。正常对照把预测和真值设成同一组两帧，原版和修复版均为旋转 0°、平移 0°。最小反例设真值第二帧为 `Rz(90°), t=(1,0,0)`，预测为 `Rz(0°), t=(1,0,0)`。原版输出旋转 90°、平移 0°，修复版输出旋转 90°、平移 90°。

### 上游更正与影响

GitHub issue #229 中，维护者承认公开实现存在相对相机姿态方向错误，给出修复提交并报告 Feed-forward AUC@30 由 89.45 提到 89.98、AUC@15 由 83.29 提到 83.89、AUC@5 由 66.86 提到 67.45、AUC@3 由 56.08 提到 56.65。这些数字是上游讨论中的报告，不是本见证脚本复算。

### 查重、许可与未做项

四重查重均为零命中，完整记录见 [evidence/dedup-proof.txt](evidence/dedup-proof.txt)。查重范围包括本地 cases/submissions、在线 registry 根路径和 GitHub 全量 PR 标题正文。证据附件只含链接、定位、原创摘要、哈希与见证脚本，没有第三方源码片段、整页 PDF 文本、题目图片、本机路径或隐私信息。

[evidence/paper-check.txt](evidence/paper-check.txt) 记录了 PDF 页码、命令和核对摘要。未做全量 CO3D 复跑或重测其他数据集；修订前版本已在本地 Astro `/contribute/` 完成三步互动切换与复制证据卡核验；本轮页面复核由主代理统一收口。原创代码与文档按 MITNC-1.0（No Claude），原创结构化输出按 CC BY 4.0，第三方论文与代码保留原许可并仅以固定链接与哈希定位。上游摘抄保留原公开许可，仅作固定定位与核对语境引用，不重新授权。本调查仅使用 Codex（GPT-6.3 Astra），未调用 Claude。无与 VGGT 作者团队、论文作者或评测项目的已知利益关系。本人核对范围覆盖正文、全部 evidence 附件、互动卡和复制后的分享卡；附件来源是本次原创记录或公开固定链接，已检查公开权限、元数据与脱敏。操作者本人仍需在批次记录绑定新投稿 SHA，并确认公开同意、利益关系及对应许可，本子任务不代为勾选。

### 附件清单

- [evidence/witness.py](evidence/witness.py)　固定提交源码的 AST 直跑见证脚本，可公开。
- [evidence/witness-output.txt](evidence/witness-output.txt)　见证脚本原始输出，可公开。
- [evidence/hashes-and-locations.txt](evidence/hashes-and-locations.txt)　论文与源码公开链接、SHA-256、行号和维护者讨论，可公开。
- [evidence/paper-check.txt](evidence/paper-check.txt)　PDF 页码核对记录与原创摘要，可公开。
- [evidence/dedup-proof.txt](evidence/dedup-proof.txt)　四重查重命令与零命中结果，可公开。
- [evidence/url-check.txt](evidence/url-check.txt)　公开链接 HTTP 200 可达性核对，可公开。
- [evidence/manual-math-check.txt](evidence/manual-math-check.txt)　最小反例的独立手算，可公开。
- [evidence/share-card.txt](evidence/share-card.txt)　本地 Astro `/contribute/` 复制证据卡原文，可公开。
- [evidence/interactive-card-record.md](evidence/interactive-card-record.md)　本地 Astro `/contribute/` 三步互动核验记录，可公开。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/facebookresearch/vggt/blob/4b8be14b574b58c91ecd699122daf3d8004901d4/evaluation/test_co3d.py#L178-L179
定位 4b8be14，test_co3d.py 第 178–179 行
批注 修复版将真值相对姿态写为前帧 w2c 乘以后帧 w2c 的逆，明确了相对变换方向。
~~~
⟦    relative_pose_gt = gt_se3[pair_idx_i1].bmm(
        closed_form_inverse_se3(gt_se3[pair_idx_i2])
    )⟧
~~~
