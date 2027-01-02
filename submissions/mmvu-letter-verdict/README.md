# 新主张 · https://arxiv.org/abs/2501.12380v1

## 一句话标题

MMVU 验证集里，同题答 A 的 19 份记录有 17 份判对、2 份判错

## 一分钟读懂

MMVU 测试模型能否看懂专业视频。模型看完视频只写了 A，标准答案也写着 A，判卷时还要再请一个模型把答案读出来。第 145 号题的判卷记录里，读出来的字母有 A、B 和 E 三种。复算全部 28 份完整的直接作答记录，把只写一个字母的回答直接和答案对照，有两个模型从直接作答得分较低，变成比先写推理过程得分高。这个变化只在公开验证集存档里得到验证。

## 原说法

论文第 7 页说，GPT-4o 先从回答中提取最终答案，再对照标准答案判断正误。这里检验只写一个字母时能否原样提取。第 36 页图 16 中，Qwen2-VL 72B 直接作答得 52.6%，写出推理过程得 53.0%（Zhao et al. 2025）。

## 动手核对

在直接作答目录里打开 Qwen2-VL 的 7B、72B 两个文件和 gpt-4o_32frame.json，搜索 validation_145。这三行记录的标准答案和原回答都是 A，按上述顺序，提取结果是 A、E、B。先分别用提取结果和原回答与标准答案比对，各有几份应得分？再核对存档的 correct 一栏。

## 核对结果

三份存档只给第一份计分，按原回答应给三份计分。扩大到 28 份完整文件，10,631 条单字母回答中有 67 条由错变对，反向为零。以文件名带 AWQ 的 Qwen2-VL 72B 存档为例，直接作答从 526 题变为 540 题，写出推理过程的仍是 530 题，每种方式各有 1,000 题。

## 证据边界

存档时若把某次判分配给另一次回答，也会出现这种现象。需要当时发出的逐条请求、返回值和配对编号，才能区分判卷出错和存档错配。复算没有重新调用模型，不能推断论文主表或未公开测试集的名次会变。

## 来源定位

https://huggingface.co/datasets/yale-nlp/MMVU-evaluation-results/tree/0a3663132b7a032047bd3cde662d5a9a565b7af3/direct-output_evaluation_output 2025 年 2 月 22 日存档。查 Qwen2-VL-7B-Instruct_1fps.json、Qwen2-VL-72B-Instruct-AWQ_1fps.json 和 gpt-4o_32frame.json 的 validation_145。论文 arXiv 2501.12380v1 第 7 页第 4.1 节、第 35 页附录 B.3 和第 36 页图 16。

## 调查记录

### 查的是哪一步

