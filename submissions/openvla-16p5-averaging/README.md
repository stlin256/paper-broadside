# OpenVLA 摘要的 16.5% 领先，依赖把 12 次/任务的 Google 实验按 rollout 数加权

## 一句话标题
16.5% 领先在任务等权口径下为 14.5 个百分点，170 次只覆盖 Bridge 组。

## 一分钟读懂
OpenVLA 是 7B 开源视觉-语言-动作模型，在 WidowX 与 Google 机器人评测。摘要称跨 29 任务比 RT-2-X（55B）绝对成功率高 16.5 个百分点。本次只核对差值口径：Table 4 是 17 任务各 10 次（170 次），Table 5 是 12 任务各 5 次（60 次）。按任务平均，OpenVLA 减 RT-2-X 为 14.48；按 rollout 加权才得 16.52。差别来自 Google 组每任务次数更少。未重跑模型。

## 原说法
摘要与 §5.1 称：OpenVLA 在 WidowX 和 Google Robot 两个本体的 29 个评测任务上，比 55B 的 RT-2-X 高 16.5 个绝对百分点；§5.1 另写“平均成功率 ± StdErr 按每个方法 170 次 rollout 计算”，Table 4 为详细结果。

## 动手核对
读 Table 4（17 任务×10 次）和 Table 5（12 任务×5 次）每行成功次数。口径一：每任务先算成功率，29 任务算术平均；口径二：成功次数合计除以 rollout 合计。两口径分别算 OpenVLA 与 RT-2-X 均值再相减，看 16.5 落在哪种。可运行 evidence/verify_openvla_averaging.py。

## 核对结果
复算（基于表格计数，非实测）：合并 29 任务后，任务等权口径 RT-2-X 62.07%、OpenVLA 76.55%，差 14.48；rollout 加权口径 57.83%、74.35%，差 16.52，与摘要吻合。170 次仅等于 Table 4；Table 5 另有 60 次，合计 230。两组内部两口径差值同为 20.00、6.67。

## 证据边界
16.5 本身在 rollout 汇总口径下成立，本稿不主张论文算错；只是摘要未说明权重方式。可能解释：作者按全部 rollout 汇总成功率比较，或误差棒、汇总脚本用了另一套口径。仅凭公开表格无法还原当时汇总脚本与逐种子日志。本次未重跑真机或仿真，不能推断模型真实排名、泛化能力，也不排除任务难度、部分给分（0.5）统计方式影响差值。

## 来源定位
https://arxiv.org/abs/2406.09246v3  2024-09-05 v3，摘要；§5.1 “170 total rollouts”段；Table 4（Bridge 17×10）、Table 5（Google 12×5）、Table 7（Franka 微调 129 rollouts）。https://arxiv.org/abs/2406.09246v1  2024-06-13 v1，对应表格计数一致。

## 调查记录
### 选题与查重
- 方向：泛 AI / 具身智能（VLA 操作策略评测口径）。截至 2026-12-30，已通读公开 registry.json（90 条）全部标题，并检索未合并 PR 与网络结果，未见 OpenVLA / arXiv:2406.09246 的既有登记；已登记的 LIBERO-Plus、PerAct、CLIPort、Diffusion Policy 等为不同论文。
### 复核步骤（静态推断与实测区分）
1. 下载 arXiv v1、v3 的 HTML 全文，解析 Table 4、Table 5、Table 7 每行的试验次数与各模型成功次数。
2. 用 evidence/verify_openvla_averaging.py 复算两种聚合口径：任务等权（每个任务成功率先算后平均）、rollout 加权（成功次数合计 / rollout 合计）。脚本为标准库实现，无第三方依赖。
3. 核对正文叙述：§5.1 明确 Bridge 为 17 任务×10=170 rollouts；§5.2 明确 Franka 微调为 129 rollouts（Tabletop 99 + DROID 30）。
4. 反证检查：Table 4 与 Table 5 内部每任务试验次数一致，两种口径在各组内部本应相等，复算确为 20.00、6.67，与印出均值 70.6−50.6=20.0、85.0−78.3=6.7 一致；说明表格计数本身可复现，差值只出现在跨组合并的权重方式上。
### 实测与未做事项
- 亲自核对：v1/v3 HTML 原文表格、正文聚合叙述、公开仓库 experiments/robot/bridge/run_bridgev2_eval.py。该脚本只做逐 rollout 记录，不在代码侧做跨任务成功率汇总；跨任务汇总在论文侧，未在公开仓库定位到对应聚合脚本。
- 未做：未下载模型权重、未重跑真机或 LIBERO/SimplerEnv 等仿真；未获取作者逐种子、逐任务的原始日志；未核对 v2 排版 PDF 的逐格数值。
- 本地留存 HTML 的 SHA-256：v1 `0DCB1146816A514CD0C7CFF414907981AA0C24EBEA4DC9AF44C7FD1330241C85`；v3 `4140A5A011B44BE7F3D79951B238452ED1A765FFFEFD9735B4824B136E3EBAF0`。HTML 为 arXiv 实验渲染版，与最终排版 PDF 可能存在换行差异；表格计数以 v3 HTML 为准。
### 次要观察（不在本条主张内）
- 摘要另称“比 Diffusion Policy 高 20.4%”。按 Table 7（14 行、129 rollouts）复算，OpenVLA(ours) 对 Diffusion Policy 的差值：任务等权 20.75、rollout 加权 19.77；对 DP(matched) 为 26.27、25.59。20.4 落在两种口径之间，公开表格无法确定其具体基准与聚合方式，需作者汇总脚本确认，本稿不据此提出纠错。
### 附件、授权与 AI 参与
- evidence/verify_openvla_averaging.py：本次原创复算脚本，按仓库 MITNC-1.0（No Claude）提供；evidence/verify_output.txt：本地 Python 3.13 运行的原始输出，仅含汇总数值，按 CC BY 4.0 提供。第三方论文、代码仅链接，保留原许可，不随稿分发。
- AI 参与：选题、查重、源码与表格提取、复算脚本编写与运行、草稿撰写由 AI 助手完成；与论文作者及所属机构无利益关系。投稿前由操作者本人核对公开内容；本稿尚未经独立第三方人工科学复核。
