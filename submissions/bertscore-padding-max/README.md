# 新主张 · https://arxiv.org/abs/1904.09675v3

## 一句话标题

BERTScore 用 MiniLM 打分，同一句对为何跟长句一起算就涨分？

## 一分钟读懂

BERTScore 给机器写的句子打分。每个词去参考句里找最像的词，匹配得越好，分数越高。实测用 MiniLM 编码时，拿“Thank you.”对照“A dog sleeps.”，分开算的 F1 约为 0.078，跟长句放在一批就变成 0.096。原来有个词的最佳匹配仍是负数，程序为对齐长度留的空位却能拿零分，反而胜出。句对是特意筛选的，换成 DistilBERT 没出现这个差异，无法据此判断论文排名。

## 原说法

ICLR 2020 论文第 3 节用两句话里的词元逐一匹配。先看精确率 P。不按词频加权时，对候选句的每个词元，取它与参考句各词元的最大余弦相似度，再求平均。按这个公式，固定词向量后，同批其他句子的长度不应改变 P。

## 动手核对

在 MiniLM 样例里，候选句有三个计分位置，各自最好的匹配约为 −0.060400、0.007480、0.216896。先求三数的平均值。再给每个位置多一个得分为 0 的匹配选项，分别取较大值，仍然除以 3。哪个位置换了搭档？

## 核对结果

第一个位置从负数换成了 0。复算 P 从约 0.054659 变成 0.074792。实测同一组输入，批大小从 1 改成 2，召回率约 0.133155 不变，F1 从 0.077503 变成 0.095783。把词向量固定再试，差异仍在。

## 证据边界

参考句补空位、候选词对所有有效位置的相似度都为负时，零才会抬高该词得分。上游 #209 已指出机制，换用其提议的规则差异消失。真实模型也可能很少遇到这种条件。同一例换 DistilBERT 未变。MiniLM 是自选编码器，未复跑论文评测集，不能推断普遍影响。

## 来源定位

https://arxiv.org/pdf/1904.09675v3#page=4 ICLR 2020 论文第 3 节图 1 和下方公式 · https://github.com/Tiiiger/bert_score/blob/19e7f551fe4fa43fdd07b8129ae947015b902b2d/bert_score/utils.py#L517-L531 第 628–659 行补齐，第 525 行乘零 · https://github.com/Tiiiger/bert_score/pull/209 同一机制的在先报告与对照改法

## 调查记录

### 核对的问题与已有发现

