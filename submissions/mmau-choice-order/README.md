# 新主张 · https://arxiv.org/abs/2410.19168

## 一句话标题

MMAU 第 55 题不带选项标号时，为什么倒着答也能得分？

## 一分钟读懂

MMAU 用选择题测试模型能否听懂声音。第 55 题要把四个声音按先后排列。把标准顺序倒过来，正好是第三个选项。用 GitHub 上不带 A、B、C、D 标号的原文实测，两个选项都得分。你可以把两行声音各写成一张不记顺序的清单，看看差别还在不在。论文希望忽略大小写和标点差异，但把词放进集合也丢掉了先后关系。给答案和选项加上对应字母后，这题只有标准项通过。原实验用过哪种格式，仍需逐题记录核实。

## 原说法

MMAU 论文第 7 页要求模型选出正确选项。第 25 页算法 1 把文本拆成不计顺序和重复的词集合。预测须包含标准答案的全部词，且不能带有其他选项中标准答案没有的词。

## 动手核对

把四种声音简记为开关、水沸、门铃、钟表滴答。第 55 题第一项（标准）是开关→水沸→门铃→钟表滴答，第三项是钟表滴答→门铃→水沸→开关。先遮住箭头，逐个划掉两边共有的词。第三项漏了哪个词，又多了哪个词？再猜猜四个选项中有几个能得分。

## 核对结果

没有漏词，也没有多词。实测官方函数接受了第三项。原题四项全部通过，另把四种声音的 24 种排列逐一送入，24 种都通过。按同一规则遍查 GitHub test-mini 的 1,000 题，有 9 题共 12 个与标准答案文字不同的选项也得分。

## 证据边界

这里用的是 GitHub 无字母前缀的答案和选项。给第 55 题各项和答案加上对应字母，只有第一项通过。实际评测还可能先解析模型回答。未重跑模型，无法据此断定论文或榜单分数偏高。

## 来源定位

https://proceedings.iclr.cc/paper_files/paper/2025/file/d36f208919582785db965fe648b9fe59-Paper-Conference.pdf ICLR 2025 第 7 页、第 25 页算法 1
https://github.com/Sakshi113/MMAU/blob/110127f54c0dfba3faa5ec9feee4a7e4148679c5/evaluation.py#L8-L34 评分函数
https://github.com/Sakshi113/MMAU/blob/110127f54c0dfba3faa5ec9feee4a7e4148679c5/mmau-test-mini.json#L976-L995 第 55 题（从 1 计）

## 调查记录

### 检查对象和判据

2026-12-30 核对 ICLR 2025 正式版及下列固定提交。如果同题两个选项只是声音顺序相反，而且只有一个符合标注，评分器能否在逐字提交时排除另一个？若无标号时仅标准文本通过，或相反顺序在进入评分函数前已被区分，则相应的质疑应撤回或缩小范围。

