# 新主张 · Enhancing Graph Neural Network-based Fraud Detectors against Camouflaged Fraudsters（arXiv v1）

## 一句话标题

CARE-Weight 把关系权重归一化到嵌入维，修复提交改为关系维；固定反例输出不同。

## 一分钟读懂

CARE-GNN 的 CARE-Weight 用 softmax 学关系权重。论文第 8 页 §4.4 称其趋于相同，旧提交第 386 行却沿 `dim=0`（嵌入维）归一化。Issue #5 后改为 `dim=1`（关系维），README 承认 Figure 3 结论失效。AST 实跑两版真实函数，零邻居对照相同；非零反例输出改变，旧版关系权重行和不为 1，修复版均为 1。这里只证明轴失配及局部反例，未重跑训练。

## 原说法

论文第 8 页 Figure 3 与 §4.4 的 “Relation Weights” 段落称，CARE-Weight 在 Yelp 与 Amazon 上的关系聚合权重随训练逐渐趋于所有关系相同。第 5 页 §3.4 说明关系权重属于跨关系聚合步骤。

## 动手核对

打开固定旧提交的 `layers.py`，定位 `weight_inter_agg` 第 381–396 行，查看 `F.softmax(alpha, dim=0)`；再看修复提交同一位置。用 `alpha=[[0,0,0],[2,0,0]]`、三段邻居 `[[1,0],[0,2],[3,4]]`，令中心和权重矩阵为单位/零输入，分别执行两版函数。

## 核对结果

旧版沿嵌入维归一化，关系权重行和为 1.119202922、1.880797078，输出为 `[[1.619202922],[3.0]]`。修复版沿关系维归一化，行和均为 1，输出为 `[[1.333333333],[0.639041874]]`。零邻居正常对照两版均为零，说明差异由该轴触发。结果来自 AST 实测。

## 证据边界

这证明固定实现的 softmax 轴与“每个嵌入通道上的关系权重”归一化不一致，也证明该反例会改变聚合值。它没有证明论文所有 Yelp/Amazon 指标都因此改变，也没有估计 Figure 3 的整体偏差。若作者实际用过未公开的另一版代码或另行重算图表，影响范围需再对账。

## 来源定位

论文 https://arxiv.org/abs/2008.08692（v1，pp.5、6、8；§3.4 Eq.(9)、§4.1.3–4.1.4、§4.4 Figure 3）。代码仓库 https://github.com/YingtongDou/CARE-GNN，旧/修复提交的 `layers.py:381-396` 分别为 `dim=0/1`；Issue https://github.com/YingtongDou/CARE-GNN/issues/5；README 更正见仓库 `README.md:34-36`。完整固定 URL、哈希和 HTTP 200 记录见附件。

## 调查记录

### 版本、对象与核对口径

核查对象是 CARE-GNN（CIKM 2020）中的 CARE-Weight 变体。旧固定提交为 `63a8555162b2e0dbc7676d78e1e15aba158c53f9`，修复提交为 `ac8490f296a63fabc422bc04acb0e6fb94a5fa95`。两份 `layers.py` 在线拉取后分别校验 SHA-256，再用 AST 提取 `weight_inter_agg` 并执行，没有复制上游源码文件到交付目录。见证脚本用纯 Python 标准库实现最小矩阵、softmax、ReLU 和乘加操作，输入无状态且不注入异常分支。

旧函数把 `alpha` 设为“嵌入维 × 关系数”，却使用 `F.softmax(alpha, dim=0)`。这会让每一列跨嵌入维归一化，不能保证每个嵌入通道的三个关系权重和为 1。修复提交把轴改为 `dim=1`，正好沿关系维归一化。见证输入使用两个嵌入通道和三个关系，触发反例的邻居块按关系顺序排列。正常对照把所有邻居设为零，两版输出均为零，用来排除矩阵桩的普遍偏移。

### 上游确认与反向核查

Issue #5 的标题为 “Question about CARE-Weight Relation weight normalization”，状态为 `closed`。唯一评论的 `author_association` 为 `OWNER`，回复确认会更新代码并说明新 softmax 后关系权重更合理。项目 README 第 34–36 行进一步明确写明，CARE-Weight 的加权聚合有错误，修复后关系权重不再收敛到相同值，Figure 3 的关系权重子图及相关结论有误。本文只采用这条实现级确认，不把它扩展成作者主表数值的全面重算。

