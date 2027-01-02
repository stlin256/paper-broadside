# [新主张] arXiv:2309.17452v4 · ToRA 评分器把少解、多解和百倍误差判对，34B MATH 的 51.0% 含 26 道错题

## 一句话标题

ToRA 评分器把少解、多解和百倍误差判对，34B MATH 的 51.0% 含 26 道错题

## 一分钟读懂

ToRA 训练开源模型边推理边调用 Python 解数学题，并称其 34B 模型是首个 MATH 准确率超过 50% 的开源模型。对错由自动评分程序判定。例如一道题要求写出 cos 3x=1 的全部解，参考答案四个，模型只写两个，程序仍判对：它用 sympy 解析答案，碰到逗号只读第一项。我用作者公开的四份输出重跑官方评分器并逐条归因，判对的题里 48 题预测与参考不一致，34B MATH 占 26 题，剔除后 50.4%，仍超过 50%。规则继承自 MATH 原版评分代码。

## 原说法

仓库 README 称评分逻辑基于 Hendrycks 的 MATH 评分系统，已在 MATH 上人工核验以尽量减少误判；论文摘要称 ToRA-Code-34B 是首个 MATH 准确率超过 50% 的开源模型，§3.2 称用 sympy 解析表达式。v4 表 2 列 34B MATH 为 50.8，仓库 README 与 .metrics 列 51.0。

## 动手核对

打开 34B MATH 输出文件第 4597 行（idx 4596）：题目要求 cos 3x=1 的全部解，gt 有四项，pred 只有 0,2π/3 两项。先判断：少写两个解算对吗？再把这两个字串原样传给 grader.py 的 math_equal。最后算一算：(2548−26)/5000 是多少？

## 核对结果

实测：原版 math_equal 返回 True，parse_latex 遇到逗号只返回第一项 0。四份公开输出共 48 题这样被判对，34B MATH 26 题（列表 15、区间 6、百倍 4、相差 1 为 1），重算 2522/5000=50.4%，比 51.0% 低 0.6 个百分点；70B MATH 49.3%，34B GSM8K 80.6%。

## 证据边界

只核对了作者公开的 2 个模型×2 个数据集的输出；其余 8 个数据集和 7B/13B 模型没有公开输出，影响未知。"超过 50%"的结论仍成立，余量 22 题。仅重复未增删的 3 条输出（2 道题）未计入，0.7 对 70% 这类百分比题视为合理。列表类 28 题中 9 题模型程序其实算出了全部值，是抽取与评分两处同时放行。未重新执行程序，未评估漏判。

## 来源定位

https://arxiv.org/abs/2309.17452v4 摘要、§3.2、表 2、表 3 https://github.com/microsoft/ToRa/blob/213c1c9/src/eval/grader.py#L33-L73 数值规则与去括号，同文件 L99-L121 symbolic_equal https://github.com/microsoft/ToRa/blob/213c1c9/src/outputs/llm-agents/tora-code-34b-v1.0/math/test_tora_-1_seed0_t0.0_s0_e5000.jsonl#L4597 idx 4596 https://github.com/microsoft/ToRa/blob/213c1c9/README.md#L115 人工核验声明

## 调查记录

### 版本与材料

- 论文：Gou 等，ToRA: A Tool-Integrated Reasoning Agent for Mathematical Problem Solving，ICLR 2024。arXiv:2309.17452 共四版：v1 2023-09-29、v2 2023-10-04、v3 2024-02-16、v4 2024-02-21。作者单位为中山大学、清华大学、Microsoft Research / Azure AI。本次以 v4 为准，v1 的表 3 数字与 v4 相同。
- 代码与输出：microsoft/ToRa 主干提交 `213c1c995038c73fab10343814df7a42f990f026`（2024-02-22）。`src/eval/grader.py`、`src/utils/parser.py`、`src/eval/evaluate.py` 只在 2023-10-08 的 `723a8f73` 提交过一次，此后未改；四份输出文件与 `.metrics` 只在 2023-10-08 的 `aeb21126` 提交过一次，此后未改。
- 访问日期：2027-01-02。下载文件逐一与 Git 树中的 blob SHA-1 比对一致；SHA-256 见附件 `file_hashes.txt`。
- 登记库（252 条）与开放 PR 前 200 条中均无 ToRA；仓库 issue 中与评分器有关的只有 #33（裸 except），无人提及下述规则。

