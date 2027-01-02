# APPLE 旧版在第 63、64 步超时都漏转终止

## 一句话标题

APPLE 旧版在第 63、64 步超时都漏转终止

## 一分钟读懂

APPLE 可把机器人探索到最后一步的超时记为终止。开启该选项后，旧代码先把超时标志与步数做按位与，再同上限比较。假设最后一步为 63 或 64，两次都漏转。上游已加括号修复。这里核对判断式，未重跑机器人实验。

## 原说法

论文 v3 第 4 页 Eq. (1) 把 APPLE 写成按时间步累计的 POMDP 回报，第 7 页称 CircleSquare 最多 16 步，第 9 页称 Toolbox 最多 64 步。代码配置注释的意图是把最后一次超时截断标为终止。

## 动手核对

令超时标志为真，分别让步数和上限同为 63、同为 64。把真当作 1，按位与只留下步数的最低位。再把结果与上限比较。若先判断步数是否到限，答案会怎样？

## 核对结果

旧式先得到 1 和 0，分别不等于 63 和 64。正步数上限 1 至 64 中，仅 1 步符合预期，2 至 64 共 63 例漏转。修复版 64 例均通过。

## 证据边界

配置默认关闭。这里只对布尔标志和整数步数验算，63 步是合成对照。零步仅作表达式边界，未确认环境能否到达。未据此推算论文成绩。

## 来源定位

[论文 v3 PDF](https://arxiv.org/pdf/2505.06182v3) 第 4 页 Eq. (1)、第 5 页 §3.3、第 7 页（16 步）、第 9 页（64 步）。[缺陷代码](https://github.com/TimSchneider42/apple/blob/50657e5ba4071bc2d8e8671740ac1661c83f9cc3/python/algorithm/base_algorithm.py#L496-L516) 第 496–516 行；[修复](https://github.com/TimSchneider42/apple/commit/37e5d70abb3759e8bd9eba7381a733f89c5b4c97)。哈希见 [锁定记录](evidence/source-lock.json)。

## 调查记录

### 固定版本与静态定位

- 论文固定为 arXiv `2505.06182v3`，2025-09-30 修订版。实际下载 PDF 共 20 页，SHA-256 和逐页 `pdftotext -f P -l P` 记录在 [evidence/paper-page-checks.txt](evidence/paper-page-checks.txt)。
- 上游缺陷固定为 `TimSchneider42/apple` 提交 `50657e5ba4071bc2d8e8671740ac1661c83f9cc3`。文件 SHA-256 为 `3fc0e300e84c66b1906632614fef96ec8491b65894a049146d14d6fbf2a0d749`。第 509–511 行赋值右侧（第 510 行）的 AST 根节点是 `Compare`，左侧是 `BitAnd(ret.truncated, new_step_count)`，比较对象是 `self.max_episode_steps`。
- 同一提交的配置注释和默认值在 [config/algorithm/base.yaml](https://github.com/TimSchneider42/apple/blob/50657e5ba4071bc2d8e8671740ac1661c83f9cc3/config/algorithm/base.yaml#L91-L92) 第 91–92 行，明确写着最终超时截断可解释为终止，但默认值为 `false`。该配置文件 SHA-256 也记在锁定记录中。
- 上游随后在 `37e5d70abb3759e8bd9eba7381a733f89c5b4c97` 修复为 `ret.truncated & (new_step_count == self.max_episode_steps)`。修复文件 SHA-256 为 `f7a5b425dd0711f3ac87f50e1e7e4606009b877600a4661e3aa85d5f2e3291f8`。

### 可执行见证与结果

[evidence/witness.py](evidence/witness.py) 只用 Python 标准库。它读取命令行传入的外部文件，先校验 SHA-256，再用 `ast` 找到真实赋值表达式并执行。见证覆盖正常对照、最终超时反例、非最终截断、无截断、模拟先前回合结束后计数归零、1 步边界、0 步边界和类型异常。实跑结果在 [evidence/witness-output.json](evidence/witness-output.json)，命令回显在 [evidence/witness-run.txt](evidence/witness-run.txt)。没有收录完整上游源文件，也没有导入 JAX、Flax 或其他第三方包。

第 508 行开关开启时才执行转换。令截断为真，步数与上限相等。63 的最低位是 1，64 的最低位是 0，分别与 63、64 比较均为假。正上限 1 至 64 中，旧版只有 1 步匹配，修复版全部匹配。另将计数与上限都置为 0，旧式返回真，这只是一组表达式输入，不计入正步数统计。第 507 行还会依据上一步的结束状态处理计数，未验证真实环境能否设置零步上限。两版命令见 [复核步骤](evidence/reproduce.md)。

### 查重、附件与许可

上游短摘抄及分享卡中的对应引文保留原许可与语境，不重新授权。原创部分的许可不涵盖这些引文。本版由 Codex GPT-6.3 Astra 补充对照与摘抄，浏览器复测、本人利益关系和附件许可及脱敏确认均待完成。

四重实时查重的原样命令与零命中结果见 [evidence/dedup-proof.txt](evidence/dedup-proof.txt)，覆盖本地 cases/submissions、registry 根路径与全部上游 PR 标题。完整附件包括：`evidence/witness.py`、`evidence/witness-output.json`、`evidence/witness-run.txt`、`evidence/source-lock.json`、`evidence/paper-page-checks.txt`、`evidence/dedup-proof.txt`、`evidence/reproduce.md`、`evidence/pr-draft.md`、`evidence/word-counts.json`、`evidence/LICENSE.txt`、`evidence/share-card.txt`、`evidence/interactive-card-record.md` 与整包校验 [evidence/SHA256SUMS.txt](evidence/SHA256SUMS.txt)。本稿保留第三方固定链接、哈希和短摘抄，未收录论文 PDF 或完整源文件。原创代码与文档按 `MITNC-1.0 (No Claude)`，原创结构化 JSON 按 `CC BY 4.0`。AI 参与为 Codex GPT-6.3 Astra，未使用 Claude。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/TimSchneider42/apple/blob/50657e5ba4071bc2d8e8671740ac1661c83f9cc3/python/algorithm/base_algorithm.py#L509-L511
定位 50657e5，base_algorithm.py 第 509–511 行
批注 旧版先执行按位与，才把结果同最大步数比较。
~~~
            converted_truncation = (
                ⟦ret.truncated & new_step_count⟧ == self.max_episode_steps
            )
~~~
