# 新主张 · RecBole Pop 重复物品计数

## 一句话标题

RecBole 旧版 Pop 在同一批中把重复物品只计一次

## 一分钟读懂

Pop 用物品的交互次数衡量热门程度。假设所有计数从零开始，同一批里三件物品分别出现 3、2、1 次。用张量替身执行两版计数函数，旧版把三件物品都记成 1 次，修复版记成 3、2、1 次。按各版最大计数复算，旧版三者同分，修复版才拉开差距。这个例子不能预测整库排名。

## 原说法

论文 v3 第 2 页把 RecBole 描述为统一实现与标准评测框架，第 4 页 §2.2.1 规定模型通过 `calculate_loss` 接口接入。官方 Pop 文档称它记录物品流行度并推荐最热门物品。

## 动手核对

初值全为零，把 `[3, 5, 3, 7, 3, 5]` 作为一批，分别按两版 `calculate_loss` 记录物品 3、5、7 的计数。再模仿 `predict`，把每个计数除以该版物品计数的最大值。哪些物品同分？

## 核对结果

零初值样例中，旧版计数为 1、1、1，最大值为 1，得分均为 1。修复版计数为 3、2、1，最大值为 3，得分依次为 1、2/3、1/3。得分按样例复算，未跑整库排序。

## 证据边界

证据只说明 Pop 的批内重复计数错误及其修复，不等于 RecBole 所有模型或论文表格都受影响。批大小为 1、批内无重复，或只比较未受影响的排序时，结果可能不变。整套数据集的分数和排名变化仍需按原配置重跑。

## 来源定位

https://arxiv.org/pdf/2011.01731v3#page=2 第2页与第4页 §2.2.1 · https://github.com/RUCAIBox/RecBole/blob/7b02be5/recbole/model/general_recommender/pop.py#L45-L51 旧版 · https://github.com/RUCAIBox/RecBole/blob/32a0d9a8/recbole/model/general_recommender/pop.py#L45-L53 修复版 · https://recbole.io/docs/user_guide/model/general/pop.html Pop文档 · https://github.com/RUCAIBox/RecBole/pull/2199 PR#2199

## 调查记录

### 补充对照

旧版第 49 行、修复版第 51 行保存最大计数，分别在第 55、57 行用于预测。见证用分数精确复算这一步，未执行预测函数。替身按先取值再写回模拟重复索引，不推断所有 PyTorch 后端的重复写入次序。

### 固定版本与主张

核查对象是 RecBole 的传统推荐基线 Pop。论文固定为 arXiv:2011.01731v3，PDF SHA-256、页码核对和源码 SHA-256 记录在 [source-hashes.txt](evidence/source-hashes.txt) 与 [pdf-page-check.txt](evidence/pdf-page-check.txt)。论文第 2 页强调统一框架与标准评测协议，第 4 页 §2.2.1 说明模型以 `calculate_loss(·)` 连接训练接口。官方 Pop 文档把该模型定义为记录物品流行度并推荐最热门物品。这里将“流行度”按训练交互计数理解，和 Pop 类的名称、文档及修复 PR 的语义一致。

### 代码路径与最小反例

旧版固定 commit `7b02be5ec80a88310f2d04a27a82adfcbb5dc211` 的 `Pop.calculate_loss` 在第 47 行按索引取出计数、加一后写回原位置。当 `item` 含重复索引时，见证中的张量替身把相同增量写回同一位置，重复目标没有按出现次数累加。修复 commit `32a0d9a848676931769cfbb1e4fa706218035e01` 在第 47–49 行建立全 1 增量并调用 `scatter_add_`，逐个累加索引。

见证脚本只使用 Python 标准库。它从固定 raw URL 下载源文件，用 `ast.parse` 找到真实 `Pop.calculate_loss`，再用极小的张量替身执行原函数体。输入是 `[3, 5, 3, 7, 3, 5]`，物品总数为 10，初始计数全零。原始输出的 3、5、7 位置为 1、1、1，期望值和修复输出均为 3、2、1。完整原始输出见 [witness-output.txt](evidence/witness-output.txt)，脚本见 [witness.py](evidence/witness.py)。脚本未导入 PyTorch 或其他第三方包，也未复制上游源码片段。

### 上游修复与反向核查

RecBole PR #2199 的标题和文件补丁明确把重复索引赋值换成 `scatter_add_`，合并提交为 `a973f726f7b4534d3658143e2c5ee05ebbd24f55`。我同时运行了修复前后的固定函数，旧版错误、修复版正确。没有把 PR 正文中的数据集影响数字当作本次实测，因为本包只做最小反例，避免把未独立重跑的数量写成结论。

### 影响范围与未做项

该缺陷会改变同一批内重复物品的计数，并可能改变 Pop 的全排序输出与依赖它的基线比较。影响大小取决于批大小、交互重复率、训练批次顺序和评测配置。尚未用 ml-100k 或论文当年的完整配置重跑全套指标，也未声称任何具体论文表格必然改分。批内无重复或批大小为 1 时，这个特定缺陷不触发。

### 四重查重

[dedup-proof.txt](evidence/dedup-proof.txt) 记录了本地 `data/cases` 与 `submissions`、在线 `https://stlin256.github.io/paper-broadside/registry.json`、以及 `gh api --paginate "repos/stlin256/paper-broadside/pulls?state=all&per_page=100"` 的实时查重。精确论文编号、仓库、Pop 主题、PR 主题和短 slug 均为零命中，在线登记库 HTTP 200。

### 互动与公开边界

本版分享卡由站点函数生成。正文、见证输出、固定版本定位和查重记录均在本目录。本次修订只更新本地材料。

### 许可与 AI 参与

上游 RecBole 代码按其仓库许可保留原许可，论文和源码全文未收入附件。原创调查文字和脚本按 Paper Broadside 的 MITNC-1.0 与 CC BY 4.0 约定交付。全程仅使用当前 Codex（GPT-6.3 Astra），没有调用 Claude。

### 附件清单

- [witness.py](evidence/witness.py) 标准库 AST 见证脚本，执行固定旧版和修复版真实函数
- [witness-output.txt](evidence/witness-output.txt) 见证脚本原始输出
- [source-hashes.txt](evidence/source-hashes.txt) 论文 PDF、旧版源码和修复版源码的版本、定位与 SHA-256
- [pdf-page-check.txt](evidence/pdf-page-check.txt) `pdftotext -f P -l P` 页码核对摘要
- [dedup-proof.txt](evidence/dedup-proof.txt) 四重实时查重原始结果
- [share-card.txt](evidence/share-card.txt) 站点函数生成的分享卡原文
- [interactive-card-record.md](evidence/interactive-card-record.md) 分享卡校验与互动复测状态
- [width-check.txt](evidence/width-check.txt) 八段字数核验记录

### 摘抄许可与人工核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅用于定位和核查，不重新授权。本版正文、摘抄、全部 8 份附件、互动步骤及分享卡的本人核对范围和利益关系声明均待投稿人确认。浏览器三步切换与复制回读待主代理复测。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/RUCAIBox/RecBole/blob/7b02be5ec80a88310f2d04a27a82adfcbb5dc211/recbole/model/general_recommender/pop.py#L47
定位 7b02be5e，pop.py 第 47 行
批注 同一批里的重复索引读取相同旧值，右侧没有按出现次数累加。
~~~
        self.item_cnt[item, :] = ⟦self.item_cnt[item, :] + 1⟧
~~~
