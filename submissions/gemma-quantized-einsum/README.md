# 新主张 · Gemma 3 Technical Report / google-deepmind/gemma

## 一句话标题

Gemma INT4 量化用模块名选轴，示例中四组尺度变两组

## 一分钟读懂

Gemma 的量化感知训练代码会按权重的不同位置确定缩放比例。以一个 2×2×2 的权重为例，按方程选轴应有四组比例。旧包装器却传入模块名，选轴函数找不到匹配，默认只算两组。用同一组权重演示，两种还原值最多相差 0.2。这个差值只描述样例，模型精度影响未知。

## 原说法
Gemma 3 技术报告 v1 第 3 页称量化版本包含按通道 INT4。固定代码也提供按 Einsum 方程返回缩放轴的专用函数，并在 QAT 包装器中调用它。按这一设计，传入的应是已经清洗的方程字符串，而不是模块名称。

## 动手核对

对 `BTD,NDH->BTNH` 和模块名 `attention_proj` 分别调用选轴函数。按第 431–437 行，用附件的 2×2×2 权重分别沿 D 和沿 N、D 取绝对值最大值。用 7 除以每个最大值，各得到几组尺度？

## 核对结果

方程返回 `(1,)`，只归约 D，保留 N 和 H 两个轴，每个 (N,H) 有一组尺度，共 4 组。模块名返回 `None`，跨 N、D 归约，每个 H 一组，共 2 组。修复提交改传方程。

## 证据边界
这证明正常模块名会绕过五种方程模式的专用轴选择，不能单凭小例子推断 Gemma 端到端精度、训练损失或榜单变化。若实际路径未启用 `SimulateQuantizedEinsum`，缺陷不触发。还需在官方 QAT 配置上比较修复前后的模型输出和任务指标。

## 来源定位
论文 https://arxiv.org/pdf/2503.19786v1 第 3 页。基线代码 https://github.com/google-deepmind/gemma/blob/6664b4e9ffa834614e702ff0b3ea8a89c1f8353f/gemma/peft/_quantization.py#L170-L196，helper 在 L505-L521。问题 https://github.com/google-deepmind/gemma/issues/479，修复 PR https://github.com/google-deepmind/gemma/pull/495。提交和 SHA-256 见附件。

## 调查记录

### 补充对照

第 431–437 行按绝对值最大值决定尺度。以 7 为上限，按 N 再按 H 排列，四个峰值为 0.2、1.2、8、0.4，对应尺度 35、35/6、7/8、17.5。默认路径按 H 的两个峰值为 8、1.2，对应尺度 7/8、35/6。这是独立算术演示，未执行 JAX 量化运算。

### 论文与代码版本

论文固定为 Gemma 3 Technical Report，arXiv `2503.19786v1`。下载 PDF 共 25 页，SHA-256 为 `b2793d288d6672f8d6a03f65370bb4a48d607f54937a22fc7d9f727435795305`。第 3 页第 2.3 节列出 QAT 和三种权重表示，其中第一种是 per-channel int4。原件核对记录见 `evidence/page-check.txt`。

代码固定为 `google-deepmind/gemma` 提交 `6664b4e9ffa834614e702ff0b3ea8a89c1f8353f`。`gemma/peft/_quantization.py` 的 SHA-256 为 `0df88ac4a1de58ef76d6bd8b651755f588aaf36c98016e5e889b6610e87e9fef`。第 172–175 行把 `self.wrapped.einsum_str` 和可选参数合并、清洗后存入局部变量。第 188–194 行却把 `self.wrapped.name` 传给轴选择函数。第 505–521 行仅为五个精确方程字面量返回轴，其他字符串返回 `None`。行号和链接见 `evidence/code-check.txt`。

### 公式口径到代码路径

论文只在第 3 页给出权重表示口径，没有给出这段 JAX 包装器的逐行实现。代码自身的 helper 名称、五个方程模式和 `axis_to_reduce` 参数构成可检验的内部契约。对 `BTD,NDH->BTNH`，helper 预期返回 `(1,)`。`simulate_quantize` 的 INT4 分支把该轴交给按通道绝对值最大值计算。传入 `None` 会走 `reduce_max_all_but_one_axis(..., axis=-1)`，在三维 kernel 上保留 H 维并跨 N、D 归约。模块名 `attention_proj` 不等于任何已列方程，因此不会偶然命中专用模式。

### 标准库 AST 见证

