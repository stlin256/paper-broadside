# 新主张 · https://aclanthology.org/2024.acl-long.172/

## 一句话标题

LongBench 补代码实测：网址照抄得 0 分，少写一个斜杠得 99 分

## 一分钟读懂

LongBench 想测 AI 读完一大段程序后，能不能接着写出下一行。论文说要跳过注释，也就是写给人看的说明。代码补全题集 RepoBench-P 第 199 条的参考答案里，有个用引号括起来的网址。网址中的两个斜杠属于地址，评分器却因此跳过整行。我们把这行原样交给公开程序，得了 0 分。只删一个斜杠，反而得了 99 分（满分 100）。这会让写得更准的答案得分更低。这里用参考答案做测试，论文中各模型的成绩受多大影响还不知道。

## 原说法

LongBench 论文第 4.1 节说，代码补全取模型回答中第一行非注释代码，按它与参考答案的文字相似程度评分。第 199 条是给网址创建对象的 Java 语句，整行没有注释。

## 动手核对

假设只交一行，其他字符都和第 199 条参考答案相同。甲照抄原网址 "http://example.org/foo"，乙写 "http:/example.org/foo"。先数两份各少几个字符。再按程序的规则划掉任何含连续两个斜杠的整行，连引号里也算。哪份还能拿去比对？

## 核对结果

甲少 0 个字符，却被整行跳过，程序拿空文本去比，实测 0 分。乙少 1 个字符，整行保留，实测 99 分。逐条原样提交 RepoBench-P 全部 500 条参考答案，492 条满分，8 条零分。其中 4 条的触发符号只出现在引号里。

## 证据边界

原样提交仍得零分的 8 条中，4 条有行尾注释，可能是程序有意跳过的。其余 4 条只有引号内的网址双斜杠或井号，各 2 条。真实回答可能有多行，程序会继续找下一行。缺少原实验逐题输出，无法据此改算论文成绩或排名。

## 来源定位

https://aclanthology.org/2024.acl-long.172.pdf#page=7 ACL 2024 第 3125 页左栏
https://github.com/THUDM/LongBench/blob/2e00731f8d0bff23dc4325161044d0ed8af94c1e/LongBench/metrics.py#L80-L87 取行与评分
https://huggingface.co/datasets/THUDM/LongBench/tree/5e628be450b7e67fb7ae6e201bd6d8f7056f7672 data.zip 内 data/repobench-p.jsonl 第 199 行（从 1 数）

## 调查记录

### 核查对象与可推翻条件

