# Wave 7-H 论文核查草稿

投稿类型：新主张
对象：TFB: Towards Comprehensive and Fair Benchmarking of Time Series Forecasting Methods（PVLDB 2024）
固定代码提交：`7adf118ddf8ebbdd5eee8210df31e7943649855b`

## 一句话标题

TFB 的 MASE 实现会在预测误差非零且剩余分母为正时漏掉首个季节差分

## 一分钟读懂

TFB 用 MASE 比较预测误差与训练期的季节朴素误差。论文公式要求训练序列有 M−S 项差分，代码却从零基下标 S+1 开始，漏掉下标 S。标准库见证脚本直接加载固定提交的真实函数。在一个季节长度 3 的控制输入上，函数给 0.142857，按论文公式应为 0.111111。另一个季节长度 1 的反例也重现差异。输入是自设对照，不是论文原始数据，因此这里只确认口径缺陷，不推算榜单变化。标题所说的抬高仅指预测误差非零且剩余分母为正。

## 原说法

论文第 7 个 PDF 页的 §4.3.2、式（14）把 MASE 定义为预测期平均绝对误差除以训练期全部 M−S 个季节差分的平均绝对误差。官方代码声称按给定季节性计算该指标。

## 动手核对

取训练序列 `[0,10,30,60,100,150]`、季节长度 `S=3`，预测真值 `[20,20]`、预测 `[10,10]`。手工把训练差分从下标 3 到 5 全部相加，再与预测平均绝对误差相除。然后运行 `evidence/verify_mase.py`，看它是否一致。

## 核对结果

实测函数返回 `0.14285714285714285`，完整差分公式返回 `0.1111111111111111`。函数只累加下标 4、5，遗漏下标 3。季节长度 1 的控制输入同样不一致，零误差对照仍为 0。

## 证据边界

这证明固定提交的 MASE 局部实现与论文式（14）不等价，并会在遗漏差分非零时改变数值。没有重跑 TFB 全部数据，也没有把差异外推成论文表格、榜单或排名变化。需要作者说明历史结果实际调用的提交、季节性和修复后重算，才能判断发布数字受影响的范围。

## 来源定位

论文 PDF `https://www.vldb.org/pvldb/vol17/p2363-hu.pdf`，PDF 第 7 页（印刷页 2369），§4.3.2，式（14）。代码固定提交 `https://github.com/decisionintelligence/TFB/commit/7adf118ddf8ebbdd5eee8210df31e7943649855b`，文件 `regression_metrics.py:51-72`，循环第 67 行。同期配置文件 `fixed_forecast_config_daily.json:24-40` 使用季节长度 7。哈希和状态见 `evidence/sources.json`、`evidence/source-status.txt`。

## 调查记录

### 固定版本与来源

- 论文：TFB，PVLDB 17(9)，2024，公开版本 PDF 的 SHA-256 为 `416f444c667a05a036def96700449170e2442033b7542dd3825860f170f16c46`。
- 代码固定提交：`7adf118ddf8ebbdd5eee8210df31e7943649855b`，提交时间 2025-07-05。`regression_metrics.py` SHA-256 为 `05a94a3852eb9a160a08fafd5f0acfe74558e3fa6d2533c906b21362f99a9405`。配置文件 SHA-256 为 `d0dd7ca0fb7fc710b53c5ccad154d5354cdced71c0784f810077b410e15ade92`。三条固定提交 raw URL 均以 HTTP 200 返回，记录在 `evidence/source-status.txt`。
- 代码路径：`ts_benchmark/evaluation/metrics/regression_metrics.py:51-72`。第 62–63 行对 `S=2` 直接返回 `-1`。第 64 行按 `M−S` 缩放，但第 67 行写成 `range(S+1, M)`，只累加 `M−S−1` 项。第 72 行返回预测绝对误差总和除以该缩放值。
- 论文式（14）在一基下标中从 `k=S+1` 到 `M`，共有 `M−S` 项。换成零基数组应从 `i=S` 到 `M−1`。因此代码的起点应是 `range(S, len(hist_data))`，但本稿不改第三方代码。

### 可复核运行

运行目录由操作者自行准备。命令示例只使用占位符，不依赖仓库内复制的上游源码：

```text
python evidence/verify_mase.py \
  --upstream <UPSTREAM_ROOT>/ts_benchmark/evaluation/metrics/regression_metrics.py \
  --expected-sha256 05a94a3852eb9a160a08fafd5f0acfe74558e3fa6d2533c906b21362f99a9405 \
  --output evidence/results.json
```

脚本先校验 SHA-256，再用 Python AST 取出上游 `mase` 函数并动态执行。它只使用标准库和一个最小列向量桩来提供上游函数实际需要的减法、绝对值、求和与索引行为，没有复制上游函数正文。控制输入写在脚本中，输出写入全新 `evidence/results.json`。

