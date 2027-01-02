# 纠错 · arXiv:1706.03762（Attention Is All You Need）

## 一句话标题

Transformer 原论文现行版：摘要和表 2 写 41.8，正文 6.1 节仍写 41.0。

## 一分钟读懂

Transformer 是如今大多数大语言模型的底层架构，原论文用机器翻译成绩证明它有效。BLEU 是衡量译文与参考译文重合程度的分数，越高越好。论文现行 arXiv v7 版里，同一个 big 模型的英译法成绩，摘要和表 2 都写 41.8，第 6.1 节正文却写 41.0。逐版核对（实测）：v1 三处都是 41.0；v5 起摘要和表 2 改成 41.8，正文漏改，v6、v7 沿用。两个数只能有一个对应表 2 那次评测，引用分数前要先说清用的是哪一处。

## 原说法

v7 摘要（第 1 页）：big 模型在 WMT 2014 英译法创下 41.8 的单模型最好成绩；第 8 页表 2 的 Transformer (big) 行 EN-FR 列同样写 41.8。两处都指同一模型、同一测试集，训练 3.5 天、8 块 GPU。

## 动手核对

打开 arxiv.org/pdf/1706.03762v7，抄下第 1 页摘要和第 8 页表 2 最后一行的英译法分数；再读同页 6.1 节第二段第一行，把正文写的分数也抄下来。三个数相同吗？若不同，猜一猜哪个是旧版残留。

## 核对结果

实测（pdftotext 提取＋页面截图复核）：摘要 41.8、表 2 41.8、6.1 节正文 41.0，同一模型差 0.8。逐版比对：v1 与 NeurIPS 2017 正式版三处均 41.0；v5（2017-12-06）把摘要和表 2 改成 41.8 却漏改正文，v6、v7 沿用。41.0 最可能是旧版残留。

## 证据边界

不能排除 41.0 与 41.8 来自两次不同评测（如不同随机种子或训练时长），论文未解释。未重训模型，无法判定哪个数对应最终评测；也不能据此推断其他分数或排名有误。已发现第三方评审提到同一差异，但无人给出版本溯源。

## 来源定位

https://arxiv.org/abs/1706.03762v7 v7（2023-08-02）第 1 页摘要、第 8 页表 2 与 6.1 节；https://arxiv.org/pdf/1706.03762v1 v1 至 https://arxiv.org/pdf/1706.03762v6 v6 同位置逐版比对；https://papers.nips.cc/paper_files/paper/2017/file/3f5ee243547dee91fbd053c1c4a845aa-Paper.pdf NeurIPS 2017 正式版摘要、表 2、6.1 节。

## 调查记录

### 主张与预期

选定主张：v7 中同一模型（Transformer big）、同一任务（WMT 2014 EN-FR newstest2014）的 BLEU 分数应全文一致。推翻条件：若 6.1 节的 41.0 明确标注为另一配置或另一次运行，则不构成内部矛盾。核对结果：6.1 节该句无任何"另一次运行"的限定，且与表 2 同页相邻，仍指同一模型。

### 版本溯源（实测）

下载 v1–v7 全部 PDF 及 NeurIPS 2017 正式版，pdftotext -layout 提取，正则定位三处数值，结果见 [evidence/version-comparison.json](evidence/version-comparison.json)：

| 版本 | 摘要 | 表 2 | 6.1 节 | 一致？ |
|---|---|---|---|---|
| v1 (2017-06-12) | 41.0 | 41.0 | 41.0 | ✓ |
| v2 (2017-06-19) | 41.2 | 41.0 | 41.17 | ✗（修订中间态，正文另注明 dff=8192、不共享词表、训练 4.5 天） |
| v3 (2017-06-20) | 41.0 | 41.0 | 41.17 | ✗ |
| v4 (2017-06-30) | 41.0 | 41.0 | 41.0 | ✓ |
| v5 (2017-12-06) | 41.8 | 41.8 | 41.0 | ✗ |
| v6 (2023-07-24) | 41.8 | 41.8 | 41.0 | ✗ |
| v7 (2023-08-02) | 41.8 | 41.8 | 41.0 | ✗ |
| NeurIPS 2017 正式版 | 41.0 | 41.0 | 41.0 | ✓ |

