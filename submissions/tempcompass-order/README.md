# 新主张 · https://aclanthology.org/2024.findings-acl.517/

## 一句话标题

TempCompass 判断题保留组内原序时，只看题号和每组题数可答对 99.55%

## 一分钟读懂

判断视频中的车是否在加速，本来要看它怎么动。TempCompass 把同一视频、同一考察维度的问题放在一组。拿到整组的程序只要知道有几题、当前是第几题，就能试着把前一半答成 Yes，其余答成 No。公开题库中两种答案总数只差一道，可按这个规则能答对 2,453 题中的 2,442 题。只把同组题目倒过来，就只对 10 题。分组和顺序都可见时，答对这些题并不足以证明程序理解了视频。

## 原说法

TempCompass 用内容相似但动作等细节不同的视频，减少模型靠语言习惯或一帧画面猜对的机会。作者要求生成等量正反问题，报告全库判断题的两类答案分布均衡（Liu et al. 2024）。论文没有声称打乱过组内题序。

## 动手核对

在公开的 yes_no.json 中看两个各有 6 题的 direction 列表，视频编号分别为 1034419625 和 1111657885_reverse。先遮住题文，前 3 题猜 Yes，后 3 题猜 No。第一组前后各有 3、0 个 Yes，第二组各有 0、3 个 Yes。算算两组各能猜对几题，再看全库结果。

## 核对结果

两组各有三个 Yes，按位置猜却分别全对、全错。原评分程序实测，保留 501 个列表原序答对 2,442/2,453 题，组内倒序后复算只对 10/2,453 题。组内均匀打乱的理论平均正确率为 49.997%。

## 证据边界

制题模板先列正例，解析时保留行序，可能解释这一规律。它需要看到分组和题序。一次只接收一题且无位置提示的模型无法直接套用。未证明论文中的模型用了这条规则，也无法据此改算论文成绩或排名。

## 来源定位

https://aclanthology.org/2024.findings-acl.517.pdf Findings of ACL 2024，第 3.2.1 节、附录 A.2、A.3 和图 5、6（Liu et al. 2024）。 https://github.com/llyx97/TempCompass/tree/e1b463166400633e6061962d890a9ae85db29f70 版本 e1b4631，questions/yes_no.json 中各视频下的维度列表，eval_yes_no.py 第 10 至 60 行。

## 调查记录

### 要核对的问题

只给预测程序一列正整数，每个数字表示一组有多少道题。它按原顺序交回答案，能否在这版 TempCompass 的 Yes/No QA 中达到 99%？这是查看公开文件后提出的描述性复算，99% 是方便核查的门槛。没有预注册，也没有留出新题来验证泛化。复算只涉及这个子任务。

