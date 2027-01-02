# 新主张 · FaithBench（NAACL 2025）· 一致样本二值化错判

## 一句话标题

FaithBench 把无标注的一致样本写成了负类

## 一分钟读懂

FaithBench 评估摘要是否忠实。按论文分组和脚本映射，一致样本应与良性偏差同为正类 1。固定脚本却在合并后的标签集合为空时直接返回 0，并把它写进样本。发布数据中有 175/750 条没有标注。这是查到的空标注覆盖量，不能据此断定论文评测错标了多少条。

## 原说法

论文第 3.3 节说样本级二分类将 Unwanted、Questionable 视为负类，Benign、Consistent 视为正类。脚本把负类映射到 0，正类映射到 1。其注释将合并标签为空的样本称为一致，故无标注时预期为 1。

## 动手核对

用 worst 聚合，将 Questionable、Unwanted 及其两个子类列为负类。依次试无标注、有标注但标签列表全空、Unwanted 和 Benign。对照辅助函数的返回值与写入样本的标签。

## 核对结果

替身执行固定代码，四组返回值和写入值均依次为 0、0、0、1。无标注按一致类应为 1。有标注但标签全空的合成输入也走提前返回分支。发布数据 750 条中查到 175 条无标注。

## 证据边界

175/750 仅为空标注覆盖量，不能当作全部错标数。合成输入用于验证条件，未验证数据格式是否允许它。未确认论文表 2 使用了这份脚本，也未重跑检测器或排名。

## 来源定位

[论文 PDF](https://aclanthology.org/2025.naacl-short.38.pdf) SHA-256 `3445fcdd204ce5f61cfd1fca1d73c0323e35a7ae9a7a8071a1d1df5788e47778`；印刷页 449–452（PDF 第 2–5 页，§2.2、§3.1、§3.3 与表 2）。[固定提交](https://github.com/vectara/FaithBench/tree/cf89797d82812c23b5d5e5c121f1d9b8983bbbce) `scripts/binarize.py` 第 17–73 行，SHA-256 `8d89ef1272ff03605bbd710ef5b56753238ee8c480eae64a6416601d39955562`。

## 调查记录

### 复核主张与预期

论文第 3.3 节把二分类负类定义为 Unwanted+Questionable，正类定义为 Benign+Consistent。对固定配置 `hallucinated_classes=[Questionable, Unwanted, Unwanted.Intrinsic, Unwanted.Extrinsic]`，预期可写为 `expected = 0 if pooled_label in hallucinated_classes else 1`。空标注代表 Consistent，因此预期为 1。

### 固定版本与代码路径

- 论文：FaithBench，NAACL 2025，固定 PDF SHA-256 记录在 `evidence/pdf-fetch.txt`。
- 代码：`vectara/FaithBench` 提交 `cf89797d82812c23b5d5e5c121f1d9b8983bbbce`，目标函数 `get_sample_level_label` 第 17–58 行。第 23–28 行合并各条标注的标签并去重。第 30–31 行遇到空集合即返回 0，绕过第 55–56 行的类别映射。第 67–72 行把返回值直接写入文本对的 label 字段。
- 数据：同一提交的 15 个发布 batch 共 750 条，其中 175 条 `annotations=[]`。复查其余 575 条，未查到有标注却全部标签列表为空的样本。175 仅描述空标注覆盖量，不能由此反推论文实际错标总数。只保留计数，不分发第三方数据，详见 [evidence/data-probe.txt](evidence/data-probe.txt)。

### 见证执行

[evidence/witness.py](evidence/witness.py) 在线拉取固定提交源码，校验 SHA-256，用 Python 标准库 `ast` 提取并执行上游 `get_sample_level_label` 和 `binarize_sample`，用标准库替身承接样本、标注、枚举与输出对象。正常对照是 Unwanted、Benign 与混合标签；触发反例是空标注。另构造两条标注的标签列表均为空的合成输入，只断言该路径返回并写入 0，不把合成输入当作已发布样本或为其指定论文标签。原始 JSON 输出在 [evidence/witness-output.txt](evidence/witness-output.txt)。

### 查重、复制文案与未做项

四路查重命令和结果在 [evidence/dedup-proof.txt](evidence/dedup-proof.txt)，本地 `data/cases`、`submissions`、在线 registry、全量 GitHub PR 的候选标题和关键词均为零命中。本版复制文案由站点格式化函数生成，待主代理浏览器复测。记录见 [evidence/share-card.txt](evidence/share-card.txt) 与 [evidence/interactive-card-record.md](evidence/interactive-card-record.md)。未重跑论文检测器、LLM、表 2 或榜单，也未寻找未公开的下游脚本。

### 附件清单、许可与 AI 参与

- [evidence/dedup-proof.txt](evidence/dedup-proof.txt)：四路查重的完整命令和零命中结果，原创调查记录，按 MITNC-1.0 提供。
- [evidence/pdf-fetch.txt](evidence/pdf-fetch.txt)：论文与固定源码的下载、版本和 SHA-256 记录，不含 PDF 或上游源码，按 MITNC-1.0 提供。
- [evidence/witness.py](evidence/witness.py)：标准库 AST 见证脚本，在线读取上游文件，不再分发上游源码，原创部分按 MITNC-1.0 提供。
- [evidence/witness-output.txt](evidence/witness-output.txt)：脚本原始输出，不含个人信息或凭据，按 CC BY 4.0 提供。
- [evidence/data-probe.txt](evidence/data-probe.txt)：固定提交数据的计数摘要，不含第三方数据正文，按 CC BY 4.0 提供。
- [evidence/share-card.txt](evidence/share-card.txt)：站点格式化函数生成的完整分享文本。
- [evidence/interactive-card-record.md](evidence/interactive-card-record.md)：本版复制文案校验与待复测项。

本文由 OpenAI Codex（GPT-6.3 Astra）与操作者协作完成选题、源码核对、复算与复制文案核验，未调用 Claude。原创文档和脚本按 MITNC-1.0，证据摘要按 CC BY 4.0；上游仓库材料保留其原有许可，本文不再分发第三方 PDF、源码文件或整页文本。

### 本版许可与核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅供核对，不重新授权。本次由 Codex 修订、复算并生成分享卡。正文、摘抄、全部附件、互动步骤和分享卡的本人核对范围及利益关系以投稿人实际声明为准，本记录不代为确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/vectara/FaithBench/blob/cf89797d82812c23b5d5e5c121f1d9b8983bbbce/scripts/binarize.py#L30-L31
定位 cf89797d，binarize.py 第 30–31 行
批注 合并标签为空时提前返回 0，注释将样本称作一致。
~~~
    if len(labels) == 0:
        ⟦return 0⟧ # the sample is consistent
~~~
