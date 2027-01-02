# [新主张] DRILL（arXiv:2610.30814v1）· §5.3 的世界模型规模序列在 1.2B 一档写成 13.1，比论文自己的表 1 少 4.0 分

## 一句话标题

DRILL 说世界模型越大越强，1.2B 那一档却与同页数字差 4.0 分

## 一分钟读懂

DRILL 用「世界模型」（想象动作后果再训练）提升机器人策略。§5.3 说：LIBERO-Long 上，DRILL-IMG 对 WMPO 的领先随世界模型增大而增大：300M 7.9、1.2B 13.1、7B 16.4 分。同页 §5.4 却写 17.1 分；表 1 里 WMPO 64.2、DRILL-IMG 81.3，相减即 17.1。填回后 7.9→17.1→16.4，不再递增；13.1 恰是摘要里五基准平均领先（复算 13.12）。以上为表格复算，代码未公开，未重跑。

## 原说法

第 5.3 节（v1 第 8 页）称：在 LIBERO-Long 上，DRILL-IMG 相对 WMPO 的领先随世界模型规模增大，300M 为 7.9 分，1.2B 为 13.1 分，7B 为 16.4 分。同节写 Ctrl-World 取得 81.3±1.3 SR；第 5.4 节写它收回了 17.1 分中的 11.9 分。

## 动手核对

翻到 v1 第 8 页，先读 §5.3 和 §5.4 这两句；再翻第 7 页表 1，算 81.3−64.2 得到 1.2B 档真正的领先；把 17.1 填回 §5.3 的三档序列，看它是否还在递增；最后把 13.1 与摘要里「五个基准平均领先 13.1 分」对照。读者只需做一次减法和一次查表。

## 核对结果

81.3−64.2=17.1，与 §5.4 一致，与 §5.3 的 13.1 差 4.0 分；填回后序列 7.9→17.1→16.4 非递增。13.1 等于五基准平均领先，也等于表 1 里 DRILL-IMG+RLVR-WM 减 RLVR-World 的 LIBERO-Long 差。论文表格未给 300M、7B 两档的 LIBERO-Long 数字（复算）。

## 证据边界

最强替代解释是整句其实指五个基准的平均，而不是单个基准。但那样 7.9 又与摘要「相对 RLVR-World 平均领先 7.9 分」撞号，且 300M、7B 两档的平均值论文从未给出，仍然无源。论文未公开代码，无法排除另有未发表的数据表。本核查只覆盖 v1 的正文与表格，未重跑训练，也不涉及造假指控。

## 来源定位

https://arxiv.org/abs/2610.30814v1 v1 第 8 页 §5.3（世界模型规模序列）与 §5.4（17.1 分）、第 7 页表 1（WMPO 64.2±1.6、DRILL-IMG 81.3±1.3）、第 29 页附录 F.6（300M 下 RoboCasa +7.9±1.6、headline 用 1.2B Ctrl-World）。LaTeX 源码 https://arxiv.org/e-print/2610.30814v1 。复算脚本与输出见同目录 evidence/repro.py、evidence/output.txt。

## 调查记录

### 主张与可证伪点

被检查的主张是 §5.3 的这一句：DRILL-IMG 在 LIBERO-Long 上相对 WMPO 的领先，随世界模型参数规模增大而增大，300M / 1.2B / 7B 三档分别是 7.9 / 13.1 / 16.4 分。

能推翻本质疑的结果只有三种：

1. 论文中另有一处给出 LIBERO-Long 上 1.2B 世界模型 DRILL-IMG 相对 WMPO 领先 13.1 分的表格或附录；
2. 第 7 页表 1 的 81.3 不是 1.2B 世界模型那一档（例如 81.3 属于别的设置）；
3. §5.4 的 17.1 与 §5.3 的 13.1 指的是不同量，因而并不冲突。

### 复算（独立验算，论文未公开代码）

DRILL 未在论文中给出代码仓库地址，按标题在公开代码仓库检索也没有找到官方实现，因此无法走「追踪代码执行路径」这一条，只能做独立验算。全部数字取自 v1 的公开表格与附录，脚本见 `evidence/repro.py`，输出见 `evidence/output.txt`。

