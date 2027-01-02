# 新主张 · https://aclanthology.org/P18-2124/

## 一句话标题

SQuAD 旧版 BNA 把 10 个段尾片段存成空白，重评时 2 题由错变对

## 一分钟读懂

SQuAD 2.0 测试人工智能能否根据文章回答问题，也能在文章没给答案时不答。比如有题问“数据包有物理质量吗？”文中没说，按要求应留空。论文中简称 BNA 的模型选了描述数据包怎样送达的 11 个词和段末的句号，保存的答案却是空白。复查开发集全部 11,873 题，10 个选到段末的片段都被存成空白。旧程序挑选拒答门槛时把其中 2 题判错，用同一个门槛重新打分却把两题判对。保留原片段再算，分差消失。按表 3 的精度，结果都是 62.6 分。

## 原说法

研究者用一组题来选定何时不答，这组题叫开发集。模型估计的无答案概率超过门槛就不答，否则保留候选答案。论文用 F1 衡量回答与参考答案的用词重合程度。无答案题不答得 1 分，作答得 0 分。研究者选平均 F1 最高的门槛，表 3 中 BNA 的开发集 F1 为 62.6 分，满分 100。

## 动手核对

两道无答案题的存档回答都是空白，无答案概率约为 0.008363 和 0.000843。把它们分别和门槛 0.029414（约值）比较。选门槛时，旧程序把没超过门槛的无答案题都记 0 分。直接打分时，留下来的空白算不答。两题合计相差几分？将差额除以 11,873 再乘 100，加到选门槛时的 62.570957 上，最后保留五位小数。

## 核对结果

两题都没超过门槛。选门槛时两题合计得 0 分，直接打分合计得 2 分。复算差额为 2 ÷ 11,873 × 100 ≈ 0.016845 分。用原脚本实测，选门槛时得到 62.57096，直接打分得到 62.58780。两者保留一位小数都是 62.6。其余 8 条空答的概率都超过门槛。

## 证据边界

选门槛的程序可能假定候选答案都有文字。若保留段尾文字，两题都判错。若按存下的空白打分，官网后来的评分器两题都判对。这两种对照实测都没有分差。不能把程序写出的空白当成模型主动拒答。只核查了开发集，未重训模型，无法推断隐藏测试集分数或榜单变化。

## 来源定位

https://aclanthology.org/P18-2124.pdf#page=4 ACL 2018 第 787–788 页 §5.1–5.2、注 3、表 3 · https://worksheets.codalab.org/worksheets/0x9a15a170809f4e2cb7940e1f256dee55/ 2018 年 5 月 basic/evaluator.py 426–434 行、evaluate-v2.0.py 100–108、200–216 行。bna-eval-squadrun 的 pred.json、na_prob.json 题号尾码 b14d1e、b14d21 和 eval_pr.json · https://rajpurkar.github.io/SQuAD-explorer/ 官网评分器 210–216 行

## 调查记录

### 要检验的是同一门槛能否得到同一个分数

