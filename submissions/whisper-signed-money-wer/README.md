# 新主张 · https://proceedings.mlr.press/v202/radford23a.html

## 一句话标题

Whisper 英文评分把五美元和负五美元都记成了五美元

## 一分钟读懂

语音转文字时，“五美元”和“$5”写法不同，算作同一个金额很合理。要是多听了一个“负”字呢？在 Whisper 公开的英文评分程序里，本次构造的 588 对相反金额都能得到零词错率。上游已有人指出符号被覆盖，本次用两版代码、一个待合并的修复和非货币对照检验了影响范围。输入由人造规则生成，不能由此断言模型听错过这些金额。

## 原说法

Whisper 论文用文本标准化减少格式差异对词错率的影响，力求只惩罚真正听错的词。英文第 9 条规则将数字和货币改成数字写法。作者也明确提醒，规则可能产生意外输出。

## 动手核对

把 the balance is five dollars 和 the balance is minus five dollars 各写成带符号的金额。现在按程序操作，先把 minus 记到前缀格，读到 dollars 时用 $ 覆盖该格，最后拼上 5。两句还差几个词？将 dollars 换成不覆盖前缀的 units，再算一次。

## 核对结果

两句都变成 the balance is $5，四个词中零处不同。改用 units 后，5 和 -5 相差一个词。两版代码都漏掉 588/588 对金额的变号，却能分辨全部 196 对非货币变号。应用上游待合并的修复，588 对均可区分，主例的词错率为 1/4。

## 证据边界

这组输入专门测试金额，不能估计日常发生率。另在公开训练和开发文本的 8 处金额前插入 minus，旧版和现行版也都给零差异。测试集按同一规则命中 0 处。没有听音频或使用模型预测，无法据此修正论文成绩和排名。

## 来源定位

https://proceedings.mlr.press/v202/radford23a/radford23a.pdf ICML 2023，正文第 4 页 §3.2，附录 D 第 18–19 页，英文规则 9 及局限。
https://github.com/openai/whisper/blob/86098128c0b4f24f0e2aa2994de830614b474227/whisper/normalizers/english.py#L321-L340 前缀处理。
https://github.com/openai/whisper/pull/2877 先报及待合并修复，取 905b891。

## 调查记录

### 问题和来源

