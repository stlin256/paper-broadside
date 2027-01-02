# 新主张 · DCRNN 双向扩散实现

## 一句话标题
DCRNN 第二条随机游走承接旧扩散状态

## 一分钟读懂
DCRNN 的正向、反向 support 应从同一输入分别递推。固定代码遍历第二条 support 前保留第一条的中间状态。用同一合法图 `A=[[0,1],[1,0]]`，行归一再转置仍得到两条相同 support，令 `x1=Sx0`、`x2=2Sx1-x0`，只切换第二方向是否重置 `x0`，第二步分别得到 `[2,1]` 与 `[1,2]`。这证明状态残留路径与独立起算不同，不估计论文表格误差。

## 原说法
arXiv v2 第 3 页式（2）把正向和反向转移矩阵的各扩散幂都作用在同一个输入上。该口径要求两条 support 独立起算。

## 动手核对
取同一图 `A=[[0,1],[1,0]]`，行归一后转置生成两条相同 support。令 `x0=[1,2]`，两边都做 `x1=Sx0`、`x2=2Sx1-x0`，只切换第二方向是否重置 `x0`。运行 `PYTHONDONTWRITEBYTECODE=1 python3 /path/to/witness.py --upstream /path/to/dcrnn_cell.py`。

## 核对结果
纯标准库见证抽取并执行固定 `DCGRUCell._gconv`。零步、单 support 两步和双 support 一步相同。合法图双 support 两步中，第二方向第二步沿用状态为 `[2,1]`，重置为 `[1,2]`；上游实际输出与独立递推不相同。

## 证据边界
反例只隔离双 support 的状态传递，不代表道路数据。它证明扩散步数至少为 2 时存在不等价路径，不估计 MAE、RMSE、MAPE 或训练结果。若实际只用一个 support 或一步扩散，该状态残留不触发。

## 来源定位
https://arxiv.org/abs/1707.01926v2 论文第 3 页式（2）和第 4 页 DCGRU 说明。 https://github.com/liyaguang/DCRNN/blob/602afd9d767d3aa1c9b3eac51710d6aeee12c227/model/dcrnn_cell.py#L151-L173 固定扩散循环。 https://github.com/liyaguang/DCRNN/blob/602afd9d767d3aa1c9b3eac51710d6aeee12c227/data/model/dcrnn_la.yaml#L11-L17 配置。版本和 SHA-256 见 `evidence/page-check.txt`、`evidence/code-check.txt`。

## 调查记录
### 论文与代码版本
论文固定为 arXiv `1707.01926v2`，代码固定为 `602afd9d767d3aa1c9b3eac51710d6aeee12c227`。`model/dcrnn_cell.py` SHA-256 为 `c5a8118b8469b7aafb82a169c4310d8c4d04b042539238d1566ff09224a8071e`。本次修订未改变该上游 SHA，只更换见证输入为同一合法图，并补充重置/承接对照和结果输出。

### 公式到代码的对应
代码第 151–154 行组成初始 `x0`，第 161–168 行遍历 support 并用同一 `2Sx1-x0` 递推。第 168 行更新 `x1, x0`，进入下一条 support 时未恢复初始张量。见证的合法图由 `A=[[0,1],[1,0]]` 行归一后转置得到，两方向仍是 A。两条对照只改变第二方向开始时是否重置 `x0`，没有换递推式。

### 最小实测
`evidence/witness.py` 只用 Python 标准库和纯 Python 张量桩，先校验外部文件 SHA-256。`two_support_two_step_legal_graph` 与独立递推不相同，`legal_graph_reset_contrast` 直接记录承接 `[2,1]` 与重置 `[1,2]`。零步、单 support 两步、双 support 一步和合法图三步边界也在 JSON 中。

### 去重、互动与附件
四重查重、哈希守卫、页码、代码定位、代数记录、来源索引、运行日志、结果 JSON、分享卡、互动记录和字数统计均在 `evidence/`。调查未受论文作者、项目维护者或结果发布方委托，与论文作者、项目维护者和结果发布方无已知利益关系。本人核对范围覆盖正文、全部 evidence 附件、互动卡和复制后的分享卡；附件来源是本次原创记录或公开固定链接，已检查公开权限、元数据与脱敏。

### 附件清单
- `evidence/LICENSE.txt`
- `evidence/algebra-check.txt`
- `evidence/code-check.txt`
- `evidence/dedup-proof.txt`
- `evidence/hash-guard.log`
- `evidence/interactive-card-record.md`
- `evidence/page-check.txt`
- `evidence/results.json`
- `evidence/share-card.txt`
- `evidence/sources.json`
- `evidence/upstream-run.log`
- `evidence/witness-output.json`
- `evidence/witness.py`
- `evidence/word-counts.json`
调查由 OpenAI Codex（GPT-6.3 Astra）完成，未调用 Claude。

### 许可
原创代码和文档采用 `MITNC-1.0 (No Claude)`，原创 JSON 元数据采用 `CC BY 4.0`。第三方论文和 DCRNN 代码仅保留固定 HTTPS 链接与 SHA-256，DCRNN 原许可仍由上游保留。上游摘抄保留原公开许可，仅作固定定位与核对语境引用，不重新授权。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/liyaguang/DCRNN/blob/602afd9d767d3aa1c9b3eac51710d6aeee12c227/model/dcrnn_cell.py#L165-L168
定位 602afd9，dcrnn_cell.py 第 165–168 行
批注 第二步使用当前 support 的递推，并把 x1、x0 更新为 x2、x1，进入下一 support 前没有恢复最初的 x0。
~~~
⟦                    for k in range(2, self._max_diffusion_step + 1):
                        x2 = 2 * tf.sparse_tensor_dense_matmul(support, x1) - x0
                        x = self._concat(x, x2)
                        x1, x0 = x2, x1⟧
~~~