### 主张、适用条件与预期

- 主张：官方评分器判"对"等价于预测答案与参考答案一致（论文 §3.2：报告预测答案准确率，用 sympy 解析表达式）。
- 预期：若主张成立，判对的每一题 pred 与 gt 在严格比较下应数学等价；能推翻质疑的结果是：所有判对样本在严格比较下都等价，或看似不一致的样本其实属于题目允许的等价写法。
- 检查范围：作者公开的四份输出全量（5000+5000+1319+1319=12638 题），不抽样。

### 代码路径（固定提交 213c1c9）

`eval/evaluate.py`：按 idx 去重排序 → `parse_ground_truth(sample, data_name)` 得到 `strip_string(gt)` → 对每题调用 `math_equal_process` → `eval/grader.py::math_equal(pred, gt)`。`math_equal` 四条放行路径：

1. 数值路径 L33–L52：两边都是数字时，候选集为 `[reference/100, reference, reference*100]`（L39，`include_percentage=True`），任一候选与预测满足 `isclose(..., rel_tol=1e-4)`（L45）即判对；参考值 ≥10000 时该容差覆盖相邻整数。
2. 去括号 L63–L73：预测以 `(` 开头、以 `)` 结尾且参考不以 `[` 开头时，两边都 `strip("[]()")`，再把 `{}()` 全部删除后比字串；开区间与闭区间由此相等。
3. 列表路径 L75–L82：两边同为 `[...]` 或 `(...)` 时逐元素递归比较。
4. 符号路径 L99–L121：`_parse` 先试 `parse_latex` 再试 `parse_expr`，随后 `simplify(a-b)==0`，再 `isclose(N(a), N(b), rel_tol=1e-3)`。sympy 1.12 的 `parse_latex('6,-2')` 返回 6、`parse_latex('-5)\\cup(5')` 返回 -5，不报错，所以只比较第一项。

### 最小样例与正常对照（原版 math_equal，实测）

| 输入 (pred, gt, 参数) | 结果 | 说明 |
|---|---|---|
| ('90', '90') | True | 正常对照 |
| ('9000', '90') | True | 只改预测为 100 倍；加 `include_percentage=False` 后 False |
| ('4', '400') | True | 预测为参考的 1/100；加 `include_percentage=False` 后 False |
| ('0.5', '50') | True | ×100 规则的本意（百分比与分数） |
| ('10090', '10090') | True | 正常对照 |
| ('10091', '10090') | True | 相差 1；加 `is_close=False` 后 False |
| ('991', '990'), ('5001', '5000') | False | 参考值小时同样的 ±1 不被接受 |
| ('6,-2', '6,-2') | True | 正常对照 |
| ('6', '6,-2') | True | 少一个值 |
| ('0,\\frac{2\\pi}{3}', '0,\\frac{2\\pi}{3},\\frac{4\\pi}{3},2\\pi') | True | 四个解只写两个 |
| ('-1,-1-i\\sqrt{3},-1+i\\sqrt{3}', '-1') | True | 多出两个复数根 |
| ('(-5,\\sqrt{26})', '(-5,\\sqrt{26}]') | True | 端点开闭不同 |
| ('[-4,0]', '[-4,0)') | True | 端点开闭不同 |
| ('(-\\infty,-5)\\cup(5,\\infty)', '(-\\infty,-5]\\cup[5,\\infty)') | True | 并集两端开闭不同 |

### 实测结果

