# CodeScope 用原语言名查询小写键，14 种标签的通过记录均触发报错

## 一句话标题

CodeScope 用原语言名查询小写键，14 种标签的通过记录均触发报错

## 一分钟读懂

CodeScope 用测试用例给生成的程序打分。评分器建表时把 C++ 变成 c++，计数时却用 C++ 查表。用官方 14 种标签分别构造一条含一个通过用例的记录，每种都触发找不到键的错误。失败记录跳过了这次查询。

## 原说法

论文 v3 第 6 页称程序合成采用 Pass@k，并在第 8 页 Table 4 报告 Pass@5。项目 README 给出执行后运行 `score_program_synthesis.py` 的评分步骤，评分器应按语言和难度输出统计。

## 动手核对

将语言标签设为 C++，分别测一条只有一个 PASSED 用例的记录、一条有失败用例的记录、一条 testcases 为空列表的记录。再测完全没有记录的空文件。把标签改成 c++，重复通过和空列表两种测试。

## 核对结果

C++ 的通过记录和空列表记录均触发 KeyError。失败记录和空文件都输出零。小写 c++ 的通过记录与空列表记录都计为一道简单题。空列表不执行循环，初始通过标志仍为 1。

## 证据边界

报错发生在原语言名与小写键不符且进入计数分支时。空列表仅用于核查控制流，未确认正式数据存在这种输入。历史运行若预先统一小写即可绕过，未据此重算论文表格。

## 来源定位

论文固定版 https://arxiv.org/abs/2311.08588v3 第 5–6 页 §3.2、第 8 页 Table 4。代码固定 commit https://github.com/WeixiangYAN/CodeScope/blob/148e7e9b9a9a362953c321fce09497d7492116c0/program_synthesis/evaluator/score_program_synthesis.py#L6-L22 （`score_program_synthesis.py:6–64`、`run_execeval.py:7–46`）。

## 调查记录

### 对照与复跑

第 14 行先将通过标志设为 1，第 15–18 行只有遇到失败才改成 0。主反例的每条记录都含一个 PASSED 用例。空文件不会进入第 12 行循环体，单条记录的空列表只跳过内层循环，仍在第 20 行查键。小写对照验证空列表确实进入计数。

从对应固定提交取得外部文件后，在投稿目录运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py --upstream score_program_synthesis.py`。

### 预期与最小反例

评分器先为支持语言建立字典，键来自每个标签的小写结果。只要没有发现失败用例，计数标志就保持为真。该分支使用输入记录的原始 `lang_cluster` 查字典。于是 `C++`、`JavaScript` 等键在首次通过记录时都不存在，而 `c++`、`javascript` 等小写键存在。失败记录不进入查表分支，因此是必要的反向对照。

### 固定版本与实测

仓库 `main` 在核查日仍指向 `148e7e9b9a9a362953c321fce09497d7492116c0`。`run_execeval.py` 只给记录增加 `exec_outcome` 并写回 JSONL，没有修改 `lang_cluster`。数据快照共 803 条记录，14 个语言值均保留大写或混合大小写。`evidence/witness.py` 只使用 Python 标准库，通过 AST 提取并执行固定上游的 `count_passed_problems`，先检查评分器 SHA-256，再运行正常对照、最小反例、全部官方标签、难度边界、重复题号、三个可选 accepted 文件、空输入、缺文件和坏 JSON。运行时设置 `PYTHONDONTWRITEBYTECODE=1`，未生成 `__pycache__`。

### 结果摘要

`evidence/witness-results.json` 记录了固定哈希和每个用例的异常类型、异常键或标准输出。全部 14 个官方标签的通过用例均为 `KeyError`，同一通过记录改成小写后可以计数。难度边界输出为 Easy 1、Hard 2，重复题号未重复计数，2701 被忽略。可选文件分支按原函数的去重和整数转换逻辑运行。

### 已查更正与限制

已查本地案件与投稿、线上 registry、上游全部 PR 标题，四项均无 CodeScope 或该评分器命中，原始记录见 `evidence/dedup-proof.txt`。上游仓库公开 Issue 只讨论 code repair 的输入格式和 automated testing 的另一处错误，没有发现本问题的修复。没有重跑模型、MultiCodeEngine 或论文实验，也没有把脚本崩溃换算成分数变化。

### 附件清单

- [`evidence/witness.py`](evidence/witness.py)　原创 Python 标准库 AST 见证脚本，MITNC-1.0（No Claude）。
- [`evidence/witness-results.json`](evidence/witness-results.json)　见证输出，原创结构化元数据，CC BY 4.0。
- [`evidence/witness-run.txt`](evidence/witness-run.txt)　与结果文件逐字节一致的标准输出，原创记录，CC BY 4.0。
- [`evidence/commands.txt`](evidence/commands.txt)　可执行命令和固定哈希，原创文档，MITNC-1.0（No Claude）。
- [`evidence/upstream-meta.txt`](evidence/upstream-meta.txt)　代码版本、位置和哈希，原创结构化记录，CC BY 4.0。
- [`evidence/dataset-profile.json`](evidence/dataset-profile.json)　数据计数、行号和哈希，原创结构化元数据，CC BY 4.0。
- [`evidence/paper-page-check.txt`](evidence/paper-page-check.txt)　PDF 版本、页码核对和哈希，原创记录，CC BY 4.0。
- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)　原稿四重查重命令及零命中结果，原创记录，CC BY 4.0。
- [`evidence/word-counts.json`](evidence/word-counts.json)　前七段字数核验，原创结构化元数据，CC BY 4.0。
- [`evidence/hash-guard-test.txt`](evidence/hash-guard-test.txt)　篡改输入时的哈希拒绝测试，原创记录，CC BY 4.0。
- [`evidence/cli-run.txt`](evidence/cli-run.txt)　隔离依赖桩后的公开 CLI 触发记录，原创记录，CC BY 4.0。
- [`evidence/LICENSE.txt`](evidence/LICENSE.txt)　分层许可声明，MITNC-1.0（No Claude）。
- [`evidence/share-card.txt`](evidence/share-card.txt) 与 [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md)　复制卡与待测步骤，MITNC-1.0（No Claude）。
- [`evidence/manifest.sha256`](evidence/manifest.sha256)　自排除 SHA-256 清单，原创结构化元数据，CC BY 4.0。

上游材料沿用原许可。原创代码和文档按 MITNC-1.0（No Claude）发布，原创结构化 JSON 按 CC BY 4.0 发布。调查、复算和起草使用 Codex GPT-6.3 Astra，未使用 Claude。

### 短摘抄许可与卡片核验

上游短摘抄保留原许可与语境，不重新授权。复制卡中的同一摘抄也遵循原许可。正文和附件的原创许可仅适用于原创部分。本版由 Codex 复核，复制卡由仓库函数生成，待主代理浏览器复测。原稿查重和页码记录沿用原核查日期。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/WeixiangYAN/CodeScope/blob/148e7e9b9a9a362953c321fce09497d7492116c0/program_synthesis/evaluator/score_program_synthesis.py#L19-L20
定位 148e7e9b，score_program_synthesis.py 第 19–20 行
批注 通过标志为真时用原语言名查表，第 9 行建表时则将键转成小写。
~~~
            if pass_flag:
                if result_content["src_uid"] not in ⟦record_dict[result_content["lang_cluster"]]⟧[0]:
~~~
