# 新主张 · https://proceedings.neurips.cc/paper_files/paper/2023/file/622afc4edf2824a1b6aaf5afe153fa93-Paper-Conference.pdf

## 一句话标题

NLGraph 的同一条错误路线，正着走判对，倒着走判错

## 一分钟读懂

沿着双向道路走过所有站点，每站只能去一次。如果最后一步折返，路线就会漏掉一站。把这条路线倒过来走，同样会漏站。我们在 NLGraph 的 350 张标准图上各构造了一条这样的错答。公开程序正着读全判对，倒着读全判错。它核对了最后一步有没有路，却漏查了终点是否去过。这个差异会改变单条答案的得分，模型实际出现多少次这种错误还未知。

## 原说法

NLGraph 的第七项任务要求模型在无向图上找出一条哈密顿路径。相邻节点之间必须有边，每个节点恰好经过一次。论文说题目保证有解，用外部程序核对答案（Wang et al. 2023，第 4 页）。

## 动手核对

标准集简单题第 0 图有 0 到 4 五个站，双向道路连接 0 与 1、0 与 2、0 与 4、1 与 2、1 与 3、3 与 4。对照甲 0→4→3→1→3 和乙 3→1→3→4→0，逐步检查有没有路，圈出各自重复和漏掉的站。按题意，两条各该得几分？

## 核对结果

两条都能走通，都重复了 3、漏了 2，均应得 0 分。固定答句和末尾英文句点，公开程序实测甲得 1、乙得 0。把每题参考路线的最后一步改为原路退一步，350 题正向全得 1，反读全得 0。保留正确路线时，两个方向都通过了全部 350 题。

## 证据边界

本次运行公开版本的三个判分函数，错答由参考路径改写。倒过来后，重复点落在程序会查重的位置。论文实验可能用了其他版本或额外校验。缺少当时的逐条模型输出，无法据此重算论文分数或判断排名变化。

## 来源定位

https://github.com/Arthur-Heng/NLGraph/blob/a369f32341c16aaad9d84e7ab835aa3376df1cc3/evaluation/hamilton.py#L110-L151 第 110 至 151 行判分。同版 NLGraph/hamilton/graph/easy/standard/graph0.txt 与 main.json 第 0 项。https://proceedings.neurips.cc/paper_files/paper/2023/file/622afc4edf2824a1b6aaf5afe153fa93-Paper-Conference.pdf#page=4 NeurIPS 2023 第 4 页表 1、任务 7（Wang et al. 2023）。

## 调查记录

### 运行材料和计分口径

本次在 2026 年 12 月 30 日核对公开资料。