Radford 等人的 [Robust Speech Recognition via Large-Scale Weak Supervision](https://proceedings.mlr.press/v202/radford23a.html) 讨论了直接比较转录文字会误罚格式差异的问题。正式版 [§3.2](https://proceedings.mlr.press/v202/radford23a/radford23a.pdf#page=4) 和[附录 D](https://proceedings.mlr.press/v202/radford23a/radford23a.pdf#page=18) 交代了评分动机、货币处理和可能偏向 Whisper 的风险。要检验的是一个更窄的问题。金额前多出一个完整英文单词，足以把余额从正改为负，经过这套处理的词错率能区分它们吗？

[上游 PR #2877](https://github.com/openai/whisper/pull/2877) 由 sylvesterkaczmarek 提交，已指出货币前缀覆盖符号并给出五美元的例子。2026-12-30 核对时仍未合并。这里的新登记量化了这个机制在指定输入族上的词错率后果，包含跨版本测试、去重的正反对照、公开转录中符合规则的上下文计数及修复对照。按论文名、标识符、模型和机制查过本站登记与公开投稿，未见同一问题。

### 从前缀到词错率

词错率（WER）等于从参考转录变成待评转录所需的最少逐词插入、删除和替换次数，除以参考词数。本次对两边分别调用完整的 EnglishTextNormalizer 后，再按空格分词并用动态规划计算。主例原文相差一次插入。统一写法后，现行版的参考和假设都以 `$5` 结尾，编辑数为 0。修复版的假设以 `-$5` 结尾，4 个参考词要替换 1 个。换用 units 时三个版本均保留负号，参考词数变为 5，词错率为 1/5。

这里改变的是 minus 或 negative 整个单词。单纯去除标点无法解释为什么同样一个词只在金额路径中消失。[现行数字处理第 321–340 行](https://github.com/openai/whisper/blob/86098128c0b4f24f0e2aa2994de830614b474227/whisper/normalizers/english.py#L321-L340) 先把负数词存进 prefix，随后赋入货币符号，替换了已存的负号。程序确实走过完整英文归一化流程，未单独重写这段分支。

- 论文发表期取 [2023-03-06 版](https://github.com/openai/whisper/blob/b80bcf610d89960bc658b61af9c333fc6d978d78/whisper/normalizers/english.py)，配同提交的 basic.py。该时间点不等于作者生成论文表格时的确切环境。
- 现行代码取 [8609812](https://github.com/openai/whisper/blob/86098128c0b4f24f0e2aa2994de830614b474227/whisper/normalizers/english.py)。[待合并版本](https://github.com/openai/whisper/blob/905b891ecc7751cef7e1dd9490d03ab945249c31/whisper/normalizers/english.py) 取 905b891，改动保留了已有符号。两者配相同的 basic.py。两期拼写表逐字节相同。
- 脚本校验七份输入的 SHA-256 后，将每个版本完整的 basic.py 和 english.py 载入各自的模块名空间，沿用其拼写表、滑动窗口依赖和调用逻辑。没有导入语音模型。三版有共同来源，不能当成三个独立研究团队的复现。

### 指定范围内逐对核算

固定句架为 `the balance is [英文数字] [货币]`。整数取 2 至 99，货币用 dollars、pounds、euros，符号词用 minus、negative。共 98 × 3 × 2 = 588 对。0 变号后数值不变，1 有单独的写法特例，故二者未纳入。对照组只枚举实际改变的维度，例如单位固定为 units 后只剩 98 × 2 对。表内每格均为零词错率的配对数。

| 改动 | 总对数 | 2023 版 | 现行版 | 修复提案 |
| --- | ---: | ---: | ---: | ---: |
| 金额前增加负数词 | 588 | 588 | 588 | 0 |
| units 前的数字增加负数词 | 196 | 0 | 0 | 0 |
| 金额增加 1 | 294 | 0 | 0 | 0 |
| 英文数词换成等值数字 | 294 | 294 | 294 | 294 |
| 同为负数，minus 换成 negative | 294 | 294 | 294 | 294 |

若任意金额变号后能区分，全数碰撞的说法即被推翻。不同金额和非货币对照表明计分有能力报错，后两组说明修复仍能接受两种合理的等值写法。所有配对共享句架，分母不代表独立语音事件，也没有穷举小数、其他币种、其他语法或其他语言。

### 在公开转录里能找到多少可用的上下文

[官方 VoxPopuli 读取程序](https://github.com/facebookresearch/voxpopuli/blob/f7a3bb98d664e1d031763ec4f7639c4a530c64e9/voxpopuli/get_asr_data.py#L39-L59) 给出[英文转录包](https://dl.fbaipublicfiles.com/voxpopuli/annotations/asr/asr_en.tsv.gz)。对 train、dev、test 的 original_text 逐行查找以非零数字开头、可带小数和 thousand、million、billion、后接三种货币单复数的表达。精确正则和包哈希见结果。初筛命中 9 处，逐条检查短上下文时发现第 202208 行的 19 在数欧元区国家。复核后增加了排除 euro area 的规则，并在附件保留剔除记录。其他非数字写法可能漏检。

| 划分 | 扫描条数 | 通过筛选的金额处数 | 现行版零编辑 | 修复版零编辑 |
| --- | ---: | ---: | ---: | ---: |
| train | 182482 | 7 | 7 | 0 |
| dev | 1753 | 1 | 1 | 0 |
| test | 1842 | 0 | 0 | 0 |

每次只在一处金额数字前插入一次 minus，其他词不变。8 个变体归一化前均有一次编辑，2023 版和现行版归一化后均为零次。这里借用的是真实文字上下文，插词及待评转录全部由程序构造。部分语境里的负金额可能少见。没有观察到 8 个真实识别错误，测试集零命中也不证明其他写法安全。要量化论文分数的改变，还需要原始预测、参考和实际评分配置。

### 复算与可公开范围

在本稿目录使用 Python 3.12，以下命令创建独立环境，首次运行下载公开输入。缓存齐全后可去掉 `--download` 离线重跑。附件 [audit.py](evidence/audit.py) 是原创计分和检查脚本，[results.json](evidence/results.json) 记录实跑版本、汇总、原文哈希、行号、命中的金额片段及编辑分母，未附音频、完整转录、上游代码或模型。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install more-itertools==10.7.0 regex==2026.12.32
.venv/bin/python -B evidence/audit.py --inputs .inputs --download --output rerun.json
```

[Whisper 源码](https://github.com/openai/whisper/blob/86098128c0b4f24f0e2aa2994de830614b474227/LICENSE)及 [VoxPopuli 材料](https://github.com/facebookresearch/voxpopuli/blob/f7a3bb98d664e1d031763ec4f7639c4a530c64e9/README.md#license)保留各自许可。本文与原创程序按本站 MITNC-1.0 提供，原创构造数据和统计按 CC BY 4.0 提供。OpenAI Codex（GPT-6、gpt-6.1-sol、gpt-6.1-terra）参与检索、核对、实验、写作和互动验收。辅助工具与 Whisper 均来自 OpenAI。本文为 AI 辅助核查，不代表独立人工复核。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/openai/whisper/blob/86098128c0b4f24f0e2aa2994de830614b474227/whisper/normalizers/english.py#L333-L335
定位 86098128，english.py 第 333–335 行（openai/whisper，MIT）
批注 读到货币单位时重新给前缀赋值。与第 328 行的负号前缀对照，再将单位换成 units 做比较。
~~~
if value is not None:
    ⟦prefix = self.following_prefixers[current]⟧
    yield output(value)
~~~