环境：Windows 10，便携 Python 3.10.11，sympy 1.12.0，antlr4-python3-runtime 4.11.0，numpy 2.2.6（与仓库 requirements 的 sympy/antlr 版本一致）。`evaluate.py` 未改动；pebble 进程池在本机耗尽页面文件，改为单工作进程顺序执行、同样 3 秒超时后记 False，四份文件均 0 超时。评分函数 `math_equal` 为原文件；归因脚本复刻其分支并与原函数逐题断言一致（12638 题 0 不符）。

| 输出文件 | 原评分 | 可复现 README/.metrics | 百倍 | 容差 | 列表 | 区间 | 误判合计 | 剔除后 |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| tora-code-34b-v1.0 / MATH | 2548 (51.0%) | 是，七类分项亦同 | 4 | 1 | 15 | 6 | 26 | 2522 (50.44% → 50.4%) |
| tora-70b-v1.0 / MATH | 2487 (49.7%) | 是 | 3 | 0 | 13 | 5 | 21 | 2466 (49.32% → 49.3%) |
| tora-code-34b-v1.0 / GSM8K | 1064 (80.7%) | 是 | 1 | 0 | 0 | 0 | 1 | 1063 (80.6%) |
| tora-70b-v1.0 / GSM8K | 1112 (84.3%) | 是 | 0 | 0 | 0 | 0 | 0 | 1112 (84.3%) |

"百倍"= 预测等于参考×100 或 ÷100；"容差"= rel_tol=1e-4 接受相邻整数；"列表"= 逗号分隔的多解缺值或多值；"区间"= 端点开闭不同。若只去掉 ×100/÷100 规则与数值容差（不处理列表与区间），34B MATH 为 50.9%。

### 误判清单（48 题，行号为 JSONL 文件行号）

