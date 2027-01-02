# 新主张 · https://arxiv.org/abs/2502.03183v3

## 一句话标题

MaxInfo 把 Q-Frame 的总分列为 57.6，原表这个数是长视频得分

## 一分钟读懂

MaxInfo 研究只挑少数画面，能否让模型答好视频问题。它的表 3 用另一种挑画面的方法 Q-Frame 作比较。看 GPT-4o 只取 8 帧、不用字幕这一行，Q-Frame 原表先写总分 63.8，最后写长视频 57.6。MaxInfo 先列短视频，最后列总分，四个数的顺序却没变。直接读总分，比较对象就比原表低了 6.2 个百分点。可能是换表头时没有同步换列，还需要确认数据来源。

## 原说法

MaxInfo 表 3 引用 Q-Frame。GPT-4o 取 8 帧时，Video-MME 无字幕答题准确率按短、中、长、总分依次列为 63.8%、69.9%、63.8%、57.6%。

## 动手核对

看 Q-Frame 表 2 的 GPT-4o 下方加 Q-Frame 行。斜线左边是无字幕，总、短、中、长依次为 63.8、69.9、63.8、57.6。先按列名改排成短、中、长、总，再对 MaxInfo 的四列。把两张表的总分相减，并检查总分是否落在三个分项之间。

## 核对结果

按原表列名重排得到 69.9、63.8、57.6、63.8。MaxInfo 总分低 6.2 个百分点，还低于它自己列的最低分项 63.8。用三组准确率做任何非负加权平均，都得不到该行总分。此为两表复算。

## 证据边界

若两表使用不同预测、样本或独立计算的总分，数值未必该相同。四个数顺序相同符合换列遗漏的解释，无法证明编辑经过。未重跑 GPT-4o，没核定真实成绩、MaxInfo 自身性能或排名变化。

## 来源定位

https://arxiv.org/pdf/2502.03183v3 MaxInfo 第 6 页表 3 的 Q-Frame (GPT-4o) 行及第 10 页文献 51
https://arxiv.org/pdf/2506.22139v3 Q-Frame 第 6 页表 2，Fixed input frames 下 GPT-4o 后一行，Video-MME 斜线左值

## 调查记录

2026-12-31 查阅。预期是同一批问题按时长划分时，总准确率等于各组准确率按有效题数加权的平均数。即使三组题数不同，也不可能低于最小分项。各列显示到一位小数，允许每列误差 0.05 个百分点后仍至少相隔 6.1 点。若原文列名不同、两版更正或另有评测说明，就要缩小结论。

回到两份原始 PDF 逐列查表。文献 51 指向 arXiv 2506.22139。对齐模型、帧数和无字幕条件，另一个测试 LongVideoBench 验证集两处均为 58.6。原表有字幕总分为 66.5，不能解释 57.6。另查 [WACV 2026 稿](https://openaccess.thecvf.com/content/WACV2026/papers/Li_MaxInfo_A_Training-Free_Key-Frame_Selection_Method_Using_Maximum_Volume_for_WACV_2026_paper.pdf#page=6)的公开索引，编号变为 49，四个数次序相同。对照 [ICCV 2025 稿](https://openaccess.thecvf.com/content/ICCV2025/papers/Zhang_Q-Frame_Query-aware_Frame_Selection_and_Multi-Resolution_Adaptation_for_Video-LLMs_ICCV_2025_paper.pdf#page=6)相关表格索引。未在检索的公开材料中找到解释这行的勘误或重测记录。已查登记库与开放 PR。

正常对照用 MaxInfo 同表自有方法 Qwen2-VL 行，短中长 72.5、62.0、51.8 等权得 62.1，恰为总分。再只改列名对应方式，用 Q-Frame 的顺序解读四个数，得分项均值 63.77，能舍入为 63.8。用 MaxInfo 的顺序解读得到 65.83，和 57.6 不合。没有逐题预测，不能确定列值来源，故只讨论印刷表格及其比较含义。下一步可对照作者制表文件和各组有效计数。

本地 Python 3.12 执行 python evidence/check.py。附件[列名对照与复算脚本](evidence/check.py)和[实测输出](evidence/results.txt)均为本次原创，含公开数值的必要摘录与计算，可公开，不附第三方文件。未执行原模型代码。OpenAI Codex（GPT-6）参与检索、复算、写作与自查，同源材料未计作独立复现。投稿人确认范围和利益关系见 PR。
