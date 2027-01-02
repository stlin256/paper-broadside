# MMOCR 默认忽略符号时仍保留插入符 ^

## 一句话标题

MMOCR 默认忽略符号时仍保留插入符 ^

## 一分钟读懂

文字识别评分可以忽略大小写和符号。假设标准答案是 A，预测只在前面或后面多了一个 ^。MMOCR 的 WordMetric 默认过滤器会留下这个符号，两条都判错。改用自定义字符范围后，同样的比较可以通过。

## 原说法

代码文档将 `ignore_case_symbol` 定义为忽略字母大小写和符号，并把该模式标成默认评测口径。调用点随后用同一个正则清理预测和真值。

## 动手核对

将标准答案设为 A，在 ignore_case_symbol 模式下依次输入 ^A、A^、A。先用默认 valid_symbol，再换成只保留英文字母、数字和原中文区间的表达式，比较转小写、过滤后的结果。

## 核对结果

默认得到 ^a、a^、a，只有第三条匹配。自定义后都得到 a，三条都匹配。方括号开头的第一个 ^ 表示取反，后面三个 ^ 是字面字符，因此默认过滤器会保留它们。

## 证据边界

见证执行第 45 行的正则编译赋值，按第 69–77 行模拟归一化和比较。结论限于 WordMetric 默认参数下的忽略符号模式，用户可以更换过滤器。未重跑数据集或估计准确率变化。

## 来源定位

https://github.com/open-mmlab/mmocr/blob/966296f26ac34cf0e96d40ab4a0a94c9a697909a/mmocr/evaluation/metrics/recog_metric.py#L15-L77 WordMetric 的模式定义、默认参数和过滤步骤。第 131–149、232–249 行也有相同默认值。 https://arxiv.org/pdf/2108.06543v1 论文 v1 第 1–4 页，表 1 仅作文字识别背景。

## 调查记录

### 对照与复跑

第 40–45 行允许调用方传入 valid_symbol。见证对默认和自定义两种参数执行同一条编译赋值，再以相同方式处理预测和真值。还保留中间插入符、下划线、中文、空串与类型边界对照。

从对应固定提交取得外部文件后，在投稿目录运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py --upstream recog_metric.py --out evidence/witness-results.json`。

- 附件清单：`evidence/dedup-proof.txt`、`evidence/paper-page-check.txt`、`evidence/witness.py`、`evidence/witness-results.json`、`evidence/witness-run.txt`、`evidence/word-counts.json`、`evidence/pr-suggestion.txt`、`evidence/LICENSE.txt`、`evidence/share-card.txt`、`evidence/interactive-card-record.md`，以及 `metadata.json`。
- 查重结论：本地 `paper-broadside/data/cases` 与 `paper-broadside/submissions`、线上 registry、上游全部 PR 标题均为零命中，捕获时上游 PR 标题共 380 条。
- 版本与哈希：上游文件和固定 PDF 的 SHA-256 已写入来源定位与复现结果，未附上游文件或 PDF。
- 结构化元数据：`metadata.json`，许可为 CC BY 4.0。
- 原创文档与见证脚本：MITNC-1.0 (No Claude)。上游材料沿用原许可。
- 调查使用 Codex GPT-6.3 Astra，未使用 Claude。

### 短摘抄许可与卡片核验

上游短摘抄保留原许可与语境，不重新授权。复制卡中的同一摘抄也遵循原许可。正文和附件的原创许可仅适用于原创部分。本版由 Codex 复核，复制卡由仓库函数生成，待主代理浏览器复测。原稿查重和页码记录沿用原核查日期。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/open-mmlab/mmocr/blob/966296f26ac34cf0e96d40ab4a0a94c9a697909a/mmocr/evaluation/metrics/recog_metric.py#L41
定位 966296f2，recog_metric.py 第 41 行
批注 第一个插入符表示取反，标记范围里的三个插入符都按普通字符处理。
~~~
                 valid_symbol: str = '[^A-Z⟦^a-z^0-9^⟧\u4e00-\u9fa5]',
~~~