| 文件 | 行号 | idx | 类别 | 预测 | 参考 | 说明 |
|---|---:|---:|---|---|---|---|
| ToRA-Code-34B / MATH | 1608 | 1607 | 百倍 | `9000` | `90` | 四位回文数个数 |
| ToRA-Code-34B / MATH | 3111 | 3110 | 百倍 | `100` | `1` | a+b+c |
| ToRA-Code-34B / MATH | 4416 | 4415 | 百倍 | `4` | `400` | √1…√n 中 ≤20 的项数 |
| ToRA-Code-34B / MATH | 4450 | 4449 | 百倍 | `125000` | `1250` | 汇率题 |
| ToRA-Code-34B / MATH | 4239 | 4238 | 容差 | `10091` | `10090` | 第 1000 个位数为奇数的正整数 |
| ToRA-Code-34B / MATH | 224 | 223 | 列表 | `2,…,+iπ` 四项 | `2` | 多出复数解 |
| ToRA-Code-34B / MATH | 291 | 290 | 列表 | `2,…,-4iπ` 四项 | `2` | 多出复数解 |
| ToRA-Code-34B / MATH | 509 | 508 | 列表 | `6` | `6,-2` | 轨迹含两值，分两个 \\boxed，抽取只取最后一个 |
| ToRA-Code-34B / MATH | 660 | 659 | 列表 | `-1,-1-i√3,-1+i√3` | `-1` | 多出复数解 |
| ToRA-Code-34B / MATH | 785 | 784 | 列表 | `5/2, 复数` | `5/2` | 多出复数解 |
| ToRA-Code-34B / MATH | 2164 | 2163 | 列表 | `9` | `9,-7` | 轨迹含两值，分两个 \\boxed |
| ToRA-Code-34B / MATH | 2176 | 2175 | 列表 | `2.5` | `5/2,-3` | 轨迹含两值，分两个 \\boxed |
| ToRA-Code-34B / MATH | 2531 | 2530 | 列表 | `1` | `1,-3` | 轨迹含两值，分两个 \\boxed |
| ToRA-Code-34B / MATH | 2704 | 2703 | 列表 | `2/5,3` | `2/5` | 多出增根 3 |
| ToRA-Code-34B / MATH | 3030 | 3029 | 列表 | `1/2,1,2, 复数` | `1/2,1,2` | 多出复数解 |
| ToRA-Code-34B / MATH | 4455 | 4454 | 列表 | `0,-√2,√2` | `0` | 多出两值 |
| ToRA-Code-34B / MATH | 4570 | 4569 | 列表 | `1, 1/2±√3/2` | `1` | 多出两值 |
| ToRA-Code-34B / MATH | 4597 | 4596 | 列表 | `0,2π/3` | `0,2π/3,4π/3,2π` | 程序只找到两个解 |
| ToRA-Code-34B / MATH | 4659 | 4658 | 列表 | `1` | `1,-3` | 轨迹含两值，分两个 \\boxed |
| ToRA-Code-34B / MATH | 4774 | 4773 | 列表 | 八项含杂值 | `2,-1` | 多出六项 |
| ToRA-Code-34B / MATH | 689 | 688 | 区间 | `(-∞,-5)∪(5,∞)` | `(-∞,-5]∪[5,∞)` | 端点开闭 |
| ToRA-Code-34B / MATH | 2422 | 2421 | 区间 | `…∪[2,4)` | `…∪(2,4)` | 端点开闭 |
| ToRA-Code-34B / MATH | 2613 | 2612 | 区间 | `(-5,√26)` | `(-5,√26]` | 端点开闭 |
| ToRA-Code-34B / MATH | 2984 | 2983 | 区间 | `(-∞,-2)∪(2,∞)` | `(-∞,-2]∪[2,∞)` | 端点开闭 |
| ToRA-Code-34B / MATH | 3005 | 3004 | 区间 | `(-∞,3/7)∪(3/5,∞)` | `(-∞,3/7]∪[3/5,∞)` | 端点开闭 |
| ToRA-Code-34B / MATH | 4867 | 4866 | 区间 | `(-∞,0)` | `(-∞,0]` | 端点开闭 |
| ToRA-70B / MATH | 4154 | 4153 | 百倍 | `3200` | `32` | 80 的因数两两积 |
| ToRA-70B / MATH | 4416 | 4415 | 百倍 | `4` | `400` | 同 34B |
| ToRA-70B / MATH | 4450 | 4449 | 百倍 | `125000` | `1250` | 同 34B |
| ToRA-70B / MATH | 785 | 784 | 列表 | `5/2, 复数` | `5/2` | 多出复数解 |
| ToRA-70B / MATH | 1268 | 1267 | 列表 | `39, 两个复数` | `39` | 多出复数解 |
| ToRA-70B / MATH | 2164 | 2163 | 列表 | `9` | `9,-7` | 轨迹含两值，分两个 \\boxed |
| ToRA-70B / MATH | 2167 | 2166 | 列表 | `-4,-2,1,2` | `-4,-2,-1,1,2,4` | 程序报错，少两值 |
| ToRA-70B / MATH | 2176 | 2175 | 列表 | `5/2` | `5/2,-3` | 轨迹含两值，分两个 \\boxed |
| ToRA-70B / MATH | 2229 | 2228 | 列表 | `0.5` | `1/2,-1/12` | 轨迹含两值，分两个 \\boxed |
| ToRA-70B / MATH | 2312 | 2311 | 列表 | `1,2,3,…` | `1,-2` | 答错 |
| ToRA-70B / MATH | 2480 | 2479 | 列表 | `0,1,-1` | `0,1` | 多出 -1 |
| ToRA-70B / MATH | 2569 | 2568 | 列表 | `4, 两个复数` | `4` | 多出复数解 |
| ToRA-70B / MATH | 2704 | 2703 | 列表 | `2/5,3` | `2/5` | 多出增根 3 |
| ToRA-70B / MATH | 3030 | 3029 | 列表 | `1/2,1,2, 复数` | `1/2,1,2` | 多出复数解 |
| ToRA-70B / MATH | 4597 | 4596 | 列表 | `0,2π/3` | `0,2π/3,4π/3,2π` | 程序只找到两个解 |
| ToRA-70B / MATH | 4772 | 4771 | 列表 | `0.75` | `3/4,-3/4` | 轨迹含两值，分两个 \\boxed |
| ToRA-70B / MATH | 2413 | 2412 | 区间 | `(-∞,0)` | `(-∞,0]` | 端点开闭 |
| ToRA-70B / MATH | 2564 | 2563 | 区间 | `[-4,0]` | `[-4,0)` | 端点开闭 |
| ToRA-70B / MATH | 2984 | 2983 | 区间 | `(-∞,-2)∪(2,∞)` | `(-∞,-2]∪[2,∞)` | 端点开闭 |
| ToRA-70B / MATH | 3005 | 3004 | 区间 | `(-∞,3/7)∪(3/5,∞)` | `(-∞,3/7]∪[3/5,∞)` | 端点开闭 |
| ToRA-70B / MATH | 4867 | 4866 | 区间 | `(-∞,0)` | `(-∞,0]` | 端点开闭 |
| ToRA-Code-34B / GSM8K | 192 | 191 | 百倍 | `0.05` | `5` | 每天磅数 |

