# 新主张 · https://arxiv.org/abs/2304.08485v2

## 一句话标题

LLaVA 四个 VQA 入口分片会漏掉尾片并崩溃

## 一分钟读懂

LLaVA 的四个 VQA 入口把题目分给 n 个 worker。5 题/4 worker 时旧函数只建 3 片，第 4 个 worker 取片抛 `IndexError`；6 题/4 worker 仍只有 3 片，7 题/4 worker 才有 4 片，空题集还因步长为 0 抛 `ValueError`。上游 PR #1935 按 n 次显式生成切片。我用标准库 AST 从两个固定提交抽出原函数，四入口均复现边界，修正版保留可索引空尾片。未运行模型。

## 原说法

论文第 5 节把 LLaVA 的多模态聊天和 ScienceQA 作为主要实验，并报告 LLaVA-Bench 与 ScienceQA 结果。仓库四个 VQA 脚本的注释称 `split_list` 将列表分成 n 个近等大小片段，随后 `get_chunk` 直接返回第 k 个片段。

## 动手核对

取 5、6、7 个编号并请求 4 个 worker，分别让第 3 个 worker 调用 `get_chunk`；再取空列表和 3 个 worker，记录片数与异常。对照 2/8 和 13/1。确认修复后 5/4 得 4 片、0/3 得 3 片。

## 核对结果

旧版四入口的 5/4 与 6/4 都只建 3 片，第 3 个 worker 越界；7/4 建 4 片且第 3 片可取。修复版 5/4 返回 `[2,2,1,0]`，即 4 片，0/3 返回 3 个空片；2/8 也能取第 7 片，13/1 两版均正常。

## 证据边界

这证明固定代码的分片边界缺陷及上游修复，不证明历史运行一定使用了这些 worker，也不估计论文分数变化。题数不少于 worker 数仍可能只生成较少非空片，实际影响需按命令和日志核对。

## 来源定位

