## 一句话标题

Decision Transformer 旧版追加轨迹时会漏掉刚好够预算的一条

## 一分钟读懂

研究者把轨迹按回报从高到低排列，取一部分时间步训练。程序先无条件选中回报最高的一条，再看剩余预算。假设前两条各有 2、3 步，预算 5 步，旧版只取 2 步，修复版取满 5 步。但预算只有 1 步时，两版都会先取 2 步。

## 原说法

论文第 8 页 §5.1 把 %BC 定义为按 episode return 排序后取数据中前 X% 的 timesteps。官方代码注释也把该分支写成只训练 top pct_traj 轨迹。`pct_traj=1` 时目标就是全部时间步，当有多条正长度轨迹时，追加最后一条恰好达到总长度，不应被排除。

## 动手核对

按回报从高到低，三条轨迹分别有 2、3、7 步。先取第一条，再按累计步数小于预算或小于等于预算两种规则追加。预算分别为 1、5、6、12 步时，总共能取几步？

## 核对结果

两版都先取 2 步。预算 1 时都超出 1 步。预算 5 时旧版取 2 步，修复版取 5 步。预算 6 时都取 5 步。预算 12 时旧版只取 5 步，修复版取满 12 步。

## 证据边界

修复只改变第二条及以后轨迹恰好达到预算时的处理。首条无条件保留，可能是为保证训练集非空。未重跑原始数据和训练，不能推断论文表 3 的分数变化。

## 来源定位

https://arxiv.org/pdf/2106.01345v2 第 8 页 §5.1、第 19 页 §A.2.2。旧版 https://raw.githubusercontent.com/kzl/decision-transformer/f04280e3668a992c41b38bdfb6b6181d61b4dc52/gym/experiment.py 与修复版 https://raw.githubusercontent.com/kzl/decision-transformer/e2d82e68f330c00f763507b3b01d774740bee53f/gym/experiment.py 的第 106–113 行。

## 调查记录

### 复核方法

从 arXiv API 固定论文 v2，下载 PDF 后用 `pdftotext -f 8 -l 8` 与 `pdftotext -f 19 -l 19` 核对章节和页码。论文 PDF SHA-256、缺陷版与修复版 `gym/experiment.py` SHA-256 见 [evidence/source-hashes.txt](evidence/source-hashes.txt)。源码缺陷版固定为 f04280e3668a992c41b38bdfb6b6181d61b4dc52，修复版为 e2d82e68f330c00f763507b3b01d774740bee53f。

`witness.py` 只用 Python 标准库。它按 SHA-256 校验两个上游文件，用 `ast` 提取第 109 行的真实 `while` 节点，与原始初始化语句一起执行。输出记录了旧版 `<` 与修复版 `<=`、边界输入 `[2,3,7]`、排序索引 `[2,1,0]`、预算 1/5/6/12 及两版结果。原始输出见 [evidence/witness-output.txt](evidence/witness-output.txt)。这不是重写算法的模拟，未导入 PyTorch、Gym 或 NumPy。

### 反向检查与查重

预算 6 的正常对照排除了“所有输入都受影响”的解释。固定版本 PDF 只核对相关页，没有复制整页文本。原稿四重查重均以 Decision Transformer、kzl/decision-transformer、pct_traj 和标题关键词检索，结果见 [evidence/dedup-proof.txt](evidence/dedup-proof.txt)，均为零命中。来源 HTTP 状态见 [evidence/source-http-status.txt](evidence/source-http-status.txt)。

### AI 与公开范围

OpenAI Codex（GPT-6.3 Astra）完成检索、固定版本下载、AST 见证和撰稿。没有调用 Claude，本轮只在本地复核。原创脚本与文档按 Paper Broadside MITNC-1.0，原创核对结果按 CC BY 4.0。

### 附件

- [evidence/witness.py](evidence/witness.py)　标准库 AST 见证脚本，在线固定源码并输出边界对照。
- [evidence/witness-output.txt](evidence/witness-output.txt)　上述脚本的原始 JSON 输出。
- [evidence/source-hashes.txt](evidence/source-hashes.txt)　论文与源码版本、页码、行号和 SHA-256。
- [evidence/source-http-status.txt](evidence/source-http-status.txt)　公开来源 HTTP 状态核对。
- [evidence/dedup-proof.txt](evidence/dedup-proof.txt)　本地、在线登记库和全量 PR 查重记录。
- [evidence/interactive-card-record.md](evidence/interactive-card-record.md)　本版复制卡生成记录。
- [evidence/share-card.txt](evidence/share-card.txt)　本版复制证据卡原文。

### 对照与复跑

按上游提交记录核实修复版的父提交正是所测旧版。两版都直接提取第 106–108 行初始化和第 109 行循环，传入已经排好的索引与步数预算。预算 1 是合法下界，最高回报轨迹本身长 2。这条轨迹在比较前就被保留，改变循环比较符不能修复首条超预算的情形。

在投稿目录运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py`。默认联网读取固定源码，校验 SHA-256 后在内存中执行选定部分。标准输出与所附见证结果逐字节比对。

### 摘抄许可与核对范围

上游短摘抄及复制卡中的同一引文保留原许可与语境，不重新授权。未附完整源码或论文。原稿查重记录只对应当时的检索范围。本轮由 Codex（GPT-6.3 Astra）辅助核对、修订和复跑，复制卡由站点函数生成，待主代理浏览器复测。正文、摘抄、全部附件、互动、分享卡和利益关系须由投稿人本人确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/kzl/decision-transformer/blob/f04280e3668a992c41b38bdfb6b6181d61b4dc52/gym/experiment.py#L106-L109
定位 f04280e3，experiment.py 第 106–109 行
批注 先保留最高回报轨迹。追加下一条时，累计步数必须严格小于预算。
~~~
    num_trajectories = 1
    timesteps = traj_lens[sorted_inds[-1]]
    ind = len(trajectories) - 2
    while ind >= 0 and timesteps + traj_lens[sorted_inds[ind]] ⟦< num_timesteps⟧:
~~~