核查日期为 2026 年 12 月 31 日。[MMVU 的预印本](https://arxiv.org/pdf/2501.12380v1)第 7 页说明判分方法，第 35 页附录 B.3 要求选择题提取一个选项字母。第 8 页表 3 报告写出推理过程（Chain-of-Thought，CoT）时的分数。图 4 和附录 C.1 的图 16 另作两种答题方式的比较（Zhao et al. 2025）。

另查了 [CVPR 2025 会议版](https://doi.org/10.1109/CVPR52734.2025.00793)书目信息和可检索的 Accuracy Evaluation 段落，提取再判断的说明一致。会议版 PDF 直接访问受限，页码、表号和数值均取自上述预印本（Zhao et al. 2025）。

[作者的发布说明](https://github.com/yale-nlp/MMVU/blob/4d54223d912f498707c105ab645a921abce6e39a/README.md#L71-L83)把验证集存档描述为模型回答和 GPT-4o 的判分结果。可检验的预期是，若某条五选一回答从头到尾只有一个合法大写字母，提取该回答便应得到同一字母。只要该字母与同条记录中的标准答案相符，这条就应得分。这里没有重新判断视频里的事实或选项内容。

### 一道题可以直接复核

进入[直接作答存档](https://huggingface.co/datasets/yale-nlp/MMVU-evaluation-results/tree/0a3663132b7a032047bd3cde662d5a9a565b7af3/direct-output_evaluation_output)，按 `id` 找 `validation_145`。表中三个文件的题面和有序选项也相同。第三个文件名中的 GPT-4o 指答题模型。

| 文件 | 原回答 response | 参考答案 ground_truth_answer | 提取值 extracted_answer | 计分 correct |
| --- | --- | --- | --- | --- |
| Qwen2-VL-7B-Instruct_1fps.json | A | A | A | true |
| Qwen2-VL-72B-Instruct-AWQ_1fps.json | A | A | E | false |
| gpt-4o_32frame.json | A | A | B | false |

从同一道题里取出所有原回答正好是 A 的直接作答记录，共 19 份。17 份提取为 A 并得分，另两份如表所示。这里按题号定位，数字 145 并非从 1 开始计数的行号。

### 整批记录怎样核算

[结果库](https://huggingface.co/datasets/yale-nlp/MMVU-evaluation-results/tree/0a3663132b7a032047bd3cde662d5a9a565b7af3)包含 29 个直接作答文件，其中 `glm-4v-plus-0111_4frame.json` 仅含两条。保留其余 28 个文件，再取 [CoT 目录](https://huggingface.co/datasets/yale-nlp/MMVU-evaluation-results/tree/0a3663132b7a032047bd3cde662d5a9a565b7af3/cot_evaluation_output)里同名的 28 个。每份覆盖同样 1,000 个不同题号，其中选择题 625 道。逐题校验 56 份文件的题面、选项及顺序、标准答案都相符。

[评测入口](https://github.com/yale-nlp/MMVU/blob/4d54223d912f498707c105ab645a921abce6e39a/acc_evaluation.py#L23-L51)调用 [get_acc_async](https://github.com/yale-nlp/MMVU/blob/4d54223d912f498707c105ab645a921abce6e39a/utils/eval_utils.py#L31-L99)。复算程序先校验源码摘要，再执行原文件的消息构造和计分函数，以存档里的提取值和正误字段代替在线请求的返回值。56 份结果都逐条还原，确认了这些布尔值怎样计入总分。这项离线回放本身不能证明当年的裁判返回过这些值。

题型来自[同一提交的验证集](https://github.com/yale-nlp/MMVU/blob/4d54223d912f498707c105ab645a921abce6e39a/data/validation.json)。主分析只取原回答严格为 A、B、C、D 或 E 之一的选择题，空格、换行、标点都不接受。两种答题方式适用同一规则。新得分等于原总分减去单字母子集的原得分，再加上该子集与本条标准答案相等的条数。其余回答保留原判。

直接作答的 28,000 条记录中有 10,631 条符合条件，得分从 5,580 变为 5,647。恰有 67 条提取字母与原回答不同，全是原回答等于标准答案而原判为错。按题号和原函数构造的完整判题消息分组，得到 2,211 组。其中 1,644 组至少出现两次，64 组同时有对和错，覆盖 64 个题号及上述全部 67 条。重建的提示相同，当时真正发出的请求仍待查。

### 哪些比较发生了变化

下表列出全部六个变分的直接作答文件，数值是每 1,000 题的得分。配对的 CoT 文件中，28,000 条有 585 条符合单字母规则，247 条得分，逐条核对都与原判一致。

| 文件名去掉 .json | 直接作答原分 | 直接作答复算 | 同名 CoT 原分及复算 |
| --- | ---: | ---: | ---: |
| Aria-Chat_8frame | 480 | 484 | 493 |
| InternVL2_5-38B_4frame | 493 | 508 | 505 |
| Qwen2-VL-72B-Instruct-AWQ_1fps | 526 | 540 | 530 |
| gemini-1.5-pro_32frame | 654 | 671 | 654 |
| gemini-2.0-flash-exp_32frame | 660 | 661 | 659 |
| gpt-4o_32frame | 662 | 678 | 725 |

回看[预印本第 36 页图 16](https://arxiv.org/pdf/2501.12380v1#page=36)的两色柱尾标注。按直接作答、CoT 的顺序，InternVL2.5 38B 为 49.3%、50.5%，Qwen2-VL 72B 为 52.6%、53.0%，四个数字都与存档原计分相符（Zhao et al. 2025）。第 32 页表 10 所列版本为 Qwen2-VL-72B-Instruct，存档文件名还带有 AWQ 标记。仅凭文件名与总分，无法核定两者的权重版本或逐题记录是否来自同一轮（Zhao et al. 2025）。

在存档对照里，InternVL2.5 38B 的直接作答由少 12 题变为多 3 题。Qwen2-VL 72B 的 AWQ 存档由少 4 题变为多 10 题。Gemini 1.5 Pro 从平分变为直接作答多 17 题。按全部 28 个文件合计，直接作答从 11,829 分变到 11,896 分，仍低于 CoT 的 12,518 分。这些是同批验证题上的计数，没有对模型总体能力做显著性推断。

### 反向检查与可能推翻判断的材料

把原回答两端的空白去掉再筛选，直接作答有 12,911 条入选，75 条由错变对，反向为零。两种筛选口径有重叠，不能相加。另一个对照是 GitHub 的验证集文件。它与存档有六处题面差异、六处答案差异。67 条的答案都仍相同，其中 66 条连题面和选项也相同。仅保留这些完全一致的变分项，上述两组比较仍会反转。

若公开文件的 `response` 经过替换或后处理，或上线前合并了多次运行的结果，便不能据此推断当时的评分有误。能按请求编号对齐的输入、原始判分及导出日志可区分这些解释。若字段定义另有说明，表明原回答与提取值本就不对应同一回答，则应撤回按同一回答重计的解释。

预印本表 3 和图 16 中，验证集 GPT-4o 的 CoT 为 67.4%，同名公开文件是 725/1,000，说明不能径直把两批结果相等当作前提（Zhao et al. 2025）。未取得生成主表的逐条原始日志和隐藏测试集，也未调用历史版本的 GPT-4o。本文不认定具体出错环节或推断论文排名。

### 查重、复算与材料

[另一项研究](https://arxiv.org/pdf/2601.22574v2#page=12)附录 A 已说明，其 MMVU 直接作答选择题不依赖模型判卷。未见该文核对这里的单字母存档冲突（Gao et al. 2026）。

以 MMVU、论文标题、arXiv 编号和 DOI 查本仓登记及已抓取至 #534 的投稿，另查[上游工单](https://github.com/yale-nlp/MMVU/issues?q=is%3Aissue)与[上游 PR](https://github.com/yale-nlp/MMVU/pulls?q=is%3Apr)、[结果库讨论](https://huggingface.co/datasets/yale-nlp/MMVU-evaluation-results/discussions)及英文资料中有关 MMVU、GPT-4o、answer extraction、scoring errors 的记录。在所查范围内未找到针对同一批单字母判分冲突的公开分析或更正，检索可能遗漏其他渠道。

使用 Python 3.12.16 标准库，在附件目录运行 `python audit.py --cache cache > check.csv`。首次运行下载指定版本的公开材料，缓存齐全时可离线重跑。核对输出与附件，终端另列消息分组、示例和版本差异。验证集存档的元数据标为 MIT。原论文、第三方代码、题库和完整预测只提供来源链接。

[复算程序](evidence/audit.py)为本次编写，按 MITNC-1.0 提供。[逐文件汇总](evidence/results.csv)为本次复算生成，按 CC BY 4.0 提供。表中 hits 是原总分，single 是入选条数，archive_hits 与 letter_hits 分列原判、字母比对得分，loss 和 gain 分别记录原判少计和多计，rescored 是重算总分，trim 表示允许两端空白的对照。

OpenAI Codex（GPT-6）参与检索、代码编写、离线回放、复算和撰稿。回放与核算使用同一批公开材料，不能视作两次独立复核。投稿人的利益关系和公开授权见 PR 清单。