v2/v3 说明作者早期就有三处不同步的先例；v4 收敛到 41.0；v5 更新两处为 41.8 后漏改正文，此后未再修正。逐行 diff（去排版噪音）核实：v5 扩写了作者贡献脚注；v6 仅加 Google 图表复制许可页眉并修复 ϵ 符号渲染；v6→v7 正文零差异（仅排版位移）。三处数字自 v5 起从未变过。

### 反向验证

- 排除提取错列：用 pdftotext -bbox 得到 v7 第 8 页两个数的坐标（41.8 位于 x≈336,y≈231 的表 2 big 行；41.0 位于 x≈485,y≈490 的正文行），并用 pdftoppm 渲染页面截图人工复核，见 [evidence/v7-table2-crop.png](evidence/v7-table2-crop.png)、[evidence/v7-sec61-crop.png](evidence/v7-sec61-crop.png)、[evidence/v7-abstract-crop.png](evidence/v7-abstract-crop.png)。arXiv 官方 HTML 版（arxiv.org/html/1706.03762v7）同样呈现 41.8/41.8/41.0，排除 PDF 排版或 OCR 因素。
- 最强替代解释：两数对应不同评测。v2 确实存在过 41.17（4.5 天、dff=8192）的另一配置，说明作者跑过多次；但 v5–v7 已删去这些配置差异描述，6.1 节与表 2 声称同一模型，无公开材料支持"两个数各自成立"。此解释未被排除，故本稿定性为版本不同步的文本矛盾，不指控数据错误。
- 哪个数正确：无法判定。表 2 与摘要同步更新为 41.8，且 v5 是 NIPS 2017 会后修订，41.8 更可能是作者后来认可的数；但正式版三处均 41.0。引用时建议同时注明版本与出处位置。

### 公式与代码正常对照（实测＋静态推断）

按 SOP 先复推关键公式再查实现：式 (1) Attention(Q,K,V)=softmax(QKᵀ/√dk)V。论文脚注 4 假设 q,k 分量独立、均值 0、方差 1，则 q·k 方差为 dk，缩放后方差 1——独立验算成立（Var(Σqi·ki)=ΣVar(qi)Var(ki)=dk）。官方实现 tensor2tensor v1.15.7（论文第 9 页指向 tensorflow/tensor2tensor）中 `multihead_attention` 在 `common_attention.py` 第 4700–4702 行计算 `key_depth_per_head = total_key_depth // num_heads; q *= key_depth_per_head**-0.5`，`dot_product_attention`（第 1602 行起）不再二次缩放，与式 (1) 一致（静态推断，未运行 TensorFlow）。此项未发现差异，作为正常对照记录。

### 查重与已有讨论

- 登记库 registry.json（250 案件）与开放 PR（254 条，2027-01-01 检索）无本论文案件；GitHub issue 搜索 1706.03762 无结果。
- 第三方公开评审 shiptheloop.com/sigint/papers/attention-is-all-you-need-2017 已提到"摘要 41.8 vs 6.1 节 41.0"，但未做版本溯源、未查 NeurIPS 正式版。本稿的增量是 v1–v7 逐版定位引入点（v5）及正式版对照。此来源如实披露，不称独立首发。

### 未做项

未重训或重评模型（需 8×P100 级算力与 WMT 数据管线）；未联系作者；未核对 tensor2tensor 训练配置与 v5 修订的对应关系。

### 附件清单

- evidence/version-comparison.json：本次逐版提取结果（自制，CC BY 4.0）。
- evidence/v7-abstract-crop.png / v7-table2-crop.png / v7-sec61-crop.png：v7 第 1、8 页局部截图，pdftoppm 自 arXiv 公开 PDF 渲染。论文页眉声明 Google 允许出于新闻或学术目的复制表格与图形；此处为学术核查用途。已检查无个人元数据。
- evidence/sha256.txt：所引 PDF 与代码文件哈希，便于复核固定版本。

### AI 参与与利益关系

本调查由 AI 助手（Claude 系列模型，经 Codex CLI）执行检索、下载、提取、比对与撰稿；操作者人工核对后决定是否公开。调查人与论文作者无已知利益关系。

## 互动配图

![原说法 · v7 第 8 页表 2 最后一行：Transformer (big) EN-FR 41.8，arXiv 公开 PDF 截图，学术核查用途](evidence/v7-table2-crop.png)

![核对结果 · 同页 6.1 节第二段：同一模型写 41.0，arXiv 公开 PDF 截图，学术核查用途](evidence/v7-sec61-crop.png)