### 实测结果

| 情形 | 季节长度 | 训练长度 | 上游函数 | 论文公式 | 结果 |
| --- | ---: | ---: | ---: | ---: | --- |
| 零误差正常对照 | 3 | 6 | 0.000000 | 0.000000 | 一致 |
| 反例 | 3 | 6 | 0.142857 | 0.111111 | 漏掉第一个差分 |
| 反例 | 1 | 5 | 0.444444 | 0.400000 | 漏掉第一个差分 |
| 公开默认分支 | 2 | 4 | -1 | 不适用 | 代码跳过 |
| 短历史边界 | 3 | 4 | `ZeroDivisionError` | 不适用 | 分母为空 |

反例一的完整季节差分为 `60, 90, 120`，平均绝对值为 `90`。上游循环只累加 `90, 120`，却仍按 3 项缩放，所以分母变成 `70`。预测平均绝对误差为 `10`，得到上述两个不同的 MASE。标题中的“预测误差非零且剩余分母为正”是触发条件，不外推到零误差或无分母情形。

### 替代解释与未做项

- `S=2` 返回 `-1` 可能是作者有意禁用某个默认配置，但日、周、月、季、年和小时配置明确传入其他季节长度，因此不能解释合法 `S=1/3/7/12/24` 的循环偏移。
- 代码来自公开仓库的后续提交，论文实验所用提交和是否重新生成表格未知。没有运行完整数据集、没有比较修复前后主表，也没有声称作者意图或造假。
- 最强反向检查是零误差对照。它与公式一致，说明差异由分母差分遗漏触发，而不是桩函数的普通算术错误。

### 投稿人确认与查重、许可和 AI 参与

`evidence/dedup-proof.txt` 保存本地 cases、submissions、在线 registry 端点和 `gh pr list` 的命令与原样输出。按对象标题、DOI、MASE 和季节性关键词四路均无命中；用户指定的 `/data/registry.json` 端点本轮 HTTP 404，另核对部署根路径 registry 为 HTTP 200 且无命中。

原创代码与文档（本 README、`*.py`、`*.txt`、`*.md`）按 `MITNC-1.0 (No Claude)` 声明。原创结果与结构化元数据 JSON（`results.json`、`sources.json`、`word-counts.json`）按 `CC BY 4.0`，见 `DATA-LICENSE.md`。第三方论文、代码和数据仅保留固定 HTTPS 链接及 SHA-256，不重新授权。AI 工具披露为 OpenAI Codex（GPT-6.3 Astra），未调用 Claude。本轮复核覆盖正文、全部 evidence 附件、互动卡和复制后的分享卡。附件来源是本次原创记录或公开固定链接，已检查公开权限、元数据与脱敏；与论文作者和评测项目无已知利益关系。操作者最终本人确认仍由主代理收口，本目录只记录可复核的许可边界和脱敏扫描结果。上游摘抄保留原公开许可，仅作固定定位与核对语境引用，不重新授权。实测命令与结果由本稿脚本直接产生。

### 附件清单

- [`evidence/verify_mase.py`](evidence/verify_mase.py)：SHA-256 校验、AST 动态加载、控制输入和分支实测。
- [`evidence/check_word_counts.py`](evidence/check_word_counts.py)：按 Python `len(body.strip())` 校验七项必填区。
- [`evidence/results.json`](evidence/results.json)：实测输出和公式对照，CC BY 4.0。
- [`evidence/sources.json`](evidence/sources.json)：来源、版本、页码、哈希、HTTP 状态和许可拆分，CC BY 4.0。
- [`evidence/source-status.txt`](evidence/source-status.txt)：固定链接的 HTTP 200 核验。
- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)：四重查重命令与原样输出。
- [`evidence/share-card.txt`](evidence/share-card.txt)：可脱离正文传播的证据卡。
- [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md)：遮蔽名称后的互动可读性复核。浏览器预览留待主代理在 Astro 构建页执行。
- [`evidence/word-counts.json`](evidence/word-counts.json)：七项必填区的 `len(body.strip())` 字数检查结果。
- [`evidence/LICENSE.txt`](evidence/LICENSE.txt)：原创代码、文档、结构化数据与第三方材料的许可边界。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/decisionintelligence/TFB/blob/7adf118ddf8ebbdd5eee8210df31e7943649855b/ts_benchmark/evaluation/metrics/regression_metrics.py#L67-L67
定位 7adf118，regression_metrics.py 第 67–67 行
批注 循环从季节长度加一开始，跳过零基下标等于季节长度的首个季节差分。
~~~
⟦    for i in range((seasonality + 1), len(hist_data)):⟧
~~~
