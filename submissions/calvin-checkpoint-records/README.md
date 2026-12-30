# 新主张 · https://arxiv.org/abs/2112.03227v4

## 一句话标题

CALVIN 连测三个检查点，最高分不同的两段历史写出相同文件

## 一分钟读懂

训练机器人时会定期保存模型，这些存档叫检查点，方便挑出表现最好的版本。假设三份存档平均完成 5、1、3 步，另一轮只把第一份改为 2 步。CALVIN 的公开评测程序漏掉训练编号，最后两份结果文件连字节都相同。只看它们就无法知道哪轮曾经得过 5。上游已报告编号问题，本次比较了旧文件和修复后的新文件。成绩为人工构造，未测机器人或重算论文分数。

## 原说法

CALVIN 官方脚本支持连续评测多个训练检查点，在同一目录累计保存成绩，并报告表现最好的版本。默认命名形如 epoch=11.ckpt。核查预期是记录可以区分不同训练轮次，读者能从中找回最高分。

## 动手核对

在纸上写两行，甲是 5、1、3，乙是 2、1、3。先圈出各自最高分。现在每写一个数，就把它标成同一个名字 null。写下一份之前，同名旧记录只读最后一项，再把新项接到后面。两行各写三次，纸上最后各剩哪两个数？再次只读最后一项，还能找出两行不同的最高分吗？

## 核对结果

最后两行都剩 1、3，再读都只得到 3。实跑得到的两个结果文件逐字节相同。将待合并修复从第一份起用于新文件，最高分分别为 5 和 3。事后给两份旧文件各追加编号 44 的 2 分，仍无法区分这两段历史。

## 证据边界

真实执行命名、文件选择和存档程序，模型加载和推理由人工成绩替代。只凭最终文件无法恢复第一条，其他独立日志可能还在。当次成绩没有改变。此路径由 2023 年修订引入，不能据此解释 2022 年原论文分数。

## 来源定位

https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/evaluation/evaluate_policy.py#L42-L45 取编号。
https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/evaluation/utils.py#L87-L130 合并及摘要。
https://github.com/mees/calvin/issues/126 先报。
https://arxiv.org/abs/2112.03227v4 第 5 页 §III-C.2。

## 调查记录

### 检验的是哪一版评测程序

