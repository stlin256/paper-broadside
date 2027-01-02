# 新主张 · https://proceedings.mlr.press/v267/li25h.html

## 一句话标题

复算 Arena-Hard 旧榜，按相同风格比较时有 5 个模型跌破 50%

## 一分钟读懂

回答长、排版漂亮，裁判也许更愿意选它。Arena-Hard 想把这些因素扣掉，看模型面对同一个对手还有多少胜算。代码先算每场风格差，再减去全场平均差。此时读到的零代表平均差，双方仍可能长短不一。把公开存档的字段转回旧格式后，原程序重现了 2024 年 11 月榜全部 72 行的显示分。保持判决和拟合不变，只让两边的风格指标相同，71 个候选里有 5 个从 50% 上方落到下方。试算其中一行。

## 原说法

论文附录 B 讨论，若大家风格相同，裁判会更偏好谁。v0.1 榜以 GPT-4-0314 为固定对手，自己对自己记 50%。旧程序用长度、标题、列表和加粗次数控制风格，给出候选相对它的估计胜率。

## 动手核对

看 2024 年 11 月 14 日的风格控制榜。glm-4-air 对固定对手的分数是 50.6%。用同一批判决、同一组参数，把四项风格差都设为零，复算为 39.6%。按显示值算 50.6 减 39.6，少了几个百分点？是否跨过 50%？

## 核对结果

相差 11.0 个百分点，从略高于 50% 变为低于 50%。旧榜高于基线的候选从 25 个减到 20 个，基线从第 26 升到第 21。另在 v2.0 内置 Gemini 小样本中，给基线克隆加两条模拟平局，按平均风格差读得 44.08%，按相同风格读得 50%。

## 证据边界

作者也可能希望按平均风格差打分，需明确读分条件。在同一次充分收敛的拟合中，非基线候选间的对数几率差保持不变。换算成胜率，差距就可能改变。多轮后各取中位数，名次也可能变。这里没有重判答案，不能据此改写论文表 5 或判断模型实际能力。

## 来源定位

https://proceedings.mlr.press/v267/li25h.html ICML 2025 第 14 页附录 B 式 (5)–(7)。
https://github.com/Arena-OSS/arena-hard-auto/tree/ff46f0acdc00f8f4d904716bd725d878f9f9332f README 第 19–92 行、utils_math.py 第 119–198 行。
https://huggingface.co/datasets/lmarena-ai/arena-hard-auto/tree/15f3746e21432264ce9b453999bde4f3c946d2e6/data 两版回答与判决。GitHub 48e797c 的 v2.0 内置数据只取两个候选。

## 调查记录

### 核查对象与改判条件

