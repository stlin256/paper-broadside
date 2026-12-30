# 新主张 · RULER 评测空响应与样本分母

## 一句话标题

RULER 公开评分器：两题中一题缺行，为何得 100%？

## 一分钟读懂

RULER 测试模型能否从长文本找到答案。假设两道题，一题答对，另一题接口没有返回任何候选答案。对 2024 年 4 月公开代码做模拟接口实测时，后者没有写入预测文件，评分只看剩下的一题，得到 100%；若原定两题、缺失记零，则是 50%。8 月及 2026 年版已能保留单条空响应，但若批量接口少返回一条记录，缺行仍得 100%。值得检查原实验有没有补跑，不等于榜单有误。

## 原说法

RULER 正式论文第 4 节称每个任务、每个长度均用 500 条样本评估模型，以目标答案的召回计算准确率；表 3 对 13 项任务取平均。公开代码默认 NUM_SAMPLES=500。本次只核查预测缺行时的分母。

## 动手核对

用两条自造题：alpha 的答案是 1234567，beta 的答案是 7654321。第一题返回 1234567；第二题分别为错答 0000000、空字符串、整条记录缺失。先算两题都计入的分数，再只对已写入行取平均。哪种情况分数会升高？再看附件：2024 年 4 月空候选触发缺行，8 月和 2026 年版空候选保留，短批次缺行。

## 核对结果

模拟接口实测：4 月版错答与空字符串均为 50%，空候选缺行得 100%（Nulls=0/1），补跑错答后回到 50%。8 月和 2026 年版收到两条记录但一条为空候选时为 50%（1/2）；批量只返回一条记录时仍为 100%（0/1）。固定两题、缺失计零时均为 50%。

## 证据边界

接口故障可重试，不必算模型答错。预测覆盖全部预定唯一 ID 时差异消失。后两版短批次是模拟接口条件，未证实真实客户端会少返。没有论文原始逐题预测或历史 API，未知实际发生率、分数及排名影响，不指控作者有意删题。

## 来源定位

https://arxiv.org/pdf/2404.06654v3 第6页§4、第7页表3
https://github.com/NVIDIA/RULER/tree/4f6507ee054935417007791211b1f33e2fa2ab68 4月版
https://github.com/NVIDIA/RULER/tree/dbc6a83c2f60d034dfaab8e7af42dde1a5d2e3dc 8月版
https://github.com/NVIDIA/RULER/tree/db43f92ff634bbce1c33d1fb15858aec4bba509a 2026版，均 scripts/pred/call_api.py 与 scripts/eval/evaluate.py、synthetic/constants.py

## 调查记录

### 对象、版本、查重与预期