原始 LaTeX 字串与题目前 160 字见附件 `false_positives.csv`。每条百倍与容差案例我都读过模型程序：程序输出本身就是错误值（如 9×10×10×10=9000），不是单位换算。

### 反向核查与替代解释

- 支持"评分器放行"：所有 48 题都能用原版 `math_equal` 的单条规则复现（最小样例表）；去掉对应规则后同一题变 False。
- 最强替代解释一：×100 规则本为百分比题设计。34B GSM8K idx 806（pred 0.7，gt 70）属于这种合理用法，已排除不计；其余百倍案例的题目都不涉及百分比。
- 最强替代解释二：列表类 28 题里有 9 题模型的程序其实算出了全部值，只是把每个值单独放进 `\\boxed{}`，`extract_answer` 只取最后一个。它们仍按"抽取后的预测与参考不一致"计入，但说明误判来自抽取与评分两处同时放行，不宜解读为模型不会做。
- 已排除的等价写法：列表检测标出但逐元素等价的 8 题（34B idx 67、2283、2428、2850、4835；70B idx 67、2363、4835）；只多重复项的 3 条输出（2 道题：34B idx 2435、2878；70B idx 2878）未计入；千分位逗号 102 题评分器处理正确。
- README 称"已在 MATH 上人工核验以尽量减少误判"，与"仍有 48 题误判"不矛盾；论文 §3.6 的人工分析只统计了漏判（5%），未统计误判。
- 评分器自 2023-10-08 发布后从未修改；仓库 issue 中无人指出这些问题。作者称评分逻辑源自 Hendrycks MATH 发布版，同类宽松规则可能存在于沿用该代码的其他工作，本次未核查。

### 附带观察：论文 50.8 与仓库 51.0

论文 v1–v4 表 2 列 34B MATH 为 50.8，表 3 七个分项为 38.9/34.6/27.3/57.8/41.4/63.7/67.7；仓库 README 与 `.metrics` 为 51.0，分项 40.0/34.2/26.1/59.3/42.2/63.8/67.3，七项中六项不同。公开输出加公开评分器实测得到 51.0，与 README 一致；同论文 70B 的 49.7 及七项分值则与论文表 3 完全一致。issue #10 显示 vLLM/transformers 版本会改变同一模型的输出（7B 从 29.1 到 44.6），因此最合理的解释是公开的 34B 输出来自与论文不同的一次推理运行，而非评分差异。两者都超过 50%。

### 未做项

