# 新主张 · Trouble on the Horizon: Forecasting the Derailment of Online Conversations as they Develop（EMNLP-IJCNLP 2019）

## 一句话标题

CMV 预测分数曾挂到不存在的虚拟回复上

## 一分钟读懂

CRAFT 想在评论还没出现时预测对话是否会失控。论文把读入第 n 条评论后的状态用于预测下一条事件。CGA-CMV 数据没有把被移除的攻击评论放进语料，示例代码却把分数保存到追加的 dummy reply ID。这个 ID 不在真实语料里，回接时找不到分数。固定版本把分数挂回最后一条真实上下文评论。AST 实测复现了这一差异，但没有重跑模型或改算论文表格。

## 原说法

论文第 6 页 §4 写明预测器以 h_n^con 为输入，输出 p_event(c_{n+1})，并在第 6 页 §5 按评论级预测聚合对话级结果。预测必须发生在待预测事件出现前，CMV 也列入表 1。

## 动手核对

打开来源中的旧版与修复版 `fine_tuning_demo.ipynb`，定位 `loadPairs`。构造三条真实评论 `c0,c1,c2`，再加一条仅供 CMV 运行的 `c2_dummyreply`。执行 `last_only=True`，把返回的第四项分别与真实 ID 集合 `{c0,c1,c2}` 对照。

## 核对结果

实测旧版返回 `c2_dummyreply`，不可回接；修复版返回 `c2`，可回接。普通两评论对照也从旧版的回复 `c1` 改为前一条上下文 `c0`。18 条评论反例显示旧版保留 18 条上下文，修复版按 `CONTEXT_SIZE=16` 截断。两版均由 AST 提取并执行。

## 证据边界

上游作者在 2024-04-24 提交中明确承认 CGA-CMV 行为偏离原研究代码并修复了它。现有证据证明 ID 映射和窗口实现的局部差异，不能证明论文表 1 的具体分数或排名已经改变。若论文实验使用未公开的独立脚本或额外 ID 映射，影响量仍需原始日志区分。

## 来源定位

https://aclanthology.org/D19-1481.pdf 正式版 PDF，第 5 页式(2)与脚注8，第 6 页 §4 Prediction component、§5 表1，第 8 页 §6 Early warning。https://github.com/jpwchang/CRAFT/commit/83a1e9eebb683420977adaae6cd5acab60ab4f7b 修复提交及 README 公告。旧版父提交为 7b9ca0b26c07f6d3228027e761323cbc60ba467f，目标函数均在 `fine_tuning_demo.ipynb` 的 `loadPairs`。

## 调查记录

### 版本、查重与材料

- 论文固定为 ACL Anthology 的 EMNLP-IJCNLP 2019 正式 PDF，SHA-256 为 `4f776015d5ee3195cb87c489646900ee0367d563aad832c95715a23f6e49e6a3`。用 `pdftotext -layout` 逐页核对，临时 PDF 已删除。
- 候选确定后四路查重均以候选专名、论文 ID、仓库和 `CGA-CMV` 组合检索。本地 `data/cases` 与 `submissions` 对候选专名、仓库、论文 ID、CMV 组合均零命中；单独词 `CRAFT` 在 submissions 有无关普通英语片段，按查重规则排除。在线 `registry.json` 与 GitHub 全量 450 个 PR 的标题和正文均无候选命中。精简记录见 [dedup-proof.txt](evidence/dedup-proof.txt)。

### 代码核对与最小反例

- 旧版父提交为 `7b9ca0b`，修复提交为 `83a1e9e`，后者是仓库 `main` 当前 HEAD。修复提交 README 明确声明针对 CGA-CMV 数据集“we recently found a bug specifically affecting this code on that dataset, which caused its behavior to diverge from that of the code used in the original paper”，并建议重新运行。没有匹配的 CRAFT PR，故状态记为直接提交已进入 main，而不是 PR 已合并。
- `evidence/witness.py` 在线拉取两版 notebook，校验完整文件 SHA-256，使用 `ast` 从代码单元提取并执行上游 `loadPairs`。外部 PyTorch、ConvoKit 和 NLTK 均以最小标准库 stub 替代，未把上游源码文件复制进交付目录。
- 正常对照是两条真实评论。旧版把预测挂到待预测回复 `c1`，修复版挂到产生预测的上下文末条 `c0`。CMV 反例是三条真实评论加一条虚拟回复。旧版返回虚拟 ID，真实语料集合无法回接；修复版返回 `c2`。长上下文对照额外显示旧版的全前缀与修复版的 16 条窗口不同。
- 原论文第 6 页用 `p_event(c_{n+1})` 表示“根据 c_n 预测下一事件”，第 5 页式(2)把 `h_n^con` 定义为包含第 n 条评论的上下文状态。这个时间方向与“把分数写回 c_n”一致。

### 未做项、互动卡预览、许可与 AI 参与

- 未下载数据、未运行 GPU、未调用模型、未重跑论文表 1，也没有估计分数变化。本稿已在 Paper Broadside 构建后的 `/contribute/` 页面完成真实 GenUI 互动卡解析、步骤切换与复制文本校验，导出的完整分享文本与实测记录见 [share-card.txt](evidence/share-card.txt) 与 [interactive-card-record.md](evidence/interactive-card-record.md)。
- 本调查的候选检索、论文逐页核对、四路查重、脚本编写、独立复验与互动卡实测由 OpenAI Codex（GPT-6.3 Astra）与操作者协作完成，未调用 Claude，未联系作者，无已知利益关系。原创文稿和脚本按 MITNC-1.0，原创记录按 CC BY 4.0；论文和上游代码只提供公开链接并保留其原许可；末尾摘抄只保留固定提交的短代码片段，保留其原许可与上下文。

本次修订的 `share-card.txt` UTF-8 字节 SHA-256 为 `7fe89cb5356fa2acd5a1134eb02fd3903dc63f20d64af5e75a223892d2c3c731`，文件无末尾换行。

### 附件清单

- [dedup-proof.txt](evidence/dedup-proof.txt) 四路查重的精简命中记录，可公开。
- [paper-check.txt](evidence/paper-check.txt) 论文 PDF SHA-256、页码、章节和公式定位，可公开。
- [witness.py](evidence/witness.py) 纯标准库 AST witness，可公开。
- [witness-output.txt](evidence/witness-output.txt) witness 原始输出，可公开。
- [share-card.txt](evidence/share-card.txt) Astro `/contribute/` 互动卡导出的完整分享文本，可公开。
- [interactive-card-record.md](evidence/interactive-card-record.md) `/contribute/` 页面三步切换与复制文本实测记录，可公开。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/jpwchang/CRAFT/blob/7b9ca0b26c07f6d3228027e761323cbc60ba467f/fine_tuning_demo.ipynb#L117-L120
定位 7b9ca0b2，fine_tuning_demo.ipynb cells[3] 源码第 44–47 行（raw JSON 第 117–120 行）
批注 旧版把预测记录绑定到当前回复 ID。若该回复是为运行补入的 dummy ID，结果就无法回接真实语料。
~~~
                comment_id = ⟦dialog[idx]["id"]⟧
                # gather as context all utterances preceding the reply
                context = [u["tokens"][:(MAX_LENGTH-1)] for u in dialog[:idx]]
                pairs.append((context, reply, label, comment_id))
~~~