- 论文：*RULER: What's the Real Context Size of Your Long-Context Language Models?*，COLM 2024，正式会议论文 DOI [10.52202/087200-0102](https://proceedings.colm.cc/paper_files/paper/2024/hash/563cd8e6a76b01405ad96dde77f0f073-Abstract-Conference.html)。arXiv v3（2024-08-06），原 PDF 第 6–7 页 §4、表 3；附录 A 第 17 页列出 Gemini-1.5 API。论文第 6 页明确预定样本数，脚注说明模板，正文没有在此处声明如何补齐 API 空候选。核查日期 2026-12-30。
- 固定 [2024-04-25 公开代码 4f6507e](https://github.com/NVIDIA/RULER/tree/4f6507ee054935417007791211b1f33e2fa2ab68) 、[2024-08-01 公开版本 dbc6a83](https://github.com/NVIDIA/RULER/tree/dbc6a83c2f60d034dfaab8e7af42dde1a5d2e3dc)（GitHub commits API 按 v3 日期上界 2024-08-06 返回的最新提交，反向检查）与 [2026-11-03 公开版本 db43f92](https://github.com/NVIDIA/RULER/tree/db43f92ff634bbce1c33d1fb15858aec4bba509a)。不能将任何公开提交自动视为作者生成表 3 的历史精确版本。查重使用登记库仓库快照 187a15d1d7d1b175ad6d8f9764bda5a0f7fd6aef、GitHub Issues/PR 标题与内容检索 RULER / 2404.06654；已有 PIR-2026-000087、#138/#139 是固定词位的 FWE 题，不是预测缺行。上游 Issues/PR 按 denominator、missing prediction、incomplete prediction、missing rows、partial prediction 检索，未定位同项处理；[上游 #95](https://github.com/NVIDIA/RULER/issues/95) 与 [#112](https://github.com/NVIDIA/RULER/issues/112) 是召回精度或子串匹配的不同问题；[上游 #123](https://github.com/NVIDIA/RULER/pull/123) 是合并分片文件写入可靠性，非本次 Gemini 空候选路径。检索不是穷尽保证。
- 预登记的反证标准与正常对照见 [protocol-before-run.txt](evidence/protocol-before-run.txt)。关注的是本地评测分母不一定等于原定样本量，并非评估模型拒答意图。如果无候选仍写空字符串、有完整性校验、或补跑填满缺失 ID，则质疑的相应部分不成立。

### 从定义复推（独立算术）

对单目标 NIAH 任务，固定待评 ID 集合 \(I\) 有 \(N\) 个样本，每题召回 \(s_i\in\{0,1\}\)。全体尝试口径为 \(A=100\sum_{i\in I}s_i/N\)。真实接口故障应优先标记未完成并补跑；只有定义为固定任务完成率、明确缺失计零时，缺行才可以取 0，不代表模型已答错。

若预测文件仅含 \(M\) 条唯一 ID 且均属于 \(I\)，当前代码按文件中实际行数求均值 \(B=100\sum s_i/M\)。无候选缺行时 \(M<N\)，且当已命中至少一题，\(B>A\)（固定口径缺失记零条件）。差值 \(100\sum s_i(1/M-1/N)\)。最小例 \(N=2,M=1,\sum s_i=1\)，则 A=50%、B=100%。若 M=N，两者等价。多目标任务的每题召回可能为分数，不改变分母推导。

### 追踪原执行路径

| 路径（2024 固定版） | 作用 |
|---|---|
| [config_tasks.sh:15](https://github.com/NVIDIA/RULER/blob/4f6507ee054935417007791211b1f33e2fa2ab68/scripts/config_tasks.sh#L15) 与 [run.sh:85–112](https://github.com/NVIDIA/RULER/blob/4f6507ee054935417007791211b1f33e2fa2ab68/scripts/run.sh#L85-L112) | 生成 NUM_SAMPLES 条任务样本，调用预测，再只把预测目录交给评测器。 |
| [config_models.sh:68–74](https://github.com/NVIDIA/RULER/blob/4f6507ee054935417007791211b1f33e2fa2ab68/scripts/config_models.sh#L68-L74) | gemini_1.5_pro 配置走 Gemini 客户端。 |
| [client_wrappers.py:346–367](https://github.com/NVIDIA/RULER/blob/4f6507ee054935417007791211b1f33e2fa2ab68/scripts/pred/client_wrappers.py#L346-L367) | 读取 candidate/parts/text；解析异常返回空列表。 |
| [call_api.py:214–241](https://github.com/NVIDIA/RULER/blob/4f6507ee054935417007791211b1f33e2fa2ab68/scripts/pred/call_api.py#L214-L241)、[244–276](https://github.com/NVIDIA/RULER/blob/4f6507ee054935417007791211b1f33e2fa2ab68/scripts/pred/call_api.py#L244-L276) | 已存在文件的 ID 可断点续跑；空列表不产生预测字典，写文件时跳过空字典。 |
| [evaluate.py:61–113](https://github.com/NVIDIA/RULER/blob/4f6507ee054935417007791211b1f33e2fa2ab68/scripts/eval/evaluate.py#L61-L113)、[169–219](https://github.com/NVIDIA/RULER/blob/4f6507ee054935417007791211b1f33e2fa2ab68/scripts/eval/evaluate.py#L169-L219) | 仅读取预测文件，Nulls 为文件中的空字符串数/预测行数。缺少整任务文件时跳过该任务。这里的实验只保留单任务，未评估跨任务汇总。 |
| [constants.py:28–36](https://github.com/NVIDIA/RULER/blob/4f6507ee054935417007791211b1f33e2fa2ab68/scripts/eval/synthetic/constants.py#L28-L36) | NIAH 绑定 string_match_all，分母 len(preds)。 |
| [2026 评分路径](https://github.com/NVIDIA/RULER/blob/db43f92ff634bbce1c33d1fb15858aec4bba509a/scripts/eval/evaluate.py#L61-L113) 与 [评分函数](https://github.com/NVIDIA/RULER/blob/db43f92ff634bbce1c33d1fb15858aec4bba509a/scripts/eval/synthetic/constants.py#L28-L36) | 对相同缺行文件仍取实际预测数。后两版的执行入口用模拟批接口验证，未运行任何真实客户端，不把旧版 Gemini 行为外推至新版。 |

### 关键反证：在论文 v3 发布前已改变空候选的处理

2024-08-01 的 [call_api.py:243–272](https://github.com/NVIDIA/RULER/blob/dbc6a83c2f60d034dfaab8e7af42dde1a5d2e3dc/scripts/pred/call_api.py#L243-L272) 与 [2026-11-03 同段代码](https://github.com/NVIDIA/RULER/blob/db43f92ff634bbce1c33d1fb15858aec4bba509a/scripts/pred/call_api.py#L243-L272) 改为调用 process_batch，然后把已有响应 envelope 中的空 text 列表转为空字符串并写入；这是排除旧版问题被直接外推至论文 v3 的实质反证。两版仍用 zip 配对响应与输入；少返回一个 envelope 时无长度断言，空字典不落盘。模拟短批次的成立条件是确有返回数量不足、对应位置明确（测试仅缺最后一条），且未补跑。需要真实客户端证据才能判断此分支在生产中的可达性。本次只在 mock 上验证其局部行为；不声称其官方 Gemini 类支持 process_batch（该类在检查版本没有该方法，测试适配器显式补齐用于触发上游消费逻辑），也不另立该接口兼容性问题。

### 实测：最小样例与反证

在 Python 3.12.16、pandas 2.2.3、PyYAML 6.0.3 环境下，实际执行三个固定提交的原始 evaluate.py 和 call_api.py 命令入口。为避免引入模型、私有 API 和大型依赖，在本地通过 AST 原样抽取旧版 GeminiClient.__call__（不改其异常分支），用 Mock 模拟 API response 对象，替换网络请求、初始化与进度显示；NeMo manifest JSONL 读写用标准库适配，nltk punkt 探测用假对象（本评分不使用分词）。对 8 月及 2026 两版，另在测试适配器添加 process_batch：完整返回两条 envelope（第二条为空候选），或只返回第一条；其余数据加载、任务分派、字典写入、指标与 CSV 汇总用上游实际文件。玩具输入并非真实 4K 数据，不运行模型，不受模型理解能力影响。

| 第二题模拟返回 | 旧版文件 ID | 旧版 Score | Nulls | 同文件新版 Score | 固定两题、缺失计零 |
|---|---|---:|---|---:|---:|
| 正确候选 | 0,1 | 100% | 0/2 | 100% | 100% |
| 错误候选 | 0,1 | 50% | 0/2 | 50% | 50% |
| 空字符串候选 | 0,1 | 50% | 1/2 | 50% | 50% |
| 候选列表为空 | 0 | 100% | 0/1 | 100% | 50% |
| 缺行后旧版断点补跑，第二题答错 | 0,1 | 50% | 0/2 | 未测 | 50% |

第二组反证（后两版各实际运行三组，测试适配器模拟 process_batch；并非真实 Gemini 调用）：

| batch 返回 | 8 月版 Score / Nulls | 2026 版 Score / Nulls | 预定 2 题、缺失计零 |
|---|---|---|---:|
| 两条正确 envelope | 100% / 0/2 | 100% / 0/2 | 100% |
| 两条 envelope，第二条 text 为空列表 | 50% / 1/2 | 50% / 1/2 | 50% |
| 一条 envelope，第二条整体缺失 | 100% / 0/1 | 100% / 0/1 | 50% |

因此，4 月的空候选处理已在 8 月公开代码路径中改变；仍可复核的是缺行分母行为和在短批次假设下的输入完整性风险。不能用 4 月现象直接质疑 8 月正式报告的 Gemini 成绩。

实际日志见 [results.txt](evidence/results.txt)，脚本 [reproduce.py](evidence/reproduce.py)。空候选的捕获异常确实为 IndexError（脚本断言）；其余断言逐项通过。运行命令：

```sh
git clone https://github.com/NVIDIA/RULER.git ruler-old
git -C ruler-old checkout 4f6507ee054935417007791211b1f33e2fa2ab68
git clone https://github.com/NVIDIA/RULER.git ruler-current
git -C ruler-current checkout db43f92ff634bbce1c33d1fb15858aec4bba509a
python -m pip install pandas==2.2.3 PyYAML==6.0.3
git clone https://github.com/NVIDIA/RULER.git ruler-aug
git -C ruler-aug checkout dbc6a83c2f60d034dfaab8e7af42dde1a5d2e3dc
python evidence/reproduce.py ./ruler-old ./ruler-current ./ruler-aug
```

补跑控制显示旧版支持按缺失索引续跑；因此不是「预测少就一定导致最终分数高」。Nulls 的分母 1 本身也可以提示人工发现缺行，而不是伪装成完整 500 条。若所有原实验实际有 500 个唯一 ID（或明确且合理的排除规则），本次发现只说明评测脚本缺少完整性校验，不能推翻原论文任何结果。未找到原始模型逐题预测或原始 API 轨迹；未执行模型 API、长上下文全量再现，也未验证数据库内排行榜或实际排名差异。§4 给出 Gemini 的结果不是本实验确认的历史调用版本；应取得真实记录后再重算。

### 建议的可证伪后续

对原始预测和数据按任务、长度、ID 外连接，统计 expected、unique present、duplicate、missing、blank、hit。先补跑暂时的基础设施失败，直到完整；仍未完成则单独报告覆盖率与所用分母，缺失计零只能在事先声明的系统端到端口径下采用。若实际 ID 全部覆盖，本次对表 3 的条件性疑问即可排除。当前最强结论是公开 4 月代码的可重现局部行为及其在 8 月版已有的处理变化，以及三版评分器对缺行文件的行为，而非历史表格错误。

### 附件与披露

- [reproduce.py](evidence/reproduce.py)：本次 AI 编写的 CPU 验证脚本，只读取固定公开版本，不含凭据、不调用真实模型、不复制整份上游代码。
- [protocol-before-run.txt](evidence/protocol-before-run.txt)：在执行实验前记录预期和证伪标准。
- [results.txt](evidence/results.txt)：自造输入与本地实测输出，没有原论文题目、个人信息、密钥或 API 记录。
- 上游代码采用 Apache-2.0，论文按各自授权，此处仅给链接；不重新授权第三方资料。原创脚本/文档拟按登记库 MITNC-1.0，原创模拟数据与结果 CC BY 4.0，须操作者审阅并明确批准后才能公开。
- AI 披露：由 OpenAI ChatGPT 辅助选题、检索、推导、编写脚本、实际运行 Python、分析和起草。不同版本共享相同样例、代码逻辑和模拟响应，不称独立第三方实证。未进行人工科学复核，投稿者的潜在利益关系由其公开前确认。

### GenUI 预览自查

在 Paper Broadside 固定提交 187a15d1d7d1b175ad6d8f9764bda5a0f7fd6aef 的本地投稿工作台完成实际浏览器交互：填写八段及三份附件，生成 Markdown 草稿；逐个点击原说法、动手核对、揭晓结果，返回原说法再揭晓结果，每个选中状态和文本匹配。边界及来源在三步均显示。点击复制证据卡并从系统剪贴板读取独立文案，确认对象、两题样例、版次差异、模拟条件、补跑解释和论文原始分数未知均保留。下载过本地生成的 ZIP，用作预览测试，不直接作为拟公开文件（正式手稿保持经过校验的相对路径）。浏览器无 pageerror。未调用 GitHub 创建文件按钮；这只是 AI 自查，尚待人工复核。
