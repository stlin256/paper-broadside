# 新主张 · https://proceedings.mlr.press/v306/shi26ah.html

## 一句话标题

τ-Knowledge 表 2 加上初稿两行 DeepSeek，五个均值都对上了

## 一分钟读懂

这项研究想知道，AI 客服能否边查银行手册，边办好挂失等模拟业务。比如客户说三张卡都丢了，冻结后又在外套里找到一张，客服得知道接下来该怎么办。让客服用终端命令自己查文件时，论文表 2 列了六种模型设置，平均成功率写着 19.20%。把六行相加除以六，得到 20.10%。再算入初稿中 DeepSeek-V3.2 开启和关闭推理的两行成绩，五列均值都与正式版表底一致。终端搜索在四种检索方法中仍排第一，但领先幅度不同。仅凭吻合还不能确定作者用了哪些行。

## 原说法

论文用 97 个模拟任务测试客服，看业务办完后系统记录是否正确。表 2 的 pass¹ 是单次成功率。Terminal 指用命令搜索文件，这列底部标着 19.20%。论文没写平均行的计算式。作者所在的 Sierra 在发布图中写明按六种配置取平均，标的是 20.1%。

## 动手核对

正式版表 2 的 Terminal 列为 25.52、11.60、24.74、22.42、15.72、20.62，单位都是百分比。先相加除以 6。再把初稿同名列末两行的 16.22 和 16.75 加进总和，改除以 8。后者舍入前是多少？两次各保留两位，和论文、发布图比较。再分别用六行均值和表底数字算领先幅度。第二名 Qwen 检索六行合计 105.93，表底写 17.11。

## 核对结果

六行合计 120.62，平均约 20.10%，与发布图一致。加入初稿两行后，153.59 ÷ 8 ＝ 19.19875，保留两位是 19.20%。从初稿八行中任选两行加入正式版，共 28 种配对。实算只有这对能同时对上五列平均数。按正式版六行等权算，第一名领先约 2.45 个百分点，按表底算是 2.09。

## 证据边界

只用初稿八行，终端均值是 15.72%。跨版本相加只是在检验一种解释。正式版也可能汇总了未列的实验，或各列所用样本不同。五组终端成绩能从日志复得，没找到 GPT-5.2 关闭推理时的终端日志。未取得生成平均行的脚本，不能断定作者混用了版本，也没重做显著性检验。

## 来源定位

https://proceedings.mlr.press/v306/shi26ah.html ICML 2026 第 4 页挂失例、第 7 页表 2、第 27 页表 11 · https://openreview.net/forum?id=XHZK5abtw2 第 4282 号 Originally Submitted PDF 第 6 页表 2 末两行 · https://sierra.ai/blog/bench-advancing-agent-benchmarking-to-knowledge-and-voice 2026-03-18 银行业务双图右半 · https://github.com/sierra-research/tau2-bench/tree/v1.0.0 公开版 web/leaderboard/public/submissions

## 调查记录

### 同一行数字，三种来源