《MMAU: A Massive Multi-Task Audio Understanding and Reasoning Benchmark》（ICLR 2025）的[第 7 页 §4](https://proceedings.iclr.cc/paper_files/paper/2025/file/d36f208919582785db965fe648b9fe59-Paper-Conference.pdf#page=7)要求模型选出正确选项，以微平均准确率计分。[第 19 页](https://proceedings.iclr.cc/paper_files/paper/2025/file/d36f208919582785db965fe648b9fe59-Paper-Conference.pdf#page=19)将事件先后列为时间推理的内容。[第 25 页附录 I，算法 1](https://proceedings.iclr.cc/paper_files/paper/2025/file/d36f208919582785db965fe648b9fe59-Paper-Conference.pdf#page=25)与[官方 string_match](https://github.com/Sakshi113/MMAU/blob/110127f54c0dfba3faa5ec9feee4a7e4148679c5/evaluation.py#L8-L34)都把文本转成小写词元集合。这里要核查的是这条规则能否区分同一道题里的不同选项。

对于从题中直接复制的选项，判对需要覆盖标准答案中的全部词元。该选项里只要有一个标准答案没有的词元，又会被排除。因此，当选项能提取出词元时，它通过的充要条件就是**词元集合与标准答案相同**。集合丢掉了顺序和重复次数。代码[直接将预测、答案与选项传入该函数](https://github.com/Sakshi113/MMAU/blob/110127f54c0dfba3faa5ec9feee4a7e4148679c5/evaluation.py#L55-L84)。

### 逐项复算

逐题把每个选项当作预测。与 `answer` 字符串完全相同的所有位置都排除，包括重复列出的标准答案。题号从 JSON 中的第 1 条开始计。

| GitHub 快照 | 题数 | 其余选项数 | 额外通过的选项 | 涉及题数 |
| --- | ---: | ---: | ---: | ---: |
| [2025-03-25](https://github.com/Sakshi113/MMAU/blob/1f675a9ae84f84923a76a59b46adeccfec55c67e/mmau-test-mini.json) | 1,000 | 2,979 | 6 | 4 |
| [2026-02-09](https://github.com/Sakshi113/MMAU/blob/110127f54c0dfba3faa5ec9feee4a7e4148679c5/mmau-test-mini.json) | 1,000 | 2,958 | 12 | 9 |

[早期评分脚本](https://github.com/Sakshi113/MMAU/blob/1f675a9ae84f84923a76a59b46adeccfec55c67e/evaluation.py)与后一个快照的脚本逐字节相同。早期的 4 个题目 ID 在后一个快照里仍能复现。两版的标准答案各有 1,000/1,000 通过。项目方在 [#29](https://github.com/Sakshi113/MMAU/issues/29#issuecomment-3448633321)中把 GitHub JSON 标为 MMAU-v05.15.25。上表日期是提交日期。

后一个快照的 3,974 个选项位置中，1,016 个与标准答案文字相同，剩下 2,958 个。额外通过的选项涉及第 55、218、224、230、917、938、942、946、947 题。其中 6 题来自 44 道说话人情绪概括题。12 个额外通过的选项中，7 个的词元出现次数相同、次序不同，另 5 个连出现次数也不同。若保留词元顺序逐项比较，12 个都能与标准答案区分。

为排除选项重复和选项数量的影响，另取四个选项各不相同的四选题，见脚本输出 `four distinct choices`。实测剩下 935 题，2,805 个非标准选项中仍有 7 个通过，分布在 5 题。

- **事件顺序**　第 55 题的四个事件共有 24 种排列。逐一构造预测，24 种全部通过，其中只有 4 种在原题中。另将四个既有选项改变展示顺序，24 种展示顺序下的 96 次判定也全部通过。给预测、答案和选项同步加上对应字母后，只有第一项通过。五次乱序投票可以改变模型选什么，无法让这一评分函数区分这些无标号的原文选项。
- **情绪归属**　[第 224 题](https://github.com/Sakshi113/MMAU/blob/110127f54c0dfba3faa5ec9feee4a7e4148679c5/mmau-test-mini.json#L4042-L4059)的前两个选项交换了两位说话人的情绪归属，只有第一项与标准答案相同，两项都通过。
- **年份**　[第 917 题](https://github.com/Sakshi113/MMAU/blob/110127f54c0dfba3faa5ec9feee4a7e4148679c5/mmau-test-mini.json#L16512-L16529)的第一项为 1990，第三项为 1991。英文写法里表示千位的 `one` 已经出现过，个位再出现一次不改变集合。

### 用已有回答检查输入格式

先按上面的规则确定 9 道题，再按 ID 对齐一份第三方存档的[题目清单](https://github.com/lovenya/Measuring-Faithfulness-of-CoT-Reasoning-LALMs/blob/2c03027776929582bd23ce7f0bd94158025b8ee7/audio_interventions/data/mmau/mmau_manifest.jsonl)和 [AF3 目录下的 No_REAS 输出](https://github.com/lovenya/Measuring-Faithfulness-of-CoT-Reasoning-LALMs/blob/2c03027776929582bd23ce7f0bd94158025b8ee7/audio_interventions/result/baseline/af3/mmau/baseline_mmau_test_No_REAS.jsonl)。这 9 题的题干、选项顺序和标准文本均能对齐。每条原始回答都完整对应一个带字母的选项。保持 `raw_model_outputs[0]` 不变，只改变评分器收到的选项和答案格式。

| 逐题判定方式 | 这 9 题中判对的题数 |
| --- | ---: |
| 存档原有的 accuracy 字段 | 6 |
| 按 GitHub 文件的无前缀答案和选项重算 | 8 |
| 按清单保留答案和选项的字母前缀重算 | 6 |

差异只出现在[第 218 条](https://github.com/lovenya/Measuring-Faithfulness-of-CoT-Reasoning-LALMs/blob/2c03027776929582bd23ce7f0bd94158025b8ee7/audio_interventions/result/baseline/af3/mmau/baseline_mmau_test_No_REAS.jsonl#L218)和[第 942 条](https://github.com/lovenya/Measuring-Faithfulness-of-CoT-Reasoning-LALMs/blob/2c03027776929582bd23ce7f0bd94158025b8ee7/audio_interventions/result/baseline/af3/mmau/baseline_mmau_test_No_REAS.jsonl#L942)。存档均答 A，标准项分别为 B 和 C。无前缀时两条都通过，保留前缀后都未通过。这里有意选了评分器已无法区分部分选项的 9 道题，不能把 2/9 外推到全部题目。存档本身已将这两条判错。

### 哪些结论仍需原始记录

[Hugging Face 数据预览](https://huggingface.co/datasets/gamma-lab-umd/MMAU-test-mini)中，与第 55 题相同的样本（ID 以 `bbabe360` 开头）的答案和选项带有字母。项目方在 [#23](https://github.com/Sakshi113/MMAU/issues/23#issuecomment-3114724024)说明，不同模型使用不同的输出解析脚本。[表 3 说明](https://proceedings.iclr.cc/paper_files/paper/2025/file/d36f208919582785db965fe648b9fe59-Paper-Conference.pdf#page=8)注明主表使用初版和原始输出。这两个快照都不能代替当时的完整实验记录。[表 8](https://proceedings.iclr.cc/paper_files/paper/2025/file/d36f208919582785db965fe648b9fe59-Paper-Conference.pdf#page=19)提供了与 GPT-4o 评判的整体比较，未给出此处逐项判定所需的完整输入。

本次只检查判分能否区分不同文本，没有重新听音标注、运行模型、访问隐藏答案或向线上服务提交预测。若原实验使用选项编号或全程保留可区分的前缀，这些额外通过就可能没有发生。核实实际分数需要逐题比对当时的选项、解析后预测和判分记录。建议先匹配唯一的完整选项或编号，再单列需要宽松匹配的自由回答，并将第 55、224、917 题作为回归测试。

### 复核方法与披露

查重时在登记库和已有 PR 中查找 MMAU、论文题名与 arXiv:2410.19168。已登记的 [PR #217](https://github.com/stlin256/paper-broadside/pull/217) 讨论 MMAU-Pro 空间题首字母大小写，研究对象和检查项均不同。未在上述更新说明、项目讨论和所查版本中找到专门解决这些无标号选项冲突的更正。

1. 在附件所在目录下操作。分别从表中两个提交取出 `mmau-test-mini.json` 和同提交的 `evaluation.py`，放在 `before` 和 `current` 两个目录。执行 `python audit.py before current`。[audit.py](evidence/audit.py) 校验文件摘要，提取官方函数，逐题打印题号、ID 和额外通过的位置。本次在 Windows 上用 Python 3.11.9 运行，无需音频或第三方包。
2. 从上述第三方链接下载两个 JSONL 文件。执行 `node replay.cjs current/mmau-test-mini.json mmau_manifest.jsonl baseline_mmau_test_No_REAS.jsonl`。[replay.cjs](evidence/replay.cjs) 检查 9 条文本是否对齐，以 JavaScript 复写算法 1，按存档、无前缀、有前缀的顺序输出判定。本次用 Node.js 26.15.1 从本地文件运行，还把同一批输入送入 Python 官方函数，九行的判定逐一吻合。

OpenAI Codex（GPT-6）辅助检索、编写脚本、复算、撰稿及互动卡测试。投稿人无相关利益冲突。两次快照、论文和官方实现同源。第三方回答沿用同一题库，两次计算也共享同一评分规则，不能视作独立复现实验。两份附件均为本次编写的复核代码，可按仓库 MITNC-1.0 公开。原创统计按 CC BY 4.0 提供。第三方材料保留原许可。未随附原始数据、音频、模型回答或第三方源码。
