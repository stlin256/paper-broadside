# 投稿类型 · https://arxiv.org/abs/2407.04811v6

## 一句话标题

CleanRL 旧版 PQN 在采样片段内部终止时多算后续回报

## 一分钟读懂

强化学习训练把连续几步组成一个采样片段。若某一步结束一局，该步的学习目标应只剩即时奖励。在片段内部结束、奖励为 10 的示例中，旧版 PQN 还带入下一局的回报，算出 81.28，修复版为 10。若恰好在片段末步结束，两版都得到 10。这里只复算了目标值，未重训。

## 原说法

论文第 7 页第 4 节给出 λ 回报递推，回合终止时目标应等于即时奖励。两版代码第 211 行单独处理片段末步，第 215 行开始处理片段内部的递推。

## 动手核对

令奖励为 10、下一状态估值为 5、折扣为 0.9、λ 为 0.8。片段内部取下一步回报 99，在第 215 行分别代入终止掩码 0 和继续掩码 1。再用第 211 行重算末步，两种掩码各试一次。

## 核对结果

片段内部终止时旧版得 81.28，多出 0.9×0.8×99 = 71.28，修复版得 10。片段末步终止时两版均为 10，残差为 0。若未终止，内部两版均为 82.18，末步两版均为 14.5。

## 证据边界

差异只出现在片段内部回合终止、后续回报项非零的递推中。未运行环境或完整训练，无法从这个反例推断论文表格、梯度或排名变化。

## 来源定位

https://arxiv.org/pdf/2407.04811v6，Section 4，第 7 页；https://github.com/vwxyzjn/cleanrl/pull/494，PR #494 与合并差异；缺陷 commit b09dec92646e973c8eccf9ffc92675e8ac72312c 的 cleanrl/pqn.py:208-217，修复 commit 1ed80620842b4cdeb1edc07e12825dff18091da9 的同文件:208-218。

## 调查记录

### 补充对照

第 208 行按是否为采样片段末步分支。末步第 211 行只使用下一状态估值，终止掩码为 0 时该项消失。内部第 215–217 行还读取后续回报，旧版只有估值项乘掩码。见证分别提取两个分支的右侧表达式，末步用长度为 1 的回报列表，避免借用片段之外的数据。

### 固定版本与原件

- 论文固定为 arXiv 2407.04811v6。PDF SHA-256 为 `446e93cf5fae9cd7e1e0d00d2a1d5e6e49dd81314237e35e72c843df01a71a3f`。第 7 页 Section 4 的递推式写明，非终止时混合后续 λ-return 与下一状态 Q 值，终止时 `R_t^λ=r_t`。
- 上游仓库为 `vwxyzjn/cleanrl`。缺陷版本固定在 commit `b09dec92646e973c8eccf9ffc92675e8ac72312c`，`cleanrl/pqn.py:208-217`，SHA-256 为 `6120a820c7b7abb0ec76da6c133f8526f05af1c5886dadffec25d377009430c4`。修复版本为合并 commit `1ed80620842b4cdeb1edc07e12825dff18091da9`，对应 `cleanrl/pqn.py:208-218`，SHA-256 为 `416b68cc1d1ab7b691618eecf9763020e56e5918182d1687ecede0f0a050332d`。
- PR 标题逐字为 `Fix: PQN needs to mask the return computation if next state is done`，已于 2025-02-19 合并。修复补丁将 `nextnonterminal` 从仅乘 `next_value` 改为乘在整个 λ-return 递推项外。

### 最小见证

`evidence/witness.py` 只导入 Python 标准库。脚本在两个版本的 AST 中分别找到末步赋值和唯一包含 `args.q_lambda` 与 `nextnonterminal` 的 `returns[t]` 赋值，使用 `compile` 和 `eval` 执行真实 RHS，没有导入 PyTorch、Gymnasium 或 JAX。片段内部的测试输入为 `reward=10`、`old_return=99`、`next_value=5`、`gamma=0.9`、`lambda=0.8`。`nextnonterminal=0` 时，缺陷版输出 `81.28`，修复版输出 `10.0`。`nextnonterminal=1` 时，两版均输出 `82.18`。原始输出见 [`evidence/witness-output.json`](evidence/witness-output.json)。

### 查重与链接核对

[`evidence/dedup-proof.txt`](evidence/dedup-proof.txt) 记录了本地 submissions、本地 data/cases、在线 registry.json 与 GitHub 全量 PR 的四重零命中结果。在线 registry 返回 HTTP 200，GitHub 全量扫描 412 条 PR，题名、论文名、算法名与短 slug 均无命中。所有引用链接的 HTTP 状态均记录在 [`evidence/url-status.txt`](evidence/url-status.txt)。

### 未做项与预览边界

未安装或运行 PyTorch、Gymnasium、完整环境及训练，因此没有把数值结果外推到论文表格或排名。本版分享卡由站点函数生成。

### 附件清单

- [`evidence/dedup-proof.txt`](evidence/dedup-proof.txt)　四重实时查重的命令摘要与零命中结果。原创记录，MITNC-1.0（No Claude）。
- [`evidence/source-notes.txt`](evidence/source-notes.txt)　论文、源码、PR 的版本、行号、页码与 SHA-256 定位。原创记录，MITNC-1.0（No Claude）。
- [`evidence/url-status.txt`](evidence/url-status.txt)　引用链接 HTTP 状态核对。原创记录，MITNC-1.0（No Claude）。
- [`evidence/witness.py`](evidence/witness.py)　标准库 AST 见证脚本。原创代码，MITNC-1.0（No Claude）。
- [`evidence/witness-output.json`](evidence/witness-output.json)　见证脚本原始输出。原创数据，CC BY 4.0。
- [`evidence/share-card.txt`](evidence/share-card.txt)　站点函数生成的分享卡原文。其中原创部分按 MITNC-1.0（No Claude）。
- [`evidence/interactive-card-record.md`](evidence/interactive-card-record.md)　分享卡校验与互动复测状态。原创记录，MITNC-1.0（No Claude）。

### 调查声明

本包仅使用当前 Codex（GPT-6.3 Astra）完成检索、版本核对、AST 见证与文案整理，未调用 Claude。第三方论文与源码全文不随包复制，通过固定 HTTPS 链接、行页定位与 SHA-256 校验引用（`evidence/witness.py` 在线拉取并核验两版源码 SHA-256 后直跑 AST）。结论限于采样片段内部终止边界的代码公式失配，不涉及作者动机或论文诚信判断。

### 摘抄许可与人工核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅用于定位和核查，不重新授权。本版正文、摘抄、全部 7 份附件、互动步骤及分享卡的本人核对范围和利益关系声明均待投稿人确认。浏览器三步切换与复制回读待主代理复测。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/vwxyzjn/cleanrl/blob/b09dec92646e973c8eccf9ffc92675e8ac72312c/cleanrl/pqn.py#L215-L217
定位 b09dec92，pqn.py 第 215–217 行
批注 片段内部递推中，终止掩码只乘到下一状态估值，未乘到后续回报。
~~~
                    returns[t] = rewards[t] + args.gamma * (
                        ⟦args.q_lambda * returns[t + 1]⟧ + (1 - args.q_lambda) * next_value * nextnonterminal
                    )
~~~
