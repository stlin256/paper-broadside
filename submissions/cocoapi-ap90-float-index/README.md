# 新主张 · Microsoft COCO 官方评测器 AP90 摘要缺陷

## 一句话标题
COCO 内部摘要查不到字面量 0.90

## 一分钟读懂
COCO 文档把 AP 定义为 .50 到 .95、步长 .05 的十档平均。固定版公开方法只有 `summarize(self)`，其嵌套内部 `_summarize` 用精确相等查 `p.iouThrs`。单独抽取内部函数后，字面量 `0.90` 查不到实际值 `0.8999999999999999`，AP 和 AR 返回 -1；传 `p.iouThrs[8]` 得 0.5。默认十档平均仍计入第九档，证据不称为公开 `summarize(iouThr=0.90)` 接口。

## 原说法
COCO 官方检测评测文档写明 AP 使用 .50:.05:.95 的十个 IoU 阈值，并把 `cocoeval.py` 列为评测代码。代码注释也写明 `iouThrs` 为十个阈值。

## 动手核对
先比较字面量 `0.90` 与十档数组第 9 项 `0.8999999999999999` 能否精确相等命中；再设十档全 0.5 张量，对单独提取的内部 `_summarize` 分别传 `0.90` 与 `p.iouThrs[8]`，并把第 9 档置 0 对照默认 AP、AP50 与 AP75。

## 核对结果
固定阈值第 9 个值是 `0.8999999999999999`。内部函数传字面量 `0.90` 时 AP、AR 均为 -1，传 `p.iouThrs[8]` 均为 0.5。只把第九档改为 0，默认均值由 0.50 变 0.45，AP50、AP75 仍为 0.50。

## 证据边界
证据限于从固定代码单独提取嵌套 `_summarize` 的查字面量实验。公开入口签名是 `summarize(self)`，不把 `iouThr` 传参称为公开接口，也未据此断言默认 COCO 榜单改变。

## 来源定位
https://arxiv.org/abs/1405.0312v3 论文 v3，PDF 第 1 页、§1。 https://cocodataset.org/dataset/detection-eval.htm 官方文档的 Evaluation Metrics 与 Evaluation Code。 https://github.com/cocodataset/cocoapi/blob/8c9bcc3cf640524c4c20a9c40e89cb6a2f2fa0e9/PythonAPI/pycocotools/cocoeval.py 固定代码 `summarize(self)` 第 422–493 行、嵌套 `_summarize` 第 427–454 行、`Params` 第 502–507 行。

## 调查记录
### 版本与实现位置
核查对象为 `cocodataset/cocoapi` 固定提交 `8c9bcc3cf640524c4c20a9c40e89cb6a2f2fa0e9`，`cocoeval.py` SHA-256 为 `e514af401848d5a4cc5d3512bd93d2c317f92272c6d30f218e0f00b7b4110534`。源码第 422 行公开 `summarize(self)`，第 427 行定义嵌套 `_summarize`，第 442–443 行精确查找，第 452–454 行空选择返回 -1。

### 最小对照与实测
见证脚本复跑命令为 `PYTHONDONTWRITEBYTECODE=1 python3 evidence/verify_coco_ap90.py --upstream <UPSTREAM_ROOT>/cocoeval.py --json-out verify_output.json`。脚本先校验固定文件哈希，再用 Python 标准库 AST 抽出 `Params` 与内部 `_summarize`。纯标准库桩保留阈值查找、选择和均值逻辑。统一 0.5 张量下，字面量、已存阈值、默认均值以及第九档置零后的默认 AP/AP50/AP75 对照均由脚本动态判定，输出明确标注未使用真实 NumPy。没有把模拟桩写成真实 NumPy 检查。

### 独立性、计数与附件
与论文及 COCO 项目有无利益关系以及本人最终核对与公开确认未由本稿代填，待操作者本人确认声明。脚本和输出依赖同一份固定 `cocoeval.py`，论文与官方文档只作外部对照。`dedup-proof.txt` 的在线 PR 数组实际为 352 条，原稿写 353 条是计数笔误，本包按 352 条记录。

### 附件清单
- `evidence/LICENSE.txt`
- `evidence/dedup-proof.txt`
- `evidence/interactive-card-record.md`
- `evidence/paper-page-check.txt`
- `evidence/share-card.txt`
- `evidence/source-http-check.txt`
- `evidence/sources.json`
- `evidence/upstream-location.txt`
- `evidence/verify_coco_ap90.py`
- `evidence/verify_output.json`
- `evidence/verify_output.txt`
- `evidence/word-counts.json`


### 许可与披露
原创 README、见证脚本和证据文档按 `MITNC-1.0 (No Claude)` 提供，原创 JSON 元数据按 `CC BY 4.0` 提供。第三方论文、官方文档和代码只保留固定 HTTPS 链接与 SHA-256。调查由 OpenAI Codex（GPT-6.3 Astra）完成，未调用 Claude。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/cocodataset/cocoapi/blob/8c9bcc3cf640524c4c20a9c40e89cb6a2f2fa0e9/PythonAPI/pycocotools/cocoeval.py#L442
定位 8c9bcc3c，cocoeval.py 第 442 行
批注 内部按精确相等取指定阈值，第 449 行同理。默认多阈值均值仍包括第九档。
~~~
t = np.where(⟦iouThr == p.iouThrs⟧)[0]
~~~