2026-12-30 核对 Zhang 等《BERTScore: Evaluating Text Generation with BERT》。依据 [arXiv v3](https://arxiv.org/pdf/1904.09675v3#page=4) 标注 ICLR 2020 的版本，第 4 页图 1、下方 P、R、F 公式及第 5 页对实际取值范围的讨论。[会议页面](https://openreview.net/forum?id=SkeHuCVFDr) 的 PDF 获取遇到站点验证，未独立比对两个文件。这里只查原始分数，不做基线缩放。论文计算式没有跨句对的匹配项。

[上游 PR #209](https://github.com/Tiiiger/bert_score/pull/209) 已给出负相似度遇到零填充的反例和改法，核对时已关闭、未合入，原因不作推断。本次补充三个检验。让原版外层函数自行拼批，区分哪一侧补齐，再用两个公开编码器实测完整调用，并冻结词向量重放。上游报告和本次结果共享同一实现。

### 先按公式推导

令 S 的行对应候选词元，列对应参考词元，元素为单位向量内积。等权时 P 是逐行最大值的平均，R 是逐列最大值的平均，F1 为 2PR/(P+R)。这里各例分母均非零。若固定词向量，按句内公式增添其他句对不应改变结果。若参考侧多出一个相似度记作 0 的位置，行最大值 m 就成了 max(m,0)，P 的增量是所有负的行最大值的绝对值之和除以计分行数。候选侧补齐对 R 有对称效果。若最佳值都非负，预测差异为零。

先用二维向量做可以手算的测试。令 A=(1,0)，B=(−1/2,√3/2)，C=(−1/2,−√3/2)。参考为 A、B，候选为 A、C。两侧首尾都再放一个权重为零的 A，模拟特殊标记，保证不会引入更强的匹配。内容部分的矩阵两行分别为 (1,−0.5) 和 (−0.5,−0.5)，所以 P=R=F1=0.25。若两侧都允许零胜出，三项都会变成 0.5。

### 公开执行路径与实测范围

固定 master 提交 19e7f55。[score.py 第 93–142 行](https://github.com/Tiiiger/bert_score/blob/19e7f551fe4fa43fdd07b8129ae947015b902b2d/bert_score/score.py#L93-L142) 选择模型和层，`idf=False` 使普通位置权重为 1、首尾特殊标记权重为 0。单参考，`all_layers=False`，不缩放。[utils.py 第 604–662 行](https://github.com/Tiiiger/bert_score/blob/19e7f551fe4fa43fdd07b8129ae947015b902b2d/bert_score/utils.py#L604-L662) 在 `bert_cos_score_idf` 里去重、编码并按实际长度裁剪，随后按原顺序分批，参考与候选分开补到批内各自最长。填充向量各维是 2，**变成零的是相似度**。第 499–546 行先归一化并算内积，再乘有效位置掩码、取最大值，最后才按权重求和。零权重不会把一个位置提前从最大值候选中删除。

[讨论 #180](https://github.com/Tiiiger/bert_score/issues/180) 也指出首尾标记仍可参与匹配。这里保留它们。若其中一个已给非负分，空位便不能再提高该行分数。实测 MiniLM 的首个内容词对参考侧全部六个位置（含首尾）的最大值仍是 −0.060400。只改变填充掩码，未同时剔除特殊标记。

| 二维对照，原版外层拼批 | P | R | F1 |
| --- | ---: | ---: | ---: |
| 分开算或同批等长 | 0.25 | 0.25 | 0.25 |
| 仅参考侧要补齐 | 0.50 | 0.25 | 0.333333 |
| 仅候选侧要补齐 | 0.25 | 0.50 | 0.333333 |
| 两侧都要补齐 | 0.50 | 0.50 | 0.50 |
| 两侧内容相同且要补齐 | 1 | 1 | 1 |

这些是合成向量运行值，替换编码输出，保留外层拼批及内层匹配。将内层函数换为 [#209 的固定版本](https://github.com/Tiiiger/bert_score/blob/549b393d4ea9a312cb9c3e2e44b52a81841d1f2d/bert_score/utils.py#L524-L528)，无效相似度设成 −1，前四行全回到 0.25，最后一行仍为 1。

### 用真模型寻找反例和反证

自写 35 个短文本，穷举 1,225 个有序组合，含自身。为让效应清楚，探索时要求至少一个方向有词的最佳匹配小于 −0.001，且 P 和 R 均大于 0.04。MiniLM 第 6 层有 22 组合格，按预计 P 增量由大到小选出卡片示例。DistilBERT 按上游默认第 5 层测试，满足该筛选条件的组合为 0。这个筛选依赖所选词表和阈值，不能当自然文本发生率。

固定两组输入，第一组参考 `A dog sleeps.`、候选 `Thank you.`，第二组两侧都是 `A family of five are having dinner in the garden.`。直接运行 `bert_score.score`，只改批大小。另将每句单独编码一次，用同一份向量跑两种批大小。下表为完整调用实测，固定向量重放逐项在 0.00001 内一致。

| 编码器与规则 | 批大小 | P | R | F1 |
| --- | ---: | ---: | ---: | ---: |
| MiniLM 原版 | 1 | 0.054659 | 0.133155 | 0.077503 |
| MiniLM 原版 | 2 | 0.074792 | 0.133155 | 0.095783 |
| MiniLM 换 #209 匹配函数 | 1 和 2 | 0.054659 | 0.133155 | 0.077503 |
| DistilBERT 两种规则 | 1 和 2 | 0.635981 | 0.624671 | 0.630275 |

论文第 5 页已指出经验取值范围更窄。MiniLM 是另选的 [公开模型](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41)，取词元输出，不做句向量池化。它与 [DistilBERT 对照](https://huggingface.co/distilbert/distilbert-base-uncased/tree/12040accade4e8a0f71eabdb258fecc2e7e948be) 的结果不能外推至论文中的推荐配置。没有运行 WMT 或图像描述评测。若要判断实际影响，应在指定语料、层和分批方式下统计最大值为负且确有填充的位置，再重算系统级相关性。

### 复查入口

使用 Python 3.9.6、PyTorch 2.0.0 CPU、transformers 4.41.2、tokenizers 0.19.1、safetensors 0.7.0、numpy 1.24.4、pandas 1.5.3、matplotlib 3.8.4。从投稿目录执行。脚本核对模型权重、评分文件摘要和版本，默认离线加载本地模型，只临时替换指定函数。结果打印六位小数，设备不同末位可能有变化。

```sh
git clone https://github.com/Tiiiger/bert_score.git
git -C bert_score checkout 19e7f551fe4fa43fdd07b8129ae947015b902b2d
git -C bert_score fetch origin refs/pull/209/head
get_encoder_files() {
  mkdir -p "$1"
  for f in config.json tokenizer.json tokenizer_config.json vocab.txt model.safetensors
  do
    curl -fL "https://huggingface.co/$2/resolve/$3/$f" -o "$1/$f" || return 1
  done
}
get_encoder_files mini sentence-transformers/all-MiniLM-L6-v2 1110a243fdf4706b3f48f1d95db1a4f5529b4d41
get_encoder_files distil distilbert/distilbert-base-uncased 12040accade4e8a0f71eabdb258fecc2e7e948be
python evidence/check.py bert_score mini distil
```

### 材料和参与

[检查脚本](evidence/check.py) 为本次自写，[运行输出](evidence/results.txt) 由脚本在本地产生。两份附件均可全文公开。原创代码和文档按 MITNC-1.0，原创数据按 CC BY 4.0 授权。第三方论文、代码和数据保留原许可，仅提供定位。OpenAI Codex（GPT-6）完成选题、检索、推导、编程、执行、写作和互动自查。这些工作共用材料，不构成多份独立复现。操作者未另提供个人利益关系声明，未声称已经逐项人工复核。
