# 新主张 · Autoformer（arXiv:2106.13008v5）

## 一句话标题

Autoformer 偶数 moving_avg 使分解层输出短一格

## 一分钟读懂

Autoformer 的命令行接受整数 `moving_avg`。固定代码两端各补 `p=floor((k-1)/2)` 个端值，再做 `AvgPool1d(k)`。对 `k=20`，L=1 在池化阶段失败；L=2 得到趋势长度 1，PyTorch 广播允许 `(1,2,1)-(1,1,1)` 不抛异常，但长度仍不符合论文；L≥3 在相减处形状不匹配。L=96 时趋势长 95，默认奇数 k=25 仍长 96。

## 原说法

论文 arXiv:2106.13008v5 第 3 页 §3.1 的公式 (1) 将趋势项写成 `AvgPool(Padding(X))`，并声明季节项和趋势项都属于 R^(L×d)，padding 用于保持长度不变。官方 `run.py#L50` 只把参数解析为整数，没有奇数校验；这是入口事实，不等于论文允许长度失配。

## 动手核对

先手算 `p=floor((k-1)/2)` 和池化长度 `N-k+1`。L=96、k=20 时 p=9，N=96+18=114，输出 114-20+1=95；k=25 时 p=12，N=120，输出 120-25+1=96。再运行附件的标准库见证，补测 k=20 的 L=1、2、3 边界。

## 核对结果

见证模拟器显示 k=20 时 L=1 在池化阶段输出 0 而失败；L=2 得趋势 `(1,1,1)`，相减按 PyTorch 广播成功但趋势长度仍失配；L=3 和 L=96 在相减处不兼容。k=25、L=96 返回 `(1,96,1)`。错误文字来自标准库模拟器。

## 证据边界

这是公开整数参数边界的确定性实现缺陷。L=1、L=2、L≥3 的分段结论基于形状模拟和 PyTorch 广播规则，模拟器错误文本不是实采 PyTorch 日志。未重跑训练，也不据此推断论文表格数值错误；默认奇数窗口 25 的路径保持正常。

## 来源定位

论文原件为 https://arxiv.org/abs/2106.13008v5，第 3 页 §3.1、公式 (1)。代码固定提交为 https://github.com/thuml/Autoformer/tree/51c7d416ae120b805fd5beef2f4ccf7de496a6ff；`run.py#L50` 接受窗口参数，`models/Autoformer.py#L21-L22,L42,L64` 传递参数，`layers/Autoformer_EncDec.py#L20-L36` 生成移动平均，`#L39-L50` 在长度不等时相减。PDF 与三个源码文件的 SHA-256 见附件。

## 调查记录

### 主张、版本与复现

- 对象：Autoformer，论文题为 *Autoformer: Decomposition Transformers with Auto-Correlation for Long-Term Series Forecasting*，arXiv:2106.13008v5，2022-01-07 更新。论文原件 SHA-256 为 `6ec6743b8d3df87a91ecd7b17d83123c0132f5ab87dffeb6318c05e2cb13f11b`。
- 代码：`thuml/Autoformer@51c7d416ae120b805fd5beef2f4ccf7de496a6ff`，当前主干仍含该实现。源码哈希和调用链见 `evidence/source-hashes.txt`。
- 触发算术：代码两端各补 `floor((k-1)/2)`。L=96、k=20 时为 `96+2*9=114`，`AvgPool1d(20,stride=1)` 输出 `114-20+1=95`；k=25 时为 `96+2*12=120`，输出 `120-25+1=96`。对 k=20，L=1/2/3 分别对应池化失败、广播但趋势短一格、相减形状不兼容。
- 见证脚本在线取得并校验源码 SHA-256，再 AST 提取 `moving_avg` 与 `series_decomp` 两个真实类。标准库替身按 PyTorch 右对齐广播规则处理相减，并拦截池化输出长度 `<=0`；错误文字明确标为模拟器输出。见证结果原样保存在 `evidence/witness-output.txt`，未依赖 PyTorch 或其他第三方包。

### 代码与论文口径核对

论文第 3 页 §3.1 先给出 `X_t = AvgPool(Padding(X))` 和 `X_s = X - X_t`，随后写明 `X_s, X_t ∈ R^(L×d)`，并解释 padding 是为了 keep the series length unchanged。官方 `run.py` 将窗口解析为 `int`，没有奇数校验，参数沿 `models/Autoformer.py` 进入顶层、编码器和解码器的 `series_decomp`。因此 k=20 是公开入口可传入、论文长度不变量应覆盖、而实现必然失败的边界值。

### 替代解释与修复边界

默认配置为 25，已有论文实验可继续运行。本稿不把默认配置运行成功包装成缺陷消失，也不声称作者的实验使用过偶数窗口。最小修复方向是明确拒绝偶数窗口，或改用左右总填充为 k−1 的非对称方案并补充长度测试。选择哪一种属于维护者的 API 决策，本稿只报告现状。

### 四重查重

`evidence/dedup-proof.txt` 记录了访问日期 2026-12-31 的本地 cases/submissions、在线根路径 `/registry.json`、以及 `gh api --paginate "repos/stlin256/paper-broadside/pulls?state=all&per_page=100"` 的全量标题和正文查重。候选唯一键、仓库名与组合关键词四处均为零命中。

### 许可、隐私与互动卡预览

交付包只含原创说明、标准库见证脚本、哈希、统计输出和查重记录，不含第三方 PDF、上游源码文件或整页 PDF 文本，不含本机路径、用户名、凭据或个人信息。原创代码与文档按 MITNC-1.0（No Claude），原创核查数据按 CC BY 4.0，第三方论文与代码保留原许可。本稿由 OpenAI Codex（GPT-6.3 Astra）与操作者协作完成核查与独立复验，未调用 Claude。无与 Autoformer 作者团队的已知利益关系。操作者本人需在批次记录绑定新投稿 SHA，并确认正文、7 份附件、互动与分享卡、公开同意、利益关系及 MITNC-1.0（No Claude）/CC BY 4.0 许可，本子任务不代为勾选。本轮文本更新后的 `/contribute/` 页面互动复核由主代理统一收口，分享文本与记录文件已同步到本稿内容。

### 附件清单

- `evidence/witness.py`：标准库在线拉取、SHA-256 校验、AST 直跑和奇偶窗口对照脚本。
- `evidence/witness-output.txt`：上述脚本的原始 JSON 输出。
- `evidence/source-hashes.txt`：固定提交、文件 SHA-256、调用链与行号定位。
- `evidence/paper-check.txt`：固定 arXiv v5 PDF 哈希、逐页核对页码与结论边界。
- `evidence/dedup-proof.txt`：四重实时查重的查询范围和零命中记录。
- `evidence/share-card.txt`：Astro `/contribute/` 互动卡导出的完整分享文本。
- `evidence/interactive-card-record.md`：`/contribute/` 页面三步切换与复制文本实测记录。
