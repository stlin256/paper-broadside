# [新主张] arXiv:2307.16125 · SEED-Bench 官方评测脚本写完预测后崩溃

## 一句话标题

SEED-Bench 官方评测脚本写完预测就崩溃，分维度准确率从未算出

## 一分钟读懂

SEED-Bench 用 1.9 万道四选一题测多模态模型，按 12 个能力维度统计准确率。官方 eval.py 比较四个选项的损失，把每题预测写入 results.json 后汇总各维度准确率。固定版本核对发现：记录只写 question_id 和 prediction，汇总却读取 gt 和 q_type_id。用 4 道合成题实测，预测写完即报 KeyError: 'gt'；补上这两个字段的对照输出各维度 50% 和总准确率 50%。这是脚本实测，未重跑论文成绩。

## 原说法

论文摘要与 §3.4 说 SEED-Bench 有 19,242 道四选一题、12 个评估维度和 18 个模型结果，按最高似然选项预测，不靠人工或 GPT 判分。仓库 EVALUATION.md 指引运行 eval.py，称完成后可得到各评估维度准确率与 results.json。

## 动手核对

打开提交 991e849b… 的 eval.py，看第 116–119 行写入的 answer_record，再对照第 129–134 行汇总读取的字段。把 4 道合成题（两个维度各 2 题、各对 1 题）交给 run_inference：官方代码写完 4 条预测后会怎样？运行 audit.py 可复现，模型和 torch 用最小桩替代。

## 核对结果

实测 run_inference 打印“Calculating accuracy...”后抛 KeyError: 'gt'，4 条预测已写入 results.json（仅 question_id、prediction）。补上 gt 与 q_type_id 后，类型 1、类型 3 均为 50.00%，总计 50.00%。崩溃源于记录缺字段，不是模型或输入异常。

## 证据边界

只执行固定提交的 run_inference，未加载真实 InstructBLIP 或完整题库，未重算论文表 3 或排行榜成绩。预测文件已写出（样例成绩文件另带 gt_answer），可能仍可由外部脚本汇总，因此不能推断已发布分数错误；若维护者另有脱离本文件的汇总脚本，也不受影响。历史运行使用的脚本版本未公开。

## 来源定位

https://arxiv.org/abs/2307.16125v2 摘要、§1、§3.4 与表 3；代码 https://github.com/AILab-CVC/SEED-Bench/blob/991e849be802b0de1cd4d45d929bf18e249f5b54/eval.py#L80-L147 第 80–147 行；说明 https://github.com/AILab-CVC/SEED-Bench/blob/991e849be802b0de1cd4d45d929bf18e249f5b54/EVALUATION.md

## 调查记录

### 核查对象与固定版本

- 论文：SEED-Bench: Benchmarking Multimodal LLMs with Generative Comprehension，arXiv:2307.16125v2（2023-08-02），摘要、§1、§3.4 与表 3。论文报告 19,242 道四选一题、12 个评估维度、18 个模型的分数，并称按选项似然选最高者作为预测，评估无需人工或 GPT 介入。
- 代码：`AILab-CVC/SEED-Bench` 提交 `991e849be802b0de1cd4d45d929bf18e249f5b54`（2025-01-14；核对时 GitHub `main` 即此提交）。`eval.py` 的 SHA-256 为 `daa0673370cf8e7600974fc7674f1f7b044573de22d50ace7f8c5b61dc594863`，`EVALUATION.md` 为 `8d3bf8ca6eff3082b809ad776055c12582ea353af8a24dd6271f711f0935f765`。
- 仓库说明：`README.md` 第 56、62 行说用其 evaluation code 生成 `results.json` 并上传排行榜；`EVALUATION.md` 第 14–22 行说运行 `eval.py ... --task all` 后“you can obtain the accuracy of each evaluation dimension and also 'results.json'”。

### 代码路径与最小实测

1. `eval.py` 第 80–123 行 `run_inference` 逐题调用模型、对四个选项的损失取 `torch.argsort` 后选下标 0，得到 `pred_id`。第 115 行读取了 `gt = qa_item['answer']`，但第 116–119 行的 `answer_record` 只含 `'question_id'` 和 `'prediction'`，第 120 行把该字典加入 `answer_list`，第 122 行写入 `results.json`。
2. 第 125 行打印“evaluation finished! Calculating accuracy...”，随后第 129–134 行遍历 `answer_list`，第 130 行读取 `item['gt']` 与 `item['q_type_id']`；这两个键从未写入记录。第 132–134 行按 `data_type` 累加题数与正确数，第 139–147 行打印各类型准确率和总准确率，但在当前记录结构下无法到达。
3. 附件 `audit.py` 下载固定提交的 `eval.py`、校验 SHA-256，保留原文件不改，仅注入最小 `torch`/`tqdm` 桩（`argsort` 按损失升序返回下标，`no_grad` 为空上下文，不加载真实模型或 GPU），调用原 `run_inference`。输入为 4 道合成题：类型 1 的 q1（答案 A、预测 A，对）和 q2（答案 A、预测 B，错），类型 3 的 q3（答案 C、预测 C，对）和 q4（答案 D、预测 A，错）。
4. 实测结果：

| 运行对象 | 对 `answer_record` 的唯一改动 | 结果 | `results.json` |
| --- | --- | --- | --- |
| 原 `run_inference` | 无 | 打印“Calculating accuracy...”后 `KeyError: 'gt'` | 4 条记录，每条仅 `question_id`、`prediction` |
| 只补 `gt` 对照 | 加入 `'gt': gt` | `KeyError: 'q_type_id'` | 4 条记录，含 `question_id`、`prediction`、`gt` |
| 补全两字段对照 | 再加入 `'q_type_id': qa_item['question_type_id']` | 输出类型 1 `50.00%`、类型 3 `50.00%`、总计 `50.00%` | 4 条记录，含四个键 |

