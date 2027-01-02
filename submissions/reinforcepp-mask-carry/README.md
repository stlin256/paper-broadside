# verl 旧版 REINFORCE++ 让最后的奖励传不到工具观察段之前

## 一句话标题

verl 旧版 REINFORCE++ 让最后的奖励传不到工具观察段之前

## 一分钟读懂

语言模型调用工具时，工具返回的内容会夹在两段回答之间。假设只在最后一步给 1 分，旧版 verl 倒推回报时会在工具内容处清零，前两个动作就都拿不到这 1 分。修复版跳过工具内容并保留累计值。这里比较的是白化前回报。

## 原说法

论文 v9 第 3 页式 (4) 将 token 的优势写成从当前位置累加到序列末端的回报与 KL 项，第 4 页 Algorithm 1 的等价说明取 γ=1。同仓库的多轮 GAE 测试把内部 response_mask=0 当作观察段并跨段携带状态。

## 动手核对

把奖励设为 [0,0,0,0,0,1]，掩码为 [1,1,0,0,1,1]，折扣 γ=1。倒序累加，旧版先写回报，遇到零再清空累计值。另试跳过零位并保留累计值。只取从零编号的有效位置 0、1、4、5。

## 核对结果

白化前 returns 六项依次为旧版 [0,0,0,1,1,1]、修复版 [1,1,0,0,1,1]。有效位置 0、1、4、5 上分别为 [0,0,1,1] 和 [1,1,1,1]。位置 3 暂存的 1 不代表参与优化的优势。

## 证据边界

见证只检查回报递推。实际函数还对白化后的优势乘掩码，观察位不会直接参与优化。见证用恒等替身跳过白化，无法推断最终优势数值、训练表现或空序列在真实白化时的行为。

## 来源定位

论文 https://arxiv.org/pdf/2501.03262v9 v9 第 3 页式 (4)、第 4 页 Algorithm 1。旧实现 https://github.com/verl-project/verl/blob/2781c1e405fa80871a838bfdf9495b412df19c35/verl/trainer/ppo/core_algos.py#L694-L729，修复实现 https://github.com/verl-project/verl/blob/8a1bf6d5b080173e29834aca55ee8d47549b2ea6/verl/trainer/ppo/core_algos.py#L694-L731。GAE 对照和多轮测试行号见 `evidence/source-metadata.json`。

## 调查记录

### 对照与复跑

旧版第 722 行先写 returns，第 724 行再清空跨观察位的累计值，第 726–727 行对白化得到的优势乘掩码。修复版第 725–726 行分别处理写入和传递。见证只读取第二个返回值，白化使用恒等替身。全零和空序列也只验证该替身下的控制流。

从对应固定提交取得外部文件后，在投稿目录运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py --upstream core_algos.py`。 修复版另用 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py --upstream core_algos_fixed.py --expected-sha256 0ec87b90cba24fa0aa959adff573efb2cc49434d705621cf546be231e56a8932`。

### 版本与核对

论文下载为 arXiv v9，PDF 共 16 页，SHA-256、页码和章节位置见 `evidence/source-metadata.json`。代码固定在官方仓库旧提交 `2781c1e405fa80871a838bfdf9495b412df19c35`，并以修复提交 `8a1bf6d5b080173e29834aca55ee8d47549b2ea6` 作对照。旧文件 SHA-256 为 `e5576259f2873db1ef61b04bb6f48ed1639e8d62d68d5742788ca107ed952723`，修复文件 SHA-256 为 `0ec87b90cba24fa0aa959adff573efb2cc49434d705621cf546be231e56a8932`。

### 实验与反例

`evidence/witness.py` 只导入 Python 标准库。它从 `--upstream` 指向的外部文件用 AST 提取 `compute_reinforce_plus_plus_outcome_advantage`，先校验 SHA-256，再用最小 Tensor 兼容桩执行真实函数体。测试覆盖全有效正常对照、内部观察段、γ=0.5 折扣、尾部填充、全零 mask、空序列和缺失配置异常分支。旧提交结果见 `evidence/witness-old.json`，修复提交结果见 `evidence/witness-fixed.json`，合并摘要见 `evidence/witness-results.json`。

最小反例在 γ=1 下只插入两枚零 mask 观察 token。删去观察后四个动作的返回应为 `[1,1,1,1]`。旧代码在观察前给出零，修复后恢复不变量。官方同文件 GAE 在相同内部观察段上已有跨 mask 携带状态的写法，说明同一仓库也使用内部观察掩码，未核定各训练入口的实际配置。

### 查重与附件

四重查重原样记录在 `evidence/dedup-proof.txt`，覆盖本地 `paper-broadside/data/cases` 与 `paper-broadside/data/submissions`、线上 registry、以及 `gh api --paginate` 返回的全部 385 个历史 PR 标题，均为零命中。附件清单如下。

- `evidence/witness.py`：原创标准库 AST 见证脚本，MITNC-1.0 (No Claude)。
- `evidence/witness-old.json`：旧提交实跑结果，MITNC-1.0 (No Claude)。
- `evidence/witness-fixed.json`：修复提交实跑结果，MITNC-1.0 (No Claude)。
- `evidence/witness-results.json`：原创结构化复核摘要，CC BY 4.0。
- `evidence/source-metadata.json`：原创来源、页码、行号与哈希元数据，CC BY 4.0。
- `evidence/pdf-page-check.txt`：逐页 `pdftotext` 核对记录，原创调查记录，MITNC-1.0 (No Claude)。
- `evidence/word-counts.json`：原创字数核验元数据，CC BY 4.0。
- `evidence/dedup-proof.txt`：原创查重记录，MITNC-1.0 (No Claude)。
- `evidence/LICENSE.txt`：分层许可声明，MITNC-1.0 (No Claude)。
- `evidence/share-card.txt`、`evidence/interactive-card-record.md`：复制卡与待测步骤，MITNC-1.0 (No Claude)。

上游材料沿用原许可。调查由 Codex GPT-6.3 Astra 辅助完成，未使用 Claude。

### 短摘抄许可与卡片核验

上游短摘抄保留原许可与语境，不重新授权。复制卡中的同一摘抄也遵循原许可。正文和附件的原创许可仅适用于原创部分。本版由 Codex 复核，复制卡由仓库函数生成，待主代理浏览器复测。原稿查重和页码记录沿用原核查日期。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/verl-project/verl/blob/2781c1e405fa80871a838bfdf9495b412df19c35/verl/trainer/ppo/core_algos.py#L722-L724
定位 2781c1e4，core_algos.py 第 722–724 行
批注 先写入当前位置的回报，再按掩码清零传给前一位置的累计值。第 726–727 行另行白化并屏蔽优势。
~~~
            returns[:, t] = running_return
            # Reset after EOS
            running_return = ⟦running_return * response_mask[:, t]⟧
~~~
