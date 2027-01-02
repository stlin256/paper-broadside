## 一句话标题

Ego3D-Bench 的 Qwen 运动题提示答 yes，评分却要 A

## 一分钟读懂

这套测试让模型根据多张图片判断运动情况。固定版 Qwen 脚本按类别要求回答 yes 或 no。选项是 A. yes 和 B. no 时，答案键却是字母。合成一条正确选项为 A 的运动题记录，按提示答 yes 得零分，答 A 反而得分。

## 原说法

论文第 4 页把运动推理列为 yes/no 题，第 5 页介绍准确率，第 7 页表 1 报告运动题成绩。Qwen 脚本把这类题交给多选评分器。

## 动手核对

合成一条记录，category 为 Ego_Centric_Motion_Reasoning，options 为 [A. yes, B. no]，GT 为 A。让 Processed_Pred 先取 yes，再取 A。两边转成小写后，哪次和答案键相同？

## 核对结果

非空选项写出 multi_choice 标签，该类别也确实进入多选评分。yes 与 a 不同，得 0。A 与答案键转小写后都是 a，得 1。单独清空选项会改变日志标签，该类别仍走多选评分。

## 证据边界

只核对固定 Qwen 路径中这类带 A/B 答案键的记录。空选项是假设对照。未运行模型，也未核实论文各模型的评分日志。若另有 yes/no 到 A/B 的转换，历史结果可能不同。

## 来源定位

https://arxiv.org/pdf/2509.06266v1 第 4、5、7 页。https://github.com/vbdi/Ego3D-Bench/tree/1c6342d91feda6f734f393d88dd9291acf4be632 的 models/qwen2.5_vl.py 第 70–79、119–129、136–140 行和 utils/eval.py 第 38–48、65–69 行。https://huggingface.co/datasets/vbdai/Ego3D-Bench/tree/60b13042271d14c223a980a773dadc58543a2d03/test 固定测试集。

## 调查记录

本案对象是 [Ego3D-Bench](https://github.com/vbdi/Ego3D-Bench)，方向为多视角三维视觉与视觉语言评测。调查固定了官方仓库提交 `1c6342d91feda6f734f393d88dd9291acf4be632`，并下载论文 `2509.06266v1` 后用 `pdftotext -f P -l P` 逐页核对第4、5、7页。上游文件的原始 SHA-256、数据文件 SHA-256、页码摘要和 URL 集中在 [evidence/sources.json](evidence/sources.json)，页码操作记录在 [evidence/paper-page-check.txt](evidence/paper-page-check.txt)，代码行位置在 [evidence/source-locations.txt](evidence/source-locations.txt)。

数据核对只保留聚合事实，不发布题面、图片或原始行。[evidence/dataset-facts.json](evidence/dataset-facts.json) 记录固定 Arrow 文件的哈希、总行数、三个核对类别的 3,485 行、选项模式和答案键。所有这三类的选项模式都是 A. yes、B. no，答案标签只有 A、B。

可执行见证是 [evidence/witness.py](evidence/witness.py)。它只使用 Python 标准库，先校验 `utils/eval.py` 的 SHA-256，再用 AST 提取并执行真实的 `extract_number_from_answer_tag_mult_choice`、`eval_multi_choice` 和第45行比较表达式。它覆盖带标签正常对照、大小写对照、无标签输入、缺失标签、空输入、四行混合日志和空文件异常。运行结果落在 [evidence/witness-results.json](evidence/witness-results.json)，运行时使用 `PYTHONDONTWRITEBYTECODE=1`，没有生成 `__pycache__`。

四重查重原样记录在 [evidence/dedup-proof.txt](evidence/dedup-proof.txt)。本地 `paper-broadside/data/cases` 与 `paper-broadside/submissions`、线上 registry 根路径、以及全部历史 PR 标题均对 Ego3D-Bench、Ego3D、选定 slug 和该失配措辞零命中。

附件清单

- `evidence/witness.py` 是原创核对脚本，MITNC-1.0（No Claude）。
- `evidence/witness-results.json` 是本次运行结果，MITNC-1.0（No Claude）。
- `evidence/sources.json`、`evidence/dataset-facts.json` 是原创结构化元数据，CC BY 4.0。
- `evidence/paper-page-check.txt`、`evidence/source-locations.txt`、`evidence/dedup-proof.txt` 是原创调查记录，MITNC-1.0（No Claude）。
- `evidence/word-counts.json` 是原创字数核验元数据，CC BY 4.0。
- `evidence/share-card.txt`、`evidence/interactive-card-record.md` 是本版复制卡及生成记录，MITNC-1.0（No Claude）。

AI 使用披露

本调查由 Codex GPT-6.3 Astra 辅助检索、固定版本下载、AST 见证脚本编写、实跑和文稿整理，未使用 Claude。

### 对照与复跑

同一条合成记录的 `category=Ego_Centric_Motion_Reasoning`，`options=["A. yes", "B. no"]` 非空，`GT=A`。见证从固定 Qwen 文件提取提示选择、预测清洗、日志字典及分支语句。第 76–77 行要求 yes/no，第 119–120 行把模拟回复清洗为 `Processed_Pred=yes`，第 125 行写 `Question_Type=multi_choice`。第 136–140 行另按类别选择评分器，见证将该布尔值传入真实 `eval_logs`，由 `eval.py` 第 65–67 行进入多选评分，第 45 行比较 yes 和 a。只把回复换为 A 即命中。空选项仅为反向对照。没有调用 Qwen 推理。原四行混合日志用于单测评分器，不代表数据集准确率。

在投稿目录运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py`。默认联网读取固定源码，校验 SHA-256 后在内存中执行选定部分。标准输出与所附见证结果逐字节比对。

### 摘抄许可与核对范围

上游短摘抄及复制卡中的同一引文保留原许可与语境，不重新授权。未附完整源码或论文。原稿查重记录只对应当时的检索范围。本轮由 Codex（GPT-6.3 Astra）辅助核对、修订和复跑，复制卡由站点函数生成，待主代理浏览器复测。正文、摘抄、全部附件、互动、分享卡和利益关系须由投稿人本人确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/vbdi/Ego3D-Bench/blob/1c6342d91feda6f734f393d88dd9291acf4be632/utils/eval.py#L45
定位 1c6342d9，eval.py 第 45 行
批注 多选评分直接比较提取后的预测与小写答案键。
~~~
        if extract_number_from_answer_tag_mult_choice(data["Processed_Pred"])==⟦data["GT"].lower()⟧:
~~~
