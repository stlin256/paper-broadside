# 新主张 · SegRNN（arXiv:2308.11200v1）

## 一句话标题

SegRNN 旧版测试集不足一批时会漏掉全部样本

## 一分钟读懂

SegRNN 用历史序列预测未来。旧版测试入口只保留完整批次。假设每批 4 条，10 条测试样本会漏掉最后 2 条。如果一共只有 3 条，评测循环连一次都进不去。修复版保留了最后这个小批次。这个差别会改变参与评测的样本数，论文分数受多大影响还需要原始配置和日志。

## 原说法

论文附录 A.1（第 8 页）写明所有数据按时间顺序分为训练、验证、测试集，正文第 4.3 节用 MSE 和 MAE 评估模型。官方仓库原始测试入口没有另述舍弃测试尾批的口径。

## 动手核对

固定 test 分支，每批 4 条。分别把 10、3、8 条样本分批，先只留满批，再保留尾批。把写出的批次大小与见证脚本记录的结果比较。

## 核对结果

从两版测试入口捕获的 drop_last 分别为 True 和 False。按加载器规则模拟，10 条由 [4,4] 变为 [4,4,2]，3 条由零批变为一批 3 条，8 条两版均为 [4,4]。

## 证据边界

第 19 行改动只作用于 test 分支。脚本执行原数据入口，用替身模拟分批。测试长度整除批大小时样本数不变。未实跑 PyTorch、评测循环或重算表 2。

## 来源定位

论文 [PDF](https://arxiv.org/pdf/2308.11200v1) 第5页§4.3为MSE/MAE，第8页附录A.1写按时间切分。原始 [data_factory.py](https://github.com/lss-1138/SegRNN/blob/5cbf01e/data_provider/data_factory.py#L13-L50) 第19行为True；修复版 [data_factory.py](https://github.com/lss-1138/SegRNN/blob/d130248/data_provider/data_factory.py#L13-L50) 为False。作者[公告](https://github.com/lss-1138/SegRNN/blob/d130248/README.md#L82-L86)明称最后一批被丢弃且已修复。

## 调查记录

### 代码与调用链

固定原始提交 5cbf01e4dc32 的 `data_provider` 先按 `args.data` 选择数据集，再在 `flag == "test"` 分支设置批大小和 `drop_last`，最后把这两个参数传入 `DataLoader`。在数据集长度不能被批大小整除时，`drop_last=True` 的语义必然只迭代完整批次。固定修复提交 d1302489e5234dce2085a356b56b934f14b1e338 只把测试分支改为 `False`，并在同一提交的 `exp/exp_main.py` 把预测、真值和输入从 `np.array` 改为沿批维拼接，以容纳尾批。本文主张只针对前一处静默漏评测。

### 最小复现与哈希

`evidence/witness.py` 通过 `urllib.request` 拉取两版 `data_provider/data_factory.py`，用 SHA-256 校验后以 AST 提取并执行真实 `data_provider` 函数。见证注入长度分别为 10、3、8 的合成数据集和按捕获参数模拟批次的 DataLoader，不改写函数体。输入固定为 `flag="test"`、`batch_size=4`。脚本逐组断言批次大小。长度为 3 时旧版无批次可迭代，修复版有一批 3 条。长度为 8 时两版都给出两批 4 条。原始文件字节数 1372，SHA-256 为 `98f83b72488ff2cb5364fca2267bc0ab786e5c7aeed5f9f4e625b11cd9bd4c45`；修复文件字节数 1384，SHA-256 为 `97a0243956a7d0c80e27b1148a40383410ad7693403a92b8bd7e241081a76982`。运行命令是 `python3 evidence/witness.py`，原始输出在 `evidence/witness-output.txt`。

### 论文原件核对

临时下载 [arXiv v1 PDF](https://arxiv.org/pdf/2308.11200v1)，用 `pdftotext -f 5 -l 5` 核对第 4.3 节的 MSE/MAE 说明，用 `pdftotext -f 8 -l 8` 核对附录 A.1 的时间顺序切分说明，记录 SHA-256 后删除临时 PDF。没有把 PDF、整页文本或上游源码文件放进交付目录。

### 四重查重

2026-12-31 对本地 `data/cases`、本地 `submissions`、在线 [registry.json](https://stlin256.github.io/paper-broadside/registry.json) 和 GitHub 全量 PR（`gh api --paginate "repos/stlin256/paper-broadside/pulls?state=all&per_page=100"`）检索 `SegRNN`、`Segment Recurrent`、`2308.11200`、`lss-1138`，四项均为零命中。原始结果见 `evidence/dedup-proof.txt`。

### 反例与未做事项

作者修复公告是独立的上游确认，并把该问题描述为可能影响大批大小、小数据集的性能。若测试长度恰好整除批大小，或实验使用批大小 1，本文缺陷不改变样本数。没有重跑 PyTorch、GPU、七个数据集或论文表 2，也没有把作者更新后的数字归因于这一处修复。下一步若要量化，应取得原配置和日志，逐数据集比较尾批数量与指标分母。

### 许可与协作

本稿不附第三方文件。原创见证脚本与摘要按 Paper Broadside 的 MITNC-1.0（No Claude）口径，原创复现结果按 CC BY 4.0 口径提供。全程仅使用当前 Codex（GPT-6.3 Astra），未调用 Claude。本版复制文案由站点格式化函数生成，待主代理浏览器复测。

### 附件

- [witness.py](evidence/witness.py) 标准库在线抓取、哈希校验与 AST 见证脚本。
- [witness-output.txt](evidence/witness-output.txt) `witness.py` 的原始输出。
- [dedup-proof.txt](evidence/dedup-proof.txt) 四重查重的原始零命中记录。
- [pdf-integrity.txt](evidence/pdf-integrity.txt) 论文 PDF 哈希与页码核对记录。
- [share-card.txt](evidence/share-card.txt) 站点格式化函数生成的复制文案。
- [interactive-card-record.md](evidence/interactive-card-record.md) 本版复制文案校验与待复测项。

### 本版许可与核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅供核对，不重新授权。本次由 Codex 修订、复算并生成分享卡。正文、摘抄、全部附件、互动步骤和分享卡的本人核对范围及利益关系以投稿人实际声明为准，本记录不代为确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/lss-1138/SegRNN/blob/5cbf01e4dc3292b6e86147c97e898bb2b3126ba3/data_provider/data_factory.py#L17-L20
定位 5cbf01e4，data_factory.py 第 17–20 行
批注 测试分支要求丢弃尾批，批大小取自运行参数。
~~~
    if flag == 'test':
        shuffle_flag = False
        ⟦drop_last = True⟧
        batch_size = args.batch_size
~~~