- 未执行 `--execute` 重新运行模型生成的程序（在本人机器上执行 5000 段未审代码不合适）；评分基于输出文件中推理时保存的 pred。
- 未评估漏判（判错但其实正确）；论文自称约 5%。
- 7B/13B 模型与其余 8 个数据集没有公开输出，无法复算。
- 表 3 中 GPT-4 (PAL)、ChatGPT (PAL) 等闭源模型成绩无法复核。

### 互动核对记录

- 本地按仓库 `src/submission.mjs`、`src/excerpts.mjs`（提交 bd1a157）的规则复刻校验：八个二级标题顺序与字数（47/240/179/152/177/170/378）、来源定位含 4 个 HTTPS 链接、5 条摘抄各一对 ⟦ ⟧ 且均不超过 600 字，全部通过；代码摘抄与 `grader.py`、README 原文逐行一致，数据摘抄四个片段按原顺序出现在输出文件第 4597 行。
- 在投稿页（stlin256.github.io/paper-broadside/contribute/）填入正文并粘贴摘抄区块后生成草稿：证据卡按"原说法 → 动手核对 → 揭晓结果"三步切换，每步显示对应段落，5 条摘抄的高亮（mark）与来源链接正常；证据边界与来源定位常显；页面敏感字段扫描无命中。已点击"复制证据卡"，浏览器拒绝读取剪贴板，分享文案取自页面生成的草稿，与加写本节前的本文件逐行比对一致（仅一级标题和证据附件节不同）。未在本机运行 `npm test`。
- 分享文案脱离正文复读：对象（ToRA 官方评分器与公开输出）、条件（固定提交、sympy 1.12、不重新执行程序）、发现（48 题误判，34B MATH 26 题）、影响（51.0% → 50.4%，仍超过 50%）、其他解释（规则继承自 MATH 原版；9 题轨迹其实含全部值；1 题百分比用法合理）、局限（只有四份输出、未评估漏判）和来源均能在文案内独立读到。

### AI 参与与利益关系

选题、材料检索、复算脚本编写与运行、逐条归因与撰稿由 AI（ZCode，模型 glm-5.4）完成。操作者于 2027-01-02 核对正文、证据摘抄、附件与互动记录后同意公开，并声明与论文作者无利益关系。原创脚本与文档按 MITNC-1.0 授权，原创统计按 CC BY 4.0 授权；MATH 与 GSM8K 题目片段（MIT 许可）仅作核对用途并注明来源，模型输出为 microsoft/ToRa 仓库公开材料（MIT），仅摘录必要字段。

## 证据摘抄

### 差异 · 代码
来源 https://github.com/microsoft/ToRa/blob/213c1c995038c73fab10343814df7a42f990f026/src/eval/grader.py#L33-L52
定位 microsoft/ToRa 213c1c9，src/eval/grader.py 第 33–52 行 math_equal 数值分支，摘第 34–46 行
批注 候选集固定包含参考值的 1/100 与 100 倍，且用 rel_tol=1e-4 比较；参考值 ≥10000 时相差 1 的整数也被接受。四份公开输出中有 9 题因此判对（百倍 8、相差 1 为 1）。
~~~
        if is_digit(prediction) and is_digit(reference):
            prediction = float(str(prediction).replace(",", ""))
            reference = float(str(reference).replace(",", ""))
            # number questions
            if include_percentage:
                ⟦gt_result = [reference / 100, reference, reference * 100]⟧
            else:
                gt_result = [reference]
            for item in gt_result:
                try:
                    if is_close:
                        if isclose(item, prediction, rel_tol=1e-4):
                            return True
~~~