[会议版论文](https://proceedings.neurips.cc/paper_files/paper/2023/file/622afc4edf2824a1b6aaf5afe153fa93-Paper-Conference.pdf#page=4)表 1 中，哈密顿路径标准集有 150 道简单题和 200 道难题（Wang et al. 2023）。本次覆盖这 350 道，无扩展集。这里的标准集指原始图目录 standard，不能把 350 条都当成监督微调的测试样本。

固定作者仓库提交 [a369f32](https://github.com/Arthur-Heng/NLGraph/tree/a369f32341c16aaad9d84e7ab835aa3376df1cc3)。逐题从 [standard 的原始图](https://github.com/Arthur-Heng/NLGraph/blob/a369f32341c16aaad9d84e7ab835aa3376df1cc3/NLGraph/hamilton/graph/easy/standard/graph0.txt)构图，与 [main.json](https://github.com/Arthur-Heng/NLGraph/blob/a369f32341c16aaad9d84e7ab835aa3376df1cc3/NLGraph/hamilton/main.json) 同难度同序号题目的节点和无向边逐一核对，350 张图全部吻合。另按题意检查参考答案，要求长度等于节点数，经过的节点集合等于全图节点集合，且每对相邻节点间有边。350 条全部满足。

[公开入口](https://github.com/Arthur-Heng/NLGraph/blob/a369f32341c16aaad9d84e7ab835aa3376df1cc3/evaluation/hamilton.py#L153-L197)把输出转成小写后交给 evaluate。日志第 105 行的 Acc 按返回值等于 1 计数。脚本校验文件摘要，提取未改动的 check、process_ans、evaluate 三个函数，在本地沿同一调用顺序计分。入口第 172 行的目录拼作 NLgraph，本次按仓库实际的 NLGraph 读取，未运行模型请求或完整命令行。

### 为什么倒过来会变分

以第 0 图为例，参考路线是 0→4→3→1→2。把最后的 2 换成 3，路线便从 1 折回刚经过的 3。反读这条错答，每一步只是调换了行进方向，所有道路仍然存在。

[check 第 110 至 122 行](https://github.com/Arthur-Heng/NLGraph/blob/a369f32341c16aaad9d84e7ab835aa3376df1cc3/evaluation/hamilton.py#L110-L122)先看长度和每一步的连边，随后比较节点是否重复。内层循环的上界是 len(solution) 减一，且 Python 的 range 取不到上界。因此五站路线只比较前四站。甲的前四站各不相同，乙的前四站已经出现两次 3。

先固定格式。main.json 中的原答案以数字结尾，process_ans 在读到非数字时才把上一段数字写入列表。按原样转小写，350 条都漏读了末点，得 1 分的有 0 条。主实验一律在相同答句后加一个英文句点，让程序读完全部节点。所有正反对照只改变节点顺序。

### 改最后一站的全部对照

对每条正确参考路线保留前面所有站，把末站替换成已出现过的每个站，各试一次。每次都漏掉原终点，同时有一个重复点。这样得到 4,060 个错误序列。下表分母是序列数，每条序列分别按正反方向各评一次。

| 输入条件 | 序列数 | 正向判对 | 反向判对 | 换向后得分改变 |
| --- | ---: | ---: | ---: | ---: |
| 正确参考路线，加句点 | 350 | 350 | 350 | 0 |
| 末站改错，最后一步仍有边 | 1,941 | 1,941 | 158 | 1,783 |
| 末站改错，最后一步没有边 | 2,119 | 0 | 0 | 0 |

其中 350 条折返错答都属于第二行。另有 158 条虽然末站改成了起点，却仍能走通。此时首尾相同，反读也会把第二次出现的节点留到末尾，两向都被收下。这解释了为何任意换尾和固定折返的反向通过数不同。这里仅穷举了每题一条参考路线的末站替换，序列共享原题，不能把误判比例当成模型输出上的错误率。

### 只让查重范围多包含一站

再在内存里做一次对照，只将 check 中第二个节点的比较范围从 range(i+1, len(solution)-1) 改成 range(i+1, len(solution))，保留原有的读数、连边和长度检查。350 条正确路线分别正反读，700 次均通过。4,060 条换尾错答也分别正反读，8,120 次均被拒绝。这是本次本地修改的结果，未改动上游文件。数字结尾时漏读末点是另外一件事，本对照仍保留句点。

### 复算步骤和附件

使用 Python 3.12.16 与 NetworkX 3.4.2。将上述固定提交解压至本地目录 NLGraph，使该目录直接包含 evaluation 和 NLGraph 两个子目录。在本文所在目录执行以下命令，将首条输出与汇总附件比对。第二条可查看每张图的结果。

```sh
python evidence/audit.py /path/to/NLGraph
python evidence/audit.py /path/to/NLGraph --rows
```

[audit.py](evidence/audit.py) 是本次编写的复算脚本，按 MITNC-1.0 提供。[results.csv](evidence/results.csv) 是脚本生成的分难度汇总，按 CC BY 4.0 提供。raw_pass 记录原样回答的通过数，valid 和 backstep 对应正确路线和折返，adj 和 gap 对应换尾后最后一步有边和无边。n 为序列数，fwd 和 rev 为两向通过数，flips 为换向后得分改变的序列数。extended_valid 与 extended_invalid 记录扩大查重范围后，正确路线和换尾错答两个方向合计的通过次数。第三方程序和题库只链接，保留[原许可](https://github.com/Arthur-Heng/NLGraph/blob/a369f32341c16aaad9d84e7ab835aa3376df1cc3/LICENSE)。

### 查重、反证与披露

检索登记库及截至第 211 号的投稿，核对[作者仓库的公开讨论](https://github.com/Arthur-Heng/NLGraph/issues?q=is%3Aissue)与[该文件的提交记录](https://github.com/Arthur-Heng/NLGraph/commits/main/evaluation/hamilton.py)，用 NLGraph、Hamilton、last node、evaluation script 等词查找英文网页和论文，未见报告这项换向实测。OpenReview 讨论页受访问验证限制，未能逐条查阅。检索不足以确定首发。

若在同一提交、同一图及相同句点格式下，两条样例得到相同分数，应重新核对本次复算。若原实验另有全节点校验，则需要以该流程判断实际影响。OpenAI Codex（GPT-6）参与选题、检索、编程、运行和撰稿。各组对照共享作者的图与程序，属于同一来源的复算。操作者的利益关系与授权见 PR 确认项。