Rajpurkar、Jia 和 Liang 的 [Know What You Don’t Know: Unanswerable Questions for SQuAD](https://aclanthology.org/P18-2124/)（ACL 2018，[DOI](https://doi.org/10.18653/v1/P18-2124)）把这套题称为 SQuADRUn。[arXiv v1](https://arxiv.org/abs/1806.03822v1)（2018-06-11）第 1 页脚注 1 解释了 SQuAD 2.0 这个名称。两版第 4 页的规则一致。[补充材料 A.2](https://aclanthology.org/attachments/P18-2124.Notes.pdf#page=1)统计的是答错时有多少像干扰答案，没有另订空答规则。

本次只比较[表 3](https://aclanthology.org/P18-2124.pdf#page=5)开发集三行机器系统的门槛搜索和直接评分。BNA 即 BiDAF-No-Answer，一种从段落里选取连续文字、也能拒答的模型。研究者用开发集选门槛，再把门槛用于测试集。论文没有给搜索算法编号。**固定同一份预测和评分规则，把选出的门槛代回去，应该能得到搜索时记下的最高分。** 这是根据 §5.1–5.2 推出的检验条件。

2026-12-31（UTC）按题名、数据集名称、DOI、arXiv 号及 BNA 查登记库、主分支和公开 PR。[PIR-2026-000064](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000064/) 的 [EVID-000068](https://github.com/stlin256/paper-broadside/pull/64)和 [EVID-000090](https://github.com/stlin256/paper-broadside/pull/107)检查概率并列，后者也记录过非空回答清洗后变空、最优值未变的情况。本稿单查**已经写成空串的段尾预测**，关联旧案。

段尾判断已有先行报告。BiDAF 项目的 [#18（2017-04-03）](https://github.com/allenai/bi-att-flow/issues/18) 和 [#71（2018-01-11）](https://github.com/allenai/bi-att-flow/issues/71)指出[同类代码](https://github.com/allenai/bi-att-flow/blob/71e15d731c8746c936224e88d615319e9ab5fb7a/basic/evaluator.py#L379-L386)会在右端恰好等于长度时返回空串。[项目贡献者在 #18 的回复](https://github.com/allenai/bi-att-flow/issues/18#issuecomment-291204627)认可这个疑点，提出把右端限制在长度以内。该回复没有给出本论文的复算结果。本稿新增的是用论文当年实际使用的 BNA 版本和中间记录定位受影响的题，量出两条评分路径的差额。

### 从定义推回去

设每题拒答的分数为 u，无答案时是 1，有答案时是 0。保留预测文件里的回答得 s。逐题评分时，把预测和参考答案转小写，去除英文标点、冠词及多余空格。若两边词数 m、n 都大于 0，按重复次数配对得到 c 个共同词，F1 就是精确率 c/m 与召回率 c/n 的调和平均 2c/(m+n)。两边均空得 1，仅一边空或两边非空但没有共同词得 0。多份参考取最高分。完全匹配分（EM）只看清理后的文字是否相同。

无答案概率为 p，门槛为 t。只有 p > t 才强制拒答。N 道题等权，先假定全部拒答，再逐题换回保留答案，百分制分数满足下式。

~~~text
S(t) = 100 / N × [Σ全部题 uᵢ + Σ满足 pᵢ ≤ t 的题 (sᵢ − uᵢ)]
~~~

无答案题若保留的是空答，s 和 u 都是 1，换回答案的增量应为 0。旧搜索一律减 1，相当于假定每个候选都能取到非空文字。这个假定若成立，或所有写空的无答案题都被门槛拦住，就没有这项差异。即便遇到概率相同的题，也必须等整组换完才有一个可用的门槛。

最初先按此式设计了无并列的小样例，检查英文冠词。随后从论文第 788 页的复现链接找到历史归档，在读取其中的分数前把检查扩展到表 3 的全部三组开发集输出。若逐题对齐后能复得同分，或差额可用并列、舍入、漏题解释，就不把差异归给段尾空答。比较容差为百分制绝对误差 10⁻⁸ 分。

### 查的是哪条路径

[论文工作表](https://worksheets.codalab.org/worksheets/0x9a15a170809f4e2cb7940e1f256dee55/) 的 SQuADRUn experiments 列出三次开发集运行、输入依赖与命令。[原始开发集](https://worksheets.codalab.org/rest/bundles/0xbdcbb1d7bb6a428ebfb3d7c3794a3b97/contents/blob/)共 35 篇文章、11,873 题，5,945 题无答案，和表 2 一致。以下行号按[文件清单](evidence/inputs.csv)中的版本，访问日期同上。

1. **静态追踪，核对归档日志。** [BNA 运行](https://worksheets.codalab.org/bundles/0x6ed2692e53a640efb4f3ed73887994e1)先用 `squad/prepro.py` 第 123–170、228–252 行按段分词，保存题号和段落索引。`basic/cli.py` 第 102–110 行进入 `basic/main.py` 第 184–217 行的 `_forward`。[stdout](https://worksheets.codalab.org/rest/bundles/0x6ed2692e53a640efb4f3ed73887994e1/contents/blob/stdout)记录批量 1、按长度裁剪、载入 11,873 题及检查点 32550。命令带 `--cluster`，但此入口未给 `get_batches` 传打乱或分组参数。检查中间文件也确认题序相同。
2. **静态追踪，未重跑神经网络。** [basic/model.py](https://worksheets.codalab.org/rest/bundles/0xf07dec86dd6b460a850ef5715814add7/contents/blob/basic/model.py) 第 184–214 行分别给起点、终点分配概率，每边另设一个无答案位置，两个无答案概率相乘得 p。第 276–285 行按本批最长段定长度。`basic/graph_handler.py` 第 63–78 行分别保存中间输出与答案。[extract_na_prob.py](https://worksheets.codalab.org/rest/bundles/0x0830e0acec35420793eea969df53d7c7/contents/blob/) 第 23–44 行未启用 `--argmax`，按题号写出 `na_prob.json`。评分读这份文件。`pred.json` 的 `na`、`scores` 是附加字段，不计入题数。
3. **实测归档后的截取步骤。** [squad/utils.py](https://worksheets.codalab.org/rest/bundles/0xf07dec86dd6b460a850ef5715814add7/contents/blob/squad/utils.py) 第 82–99 行在起点 i 不晚于终点 j 的组合里，找起点概率乘终点概率最大的片段，返回从 i 到 j+1、右端不含的范围。长度 L 的段落最后一项编号为 L−1，取到该项时右端正好是 L。[basic/evaluator.py](https://worksheets.codalab.org/rest/bundles/0xf07dec86dd6b460a850ef5715814add7/contents/blob/basic/evaluator.py) 第 417、426–438 行在右端等于 L 时就返回空串，没有把片段交给 `get_phrase`。
4. **实跑完整评分入口。** [2018 年 5 月 12 日的评分器](https://worksheets.codalab.org/rest/bundles/0x47057f060e47451492367910d5701e4f/contents/blob/) 第 226–263 行读预测和 `-n` 指定的概率。第 45–98 行算单题分，第 100–116 行按 `-t` 直接打分，第 200–224 行另算最佳值。BNA 的命令把 `eval.json` 复制成 [eval_pr.json](https://worksheets.codalab.org/rest/bundles/0x6ed2692e53a640efb4f3ed73887994e1/contents/blob/eval_pr.json)。归档的 `f1` 用默认门槛 1，不能拿它当选定门槛下的分数。要把 `best_f1_thresh` 原值交给 `-t` 再看 `f1`。

### 从两项小例子到真实题号

**自拟对照。** 把 blue lamp 当作两项，固定从第一项开始。用归档原函数只把终点从第一项移到第二项，前一次写出 blue，后一次写出空串。直接取后一段得到 blue lamp。再用两道模拟题测评分，一题无答案、p=0.2，另一题有答案且答对、p=0.8。第一题答 lamp 时，旧脚本搜索和直接评分最高都是 50。仅把 lamp 换成空串，旧搜索仍报 50，实际依次试 t=0、0.2、0.8 得 50、50、100。这些数字仅用于隔离机制。

**归档实测。** 按题号、序号和概率对齐全部 11,873 题。段落在这条路径中作为一个整体，起、止两组输出各有 L 个位置，另有一个已单独存放的拒答概率。从原文件提取四个未经改写的函数，使把归档的起止概率转回单精度后重放。另逐题枚举全部合法起止组合，区间与原函数逐题相同，最大乘积及写出的答案与预测文件逐题相同。恰好 10 个片段到达段尾，全部写成空串。其余 11,863 个没有空串。这 10 题有 8 题标为无答案、2 题有答案。按归档最佳 F1 门槛 0.029413940384984016，全部题里有 5,381 题保留候选。10 个空串中只有下列两题保留了写出的空白，其余 8 题都被强制拒答。

| 开发集题号 | 问题大意 | 所选范围，从 0 起且不含右端 | 无答案概率约值 |
| --- | --- | --- | ---: |
| 5a6057f0eae51e001ab14d1e | 同时发出的数据包有优先次序吗 | 19 到 99，共 80 项 | 0.008363 |
| 5a6057f0eae51e001ab14d21 | 数据包有物理质量吗 | 87 到 99，共 12 项 | 0.000843 |

两题都在 Packet_switching 第 3 段，该段共 99 项，含标点。第二题的 12 项为 11 个英文词和句号。另有[讨论](https://github.com/allenai/bi-att-flow/issues/30)指出分词时可能生成空项。核对保存的词表后，这两段各有 0 个空项，10 个片段还原出的文字也都非空。可按完整题号对照 [pred.json](https://worksheets.codalab.org/rest/bundles/0x6ed2692e53a640efb4f3ed73887994e1/contents/blob/pred.json) 和 [na_prob.json](https://worksheets.codalab.org/rest/bundles/0x6ed2692e53a640efb4f3ed73887994e1/contents/blob/na_prob.json)。10 题全列在[段尾明细](evidence/tails.csv)中，empty_items 列统计片段内部的空项。

### 改变哪一步，分差才消失

下表的直接打分使用各自归档的完整 F1 门槛。前 3 行是原文件重跑，第 4 行是自设对照，只把合法段尾片段交给原文截取函数，概率不变。“穷举”用独立写的单题计分，直接试 0 和每个不同概率，不沿用搜索增量。数字保留五位。

| 开发集输入 | 旧搜索最佳 F1 | 按原门槛直接打分 | 穷举最高分 | 后发评分器搜索 |
| --- | ---: | ---: | ---: | ---: |
| BNA 存档 | 62.57096 | 62.58780 | 62.58780 | 62.58780 |
| [DocQA](https://worksheets.codalab.org/bundles/0x84e5b97e6ccb4c27ae698d82344a787b) | 64.77959 | 64.77959 | 64.77959 | 64.77959 |
| [DocQA + ELMo](https://worksheets.codalab.org/bundles/0x0bb29d0a61614424915fe9cdfde1cc1a) | 67.60971 | 67.60971 | 67.60971 | 67.60971 |
| BNA 保留段尾片段（假设） | 62.57096 | 62.57096 | 62.57096 | 62.57096 |

- **并列和精度。** BNA 有 11,862 个不同概率，11 对并列，最佳 F1 门槛处只有一题。保留旧扣分方式，整组处理并列仍得 62.57096。把门槛写成工作表显示的 0.029414 再评，仍得 62.58780。两种得分对应的最优门槛相同。EM 用自己的最佳门槛核对，BNA 从 59.78270 到 59.79955，也仍显示 59.8。
- **另一种解释。** 搜索可能预期输入是“必须作答时选中的文字”。两组 DocQA 的 `run/run_json.py` 第 110–126 行确实另存非空候选，搜索用 `pred_alwaysAnswer.json`，两组都没有空串。BNA 直接用 `pred.json`。若按选中的文字计分，那两题应得 0，重算支持原搜索值。若按保存的空白计分，直接打分的结果可以复得。不能据此把后一个数字称为应改的论文分数。
- **版本与更正。** [官网](https://rajpurkar.github.io/SQuAD-explorer/)链接的[后发脚本](https://worksheets.codalab.org/rest/bundles/0x6b567e1cf2e041ec80d7098f031c5c9e/contents/blob/)与[固定 GitHub 版](https://github.com/rajpurkar/SQuAD-explorer/blob/eee5fdbf62f8613a7812b03419e6b29617b74fd1/evaluate-v2.0.py#L202-L221)逐字节一致。它在搜索时不再对无答案题的原始空串扣分。它还会过滤清理后为空的参考答案，三组存档的逐题分未因此改变。自拟题若答英文冠词 the，清理后才变空，两版仍可出现 50 与 100 的差异。三组原始预测中均未发现这种无答案题。查过 ACL、arXiv、补充材料、[仓库议题](https://github.com/rajpurkar/SQuAD-explorer/issues?q=is%3Aissue)和[评分器提交记录](https://github.com/rajpurkar/SQuAD-explorer/commits/master/evaluate-v2.0.py)，未找到专门解释这两题的勘误或作者回应。
- **范围。** 三行开发集结果按表中精度及排序都不变。未重跑分词、训练或网络推理，未核查隐藏测试集、其他数据集或后续榜单。结论只涉及这批归档的回答写出与计分。若能证明归档不对应表 3、题号错配，或上述 BNA 原文件在原脚本中两种算法同分，应修订本结论。

### 复核方法和附件

在本稿目录用 Python 3.12.11、NumPy 2.3.5、Matplotlib 3.10.8、macOS arm64 实测。下载需要 curl。先查阅清单及固定源码。第一组只取 5 个文件，约 5.8 MB。第二组扩展为 28 个文件，合计约 73.3 MB，可复用第一组。两个输出目录须为新目录。

~~~bash
python3 -m pip install numpy==2.3.5 matplotlib==3.10.8
python3 -I evidence/audit.py fetch inputs
python3 -I evidence/audit.py run inputs --out check-bna
python3 -I evidence/audit.py fetch inputs --full
python3 -I evidence/audit.py run inputs --full --plots --out check-all
~~~

`fetch` 只下载并核对字节数和 SHA-256。`run` 只用本地文件，会调用经校验的原评分器。`--plots` 保留工作表的 `-p` 选项，核对全部归档数值字段，图只写入临时目录。对照 `check-all` 和附件中的数值，不要求浮点末位逐字节相同。

| 拟公开附件 | 来源、用途和拟授权 |
| --- | --- |
| [inputs.csv](evidence/inputs.csv) | 自编索引，列原始链接、用途、长度和摘要。原创编排按 CC BY 4.0。 |
| [audit.py](evidence/audit.py) | 自写下载与复算程序，含原命令对照、最小样例和逐门槛枚举。按 MITNC-1.0。 |
| [spans.py](evidence/spans.py) | 自写段尾重放程序。只解析指定日志的数值和基本容器，不反序列化执行对象。按 MITNC-1.0。 |
| [tails.csv](evidence/tails.csv) | 自算 10 条区间、题号定位和门槛判断。末列 1 表示保留候选。原创编排按 CC BY 4.0。 |
| [results.json](evidence/results.json) | 本次实测及对照汇总，`mini` 为模拟，`counterfactual` 为假设改法。原创结果编排按 CC BY 4.0。 |

正文及原创代码拟按[仓库许可](../../LICENSE)提供，原创数据按[数据许可](../../DATA-LICENSE.md)。第三方材料保留原权利，SQuAD 数据遵循 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。不附论文、整段题文、预测文件、第三方源码或权重。所有实验共享作者归档，不算不同团队的独立印证。OpenAI Codex（GPT-6）完成检索、推导、代码追踪、实跑、起草及互动自查。投稿人本人核对、利益关系及授权以 PR 中的实际声明为准。
