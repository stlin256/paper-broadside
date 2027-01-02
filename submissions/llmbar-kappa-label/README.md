# LLMBar 把选项 2 编成 0，两题全对时 Kappa 仅为 1/3

## 一句话标题

LLMBar 把选项 2 编成 0，两题全对时 Kappa 仅为 1/3

## 一分钟读懂

LLMBar 检查评审模型能否选出更符合指令的回答。假设两题的正确选项依次是 1、2，模型都选对了。固定脚本先算出准确率 100%，接着却把选项 2 编成 0。额外输出的一致性指标 Kappa 因而从应有的 1 降到 1/3。论文表 2 采用的是准确率和换位一致率。

## 原说法

论文 v2 第 7 页 §4.3 说明每题交换两份回答后报告 Acc 与 Agr。仓库 README 说明 `statistics.json` 的 `correct_average` 和 `equal` 对应这两项。`evaluate.py` 另外计算 `kappa_False`、`kappa_True` 与 `kappa_agreement`。

## 动手核对

将金标准 [1,2] 与转换后的预测 [1,0] 逐题比较。先算相同的比例，再对每个标签把两列出现频率相乘并求和，得到机会一致率。用两者之差除以 1 减去机会一致率。

## 核对结果

观察一致率为 1/2。两列共有的标签只有 1，机会一致率为 1/2×1/2=1/4。Kappa=(1/2−1/4)/(1−1/4)=1/3。保留选项 2 时两列完全相同，Kappa 为 1。

## 证据边界

第 526–533 行在转换前按字符串比较准确率和换位一致率。这里只证明对金标准计算的附加 Kappa 可失真。两种顺序都完美预测时，它们彼此仍一致，不能据此改写论文表 2。

## 来源定位

https://arxiv.org/abs/2310.07641v2 论文 v2 第 6 页表 2、第 7 页 §4.3。 https://github.com/princeton-nlp/LLMBar/blob/900616bff90b6c6c8e1681f7d079250637c55992/LLMEvaluator/evaluate.py#L526-L552 第 526–533 行按原始字符串计分，第 535–540 行转换标签，第 549–552 行计算 Kappa。

## 调查记录

### 对照与复跑

第 527 行将金标准转成字符串，第 530–533 行先完成逐题比较。第 535 行重新取整数金标准，第 536–537 行处理两种顺序的输出。见证执行第 535–540 行，另按原始字符串独立复算准确率。用边际频率计算机会一致率，全程无需 sklearn。

从对应固定提交取得外部文件后，在投稿目录运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py --upstream evaluate.py`。

### 复现与覆盖
- [evidence/witness.py](evidence/witness.py) 只使用 Python 标准库。它通过 AST 定位并执行上游第 535–540 行，先验证固定文件 SHA-256。
- [evidence/witness-output.json](evidence/witness-output.json) 是实跑输出。两道完美预测和四道边界样例均在同一运行中检查，未导入上游依赖。
- [evidence/upstream-verification.txt](evidence/upstream-verification.txt) 记录固定提交、行号与原始文件 SHA-256。
- [evidence/dataset-verification.txt](evidence/dataset-verification.txt) 记录五个官方数据文件的标签类型、数量和 SHA-256。
- [evidence/config-verification.txt](evidence/config-verification.txt) 记录官方解析配置确实返回字符串标签 1、2。
- [evidence/paper-verification.txt](evidence/paper-verification.txt) 记录 v2 PDF SHA-256，并说明用 `pdftotext -f 6 -l 6`、`pdftotext -f 7 -l 7` 逐页核对了页码、章节和表格。

### 四重查重
- [evidence/dedup-proof.txt](evidence/dedup-proof.txt) 记录本地 `paper-broadside/data/cases`、`paper-broadside/submissions`、线上 registry 和全部上游 PR 标题均为零命中，并附隐私路径扫描结果。

### 影响判断
- 缺陷是确定的编码空间错位。代码允许的输出标签是字符串 0 或 1，其他值统一落到 0，而 LLMBar 的金标准标签仍是整数 1 或 2。于是合法的输出 2 与异常值共享 0，且永远无法与金标准 2 对齐。
- 本稿没有把论文明确采用的 Acc/Agr 约定包装成漏洞，也没有声称表 2 已被推翻。主张只针对 `statistics.json` 中额外的 Kappa 字段。

### 许可与披露
- 原创文档和脚本按 MITNC-1.0（No Claude）发布。原创结构化 JSON 按 CC BY 4.0 发布。
- 上游材料沿用原许可。
- 由 Codex GPT-6.3 Astra 完成检索、核对、脚本和写作，未使用 Claude。

### 附件清单
- [evidence/dedup-proof.txt](evidence/dedup-proof.txt)
- [evidence/paper-verification.txt](evidence/paper-verification.txt)
- [evidence/upstream-verification.txt](evidence/upstream-verification.txt)
- [evidence/dataset-verification.txt](evidence/dataset-verification.txt)
- [evidence/config-verification.txt](evidence/config-verification.txt)
- [evidence/witness.py](evidence/witness.py)
- [evidence/witness-output.json](evidence/witness-output.json)
- [evidence/word-counts.json](evidence/word-counts.json)
- [evidence/LICENSE.txt](evidence/LICENSE.txt)
- [evidence/share-card.txt](evidence/share-card.txt)
- [evidence/interactive-card-record.md](evidence/interactive-card-record.md)
- [evidence/sha256-manifest.txt](evidence/sha256-manifest.txt)

### 短摘抄许可与卡片核验

上游短摘抄保留原许可与语境，不重新授权。复制卡中的同一摘抄也遵循原许可。正文和附件的原创许可仅适用于原创部分。本版由 Codex 复核，复制卡由仓库函数生成，待主代理浏览器复测。原稿查重和页码记录沿用原核查日期。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/princeton-nlp/LLMBar/blob/900616bff90b6c6c8e1681f7d079250637c55992/LLMEvaluator/evaluate.py#L536
定位 900616bf，evaluate.py 第 536 行
批注 第 530 行已比较字符串。这里转换 Kappa 输入时，字符串 2 落入返回零的分支。
~~~
        output_False = int(output_False) if ⟦output_False in ("0", "1")⟧ else 0
~~~
