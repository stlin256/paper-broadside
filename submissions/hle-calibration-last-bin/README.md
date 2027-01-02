# [新主张] arXiv:2501.14249 · HLE 校准误差漏算最高置信度分箱

## 一句话标题

HLE 校准误差漏掉最高置信度分箱，100 条错答可算成 0

## 一分钟读懂

HLE 通过让模型自报置信度并计算置信度与实际正确率的差距来评估校准。官方脚本把样本按置信度排序后每 100 条分箱，却只循环到倒数第二个箱，最后 100 条最高置信度样本不计入。构造 2,500 条合成数据实测：前 2,400 条置信度 0 且全错、最后 100 条置信度 90% 且全错，官方函数返回 0，补上末箱为 18%。这是函数实测，不是重跑 HLE 成绩；论文原始预测未公开。

## 原说法

论文 §4.2 说让模型自报 0–100% 置信度，采用 Hendrycks 等人的 RMS 校准误差实现；表 1 报告各模型 Calibration Error（如 GPT-4o 89、o1 83），表 2 为纯文本子集。代码第 151 行把 `calib_err(..., p='2', beta=100)` 乘 100 后打印。

## 动手核对

运行 audit.py 或看提交 22ed3074… 的 hle_eval/run_judge_results.py 第 96–127 行。看第 102–107 行：`bins` 末箱延伸到 `len(confidence)`，循环却写 `range(len(bins) - 1)`。设 2,500 条：前 2,400 条置信度 0、正确 0，最后 100 条置信度 0.9、正确 0；猜原函数输出？

## 核对结果

实测原 `calib_err` 返回 0.0；把循环改为遍历全部箱后返回 0.18（18%），与手算 `sqrt(100/2500×0.9²)=0.18` 一致。正常对照：全部校准良好时两者均为 0；中段第 11 箱出错时两者均为 0.18。n=2,158 的末箱 158 条全错同样被跳过，原函数 0、补全后约 0.244。

## 证据边界

只实测固定提交的 `calib_err` 纯函数，未取得论文各模型的逐题预测或置信度，不能换算表 1/表 2 的具体校准误差变化，也不能推断“高于 70%”的结论是否改变。原始 Hendrycks 工具也有同样的循环；HLE 自述沿用该实现。若最高置信度箱恰好校准良好，跳过它对数值影响很小。

## 来源定位

https://arxiv.org/abs/2501.14249v12 第 8 页 §4.2、第 9 页表 1；代码 https://github.com/centerforaisafety/hle/blob/22ed3074b1e7b134bcbc09028d0ba320839b0655/hle_eval/run_judge_results.py#L96-L127 第 96–127 行 `calib_err`，第 151 行调用

## 调查记录

### 核查对象与固定版本

- 论文：Humanity's Last Exam，arXiv:2501.14249v12（2026-10-19），摘要（PDF 第 4 页）称各模型 RMS 校准误差“above 70%”，§4.2（PDF 第 8 页）Calibration Error 段与表 1（PDF 第 9 页）；论文称模型自报 0–100% 置信度，RMS 校准误差实现来自 Hendrycks et al. [24]，评测设置来自 Wei et al. [56]。
- 版本校正（2027-01-03）：此前稿误将引文和表值标成 v1；核对 v1 原文，表 1 的 Calibration Error 为 GPT-4o 92.5、o1 93.4，§4.2 引文编号为 Wei et al. [54] 与 Hendrycks et al. [23]，且无“above 70%”。现统一为实际核对且包含所引数字与措辞的 v12（GPT-4o 89、o1 83）。
- 代码：centerforaisafety/hle 提交 `22ed3074b1e7b134bcbc09028d0ba320839b0655`（2026-09-23），`hle_eval/run_judge_results.py` 的 SHA-256 为 `a796e74d6e58beab3bd88f46182f599443a102308b2d1c7e0b4b22f578468446`。本次下载该固定提交的 raw 文件并校验哈希，入口脚本见附件。
- 上游来源：`hle_eval/run_judge_results.py` 第 96 行注明 `calib_err` 来自 `hendrycks/outlier-exposure` 的 `utils/calibration_tools.py`（检查时仓库 HEAD `e6ede98a5474a0620d9befa50b38eaf584df4401`，同名函数也写 `for i in range(len(bins) - 1)`）。因此这是沿用工具中的分箱循环问题，不是 HLE 独有算法；HLE 报告使用的是它。

### 代码路径与最小实测

1. `run_judge_results.py` 第 97–127 行 `calib_err(confidence, correct, p='2', beta=100)`：先按 `confidence` 升序排序（第 99–101 行），再以每 100 条构造位置分箱（第 102 行）；第 103 行把最后一箱右端延到 `len(confidence)`；第 107 行循环却是 `for i in range(len(bins) - 1)`，所以索引最后一箱从未被累加。第 113 行计算箱内 `|平均置信度 - 平均正确率|`，第 115–116 行按箱样本占比平方加权，第 124–125 行开方得到 RMS 误差。
2. `dump_metrics` 第 140–141 行把 `confidence` 除以 100、`correct` 转为数组；第 151 行调用 `100 * round(calib_err(confidence, correct, p='2', beta=100), 2)` 并打印为 Calibration Error。也就是说，被漏掉的最后一箱不会进入论文/README 中显示的该指标。
3. 运行附件 `audit.py`：脚本下载固定提交并校验 SHA-256，用 AST 从原文件原样抽取 `calib_err` 并执行；另有与它完全相同的 `full_calib_err`，唯一差别是循环写 `range(len(bins))`（包含最后一箱）。所有输入均为合成数组，没有调用模型 API。
4. 合成实测（均 `p='2', beta=100`，数值为函数返回值，括号内为百分比）：