1. **1.2B 一档**：附录 F.6 与 §5.3 都写明 headline 运行用的是 1.2B 的 Ctrl-World 世界模型（§5.3 原句：「Ctrl-World obtains 81.3 ± 1.3 SR」，与表 1 的 DRILL-IMG 行 81.3±1.3 完全一致）。表 1 中 WMPO 的 LIBERO-Long 为 64.2±1.6，DRILL-IMG 为 81.3±1.3，相减 **17.1**，与 §5.4 的「17.1 points」一致，与 §5.3 的 **13.1** 相差 4.0 分。
2. **序列单调性**：把论文自己的 17.1 填回，序列为 7.9 → 17.1 → 16.4，严格递增 **不成立**（1.2B 档已经超过 7B 档）。也就是说 §5.3 的结论句在论文自身的数字下不成立。
3. **13.1 的真实出处**：表 1 中 DRILL-IMG 相对 WMPO 的五个基准领先为 17.1 / 11.3 / 17.2 / 12.0 / 8.0，平均 = **13.12**，即摘要里那句「raises mean success rate by 13.1 points over WMPO」。13.1 是五个基准的平均值，被放进了「On LIBERO-Long」这个单基准句子里。穷举表 1 全部单元格两两之差后，13.1 还有另一个出处：DRILL-IMG+RLVR-WM 减 RLVR-World 在 LIBERO-Long 上正好是 83.9−70.8 = 13.1；16.4 同样出自这一对行，只是换到 RoboCasa 一列（59.1−42.7）。两个数都来自表 1 的别处，唯独不属于句子声明的那个量。
4. **7.9 与 16.4 也没有单基准来源**：附录 F.6 写「Below ~300M WM parameters, DRILL-IMG's gain over WMPO shrinks to +7.9±1.6 pt … on RoboCasa」——7.9 是 RoboCasa 上的数；16.4 = 表 1 的 DRILL-IMG+RLVR-WM 59.1 − RLVR-World 42.7，也是 RoboCasa 一列。若把整句改读成 RoboCasa，1.2B 一档应为 55.7−38.5 = **17.2**，仍然不是 13.1。
5. **300M 与 7B 两档无源**：在公开 LaTeX 源码中检索，`300M` 只出现在 §5.3 那一句和附录 F.6 的散文里，`7B`（不含 OpenVLA-7B）只出现在 §5.3 那一句和 F.6 的散文里，**没有任何表格报告这两个规模的运行结果**。因此这条「规模越大越强」的序列，三档里没有一档能在论文表格中找到来源表。

### 查过的反证（这些都成立，不构成造假指控）

- 摘要的两个聚合值都能复算通过：「相对 WMPO 平均领先 13.1 分」= 13.12，「相对 RLVR-World 平均领先 7.9 分」= 7.86，「像素 MSE 高 17%」= 9.8/8.4−1 = 16.67%。
- §5.4「recovers 11.9 of the 17.1 points」：76.1−64.2 = 11.9，总量 17.1，自洽。
- §5.2 的 OpenVLA 均值 68.9 / 53.8 / 提升 15.1 与表 9 一致；表 6 的 Mean SR 是表 1 三基准平均（58.2 / 69.2 / 73.4）；表 11 的 Avg 列五行全部可复算。
- 表格里的 ± 是 5 个随机种子的标准差；13.1 与 17.1 相差 4.0 分，远超 1.3 的标准差，不是随机波动能解释的。
- 作者没有回应或勘误：arXiv 只有 v1（提交与更新同为 2026-10-22），无 v2、无 errata；论文标注 NeurIPS 2026，OpenReview 讨论页未取到可公开内容（API 需要人机校验），因此「作者已知并已更正」这一路径无法核对，只能按未更正处理。

### 未做项与原因

- 未重跑训练、未重算 §5.2 的 p=0.12（Welch 复算为 0.17，但结论不变，属数值精度问题，与本条主张无关，故不并入本稿）。
- 未获得 300M / 7B 世界模型的任何实验表或日志，因此「这两档到底跑了什么」不可知；本稿只主张「论文中没有支撑该序列的表格」。
- 未评估代码路径，因为官方代码未公开。

### AI 参与与利益关系

本稿由 AI 助手（Codex 主控，证据图与部分复算交给本地 WorkBuddy/codebuddy 执行端）按仓库 docs/INVESTIGATE.md 的流程完成：选取公开 arXiv v1 与其 LaTeX 源码，编写独立复算脚本并逐条核对数字，检索了 arXiv 版本、OpenReview 与公开代码仓库，未发现作者回应。与论文作者、评测项目无利益关系。

## 证据摘抄

