# 新主张 · TimesNet（ICLR 2023，arXiv:2210.02186v3）

## 一句话标题

TimesNet 的 M4 加载器在 NumPy 2.1.2 下遇不等长序列报错

## 一分钟读懂

TimesNet 用 M4 测试短期预测。给固定版加载器两条同频序列，去掉缺失值后分别长 2 和 3。用项目指定的 NumPy 2.1.2 实跑，默认构造数组时报错，PR #857 指定对象类型后两条都保留下来。另有标准库模拟用来检查参数。这里没有运行完整 M4 评测。

## 原说法

TimesNet v3 第 6 页 Table 1 把 M4 列为短期预测基准，说明它含六个子集和不同频率的 100,000 条序列。第 7 页 Table 3 报告 TimesNet 的 M4 结果并称其在该任务表现最好。第 14 页列出六个 M4 子集。

## 动手核对

用 NumPy 2.1.2 分别创建 `[1,2]` 和 `[3,4,5]` 两个数组，再把二者作为列表交给 `np.array`。先不传类型，再加 `dtype=object`，最后把第二条截到长度 2 后用默认类型。对照两版加载器第 364–366 行。

## 核对结果

真实 NumPy 2.1.2 默认构造不等长数组触发 ValueError，指定对象类型后得到长度为 2 的对象数组，内含长度 2、3 的序列。等长对照得到 2×2 数组。两版加载方法在真实 NumPy 下也分别报错和通过。默认标准库见证中的异常由替身模拟。

## 证据边界

输入是两条合成序列。未下载全量 M4，未运行训练，也未判断论文当年使用哪一版。结论限于固定代码和所测依赖，PR #857 仅用作对照，不推断其他版本或主干现状。

## 来源定位

论文固定版 https://arxiv.org/pdf/2210.02186v3  第 6、7、14 页；固定基线文件 https://github.com/thuml/Time-Series-Library/blob/6e01110dba954b293e5864b9aef79194a5d780f3/data_provider/data_loader.py#L358-L368 修复提交 https://github.com/thuml/Time-Series-Library/commit/e32e4d6229d5a3a7aedd64d9669027b2cc788524 上游 PR https://github.com/thuml/Time-Series-Library/pull/857

## 调查记录

### 补充对照

在固定依赖 NumPy 2.1.2 下运行 `python3 evidence/witness.py --numpy-check`。先直接构造两个不等长数组的集合，再把两条同频数据交给两版加载方法，第一行尾部填一个 NaN，过滤后恢复长度 2、3。数据入口仍由合成样本替代，筛选、去 NaN 和数组构造由真实 NumPy 执行。两处默认构造产生相同异常，指定对象类型后都保留两条序列。完整输出见 [numpy-control.json](evidence/numpy-control.json)。

### 选题和版本

核查对象是 TimesNet《Temporal 2D-Variation Modeling for General Time Series Analysis》，ICLR 2023，固定 PDF 为 arXiv:2210.02186v3，SHA-256 见 `evidence/sha256.txt`。论文第 6 页 Table 1 说明短期预测采用 M4 六个子集，指标是 SMAPE、MASE、OWA，预测长度为 6–48。同页设置段写明 M4 含不同频率的 100,000 条时间序列。第 7 页 Table 3 给出短期预测结果。第 14 页表格逐项列出 M4-Yearly、Quarterly、Monthly、Weekly、Daily、Hourly。

基线提交为 `6e01110dba954b293e5864b9aef79194a5d780f3`。`data_provider/data_loader.py` 第 358–368 行的 `Dataset_M4.__read_data__` 先按频率筛选数据，再在第 364–366 行把每条序列去 NaN 后直接交给 `np.array`。且同一主干提交的 `requirements.txt` 第 5 行已明确固定 `numpy==2.1.2`，在本次 2.1.2 实测中，不等长样例未指定类型时抛出 `ValueError`，因此 `self.timeseries` 尚未建立，后续 `__getitem__` 和 M4 评测均不会执行。