2026-12-31 复查 Li 等的 [ICML 2025 正式版](https://proceedings.mlr.press/v267/li25h.html)及 [PDF 第 14 页](https://raw.githubusercontent.com/mlresearch/v267/7463e9943271bf6be177490a0d567c1bbf16c695/assets/li25h/li25h.pdf#page=14)附录 B。此前引用的 [arXiv 2406.11939v2 第 17 页](https://arxiv.org/pdf/2406.11939v2#page=17)是附录 A.2。两处式 (5) 合并模型与风格项，式 (6)、(7) 使用规范化的相对差。研究目标是比较相同风格时的偏好。论文未具体说明在固定对手的榜上如何从中心化特征还原相同风格。

本轮已知内置小样本结果。[复核方案](evidence/PLAN.md)先约定比较同一份公开判决、同一组参数下的两个条件，未外部预注册。如果程序已经代回原始零差，应撤回。若发布方说明目标就是平均差，问题收窄为目标说明。若模型池改变，风格系数本身也可能改变，不能把两次不同拟合的差归给一个原因。

### 先推一个判断，再看方向

设 d 是一行的四项原始差，m、s 是展开后每列的均值与标准差，g 为拟合的风格系数。程序做 z＝(d−m)/s。只读模型系数，等价于把 z 设为零，故取的是 d＝m。要比较同样的四个指标，应取 d＝0，也就是 z＝−m/s。这里的“同样”只管四个可观测指标。记 h＝Σ gⱼmⱼ/sⱼ，胜率 p 对应的对数几率为 log(p/(1−p))。

| 版本 | 代码中的正方向 | 程序给候选的对数几率 | 同风格读数 |
|---|---|---|---|
| v0.1 | 基线对候选 | ln(10) × (β候选−β基线) | 原值＋h |
| v2.0 | 候选对基线 | β候选−β基线 | 原值−h |

两版都把两次交换呈现顺序的胜负转成一个固定方向。基线自己对自己仍为 50%。在同一组参数下，两个候选都加上相同的对数几率改变量，相减会抵消。换成胜率要经过非线性换算，百分点差未必保持。固定参数代入是代数事实。将这一操作等同于删掉减均值后重新拟合，则还需要固定单向比较、可识别的相对参数、无影响等价性的惩罚且充分收敛。均值为零或 h 为零时，不发生这项改变。

### 旧榜实测，先复现 72 行

固定 [2024-11-14 风格榜](https://github.com/Arena-OSS/arena-hard-auto/blob/ff46f0acdc00f8f4d904716bd725d878f9f9332f/README.md#L16-L92)，只取榜中同名的 71 个候选和基线。使用 [作者存档 15f3746](https://huggingface.co/datasets/lmarena-ai/arena-hard-auto/tree/15f3746e21432264ce9b453999bde4f3c946d2e6/data/arena-hard-v0.1)，500 题，裁判 gpt-4-1106-preview。先把存档全部 72 个候选都算入，会多出一行没有上榜的无系统提示变体，重叠的 72 行只有 40 行的显示分相同。根据发布名单排除那一项，显示分和整数平均长度分别吻合 72/72。重抽区间并未逐行复现，不能保证与历史日志逐字节相同。

- **输入适配。** 旧版 [utils.py 第 55–75 行](https://github.com/Arena-OSS/arena-hard-auto/blob/ff46f0acdc00f8f4d904716bd725d878f9f9332f/utils.py#L55-L75)直接读取现存档会在 question_id 报错。现文件用 uid，缺少旧风格字段。按问题文件顺序对齐编号，转换字段结构，用[旧版原提取器第 13–81 行](https://github.com/Arena-OSS/arena-hard-auto/blob/ff46f0acdc00f8f4d904716bd725d878f9f9332f/add_markdown_info.py#L13-L81)重算特征，35,995 条回答转前转后文本相同。另从记录的裁判输入核对顺序，67,996 次直接对上，2,990 次是内容和长度一起出现的字典形式，内容也都对上。外包装仍可能影响当时的判断。
- **执行路径。** [show_result.py 第 25–134 行](https://github.com/Arena-OSS/arena-hard-auto/blob/ff46f0acdc00f8f4d904716bd725d878f9f9332f/show_result.py#L25-L134)把第一场基线在前、第二场候选在前的胜负都转为基线在前。35,500 个候选题位少 7 条记录，剩下 70,986 个顺序中有 13 个无分，按原程序只略过对应顺序。70,973 个有效分中强胜负权重为 3，其他为 1，展开成 105,833 行。
- **计分。** [utils_math.py 第 93–198 行](https://github.com/Arena-OSS/arena-hard-auto/blob/ff46f0acdc00f8f4d904716bd725d878f9f9332f/utils_math.py#L93-L198)用长度和三类计数，各取 (基线−候选)/(基线＋候选＋1)，用总体标准差。每行复制两次，平局一胜一负。模型列用基线＋ln(10)、候选−ln(10)，scikit-learn 1.5.2 默认有 L2 惩罚。[入口第 166–239 行](https://github.com/Arena-OSS/arena-hard-auto/blob/ff46f0acdc00f8f4d904716bd725d878f9f9332f/show_result.py#L166-L239)使用整批拟合的点估计，100 次重抽只用于区间。固定版 utils_math.py 第 10 行设种子 42。
- **只改读数。** 先运行未修改的旧代码。再只在 utils_math.py 第 127 行计算完 Elo 后，给基线减去 400h/ln(10)，再沿原路径读分。全样本和 100 次重抽的 101 组拟合参数逐项相同。主拟合 h＝−0.446452605。71 个候选胜率分别下降 1.014–11.108 个百分点，中位降幅 9.621。计数以未舍入值为准。下表按程序显示，名次按 1 加严格高于该分的行数，含基线，同分并列。

| 行名 | 原胜率 | 同风格 | 名次变化 |
|---|---:|---:|---:|
| yi-large | 59.4% | 48.4% | 21 → 22 |
| deepseek-coder-v2 | 58.3% | 47.2% | 22 → 23 |
| glm-4-0116 | 54.2% | 43.1% | 23 → 24 |
| llama-3.1-70b-instruct | 51.8% | 40.8% | 24 → 25 |
| glm-4-air | 50.6% | 39.6% | 25 → 26 |
| gpt-4-0314 基线 | 50.0% | 50.0% | 26 → 21 |

其余 66 行名次没变。glm-4-air 未舍入约 50.6082% 与 39.6009%。旧程序先把胜率保留两位，再显示一位。故 llama 那行的 40.7471% 先成 40.75%，再显示为 40.8%。这个例子也说明按显示值相减有精度限制。

**跨线只描述点估计。** [旧榜第 45 行](https://github.com/Arena-OSS/arena-hard-auto/blob/ff46f0acdc00f8f4d904716bd725d878f9f9332f/README.md#L44-L46)把 glm-4-air 的 95% 区间写成相对 50.6% 的 −2.6、＋2.4 个百分点。按显示值约为 48.0% 到 53.0%，本就包含 50%。不能据此说它原本显著强于基线，也不能把换一种读分条件说成模型本身变弱。

### 新榜实测，单次拟合与中位数分开

固定 [48e797c 的两个 Hard Prompt 榜](https://github.com/Arena-OSS/arena-hard-auto/blob/48e797c1eea94d4307f4fe2af00cc2e21cbfd10f/README.md#L38-L101)，用[同一存档的 v2.0 目录](https://huggingface.co/datasets/lmarena-ai/arena-hard-auto/tree/15f3746e21432264ce9b453999bde4f3c946d2e6/data/arena-hard-v2.0)。这两张表及评分文件和 [2025-05-01 登榜版](https://github.com/Arena-OSS/arena-hard-auto/commit/5bb0b74fb9d9ff223a3eaf8ac67b50cb030ae8cd)一致。每榜 27 个候选和 o3-mini-2025-01-31 基线，500 题。同时启用 markdown 与 length。

1. [gen_judgment.py 第 34–46、82–113 行](https://github.com/Arena-OSS/arena-hard-auto/blob/48e797c1eea94d4307f4fe2af00cc2e21cbfd10f/gen_judgment.py#L34-L113)交换两边。实际核对已存两段输入与回答的先后顺序。[show_result.py 第 12–65 行](https://github.com/Arena-OSS/arena-hard-auto/blob/48e797c1eea94d4307f4fe2af00cc2e21cbfd10f/show_result.py#L12-L65)任一顺序无分就去掉整对，先取第二场 A 得分，再取第一场 1 减 A 得分，故正方向固定为候选。强胜负展开三次，平局为 0.5。
2. [第 124–218 行](https://github.com/Arena-OSS/arena-hard-auto/blob/48e797c1eea94d4307f4fe2af00cc2e21cbfd10f/show_result.py#L124-L218)长度取差除以和，另三项先除以长度加一，得到密度，再取密度差除以密度和加一。方向均为候选减基线。抽样前在展开行上按列减均值、除样本标准差。[模型与基线列](https://github.com/Arena-OSS/arena-hard-auto/blob/48e797c1eea94d4307f4fe2af00cc2e21cbfd10f/utils/math_utils.py#L246-L280)分别为＋1、−1。
3. [拟合与抽样第 109–182 行](https://github.com/Arena-OSS/arena-hard-auto/blob/48e797c1eea94d4307f4fe2af00cc2e21cbfd10f/utils/math_utils.py#L109-L182)用展开行有放回抽样 100 轮，每轮拟合一次。原程序第 203 行只保留模型系数，之后逐个模型对 100 个胜率取中位数。先跑未改程序，再只在第 203 行把该轮基线系数加上 h。两路抽样下标与拟合参数完全相同。首次用原文件枚举顺序，复跑用清单记录的顺序，原入口输出逐字节一致。
4. 下表是种子 0 的本地配对结果。原跑显示分每榜只有 7/28 行和 README 相同，均含基线，最大差 0.5 个百分点。没有发布者当时的随机状态。不能把本地差额直接加到发布值上。

| 裁判 | 可用题位，共 13,500 个 | 展开行 | 27 个候选降幅，百分点 | 中位降幅 |
|---|---:|---:|---:|---:|
| Gemini-2.5 | 13,490，排除 10 对 | 52,044 | 0.308–2.687 | 2.233 |
| GPT-4.1 | 13,499，缺 1 条 | 44,038 | 0.394–4.910 | 3.633 |

例如 deepseek-r1 在 Gemini 榜的发布、原跑、同风格显示值依次为 58.0%、58.0%、55.4%，GPT-4.1 榜为 48.0%、47.5%、43.0%。两榜未舍入中位数次序均未变。按显示的一位小数排名，Gemini 榜原先并列第 23 的 gemma-3-27b-it 和 Qwen3-4B 从各 14.9% 变成 13.7% 和 13.6%，后者到第 24。GPT-4.1 榜显示名次不变。代码按显示分排序，没有指定并列名次，以上采用同分同名次。

**主动找换位。** 看到种子 0 后另做探索，固定档案顺序与原拟合器，取种子 0–19，每个种子各算 100 轮。每榜都有 7/20 个种子出现至少一对候选的未舍入中位数严格换位，不计跨过基线。按一位小数看，排除并列后分别为 0/20、2/20。选取两个反例用完整入口重跑，数值吻合。GPT-4.1 裁判种子 6 的编号 6 和 11，显示分从 47.1%、47.2% 变为 42.6%、42.4%。Gemini 裁判种子 4 的编号 13 与 27 从 78.9617%、78.9542% 变为 77.1623%、77.2061%，显示一位时两次都是并列。每一轮两个候选的对数几率都同加一个数，但不同轮加的数不同，逐模型取中位数不保证保序。这 20 组使用相同数据，未检验显著性。

### 能否用其他原因解释

- **数值收敛。** [议题 101](https://github.com/Arena-OSS/arena-hard-auto/issues/101)和[开放中的提案 104](https://github.com/Arena-OSS/arena-hard-auto/pull/104)指出默认迭代可能停得过早。仅删去第 171 行的减均值再拟合，和上述原参数同风格读数相比，最大绝对差分别为 2.293、2.843 个百分点。另把拟合模块单独换成[提案版](https://github.com/1fanwang/arena-hard-auto/blob/8be39ae8943f59beccd7ffeeadab14100823104e/utils/math_utils.py#L109-L160)，每榜 100 轮的损失均低于原跑。种子 0 时该提案下每榜各有一个候选在改读数后跨过 50%，原版没有。因此主对照不把重新优化的变化算进来。
- **小池与模拟。** 内置 Gemini 双候选、3,642 个展开行，用原附件的无惩罚双精度解，deepseek-r1 与 QwQ-32B 直接读数相差 14.7073 个百分点，等风格相差 15.0168 个百分点，对数几率差均为 0.605804。给新编号的基线克隆加两条零风格差、得分各 0.5 的模拟行，再拟合，得到 44.0819% 和 50%。这 44.08% 在真实榜单上没有对应选手。模拟长度系数为 3，平均差为 0 时克隆两法都是 50%，改为＋0.28 或−0.28 时，直接读数分别为 69.85% 或 30.15%。内置池和整榜的方向可以相反。
- **讨论和版本。** 通过认证 GitHub API 核查 185 条提交、73 个议题、47 个 PR、177 条讨论评论和 24 条行内评论，未见标签或发布条目。核对[旧版修订](https://github.com/Arena-OSS/arena-hard-auto/commit/59c6cb02c8dd8ea9512860ade152bff3d5b2037d)涉及的风格开关和计长回退，未改上述读数。[议题 50 的答复](https://github.com/Arena-OSS/arena-hard-auto/issues/50#issuecomment-2461015924)明确模型池会影响学到的系数，本次主对照固定了池。查过[方法说明](https://lmsys.org/blog/2024-08-28-style-control/)、论文两个预印版本和正式版，未见把原始平均差明定为目标。[议题 83](https://github.com/Arena-OSS/arena-hard-auto/issues/83)涉及重抽单位。按题成组抽样或对两种出场顺序采用其他权重，得到的分布都可能不同。
- **边界。** 只计入存档已有判决，未生成回答、调用裁判、重标或测人类偏好。两版风格指标、权重和拟合器不同。论文第 8 页表 5 另含更改系统指令的变体，未取得对应的一整套判决。这里不重算该表，也不能据此推翻文中的人类偏好一致性结果。没有控制的信息、文风和真实能力差别仍可能影响分数。

### 复核入口和附件

先看[操作说明及编号表](evidence/GUIDE.md)。在证据目录执行 `python3 -I verify.py`，无需联网、模型或第三方包，可从计数和拟合参数复算。完整重跑请使用隔离环境，取固定来源。每项输入和结果均有 SHA-256。所有表格只含编号和数值。

- [离线核验器](evidence/verify.py)与[结果摘要](evidence/outputs.sha256)重查特征、两种读数和名次。保留原有[小样本脚本](evidence/verify_arena_hard_style_control.py)做合成对照及内置数据检验。
- [旧榜输入摘要](evidence/legacy.sha256)与[旧榜重跑脚本](evidence/legacy.py)用于还原和调用原程序。查[分数与名次](evidence/history/scores.csv)、[特征与系数](evidence/history/fit.csv)、[基线](evidence/history/base.csv)和逐题表 [01](evidence/history/pairs01.csv)、[02](evidence/history/pairs02.csv)、[03](evidence/history/pairs03.csv)、[04](evidence/history/pairs04.csv)、[05](evidence/history/pairs05.csv)、[06](evidence/history/pairs06.csv)、[07](evidence/history/pairs07.csv)、[08](evidence/history/pairs08.csv)。
- [新榜输入摘要](evidence/v2.sha256)、[新榜重跑脚本](evidence/replay.py)与[种子复核脚本](evidence/resample.py)用于复跑两个裁判、单处改动及对照。
- Gemini-2.5 的[分数与名次](evidence/gemini/scores.csv)，[均值与标准差](evidence/gemini/moments.csv)，[100 轮参数](evidence/gemini/fits.csv)，[数值诊断](evidence/gemini/gradient.csv)，[改拟合器对照](evidence/gemini/sensitivity.csv)，[20 个种子](evidence/gemini/seeds.csv)。逐题表 [01](evidence/gemini/pairs01.csv)、[02](evidence/gemini/pairs02.csv)、[03](evidence/gemini/pairs03.csv)、[04](evidence/gemini/pairs04.csv)。
- GPT-4.1 的[分数与名次](evidence/gpt41/scores.csv)，[均值与标准差](evidence/gpt41/moments.csv)，[100 轮参数](evidence/gpt41/fits.csv)，[数值诊断](evidence/gpt41/gradient.csv)，[改拟合器对照](evidence/gpt41/sensitivity.csv)，[20 个种子](evidence/gpt41/seeds.csv)。逐题表 [01](evidence/gpt41/pairs01.csv)、[02](evidence/gpt41/pairs02.csv)、[03](evidence/gpt41/pairs03.csv)、[04](evidence/gpt41/pairs04.csv)。

### AI 参与、利益关系与许可

原稿披露，本调查与文稿起草在 Google Antigravity 环境下使用 Gemini 模型协助完成公式复推、代码路径定位、复算脚本编写与文字整理，并经过另一 AI 会话交叉自查（不计作人工独立复核）。未使用 Claude。所有结论仍需人类维护者与读者按固定来源复核。原稿利益关系声明为“独立投稿人，与 Arena-Hard / LMArena 作者团队无利益冲突。”

本轮 OpenAI Codex（GPT-6）追踪版本、重推公式、编写脚本、运行、检索反证、改稿和操作网页自查。Linux x86-64，AMD Ryzen AI Max+ 395，只用 CPU，未启用 GPU，未使用 Claude。存档模型名称仅标识历史参评对象。论文、代码和存档由同一团队提供。AI 自查不算人工独立复核。

本文、自写脚本和数字整理可公开。原创代码文档按 MITNC-1.0，原创数据按 CC BY 4.0。第三方论文、代码、回答和裁判原文保留原许可，未随稿分发。
