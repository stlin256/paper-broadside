# DocVQA2026 的数字候选会让普通文本跳过相似度评分

## 一句话标题

DocVQA2026 的数字候选会让普通文本跳过相似度评分

## 一分钟读懂

文档问答允许文字答案有少量拼写差异。假设标准答案是 2024 reports，模型少写了末尾的 s，相似度仍有 11/12。固定脚本却把年份后的单词当成单位，直接判错。即使文字本身不带数字，另列一个数字候选也可能让这道题跳过文字评分。

## 原说法

论文把评测写成两级流程。数字与单位、日期和版本先严格匹配，其他答案使用去标点、转小写、去冠词后的 ANLS，论文给出的阈值为 0.9。官方 README 也把这套脚本称为本地评测器。

## 动手核对

输入 FINAL ANSWER: experiments，先只用 experiment 作标准答案，再把候选改为 ["experiment","2024"]。末尾多一个 s，相似度是 1−1/11。比较两次是否进入文本评分。另试 2024 report 对 2024 reports。

## 核对结果

单个文字候选时，10/11 超过实际传入的 0.9，答案通过。加入 2024 后，所有严格匹配都失败，程序直接判错。数字开头的单个文本例也被判错。换成严格命中 2024 时仍通过。

## 证据边界

两组模拟输入显示同一个提前返回分支。混合候选按逐项比较、取最佳文本匹配作对照，论文未必单列这种组合。没有逐题预测、候选分布或服务器版本，不能推算正式成绩。

## 来源定位

https://arxiv.org/pdf/2609.25055v1.pdf 论文 v1 第 6–8 页 §2.1，式（1）和阈值。 https://github.com/VLR-CVC/DocVQA2026/blob/f0cc620b040e159380a2d9476608c54b5a774178/eval_utils.py#L27-L136 数值解析见第 27–45 行，严格比较和候选汇总见第 70–120 行，文本评分见第 123–136 行。

## 调查记录

### 对照与复跑

第 109–120 行为整组候选保留一个数值标志。只有所有严格匹配均失败时，该标志才决定是否提前返回。见证记录实际调用，单独的 experiment 进入第 134 行，阈值为 0.9（函数内部用大于等于），加入数字候选后不再调用。直接命中数字候选则先在第 113 行返回。两个相似度都严格大于 0.9，不依赖等号边界。

从对应固定提交取得外部文件后，在投稿目录运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py --upstream eval_utils.py`。

### 核查主张

本次核对严格匹配均失败后，数值候选如何阻断普通文本的 ANLS 评分，分别考察数字开头的单条文本和含数字的混合候选。

### 版本与静态路径

论文实际下载了 `2609.25055v1.pdf`，`pdfinfo` 确认 17 页，`pdftotext -f 6 -l 8` 逐页确认 §2.1、式（1）和阈值均在第 7 页附近。论文 PDF SHA-256、代码 commit、`eval_utils.py` SHA-256 和公开 HTTPS 定位见 `evidence/source-check.txt`。代码 L33 的正则接受“数字开头+任意剩余文本”，L77–L85 先比较数值和剩余字符串，L115–L120 只要参考答案被正则解析出数字，严格分支失败后就返回 false，L123–L136 因而无法运行 ANLS。

### 最小反例和独立预期

预测抽取后是 `2024 report`，参考答案是 `2024 reports`。两者没有可识别的单位，按论文的层级应直接做文字归一化。归一化后只差一个末尾 `s`，编辑距离为 1，较长字符串长度为 12，ANLS 为 `1-1/12=0.916666666667`，高于论文写的 0.9。上游函数把两个字符串分别解析成数值 2024、单位 `report` 和 `reports`，比较单位失败，并在 L119–L120 返回 false。

### AST 见证

`evidence/witness.py` 只使用 Python 标准库。它通过 `--upstream` 读取外部固定文件，先校验 SHA-256，再用 `ast` 提取并执行真实的 `get_anls`、`is_string_correct`、`parse_magnitude_unit` 和 `evaluate_docvqa_prediction`。Levenshtein 与日期库只提供标准库替身，不改动上游函数体。用 `PYTHONDONTWRITEBYTECODE=1 python3 -S` 运行后，`evidence/witness-output.json` 记录 15 个对照全部通过，两组差异及文本评分调用轨迹。未执行全量验证集、未提交 RRC、未宣称排行榜变化。

### 四重查重

`evidence/dedup-proof.txt` 原样记录了原稿查重。`paper-broadside/data/cases`、`paper-broadside/submissions`、根路径 registry.json 和全部 375 条上游 PR 标题，对唯一主题词均为零命中。已有 ST-VQA 材料中的通用 DocVQA 交叉引用已人工检查，内容是另一问题，未复用其主张或证据。

### 互动证据卡

`evidence/interactive-card-record.md` 给出读者先算 ANLS、再查看代码输出的三步卡片记录。`evidence/share-card.txt` 是可单独传播的短文案。卡片随正文附上标明出处的短摘抄。

### 附件清单与许可

- `evidence/witness.py`，标准库 AST 见证脚本，原创代码，MITNC-1.0（No Claude）。
- `evidence/witness-output.json`，见证实跑结果，原创结构化数据，CC BY 4.0。
- `evidence/source-check.txt`，版本、页码、行号、HTTPS 定位和 SHA-256，原创记录，MITNC-1.0（No Claude）。
- `evidence/dedup-proof.txt`，四重查重原始记录，原创记录，MITNC-1.0（No Claude）。
- `evidence/word-counts.json`，正文长度核验，原创结构化数据，CC BY 4.0。
- `evidence/interactive-card-record.md`、`evidence/share-card.txt`，互动步骤和分享文案，原创文档，MITNC-1.0（No Claude）。
- `evidence/pr-draft.md`，建议 PR 标题与正文，原创文档，MITNC-1.0（No Claude）。
- `evidence/metadata.json`，投稿结构化元数据，原创 JSON，CC BY 4.0。
- `evidence/LICENSE-MITNC-1.0.txt`、`evidence/LICENSE-CC-BY-4.0.txt`，原创代码文档与 JSON 元数据分层许可说明。

不随稿提供上游文件、论文 PDF 或数据集。上游材料沿用原许可。OpenAI Codex（GPT-6.3 Astra）参与检索、推导、AST 见证、查重和写稿，未使用 Claude。本版复制卡和待测步骤见 `evidence/interactive-card-record.md` 与 `evidence/share-card.txt`。

### 短摘抄许可与卡片核验

上游短摘抄保留原许可与语境，不重新授权。复制卡中的同一摘抄也遵循原许可。正文和附件的原创许可仅适用于原创部分。本版由 Codex 复核，复制卡由仓库函数生成，待主代理浏览器复测。原稿查重和页码记录沿用原核查日期。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/VLR-CVC/DocVQA2026/blob/f0cc620b040e159380a2d9476608c54b5a774178/eval_utils.py#L119-L120
定位 f0cc620b，eval_utils.py 第 119–120 行
批注 任一候选被解析为数值且所有严格匹配都失败时，函数在文本相似度计算前返回。
~~~
    ⟦if gt_is_numeric:⟧
        return False, extracted_answer
~~~