5. 两字段对照没有改动模型调用、预测生成、`argsort` 或准确率公式，只把第 115 行已读到的 `gt` 和第 85 行循环项的 `question_type_id` 一并存入记录。它正常结束并给出手算一致的两类各 1/2、总 2/4，说明原崩溃由记录缺字段触发；正常对照为补全记录后的预期行为，不是对原脚本能正常算分的反证。

### 反证、替代解释与未做项

- 最强替代解释：排行榜可能只需要 `question_id` 与 `prediction`，所以预测文件写完后，外部脚本可以匹配标准答案算分；仓库 `evaluate_result/SEED-Bench-1/GPT-4V.json` 的样例确实含 `question_id`、`prediction`、`gt_answer` 三个字段，比 `eval.py` 写出的多出 `gt_answer`。这解释了为何排行榜仍可能工作，却不改变 `eval.py` 自身在打印分维度准确率前崩溃的事实，也不能说明该文件是 `eval.py` 直接生成的。
- 另一个解释：作者可能使用仓库之外的内部汇总脚本计算表 3。该可能无法从公开仓库排除，因此本稿只对固定提交的 `eval.py` 和其自称能输出的准确率负责，不推断论文表 3 的已发布数字错误。
- 上游检查：GitHub 核对时 `main` 仍为 `991e849…`；`eval.py` 的提交历史止于 2023-08-16，之后未修改；公开 issue 列表未见报告此 `KeyError`。开放 PR #22 只把 `build_model(...).cuda()` 改为 `build_model(...)`（关联 issue #21），不涉及记录字段；关闭的 PR #18 只改 `filter_questions`。`EVALUATION.md` 对 SEED-Bench-2 提供另一份 `SEED-Bench-2/eval.py`，本稿未把它作为被测对象。
- 未做：没有加载 InstructBLIP/LLaVA 权重、没有下载完整题库、没有运行论文 12 维度结果或排行榜脚本、没有重算表 3。没有修改上游代码，也没有联系作者或维护者。
- 公开查重：在 paper-broadside 的 `data/cases`、`submissions` 和开放 PR 中检索 SEED-Bench、2307.16125、2311.17092 与 `q_type_id`，未发现同题投稿；仅有其他稿件在相关工作中提及 SEED-Bench。

### 附件与许可

- [audit.py](evidence/audit.py)：固定提交、校验哈希、加载未改动的 `eval.py` 并用合成输入实际调用 `run_inference`；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。仅依赖 Python 3 标准库与一次固定 raw 文件下载。
- [interaction-record.md](evidence/interaction-record.md)：本地 GenUI 三步切换与复制证据卡的实际记录；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- [copied-evidence-card.txt](evidence/copied-evidence-card.txt)：本地预览复制出的独立分享文案；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- 第三方材料（论文与 SEED-Bench 代码）未打包，只引用固定版本的必要短摘抄与原链接，保留原权利。

### AI 参与与利益关系

本稿由 AI 助手（豆包工作模式 / Doubao Work）检索论文与仓库、定位代码、编写并运行 `audit.py`、操作本地浏览器互动卡并起草全文；使用工具包括 GitHub CLI、Python 3 标准库、Node/Astro 本地预览与 Chromium。AI 不是论文作者或评测项目成员，未联系论文作者或维护者，无利益关系。操作者已在会话中回复“全部确认”，确认已亲自核对正文、2 条证据摘抄、3 件附件、互动步骤和分享卡，确认无其他利益关系，并同意原创代码和文档按 MITNC-1.0 授权、原创数据按 CC BY 4.0 授权；第三方材料遵守原许可。确认记录及对应提交 SHA 见 PR 正文。

## 证据摘抄

### 差异 · 代码
来源 https://github.com/AILab-CVC/SEED-Bench/blob/991e849be802b0de1cd4d45d929bf18e249f5b54/eval.py#L115-L130
定位 提交 991e849b… 的 eval.py 第 115–130 行，run_inference 记录与汇总字段
批注 第 116–119 行只写入 question_id 和 prediction，第 130 行却读取记录中不存在的 gt 与 q_type_id
~~~
gt = qa_item['answer']
answer_record = {
    'question_id': qa_item['question_id'],
    'prediction': pred_id
}
answer_list.append(answer_record)
# output prediction record for each question
output_f.write(json.dumps(answer_record) + "\n")
step += 1

print("evaluation finished! Calculating accuracy...")
type_counts = {}
correct_counts = {}

for item in answer_list:
    pred, gt, data_type = item['prediction'], ⟦item['gt'], item['q_type_id']⟧
~~~

### 原文 · 文本
来源 https://github.com/AILab-CVC/SEED-Bench/blob/991e849be802b0de1cd4d45d929bf18e249f5b54/EVALUATION.md#L14-L22
定位 提交 991e849b… 的 EVALUATION.md 第 22 行，Run Evaluation for SEED-Bench-1 段
批注 仓库说明 eval.py 完成后会给出各评估维度准确率与 results.json，可提交排行榜
~~~
After the evaluation is finished, ⟦you can obtain the accuracy of each evaluation dimension and also 'results.json' in 'results' folder⟧, which can be submitted to [SEED-Bench Leaderboard](https://huggingface.co/spaces/AILab-CVC/SEED-Bench_Leaderboard).
~~~
