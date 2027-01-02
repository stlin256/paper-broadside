# SparseGPT 的非结构化阈值会多剪一个权重

## 一句话标题

SparseGPT 非结构化阈值会多剪一个权重

## 一分钟读懂

固定提交先按分数排序取第 k 个，再用“≤”建掩码。标准库见证输入四个不同分数：0%、50%、75% 得 1、3、4 个零，100% 越界。输入换成 `[4,1,2,3]` 后，50% 输出 `[4,0,0,0]`、损失 7，布尔索引修复后实测一致。N:M 2:4 得 2 个零。0% 只测直接调用边界，`opt.py` 和 `bloom.py` 在稀疏率与 `prunen` 都为 0 时跳过剪枝。

## 原说法

论文 v2 第 6 页 §3.2 和 Algorithm 1 说每个自适应块按 p% 稀疏率选掩码，README 的固定提交示例用 `--sparsity .5` 表示 50% 非结构化剪枝。

## 动手核对

取四个互异权重 `[4,1,2,3]` 和单位 Hessian，先平方得分数 `[16,1,4,9]` 并升序排成 `[1,4,9,16]`。50% 目标按零基下标 `int(4*0.5)=2` 取第 3 项 9 作阈值，数出 `≤9` 共 3 项（对应 `[4,0,0,0]`、损失 7）。再用见证脚本复跑 `[1,2,3,4]` 的 0、0.5、0.75、1.0 与 2:4 对照。

## 核对结果

纯标准库张量替身（未运行真实 PyTorch）实测：`[1,2,3,4]` 在 0%、50%、75% 得 1、3、4 个零，50% 损失 7，100% 越界；`[4,1,2,3]` 50% 得掩码 `[False,True,True,True]`、输出 `[4,0,0,0]`、损失 7。2:4 正好 2 个零。

## 证据边界

本复算基于纯标准库张量替身，未运行真实 PyTorch、完整模型或重测表 1 成绩；0% 仅测直接调用边界（`opt.py` 与 `bloom.py` 默认跳过）。这证明小输入路径无法保证目标稀疏率，不能据此推断论文 perplexity 或排名必然改变。

## 来源定位

论文 https://arxiv.org/pdf/2301.00774v2 第 5 页式（7）、第 6 页 §3.2/Algorithm 1。固定代码 https://github.com/IST-DASLab/SparseGPT/blob/54c84435482f68967d796a894bb4e11d1f2c21f2/sparsegpt.py 第 66–68、92–98、100、106–108 行；`opt.py` 第 302–304 行、`bloom.py` 第 268–270 行在 0% 且 `prunen=0` 时跳过。README 第 30–34 行及哈希见 evidence/sources.json。

## 调查记录

### 论文与代码版本

- 论文固定为 arXiv:2301.00774v2，PDF 下载后 SHA-256 为 `f0c5659c59ef5982e91f6e31171b84be319f3dfff8d39725c246c679be3246df`。真实 PDF 共 14 页，本文使用第 5、6、8 页，不以 OCR 或猜测页码代替。
- 官方仓库固定提交 `54c84435482f68967d796a894bb4e11d1f2c21f2`，文件 `sparsegpt.py` SHA-256 为 `cca2ec0a006f963bc7750ebec8e2320aa2728fb242924cc3f2d5d23fb98530a7`。GitHub blob、commit、论文 PDF 和 abs 页均实测 HTTP 200，详见 [evidence/sources.json](evidence/sources.json)。

### 主张与代码路径

论文第 6 页 §3.2 写明每个自适应块选择 p% 稀疏率，Algorithm 1 同页将掩码定义为保留 `(1-p)%` 权重。第 5 页式（7）把不在掩码中的权重压成 0。固定代码第 92–98 行在 `prunen == 0` 且 `mask is None` 时计算 `tmp`，执行 `sorted(tmp)[int(tmp.numel()*sparsity)]` 的等价索引，再以 `tmp <= thresh` 置零。第 100、106–108 行是独立的 N:M 掩码路径；见证也启用无操作量化器，确认 `hasattr(self, "quantizer")` 分支不会改变这个计数差异。

对四个互不相同的分数，目标删除数应为 `floor(4*p)`，并在 p=1.0 时删除 4 个。实现的下标从 0 开始，且阈值比较包含第 k 个元素，因此 p=0、0.5、0.75 分别至少包含 1、3、4 个元素。p=1.0 访问排序数组的第 4 项，越界。这个推导只依赖分数无并列，见证输入满足该条件。

### 实际见证