核查 Quan Shi 等人的 [τ-Knowledge: Evaluating Conversational Agents over Unstructured Knowledge](https://proceedings.mlr.press/v306/shi26ah.html)，ICML 2026，PMLR 306，第 112443–112471 页。以下页码按 PDF。2026-12-31（UTC）按题名、τ-Knowledge、banking_knowledge、shi26ah 和 [arXiv 2603.04370v1](https://doi.org/10.48550/arXiv.2603.04370) 查过登记库、主分支和 PR，未见同一问题。预印本有 DOI，会议记录页未列另一 DOI。

- [正式版](https://raw.githubusercontent.com/mlresearch/v306/c6b3bc5c0e527ca68c38d2d69d5e4ca89f67b8b4/assets/shi26ah/shi26ah.pdf#page=7)第 3–4 页介绍模拟银行和对话规则。导读改述第 4 页跨栏的挂失例。第 6 页 §5 定义成功率，第 7 页表 2 列六行设置和一个平均行。GPT-5.2 有高推理和关闭推理两行。Gold 直接给所需资料，另外四列要求自行检索。三种对照检索分别用两种语义匹配模型和一种关键词算法 BM25。
- [3 月 4 日预印本](https://arxiv.org/pdf/2603.04370v1#page=7)第 7 页表 2 和[公开源文件](https://arxiv.org/src/2603.04370v1)中 `main.tex` 第 309–346 行的 35 个成功率数值与正式版一致。该处直接写了数字。Sierra [3 月 18 日文章](https://sierra.ai/blog/bench-advancing-agent-benchmarking-to-knowledge-and-voice)中讲银行业务的第一组双图，右图注明平均范围为六种配置。本次读取的是柱旁标注的数字。
- [OpenReview 公开页](https://openreview.net/forum?id=XHZK5abtw2)的 [Originally Submitted PDF](https://openreview.net/attachment?id=XHZK5abtw2&name=originally_submitted_PDF#page=6) 是初投稿，**与 arXiv v1 不同**。初稿第 6 页表 2 有八行，没有平均行。最后两行是 DeepSeek-V3.2 开启推理和不推理。第 26 页表 10 也有这两行的十个单次分数，第一档在附表称 High。初稿把 Gold 放在最后，正式版放在最前，复算按列名对齐。

### 六行复算与跨版本对照

只判断一个问题，表 2 的平均行能否由所列六行复得。设某列的六个百分数是 x₁ 到 x₆，等权平均为 M₆ ＝ Σxᵢ / 6。取初稿中另两行的同列数值 a、b，检验 M₈ ＝ (Σxᵢ + a + b) / 8。后一个算式检验的是一种假设。前六行仍然使用正式版数值。

| 列名简写 | 正式版六行均值 | Sierra 图 | 初稿两行 a、b | 跨版本八行均值 | 论文 Average |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gold | 31.91500 | 未画 | 34.02、31.96 | 32.18375 | 32.18 |
| text-emb-3-large | 16.49667 | 16.5 | 19.33、16.75 | 16.88250 | 16.88 |
| Qwen3-emb-8b | 17.65500 | 17.7 | 15.21、15.72 | 17.10750 | 17.11 |
| BM25 | 16.79500 | 16.8 | 16.75、18.81 | 17.04125 | 17.04 |
| Terminal | 20.10333 | 20.1 | 16.22、16.75 | 19.19875 | 19.20 |

数值均为百分比。六行直接相加除以 6，四种检索的均值都和发布图的一位小数吻合。图中未列 Gold，也未附制作图表的逐次记录。表底五列都和六行均值不同。按表内显示值，Terminal 相对第二名 Qwen 检索的优势为 19.20 − 17.11 ＝ 2.09 个百分点。六行等权时，先求差再舍入，(120.62 − 105.93) / 6 ≈ 2.45 个百分点。四种检索的次序不变。没有把直接给材料的 Gold 列算进检索排名。

**发现顺序。** 读正式版后，先写下单次及多次成功率公式、等权预期和能推翻它的条件，才查看评分源码和逐次得分。原先把发布版里另外两个模型文件当作八行假设的候选，实际检索方式不同，予以排除。之后才读到初稿的 DeepSeek 两行。配对试验是事后分析，不能把 1/28 当作概率或显著性。

### 尝试推翻这个解释

1. **舍入能否解释？** 每格按最接近的百分数保留两位小数时，误差不超过 0.005 个百分点。六行均值和印刷平均行各留这个余量，两边最多相差 0.010。最小的一列差 0.245，五列都超出。已回看正式版、初稿和预印本的表头及附表，并按列名核对了提取值。
2. **可能改了权重吗？** 把 GPT-5.2 两档先平均再与另外四个模型等权，Terminal 得 20.412%。若把正式版表 13 的 GPT-4.1、GPT-4o 加进去，得 16.9525%。同一列单独换权重可以得到 19.20%，但六行用同一套非负权重且权重和为 1，无法同时复得五列。一个可验的办法是按上表顺序给五列乘以 1、−6、4、1、1 后相加。这个辅助算式在六行上依次为 40.99、36.84、50.77、38.87、36.85、38.40，在 Average 行却只有 35.58。先按行加权再套算式，等于先套算式再按行加权，结果应不低于最小值。系数绝对值之和为 13，每边最多受舍入影响 0.065，两个区间仍不相交。不同列各自换权重则不受此约束。
3. **是否直接沿用初稿平均？** 初稿和正式版前六行同位置的 30 格里有 29 格数值改变。初稿 Terminal 八行之和为 125.76，均值 15.72%。固定正式版六行，再把初稿八行中任意两行按同一配对加到五列，共 28 种组合。按两位小数逐列比，只有初稿末两行同时吻合，其余每对最多吻合一列。即使两边都给半个末位的误差，也只有这一对能让五列全部相容。这个结论只限这 28 对。
4. **作者是否说明过？** 阅读 OpenReview 页面显示的 12 条回复。[4 月 6 日作者答复](https://openreview.net/forum?id=XHZK5abtw2&noteId=6xcPhXwcUz)在 Models 段称评测覆盖 10 种模型与推理设置，列举时包含两档 DeepSeek-V3.2，还提到修订时加入 GPT-4.1 和 GPT-4o。这是对实验覆盖面的说明，不能当作正式版表 2 按八行汇总的确认。原补充材料链接的[匿名仓库](https://anonymous.4open.science/r/tau3-knowledge-private-4AC5)已显示过期。未找到生成平均行的脚本或针对本行的勘误，不能据此认定作者实际使用了跨版本数据。

### 从任务到一行分数

**独立推导。** 论文的 pass^k 要求抽到的 k 次尝试全部成功。某任务有 n 次有效模拟，其中 s 次成功。从全部 C(n,k) 种不重复组合中，有 C(s,k) 种全成功。这里 C 是组合数。按任务等权，第 k 项的百分制估计为

~~~text
pass^k ＝ 100 / 任务数 × Σ任务 [ C(s,k) / C(n,k) ]
~~~

k＝1 时每题贡献 s/n。若 97 题各有四次有效模拟，一行的百分数就等于成功次数除以 388 再乘 100。发布记录中的奖励直接取 0 或 1，本次不重新裁决对话。

**静态追踪与实跑范围。** 论文首页链接的 `dev/tau3` 与 [v1.0.0](https://github.com/sierra-research/tau2-bench/tree/17e07b1da2bbc0cadfddeea36412686e0604127b) 在核查时指向同一提交，日期 2026-03-18。

- [计算入口](https://github.com/sierra-research/tau2-bench/blob/17e07b1da2bbc0cadfddeea36412686e0604127b/src/tau2/metrics/agent_metrics.py#L493-L502)接收 `--results`。[Results.load 和 to_df](https://github.com/sierra-research/tau2-bench/blob/17e07b1da2bbc0cadfddeea36412686e0604127b/src/tau2/data_model/simulation.py#L1342-L1434)按模拟记录读出任务号、试次、结束原因和奖励。
- [agent_metrics.py](https://github.com/sierra-research/tau2-bench/blob/17e07b1da2bbc0cadfddeea36412686e0604127b/src/tau2/metrics/agent_metrics.py#L113-L191) 第 12–16、113–191、202–244 行判定距 1 不超过 10⁻⁶ 的奖励为成功，排除基础设施错误，按任务分组取组合数比，再按任务平均。达到步数上限的记录没有被排除。[榜单准备函数](https://github.com/sierra-research/tau2-bench/blob/17e07b1da2bbc0cadfddeea36412686e0604127b/src/tau2/scripts/leaderboard/prepare_submission.py#L176-L218)把单组结果乘 100。同一领域重复传入会报错，未找到它生成表 2 跨模型平均行的路径。
- **最小实测。** 用模型记录的结构自拟两个任务，各试四次，成功次数为 4、0。原函数给 pass¹ 和 pass⁴ 都是 50%。只加一项四次全败的任务，两项都变成 33.33%。回到两个任务，把同样的四次成功分成 2、2，pass¹ 仍是 50%，pass⁴ 变成 0。这里是合成得分，仅检验分母和“全成功”含义。

### 逐次记录能核到哪里

按固定版 [web/leaderboard/public/submissions](https://github.com/sierra-research/tau2-bench/tree/17e07b1da2bbc0cadfddeea36412686e0604127b/web/leaderboard/public/submissions) 中 Sierra 提交的八份银行日志逐份检查。只将内部字段 `info.retrieval_config = terminal_use` 的五份用于对照 Terminal。每份均有 97 个任务、每题四次，任务号与试次组合不重复，也没有被排除的基础设施错误。

| 正式版对应设置 | 公开记录成功数 / 388 | 重算 pass¹ | 原读取器需要补的工具消息编号数 |
| --- | ---: | ---: | ---: |
| GPT-5.2 High | 99 | 25.52% | 23,775 |
| Claude Opus 4.5 | 96 | 24.74% | 0 |
| Claude Sonnet 4.5 | 87 | 22.42% | 0 |
| Gemini 3 Pro | 61 | 15.72% | 13,677 |
| Gemini 3 Flash | 80 | 20.62% | 19,699 |

**实测。** 先用未经改动的 JSON 逐项枚举成功组合。再调用原版 `Results.load → compute_metrics` 和 `get_metrics`。两份 Claude 文件能直接读取。另三份原样加载会失败，[精简脚本](https://github.com/sierra-research/tau2-bench/blob/17e07b1da2bbc0cadfddeea36412686e0604127b/src/tau2/scripts/leaderboard/trim_trajectories.py#L27-L50)会去掉消息编号，而[读取类型](https://github.com/sierra-research/tau2-bench/blob/17e07b1da2bbc0cadfddeea36412686e0604127b/src/tau2/data_model/message.py#L554-L564)要求它。只给副本里缺编号的工具消息填入临时序号，逐条确认任务号、试次、结束原因、奖励均未改变。两种计算相差不到 10⁻⁸ 个百分点。五组 1,940 次模拟共成功 423 次，pass¹ 至 pass⁴ 共 20 格均按论文精度对上正式版表 11。

**第六行没有对应日志。** 同版 GPT-5.2 None 文件用 Qwen 检索，48/388 对的是 12.37%，不能替代 Terminal 的 11.60%。另外两份 GLM-5 和 Qwen3.5 日志使用 OpenAI 嵌入检索，也不能补入。若第六行同样有 388 次有效尝试，11.60% 只能对应 45 次成功。假设前五行用上述成功数，要让六组合计显示 19.20%，则第六行应为 447 − 423 ＝ 24 次。**45 和 24 都是条件推算，未观察到第六行原始次数。** 初稿 DeepSeek 开启推理的 16.22% 也不能由 388 次二元结果按该精度直接得到，跨版本检验只对印出的百分数做算术平均。

**反证与限制。** 公开日志不等于已经确认的制表输入。两份 Claude 日志和发布版任务定义相比，只有编号 task_100 的用户提示不同，97 题的判分条件均相同，因而两份日志未通过完整任务一致性检查。日志里的版本标识未能在公开仓库解析。后来的 [GPT-5.2 None 重跑](https://github.com/sierra-research/tau2-bench/pull/334)仍使用 Qwen 检索。[v1.0.1](https://github.com/sierra-research/tau2-bench/releases/tag/v1.0.1)明确改变银行评分，未混用新版数据。没有重新调用模型、执行日志内的命令、改判任务或重算显著性。若能提供平均行实际用的模型清单、权重、未舍入分数和制表脚本，就能区分是否保留了额外实验、采用了别的汇总方式或存在版本差异。现有材料不支持对作者意图或单个模型成绩作进一步推断。

### 复核与附件

从本稿目录运行。首条命令只需 Python 3.12 标准库，离线复算两张表的均值、28 种配对、舍入范围及加权检验。第二条可用 OpenReview 原投稿 PDF 校对初稿 40 格和附表 10 格，需 Poppler 的 pdftotext。网页若要求验证，请从论坛的 Originally Submitted PDF 正常下载，保存为 `submitted.pdf`。

~~~bash
python3 -I evidence/audit.py
python3 -I evidence/audit.py --original submitted.pdf
~~~

核对五组日志需要 curl 和约 396 MB 下载。加 `--all` 同时检查另外三组，`--papers` 校验会议版、预印本、源文件和 Sierra 图，全部约 510 MB。图中数值由 AI 对照原图标签转录，程序只查图片文件摘要。原始日志仅作为数据读取。

~~~bash
python3 -I evidence/audit.py fetch inputs --all --papers
python3 -I evidence/audit.py run inputs --all --papers --original submitted.pdf
~~~

若要运行上游评分器，另在独立环境安装依赖。此次用 macOS arm64、Python 3.12.11。上游包即使统计文字结果也会导入语音模块，编译 PyAudio 时需要 PortAudio 库和头文件。执行前应自行检查固定源码。运行下列最后一条可与附件完整输出比较。

~~~bash
git clone --depth 1 --sparse --filter=blob:none --branch v1.0.0 https://github.com/sierra-research/tau2-bench.git tau2-src
git -C tau2-src sparse-checkout set src/tau2 data/tau2/domains/banking_knowledge
python3.12 -m venv .venv
.venv/bin/python -m pip install -r evidence/runtime.txt
.venv/bin/python -I evidence/audit.py run inputs --all --papers --original submitted.pdf --code tau2-src
~~~

| 文件 | 来源、用途与拟公开范围 |
| --- | --- |
| [cells.csv](evidence/cells.csv) | 按统一列名整理两版表 2、正式版附表和 Sierra 图中的必要数值，供离线计算。 |
| [sources.csv](evidence/sources.csv) | 自编文件清单，含 22 个公开来源的链接、字节数和 SHA-256。manual 两项为论坛手动下载入口。 |
| [audit.py](evidence/audit.py) | 自写复算程序。下载与读取分开，核对 PDF、组合、平均数、舍入和逐任务成绩。 |
| [official.py](evidence/official.py) | 自写的可选上游调用程序，含格式检查、编号补位及合成对照。 |
| [runtime.txt](evidence/runtime.txt) | 本次实跑环境的包名和版本，仅供复核原评分器。 |
| [results.json](evidence/results.json) | 自算汇总。version_comparison 为跨版本检验，conditional_on_97_times_4 为推算，records 为日志复算，toy 为合成实验。 |

正文、原创代码和环境说明拟按 [MITNC-1.0](../../LICENSE) 提供，有权提供的原创数据编排按 [CC BY 4.0](../../DATA-LICENSE.md)。第三方材料依原许可，只附出处及必要数值。未附论文、原图、对话、联系方式、上游源码或模型权重。论文、图和记录有共同来源，不能算独立团队复现。OpenAI Codex（GPT-6）参与选题、核查、推导、编程、执行、撰写和互动自查。利益关系、本人核对与授权由投稿人另行确认。