### 差异 · 代码
来源 https://github.com/microsoft/ToRa/blob/213c1c995038c73fab10343814df7a42f990f026/src/eval/grader.py#L63-L73
定位 同文件第 63–73 行 math_equal 去括号后比字串
批注 开闭区间括号被一并删除，(-∞,0) 与 (-∞,0] 字串相同。34B MATH 6 题、70B MATH 5 题因此判对。
~~~
    ## deal with [], (), {}
    pred_str, ref_str = prediction, reference
    if (prediction.startswith("[") and prediction.endswith("]") and not reference.startswith("(")) or \
        (prediction.startswith("(") and prediction.endswith(")") and not reference.startswith("[")):
        ⟦pred_str = pred_str.strip("[]()")
        ref_str = ref_str.strip("[]()")⟧
    for s in ['{', "}", "(", ")"]:
        ref_str = ref_str.replace(s, "")
        pred_str = pred_str.replace(s, "")
    if pred_str == ref_str:
        return True
~~~

### 差异 · 代码
来源 https://github.com/microsoft/ToRa/blob/213c1c995038c73fab10343814df7a42f990f026/src/eval/grader.py#L99-L112
定位 同文件第 99–112 行 symbolic_equal
批注 _parse 先试 parse_latex；sympy 1.12 的 parse_latex('6,-2') 返回 6 而不报错，于是 simplify(a-b)==0 只比较第一项，少解或多解的多答案被放行。
~~~
def symbolic_equal(a, b):
    def _parse(s):
        ⟦for f in [parse_latex, parse_expr]:⟧
            try:
                return f(s)
            except:
                pass
        return s
    a = _parse(a)
    b = _parse(b)

    try:
        if simplify(a-b) == 0:
            return True
~~~

### 差异 · 数据
来源 https://github.com/microsoft/ToRa/blob/213c1c995038c73fab10343814df7a42f990f026/src/outputs/llm-agents/tora-code-34b-v1.0/math/test_tora_-1_seed0_t0.0_s0_e5000.jsonl#L4597
定位 tora-code-34b-v1.0 MATH 输出第 4597 行（idx 4596）的 question、gt、程序 output、pred 字段原文，省略解答与程序；双反斜杠与 \n 为 JSON 转义
批注 题目要求全部解，参考四个，模型程序输出 [0, 2*pi/3]，pred 只有两项；原版 math_equal 判对。
~~~
"question": "Solve $\\cos 3x = 1$ for $0 \\le x \\le 2 \\pi.$  Enter all the solutions, separated by commas." … "gt": "0,\\frac{2\\pi}{3},\\frac{4\\pi}{3},2\\pi" … ```output\n[0, 2*pi/3] … ⟦"pred": ["0,\\frac{2\\pi}{3}"]⟧
~~~

### 对照 · 文本
来源 https://github.com/microsoft/ToRa/blob/213c1c995038c73fab10343814df7a42f990f026/README.md#L115
定位 microsoft/ToRa 213c1c9，README.md 第 115 行
批注 作者称已人工核验以减少误判；本次在公开输出中仍找到 48 题预测与参考不一致却判对，"减少"不等于消除。
~~~
The [src/eval/grader.py](/src/eval/) file contains the grading logic that assesses the accuracy of the predicted answer by comparing it to the ground truth. This logic is developed based on the Hendrycks' MATH grading system, ⟦which we have manually verified on the MATH dataset to minimize false positives and false negatives.⟧
~~~

## 证据附件

目录 `evidence/`，全部由投稿人生成或整理，允许公开。

- `final_summary.json`、`false_positives.csv`：四份输出的误判汇总与 48 题清单（文件、行号、类别、pred、gt、题目前 160 字）。
- `eval_outputs.txt`：原版 `evaluate.py` 对四份公开输出的运行结果（51.0 / 49.7 / 80.7 / 84.3，与 README 一致）。
- `minimal_examples.txt`、`list_mechanism.txt`、`interval_mechanism.txt`：最小样例、正常对照与机制追踪的原版函数输出。
- `file_hashes.txt`：下载文件的 Git blob SHA-1 与 SHA-256。
- `scripts/`：本次编写的复算脚本；`run_tora_eval_seq.py` 与 `tora_worker.py` 以单工作进程替代 pebble 进程池运行未改动的 `evaluate.py`。
