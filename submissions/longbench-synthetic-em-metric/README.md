# 支持 · https://github.com/stlin256/paper-broadside/pull/174

## 一句话标题

LongBench 中文检索，写出两个不同段落编号也能拿半分

## 一分钟读懂

给模型 30 个段落和一段摘要，请它找出摘要说的是哪一段。LongBench 论文把这项成绩叫作精确匹配准确率。一份第三方存档里，有条回答写了两个不同的编号，只有一个正确。公开程序给了半分。把这半分加回去，就能看出它对 200 题总成绩的影响。程序可能想容纳说明文字。另用本机 Qwen 3.5 35B 实测三项共 600 题，每条都只有一个数字串。中文检索有 199 条仅因一个空格没能整串匹配。两批回答都不能还原论文当年的分数。

## 原说法

LongBench（ACL 2024）表 1 把去重计数、英文和中文段落检索都列为精确匹配准确率，各 200 题。附录要求中文检索按指定格式给出一个段落编号。表 3 的第 5-3 列报告各模型的中文检索成绩。

## 动手核对

看第三方存档的中文检索。第 167 行列了两个不同编号，其中一个正确。相连的数字算一个编号。程序按命中次数除以编号出现总次数给分。其余 199 题共得 1 分。先算 1 除以 2，再加 1。每得 1 分，总成绩增加 0.5 个百分点。若出现不同编号就不给分，成绩会少多少？

## 核对结果

原程序给第 167 行半分，200 题共得 1.5 分，成绩 0.75%。同一条里有不同编号就不给分，剩 1 分，成绩 0.50%，少 0.25 个百分点。剩下的第 175 行只有数字命中，连“段落”二字都没有。若去掉两端空白后要求整条回答与参考答案相同，成绩为 0%。

## 证据边界

两个数字也可能出现在解释、举例或编号列表里。本机只测了一个模型和一套设置，不能代表其他模型。存档缺少原始提示和题号，按参考答案和长度对齐。宽松计分可能是设计选择。多次平均或分母不同也能产生表中的小数。未取得表 3 原始回答，不能据此改判论文分数或排名。

## 来源定位

https://aclanthology.org/2024.acl-long.172.pdf 第4页表1、第6页表3、第16–17页提示
https://github.com/THUDM/LongBench/blob/26505c81c149b0b6232e9e1ae4e9bac2477f0397/metrics.py#L47-L78 三项计分
https://github.com/wenhaoli-xmu/tokenmix2/blob/b12a3880906c048772df83d07c2bbb7c94055249/pred/llama2-7b-chat.json/passage_retrieval_zh.jsonl#L167-L175 第167、175行

## 调查记录

### 什么会改变一题的分数