Bai 等，LongBench: A Bilingual, Multitask Benchmark for Long Context Understanding，ACL 2024，DOI 10.18653/v1/2024.acl-long.172。2026-12-30 查阅。[正式版](https://aclanthology.org/2024.acl-long.172/)第 3122 页表 1 的 6-2 行给出 500 题，第 3123 页说明预测下一行，第 3124 页表 3 的 Code 6-2 列报告各模型得分，第 3125 页左栏说明取行规则，第 3135 页列出补全提示。核对了原 PDF 表头、正文、表注及附录。[预印本](https://arxiv.org/abs/2308.14508)有 v1、v2，核读 v2（2024-06-19）PDF 第 7 页，同样要求选非注释行。以正式版为准。

问题限于原版 LongBench 的 RepoBench-P 普通测试集，考察提供给评分器的文本。若引号中的符号确实开启了注释、上游保证这类答案不会进入评分、评分时保留了该行，或后续恢复了相同得分，就撤回这条质疑。探索时也看过同用这一函数的 LCC 参考行，以下统计只取表 1 的 6-2，未混入 LCC、LongBench-E 或 LongBench v2。

### 由文字定义推导预期

论文没有给取行步骤编号公式。设 g 为非空、无注释的单行参考，E 为选出首个非注释行的操作。按常规语言语法，字符串内的双斜杠是数据，故 E(g) = g。逐字符编辑距离 d(g,g) = 0；只从网址删去一个斜杠得到 h，一次删除足够，长度差又要求至少一次编辑，所以 d(h,g) = 1。保留两行时，完全相同应满分，删字符不应更高。这个预期无需指定距离怎么换成百分制，99 是程序实测值。

### 版本与路径

- [运行说明](https://github.com/THUDM/LongBench/blob/2e00731f8d0bff23dc4325161044d0ed8af94c1e/LongBench/README.md#L131-L149)给出先预测再评测的命令。静态追踪 [pred.py](https://github.com/THUDM/LongBench/blob/2e00731f8d0bff23dc4325161044d0ed8af94c1e/LongBench/pred.py#L144-L177) 第 144–177 行，省略 `--e` 时读普通 test。[数据加载器](https://huggingface.co/datasets/THUDM/LongBench/blob/5e628be450b7e67fb7ae6e201bd6d8f7056f7672/LongBench.py#L99-L126)逐行保留 answers。配置 config/dataset2prompt.json 第 22 行拼入上下文、输入并要求补下一行。pred.py 第 44–50、55–95 行处理截断、生成和模型特定清理，跳过该任务的聊天模板，将 pred 和 answers 分开写出。这里没有通用的引号保护。未运行模型生成。
- 实测从预测文件开始。[eval.py](https://github.com/THUDM/LongBench/blob/2e00731f8d0bff23dc4325161044d0ed8af94c1e/LongBench/eval.py#L66-L109) 第 38–39、66–75、77–109 行按文件名分派，普通 scorer 对每题取各参考的最高分，再算 100 × 各题分数之和 ÷ 预测条数，保留两位小数。500 条各有一个非空参考，均无换行符 LF，保留原缩进及可能的回车。
- [metrics.py 第 80–87 行](https://github.com/THUDM/LongBench/blob/2e00731f8d0bff23dc4325161044d0ed8af94c1e/LongBench/metrics.py#L80-L87) 的 code_sim_score 去掉预测开头的换行，逐行找首个不含反引号、井号和双斜杠的行。三个条件看整行任意位置。找不到就用空串，参考侧保持原样。返回 fuzz.ratio(选中行, g) ÷ 100。该路径没有下游补偿。
- 核对了 [2024 年 2 月快照](https://github.com/THUDM/LongBench/tree/a0bd51ebf539f97a96c5bd86ef1ccaa38a9ad7e9)与本次提交，两版 metrics.py、eval.py 的 Git 文件对象分别相同，前缀为 657cf773、0a1d559c。[2023 年 8 月数据包](https://huggingface.co/datasets/THUDM/LongBench/tree/4a90f81c8db79f60c15f77dcd207a1099038c775)与本次版本的 LFS SHA-256 一致。历史快照支持路径可达，仍无法确定主表实际使用的本地版本和输入。

### 对照、实测和反证

| 输入条件 | 按文字规则预期 | 原程序实测（百分制） |
| --- | --- | --- |
| 自拟，预测和参考均为 `s="a/b"` | 相同，满分 | 100 |
| 只在双方引号内多放一个斜杠，均为 `s="a//b"` | 相同，满分 | 0 |
| 自拟，先一行 Java 注释，再写与参考相同的 x=1 | 选第二行，满分 | 100 |
| 第 199 条原样提交，含缩进共 81 字符 | 无需编辑，满分 | 0 |
| 只在第 199 条预测中删除一个斜杠，剩 80 字符 | 多一次编辑，不应更高 | 99 |

固定参考不动，绕过取行直接调用同一 fuzz.ratio，最后两项依次为 100、99。原入口却为 0、99，差异发生在取行。另做双行对照，首行含引号内双斜杠，第二行 x=1，参考为 x=1，程序给满分。可见多行输出还可能改用后面的内容，不必然归零。

全量原样回放为 100 × 492 ÷ 500 = 98.40，与 eval.py 一致。逐一回看 8 条零分参考，按压缩包内行号从 1 数。第 3、31、158、206 行有行尾注释，宽泛排除含注释的行可以解释。第 101、476 行的井号和第 199、246 行的网址双斜杠都在引号内。保守只计后一组为 4/500。第 199 行的 _id 前缀为 133da79079bf，输入末尾为 Java 测试方法的开头。这四行可直接对照引号位置。这里的 98.40 是构造输入的回放结果，不能拿 1.60 去修正任何模型分数。

[上游讨论 #96](https://github.com/THUDM/LongBench/issues/96)提出安装不同相似度后端可能改变分数。为排除此解释，用有、无 python-Levenshtein 的两个环境分别运行，表中结果、零分行号、汇总均相同。这个对照只覆盖本次输入。查阅 ACL 条目、预印本版本、上游 151 条 issue 和 PR 的标题及正文并查看 #96 回复，未找到专门解释引号内过滤的更正或作者回应。检索[登记库](https://stlin256.github.io/paper-broadside/registry.json)与当时 55 个开放 PR，相关 [#174](https://github.com/stlin256/paper-broadside/pull/174) 和 [#175](https://github.com/stlin256/paper-broadside/pull/175) 讨论合成任务，未见同一主张。

### 复跑与附件

下载[代码快照](https://github.com/THUDM/LongBench/archive/2e00731f8d0bff23dc4325161044d0ed8af94c1e.zip)并解压，保留原始换行。下载[固定数据包](https://huggingface.co/datasets/THUDM/LongBench/resolve/5e628be450b7e67fb7ae6e201bd6d8f7056f7672/data.zip)。以下在投稿目录内运行，将 CODE_DIR 换成解压后含 eval.py 的 LongBench 子目录，数据包路径按实际位置替换。用两个干净的 Python 3.12.14 环境，第二个另装 python-Levenshtein==0.28.0、Levenshtein==0.28.0 和 rapidfuzz==4.0.1。

```text
python -m pip install numpy==2.6.0 jieba==0.42.1 rouge==1.0.1 fuzzywuzzy==0.18.0 six==1.17.0
python -B evidence/check.py CODE_DIR data.zip
```

- [回放脚本](evidence/check.py)为本次编写，校验两个源码文件和数据包的 SHA-256，直接调用原函数并在临时目录运行原 eval.py。拟按 MITNC-1.0 公开。
- [实测输出](evidence/results.txt)为两次运行的标准输出，标注环境，去掉路径和依赖警告，仅含自拟对照、计数、行号和数值。拟按 CC BY 4.0 公开。第三方代码、论文和测试集仅链接原件。

由 OpenAI Codex（GPT-6.3 Astra）选题、推导、编写脚本、执行核查并撰稿。两次运行共享原始材料与方法，属于同一次自查。操作者的利益关系及公开授权待本人核对。要判断表 3 的影响，需取得原始逐题输出和实际配置，在固定相似度后端下只改取行规则，逐题配对重算。