上游 PR #857 标题逐字为 “Fix variable-length M4 series loading”，关联议题 #850。PR head `e32e4d6229d5a3a7aedd64d9669027b2cc788524` 仅在同一 `np.array` 调用增加 `dtype=object`，保留逐序列列表和采样逻辑。固定基线文件和修复文件的 SHA-256、链接与行号在 `evidence/source-and-paper.txt` 中记录。

### AST 见证

`evidence/witness.py` 默认只用 Python 标准库。它从两个固定 raw URL 下载 `data_loader.py`，记录 SHA-256，AST 提取 `Dataset_M4.__read_data__`，把原方法放进最小 Harness 执行。假数据包含两条 M4 风格序列 `[1, 2]` 和 `[3, 4, 5]`，频率筛选和 NaN 过滤均由标准库替身完成，未将上游源码全文放入附件。

实跑输出在 `evidence/witness-output.json`。固定基线 AST 检查显示 `training_values` 的 `np.array` 调用没有 object dtype，替身按预设规则主动抛出 `ValueError`，这一步只检验参数传递。修复提交显示有 `dtype=object`，运行状态为 `ok`，得到 2 条序列，长度为 2 和 3。两次执行走的是各自固定提交中的真实方法体，区别只来自上游这一处修复。

### 查重与排除

已对本地 cases、submissions，在线 registry 根路径，以及 `gh api --paginate "repos/stlin256/paper-broadside/pulls?state=all&per_page=100"` 返回的全量 PR 标题和正文执行四重查重。唯一指纹由 `m4-ragged-loader`、`2210.02186`、`Dataset_M4`、`variable-length M4` 和 `Time-Series-Library PR #857` 组合，均为零命中。结果、响应哈希和查重边界见 `evidence/dedup-proof.txt`。公开排除清单中的 61 篇论文未复用，DLinear、WeatherBench 2、PatchTST、Informer 等相邻题目也未作为本题。

### 复核界限和披露

本次核查仅覆盖指定版本下的合成输入。它没有证明论文当年运行的具体提交一定失败，也没有测量修复后的模型分数或排名变化。本版分享卡由站点函数生成。

本核查只使用当前 Codex（GPT-6.3 Astra），未调用 Claude。原创脚本和文档按 Paper Broadside MITNC-1.0 交付，原创见证输出按 CC BY 4.0 交付。第三方论文、代码和数据保留原许可，未附全文或数据集。

### 附件清单

- [AST 见证脚本](evidence/witness.py)
- [真实 NumPy 2.1.2 对照输出](evidence/numpy-control.json)
- [标准库模拟输出](evidence/witness-output.json)
- [固定原件和页面定位](evidence/source-and-paper.txt)
- [源码与 PDF SHA-256](evidence/sha256.txt)
- [上游 PR 核验摘要](evidence/pr-857.txt)
- [逐页 PDF 核对记录](evidence/pdf-page-check.txt)
- [四重查重证明](evidence/dedup-proof.txt)
- [链接可达性核对](evidence/url-check.txt)
- [复制证据卡原文](evidence/share-card.txt)
- [分享卡校验与互动复测状态](evidence/interactive-card-record.md)

### 摘抄许可与人工核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅用于定位和核查，不重新授权。本版正文、摘抄、全部 11 份附件、互动步骤及分享卡的本人核对范围和利益关系声明均待投稿人确认。浏览器三步切换与复制回读待主代理复测。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/thuml/Time-Series-Library/blob/6e01110dba954b293e5864b9aef79194a5d780f3/data_provider/data_loader.py#L364-L366
定位 6e01110d，data_loader.py 第 364–366 行
批注 按频率筛选并去掉缺失值后，数组构造没有显式指定对象类型。
~~~
        training_values = ⟦np.array⟧(
            [v[~np.isnan(v)] for v in
             dataset.values[dataset.groups == self.seasonal_patterns]])  # split different frequencies
~~~