[论文正式版](https://aclanthology.org/2024.acl-long.172/)第 4 页表 1 标注 Accuracy (EM)，表注把 EM 解释为精确匹配。第 6 页 §4.1 说明解码和指标，表 3 的 5-1、5-2、5-3 是三项单项百分数。第 16–17 页依次给出去重计数、英中检索的提示。这些 PDF 页分别是印刷页 3122、3124、3134、3135。核对范围为普通 LongBench 的这三项，不含分长度统计的 LongBench-E 或后续的 LongBench v2。

每题只有一个参考答案。三种方法给分如下。

| 方法 | 一题如何得分 | 用途 |
|---|---|---|
| 公开程序 | 全部连续数字串中，等于参考数字串的次数占比。没有数字给 0 | 直接运行未改动代码 |
| 宽松对照 | 有数字且每次都命中才给 1，否则给 0 | 允许解释与重复，只去掉部分分 |
| 整串匹配 | 只去两端空白，整条回答等于参考答案才给 1 | 一种严格解释，要求指定格式 |

记一次回答的数字串总数为 m，命中次数为 h。原分为 h/m，m 为零时记 0。若数字只有一种，原分和宽松对照相同。只有 0 < h < m 时原分才多出一块部分分。原分与整串匹配的差距，还包括所有数字都命中、文字或重复次数却不合要求的回答。后者可能是附文，也可能是无关编号，不能自动算作语义正确。所有任务都先逐题评分再求均值，分母各自为 200。

自造两道计数题，正确答案都是 7。第一题回答 7，第二题同时给出 7 和 8，原程序算 (1 + 1/2) ÷ 2 = 75%，两种二元对照都是 50%。把第二题改成只答 8，三者均为 50%。另实测只重复两次 7 的单题，原程序和宽松对照均为满分，整串匹配为 0。三项都换成对应格式跑过，三版结果一致。数字串按出现次数计，7.0 会拆为两个，07 也不等于 7。

### 本机生成的 600 条

在生成前写入[本机方案](evidence/protocol-model.txt)。固定 [5e628be 数据](https://huggingface.co/datasets/zai-org/LongBench/blob/5e628be450b7e67fb7ae6e201bd6d8f7056f7672/data.zip)，从各文件第 1 行起，按同一行号交替跑三项。每项 200 个不重复题号，只有一个规范参考答案。保留每行首次成功保存的返回。即使达到长度上限或回答为空也纳入统计。前 5 题校准设置未变，计入各自 200 题。没有用正确性筛选或换参数。

模型为本机已有的 Ollama 0.40.26 中 qwen3.5:35b，Q4_K_M。用 26505c8 的原模板填入上下文和输入，未把参考项发给模型。每题重开单条用户消息，关闭思考、不用工具，种子 42，温度 0，上下文 65,536，最多生成 32 个 token。三任务使用同一设置，未做论文短窗口模型的中部截断。生成用本地接口，没有跑作者的 CUDA 推理脚本。评分用原程序。

| 本机任务 | 至少两个数字串 | 至少两种串 | 部分分 | 原程序 | 宽松对照 | 整串匹配 |
|---|---:|---:|---:|---:|---:|---:|
| 去重计数 | 0/200 | 0/200 | 0/200 | 44/200 = 22% | 22% | 22% |
| 英文检索 | 0/200 | 0/200 | 0/200 | 200/200 = 100% | 100% | 100% |
| 中文检索 | 0/200 | 0/200 | 0/200 | 199/200 = 99.5% | 99.5% | 0% |

本机 600 条都恰有一个数字串。只拒收含不同数字的回答，三项分数各变化 0 个百分点。这次没有观测到多数字带来的部分分。

中文检索的整串匹配却少了 99.5 个百分点。查回原输出，200 条均在“段落”和编号之间多了一个普通空格，参考答案和提示中的示例没有这个空格。看到结果后另做一次敏感性检查，整串比较只额外放行这一处的一个 ASCII 空格。三版都恢复 199 题，第 181 行仍答错。第三方中文组同样放宽后仍为 0%。因此整串匹配在这里会把格式差异全部算作答错，不能把这 99.5 个百分点解释为多猜答案的收益。

英文检索全部命中，另查了提示和数据。把参考项与题号清空，600 条格式化后的提示逐字未变。英中检索的上下文各自列出 30 种编号，400 条摘要里没匹配到相应的段落编号写法。这只能排除所查输入字段的直接拼入，不能判断模型训练时是否见过材料。

共保存 600 个不同的任务及行号组合，未丢行，未出现空白或长度上限停止。Ollama 报告的提示计数合计 6,525,065，单条最大 29,593，生成计数合计 2,408。客户端在累计保存 159、226、401、420、438、504、542 条时中断，均以同一设置续跑，核对已存请求摘要后跳过。保存行的进程内未见传输重试，但中断时尚未落盘的请求可能已到达服务，不能断言只发过 600 次请求。

模型清单的 SHA-256 为 3460ffeede5453ead027dbd2f821b12ad0aa3de54630971993babdb2165221f7。核查时同名默认标签已指向另一清单。[附件读法](evidence/GUIDE.md)列出与本机一致的公开清单入口、权重实读摘要和复算命令。600 条原输出按照说明序列化后的集合 SHA-256 为 a00ef10eba25bb72eb5cac3f52c938b23bdeb58522bf631dc30e187735dbda0c。这个摘要可比对另一次生成，无法替代逐项查原文。原回答不随稿分发。

### 另查第三方实际预测

[重合投稿 #174](https://github.com/stlin256/paper-broadside/pull/174)关注去重计数和表 3 中的 2.1%。本稿补充两个检索任务，以及实际出现频率和反例，沿用同一论文与评分代码，重叠部分不能当作独立证据。已查登记库、现有投稿、作者代码历史及公开模型和数据页。搜索含对应任务名的公开预测文件，每个查询只看前 80 项以内，非穷尽。在读取文件内容和分数前另记[存档方案](evidence/protocol-archive.txt)，选定一组三项齐全、路径名接近表内模型且未标增强方法的文件，没有按得分换组。

[第三方目录](https://github.com/wenhaoli-xmu/tokenmix2/tree/b12a3880906c048772df83d07c2bbb7c94055249/pred/llama2-7b-chat.json)名为 llama2-7b-chat.json。目录历史指向 2024-07-14 上传的结果。它不提供原始提示或题号。每项内的“参考字符串、长度”组合恰好有 200 种，逐行与固定数据一一对应，顺序也相同。这只能支持按这两个字段对齐，不能认证具体模型、输入内容、上下文长度或运行配置。没有取得或运行该模型权重。

| 第三方任务 | 至少两个数字串 | 至少两种串 | 部分分 | 原程序 | 宽松对照 | 整串匹配 |
|---|---:|---:|---:|---:|---:|---:|
| 去重计数 | 63/200 | 58/200 | 6/200 | 0.59% | 0% | 0% |
| 英文检索 | 82/200 | 79/200 | 7/200 | 4.12% | 2.50% | 0% |
| 中文检索 | 21/200 | 20/200 | 1/200 | 0.75% | 0.50% | 0% |

三版原分均与[该存档的汇总](https://github.com/wenhaoli-xmu/tokenmix2/blob/b12a3880906c048772df83d07c2bbb7c94055249/pred/llama2-7b-chat.json/result.json)逐项相同。三项总得分分别为 913/780、33/4 和 3/2 分。去掉部分分各少约 0.5853、1.625、0.25 个百分点。英文原值是 4.125%，Python 在这里保留两位得到 4.12%。存档各有 115、79、136 行没有数字，含 24、8、10 行空白，分母均保留。论文表 3 的 Llama2-7B-chat-4k 列示 2.1%、9.8%、0.5%。上述数据不能拿来替换它。

事后按文字形式再核了三组情况，只报行号和结构。

- 计数的 6 个部分分中，第 57、102、126 行只含数字、逗号和空白。英文检索的 7 个部分分中，第 31、63、136、154、155、156 行同时含表示格式和举例的英文词，可能在复述作答要求。不能把 14 条部分分都说成明确猜了多个答案。
- 中文检索第 167 行确有两处答案标记，分别指向不同段落。一个命中，原分 1/2。第 175 行唯一数字串命中却没有“段落”二字，原分 1。其余 198 行合计为零。1.5 ÷ 200 × 100 = 0.75%。宽松对照仍保留第 175 行，整串匹配两行都不收。
- 逐条数值和直接查原文件的步骤均见附件。上述结构支持一个可定位的部分分例子，不能据此判断模型有意给多个答案。

### 代码路径和版本

核对 [2023-08-29 的 5998677](https://github.com/THUDM/LongBench/tree/5998677d87ee7d0c1c6f3b694ee5813ae392cf25)、[2024-08-14 的 26505c8](https://github.com/THUDM/LongBench/tree/26505c81c149b0b6232e9e1ae4e9bac2477f0397) 和[主分支 2e00731](https://github.com/THUDM/LongBench/tree/2e00731f8d0bff23dc4325161044d0ed8af94c1e/LongBench)。前两版在根目录，第三版在 LongBench 子目录。三版 eval.py 的字节相同，metrics.py 的三项相关函数也逐字相同。以下行号取第二版。

1. 只作静态跟踪的推理路径。[提示第 18–20 行](https://github.com/THUDM/LongBench/blob/26505c81c149b0b6232e9e1ae4e9bac2477f0397/config/dataset2prompt.json#L18-L20)和[上限第 18–20 行](https://github.com/THUDM/LongBench/blob/26505c81c149b0b6232e9e1ae4e9bac2477f0397/config/dataset2maxlen.json#L18-L20)指定格式和长度。[pred.py 第 44–64、83–95 行](https://github.com/THUDM/LongBench/blob/26505c81c149b0b6232e9e1ae4e9bac2477f0397/pred.py#L44-L95)拼提示，必要时从中间截短，生成后做部分模型的后处理再保存，没有通用的单一编号校验。
2. 实际执行的评分路径。[eval.py 第 35–37、66–75、77–109 行](https://github.com/THUDM/LongBench/blob/26505c81c149b0b6232e9e1ae4e9bac2477f0397/eval.py#L35-L109)读取预测和参考，三项都不截首行。理论上会取多参考最高分，此处每条只有一个参考。[metrics.py 第 47–78 行](https://github.com/THUDM/LongBench/blob/26505c81c149b0b6232e9e1ae4e9bac2477f0397/metrics.py#L47-L78)在整个回答里找连续数字串，按次数相除。英文和中文检索先从规范参考取编号。
3. 对每版先执行未改的普通主入口，再仅把第 73 行的单项调用换为整串匹配，其他输入相同。逐条另调用 scorer，并用计数独立复算。用新进程直接执行原命令行也得到相同汇总。还用仅保留数字统计特征的虚构回答复放过三版，结果相同。这个最后的检查不证明原始输出长什么样。

### 反证与印刷数字

- 2026-12-30 通过认证 GitHub API 检查主分支 79 条提交、151 个议题条目（含 18 个 PR）、240 条会话评论、代码评论、标签和发布页。没有定位到三项按数字比例计分的专门勘误或表 3 逐题原始预测。不能排除其他渠道有说明。
- [议题 4](https://github.com/THUDM/LongBench/issues/4#issuecomment-1660130538)记录了中文检索数据修订。实读 2023-07-29 的包，200 条中文参考原为字符串，包成单元素列表后与本次内容一致。2023-08-01 的三份文件已与本次逐字节相同。[议题 6](https://github.com/THUDM/LongBench/issues/6#issuecomment-1660062770)提到曾只生成前 10 题，[当日修订](https://github.com/THUDM/LongBench/commit/e4424fdbab988559eb233a9456c1f02832a816cb)移除了截取。不能假设这次修订前的行为用于表 3。
- [议题 19](https://github.com/THUDM/LongBench/issues/19#issuecomment-1694551693)谈任务间平均，[议题 36](https://github.com/THUDM/LongBench/issues/36#issuecomment-1825279986)谈分类评分，均不能直接解释这三列。[议题 41](https://github.com/THUDM/LongBench/issues/41#issuecomment-1837911524)说明提示鼓励简短回答。[议题 55](https://github.com/THUDM/LongBench/issues/55#issuecomment-1969002012)、[61](https://github.com/THUDM/LongBench/issues/61#issuecomment-2009117448)及[66](https://github.com/THUDM/LongBench/issues/66)提示复跑可能受推理配置或模板影响。要求整串相等会惩罚合理附文，所以另列宽松对照。
- ACL 正式版与 arXiv 2308.14508 v1、v2 三项的 24 个单项数值一致。只考察八个模型各三项，排除 Avg 和 Overall。若每题只能对或错，单次 200 题等权平均，只可能以 0.5 个百分点递增，保留一位小数仍如此。5 格不符合该条件。Llama2-7B-chat-4k 的计数 2.1%、英文检索 9.8%，LongChat-v1.5-7B-32k 的中文检索 7.6%，XGen-7B-8k 的计数 2.1%，InternLM-7B-8k 的中文检索 0.9%。
- 这项算术排除的只是上述条件的组合。假设 4 个满分外加 1/5 分，除以 200 会得 2.1%。假设五次各 200 题，总共答对 21 次也会得 2.1%。另假设只计 195 题，4/195 以百分数保留一位也会得到 2.1%。没有证据断言表 3 采用其中哪一种。若能拿到原表的生成文件和聚合代码，或作者说明另有指标定义，应据此重核。

### 附件与披露

- [最初的自造对照方案](evidence/protocol-before-run.txt)、[本机模型方案](evidence/protocol-model.txt)、[第三方方案](evidence/protocol-archive.txt)均为各阶段开始前的本地记录，不具备外部时间戳。后加的文字形式、空格、提示检查和历史数据核对属探索性检查。
- [空格对照脚本](evidence/spacing.py)、[本机中文逐题](evidence/spacing.csv)、[第三方中文逐题](evidence/archive_spacing.csv)记录事后增加的格式检验，均与事前对照分开。只修改普通评分入口第 73 行，另验了错误编号、两个空格、制表符、前导零及双编号等反例。
- [生成程序](evidence/generate.py)、[调用三版上游](evidence/reproduce.py)、[标准库数字核验](evidence/check.py)、[按原始输入查数](evidence/audit_inputs.py)、[命令和列说明](evidence/GUIDE.md)。最快从本目录执行 python3 -I evidence/check.py。
- [本机逐题](evidence/rows.csv)和[三版汇总](evidence/scores.csv)，以及[第三方逐题](evidence/archive_rows.csv)和[三版汇总](evidence/archive_scores.csv)。只含编号和数值。来源与字节核对见[论文、代码和数据摘要](evidence/inputs.sha256)、[第三方文件摘要](evidence/archive.sha256)和[附件摘要](evidence/SHA256SUMS.txt)。附件不含题面、逐题标签、回答原文、权重或第三方程序。
- 保留初稿披露。“OpenAI ChatGPT 辅助选题、检索、推导、代码编写、实际执行和起草。三版使用同一组自造输入；非独立第三方复现，未完成独立人工科学复核。投稿者潜在利益关系待确认。”
- 本次使用 OpenAI Codex（GPT-6）辅助检索、开发、运行、改稿和自查。Qwen 3.5 35B 为被测模型。生成使用 AMD Radeon 8060S（gfx1151，共享内存，主机安装 ROCm 7.2.0），评分和核验用 CPU。未使用 Claude。AI 自查不构成人工独立复核。原创程序和文档按 MITNC-1.0，原创数据按 CC BY 4.0，第三方材料保留原许可。

### 摘抄复查与许可

2027-01-01（UTC）用留存回答重跑三版原程序和第 73 行的整串对照，另核对单空格变体。本机和第三方各 600 行分别复算，六份数表与附件逐字节一致。三处除法写法相同。第 53、65 行分别属于计数、英文检索，中文检索用第 77 行。复查上游议题、提交和论文版本，未找到能确定表 3 当年计分方式的新材料。

本次由 OpenAI Codex（GPT-6）用 CPU 复评、核对来源和自查互动卡。沿用上次在 AMD Radeon 8060S（ROCm 7.2）环境生成的预测，未重新推理。AI 自查不计作独立人工复核。[操作者对 b9d5f122 的声明](https://github.com/stlin256/paper-broadside/pull/175#issuecomment-8270101834)只覆盖当时的版本。

下方摘自 [metrics.py 第 77 行](https://github.com/THUDM/LongBench/blob/26505c81c149b0b6232e9e1ae4e9bac2477f0397/metrics.py#L77)。只去掉行首缩进并标出重点。原代码沿用[上游 MIT 许可](https://github.com/THUDM/LongBench/blob/26505c81c149b0b6232e9e1ae4e9bac2477f0397/LICENSE)，批注由本稿添加。

~~~text
MIT License

Copyright (c) 2023 THU-KEG & Zhipu AI

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
~~~

## 证据摘抄

### 原文 · 代码
来源 https://github.com/THUDM/LongBench/blob/26505c81c149b0b6232e9e1ae4e9bac2477f0397/metrics.py#L77
定位 26505c81，metrics.py 第 77 行，retrieval_zh_score。Copyright (c) 2023 THU-KEG & Zhipu AI，MIT
批注 第 72 行从整条回答里找出连续数字串。分母按出现次数计，重复也算。两个不同编号各出现一次，只有一个命中就得半分。没有数字得零。
~~~
final_score = 0.0 if len(numbers) == 0 else ⟦right_num / len(numbers)⟧
~~~