论文为 [Visual Instruction Tuning，arXiv:2304.08485v2](https://arxiv.org/abs/2304.08485v2)，PDF 第 5、7、8 页定位实验、LLaVA-Bench、ScienceQA。旧代码见 [model_vqa.py#L18-L26](https://github.com/haotian-liu/LLaVA/blob/c121f0432da27facab705978f83c4ada465e46fd/llava/eval/model_vqa.py#L18-L26)，其余入口同构。修复见 [PR #1935](https://github.com/haotian-liu/LLaVA/pull/1935)，head 为 `f65da796ec0a50bbd01a17218affb6e8341ace60`。

## 调查记录

### 论文与评测对象

- 固定 PDF 为 arXiv `2304.08485v2`，SHA-256 记录在 [`evidence/paper-check.txt`](evidence/paper-check.txt)。逐页使用 `pdftotext -f P -l P` 核对了印刷第 5、7、8 页。第 5 页将多模态聊天和 ScienceQA列为主要实验，第 7 页说明 LLaVA-Bench 的评测，第 8 页给出 ScienceQA 的数据划分和准确率报告。
- 本案只讨论官方评测脚本的分片健壮性，不把合理的分布式评测约定包装成论文错误，也不对模型输出做反事实重评分。

### 固定源码与调用链

- 仓库为 [`haotian-liu/LLaVA`](https://github.com/haotian-liu/LLaVA)。当前 `main` 是 `c121f0432da27facab705978f83c4ada465e46fd`。四个入口的 `eval_model` 都先读题目列表，再调用 `get_chunk(questions, args.num_chunks, args.chunk_idx)`。`get_chunk` 先执行 `split_list`，再直接索引 `chunks[k]`。
- 旧版先计算 `ceil(len(lst)/n)`，再用 `range(0, len(lst), chunk_size)`。当 `len=5,n=4` 时步长为 2，只产生三个非空列表。请求 `k=3` 必然越界。当 `len=0` 时步长为 0，`range` 直接抛异常。`len=2,n=8` 同样只产生两个列表，尾部 worker 不可达。
- PR #1935 的四处改动完全同构，将切片表达式放入 `range(n)`。这样空尾片仍保留 worker 位置，调用方无需特别分支。PR 当前仍为 open，固定修复提交和四个文件 SHA-256 见 [`evidence/source-check.txt`](evidence/source-check.txt)。

### AST 见证与结果

[`evidence/witness.py`](evidence/witness.py) 仅使用 Python 标准库。它从两个固定 raw URL 下载原件，核验 SHA-256，使用 AST 抽出未经改写的 `split_list` 与 `get_chunk`，随后对四个文件逐一执行 5/4、6/4、7/4、0/3、2/8 和 13/1 六组输入。没有安装、导入或复制第三方包，也没有在证据目录粘贴上游源码。

原始输出见 [`evidence/witness-output.txt`](evidence/witness-output.txt)。四个文件的旧版均复现 5/4、6/4 尾部越界和零步长 `ValueError`，7/4 恰好已有 4 片；修复版均保留固定数量的片段。13/1 的正常对照在两版都保持完整，说明差异集中在尾部和空输入边界。

### 四重实时查重

在 2026-12-31 UTC 运行了本地 `data/cases` 与 `submissions`、在线根路径 [`registry.json`](https://stlin256.github.io/paper-broadside/registry.json) 以及 `gh api --paginate "repos/stlin256/paper-broadside/pulls?state=all&per_page=100"`。以论文编号 `2304.08485` 和本案的独特标题、缺陷短语逐项检索，四个入口均为零命中，HTTP 200 和计数记录见 [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)。

### 证据边界与后续核对

- 本次没有重跑 GPU 推理、没有访问私人数据，也没有把修复 PR 当作已合并。影响范围仅能确定为调用尾部 worker 或空题集时的入口崩溃，实际历史批次是否触发要看其题数、worker 数和命令参数。
- 修订前版本已在本地 Astro `/contribute/` 完成三步互动切换与复制证据卡核验；本轮页面复核由主代理统一收口。
- 本调查只使用当前 Codex（GPT-6.3 Astra），没有调用 Claude。无与 LLaVA 作者团队的已知利益关系。固定修复提交为 `f65da796ec0a50bbd01a17218affb6e8341ace60`。本人核对范围覆盖正文、全部 evidence 附件、互动卡和复制后的分享卡；附件来源是本次原创记录或公开固定链接，已检查公开权限、元数据与脱敏。操作者本人仍需在批次记录绑定新投稿 SHA，并确认公开同意、利益关系及 MITNC-1.0（No Claude）/CC BY 4.0 许可，本子任务不代为勾选。

### 附件清单、许可与 AI 参与披露

| 文件 | 用途 | 来源与许可 |
| --- | --- | --- |
| [`evidence/witness.py`](evidence/witness.py) | 下载固定源码、核验 SHA-256、AST 抽取并运行原函数 | 本次原创代码，按 Paper Broadside `MITNC-1.0`（No Claude）提供 |
| [`evidence/witness-output.txt`](evidence/witness-output.txt) | witness.py 的原始标准输出 | 由上方脚本生成，按原创数据 `CC BY 4.0` 提供 |
| [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt) | 四重查重的查询词、HTTP 状态和零命中计数 | 本次原创文档，按 `MITNC-1.0`（No Claude）提供 |
| [`evidence/source-check.txt`](evidence/source-check.txt) | 固定提交、PR 状态、行号和上游文件 SHA-256 | 本次原创文档，按 `MITNC-1.0`（No Claude）提供；第三方原件保留原许可，仅以链接引用 |
| [`evidence/paper-check.txt`](evidence/paper-check.txt) | 固定 PDF SHA-256 与逐页核对记录 | 本次原创文档，按 `MITNC-1.0`（No Claude）提供；论文保留原许可 |
| [`evidence/url-check.txt`](evidence/url-check.txt) | 公开链接可达性检查 | 本次原创文档，按 `MITNC-1.0`（No Claude）提供 |
| [`evidence/share-card.txt`](evidence/share-card.txt) | 本地 Astro `/contribute/` 复制证据卡原文 | 本次原创文档，按 `MITNC-1.0`（No Claude）提供 |
| [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md) | 本地 Astro `/contribute/` 三步互动核验记录 | 本次原创文档，按 `MITNC-1.0`（No Claude）提供 |

正文只保留短小的原创描述与定位链接，没有粘贴第三方源码片段、整页 PDF 文本、题目原文或图片。上游摘抄保留原公开许可，仅作固定定位与核对语境引用，不重新授权。证据文件不含本机路径、用户名、密钥或私人信息。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/haotian-liu/LLaVA/blob/f65da796ec0a50bbd01a17218affb6e8341ace60/llava/eval/model_vqa.py#L21-L21
定位 f65da79，model_vqa.py 第 21–21 行
批注 修复版显式按 worker 数生成切片，空尾片仍占用位置，尾部 worker 可以索引。
~~~
⟦    return [lst[i * chunk_size:(i + 1) * chunk_size] for i in range(n)]⟧
~~~