[evidence/verify_sparsegpt_mask.py](evidence/verify_sparsegpt_mask.py) 只导入 Python 标准库。它接收 `--upstream <UPSTREAM_ROOT>/sparsegpt.py`，先校验固定 SHA-256，再以 AST 提取并动态执行上游 `SparseGPT` 类的真实 `fasterprune` 方法。其小型张量替身只实现这次四列输入所需的运算，没有复制上游函数源码。比较运算现在显式返回布尔张量，布尔索引切片保留布尔类型，并在调用前断言工作副本不会改写源权重。运行目录、参数和原样标准输出见 [evidence/run-output.txt](evidence/run-output.txt)。

| 分支 | 输入 | 实测零数 | 预期零数 | 结论 |
| --- | --- | ---: | ---: | --- |
| 非结构化 | `sparsity=0.0` | 1/4 | 0/4 | 多剪（直接调用边界） |
| 非结构化 | `sparsity=0.5` | 3/4 | 2/4 | 多剪，损失 7 |
| 非结构化 | `sparsity=0.75` | 4/4 | 3/4 | 多剪 |
| N:M | `prunen=2, prunem=4` | 2/4 | 2/4 | 对照正常 |
| 非结构化 | `sparsity=1.0` | IndexError | 4/4 | 越界 |

### 反向核查与替代解释

- N:M 分支不走第 96–98 行，实测恰好 2:4；无操作量化器分支仍为 3/4，排除了张量替身把所有分支都错误置零的解释。
- `mask is not None` 是固定函数内不可达的局部分支，因为 `mask` 只初始化为 `None`，没有再次赋值。
- 四个分数严格递增且无并列，排除了并列阈值造成多剪的解释。
- 单位 Hessian 只让 OBS 分数乘同一常数，不改变排序。将 Hessian 对角线改为其他正数仍可得到同样的计数差异。
- `opt.py` 和 `bloom.py` 的默认调用在 0% 且 `prunen=0` 时跳过剪枝，见证中的 0% 只验证直接调用 `fasterprune` 的边界。没有在完整 OPT/BLOOM 检查点上统计每层超额稀疏率，也没有重跑论文的 perplexity 或零样本表，因此不报告主表变化。

### 查重、许可与 AI 参与

四个查重入口均零命中，命令和原样空输出见 [evidence/dedup-proof.txt](evidence/dedup-proof.txt)。避免名单也在该文件中列明。本目录原创代码和文档采用 MITNC-1.0 (No Claude)，原创结构化数据采用 CC BY 4.0，第三方材料仅固定链接与哈希，完整拆分见 [evidence/LICENSE.txt](evidence/LICENSE.txt) 和 [evidence/sources.json](evidence/sources.json)。本调查使用 OpenAI Codex（GPT-6.3 Astra），未使用 Claude；交互式证据卡已在本地 Astro `/contribute/` 页面实测三步切换与复制回读。与论文及评测项目的利益关系、本人最终公开确认未代填，需由投稿人本人填写；本次仅记录附件来源、许可边界和脱敏检查结果。

### 附件清单

- [evidence/verify_sparsegpt_mask.py](evidence/verify_sparsegpt_mask.py)：标准库见证脚本，读取外部固定提交并执行真实逻辑。MITNC-1.0 (No Claude)。
- [evidence/run-output.txt](evidence/run-output.txt)：见证命令和原样输出。MITNC-1.0 (No Claude)。
- [evidence/results.json](evidence/results.json)：输入、分支、实测输出与预期计数。CC BY 4.0。
- [evidence/sources.json](evidence/sources.json)：论文、代码、版本、页码、行号、HTTP 状态和哈希。CC BY 4.0。
- [evidence/dedup-proof.txt](evidence/dedup-proof.txt)：四重查重命令与原样空输出。MITNC-1.0 (No Claude)。
- [evidence/word-counts.json](evidence/word-counts.json)：七项必填区的 Python `len(body.strip())` 计数。CC BY 4.0。
- [evidence/LICENSE.txt](evidence/LICENSE.txt)：原创代码/文档、原创数据/结构化元数据和第三方材料的许可拆分。MITNC-1.0 (No Claude)。
- [evidence/share-card.txt](evidence/share-card.txt)：本地 Astro `/contribute/` 导出的带名称原始复制文本（遮蔽名称仅用于另行回读）。MITNC-1.0 (No Claude)。
- [evidence/interactive-card-record.md](evidence/interactive-card-record.md)：本地 Astro `/contribute/` 三步互动与复制实测记录。MITNC-1.0 (No Claude)。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/IST-DASLab/SparseGPT/blob/54c84435482f68967d796a894bb4e11d1f2c21f2/sparsegpt.py#L97-L98
定位 54c84435，sparsegpt.py 第 97–98 行
批注 四个互异分数按 50% 取下标 2，即第 3 小。等于阈值的也入选，限这里的非结构化分支。
~~~
thresh = torch.sort(tmp.flatten())[0][int(tmp.numel() * sparsity)]
mask1 = ⟦tmp <= thresh⟧
~~~
