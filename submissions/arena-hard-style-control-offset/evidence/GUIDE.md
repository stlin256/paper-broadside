# Arena-Hard 核验指南

## 先查一行

历史榜的编号按 [2024-11-14 发布榜](https://github.com/Arena-OSS/arena-hard-auto/blob/ff46f0acdc00f8f4d904716bd725d878f9f9332f/README.md#L21-L92)从 1 起，后面的新榜另编号。打开 [history/scores.csv](history/scores.csv) 找编号 25。published 和 before 都是 50.6，after 为 39.6。同表编号 26 是固定的 50 分基线。看所有 72 行时，排在基线上面的候选从 25 个减少到 20 个。所有百分数以 100 为满分。这里只复算相同风格条件下的拟合胜率。

在本目录运行首行，只读随附数字表。第二行运行前版的合成控制和反例。这两行只需标准库。不要使用会关闭断言的优化选项。

```sh
python3 -I verify.py
python3 -I verify_arena_hard_style_control.py
```

verify.py 复查候选和题号的网格、排除规则、权重、风格特征的均值和标准差，再由附带的拟合参数计算两套胜率、分位数和排序。读其他种子表时核对各次名次和反例计数。末尾比对 31 张数值表的 SHA-256。它不从头优化，也不检验原回答、裁判判断或档案外的历史状态。

## 从上游复跑

核过的环境为 Linux x86-64、Python 3.12.3、NumPy 1.26.4、pandas 2.3.3、SciPy 1.13.1、scikit-learn 1.5.2、PyTorch 2.9.1+cpu、tqdm 4.67.1、tiktoken 0.9.0、PyYAML 6.0.3、requests 2.32.5。CPU 单线程。输入目录名在下方仅是命令参数示例，可换成自己的路径。

- [legacy.sha256](legacy.sha256) 中的 history 表示 [ff46f0a 旧版源码](https://github.com/Arena-OSS/arena-hard-auto/tree/ff46f0acdc00f8f4d904716bd725d878f9f9332f)。放到单独的 oldsrc 下，和附件的 history 分开。tokenizer 指 [cl100k_base 编码表](https://openaipublic.blob.core.windows.net/encodings/cl100k_base.tiktoken)所在缓存目录。按清单给文件命名，放到 token-cache。旧提取器只用本地编码表计算长度。
- [v2.sha256](v2.sha256) 中 arena 指 [48e797c 新版源码](https://github.com/Arena-OSS/arena-hard-auto/tree/48e797c1eea94d4307f4fe2af00cc2e21cbfd10f)。proposal 指[未合并提案](https://github.com/1fanwang/arena-hard-auto/tree/8be39ae8943f59beccd7ffeeadab14100823104e)。source 指[2025-05-01 的 README](https://github.com/Arena-OSS/arena-hard-auto/blob/5bb0b74fb9d9ff223a3eaf8ac67b50cb030ae8cd/README.md)。papers 为[会议 PDF](https://raw.githubusercontent.com/mlresearch/v267/7463e9943271bf6be177490a0d567c1bbf16c695/assets/li25h/li25h.pdf)、[预印本 v1](https://arxiv.org/pdf/2406.11939v1)、[v2](https://arxiv.org/pdf/2406.11939v2)与[博客](https://lmsys.org/blog/2024-08-28-style-control/)访问快照。网页哈希随站点构建可能改变。比较论文和旧版 README 时使用，运行评分脚本不需要这两类文件。
- 两份清单里的 archive 都指[公开数据集同一版](https://huggingface.co/datasets/lmarena-ai/arena-hard-auto/tree/15f3746e21432264ce9b453999bde4f3c946d2e6)。保留 data 下子目录，下载实际文件，不能用 LFS 指针代替。旧版取清单所列文件，新版每个裁判目录恰好 27 个文件，model_answer 恰好 30 个。脚本核对使用的上游输入摘要。原始文档、代码和数据不随附件分发。

下面的命令要运行固定的第三方评分代码。请先读代码，用隔离环境和新输出目录，不需要密钥、模型权重或联网推理。若只核对 v2.0 主对照，可以省去 --refit 和 --proposal 两项及对应参数，输出将不含敏感性和梯度表。重跑时要比对字节，请使用一致的数学库和处理器。跨环境可能有浮点和显示末位差别。

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -IB legacy.py oldsrc archive token-cache out-old
python3 -IB replay.py arena archive out-g --judge 1 --refit --proposal proposal
python3 -IB replay.py arena archive out-p --judge 2 --refit --proposal proposal
python3 -IB resample.py arena out-g out-g/seeds.csv
python3 -IB resample.py arena out-p out-p/seeds.csv
python3 -IB verify_arena_hard_style_control.py --repo-path arena
diff -qr history out-old
diff -qr gemini out-g
diff -qr gpt41 out-p
```

## 如何读逐题表

- pairs 分片按序串接，每片第一行是列名。每行一个模型和题号。q 按相应问题文件顺序从 1 编号，新榜只给 500 个 Hard Prompt 编号。first、second 依次是两次呈现时对 A 的判决，2 与 1 为强胜、胜，−2 与−1 为强负、负，0 为平局，9 为该顺序无分，两项皆 8 是缺行的占位。第一场 A 为基线，第二场 A 为候选。每行两次判断绝非两道独立题。额外的缺行占位置于末尾，不进原程序。
- length、header、list、bold 顺序为词元数、标题、列表项和加粗计数。旧版另有 [base.csv](history/base.csv) 存基线特征。wrapped 为 1 时记录中的回答带字典外包装。新版末四列 bl、bh、bt、bb 是基线同序特征，缺行使用四个零作占位。
- 旧版 fit 表的 rows 为展开行数，m、s、g 依次给出各列均值、标准差和系数。scores 表的 beta 为原始参数，base 为基线标志，length 和 local 为榜中及重建的整数平均长度。rank 和 rank2 为一位显示分下的并列名次。旧版主要对照只改 utils_math.py 第 127 行后的读数，保留正则和所有判决。
- v2.0 的 moments 表记录展开行数、四列均值和样本标准差，fits 表每行一次拟合。b 列为各模型系数，g 列为风格系数。scores 中 published 取发布榜，original 为本地原程序，zero 为同一组参数按原始零差读数。p05、p50、p95 是上游 100 个胜率的分位数，print 是显示的一位小数。rank 和 candidate 分别表示含基线、去掉基线的显示名次，基线的 candidate 为 0。均按严格高于该分的行数加一。
- v2.0 的 gradient 表记录每轮负对数似然总和和最大绝对梯度分量。sensitivity 的 refit 是只去掉减均值再拟合，proposal 是只换拟合器。printed_path 是这条路径经上游胜率函数所得的中位数，未做末位舍入。at_zero 为同一路径按原始零差用双精度回代的中位数。两者与主对照用途不同。
- seeds 表每行对应种子和模型。before、after 为未舍入中位数，rank、rank2 为它们对应的名次。printed、printed2 与 print_rank、print_rank2 为一位小数结果。种子 0 与完整入口获得的 100 组拟合参数一致。另用 replay.py 加 --seed 4 和裁判 1，或 --seed 6 和裁判 2，可复现文中的两对换位。
- 原命令按文件系统枚举，抽样使用整数下标。首轮记录实际次序，重跑默认按清单顺序提供同一组路径，脚本源码保持原字节。加 --native 时完全使用文件系统顺序，次序不同会提示。控制分支只改临时副本的一处，回看原仓库不会有改动。

## 新榜编号

按两位裁判发布榜中模型名的字典序，编号共用。第 24 行为基线。名称只用来对应公开数据的历史编号。

| 编号 | 模型 | 编号 | 模型 |
|---:|---|---:|---|
| 1 | Athene-V2-Chat | 15 | gemma-3-27b-it |
| 2 | Llama-3.1-Nemotron-70B-Instruct-HF | 16 | gpt-4.1 |
| 3 | OpenThinker2-32B | 17 | gpt-4.1-mini |
| 4 | QwQ-32B | 18 | gpt-4.1-nano |
| 5 | Qwen2.5-72B-Instruct | 19 | gpt-4.5-preview |
| 6 | Qwen3-235B-A22B | 20 | llama4-maverick-instruct-basic |
| 7 | Qwen3-30B-A3B | 21 | o1-2024-12-17 |
| 8 | Qwen3-32B | 22 | o1-2024-12-17-high |
| 9 | Qwen3-4B | 23 | o3-2025-04-16 |
| 10 | claude-3-5-sonnet-20241022 | 24 | o3-mini-2025-01-31 |
| 11 | claude-3-7-sonnet-20250219-thinking-16k | 25 | o3-mini-2025-01-31-high |
| 12 | deepseek-r1 | 26 | o4-mini-2025-04-16 |
| 13 | gemini-2.5 | 27 | o4-mini-2025-04-16-high |
| 14 | gemini-2.5-flash | 28 | s1.1-32B |
