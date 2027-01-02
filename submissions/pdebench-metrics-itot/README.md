# PDEBench 用最后一批的编号作分母，单批时分母为零

## 一句话标题

PDEBench 用最后一批的编号作分母，单批时分母为零

## 一分钟读懂

PDEBench 汇总模型预测误差。假设每批误差都是 1，按批等权平均仍是 1。公开程序从 0 编号，用末批编号作分母。两批得到 2，三批得到 1.5。只有一批时编号为 0，空加载器则在除法前就报错。

## 原说法

论文 PDF 第 8 页第 4.2 节说 Figure 2 汇总各模型表现的平均值，补充材料 PDF 第 12 页表 5 也把 RMSE、nRMSE 等列为基线汇总指标。这里另设各批等权的对照，论文未指定批次权重。

## 动手核对

给两批误差各写一个 1，批次编号从 0 起。把总和分别除以末批编号和批次数。再删掉一批，看看分母是多少。若一批也没有，先检查累加量是否赋过值。

## 核对结果

两条路径空载时都先读到未赋值的 err_RMSE。单批时 Python 标量替身抛出除零异常，浮点张量按运算语义会得到无穷或非数，后者未实跑。N≥2 时结果是按批等权均值的 N/(N−1) 倍。

## 证据边界

对照按批等权。批大小不同或指标非线性时，按样本汇总可能另有结果。没有原始输出、配置和运行记录，不能据此改写论文表格。

## 来源定位

论文：https://arxiv.org/abs/2210.07182 （NeurIPS 2022 主 PDF 第 8 页 §4.2 Figure 2，补充材料 PDF 第 12 页表 5，直链与哈希见 `evidence/sources.json`）。代码：https://github.com/pdebench/PDEBench/blob/4ff3e3a4aa1561721b5571fa3a048a0a463e0568/pdebench/models/metrics.py#L309-L474 （FNO/U-Net 调用见 `fno/train.py` L155–179、`unet/train.py` L170–194）。

## 调查记录

### 对象、版本和主张
- 对象为 PDEBench，NeurIPS 2022 Datasets and Benchmarks Track，arXiv:2210.07182。
- 代码固定为 `pdebench/PDEBench` 提交 `4ff3e3a4aa1561721b5571fa3a048a0a463e0568`。论文主 PDF 16 页，补充材料 34 页。访问日为 2026-12-31 UTC。
- 可证伪主张限定为一个实现错误：`metrics()` 用 `enumerate` 的末索引而非批次数做最终汇总分母。

### 论文和代码路径
- 论文 PDF 第 8 页 §4.2 说明 Figure 2 是“averaged for each trained model”，补充材料 PDF 第 12 页表 5 明列基线 RMSE、nRMSE、cRMSE、bRMSE 和频域指标。
- `metrics.py` 第 309–593 行包含评测函数。FNO 分支在第 395–455 行，U-Net 分支在第 327–393 行。两分支都写成 `for itot, ... in enumerate(val_loader)`，最后第 460–465 行把六个累积量除以 `itot`。
- 固定提交的 FNO 评测入口在 `models/fno/train.py` 第 155–179 行，U-Net 入口在 `models/unet/train.py` 第 170–194 行，均在非训练模式调用 `metrics()`。

### 预期、反例和实跑
设每个批次的六个指标均为 1，实际批次数为 N。按批等权均值是 1。当 N≥1 时，循环完成后 `itot=N−1`，所以上游六个累积指标及 `val_l2_time`（第 460–465、473 行）的分母均为 `N−1`，导致多批汇总放大为 `N/(N−1)`；`N=1` 时分母为 `0`（标准库标量桩触发 `ZeroDivisionError`，真实 PyTorch 浮点张量除零会得到 `inf`/`nan`），`N=0` 时第 460 行先求左操作数，两个分支的 err_RMSE 均未赋值，触发 UnboundLocalError，没有执行除法。FNO 第 397 行已把 itot 置零，U-Net 空载时该索引也未绑定。脚本核对异常所在行和局部变量，张量非有限结果仅作推断，正数除零为正无穷，零除零为非数。复跑命令见 [操作记录](evidence/commands.txt)。