[正式论文](https://aclanthology.org/2024.findings-acl.517/)第 3.2.1 节解释了视频配对的目的，第 3.4 节介绍先按规则判分、匹配失败再交给语言模型的流程。作者在局限部分也承认语言和画面线索仍可能起作用（Liu et al. 2024）。本次检查的是文件顺序这种额外信息。

### 复算单位与分母

[附录 A.2](https://aclanthology.org/2024.findings-acl.517.pdf#page=13)介绍了正反问题的生成方式，[图 5](https://aclanthology.org/2024.findings-acl.517.pdf#page=14)列出 2,453 道判断题，图 6 展示全局答案分布。正文第 3.2.4 节写了 410 个视频和 500 条元信息（Liu et al. 2024）。这里直接数 [JSON](https://raw.githubusercontent.com/llyx97/TempCompass/e1b463166400633e6061962d890a9ae85db29f70/questions/yes_no.json) 中非空的“视频编号、考察维度”列表，得到 410 个视频、501 个列表。逐键对照 [meta_info.json](https://github.com/llyx97/TempCompass/blob/e1b463166400633e6061962d890a9ae85db29f70/meta_info.json) 的 500 个非空 eval_dim 项，唯一多出的列表是视频 `1077146132` 的 `order`。元信息中该值为空，题库中有 6 题，位置规则全部命中。上游评分对 order 单独归类，这 6 题正常计入。只保留元信息非空的 500 组，结果为 2,436/2,447（99.55%）。

每个视频可有几个列表。按文件重数，340 个视频只有一个列表，另有 50、19、1 个视频分别有两个、三个、四个列表。答案合计 1,226 个 Yes、1,227 个 No。每题权重相同。分母包含所有奇数长度组与所有反例。

### 一列数字如何生成答案

[预测脚本](evidence/position.py)在临时空目录单独运行，标准输入每行仅一个整数 n。第 1 题到第 ⌊n/2⌋ 题答 yes，其余答 no。遇到七题就答三次 yes、四次 no。程序不知道视频或维度的名字。驱动脚本读取原文件，在预测结束后才把答案与题文、标签合并供计分。

[题目生成提示](https://github.com/llyx97/TempCompass/blob/e1b463166400633e6061962d890a9ae85db29f70/prompt_templates.py#L131-L151)的示例先列正题、再列反题。[生成脚本](https://github.com/llyx97/TempCompass/blob/e1b463166400633e6061962d890a9ae85db29f70/question_gen_yes_no.py#L32-L44)在每个视频的各个维度下保存结果，[解析器](https://github.com/llyx97/TempCompass/blob/e1b463166400633e6061962d890a9ae85db29f70/utils/eval_utils.py#L64-L76)逐行追加问题。这套程序可以产生观察到的顺序。没有原始生成日志，不能确定每个列表的编辑过程。附录 A.2 所说的选项位置随机化涉及多选题和 Caption Matching 的题内选项（Liu et al. 2024），这次核对的是判断题的跨题顺序。

### 原评分和对照

按文件原序预测后，用未改动的 [eval_yes_no.py](https://github.com/llyx97/TempCompass/blob/e1b463166400633e6061962d890a9ae85db29f70/eval_yes_no.py#L10-L60) 在空结果目录加 `--disable_llm` 跑分。全部 2,453 项都被规则匹配，未调用模型。逐条检查结果与预测、标签直接比较完全相同。[汇总函数](https://github.com/llyx97/TempCompass/blob/e1b463166400633e6061962d890a9ae85db29f70/utils/eval_utils.py#L20-L41)把百分比保留一位小数，显示 99.6。下表保留更多位，其他行由同一逐题相等判定复算。

| 预测时能看到的信息或改变的条件 | 答对题数 / 2,453 | 正确率 |
| --- | ---: | ---: |
| 每个列表的题数和原位置，按一半划分 | 2,442 | 99.5516% |
| 同组题目连同标签一起倒序，预测位置不变 | 10 | 0.4077% |
| 同组题目均匀打乱一次，随机种子 2024 | 1,266 | 51.6103% |
| 只知道每组从哪题开始，固定前两题答 Yes | 2,049 | 83.5304% |
| 同一视频各维度合为一组，再按一半划分 | 2,090 | 85.2018% |
| 全库合为一组，再按一半划分 | 1,231 | 50.1834% |
| 每一题都答 No | 1,227 | 50.0204% |

组内均匀打乱时，若一组 n 题中有 y 个 Yes，前 k = ⌊n/2⌋ 个位置的预期命中数是 k × y / n，其余位置是 (n − k) × (n − y) / n。把两项对所有组求和得 8,585/7 题，再除以 2,453 得 49.9971%。这是精确期望，和表里那一次实际打乱有区别。程序只需置换标签向量就能复算，因为这种预测完全不读题文。

共有 495 个列表全对。其余六个中，一个六题组全错，另外五组各错一道。导读中的第二组就是全错的反例。奇数长度组倒序时中间一题的位置不动，所以倒序答对的数量不必等于原序答错的数量。五个维度的逐项分母和分子见[结果表](evidence/results.csv)。

### 适用范围和版本复查

[参考推理代码](https://github.com/llyx97/TempCompass/blob/e1b463166400633e6061962d890a9ae85db29f70/run_qwen2_vl.py#L87-L96)每次把视频和单道问题送入模型。外层程序能看到列表结构，传入的文本没有附上这个题号和组内题数。若模型没有历史、拿不到分组位置，本实验的输入条件就不成立。保留题库本身，组内独立洗牌并隐藏原始位置，即可使本规则在平均意义上回到约一半。

在 2024 年 8 月的[仓库快照](https://github.com/llyx97/TempCompass/blob/1699d07e609fd77600e97e72ef7a2b9eac2070b3/questions/yes_no.json)中，判断题文件与本次固定版本字节一致。另按视频和维度对齐 [predictions](https://github.com/llyx97/TempCompass/tree/e1b463166400633e6061962d890a9ae85db29f70/predictions) 下 Gemini、Reka Core、Reka Flash、Video-LLaVA 的已存记录，各自 501 个列表的题文和标签顺序均与题库一致。这里允许 JSON 外层对象键的顺序不同。这只能核对存档格式，无法还原每个模型调用的上下文。

按照仓库链接核对了 [Hugging Face 镜像](https://huggingface.co/datasets/lmms-lab/TempCompass/blob/c8a67d88a3bc6fd4b2f9ae2f9e112668fbe05722/yes_no/test-00000-of-00001.parquet)。按 JSON 文件顺序展开后，视频编号、维度、题文和标签四个字段共 2,453 行逐行相符。多处存档共享源数据，不能算作独立样本。本次没有运行视频模型，也没有据此推测哪条历史预测受到了影响。

### 离线复算与公开范围

下载[作者仓库固定版本](https://codeload.github.com/llyx97/TempCompass/tar.gz/e1b463166400633e6061962d890a9ae85db29f70)，按原字节解压，避免换行符转换。以下命令在投稿目录中执行，将 `TC` 设为解压目录。使用 Python 3.12.16、requests 2.32.5 和 tqdm 4.67.1。依赖用于运行上游脚本。无需视频、模型、密钥或联网评分。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install requests==2.32.5 tqdm==4.67.1
TC=/path/to/TempCompass-e1b463166400633e6061962d890a9ae85db29f70
.venv/bin/python evidence/audit.py "$TC" > reproduced.csv
diff -u evidence/results.csv reproduced.csv
```

若要复查镜像，另安装 pyarrow 25.0.1，下载上述镜像链接中的 Parquet 文件，在命令中追加 `--mirror 本地文件路径`。镜像复查只增加标准错误输出。结果表中 `perfect_groups` 与 `equal_count_groups` 分别统计全对组和两类答案等量的组。两者数目碰巧都是 495，成员不同。其余各行按题计，期望行的分子为分数。

| 附件 | 来源与用途 | 拟公开许可 |
| --- | --- | --- |
| [position.py](evidence/position.py) | 本次编写，只读各组题数并输出预测 | MITNC-1.0 |
| [audit.py](evidence/audit.py) | 本次编写，校验输入摘要，调用原评分程序，检查逐行输出并复算对照 | MITNC-1.0 |
| [results.csv](evidence/results.csv) | 两个脚本在固定公开输入上生成的汇总计数 | CC BY 4.0 |

本稿按题名、DOI 和 arXiv 编号核对登记库及已有 PR，并查看了上游公开问题记录。附件不包含题库、逐题答案、视频、模型输出或上游代码。外链材料沿用原许可。OpenAI Codex（GPT-6）参与选题、查找来源、编程、执行、核对和写作。复算共享一套输入，未经过独立人工重复实验。投稿人的利益关系和授权见 PR 声明。
