# 新主张 · Graph WaveNet（arXiv:1906.00121v1）

## 一句话标题

Graph WaveNet 官方门控分支把四维节点时序送进 Conv1d

## 一分钟读懂

论文用门控时序卷积同时处理每个节点的时间序列。式(9)要求两条卷积分支逐点相乘；固定官方提交先用 Conv2d 处理形状 `[批,通道,节点,时间]`，却把门控分支写成 Conv1d。纯标准库 AST 见证在无权重输入上确认四维张量直接送入 Conv1d，按 `(N,C,L)` 契约桩校验触发异常。这里证明的是调用契约失配，未推断论文表格数值。

## 原说法

论文 PDF 第4页 §3.3 的式(9)定义 Gated TCN：两条因果卷积经激活与 sigmoid 后逐元素相乘。图3把它画成并行 TCN-a、TCN-b，再接图卷积层。

## 动手核对

取 `gwnet` 一层配置（`in_dim=2, residual_channels=4`）与 `x=(1,2,3,8)`，按第 147–175 行先取 `z=start_conv(x)`（`(1,4,3,8)`），把同一 `z` 分送 `filter_convs[0]` 与 `gate_convs[0]`，再对照 `forward(x)` 及独立 3D Conv1d / 4D Conv2d。

## 核对结果

桩严格校验输入通道后，直接传 `x` 给 `filter_convs[0]` 会报通道不匹配；改用 `z=start_conv(x)` 时，滤波分支返回 `(1,4,3,7)`，门控 `Conv1d` 与完整 `forward(x)` 均因收到四维 `z` 抛出契约桩 `RuntimeError`。独立三维 Conv1d、四维 Conv2d 对照均通过。

## 证据边界

本见证用标准库桩校验通道与维度，未实跑 PyTorch 或重训模型，不推翻论文成绩。作者在 Issue #9 注明原环境为 PyTorch 1.2.0；PyTorch 1.10.2 仍宽容转发，1.11.0 起严格校验维度，但仓库 `requirements.txt` 未锁上限（社区 Issue #14/#34/#47）。

## 来源定位

https://arxiv.org/pdf/1906.00121v1 v1 第4页 §3.3/式(9)/图3；https://github.com/nnzhan/Graph-WaveNet/blob/6b162e80c59a1d494809252eca055cff93dc66b1/model.py 第101–117、147–182行；PyTorch https://github.com/pytorch/pytorch/blob/v1.10.2/aten/src/ATen/native/Convolution.cpp#L568-L577 与 v1.11.0 #L656-L667（详见调查记录与附件）。

## 调查记录

### 查重

四路实时查重均为零命中：本地 `data/cases`、本地 `submissions`、在线 registry、全量 GitHub PR 标题与正文。精简记录见 [evidence/dedup-proof.txt](evidence/dedup-proof.txt)。

### 复核与限制

PDF 已下载、逐页 `pdftotext` 定位并删除临时文件，摘要与行号记录见 [evidence/pdf-check.txt](evidence/pdf-check.txt)。源码由 [evidence/witness.py](evidence/witness.py) 在线拉取固定提交、校验 SHA-256、AST 提取并执行，原始输出见 [evidence/witness-output.txt](evidence/witness-output.txt)。须明确区分：本见证不导入 PyTorch，其 `RuntimeError` 由标准库维度桩按 PyTorch 官方 `Conv1d` 文档的 `(N,C,L)` 契约抛出，用于确认上游 `gwnet.forward` 确实把四维张量传给了 `nn.Conv1d`；真实 PyTorch ≥1.11 运行时报错由社区在公开 Issue #34 与 #47 中另行报告。修订后的标准库桩在 `Conv2d.__call__` 与 `Conv1d.__call__` 中均显式校验输入通道数（直接以 2 通道 `x` 调 4 通道 `filter_convs[0]` 会报通道不匹配），严格沿 `model.py` 第 147–175 行先计算 `z = start_conv(x)` 得到 `(1, 4, 3, 8)`，再将同一 `z` 分别送入 `filter_convs[0]`（通过，得 `(1, 4, 3, 7)`）与 `gate_convs[0]`（触发四维 `Conv1d` 报错）。除 `gate_convs`（第 105–107 行）外，同一循环中的 `skip_convs`（第 115–117、182 行）与 `residual_convs`（第 110–112 行）同样把二维核 `(1, 1)` 传给 `nn.Conv1d` 并接收四维张量；其中本见证关闭了图卷积（`gcn_bool=False`），若启用图卷积且提供 `supports`，前向路径会绕开 `residual_convs`。PyTorch 版本分界直接对应 [v1.10.2 Convolution.cpp 第 568–577 行](https://github.com/pytorch/pytorch/blob/v1.10.2/aten/src/ATen/native/Convolution.cpp#L568-L577) 的转发逻辑与 [v1.11.0 Convolution.cpp 第 656–667 行](https://github.com/pytorch/pytorch/blob/v1.11.0/aten/src/ATen/native/Convolution.cpp#L656-L667) 新增的维数检查（本次未实跑 1.2.0、1.10.2 或 1.11.0）。

