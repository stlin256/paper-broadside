# 新主张 · PointNet 训练验证批次可能漏掉尾部样本

## 一句话标题

PointNet 训练验证用整批循环可能漏掉尾部样本

## 一分钟读懂

论文第 5.1 节的 Table 3 报告 13 类平均 IoU 和点级准确率，并在第 7 页续文说明测试时使用全部点。固定代码的训练中验证表达式先把输入块数除以批大小取整，再只跑整批。标准库实跑显示，49 个输入块、批大小 24 时只覆盖 48 个，23 个时一个也不评。这个结论限定为训练验证或自定义不可整除批次，正式按房间测试示例用批大小 1，不据此推断 Table 3 改变多少。

## 原说法

论文第 5.1 节 Table 3 报告 S3DIS 的 13 类平均 IoU 与点级准确率；“At test time, we test on all the points.” 位于第 7 页 §5.1 续文。这里把论文的正式测试口径与训练中验证的输入块计数分开。

## 动手核对

把 `file_size=49`、`BATCH_SIZE=24` 代入训练中验证的批次数表达式，数一数 `range(num_batches)` 实际覆盖多少输入块。再用每批 1 块和每批 7 块的 49 块对照，判断它们是否有余数。

## 核对结果

固定提交中 `train_one_epoch` 与 `eval_one_epoch` 都执行 `file_size // BATCH_SIZE`。实跑得到 49→2 批→48 个，23→0 批→0 个，48→2 批→48 个；49 块每批 1 或 7 时分别覆盖 49 个，没有余数。

## 证据边界

这证明评测循环会漏尾，未证明论文 Table 3 的固定数据恰好有余数，也未量化表中分数变化。需拿到论文同版测试数组，比较向上取整并屏蔽填充后的完整点级结果。

## 来源定位

论文 https://arxiv.org/pdf/1612.00593v2 的 PDF 第 6 页 Table 3 与第 7 页 §5.1 续文。固定提交 train.py 第 204、246 行及评测块第 242–271 行；官方 README 第 26–34 行、batch_inference.py 第 12 行。四个固定链接和哈希见 evidence/sources.json。

## 调查记录

### 固定版本与主张

论文使用 `arXiv:1612.00593v2`，下载 PDF 共 19 页，SHA-256 记录在 `evidence/paper-page-check.txt` 与 `evidence/sources.json`。PDF 第 6 页的第 5.1 节和 Table 3 注释给出 13 类平均 IoU 与点级分类准确率，第 7 页 §5.1 续文才出现“测试时使用全部点”的句子。代码固定在提交 `2618f72bc1a0fd21b074096e748016960d44ef55`。GitHub `/blob/` 页面对 `train.py`、`batch_inference.py` 和 README 均返回 HTTP 200，文件哈希在 `evidence/sources.json`。

### 代码路径与最小对照

`sem_seg/train.py` 的 `train_one_epoch` 第 204 行和 `eval_one_epoch` 第 246 行均使用 `file_size // BATCH_SIZE`；后者所在的评测块覆盖第 242–271 行。随后循环以 `range(num_batches)` 生成输入块，每次切片长度为 `BATCH_SIZE`，覆盖数是 `(file_size // BATCH_SIZE) * BATCH_SIZE`。这说的是训练中验证的块数，不是 Table 3 的点数。`evidence/verify_pointnet_tail_drop.py` 只用 Python 标准库读取外部 `--upstream` 文件，先校验固定 SHA-256，再用 AST 直接执行上游表达式。它覆盖整除、一个余数、小于一批、空输入和零批大小异常分支，并把 49 块分别按批大小 1、7 做完整覆盖对照，输出保存为 `evidence/verify_output.json`。见证脚本和手算共用同一条 `file_size // BATCH_SIZE` 上游表达式。

见证命令使用占位路径，避免把本机路径写入交付物。

```text
python3 evidence/verify_pointnet_tail_drop.py --upstream <UPSTREAM_ROOT>/sem_seg/train.py
```

见证结果中，48/24 覆盖 48 个，49/24 只覆盖 48 个，23/24 覆盖 0 个；49/1 与 49/7 均覆盖 49 个。对照逻辑没有重写模型、数据或指标函数，也没有复制上游源码。

### 反向检查与替代解释

论文的表格只给汇总值，未公开同版测试数组与批次边界，因此没有声称 Table 3 必然被改写。若训练中验证的输入块数恰好整除批大小，这个局部缺陷不会丢尾块。正式测试说明要求按房间推理后用 `eval_iou_accuracy.py` 汇总，`batch_inference.py` 示例的默认批大小为 1，因此不会因 49 块产生余数。是否使用训练验证结果替代正式测试，仍需真实运行参数才能判断。修复方向是向上取整后只对有效样本切片，不能把填充样本计入分母。

### 投稿人确认与四重查重

`evidence/dedup-proof.txt` 保存了四条命令及原样输出。对本地 `data/cases/`、`submissions/`、在线 `registry.json` 和 GitHub 全量 PR 列表搜索 `PointNet`、`1612.00593`、`S3DIS`、`point cloud` 等词，四项均为零命中。明确避开清单中的 SAM、YOLOv10、DINOv2、VBench、GenEval、Video-MME、MVBench、TempCompass、TVBench、VSI-Bench、HunyuanOCR 等既有或在审对象，本稿对象不与其重合。

### 许可与 AI 参与

原创代码与文档采用 MITNC-1.0 (No Claude)。原创数据与结构化元数据采用 CC BY 4.0，依据 `DATA-LICENSE.md`。第三方论文、代码和数据不重新授权，只保留固定链接与 SHA-256。调查使用 OpenAI Codex（GPT-6.3 Astra），未使用 Claude。与论文及评测项目的利益关系、本人对新版正文和附件的核对及公开确认未代填，需由投稿人本人填写。未向外部仓库提交 issue、PR 或数据。

### 附件清单

- `evidence/LICENSE.txt` 许可拆分和 AI 参与声明
- `evidence/sources.json` 固定来源、页码、提交和 SHA-256
- `evidence/paper-page-check.txt` PDF 第 6/7 页核验命令与输出
- `evidence/pr-description.md` 同步后的 PR 说明草稿
- `evidence/source-http-check.txt` 固定来源 URL 的 HTTP 200 核验
- `evidence/verify_pointnet_tail_drop.py` 标准库见证脚本
- `evidence/verify_output.json` 见证脚本实跑结果
- `evidence/dedup-proof.txt` 四重查重命令与原样输出
- `evidence/share-card.txt` 本地 Astro `/contribute/` 导出的带名称原始复制文本（遮蔽名称仅用于另行回读）
- `evidence/interactive-card-record.md` 互动卡三状态记录
- `evidence/word-counts.json` 七项必填区的 Python `len(body.strip())` 字符数

未复制第三方 PDF、源码、数据或模型。所有路径均为相对路径，占位命令中的 `<UPSTREAM_ROOT>` 只表示操作者本地的固定提交目录。附件来源、公开权限、元数据和脱敏状态已由本次脚本扫描记录，最终本人确认仍待投稿人填写。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/charlesq34/pointnet/blob/2618f72bc1a0fd21b074096e748016960d44ef55/sem_seg/train.py#L246
定位 2618f72b，train.py 第 246 行
批注 评测按文件向下取整，49 块每批 24 块只形成两整批。第 204 行训练也这样算。
~~~
num_batches = ⟦file_size // BATCH_SIZE⟧
~~~
