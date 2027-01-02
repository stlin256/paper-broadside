# 新主张 · 2305.10601

## 一句话标题

Tree of Thoughts 的第1000题在示范里已有答案

## 一分钟读懂

用4、9、10、13算出24。提示里的例题给了解法，最后一道测试题又出现了这四个数。它对总分有多大影响？

## 原说法

24点测试取第901至1000题。直接作答组的提示先给5道带解法的例题。

## 动手核对

对照题库第1000题和提示词。把这题的99次成功、100次尝试从734次成功、10000次尝试中扣掉。

## 核对结果

直接作答组有99条输出与示范答案逐字一致（忽略首尾空白）。去掉此题后是635/9,900 = 6.41%，原来是734/10,000 = 7.34%。

## 证据边界

题目重叠不能证明模型抄了示范。公开重跑的 ToT 从69/100变为68/99，仍有明显优势。这次重跑与论文的74%属于不同批次。

## 来源定位

https://github.com/princeton-nlp/tree-of-thought-llm/blob/4bc4c1b31774c8903d84c2edb62fcb2e0442bbc7/data/24/24.csv#L1001 4bc4c1b 题库第1001行

## 调查记录

初版4bc4c1b，题库 CSV 第1001行，包含表头。比较输入数字及重复次数。示范给出的算式为 (13−9)×(10−4)=24。同步删除同一道题，CoT 从403/10000变为402/9900，ToT 公开重跑从69/100变为68/99。两组基线按答卷计，ToT 按题计。

能否换掉这道示范题再跑一次？删除测试题只能量出它对总分的贡献，无法断定模型见过答案后受了多大影响。

### English · A test puzzle appears in a worked example

Make 24 from 4, 9, 10 and 13. The prompt shows (13−9)×(10−4). The same four numbers turn up on the last test item. The Game of 24 evaluation uses puzzles 901 through 1,000. The direct-answer baseline generated 100 answers per puzzle.

Compare puzzle 1,000 with the prompt. Remove its 99 successes and all 100 attempts from the baseline totals. Ignoring surrounding whitespace, 99 outputs match the example answer exactly. Removing this puzzle changes the baseline from 734/10,000 (7.34%) to 635/9,900 (6.41%). CoT changes from 403/10,000 to 402/9,900. Both count individual answers.

The public ToT rerun counts puzzles. It goes from 69/100 to 68/99 and retains a large lead. The [paper’s](https://arxiv.org/abs/2305.10601) 74% came from another run. Overlap alone cannot establish copying. Could the team rerun the same test with a different worked example to isolate the effect?

### 原始记录 / Sources

- [题库 / Puzzle](https://github.com/princeton-nlp/tree-of-thought-llm/blob/4bc4c1b31774c8903d84c2edb62fcb2e0442bbc7/data/24/24.csv#L1001)
- [示范 / Examples](https://github.com/princeton-nlp/tree-of-thought-llm/blob/4bc4c1b31774c8903d84c2edb62fcb2e0442bbc7/prompts/game24.py#L1-L36)
- [答卷 / Outputs](https://github.com/princeton-nlp/tree-of-thought-llm/blob/4bc4c1b31774c8903d84c2edb62fcb2e0442bbc7/logs/game24/gpt-4_0.7_naive_standard_sample_100_start900_end1000.json)
- [重跑说明 / Rerun note](https://github.com/princeton-nlp/tree-of-thought-llm#paper-trajectories)
- [Princeton NLP · ToT](https://github.com/princeton-nlp/tree-of-thought-llm) · 项目组可替换示范再跑。The project team can test a replacement example. No contact or endorsement.

清君侧 (@qingjuncelujunbudui) · OpenAI Codex (GPT-6) 协助检索、编程、复算及撰写。AI-assisted research, calculations and drafting.
