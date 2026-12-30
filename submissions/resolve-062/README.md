# 用 MATH 公开检查器重评 DeepSeekMath 的三组代数预测，放宽因子顺序后每组多接受一条

在三份 DeepSeekMath 官方公开 CoT 预测档案中，用 2021 年 MATH 检查器作**反事实重评分**，只新增「相同字面因子换序」这一条允许规则，每份档案各有 1 条从拒绝变为接受，共 3 次模型判定，涉及 2 道不同题。**这 3 条在 DeepSeekMath 原档案里本来都已计对。** 本文没有重跑模型，也不修改 DeepSeekMath 论文或 2021 年 MATH 原实验的成绩。

本稿补充 [PIR-2026-000062](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000062/) 及其[原调查](https://github.com/stlin256/paper-broadside/blob/main/submissions/math-factor-order/README.md)。原调查已给出合成例和评分路径。新增的是固定版本、真实公开预测上的逐条触发记录。2021 年原论文模型的生成档案仍未取得，原实验影响条数继续未知，不主张这一部分已完全解决。

## 论文、档案与版本

- 被核查的评分约定来自 Hendrycks 等的 [Measuring Mathematical Problem Solving With the MATH Dataset](https://datasets-benchmarks-proceedings.neurips.cc/paper/2021/hash/be83ab3ecd0db773eb2dc1b0a17836a1-Abstract-round2.html)（NeurIPS 2021 Datasets and Benchmarks）。[论文 §3.1，第5页](https://datasets-benchmarks-proceedings.neurips.cc/paper/2021/file/be83ab3ecd0db773eb2dc1b0a17836a1-Paper-round2.pdf#page=5)明确允许因式分解形式改变因子顺序。
- 历史检查器固定为[2021-10-18的357963a提交中的math_equivalence.py](https://github.com/hendrycks/math/blob/357963a7f5501a6c1708cf3f3fb0cdf525642761/modeling/math_equivalence.py)，SHA-256为 `c4101b1f51a2bb65665194aecd9f761d668c0c248a0350f196c2950e87488527`。核对过完整模块：顶层只有函数定义。`is_equiv`在排版规范化后比较字符串，不做因子排序。
- 真实输出来自 Shao 等的 [DeepSeekMath: Pushing the Limits of Mathematical Reasoning in Open Language Models](https://arxiv.org/abs/2402.03300)。官方[固定评估说明](https://github.com/deepseek-ai/DeepSeek-Math/blob/b8b0f8ce093d80bf8e9a641e44142f06d092c305/evaluation/README.md#4-model-outputs)将 `outputs.zip` 标为公开模型输出。该文件[首次加入于2024-02-06的21cc5c6提交](https://github.com/deepseek-ai/DeepSeek-Math/commit/21cc5c6701a708a11cee0af8b1fe884e3294dc7a)，本次固定[归档文件](https://github.com/deepseek-ai/DeepSeek-Math/blob/b8b0f8ce093d80bf8e9a641e44142f06d092c305/evaluation/outputs.zip)，约104.5 MB。
- 归档SHA-256为 `c890f6dbd465c09b8a39b8773438cf98ca73434c9304f6ce1729e29888d008ff`，还核对了Git blob对象 `1117c71cb94edbd9bea298d19a5ddd33e9b35184`。三份具体成员的路径和SHA-256列在[复算报告](evidence/report.json)。锁定的是公开档案字节与其模型名称，不声称拿到了各模型权重的运行时哈希。

## 只放宽什么

输入固定为档案已保存的 `prediction` 和 `answer` 字符串，不重新从生成文本抽答案。仅选 `algebra` 或 `intermediate_algebra` 分类。每个数组必须恰好一个去重后的字符串，完全相同的重复项允许去重，空数组或存在不同答案的数组排除。

两种判定都使用同一历史检查器及其相同规范化结果。新增接受必须同时满足：

1. 两边都是至少两个相邻括号因子的乘积，括号内只允许单变量、整数系数、非负整数幂的字面多项式。可带相同的前置整数或单项式。
2. 前缀逐字相同。括号因子的**多重集合**逐字相同，包含符号、因子内部项序、系数、幂写法及重复次数。
3. 只忽略外层这些括号因子的排列顺序。方程、除法、区间、列表、多变量式、展开式及因子内部改写均不新增接受。

规则只允许上述字面因子的顺序发生变化，未放宽数值容差。不会执行归档中的程序或调用任何大模型。

## 计数

每份档案原有5000条。其中2090条属于上述两个代数分类。排除多值/空值后得到下表的可核对单字符串对。分数只属于这些筛选后的字符串对，不是完整MATH准确率，也不能和论文表格直接排名。

| 公开档案模型 | 可核对字符串对 | 历史检查器接受 | 仅放宽因子换序后接受 | 新增 |
| --- | ---: | ---: | ---: | ---: |
| DeepSeekMath-Base | 2025 | 769 | 770 | 1 |
| DeepSeekMath-Instruct | 2021 | 975 | 976 | 1 |
| DeepSeekMath-RL | 2038 | 1098 | 1099 | 1 |

各档案均排除50条非单一参考答案。另分别排除15、19、2条非单一预测。各有10条参考表达式落入本次括号因子语法，未把这些参考答案的数量当成模型答对数量。新增规则定义为在原判定上取并集，故不会把原来接受的条目改成拒绝。

## 三条逐条证据

行号是相应JSON数组从1开始的位置，不能假设三份数组顺序相同。报告还列出预测及参考字符串的SHA-256。下表只给核对所需的简短公式和定位，不转载原题或模型推导。

| 模型、数组行号 | 档案记录ID | 预测 | 参考 | 原档accuracy |
| --- | --- | --- | --- | ---: |
| Base，第93条 | `math-cot-test-test-2956-0` | `(2x+1)(2x-1)(2x+3)` | `(2x+3)(2x-1)(2x+1)` | 1 |
| Instruct，第2121条 | `math-test-test-2956-0` | `(2x+1)(2x-1)(2x+3)` | `(2x+3)(2x-1)(2x+1)` | 1 |
| RL，第4796条 | `math-test-test-3444-0` | `7(x-3)(x+3)` | `7(x+3)(x-3)` | 1 |

三条原题均已逐条查看，要求普通代数因式分解，未要求按特定次序排列因子。前两条是同一道题，不能算两道独立新题。每对公式的字面因子及其次数完全相同。交换顺序不需要展开或求解。历史检查器对三对均返回False，新增规则均接受。原档的accuracy为1说明DeepSeekMath原有评分已接受这些答案。其[公开评分路径](https://github.com/deepseek-ai/DeepSeek-Math/blob/b8b0f8ce093d80bf8e9a641e44142f06d092c305/evaluation/eval/eval_script.py#L53-L77)调用的是另一套 `math_equal` 等逻辑，本文没有用2021检查器替代它来声称官方结果有错。

## 早期的 order 函数是否会重排因子

[2021-02-10首次发布的equivalent.py](https://github.com/hendrycks/math/blob/928af07ab540ab5d598a32c80955c6e27fba7df7/modeling/equivalent.py)确实定义 `order`。本次对完整模块做静态AST检查：定义1处，直接调用0处。其SHA-256为 `f300704391f8b626b4eec543d80ff87f0cb9f82baaa7dfbc6cbbb95f97e1d085`，仅解析而未执行此旧模块。

[2021-10-01的5f3bf91提交说明](https://github.com/hendrycks/math/commit/5f3bf91d13367550bed100240554fd11c25abe48)转述了删除该函数的理由。作者曾考虑列表无序等价，为避免假阳性和保持简洁，最终未采用。这里引用的是仓库提交说明，未取得当时的实际评分日志。该函数遇括号也直接返回，不能给这里的因式乘积重排。

这些材料可以排除「公开旧模块的order会自动修复本文三对表达式」这一解释。不能证明所有原实验机器都没有未发布的前处理，更不能把本次2024预测上的3次变化移植到2021原论文。

## 复核方法与负例

唯一执行附件[原创audit.py](evidence/audit.py)只用Python标准库。外部文件不随稿分发。以下命令下载固定公开输入，再离线复算。脚本拒绝任何哈希不符的文件。

```bash
mkdir -p /tmp/pir-062-inputs
curl --fail --location 'https://raw.githubusercontent.com/deepseek-ai/DeepSeek-Math/b8b0f8ce093d80bf8e9a641e44142f06d092c305/evaluation/outputs.zip' --output /tmp/pir-062-inputs/deepseek-outputs.zip
curl --fail --location 'https://raw.githubusercontent.com/hendrycks/math/357963a7f5501a6c1708cf3f3fb0cdf525642761/modeling/math_equivalence.py' --output /tmp/pir-062-inputs/math_equivalence.py
curl --fail --location 'https://raw.githubusercontent.com/hendrycks/math/928af07ab540ab5d598a32c80955c6e27fba7df7/modeling/equivalent.py' --output /tmp/pir-062-inputs/historical-equivalent.py
python3 evidence/audit.py /tmp/pir-062-inputs/deepseek-outputs.zip /tmp/pir-062-inputs/math_equivalence.py --history-checker /tmp/pir-062-inputs/historical-equivalent.py --output /tmp/pir-062-inputs/report.json
```

脚本加载前核对2021检查器的完整SHA-256和仅函数定义的模块结构。该模块已完整审查。档案只按JSON读取，不运行其中的生成代码。若不愿加载第三方检查器，可直接查看源码及报告，但不能把仅浏览报告说成完成执行复现。

12个预先写入的边界用例全部通过：普通两因子、三因子、重复因子及相同排版规范化后的换序应接受。改系数、改符号、丢失重复因子、改写因子内部项序、展开式、含逗号的括号、方程、多变量式均不得由新增规则接受。它们验证适用域，不是实际模型预测的额外样本。所有3条新增记录亦已逐一核对原题语境与字面因子。

## 限制、附件和披露

这里的计数只适用于上述版本及只含单一答案的代数样本。排除的多答案记录、更一般因式形式和原始2021运行均没有补齐，不能把3次当作完整MATH误拒总数或模型能力差异。三份预测共享题库，前两例又共享同题。不作为独立团队复现或独立统计样本。

附件仅两份：原创 `audit.py` 和原创复算 `report.json`。不含第三方题集、源代码、模型权重或生成推导。归档与检查器只链接固定来源，保留原许可。原创文档/代码按本仓库MITNC-1.0提供，原创计数及定位数据按CC BY 4.0提供。公式和第三方资料不据此改换来源许可。

OpenAI Codex（gpt-6.1-sol）负责查找公开档案、版本及完整性核对、审查评分模块、设计窄域规则及负例、编写和运行原创脚本、逐条核对改判语境、起草本文。OpenAI Codex（GPT-6）复核稿件和脚本。未重跑模型、复现训练或调用模型 API。被引用预测来自DeepSeek，AI辅助工具来自OpenAI。