`evidence/witness.py` 只导入 Python 标准库。它从两份固定上游文件中用 `ast` 抽取并编译真实的 `get_axis_to_reduce_from_einsum_str`，再从 `SimulateQuantizedEinsum.__call__` 的 AST 读取实际关键字实参。基线输出为 `self.wrapped.name`、`attention_proj`、`null`。修复提交输出为 `einsum_str`、`BTD,NDH->BTNH`、`[1]`。脚本随后用纯标准库列表运算复现两种轴归约，最大绝对差为 `0.2`。原始 JSON 输出见 `evidence/witness-output.txt`。

运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py`，默认按 sources.json 下载并核验两版源码，也可依次传入基线与修复版文件路径。本稿没有安装或调用 JAX、Flax、NumPy，也没有将第三方源码全文放入附件。

### 修复与反向检查

Google DeepMind 仓库的公开 PR #495 标题逐字为 “Fix SimulateQuantizedEinsum to use einsum_str instead of module name …”，修复提交只把调用实参从 `self.wrapped.name` 改为 `einsum_str`。问题 #479 对同一处调用链给出相同定位。本稿把 PR 作为上游修复证据，但不把当前公开 PR 描述为已经合并。

反向检查包括模块名输入、方程输入、2×2×2 权重的专用轴与通用轴的数值对照。未做完整模型 QAT、未比较训练损失、未测任务精度，也未断言论文表 3 的内存数字由该包装器单独产生。若某调用路径传入的模块名恰好等于五个方程之一，或完全不经过该 wrapper，本文结论不适用。

### 去重与互动

四重实时查重见 `evidence/dedup-proof.txt`。本地 `data/cases`、本地 `submissions`、在线根路径 `registry.json` 和全部 GitHub PR 标题与正文，对论文编号、官方仓库、函数名和本次主张短名均为零命中。

本版分享卡由站点函数生成，核验记录见 `evidence/interactive-card-record.md`，复制证据卡原文见 `evidence/share-card.txt`。

### 许可与 AI 披露

正文、脚本、证据卡和调查说明中的原创部分，按 `MITNC-1.0 (No Claude)` 提供。结构化元数据按 `CC BY 4.0` 提供。未附源码全文或整页 PDF 文本。调查仅使用 Codex GPT-6.3 Astra，未使用 Claude。许可说明见 `evidence/LICENSE.txt`。

### 附件清单

- [evidence/dedup-proof.txt](evidence/dedup-proof.txt)　四重实时查重记录。
- [evidence/witness.py](evidence/witness.py)　纯标准库 AST 见证脚本。
- [evidence/witness-output.txt](evidence/witness-output.txt)　基线、修复和数值演示的原始 JSON 输出。
- [evidence/page-check.txt](evidence/page-check.txt)　固定 PDF、页码、章节和 SHA-256 核对。
- [evidence/code-check.txt](evidence/code-check.txt)　固定提交、行号、PR、链接和文件 SHA-256 核对。
- [evidence/sources.json](evidence/sources.json)　论文与两份上游源码版本、链接和 SHA-256 元数据。
- [evidence/algebra-check.txt](evidence/algebra-check.txt)　2×2×2 权重的两种轴归约数值对照。
- [evidence/share-card.txt](evidence/share-card.txt)　可脱离正文传播的证据卡文案。
- [evidence/interactive-card-record.md](evidence/interactive-card-record.md)　互动预览状态记录，明确留待主代理执行。
- [evidence/word-counts.json](evidence/word-counts.json)　八段正文的严格字符数。
- [evidence/url-check.txt](evidence/url-check.txt)　正文与附件公开链接的 HTTP 状态核对。
- [evidence/LICENSE.txt](evidence/LICENSE.txt)　原创内容、数据元信息与第三方材料的许可边界。

### 摘抄许可与人工核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅用于定位和核查，不重新授权。本版正文、摘抄、全部 12 份附件、互动步骤及分享卡的本人核对范围和利益关系声明均待投稿人确认。浏览器三步切换与复制回读待主代理复测。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/google-deepmind/gemma/blob/6664b4e9ffa834614e702ff0b3ea8a89c1f8353f/gemma/peft/_quantization.py#L191-L193
定位 6664b4e9，_quantization.py 第 191–193 行
批注 选轴函数收到包装模块的名称，未收到已整理的方程。
~~~
        axis_to_reduce=get_axis_to_reduce_from_einsum_str(
            einsum_str=⟦self.wrapped.name⟧
        ),
~~~
