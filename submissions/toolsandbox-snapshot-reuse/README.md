## 一句话标题

ToolSandbox 允许两个有先后关系的里程碑共用同一快照

## 一分钟读懂

ToolSandbox 通过对话快照判断任务进行到了哪一步。假设第二步依赖第一步，只有一张快照，两步对它的相似度都是 1。搜索器仍能把这张快照分给两步，因为它下次搜索时还会考虑刚用过的位置。

## 原说法

论文正文第 5 页说里程碑按时间依赖形成 DAG，并在所有轨迹映射中取最高平均相似度。附录 A.6 第 14 页给出同一形式化口径。官方 `compute_mapping_and_similarity` 文档（L1173）写明 1:1 映射，`_dfs`（L1086）注释下一索引须更大。

## 动手核对

给节点 0 和 1 连一条 0→1 的边，只提供快照 0，两项相似度都设为 1。先尝试重复使用上一次的位置，再要求后续位置严格增大。若可用位置换成 5 和 6，首次分配应从哪里开始？

## 核对结果

原函数两次都选 0，相似度之和为 2，平均为 1。严格递增对照在单快照时无法配全，两张快照时依次选 5 和 6。如果第一次也把下界加一，连可用的 5 都会被跳过。

## 证据边界

同一轮对话可能同时满足多项要求。若允许并存，非严格顺序就有合理解释，但与第 1086、1173 行的严格递增和一一映射说明不符。对照仅改搜索下界，未重算公开场景成绩。

## 来源定位

论文 https://arxiv.org/abs/2408.04682v1，正文 p.5 与附录 A.6 p.14，PDF SHA-256 见 `evidence/pdf-proof.txt`。代码 https://github.com/apple-aiml-research/ToolSandbox/tree/c8571d7854316d2e1c5f288e59fe1e34e53f6dd1，固定文件与行号见 `evidence/source-proof.txt`。

## 调查记录

### 核查对象
- 论文：*ToolSandbox: A Stateful, Conversational, Interactive Evaluation Benchmark for LLM Tool Use Capabilities*，arXiv:2408.04682v1。
- 上游固定提交：`apple-aiml-research/ToolSandbox@c8571d7854316d2e1c5f288e59fe1e34e53f6dd1`。
- 关注函数：`tool_sandbox/common/evaluation.py` 的 `MilestoneMatcher._dfs`，源码行 1056–1163，关键候选范围调用在 1106 行。

### 静态推断
论文 p.5 将里程碑描述为具有时间依赖的 DAG，并要求映射后的里程碑序列保持拓扑顺序。附录 A.6 p.14 的目标是从轨迹快照中寻找最高平均相似度。代码方法的搜索状态保存最近一次分配的快照索引，下一层倒序枚举时仍包含该索引，因而没有强制严格递增，也没有阻止已用索引再次分配。`compute_mapping_and_similarity` 文档（L1173）写明里程碑与快照是 1:1 映射，`_dfs`（L1086）注释要求下一索引更大，因此这是实现与自身契约的直接失配。

### 最小见证
`evidence/witness.py` 只使用 Python 标准库。它从固定 raw URL 下载源码，校验 SHA-256，解析 AST，先编译真实 `_dfs` 方法，并以最小有向图和替身相似度对象运行。输入是两个有先后依赖的里程碑、一个可用快照、每项相似度 1。原始输出保存在 `evidence/witness-output.txt`，显示两个里程碑都映射到索引 0，分数和为 2.0，`strict_one_to_one_satisfied` 为假。

### 对照与影响
在一一映射约束下，一个快照不能承载两个节点，因此该输入不应得到两个满分占位。见证只证明搜索允许相同索引，未重跑模型。若场景存在两个必须按先后发生但最终数据库状态相同的里程碑，同一快照可能同时满足两项检查，造成分数偏高。真实受影响数量需要对公开场景逐项执行完整依赖环境后再报告。

### 查重与原件
四重查重记录在 `evidence/dedup-proof.txt`，本地 cases/submissions、在线 registry 根路径、GitHub 全量 PR 标题正文均为零命中。PDF 哈希和页码核对在 `evidence/pdf-proof.txt`，固定源码哈希和行号在 `evidence/source-proof.txt`，固定链接状态在 `evidence/link-check.txt`。

### 许可与披露
原创代码与文档按 MITNC-1.0 提供，原创数据按 CC BY 4.0 提供。AI 辅助限于当前 Codex（GPT-6.3 Astra），未调用 Claude。

### 附件清单
- [`evidence/witness.py`](evidence/witness.py)　标准库 AST 见证脚本，下载并执行固定提交的真实 `_dfs`。
- [`evidence/witness-output.txt`](evidence/witness-output.txt)　见证原始 JSON 输出。
- [`evidence/source-proof.txt`](evidence/source-proof.txt)　固定提交、文件哈希、行号和核对方法。
- [`evidence/pdf-proof.txt`](evidence/pdf-proof.txt)　固定 PDF 版本、哈希、页码和核对命令。
- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)　四重查重结果。
- [`evidence/link-check.txt`](evidence/link-check.txt)　交付中使用的公开链接 HTTP 状态。
- [`evidence/share-card.txt`](evidence/share-card.txt)　本版复制证据卡原文。
- [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md)　本版复制卡生成记录。

### 对照与复跑

若要求严格递增，第 1087–1091 行的空映射应保留最小可用索引，已有映射时才把下界改为上次索引加一。见证另在内存中仅修改第 1106 行区间下界，分别验证条件递增与无条件递增。这两组是本地假设。只有快照 5、只有一个节点时，原函数和条件递增都能选 5，无条件递增则无解。节点有先后依赖且可用位置为 5、6 时，条件递增能配全。这里的 2 是内部相似度之和，不能当成对外报告的平均分。

在投稿目录运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py`。默认联网读取固定源码，校验 SHA-256 后在内存中执行选定部分。标准输出与所附见证结果逐字节比对。

### 摘抄许可与核对范围

上游短摘抄及复制卡中的同一引文保留原许可与语境，不重新授权。未附完整源码或论文。原稿查重记录只对应当时的检索范围。本轮由 Codex（GPT-6.3 Astra）辅助核对、修订和复跑，复制卡由站点函数生成，待主代理浏览器复测。正文、摘抄、全部附件、互动、分享卡和利益关系须由投稿人本人确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/apple-aiml-research/ToolSandbox/blob/c8571d7854316d2e1c5f288e59fe1e34e53f6dd1/tool_sandbox/common/evaluation.py#L1105-L1107
定位 c8571d78，evaluation.py 第 1105–1107 行
批注 倒序枚举仍包括区间下界。已有映射时，下界等于上次分配的索引。
~~~
            for current_snapshot_index in reversed(
                range(⟦last_assigned_snapshot_index⟧, max_snapshot_index + 1)
            ):
~~~