见证脚本 `evidence/verify_itot.py` 只用 Python 标准库。它读取 `--upstream` 指向的外部文件，先核对完整 SHA-256，再用 `ast` 动态编译并执行上游 `metrics()`。控制对象只桩化模型输出、张量算子和 `metric_func`，边界检查仍走上游真实循环和汇总语句，没有复制上游 `.py` 到交付目录。

| 模式 | 批次数 | 标准库替身实测 | 按批等权均值 |
| --- | ---: | --- | ---: |
| FNO | 0 | `UnboundLocalError` | 不可定义 |
| FNO | 1 | `ZeroDivisionError` | 1.0 |
| FNO | 2 | 首个指标 2.0 | 1.0 |
| FNO | 3 | 首个指标 1.5 | 1.0 |
| U-Net | 0 | `UnboundLocalError` | 不可定义 |
| U-Net | 1 | `ZeroDivisionError` | 1.0 |
| U-Net | 2 | 首个指标 2.0 | 1.0 |
| U-Net | 3 | 首个指标 1.5 | 1.0 |
| PINN | 任意 | 上游显式 `NotImplementedError` 跳过 | 不适用 |

### 反向核查和替代解释
- 这不是浮点舍入或批大小取整造成的差异，控制指标是常数 1，差异只由分母产生。
- 最强善意解释是作者原本把 `itot` 当作批次数。Python `enumerate` 从 0 开始，因此该写法仍会在单批时失败，多批时相对按批等权的正均值系统性放大。
- 尚未重跑论文原始权重、数据下载和 GPU 训练，也没有把修正后的完整表格提交为新数值。当前证据只支持评测函数级别的确定性缺陷。

### 查重、许可和 AI 参与

上游短摘抄及分享卡中的对应引文保留原许可与语境，不重新授权。原创部分的许可不涵盖这些引文。本版由 Codex GPT-6.3 Astra 补充对照与摘抄，浏览器复测、本人利益关系和附件许可及脱敏确认均待完成。
- 本目录 `evidence/dedup-proof.txt` 记录本地 cases、submissions、在线登记库和全部历史 PR 的四重查重。PDEBench、arXiv:2210.07182 和代码路径均为零命中。站点当前发布的 `https://stlin256.github.io/paper-broadside/registry.json` 复核返回 HTTP 200 且零命中（`/data/registry.json` 路径返回 404，已在 `dedup-proof.txt` 记录）。
- 原创代码与文档（`README.md`、`*.py`、`*.txt`、`*.md`）按 `MITNC-1.0 (No Claude)` 声明。原创数据与结构化元数据 JSON（`results.json`、`sources.json`、`word-counts.json`）按 `CC BY 4.0`，遵循 `DATA-LICENSE.md`。第三方论文、补充材料和 PDEBench 代码列出固定链接、哈希与必要短摘抄，不重新授权，PDEBench 上游许可仍以其仓库文件为准。
- 本调查由当前 Codex（GPT-6.3 Astra）完成，未调用 Claude；AI 仅用于检索、代码路径梳理、标准库见证脚本编写和文字校对。

### 附件清单
- `evidence/verify_itot.py`：标准库 AST 见证脚本。
- `evidence/verify-output.txt`：FNO、U-Net、PINN 与批次边界的原样输出。
- `evidence/source-sha256.txt`：论文、补充材料和固定代码的 SHA-256。
- `evidence/http-status.txt`：固定 HTTPS 来源的 HTTP 200 核验。
- `evidence/commands.txt`：从全新目录运行的命令模板。
- `evidence/dedup-proof.txt`：四重查重命令与原样结果。
- `evidence/sources.json`：来源、页码、提交和许可元数据。
- `evidence/LICENSE.txt`：双许可声明和第三方材料边界。
- `evidence/share-card.txt`：独立分享卡。
- `evidence/results.json`：FNO、U-Net、PINN 与 0–3 批边界的结构化结果（CC BY 4.0）。
- `evidence/word-counts.json`：八段标题与字符数上限核对记录（CC BY 4.0）。
- `evidence/interactive-card-record.md`：复制卡校验及待复测说明。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/pdebench/PDEBench/blob/4ff3e3a4aa1561721b5571fa3a048a0a463e0568/pdebench/models/metrics.py#L460
定位 4ff3e3a，metrics.py 第 460 行
批注 先读取累积误差，再除以循环末索引。空载时读取累积误差就会失败。
~~~
    err_RMSE = np.array(err_RMSE.data.cpu() ⟦/ itot⟧)
~~~