论文 PDF v1 逐页用 `pdftotext -layout` 核对。第 5 页 §3.4 的 Eq. (9) 定义跨关系聚合并说明关系权重进入该步骤。第 6 页 §4.1.3–4.1.4 列出 CARE-Att、CARE-Weight、CARE-Mean 三种跨关系聚合变体。第 8 页 Figure 3 图注标明图为 CARE-Weight 的 Yelp/Amazon 训练过程，§4.4 的 “Relation Weights” 段落写出权重趋于相同。PDF SHA-256、页码和固定来源记录在 `evidence/paper-check.txt` 与 `evidence/source-sha-proof.txt`。

### 查重、互动卡预览、限制与许可

候选确定后立即执行了本地 `data/cases`、本地 `submissions`、在线 `registry.json` 和 `gh api --paginate --slurp` 全量 PR 标题/正文四路查重，均为零候选特定命中；命令与精简输出见 `evidence/dedup-proof.txt`。本稿已在 Paper Broadside 构建后的 `/contribute/` 页面完成真实 GenUI 互动卡解析、步骤切换与复制文本校验，导出的完整分享文本与实测记录见 `evidence/share-card.txt` 与 `evidence/interactive-card-record.md`。本文不重跑 CARE-GNN 训练、不复算 Yelp/Amazon AUC/Recall、不判断图表外的结果。OpenAI Codex（GPT-6.3 Astra）与操作者协作完成选题、核对、独立复验与互动卡实测，未调用 Claude。原创文档与脚本采用 MITNC-1.0（No Claude），原创结构化元数据采用 CC BY 4.0，第三方论文和代码仅固定链接与哈希，不重新授权。

上游代码摘抄仅保留历史与修复提交各一行原文并置于其原有许可语境，链接与批注用于核对，不重新授权 CARE-GNN 源码。

### 附件清单

- `evidence/witness.py`：纯标准库 AST 见证脚本，在线拉取两份固定提交并执行正常对照与触发反例，MITNC-1.0。
- `evidence/witness-output.txt`：见证脚本原始 JSON 输出，CC BY 4.0。
- `evidence/dedup-proof.txt`：四路实时查重的命令和精简结果，MITNC-1.0。
- `evidence/issue-proof.txt`：Issue 标题、状态、评论者关联身份和修复确认，CC BY 4.0。
- `evidence/paper-check.txt`：逐页 PDF 文本核对的页码、章节和公式定位，CC BY 4.0。
- `evidence/source-sha-proof.txt`：论文与两份固定源码的 URL、HTTP 200、SHA-256 和行定位，CC BY 4.0。
- `evidence/url-http-proof.txt`：正文来源 URL 的 `curl -fsSI` HTTP 200 记录，MITNC-1.0。
- `evidence/word-counts.json`：七个核心段落的字符数硬校结果，CC BY 4.0。
- `evidence/share-card.txt`：Astro `/contribute/` 互动卡导出的完整分享文本，CC BY 4.0。
- `evidence/interactive-card-record.md`：`/contribute/` 页面三步切换与复制文本实测记录，MITNC-1.0。
- `evidence/LICENSE.txt`：双许可与第三方材料边界说明，MITNC-1.0。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/YingtongDou/CARE-GNN/blob/63a8555162b2e0dbc7676d78e1e15aba158c53f9/layers.py#L385-L386
定位 63a85551，layers.py 第 385–386 行
批注 历史提交沿嵌入维 dim=0 做 softmax，三段关系的权重不会按关系维逐行归一化。
~~~
	# compute relation weights using softmax
	w = F.softmax(alpha, dim=⟦0⟧)
~~~

### 对照 · 代码
来源 https://github.com/YingtongDou/CARE-GNN/blob/ac8490f296a63fabc422bc04acb0e6fb94a5fa95/layers.py#L385-L386
定位 ac8490f2，layers.py 第 385–386 行
批注 修复提交把同一 softmax 轴改为关系维 dim=1，局部关系权重行和因此归一为 1。
~~~
	# compute relation weights using softmax
	w = F.softmax(alpha, dim=⟦1⟧)
~~~
