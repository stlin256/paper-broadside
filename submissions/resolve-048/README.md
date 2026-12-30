# MathVista 两组增强模型总分同为 33.2%，细分列与对方存档更吻合

原案问表 2 当时究竟使用哪个评分版本和参数。**本轮仍不能唯一识别历史程序，但已能排除“用公开评分器完整处理这些存档、只是漏开 `--rerun`”等解释。另发现，五个总分相同不足以将存档绑定到论文同名行：增强 Claude 与 ChatGPT CoT 的细分数值交叉对应。** 

## 与原案的区别及原始来源

[原案 PIR-2026-000048](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000048/)及 [PR #31](https://github.com/stlin256/paper-broadside/pull/31)已经报告：空提取选择题匹配最短选项、五组整数预测与直接 `int(x)` 兼容，以及改变计分规则后的排名。本稿不把这些已有结果当新发现。新增的是逐列绑定、跨模型反例、首次发布文件比对，以及评分与提取阶段的缓存排除证据。

以下版本用于交叉核对。

- 论文 *MathVista: Evaluating Mathematical Reasoning of Foundation Models in Visual Contexts*，[ICLR 正式版表 2，第 6 页](https://proceedings.iclr.cc/paper_files/paper/2024/file/663bce02a0050c4a11f1eb8a7f1429d3-Paper-Conference.pdf#page=6)。[arXiv v3 表 2，第 7 页](https://arxiv.org/pdf/2310.02255v3#page=7)。另外直接核对了 [v1 第 6 页](https://arxiv.org/pdf/2310.02255v1#page=6)和 [v2 第 7 页](https://arxiv.org/pdf/2310.02255v2#page=7)，五行印数和模型名称在四份 PDF 中一致，非 HTML 转换问题。PDF SHA-256 记录在附件元数据中，未附论文全文。
- 代码与存档：[首次公开提交 ed0d56de，2023-10-04](https://github.com/lupantech/MathVista/tree/ed0d56de2146e75ec9d389ffce6e8af05431e846)。[原案快照 827910f3，2024-01-17](https://github.com/lupantech/MathVista/tree/827910f3cad39653816236d6ff60dee29b8a2138)。
- 两份诊断存档：[零样本 GPT-4](https://github.com/lupantech/MathVista/blob/827910f3cad39653816236d6ff60dee29b8a2138/results/gpt4/output_gpt4.json)、[LLaVAR](https://github.com/lupantech/MathVista/blob/827910f3cad39653816236d6ff60dee29b8a2138/results/llavar/output_llavar.json)。

本轮读取 31 份模型结果及 2 份猜测基线，共 33,000 条记录。32,998 条具备完整提取、预测和判分字段，另 2 条缺字段单列，不补造预测。仅输出汇总和定位 PID，不附题面、逐题答案清单、模型回复或第三方源码。

## 总分一致，细分行却交叉对应

对五组增强存档，按保存的 `true_false` 重算全部 65 个表格数值：计数与各自 `scores_*.json` 全部一致，但只有 **45/65** 个数值按论文同名行舍入吻合。两组 CoT 的总分都是 33.2%，掩盖了细分对应问题。

| 行或存档文件 | ALL | FQA | GPS | GEO |
| --- | ---: | ---: | ---: | ---: |
| 论文：Claude-2 CoT | 33.2 | 26.0 | 31.7 | 33.0 |
| `claude/output_claude_2shot_solution_use_caption_ocr.json` | 33.2 | 27.5 | 29.3 | 31.0 |
| 论文：ChatGPT CoT | 33.2 | 27.5 | 29.3 | 31.0 |
| `chatgpt/output_chatgpt_2shot_solution_use_caption_ocr.json` | 33.2 | 26.0 | 31.7 | 33.1 |

[Claude 存档](https://github.com/lupantech/MathVista/blob/827910f3cad39653816236d6ff60dee29b8a2138/results/claude/output_claude_2shot_solution_use_caption_ocr.json)的 **13/13** 个数值与论文 ChatGPT 行吻合。[ChatGPT 存档](https://github.com/lupantech/MathVista/blob/827910f3cad39653816236d6ff60dee29b8a2138/results/chatgpt/output_chatgpt_2shot_solution_use_caption_ocr.json)的 **12/13** 个与论文 Claude 行吻合。剩余 GEO 为 79/239=33.0543933%，正常舍入为 33.1%，论文印 33.0%。其余三组增强行全部吻合。

这证明同名对应不完整，**不能确定是论文行名、文件名还是中间材料的关联有误**。因此本稿将模型身份写为“按存档路径命名”。不能仅凭反事实重评分把某个文件的第一名直接认定为某个真实模型的第一名。

上述五份 `output` 及五份 `scores` 从首次公开提交到原案快照全部逐字节相同，排除这段公开历史中后续更新这些文件导致错位的解释。四版论文也没有通过改这五行消除对应差异。

## 不同模型的整数预测不能统一为一个候选转换规则

在已有五组增强结果之外，比较全部可用保存预测，而不仅比较准确率：

- 29 份模型存档中的可比较记录与“整数直接 `int(x)`，失败记空”兼容。这包含五组增强结果。兼容不代表已查明其历史源代码。
- 零样本 GPT-4 与 LLaVAR 的保存预测则不兼容上述规则，却与“先 `float(x)` 再 `int` 截断”的完整归一化兼容。
- 零样本 GPT-4 的 PID 784 是有区分力的反例：直接转换、拒绝非整数值和四舍五入都不能再现其保存预测，浮点截断可以。四种办法在这一题都计错，因此只核总分 26.1% 会漏掉这个差别。
- LLaVAR 共有 11 条预测不兼容直接转换。包括 PID 917 在内的记录，也使“只接受整数值”和“四舍五入”不能统一还原其预测。相关非整数问题也已被上游 [PR #46](https://github.com/lupantech/MathVista/pull/46)讨论。本稿新增的是与其他存档的联合对照，而非重新报告该数值例子。

对这两份诊断存档，13 列保存判分也分别与论文同名行全部吻合。因此，“所有表 2 存档实际统一采用直接整数转换”与“所有存档统一采用公开的浮点截断”均不符合现有联合字段。

这是在明确列出的候选规则之间的区分，**不是对所有可能程序的唯一性证明**。它也不能证明作者有意为不同模型设置不同规则。不同处理阶段、未公开旧代码或文件合并仍可能形成这些材料。

## 可以排除哪些版本、参数和缓存解释

逐字读取公开评分文件的 11 次修改提交及 3 个固定合入点，解析语法树，不执行它们。首次发布的[评分程序](https://github.com/lupantech/MathVista/blob/ed0d56de2146e75ec9d389ffce6e8af05431e846/evaluation/calculate_score.py#L134-L176)与原案快照完全相同：

- 对每个入选 PID 无条件调用归一化函数，再无条件覆盖 `prediction`、`true_false`。`--rerun` 仅提前删除旧字段，**不决定是否跳过重算**。因此“未加 `--rerun`，所以旧预测被评分器直接沿用”不能解释一次成功完成的全量评分。
- 原案快照的五份公开运行脚本未限制评分题数，`scores` 分母也都是 1,000。限制题数可以留下未处理行，但不能把该次不足 1,000 题的报告同时当成这些全量报告。
- 2023 年公开整数分支用 `int(float(x))`。后来的空提取开关只影响选择题，不能消除整数分支与保存预测的差异。较新拒绝非整数值的版本也不能还原全部五组保存字段。

对五组存档的 5,000 条记录，整数直接转换候选有 0 条预测差异。浮点截断有 100 条、拒绝非整数值有 58 条、四舍五入有 100 条。这里直接转换的兼容性是原案已有观察，本稿用控制流说明为何评分阶段的旧字段缓存并不能使公开完整流程变成该观察。

提取阶段另有独立限制。按[原始提取代码](https://github.com/lupantech/MathVista/blob/ed0d56de2146e75ec9d389ffce6e8af05431e846/evaluation/extract_answer.py)及五份运行脚本：

- PoT 使用 `--response_label execution`。两份 PoT 分别有 283、332 个原生 JSON 数值型 `extraction`。这些输入都进入公开提取器的确定性早返回，返回值应为字符串。因而一次完整提取重跑不能逐项保留这些类型。
- GPT-4 PoT 的[运行脚本](https://github.com/lupantech/MathVista/blob/827910f3cad39653816236d6ff60dee29b8a2138/scripts/run_gpt4_2shot_code_use_caption_ocr.sh)未加提取阶段 `--rerun`，缓存检查直接调用 `extraction.strip()`。当前存档的非字符串会使该检查异常。ChatGPT PoT 脚本实际加了提取 `--rerun`，会绕过这项检查，不能笼统说两份脚本都会因此失败。
- GPT-4 PoT 的 PID **997、999、1000** 保存空提取，但其 `execution` 满足公开提取器的确定性非空早返回条件，不需调用提取模型。PID 997 的执行结果还与该题答案相同。默认缓存检查不会跳过空串，因此它不能以“空串已经缓存”为由保留这三条。完整强制重提取也不能留下它们为空。
- 两份 PoT 分别有 19、5 条明确非 `None` 执行错误记录仍保存为正确，因此联合存档也不符合“凡执行错误一律计错”的候选口径。这里没有重新执行任何生成程序。

提取器只更新 `extraction`，没有同时清除旧预测与判分字段。**提取后未完成评分、部分阶段未完成、实际输入不同或使用未公开代码**仍可作为待验证解释。本稿不声称其中任何一种真实发生过。上述排除结论均针对“这些保存输入经过对应公开流程完整、成功处理”的具体假设。

## 复核、查重与未决范围

原创附件：标准库脚本 [evidence/audit.py](evidence/audit.py)与本次实际运行的汇总 [evidence/result.json](evidence/result.json)。后者含所有固定输入 SHA-256、33 份存档的规则对照、逐列计数、PID 反例、公开脚本参数及 14 个版本的控制流定位。论文的 91 个比较数值由核对 PDF 后转录，脚本负责复算和比较。PDF 元数据明确标为先前来源核对记录，不冒充脚本现场解析结果。

```sh
python3.12 submissions/resolve-048/evidence/audit.py --output mathvista-result.json
```

在仓库根目录执行上述命令，输入来自固定的 GitHub 原始文件。需要详细的单项诊断可再加 `--full-output mathvista-details.json`，详细文件仅供本地使用。附件中的 `input_sha256` 以去掉 `path_prefix` 的相对路径为键。2026-12-30 已完整运行，未调用模型、执行模型生成代码或执行上游 Python。查重核对了 paper-broadside 的 MathVista PR #29、#31、#33 及原稿讨论，也查看了上游相关评分 PR #22、#42、#46。这些材料覆盖已有空提取及整数问题，所查材料中未见上述两行的逐列交叉对应报告。未找到对此对应关系的作者公开解释或正式勘误。这不保证不存在其他说明。

本稿能限定公开版本与参数的可行范围，不能提供当年实际源码、API 请求、完整运行日志或唯一模型身份映射。建议原案保留“历史评分版本未确认”，并将按文件名作出的重评分比较与真实模型身份区别说明。

OpenAI Codex（gpt-6.1-sol）逐字比对原案、核查四份 PDF 与公开历史、编写并运行原创程序及起草。OpenAI Codex（GPT-6）精简公开输出并复算。本稿与原案共享同一项目数据，不是独立模型实验。未代替操作者进行公开前人工确认或声明其利益关系。原创代码和说明拟按目标仓库 MITNC-1.0、原创汇总按 CC BY 4.0 提供。第三方材料仅链接，保留原权利。