### 差异 · 文本
来源 https://arxiv.org/abs/2610.30814v1
定位 v1 第 8 页 §5.3「Scaling and coupling」段
批注 这一句给三档世界模型规模各一个 LIBERO-Long 领先值；1.2B 档写 13.1，但同页 §5.4 与表 1 对同一量给的是 17.1。
~~~
⟦On LIBERO-Long, the DRILL-IMG margin over WMPO grows with WM size: 7.9 points at 300M parameters, 13.1 at 1.2B, and 16.4 at 7B.⟧  DRILL-IMG also transfers across WM backbones: Ctrl-World obtains 81.3 ± 1.3 SR and a matched Cosmos-Predict2-style model obtains 79.6 ± 1.7, a gap within two standard deviations.
~~~

### 对照 · 文本
来源 https://arxiv.org/abs/2610.30814v1
定位 v1 第 8 页 §5.4「When DRILL-IMG Pays Off over DRILL-VWI」首段
批注 同一页、同一基准、同一对方法，这里写的是 17.1 分；两句话相距 22 行。
~~~
At the default horizon H = 50, DRILL-VWI captures most of the gain on LIBERO-Long: it recovers ⟦11.9 of the 17.1 points between WMPO and DRILL-IMG⟧.
~~~

### 对照 · 文本
来源 https://arxiv.org/abs/2610.30814v1
定位 v1 第 8 页 §5.3 同段（Ctrl-World 一句）
批注 同一段里写明 1.2B 的 Ctrl-World 拿到 81.3±1.3，与表 1 的 DRILL-IMG 行相同，所以 1.2B 档就是表 1 那一行。
~~~
DRILL-IMG also transfers across WM backbones: ⟦Ctrl-World obtains 81.3 ± 1.3 SR⟧ and a matched Cosmos-Predict2-style model obtains 79.6 ± 1.7, a gap within two standard deviations.
~~~

### 对照 · 文本
来源 https://arxiv.org/abs/2610.30814v1
定位 v1 第 29 页附录 F.6「Outer-step-size sensitivity at large WM」首句
批注 论文自己写明 headline 运行用的是 1.2B 的 Ctrl-World 世界模型，7B 只出现在那句规模实验里。
~~~
⟦At the 7B-parameter WM size from the scaling experiment in Section 5.3 (the headline runs use the 1.2B Ctrl-World WM regardless of policy backbone)⟧, ηϕ ≥ 10−5 produces intermittent loss spikes from heavy-tailed HVP magnitudes.
~~~

### 差异 · 文本
来源 https://arxiv.org/abs/2610.30814v1
定位 v1 第 29 页附录 F.6「Small WM regime」段
批注 7.9 出自这里：它是 RoboCasa 上小于 300M 的领先，不是 LIBERO-Long 的规模序列。
~~~
⟦Below ∼300M WM parameters, DRILL-IMG's gain over WMPO shrinks to +7.9 ± 1.6 pt and is no longer significant at p < 0.05 on RoboCasa with 5 seeds.⟧
~~~

### 差异 · 图片
来源 https://arxiv.org/pdf/2610.30814v1#page=8
定位 v1 第 8 页，§5.3 与 §5.4 两句所在栏
批注 红框：§5.3 那句里的 13.1；同一页 §5.4 把同一个量写成 17.1。
配图 evidence/drill-p8-scaling.png
选区 1.3 7.9 81.4 14.1

### 差异 · 图片
来源 https://arxiv.org/pdf/2610.30814v1#page=8
定位 v1 第 8 页 §5.4 同一页下方的 17.1 一句
批注 红框：同一页 §5.4 写下的 17.1 分，与 §5.3 的 13.1 直接冲突。
配图 evidence/drill-p8-scaling.png
选区 1.2 74.1 81.6 14.2

### 差异 · 图片
来源 https://arxiv.org/pdf/2610.30814v1#page=29
定位 v1 第 29 页附录 F.6「Small WM regime」段
批注 框内这句说明 7.9 属于 RoboCasa 的小世界模型一档，不是 LIBERO-Long 的规模序列。
配图 evidence/drill-p29-f6.png
选区 1.3 32.8 79.8 33.2

## 互动配图

![全程显示 · v1 第 8 页 §5.3 与 §5.4 两句，红框为自绘标注，论文内容版权归原作者](evidence/drill-p8-scaling.png)

![核对结果 · v1 第 7 页表 1 的 LIBERO 列，WMPO 64.2 与 DRILL-IMG 81.3 相减得 17.1，红框为自绘标注](evidence/drill-p7-table1.png)

![全程显示 · v1 第 29 页附录 F.6，7.9 出自 RoboCasa 的小世界模型一档](evidence/drill-p29-f6.png)