Mees 等的 [CALVIN](https://doi.org/10.1109/LRA.2022.3180108) 研究基于语言指令的长程机器人操作。核对了[作者页面](https://www.oiermees.com/publication/calvin/)链接的 [arXiv v4](https://arxiv.org/pdf/2112.03227v4#page=5)（2022-07-13）第 5 页 §III-C.2，其中用五步指令链评价连续完成任务的能力。IEEE 正式 PDF 本次访问受限，未逐页核对。直接证据来自其后的官方程序，固定为 2026-12-30 核对的 [fa03f01](https://github.com/mees/calvin/tree/fa03f01f19c65920e18cf37398a9ce859274af76/)。

AUTHENSOR 在 [Issue #126](https://github.com/mees/calvin/issues/126)（2026-11-12）已指出提取编号的函数缺少返回值，造成重复的 null 记录和最佳模型摘要问题。eust-w 的 [PR #127](https://github.com/mees/calvin/pull/127)（2026-12-09）提供了修正，核对时尚未合并。本稿进一步检验仅凭落盘文件能否恢复两段历史的区别、从头修复与中途升级的差异、全部六种写入顺序及命名边界。本站先前的 [#91](https://github.com/stlin256/paper-broadside/pull/91)、[#92](https://github.com/stlin256/paper-broadside/pull/92) 和 [#181](https://github.com/stlin256/paper-broadside/pull/181) 讨论任务判据或指令链分母，和本次的存档问题不同。

### 这条路径为何会用到相同的键

1. [默认回调](https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/conf/callbacks/default.yaml#L1-L5) 选中 [save_all](https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/conf/callbacks/checkpoint/save_all.yaml#L1-L5)，采用 `{epoch}` 规则保存。[依赖表](https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/requirements.txt#L9-L12) 固定 pytorch-lightning 1.8.6。已核对[自动插入字段名的默认值](https://github.com/Lightning-AI/pytorch-lightning/blob/caa3329b79965f7712e49bd9f8933f7a4686c49b/src/pytorch_lightning/callbacks/model_checkpoint.py#L207-L221)，运行[原格式方法](https://github.com/Lightning-AI/pytorch-lightning/blob/caa3329b79965f7712e49bd9f8933f7a4686c49b/src/pytorch_lightning/callbacks/model_checkpoint.py#L489-L560)，得到 `epoch=11.ckpt`、`epoch=22.ckpt`、`epoch=33.ckpt`。未启动训练。
2. [选择函数](https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/utils/utils.py#L43-L69) 收集扩展名为 .ckpt 的文件，按修改时间排列。[main](https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/evaluation/evaluate_policy.py#L229-L252) 逐个调用 [get_epoch](https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/evaluation/evaluate_policy.py#L42-L45)。含等号的分支算出了编号却没有返回，三个常规文件名都得到 Python 的 None。
3. [评测函数](https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/evaluation/evaluate_policy.py#L95-L119) 向写入程序传递编号，复用同一个[日志目录](https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/evaluation/utils.py#L146-L156)。[print_and_save](https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/evaluation/utils.py#L87-L130) 按编号保存本次平均链长、各阶段成功率与各任务计数，读取旧记录、合并后写入 results.json，并从合并字典中找最高值。

Python 里字符串 `"null"` 和 None 是两个不同的键。写成 JSON 成员名时两者却都是 `"null"`。因此内存中的两项可以同时存在，序列化后出现两个同名成员。这里检查了原始文本，也用官方路径所用的 Python 标准库 json.load 读取，后者只保留最后一项。其他解析器可能对重名采取不同处理。

### 只改第一个成绩，最终文件能否区分

给三个文件各准备四条相同的人工链长，甲依次为 5、1、3，乙为 2、1、3。两轮只改变第一个检查点对应的人工输入。先从空结果开始，使用官方写入方法产生真实文件。

| 已写入 | 甲的文件按原顺序保留的均值 | 乙的文件按原顺序保留的均值 | 甲、乙即时最佳摘要 |
| --- | --- | --- | --- |
| 第 1 份 | 5 | 2 | 5、2 |
| 第 2 份 | 5、1 | 2、1 | 5、2 |
| 第 3 份 | 1、3 | 1、3 | 3、3 |

第 3 次写入前，程序重读第 2 份时只取到 1。两个最终文件直接用字节比较相等，SHA-256 都为 `f3b525d4ca11d1435a10e9fb6795544279f8ad20254743a0797a1ee28829f598`。因此即使用能保留重复成员的解析器，也无法从这份最终文件判断第一个检查点当时得了 5 还是 2。若逐次的终端输出、单独快照或外部日志仍在，它们可能另外保留了原值。

对照使用[提案固定版本的 get_epoch](https://github.com/mees/calvin/blob/9498dea3eecf7a0bd23a52149ca6d294517f6bfa/calvin_models/calvin_agent/evaluation/evaluate_policy.py#L42-L45)。程序核验完整文件哈希，并确认相对上述版本只增加了返回操作。运行该函数，其余写入逻辑保持一致。

| 处理方式 | 甲能重读的记录 | 乙能重读的记录 | 甲、乙摘要的最高分 |
| --- | --- | --- | --- |
| 从空文件起使用原版 | 未知编号 3 | 未知编号 3 | 3、3 |
| 从空文件起使用提案 | 11 得 5，22 得 1，33 得 3 | 11 得 2，22 得 1，33 得 3 | 5、3 |
| 原版跑完再用提案追加第 44 轮的 2 分 | 未知编号 3，44 得 2 | 未知编号 3，44 得 2 | 3、3 |

从头修复能保留三份独立记录。中途只替换取编号函数时，旧记录仍写着 null，追加一次后两个文件仍逐字节相同。补丁没有承诺修复历史数据。若第一份记录在最终原文中仍有可区分的内容，或者两组在同条件下得到不同字节，关于信息丢失的这个反例就不成立。

### 完整顺序和入口对照

对 5、1、3 的六种写入顺序逐一复核。正常对照仅将写入键换成各自的编号字符串，函数体、成绩和顺序相同。

| 人工均值顺序 | 原版最后的最佳摘要 | 独立编号对照 |
| --- | ---: | ---: |
| 5、1、3 | 3 | 5 |
| 5、3、1 | 3 | 5 |
| 1、5、3 | 5 | 5 |
| 1、3、5 | 5 | 5 |
| 3、5、1 | 5 | 5 |
| 3、1、5 | 5 | 5 |

原版六次都只重读到最后一项，对照都能读到三项。每次现场输出的当前均值、当前记录的链成功率与任务计数在两种写法下相同。最佳摘要有两种顺序漏掉最高分，另外四种恰好正确。这个 2/6 只描述三个给定输入的全排列。

实际执行官方 main 的选择与文件循环。创建五份只含说明文字的文件替代权重，三个默认文件的修改时间依次设为 1100、2200、3300。加载器与推理函数用替身供给人工成绩。评测函数向写入方法传参的关系另经源码核对，未运行 1000 条任务、机器人或仿真器。

| 入口 | 实际观察 |
| --- | --- |
| 只给训练目录 | 选择最后修改的第 33 轮，只测一份，成绩正确、编号为 None |
| `--last_k_checkpoints 3` | 依次选 11、22、33，共用目录，重读只剩 3 分 |
| `--checkpoints 33,11` | 按修改时间先选 11，再选 33 |
| 显式 `--checkpoint` 指向 epoch=55.pth | 能到达替身加载器，自动收集会忽略 .pth |
| 用 `--checkpoints` 选择 epoch=44-step=100.ckpt | 在取编号前就因无法把 44-step 当作整数而停止 |

不含等号的 last.ckpt 走另一分支，返回字符串 0，不能作为本稿中 None 的证据。默认日志路径实验将模块位置映射到隔离目录，实际调用两次得到同一路径。按次分目录可避免不同调用互相影响，但一次连测三份仍使用共同目录。

[2023-02-07 版本](https://github.com/mees/calvin/blob/adc7a19d8b074b05902d3b469560ddd489785baf/calvin_models/calvin_agent/evaluation/evaluate_policy.py#L237-L246) 直接取字符串编号。[2023-12-07 修订](https://github.com/mees/calvin/commit/c5616391db32b61c0c66ffa14fd4889953ae73c0) 引入此处缺少返回值的函数。已检查上游报告、提案和文件历史。没有证据表明该错误影响了 2022 年原论文，或已改变任何已发表模型的成绩或排名。

### 复算与附件

[原创脚本](evidence/check.py) 会先核对源文件 SHA-256，再按语法树取已审阅方法体，延后解析类型注解以隔离可选依赖。[实跑结果](evidence/result.json) 中 file_collision 保存两段历史的输入、原始文件文本、摘要和字节比较。six_orders 保存六种顺序的各次快照，dispatch 保存入口选择。两次完整运行分别使用本地缓存和重新取得的独立源文件，报告逐字节相同。所有检查共用同一套作者逻辑，不算多份独立外部印证。

在本稿目录执行，以下用新建的输入和运行目录。测试只在自己的工作目录中重用两个结果文件，原有实验目录请保持分开。

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python numpy==2.3.5
curl --retry 2 --create-dirs -fLsS 'https://raw.githubusercontent.com/mees/calvin/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/evaluation/evaluate_policy.py' -o 'inputs/calvin_models/calvin_agent/evaluation/evaluate_policy.py'
curl --retry 2 --create-dirs -fLsS 'https://raw.githubusercontent.com/mees/calvin/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/evaluation/utils.py' -o 'inputs/calvin_models/calvin_agent/evaluation/utils.py'
curl --retry 2 --create-dirs -fLsS 'https://raw.githubusercontent.com/mees/calvin/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/utils/utils.py' -o 'inputs/calvin_models/calvin_agent/utils/utils.py'
curl --retry 2 --create-dirs -fLsS 'https://raw.githubusercontent.com/mees/calvin/fa03f01f19c65920e18cf37398a9ce859274af76/LICENSE' -o 'inputs/LICENSE'
curl --retry 2 --create-dirs -fLsS 'https://raw.githubusercontent.com/mees/calvin/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/conf/callbacks/default.yaml' -o 'inputs/calvin_models/conf/callbacks/default.yaml'
curl --retry 2 --create-dirs -fLsS 'https://raw.githubusercontent.com/mees/calvin/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/conf/callbacks/checkpoint/save_all.yaml' -o 'inputs/calvin_models/conf/callbacks/checkpoint/save_all.yaml'
curl --retry 2 --create-dirs -fLsS 'https://raw.githubusercontent.com/mees/calvin/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/requirements.txt' -o 'inputs/calvin_models/requirements.txt'
curl --retry 2 --create-dirs -fLsS 'https://raw.githubusercontent.com/Lightning-AI/pytorch-lightning/caa3329b79965f7712e49bd9f8933f7a4686c49b/src/pytorch_lightning/callbacks/model_checkpoint.py' -o 'inputs/lightning/src/pytorch_lightning/callbacks/model_checkpoint.py'
curl --retry 2 --create-dirs -fLsS 'https://raw.githubusercontent.com/mees/calvin/9498dea3eecf7a0bd23a52149ca6d294517f6bfa/calvin_models/calvin_agent/evaluation/evaluate_policy.py' -o 'inputs/patch127.py'
.venv/bin/python -B evidence/check.py --work-dir run --prepare-fixtures default
.venv/bin/python -B evidence/check.py --work-dir run --prepare-fixtures boundary
.venv/bin/python -B evidence/check.py --work-dir run --source-root inputs --lightning-source inputs/lightning/src/pytorch_lightning/callbacks/model_checkpoint.py --fixed-source inputs/patch127.py > rerun.json
```

只附原创文字、程序和构造数据输出，不含权重、源码副本、私人路径或真实轨迹。CALVIN 保留 [Oier Mees 的 MIT 许可](https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/LICENSE)，Lightning 保留其 Apache-2.0 许可。原创文字与程序按本站 MITNC-1.0 提供，原创输入和汇总按 CC BY 4.0 提供。OpenAI Codex（GPT-6、gpt-6.1-sol、gpt-6.1-terra）参与查重、源码核对、实验、撰写和网页核验。没有将 AI 自查称为人工复核。
