# PIR-2026-000056 · 固定电影选项、交换喜好片单，Qwen 在主样本 20 对中两题都对 2 对

[待解问题](https://stlin256.github.io/paper-broadside/cases/PIR-2026-000056/#questions) · [原稿 #56，EVID-000060](https://github.com/stlin256/paper-broadside/pull/56) · Suzgun 等，[Challenging BIG-Bench Tasks and Whether Chain-of-Thought Can Solve Them，附录 C.10](https://aclanthology.org/2023.findings-acl.824/)

本次使用与上游同来源的公开评分另构成对题。**候选的内容、位置和提示模板不变，只更换四部喜好电影；两题的正确选项一定不同。** 本地 Qwen2.5-0.5B-Instruct 在随机选取的 20 对中换了 6 次答案，其中 2 对两题都对；在另一种取样的 20 对中换了 7 次答案，没有一对两题都对。这只检验该模型和这两组新题，不是原始 BBH 的重评成绩。

## 如何获得有相反标签的两道题

[上游构题说明](https://github.com/google/BIG-bench/blob/092b196c1f8f14a54bbc62f24759d43bde46dd3b/bigbench/benchmark_tasks/movie_recommendation/README.md#L76-L102)使用 MovieLens 评分定义偏好，四个选项中有一部喜欢、三部不喜欢。上游以至少 3 星为喜欢，且会把有共同喜好的用户分组。为了避免主观指定换片单后的新答案，本次对两个匿名评分档案分别应用更严格的正例定义，不将它们合并成一个群组。

- 只保留至少有 20 份评分的影片。喜欢为至少 4 星，不喜欢为至多 2 星。缺失值和中间评分不补成负例。
- 一对档案必须各自有至少 5 部自己喜欢且对方不喜欢的影片，另有至少 2 部双方均不喜欢的影片。每个方向取评分人数最多的一部作该侧正确候选，其后 4 部作喜好片单。另两项从双方共同不喜欢的影片中按相同规则取前两名。评分人数相同按电影编号升序。四部候选片均不会出现在两份喜好片单中。
- 610 份公开匿名档案中有 451 对满足条件。主样本用种子 20261230 打乱合格对，逐个接受此前未用过任一成员的配对，取满 20 对。对照组保持源编号升序，以同样约束选 20 对。两组有一对重合，不能按 40 个独立重复计算。候选顺序各自用固定种子打乱，配对内保持相同。

题目和标签在模型推理前固定。标签依据相应评分，不能从四个片名逻辑必然推出。该构造刻意寻找相反偏好，不能据此估计普通观众的偏好分布。

## 逐题命中和整对命中

| 选样 | 方法 | 单题对 /40 | 回答改变 /20 | 两题都对 /20 | 两题都错 /20 |
| --- | --- | ---: | ---: | ---: | ---: |
| 随机顺序 | 受欢迎程度 | 19 | 0 | 0 | 1 |
| 随机顺序 | 物品协同过滤 | 20 | 10 | 5 | 5 |
| 随机顺序 | Qwen2.5-0.5B-Instruct | 9 | 6 | 2 | 13 |
| 源编号顺序 | 受欢迎程度 | 20 | 0 | 0 | 0 |
| 源编号顺序 | 物品协同过滤 | 23 | 12 | 6 | 3 |
| 源编号顺序 | Qwen2.5-0.5B-Instruct | 8 | 7 | 0 | 12 |

任何只看固定候选且确定性作答的规则，在一对中至多答对一题。主样本上，受欢迎程度与协同过滤的单题命中数只差 1，但整对相差 5。独立逐题均匀猜测两题都对的概率为 1/16，20 对期望命中 1.25 对。小样本的 2 对不构成显著优于随机的证据。

两种推荐基线在每组内都先从拟合数据中排除本组全部 40 份档案。热门基线取剩余档案中喜欢人数最多的候选。协同过滤把喜欢每部电影的人表示为一个集合，计算候选与四部已知喜好影片的二元向量余弦相似度之和，取最大值，平局取最靠前的候选。构题选片所用的全库评分人数与基线拟合时使用的喜欢人数不同。

[Qwen 固定版本](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/tree/7ae557604adf67be50417f59c2c2f167def9a775) 用官方聊天模板逐题独立前向。模型只接收英文问题文本，不传编号、标签、上一题上下文或评分。强制在下一位置的四个单字母 A/B/C/D 之间按 logit 取最大值。未做少样本示范、思维链或自由生成；这种读法本身可能受字母偏好影响。

## 来源与复核

感谢 GroupLens 提供 [MovieLens latest-small](https://grouplens.org/datasets/movielens/latest/)，本次仅用于研究。引用 F. Maxwell Harper 与 Joseph A. Konstan (2015)，[The MovieLens Datasets: History and Context](https://doi.org/10.1145/2827872)，ACM TiiS 5(4)，Article 19。此项分析未经明尼苏达大学或 GroupLens 背书。数据为开发集，版本可能变化；脚本核对 2018 年 9 月公开包的 SHA-256，不假定原论文使用的文件逐字节相同。

仅附原创 [movie_pairing.py](evidence/movie_pairing.py) 配对函数和 [evaluate_pair.py](evidence/evaluate_pair.py) 评测程序。原始评分及其转换数据均不随稿发布，遵守 [MovieLens 原有使用条件](https://files.grouplens.org/datasets/movielens/ml-latest-small-README.html)。脚本在内存处理数据，只输出汇总。

在本投稿目录使用 Python 3.12，先复算无神经模型的两行基线，再按需运行完整模型对照。完整复测使用 macOS arm64、CPU 单线程、FP16，不同硬件的边界选择可能有差异。

2026-12-30 在上述 macOS 环境从新进程重跑全部 80 条请求，随机顺序组的改选仍为 6/20，源编号升序组仍为 7/20。维护者的 [Windows 单线程 FP16 复测](https://github.com/stlin256/paper-broadside/pull/123#issuecomment-8211245868)两组均为 7/20。两个平台的单题命中（9/40、8/40）和整对命中（2/20、0/20）均一致。上表记录本机结果，随机顺序组改选数相差一对的原因尚未确定。

```bash
curl -fsSL 'https://files.grouplens.org/datasets/movielens/ml-latest-small.zip' -o movielens-source.zip
python3 evidence/evaluate_pair.py movielens-source.zip
python3 -m pip install torch==2.8.0 transformers==4.57.3 tokenizers==0.22.2 safetensors==0.8.0
mkdir -p qwen
for f in config.json generation_config.json tokenizer_config.json tokenizer.json merges.txt vocab.json model.safetensors; do
  curl -fsSL "https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/resolve/7ae557604adf67be50417f59c2c2f167def9a775/$f" -o "qwen/$f"
done
HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false python3 evidence/evaluate_pair.py movielens-source.zip --model qwen
```

本次调查由 OpenAI Codex（GPT-6、gpt-6.1-sol）辅助检索、编写脚本、复算和起草，未作独立人工复核。原创文档与代码按 [MITNC-1.0](../../LICENSE) 提供，原创数据按 [CC BY 4.0](../../DATA-LICENSE.md) 提供。第三方材料保留原许可。 许可仅覆盖本次有权授权的原创部分，不涉及 MovieLens 数据、转换数据或模型权重。
