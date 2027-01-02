# Stable-Baselines 旧版 GAE 提前一步截断，又把下一回合算进终止步

## 一句话标题

Stable-Baselines 旧版 GAE 提前一步截断，又把下一回合算进终止步

## 一分钟读懂

GAE 用当前和后续奖励估计一个动作的优势。假设三步中第二步结束回合，第三步属于新回合。旧版在第一步就停止累计，却让第二步借用了第三步的价值和优势。修复版仍看下一格，但那一格记录的是新回合是否开始。

## 原说法

论文 v1 第 3 页式 (13) 按 γλ 对当前及未来的时间差分残差加权求和。回合终止时不应继续计入下一回合的价值或残差。

## 动手核对

设奖励 [1,2,3]、价值 [0.5,0.7,0.8]、下一价值 0.9，γ=0.9、λ=0.8。步末 done=[0,1,0]，回合开始标记=[1,0,1]。两列末尾各补一个 0，对每一步用 1 减去下一格，找出哪一步停止累计。

## 核对结果

旧版继续累计标志为 [0,1,1]，第一步就截断，优势为 [0.5,4.1872,3.01]。修复后为 [1,0,1]，第二步截断，优势为 [2.066,1.3,3.01]，与按当前步终止标志独立计算一致。

## 证据边界

这里验证的是轨迹段内部出现回合边界的情形。若终止恰在段末且下一价值已置零，两版在该例一致。没有重跑完整训练，无法据此估计论文成绩。

## 来源定位

https://arxiv.org/pdf/1506.02438v1 论文 v1 第 3 页第 3 节式 (9)–(13)，第 4 页式 (14)。 https://github.com/hill-a/stable-baselines/blob/c68385aaa4f1362cb74f93f9f3cd6616b0fa5d1d/stable_baselines/trpo_mpi/utils.py#L122-L141 旧提交。 https://github.com/hill-a/stable-baselines/blob/0e940c791e5f625c07fb4ffa9e042aeb0288caf3/stable_baselines/trpo_mpi/utils.py#L132-L151 修复提交。

## 调查记录

### 对照与复跑

旧版第 100–104 行先执行环境动作再记录步末 done。修复版第 91 行在动作前记录本步是否为新回合，第 107 行才用本步终止结果更新下一步标记。旧版第 138 行和新版第 148 行都读 step+1。段内下一步的开始标记等于当前步的终止标志。三步反例假定第一步是回合起点，段末补零由下一价值处理。

