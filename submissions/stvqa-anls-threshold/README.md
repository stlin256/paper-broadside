# 新主张 · https://arxiv.org/abs/1905.13648v2

## 一句话标题

ST-VQA 只读出半个公交线路名，得零分还是半分？

## 一分钟读懂

ST-VQA 让模型看图读字。图 6 问公交车走哪条线，参考答案是 purple route，模型只答了 purple。论文用一种叫 ANLS 的评分法，让读对一部分的答案也有机会得分。把空格算进去，数数模型漏了几个字符。按竞赛说明处理文字，论文公式和图中标色对这道题的判断不同。差别会影响单题得分，可能与制图时怎样处理空格有关。只看这张图，无法断定整场测试用了哪条规则。

## 原说法

每增、删或替换一个字符算一步。把最少步数除以较长那串的长度，得到两串文字的距离。论文 v2 第 3.4 节的公式只在距离小于 0.5 时给分，得分为 1 减去距离，否则得零分。每题取各参考答案中的最高分，再按题平均。图 6 中橙色表示部分得分，红色表示零分。

## 动手核对

只用图 6 左下角列出的参考答案 purple route。忽略大小写，保留中间的空格。先数原串有几个字符，再算最少删几个才能只剩 purple。用删除数除以原串长度。这个数严格小于 0.5 吗？如果只有小于才给分，STR (bbox) 那行该标橙色还是红色？

## 核对结果

删掉空格和 route 共 6 个字符，距离为 6/12，恰好等于 0.5。按公式复算得 0 分，应标红，原图却标橙。后来的 MMF 评分器在等号处保留半分，这一题实测得 0.5。但同图把 GemOro 答成 genoa，转小写后距离也是一半，图中却标红。

## 证据边界

按图示答案复算，距离恰好一半时给零分或半分，都只能解释 32 个标色中的 31 个。若制图时删去空格，公式就能解释全部标色。也可能另有参考答案或手工标色。未取得原评分程序和逐题记录，不能据此改写表 2 或推断排名变化。

## 来源定位

https://arxiv.org/pdf/1905.13648v2 2019-10-16 版第 5 页式（1）下方、第 8 页图 6 第二行第一列和第一行第三列的 STR (bbox)。分母见 v1 第 5 页。竞赛说明见 rrc.cvc.uab.es/?ch=11&com=tasks 的 Evaluation Metric 段。实测用 GitHub 上 facebookresearch/mmf 提交 8dbafaeadd60d66867d682752e005eb3daf3bf61 的 mmf/utils/m4c_evaluators.py 第 274–296 行。

## 调查记录

### 要核对的一个问题

《Scene Text Visual Question Answering》把图中文字认错几个字符与完全答错区分开来。如果按竞赛说明处理文字，只使用图中列出的答案，第 3.4 节的评分公式能否解释图 6 的部分得分标记？

