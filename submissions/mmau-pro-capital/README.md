# 新主张 · https://ojs.aaai.org/index.php/AAAI/article/view/39430

## 一句话标题

MMAU-Pro 空间题打乱后，唯一首字母大写的选项在 210 题里全对

## 一分钟读懂

一段录音里，声音从哪边传来？MMAU-Pro 用双耳录音考查这种能力。已有研究发现答案常排在第一位，于是打乱了选项。我们照它的公开程序重排后发现，321 题里有 210 题只有一个选项以大写字母开头，选它全对。其余题选第一项，合计答对 244 题。仅把显示文字转成小写，同一规则就只对 109 题。用这批题测听觉时，还得考虑选项的写法能透露多少信息。

## 原说法

MMAU-Pro 用 325 道空间音频题考查方向等听觉能力（Kumar et al. 2026，第 22692 页）。Listen-to-Reason 报告原始选项位置不均，给每道题固定一种新顺序，所有系统共用（Mousavi et al. 2026，附录 D）。这里核对打乱后仍可见的大小写。

## 动手核对

只看重新排序后恰有一个选项首字母大写的题。该选项落在 a、b、c、d 位的题数依次为 75、64、67、4。先排除它仍在第一位的题。还剩多少题？对这些题，固定选第一项与选唯一大写开头的选项，会不会选到同一个答案？

## 核对结果

64 加 67 加 4 是 135。复算这 135 题，选大写开头的答对 135 题，总选第一项答对 0 题。另有 75 题两者都答对。其余 111 题没有唯一大写项，都按第一项答对 34 题。合计分别答对 244 和 109 题，分母均为 321。

## 证据边界

原有 325 题中，4 题按该程序找不到匹配选项。大小写可能源自编排习惯。规则是观察这批数据后选的，只测了公开选项和字母计分。没有运行音频模型，也不能由此判断论文中的模型利用了这条线索，或推断其他题型会有同样表现。

## 来源定位

https://arxiv.org/pdf/2610.10749v1#page=25 附录 D 第 24 至 25 页，选项顺序。https://github.com/poonehmousavi/listen-to-reason/blob/f310606f1680f062787b71bc3393e371c71260e5/l2r/benchmarks.py#L135-L153 载入与打乱。https://huggingface.co/datasets/gamma-lab-umd/MMAU-Pro/tree/b8516c217464d53be36d6dc334fda3cd578ed103 查 test.parquet 中的 spatial_audio。

## 调查记录

### 先区分已知的位置偏差和这次查的大小写

