# APPS 汇总所有候选，严格准确率要求每个程序全对

## 一句话标题

APPS 汇总所有候选，严格准确率要求每个程序全对

## 一分钟读懂

APPS 论文报告五个程序中最佳者的成绩。假设只有两个程序，一个全对，一个全错。公开汇总函数给出测试平均 50%、严格准确率 0%，选一个最佳程序则两项都为 100%。若两个程序各自通过不同的一个测试，挑一个程序仍无法全对。

## 原说法

论文第 8 页 §4.3 说每题评估五个候选，表 3 将 GPT-Neo 2.7B 的 Top-5 测试用例平均写为 19.9%、严格准确率写为 5.5%，并称是五个候选中的最佳表现。

## 动手核对

用 1 表示通过，0 表示失败。先看两行 11 和 00，再换成 10 和 01。每行是一个程序，每列是一个测试。分别检查整张表是否全为 1、是否有一行全为 1、是否每列都有 1。

## 核对结果

两组在公开函数下都是平均 50%、严格 0%。选最佳整行，第一组为 100%、100%，第二组为 50%、0%。第二组只有逐列换程序才会得到 100% 严格准确率。

## 证据边界

这证明固定提交的汇总函数与“最佳候选”口径不一致。论文当年可能另有汇总脚本、先筛选最佳候选，或只把该函数用于 Top-1。没有当年逐候选结果与执行脚本，不能直接改写表 3、榜单或模型排名。

## 来源定位

https://arxiv.org/pdf/2105.09938v3 论文 v3，真实 PDF 第 8 页 §4.3 及 Table 3 的五候选 Top-5 说明，第 13 页 Table 5 的 Top-5 表题。 https://github.com/hendrycks/apps/blob/362aedc3c71cd7d9bd2fc96a6c80e11dbc38c7a5/eval/test_one_solution.py#L39-L56 （汇总第 39–56 行，多候选循环第 156–180 行）。

## 调查记录

### 固定材料与代码路径

- 论文：*Measuring Coding Challenge Competence With APPS*，arXiv v3，2021-11-08。下载 PDF SHA-256 为 `7380150a88d34b75cd795b6bbe8d018f287b2082ddfc76f5f78e2dabe556e6ab`。
- 上游：`hendrycks/apps` 固定提交 `362aedc3c71cd7d9bd2fc96a6c80e11dbc38c7a5`。`eval/test_one_solution.py` SHA-256 为 `5065901e3efd735ffc2fcbd7c3d275c7347639cc1d2155061d9a769ebef12154`。固定 tree URL、raw 文件 URL 和论文 PDF URL 均实测 HTTP 200。
- `eval_and_save_problems` 第 156–180 行把每个候选的测试结果追加到同一题的 `res`。`print_results` 第 39–56 行随后把 `problem_results` 转成二维数组，`np.mean(problem_results > 0)` 对候选维和测试维一并平均，`np.all(problem_results > 0)` 则要求二维数组的每个元素都为真。
- 因此输入 `[[True, True], [False, False]]` 时，函数本身必然输出 0.5 和 0.0。若定义是“从候选中选最佳”，同一输入的最佳候选是第一行，两个指标都应为 1.0。

### 见证脚本与运行

```text
python3 -S evidence/verify_apps_topk.py --upstream <UPSTREAM_ROOT>/eval/test_one_solution.py --results evidence/results.json
```

脚本只用 Python 标准库。它先校验外部固定文件 SHA-256，再用 AST 读取并执行上游真实 `print_results` 函数，给 `numpy` 提供仅实现 `asarray`、`mean`、`all` 的最小标准库替身。没有复制上游 `.py` 或大段源码。见证覆盖单候选正常对照、无参数与 debug 分支、两候选反例和互补候选对照，全部断言均为 `true`。

### 选程序与按测试换程序

让两个程序分别只通过第一个和第二个测试。第 43–44 行对整表求平均和全通过判断，结果为 50%、0%。按行择优仍只有一个测试通过，严格准确率为 0%。若逐列取任一成功，两个测试都通过，但这时分别采用了不同的程序。见证分别计算这两种选择，只有按整行择优才对应选一个候选程序。

### 反例与替代解释

正常对照 `[[True, True]]` 输出 1.0、1.0。反例只增加一个全错候选，函数输出变为 0.5、0.0。候选的执行与布尔结果本身没有歧义，差异来自汇总维度和“全体通过”条件。最强替代解释是论文实验使用了未公开的 Top-k 选择脚本，或表中的 Top-5 只在生成阶段使用而没有走这个 `print_results`。需要当年运行命令、汇总脚本和逐候选日志才能分辨。

### 查重与许可

上游短摘抄及分享卡中的对应引文保留原许可与语境，不重新授权。原创部分的许可不涵盖这些引文。本版由 Codex GPT-6.3 Astra 补充对照与摘抄，浏览器复测、本人利益关系和附件许可及脱敏确认均待完成。

四重查重命令和原样零命中输出见 `evidence/dedup-proof.txt`。本 staging 目录没有写入参考仓库。原创代码与文档（`README.md`、`*.py`、`*.txt`、`*.md`）按 `MITNC-1.0 (No Claude)` 提供。原创数据与结构化元数据 JSON（`results.json`、`sources.json`、`word-counts.json`）按项目 `DATA-LICENSE.md` 的 `CC BY 4.0` 提供。第三方论文、代码和数据列出固定链接、哈希与必要短摘抄，不重新授权。调查由 Codex GPT-6.3 Astra 完成，未使用 Claude。

### 附件清单

- `evidence/verify_apps_topk.py`：标准库 AST 见证脚本，运行时读取外部固定提交。
- `evidence/results.json`：脚本实跑结果、官方输出和最佳候选对照。
- `evidence/sources.json`：来源 URL、版本、页码、代码位置、哈希和许可拆分。
- `evidence/check_word_counts.py`：八段正文与末尾摘抄标题校验脚本。
- `evidence/word-counts.json`：八段正文字数核验，前七段有限额（CC BY 4.0）。
- `evidence/dedup-proof.txt`：本地、在线登记库和全部 PR 的四重查重记录。
- `evidence/LICENSE.txt`：本次附件的许可声明。
- `evidence/share-card.txt`：独立分享文案。
- `evidence/interactive-card-record.md`：复制卡校验及待复测说明。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/hendrycks/apps/blob/362aedc3c71cd7d9bd2fc96a6c80e11dbc38c7a5/eval/test_one_solution.py#L43-L44
定位 362aedc，test_one_solution.py 第 43–44 行
批注 同一题的整个结果数组进入均值和全通过判断，没有先选一个程序。
~~~
        per_prob_res.append(np.mean(problem_results > 0))
        all_correct.append(⟦np.all(problem_results > 0)⟧)
~~~