经核查仓库 `requirements.txt`（仅写未锁版本的 `torch`）与上游公开 Issue：作者（`OWNER` `nnzhan`）在 [Issue #9](https://github.com/nnzhan/Graph-WaveNet/issues/9) 说明原始环境为 PyTorch 1.2.0；社区在公开未关闭的 [Issue #14](https://github.com/nnzhan/Graph-WaveNet/issues/14)、[Issue #34](https://github.com/nnzhan/Graph-WaveNet/issues/34) 与 [Issue #47](https://github.com/nnzhan/Graph-WaveNet/issues/47) 中持续报告旧版 PyTorch ≤1.10 宽容转发该用法、而 PyTorch ≥1.11 严格校验 `Conv1d` 维度并抛出 `RuntimeError`（将 `Conv1d` 改为 `Conv2d` 可恢复运行）。因此本案证明的是官方发布代码与未锁依赖在现行 PyTorch API 契约下的确定性可复现故障，不据此质疑 2019 年论文在 PyTorch 1.2.0 下报告的实验成绩。URL 状态见 [evidence/source-checks.txt](evidence/source-checks.txt)。

已在本地 Astro `/contribute/` 页面实测生成 Markdown 草稿、互动证据卡三步切换与“复制证据卡”按钮，导出卡片见 [evidence/share-card.txt](evidence/share-card.txt)，互动记录见 [evidence/interactive-card-record.md](evidence/interactive-card-record.md)。OpenAI Codex（GPT-6.3 Astra）参与，未调用 Claude；许可按 MITNC-1.0（No Claude）/ CC BY 4.0 处理。与论文及上游项目的利益关系、本人对本版正文与全部附件的最终核对及公开同意未由本稿代填，待操作者本人确认声明。

### 附件

- [dedup-proof.txt](evidence/dedup-proof.txt) 四路查重精简结果
- [pdf-check.txt](evidence/pdf-check.txt) PDF 版本、页码与 SHA-256
- [source-checks.txt](evidence/source-checks.txt) URL HTTP 状态、提交、上游 Issue 与源码摘要
- [witness.py](evidence/witness.py) 纯 Python 标准库 AST 见证
- [witness-output.txt](evidence/witness-output.txt) 见证原始输出
- [share-card.txt](evidence/share-card.txt) Astro `/contribute/` 复制证据卡导出的纯文本卡片
- [interactive-card-record.md](evidence/interactive-card-record.md) Astro `/contribute/` 互动预览三步切换与复制验收记录

## 证据摘抄

### 原文 · 代码
来源 https://github.com/nnzhan/Graph-WaveNet/blob/6b162e80c59a1d494809252eca055cff93dc66b1/model.py#L175
定位 6b162e80，model.py 第 175 行
批注 对照第 105 行的 Conv1d 声明。这里把前面保留的四维张量送入门控层，稿件用契约桩检查维数。
~~~
gate = ⟦self.gate_convs[i](residual)⟧
~~~