[AAAI 会议版](https://ojs.aaai.org/index.php/AAAI/article/download/39430/43391#page=5)第 22692 页介绍空间音频，表 4 在第 22693 页单列 Spatial。第 22693 至 22694 页介绍了用向量相似度将模型输出匹配到选项的做法（Kumar et al. 2026）。[预印本](https://arxiv.org/pdf/2508.13992v1#page=10)的表 5 还讨论了只给问题和选项时的整体表现（Kumar et al. 2025）。这次不重算这两张表。

[Listen-to-Reason](https://arxiv.org/pdf/2610.10749v1#page=24)附录 D 已报告空间题中约 97% 的正确字母是 a，因此用每题固定的排列打乱选项（Mousavi et al. 2026）。我沿用其公开代码，查的是重排后选项本身的大小写。只要某题恰有一个选项以大写字母开头，换位置就只会改变选它要填的字母。若这条线索只在正确答案排第一时有效，拿掉该位置后就应失效。

### 实际运行了哪些步骤

在 2026 年 12 月 30 日核对 [MMAU-Pro 固定数据版](https://huggingface.co/datasets/gamma-lab-umd/MMAU-Pro/tree/b8516c217464d53be36d6dc334fda3cd578ed103) 与 [Listen-to-Reason 固定提交](https://github.com/poonehmousavi/listen-to-reason/tree/f310606f1680f062787b71bc3393e371c71260e5)。复算脚本逐一检查输入文件的 SHA-256，再从源码载入指定函数。没有启动模型或导入训练程序。

1. 原题表共 5,305 行。我读取音频包末端的 731,370 字节，按 ZIP 中央目录里的文件名回答原加载器的路径存在性检查。325 条空间记录都指向目录中的单个文件。此做法没有解码录音，也不能判断文件能否播放。
2. 运行 [load_mmaupro](https://github.com/poonehmousavi/listen-to-reason/blob/f310606f1680f062787b71bc3393e371c71260e5/l2r/benchmarks.py#L135-L153)。它用去除首尾空白、转小写后的文字匹配标准答案。空间题有 4 条找不到匹配项，余下 321 条。全部类别合计保留 4,133 条单音频选择题，与附录 D 的数目相符。这里不把未匹配的 4 条计为答错。
3. 使用原 [shuffle_options](https://github.com/poonehmousavi/listen-to-reason/blob/f310606f1680f062787b71bc3393e371c71260e5/l2r/benchmarks.py#L66-L77) 的默认种子 20260925 与题号重排选项，同步移动正确字母。用于匹配的规范化文字和实际展示的文字有区别。[user_text](https://github.com/poonehmousavi/listen-to-reason/blob/f310606f1680f062787b71bc3393e371c71260e5/l2r/reason/reader.py#L58-L63) 的 ours 模板使用保留大小写的 choices_str。本次传入空的录音说明，只读取最终选项行。
4. 选择函数只接收一串真假值，表示各选项去掉字母编号后的第一个字符是否大写。恰有一个为真就选它，否则选第一项。把所选字母加上括号，用原 [extract_letter](https://github.com/poonehmousavi/listen-to-reason/blob/f310606f1680f062787b71bc3393e371c71260e5/baselines/audio_llm.py#L53) 和 [accuracy](https://github.com/poonehmousavi/listen-to-reason/blob/f310606f1680f062787b71bc3393e371c71260e5/l2r/reason/reader.py#L134-L136) 解析、计分。对照只把展示行改为小写，保持选项顺序和正确字母不动。

### 拿掉第一位后再看

| 重排后的条件 | 题数 | 固定第一项答对 | 看大小写答对 | 仅展示小写后答对 |
| --- | ---: | ---: | ---: | ---: |
| 唯一大写开头项在首位 | 75 | 75 | 75 | 75 |
| 唯一大写开头项在其他位置 | 135 | 0 | 135 | 0 |
| 没有唯一大写开头项 | 111 | 34 | 34 | 34 |
| 空间题合计 | 321 | 109 | 244 | 109 |
| 同版音乐题中恰有一项大写开头 | 44 | 6 | 8 | 6 |

只在能辨认唯一大写开头选项时作答，覆盖 210/321 题，命中 210/210。其余题也按第一项作答时，命中率为 244/321，约 76.01%。始终选第一项是 109/321，约 33.96%。差值为 135/321，约 42.06 个百分点。这只是两个确定规则在同一批题上的差值。

两组反例限制了解读。空间的八选一共 19 道，没有一题能靠唯一大写项来选，两个办法都只答对 2 题。音乐类 1,418 题里只有 44 题具备该特征，其中只答对 8 题。另有针对左右方向的研究要求原声道和交换左右声道后都答对（[Hu et al. 2026](https://arxiv.org/pdf/2610.11156#page=9)，第 9 页）。如果正确方向随声道翻转、选项文字不变，单看大小写无法同时答对两次。

### 怎样复查

用 Python 3.12.16，在稿件目录运行以下命令。程序只下载题表、压缩包目录和三个源码文件。若服务器不支持按范围读取，会中止下载。也可用 --source 指定含 FILES 中五个同名输入的目录。

```sh
python -m pip install pandas==2.2.3 pyarrow==25.0.1 numpy==2.3.5
python evidence/audit.py > repeat.csv
diff -u evidence/results.csv repeat.csv
```

[复算脚本](evidence/audit.py)为原创，按 MITNC-1.0 提供。[汇总表](evidence/results.csv)为原创计数，按 CC BY 4.0 提供。first、caps、lower 依次是三种方式的命中数。gains 和 losses 比较大小写规则与固定第一项。分组会重叠，不能把各行相加。第三方材料沿用原许可，附件不含原题、音频、原程序或逐题答案。在线读取和本地输入两次输出逐字节一致。

### 查重与限制

检索本库登记及截至第 211 号的 PR、[数据集讨论](https://huggingface.co/datasets/gamma-lab-umd/MMAU-Pro/discussions)、[MMAU-Pro 议题](https://github.com/sonalkum/MMAUPro/issues)和 [Listen-to-Reason 议题](https://github.com/poonehmousavi/listen-to-reason/issues)，用 MMAU-Pro、spatial audio、capitalization、uppercase、option order、shuffle 检索英文论文及公开讨论。已知的位置偏差见上，只对重排后的大小写提出本次观察。本轮未找到相同计数或针对该线索的公开更正，无法断言首发。

若实际使用的提示先统一了所有选项的大小写，或没有展示备选文字，这个规则就失去适用条件。若同版重排后唯一大写项与正确答案不一致，则 210 题全中的判断应被推翻。原数据的写法可能源于录入或排版。未测量模型依赖程度，未用原始 MMAU-Pro 的向量匹配程序计分，也没有推算任何已发表的模型排名。

OpenAI Codex（GPT-6）参与查重、选题、编程、复算和撰稿。所有对照共享题表，是同一次调查的不同检查。投稿人利益关系及公开授权见 PR 清单。