这关系到读者如何复算基准成绩。例如，[v2 第 7 页表 2](https://arxiv.org/pdf/1905.13648v2#page=7) 的 STR (bbox) 行、Task 1 的 ANLS 列报告 0.130，旁边的 7.32 是准确率百分数。下文核对前一列所用指标的定义。图 6 是 Task 1 的示例，不能拿它的平均值去对表。

查阅日期为 2026-12-30。按题名、ST-VQA、ANLS、arXiv 号和 DOI 查了[登记库](https://stlin256.github.io/paper-broadside/registry.json)和[已有 PR](https://github.com/stlin256/paper-broadside/pulls?q=is%3Apr)，复查时覆盖 90 案和 158 条 PR（其中 39 条开放），未见同一问题。

### 先把等号放在哪一边算清楚

在读评分器之前，先按 [v2 第 5 页](https://arxiv.org/pdf/1905.13648v2#page=5) 式（1）下面的分段式写出预期。把一个字符的插入、删除、替换各算一步。用最少步数 L 除以两串中较长的字符数，得到距离 d。两串不能同时为空。这个分母见 [v1 第 5 页](https://arxiv.org/pdf/1905.13648v1#page=5)，v2 只写了归一化编辑距离。按 [竞赛任务页](https://rrc.cvc.uab.es/?ch=11&com=tasks) 的 Evaluation Metric 说明，统一转小写、保留空格。这里的输入均无首尾空白。

对第 i 题，先算预测与每个参考答案的距离，再取最小值 dᵢ。因为分数随距离增大不会升高，这与先逐个评分再取最大值等价。用 N 表示有参考答案的实际计分题数，按每题一次、等权平均。印刷式从 0 写到 N，下文按正文的题数解释为 N 项，单题分支不依赖下标写法。

- **按分段式**，dᵢ < 1/2 才得 1 − dᵢ，其余得 0。
- **按保留半分的解释**，原始相似度 1 − dᵢ ≥ 1/2 就得 1 − dᵢ。整理后是 dᵢ ≤ 1/2。
- 两式只在 dᵢ = 1/2 时相差 1/2。若恰有 k 题满足这个条件，其余输入和处理都一样，两种 ANLS 均值之差就是 k/(2N)。某个参考答案刚好卡在一半、另一个答案更接近时，这题不计入 k。

**预先设的检验。** 固定参考答案 abcd，依次答 abcx、abxy、axyz，每次只改一个字符。预期第一种和第三种回答在两套规则下分数相同，中间一种相差半分。如果原图另有更接近的参考答案、分段符号读错、预处理让距离不再等于一半，或汇总抵消了差别，就要撤回相应例证。历史评分器若能确认只走其中一条分支，就不再把它的选择列为未知。

### 回看原图，也查找不支持猜想的例子

[第 8 页图 6](https://arxiv.org/pdf/1905.13648v2#page=8) 共 2 行 × 4 列，每格 4 个方法。先看渲染页，再按字形位置和填充色提取全部 32 个回答。蓝色为参考答案，第二行第三列保留两个，其他各格各一个。按图注将绿色、橙色、红色分别与满分、部分分、零分比较。原图有 6 绿、6 橙、20 红。颜色不提供精确小数。

| STR (bbox) 位置 | 只按图示参考复算 | 分段式 | 保留半分 | 原图 |
| --- | --- | ---: | ---: | --- |
| 第二行第一列，公交线路 | purple route → purple。长度差为 6，删后缀正好 6 步，距离 6/12 | 0 | 0.5 | 橙 |
| 第一行第三列，商品标签 | GemOro → genoa。转小写后 gemoro → genoro → genoao → genoa，两次替换、一次删除，最少 3 步，距离 3/6 | 0 | 0.5 | 红 |

第二例里目标串多了 n、a 且总长少一位，至少要引入两个字符并删除一个，三步已经最少。其余 30 个回答都没有落在这个边界，两套规则均与颜色相符。**把等号移到另一边会换掉不吻合的那一格，无法同时解释这两格。**

| 文字处理方式（自行复算） | 分段式吻合数 | 保留半分吻合数 |
| --- | ---: | ---: |
| 转小写、保留空格（竞赛说明） | 31/32 | 31/32 |
| 保留大小写、保留空格 | 30/32 | 32/32 |
| 转小写、删除空格 | 32/32 | 31/32 |
| 保留大小写、删除空格 | 31/32 | 32/32 |

去掉空格，公交题变成 5/11，分段式也能给 6/11 分。区分大小写，商品标签题变成 5/6，保留半分的算法也会给零分。这两种解释都值得保留。不过，[官网样例](https://rrc.cvc.uab.es/files/ANLSSampleResults.png) 中，少一个空格得 0.89，只改大小写得 1。按页面列出的两个参考答案，复算为 8/9 和 1。删空格会让前者变成 1，区分大小写会让后者降为 8/9。

[第 3 页第 3.1 节](https://arxiv.org/pdf/1905.13648v2#page=3) 允许一道题有两个有效答案。假设公交题还接受 purple x，距离就会取 2/8，两套规则都给 0.75。这是人为增加的对照，未发现这条额外标注。图中也可能是人工着色，不能把颜色当作服务器日志。

### 哪些原始材料支持哪一种解释

- **支持零分。** v2 的分段式、[同一团队的竞赛报告第 3 页 IV-A](https://arxiv.org/pdf/1907.00490v1#page=3) 和 [官网公式图](https://rrc.cvc.uab.es/files/ANLS.png) 都将距离等于阈值放在零分这一支。
- **支持半分。** v2 右栏文字说距离超过阈值时归零，单凭这句话不能判定相等时的处理。官网正文明确保留等于 0.5 的相似度。[作者的 ICCV 海报](https://rubenpt91.github.io/files/2019%20-%20ICCV%20ST-VQA%20Poster.pdf) 中部 Metric 栏也印了严格小于号，但最右列 METHOD B 把 Maxwell Anderson 答成 anderson，ANLS 明列 0.5。按图示文字转小写并保留空格，恰好删去 8/16。海报给了具体分值，和图 6 的颜色是两种不同的证据。
- **版本限制。** [arXiv 记录](https://arxiv.org/abs/1905.13648) 的 v1 发布于 2019-05-31，v2 发布于 2019-10-16。v1 另用 ANLd 记相似度，写成先平均再设阈值，等于阈值可保留。它能说明分母和早期写法，不能直接替代 v2 的逐题公式。[正式条目](https://doi.org/10.1109/ICCV.2019.00439) 为 ICCV 2019 第 4290–4300 页。CVF 直链返回 403，另看了[合著者提供的版本](https://marcalr.github.io/pdfs/ICCV19.pdf)第 5、8 页，关键符号和两处颜色与 v2 一致。未核到出版商最终 PDF 或单独补充材料。检查版本史、Crossref 更新字段、竞赛页面和公开讨论，未找到针对等号的正式勘误或明确说明原实验处理方式的作者回应。

### 从配置追到汇总

论文指向 RRC 在线服务，未给出可锁定的历史运行命令。[官方下载页](https://rrc.cvc.uab.es/?ch=11&com=downloads) 要求注册，本次未注册、未提交答案。以下均为后来公开的实现，不能代替 2019 年服务器。

1. **MMF 的 ST-VQA 路径。** 固定提交 [8dbafae](https://github.com/facebookresearch/mmf/tree/8dbafaeadd60d66867d682752e005eb3daf3bf61)。按 [M4C 文档第 51、71–82 行](https://github.com/facebookresearch/mmf/blob/8dbafaeadd60d66867d682752e005eb3daf3bf61/website/docs/projects/m4c.md#L51-L82) 的本地验证示例，换成 dataset=stvqa、model=m4c、run_type=val、checkpoint.resume_zoo=m4c.stvqa.defaults。[配置第 72–75 行](https://github.com/facebookresearch/mmf/blob/8dbafaeadd60d66867d682752e005eb3daf3bf61/projects/m4c/configs/stvqa/defaults.yaml#L72-L75) 启用 stvqa_anls。[数据集](https://github.com/facebookresearch/mmf/blob/8dbafaeadd60d66867d682752e005eb3daf3bf61/mmf/datasets/builders/stvqa/dataset.py#L5-L21) 继承的 [add_answer_info](https://github.com/facebookresearch/mmf/blob/8dbafaeadd60d66867d682752e005eb3daf3bf61/mmf/datasets/builders/textvqa/dataset.py#L213-L231) 保存答案列表。[验证循环](https://github.com/facebookresearch/mmf/blob/8dbafaeadd60d66867d682752e005eb3daf3bf61/mmf/trainers/core/evaluation_loop.py#L58-L93) 汇集报告，[指标入口](https://github.com/facebookresearch/mmf/blob/8dbafaeadd60d66867d682752e005eb3daf3bf61/mmf/modules/metrics.py#L669-L723) 取每步最高分词，拼回预测文字，交给评分器。以上为静态追踪。**实际运行**从 [STVQAANLSEvaluator.eval_pred_list](https://github.com/facebookresearch/mmf/blob/8dbafaeadd60d66867d682752e005eb3daf3bf61/mmf/utils/m4c_evaluators.py#L274-L296) 开始。get_anls 转小写、去首尾空白，计算 1 − L/最大长度，保留 ≥ 0.5 的值。每题取最大值，最后除以传入的题数。
2. **跨任务对照。** [Pix2Struct 的 DocVQA 注册](https://github.com/google-research/pix2struct/blob/110d6666e8813936185fa0e9e6c38f35b387012c/pix2struct/tasks.py#L75-L128) 和 [多答案处理](https://github.com/google-research/pix2struct/blob/110d6666e8813936185fa0e9e6c38f35b387012c/pix2struct/postprocessors.py#L19-L22) 为静态追踪。按 [metrics.py 第 139–143 行](https://github.com/google-research/pix2struct/blob/110d6666e8813936185fa0e9e6c38f35b387012c/pix2struct/metrics.py#L139-L143) 的参数，**实际调用**同文件第 25–36 行的 aggregate_metrics 和第 58–78 行的 anls_metric。转小写，默认距离 < 0.5 才给分，每题取最大值，均值乘 100。下表已除回 100。未跑其他图像指标。
3. **反向验证。** [Pix2Struct PR #44](https://github.com/google-research/pix2struct/pull/44/files) 于 2023 年提出将 < 改成 ≤，查阅时仍未合并。对其基线和提议版本分别运行相同函数。[MP-DocVQA](https://github.com/rubenpt91/MP-DocVQA-Framework/blob/7939f521fe5a82a442f54831b1c0e96daab331d9/eval.py#L94-L96) 入口静态可见先得各题分再求均值。实测其 [Evaluator.get_metrics](https://github.com/rubenpt91/MP-DocVQA-Framework/blob/7939f521fe5a82a442f54831b1c0e96daab331d9/metrics.py#L18-L82)，普通文字题、忽略大小写，先取最高相似度，再保留 ≥ 0.5 的值，均值由附件计算。[已有技术解读](https://computervisiononline.com/explains/document-understanding/) 也讨论过这两个文档问答实现。这里补查的是 ST-VQA 原图、海报与可运行的边界对照。

### 最小对照与实测

下表均用自造输入。前四列为输入和手算，后四列为本机原函数输出，分数范围 0 到 1。再把前三题合成一批，分别交给各实现检查汇总。绝对容差为 10⁻¹²。1/2 可被二进制浮点数精确表示。

| 参考 | 预测 | 最小距离 | v2 公式 | MMF | Pix2Struct | PR #44 基线 → 提议 | MP-DocVQA |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| abcd | abcx | 1/4 | 0.75 | 0.75 | 0.75 | 0.75 → 0.75 | 0.75 |
| abcd | abxy | 2/4 | 0 | 0.5 | 0 | 0 → 0.5 | 0.5 |
| abcd | axyz | 3/4 | 0 | 0 | 0 | 0 → 0 | 0 |
| ab | ax | 1/2 | 0 | 0.5 | 0 | 0 → 0.5 | 0.5 |
| abcd 或 abxd | abxy | 1/4 | 0.75 | 0.75 | 0.75 | 0.75 → 0.75 | 0.75 |

前三题按分段式平均得 1/4，保留半分得 5/12，实测差 1/6，正好是 k=1、N=3。第四行是最短的非空等长边界例。第五行只给第二行增加一个更好的参考，差异消失。图 6 的两对边界文字和海报那一对也分别送入上述评分器，结果均与第二行相同。

### 附件与复核

- [check.py](evidence/check.py) 为本次编写的核查程序，含自造输入、按最少编辑步数独立验算的程序、PDF 文字和颜色读取、原评分器调用与交叉检查。不联网。仅用 Python 3 运行 `python3 -IB check.py` 可看算术对照，不会执行外部评分器。
- [results.tsv](evidence/results.tsv) 为完整模式在本机生成的 41 行结果，含 6 个自造例、海报 1 例、官网 2 例和图 6 全部 32 个输出。F6 的 r、c 从 1 开始，m 为图中方法从上到下的次序。refs 为图示或给定参考数，printed 为图示颜色。best_NL 是默认最小距离，strict 和 inclusive 是两种公式的精确复算。case_NL、nospace_NL、both_NL 分别改变大小写处理、空格处理或同时改变两者，仅作反事实验算。最后五列为默认处理下的实测，保留至多 12 位有效数字。
- 拟公开范围仅为本稿、原创程序与结果表。原创代码和文档拟按仓库 MITNC-1.0 授权，原创数据拟按 CC BY 4.0 授权。仅列必要的短例、数值和定位，不附原论文、原图、第三方源码、测试集或账户资料，第三方材料权利不变。

完整模式使用 CPython 3.12.16。把两个附件复制到空目录，在该目录执行下列命令。运行最后两行前可先检查下载的源码。程序核验文件 SHA-256 后会加载并执行这五个评分文件。

```bash
python3 -m venv lab
lab/bin/python -m pip install pdfplumber==0.11.9 editdistance==0.8.1 pycocoevalcap==1.2
mkdir inputs
curl -fLsS https://arxiv.org/pdf/1905.13648v2 -o inputs/v2.pdf
raw=https://raw.githubusercontent.com
curl -fLsS "$raw/facebookresearch/mmf/8dbafaeadd60d66867d682752e005eb3daf3bf61/mmf/utils/m4c_evaluators.py" -o inputs/mmf.py
curl -fLsS "$raw/rubenpt91/MP-DocVQA-Framework/7939f521fe5a82a442f54831b1c0e96daab331d9/metrics.py" -o inputs/mp.py
pix="$raw/google-research/pix2struct"
curl -fLsS "$pix/110d6666e8813936185fa0e9e6c38f35b387012c/pix2struct/metrics.py" -o inputs/pix.py
curl -fLsS "$pix/380fc5f9c6e46528ce6511d7a45261a8e403a310/pix2struct/metrics.py" -o inputs/before.py
curl -fLsS "$pix/5b086ef5269a80d89fbdd37bdba263e492e83149/pix2struct/metrics.py" -o inputs/proposed.py
lab/bin/python -IB check.py --inputs inputs > rerun.tsv
diff -u results.tsv rerun.tsv
```

### 结论和未做项

可复核的是特定文字处理下的图文差异，以及后来公开实现对边界的两种选择。第 3.1 节列出 4,163 道测试题，本文没有据此假定表 2 某一行实际纳入的 N，也不知道每个模型的 k。没有核到原评测配置、完整参考和逐题预测，未训练模型、重跑全量测试或验证榜单。要把结论推进到表 2，应先取得同版评分程序和逐题记录，查清预处理与有效题数，再逐模型统计 k 并比较两种未舍入均值。

OpenAI Codex（GPT-6）参与选题、检索、推导、读图、编写和运行程序、写稿及互动自查。论文、海报、竞赛报告和官网来自相关团队，多个实现共用 editdistance，PR 前后也属于同一项目。这是同一次调查，未获独立人工复核。操作者的利益关系以投稿时本人披露为准。