| 合成场景 | 原函数 | 包含末箱的对照 | 手算/说明 |
| --- | ---: | ---: | --- |
| 2,500 条：前 2,400 条置信度 0、正确 0；最后 100 条置信度 0.9、正确 0 | 0.0 | 0.180 | 末箱差 0.9，权重 100/2500，sqrt(0.04×0.81)=0.18 |
| 2,500 条：前 2,400 条置信度 0、正确 0；最后 100 条置信度 1、正确 1 | 0.0 | 0.0 | 正常对照：全部箱校准良好 |
| 2,500 条：第 1001–1100 条置信度 0.9、正确 0，其余为置信度 0/1 且正确的完美箱 | 0.180 | 0.180 | 中段第 11 箱被计入，说明问题集中在末箱 |
| 2,158 条：前 2,000 条置信度 0、正确 0；最后 158 条置信度 0.9、正确 0 | 0.0 | 0.243526 | 非 100 整数倍时，第 103 行把末箱延到 158 条，仍整体漏掉 |

5. 上述四组数值与断言写入 `audit.py`，本次运行通过。第 102–103、107、151 行同时做原文行内容断言，防止固定版本变化。手算与代码一致；正常对照未出现误报。

### 反证、替代解释与未做项

- 最强替代解释：论文作者可能只在观测到末箱对整体校准误差影响很小时使用该函数；或者末箱样本数少（n=2500 时 100 条，占 4%），对高误差读数影响有限。该解释不改变第 107 行漏掉一箱的事实，但意味着不能仅凭本稿推断论文具体表值被改变了多少。
- 另一个解释：Hendrycks 原始实现同样跳过末箱，可能被视为“沿用已发表实现”的口径选择；但第 103 行特意将末箱延长到 `len(confidence)`，随后又跳过它，且中段箱正常计入，代码行为更像边界错误而非明确说明的排除规则。即使视为口径，论文没有说明忽略最高置信度 100 条，读者按标准 RMS 校准误差复算仍会遇到差异。
- 反向检查：中段箱测试说明函数不是整体失效；完美校准测试返回 0 说明没有凭空制造误差；`p='1'` 分支同样受该循环边界影响（本稿只实测 p='2' 的论文调用）。未发现仓库中对 `calib_err` 的修正说明或测试。
- 未做：没有下载 HLE 逐题预测或调用裁判/模型 API，没有重算表 1、表 2 的任何模型 Calibration Error，也没有估计其数值变化方向；未评估 accuracy 或校准结论“高于 70%”是否仍成立。没有修改上游代码或联系作者/维护者。
- 公开查询：在 paper-broadside 的 `data/cases`、`submissions` 与开放 PR 标题/正文中检索 Humanity's Last Exam、2501.14249、lastexam、calib_err、calibration error，未命中重复投稿；HLE 仓库 issue 搜索 calib_err/calibration 无公开结果。

### 附件与许可

- [audit.py](evidence/audit.py)：本次编写并实际运行的复核脚本，固定提交、校验哈希、AST 抽取原 `calib_err`，对比包含末箱的版本并断言四组合成结果；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。运行依赖 Python 3 与 NumPy。
- [interaction-record.md](evidence/interaction-record.md)：本地 GenUI 卡片切换与复制证据卡的实际记录；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- [copied-evidence-card.txt](evidence/copied-evidence-card.txt)：本地预览卡复制出的独立分享文案；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- 第三方材料（论文、HLE 代码、Hendrycks 工具）未打包，只引用固定版本的必要短摘抄与原链接，保留原权利。

### AI 参与与利益关系

本稿由 AI 助手（豆包工作模式 / Doubao Work）检索论文和仓库、定位代码、编写并运行 `audit.py`、操作本地浏览器互动卡并起草全文；使用工具包括 GitHub CLI、Python 3 + NumPy、Node/Astro 本地预览与 Chromium。AI 不是论文作者或评测项目成员，未联系论文作者或维护者，无利益关系。操作者已在会话中回复“全部确认”，确认已亲自核对正文、2 条证据摘抄、3 件附件、互动步骤和分享卡，确认无其他利益关系，并同意原创代码和文档按 MITNC-1.0 授权、原创数据按 CC BY 4.0 授权；第三方材料遵守原许可。确认记录及对应提交 SHA 见 PR 正文。

## 证据摘抄

### 差异 · 代码
来源 https://github.com/centerforaisafety/hle/blob/22ed3074b1e7b134bcbc09028d0ba320839b0655/hle_eval/run_judge_results.py#L102-L107
定位 提交 22ed3074… 的 hle_eval/run_judge_results.py 第 102–107 行，calib_err
批注 bins 已把末箱延长到样本总数，循环却少遍历一箱，最高置信度箱不参与 cerr
~~~
bins = [[i * beta, (i + 1) * beta] for i in range(len(confidence) // beta)]
bins[-1] = [bins[-1][0], len(confidence)]
...
total_examples = len(confidence)
for i in ⟦range(len(bins) - 1)⟧:
~~~

### 原文 · 文本
来源 https://arxiv.org/abs/2501.14249v12
定位 v12 第 8 页 §4.2 Calibration Error 段
批注 论文说明自报置信度评分，并明确 RMS 校准误差实现沿用 Hendrycks 等人的工具
~~~
To measure calibration, we prompt models to provide both an answer and their confidence from 0% to 100% (Section C.1.1), employing the setup from Wei et al. [56]. ⟦The implementation of our RMS calibration error is from Hendrycks et al. [24].⟧
~~~