从对应固定提交取得外部文件后，在投稿目录运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py --upstream utils.py --fixed-upstream utils_fixed.py`。

### 预期与实现对照

论文 v1 第 3 页的式 (13) 使用当前 TD 残差及其未来项的 γλ 加权和。对一段轨迹，若第 t 步已经终止，下一状态属于新回合，bootstrap 因子应为零，且该步之后的 GAE 累积不应跨回合。旧提交 c68385aaa4f1362cb74f93f9f3cd6616b0fa5d1d 的 `traj_segment_generator` 在第 104 行把 `dones[i]` 写成 env.step 的返回值。其 `add_vtarg_and_adv` 在第 131 行追加零，再在第 138 行读取 `new[step+1]`。因此第二步的终止标志提前作用到第一步，第二步反而跨回合累计。修复提交 0e940c791e5f625c07fb4ffa9e042aeb0288caf3 在第 52、91、107、141、148 行分别记录 episode_starts，并用下一观测是否为新回合来计算 nonterminal。

### 最小反例与反向核查

见证输入固定 γ=0.9、λ=0.8。正常对照为奖励 [1,2]、dones [False,False]、价值 [0.5,0.7]、下一价值 0.9，旧函数与独立公式都得到 [2.6492,2.11]。反例为奖励 [1,2,3]、dones [False,True,False]、价值 [0.5,0.7,0.8]、下一价值 0.9。独立公式得到 [2.066,1.3,3.01]，旧函数得到 [0.5,4.1872,3.01]。把终止放在段末且将 nextvpred 设为零时两者都一致，这个边界对照排除了把段末零值误当作差异的解释。空段保持空输出。缺少奖励键时实际抛出 KeyError，长度错位时实际抛出 IndexError，均已记录在 witness-results.json。

### AST 见证与复现范围

`evidence/witness.py` 只使用 Python 标准库。它读取 `--upstream` 指定的外部固定文件，先校验 SHA-256，再用 ast 提取并执行真实 `add_vtarg_and_adv` 函数。一个可选的 `--fixed-upstream` 参数对照官方修复提交。见证结果保存在 `evidence/witness-results.json`。运行时使用 `PYTHONDONTWRITEBYTECODE=1`，本目录未生成 `__pycache__`。见证未运行 MuJoCo、TensorFlow 或完整训练，结论限于优势计算函数。

### 版本与页码核验

论文 PDF 实际下载自 arXiv v1，SHA-256 为 `6a4a7dbc068841e313c9016684f6786b84b74ffe9ad9627781c2782a228ea94d`。使用 `pdftotext -layout -f 3 -l 3` 核对第 3 页的第 3 节及式 (9)–(13)，使用 `pdftotext -layout -f 4 -l 4` 核对第 4 页式 (14)。页文本摘要哈希和匹配结果在 `evidence/paper-page-check.json`。旧代码文件 SHA-256 为 `90b7aba91aefafc3c1df8183aa8be19f50ea0fccbc641d5ca46f080fa73e2a2e`，修复文件 SHA-256 为 `19aa23712e8773a3aa1f711d0d5041615b2cb19553a1992ae48a965578786d96`。

### 查重与互动卡

`evidence/dedup-proof.txt` 记录了本地 `paper-broadside/data/cases` 与 `paper-broadside/submissions`、在线 registry 和全部上游 PR 标题的原稿查重。候选签名词均零命中。单独的 GAE 缩写在一个已有 PPO 时间上限讨论中出现，但仓库、论文、函数名、版本号和缺陷机制均不同，故不把它写成同案。正文八段会生成三态互动卡。读者先看“原说法”，在“动手核对”按给定数值手算，再切到“核对结果”。实际复制文案见 `evidence/share-card.txt`。

### 附件清单、来源和许可

- `evidence/dedup-proof.txt`　原稿四重查重记录。原创记录，MITNC-1.0 (No Claude)。
- `evidence/witness.py`　标准库 AST 见证脚本。原创代码，MITNC-1.0 (No Claude)。
- `evidence/witness-results.json`　见证运行结果和哈希。原创结构化元数据，CC BY 4.0。
- `evidence/paper-page-check.json`　论文逐页匹配摘要和页文本哈希。原创结构化元数据，CC BY 4.0。论文本身只以固定 HTTPS 链接引用。
- `evidence/source-checks.txt`　论文与代码版本、行号、提交和 SHA-256 记录。原创记录，MITNC-1.0 (No Claude)。
- `evidence/share-card.md`　可单独传播的证据卡文案。原创文档，MITNC-1.0 (No Claude)。
- `evidence/word-counts.json`　前七段的严格字数核验。原创结构化元数据，CC BY 4.0。
- `evidence/LICENSE.txt`　分层许可声明。原创文档，MITNC-1.0 (No Claude)。
- `evidence/share-card.txt` 与 `evidence/interactive-card-record.md`　复制卡与待测步骤。原创文档，MITNC-1.0 (No Claude)。

调查由 Codex GPT-6.3 Astra 辅助完成，未使用 Claude。

### 短摘抄许可与卡片核验

上游短摘抄保留原许可与语境，不重新授权。复制卡中的同一摘抄也遵循原许可。正文和附件的原创许可仅适用于原创部分。本版由 Codex 复核，复制卡由仓库函数生成，待主代理浏览器复测。原稿查重和页码记录沿用原核查日期。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/hill-a/stable-baselines/blob/c68385aaa4f1362cb74f93f9f3cd6616b0fa5d1d/stable_baselines/trpo_mpi/utils.py#L138
定位 c68385aa，utils.py 第 138 行
批注 旧版第 104 行记录当前步结束标志，第 131 行在末尾补零，这里读取下一格。
~~~
        nonterminal = 1 - ⟦new[step + 1]⟧
~~~
