# ARO Order 的原句固定排第一，只按词数打分时 30,010 题全部计对

[ICLR 2023 论文](https://openreview.net/forum?id=KRLUvxh8uaX) *When and why vision-language models behave like bags-of-words, and what to do about it?* 在 [第 4 页 §2.2–2.3、表 1](https://arxiv.org/pdf/2210.01936v3#page=4) 用 COCO Order 和 Flickr30k Order 测试词序敏感性。模型要根据一张图，从原句和四种词序变体中选出原句。[第 19 页表 5](https://arxiv.org/pdf/2210.01936v3#page=19) 把五选一的随机基线列为 20%。核对版本为 [arXiv:2210.01936v3，2023-03-23](https://arxiv.org/abs/2210.01936v3)。

**如果打分器对词序完全不敏感，公开评分器会给它多少分？** 对每个候选句单独计算 `-len(text.split())`，按空白切分，词数越少分越高。打分时不读图片、选项位置或其他候选句。两个测试集的官方 `Precision@1` 都是 100%。只有 2,104 题的原句独自最短，其余 27,906 题的原句与干扰项并列最短。

## 满分从哪里来

[COCO 构题](https://github.com/mertyg/vision-language-models-are-bows/blob/81fdd20dc5b6f434aa5a4a971717bc80d1cedb0d/dataset_zoo/aro_datasets.py#L208-L240) 和 [Flickr30k 构题](https://github.com/mertyg/vision-language-models-are-bows/blob/81fdd20dc5b6f434aa5a4a971717bc80d1cedb0d/dataset_zoo/aro_datasets.py#L293-L320) 都把原句放在下标 0。[COCO 评分函数](https://github.com/mertyg/vision-language-models-are-bows/blob/81fdd20dc5b6f434aa5a4a971717bc80d1cedb0d/dataset_zoo/aro_datasets.py#L269-L281) 和 [Flickr30k 评分函数](https://github.com/mertyg/vision-language-models-are-bows/blob/81fdd20dc5b6f434aa5a4a971717bc80d1cedb0d/dataset_zoo/aro_datasets.py#L336-L347) 都用 [NumPy argmax](https://numpy.org/doc/stable/reference/generated/numpy.argmax.html) 选择最先出现的最大值，再检查下标是否为 0。因此，原句只要排在最高分组里就会计对，即使五句同分也是如此。

保持每句分数不变，穷举五个位置的 120 种排列，每次随原句移动正确下标。若最高分的 k 项中包含原句，恰有 120/k 种排列会选中原句。下表按测试集分别计数，种子为 1。

| 测试集 | 题数 | 原句独自最短 | 三项并列最短，含原句 | 五项同长 | 原顺序正确率 | 120 种顺序平均正确率 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| COCO Order | 25,010 | 1,522 | 246 | 23,242 | 100% | 25.00% |
| Flickr30k Order | 5,000 | 582 | 205 | 4,213 | 100% | 29.86% |

以 COCO 为例，`(1522 + 246/3 + 23242/5) / 25010` 与枚举所得的 `750288 / 3001200` 一致。Flickr30k 为 `179152 / 600000`。如果只保留五个候选字符串互不相同的题，COCO 剩 20,150 题，Flickr30k 剩 4,095 题。原顺序仍全部计对，重排后分别为 26.18% 和 31.89%。可见，五句话都不相同时，首位优势依然存在。

**重排后为何仍高于 20%？** 原句直接[清洗并最多保留 30 词](https://github.com/mertyg/vision-language-models-are-bows/blob/81fdd20dc5b6f434aa5a4a971717bc80d1cedb0d/dataset_zoo/retrieval.py#L15-L34)，四个干扰项先经过 [spaCy 或 NLTK 分词、重排和空格拼接](https://github.com/mertyg/vision-language-models-are-bows/blob/81fdd20dc5b6f434aa5a4a971717bc80d1cedb0d/dataset_zoo/perturbations.py#L44-L118)，再做同样的清洗。以自拟句 `A dog can't fly.` 为例，原句清洗后有 4 词，两种分词器都把 `can't` 拆成 `ca` 和 `n't`，四个干扰项各有 5 词。把干扰项改为只分词、拼接和清洗，跳过词序打乱。种子 1 下，全部 120,040 个干扰项的词数都保持不变。均匀随机选位置的期望仍是 20%，按词数打分还会利用这种分词差异。

## 如何复核

1. 取官方构造器指定的 [coco_karpathy_test.json](https://storage.googleapis.com/sfr-vision-language-research/datasets/coco_karpathy_test.json) 和 [flickr30k_test.json](https://storage.googleapis.com/sfr-vision-language-research/datasets/flickr30k_test.json)，保留原文件名，放到同一目录。每条描述算一题。COCO 有 4,990 张图各 5 条描述、10 张图各 6 条，Flickr30k 有 1,000 张图各 5 条。
2. 本次环境为 Python 3.12.16、NumPy 2.2.6、spaCy 3.8.11、[en_core_web_sm 3.8.0](https://github.com/explosion/spacy-models/releases/tag/en_core_web_sm-3.8.0)、NLTK 3.9.2 和 [punkt_tab](https://github.com/nltk/nltk_data/blob/gh-pages/packages/tokenizers/punkt_tab.zip) 英语资源。依赖就绪后从本目录运行 `python evidence/audit.py 标注目录`，无需图片或视觉模型。
3. [复算脚本](evidence/audit.py)先核对输入文件 SHA-256，再重建候选句。每个种子先报告打乱词序前后分值变化的数量（含原句），再输出全量 `all` 和五句互异 `distinct` 两行。`first` 是原顺序下的答对数，`k` 是原句在最高分组时按该组大小统计的题数，`permuted` 是 120 种顺序的合计命中率。种子 0 至 4 的全量计数均与表中一致，互异子集随种子变化。

另用 [ARO 提交 81fdd20](https://github.com/mertyg/vision-language-models-are-bows/tree/81fdd20dc5b6f434aa5a4a971717bc80d1cedb0d) 的原始类和函数核对种子 1。单独加载 `TextShuffler`、`pre_caption` 和两个 Order 类，使用本地标注，跳过图像读取和视觉语言模型加载。每个数据集生成前重置 Python 和 NumPy 随机种子，把词数负值组成的 `N × 1 × 5` 数组传给原版 `evaluate_scores`。两组都返回 1.0。附件重新实现了构题和计分。种子 1 下，两套完整候选句矩阵的 SHA-256 均与原版输出一致。两条路径共用标注和分词工具，属于同一次核查。

## 已有讨论和结论边界

官方仓库 [Issue #20 的维护者回复](https://github.com/mertyg/vision-language-models-are-bows/issues/20#issuecomment-1515404076)解释了按描述计题的口径，[另一位读者](https://github.com/mertyg/vision-language-models-are-bows/issues/20#issuecomment-1537131169)已指出并列处理会影响复现。另一篇[预印本 v1 的附录 G.2](https://arxiv.org/pdf/2610.33798v1#page=19)讨论过相同候选句及严格判分，该文[后来撤回](https://arxiv.org/abs/2610.33798v2)，这里只作检索背景。此次补充的是词数规则的全量结果、全部位置排列和五句互异对照。

这次在公开题集上试过常量、词数正负值等简单规则，选取词数负值来展示并列和分词的作用。结果表明，这套实现允许不利用词序的打分器拿满分。没有重跑论文中的视觉语言模型，也没有取得当年的逐题分数，无法据此估计调整并列处理会怎样影响表 5 中各模型的分数或排名。若原实验另行打乱了候选位置并同步更新标签，首位偏差就不能直接套用于原表。可用原始分数复核原句并列最高的比例，同时报告并列等分后的结果。

## 材料与披露

OpenAI Codex（GPT-6）参与选题、检索、源码核对、脚本编写与运行、复算及撰稿。唯一附件 [audit.py](evidence/audit.py) 是本次编写的离线复算脚本，仅输出汇总和校验值。原创代码和文档按 [MITNC-1.0](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 提供，原创汇总数据按 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 提供。第三方论文、代码、数据和模型仅给出来源链接，保留各自许可。
