# TimeMixer 的 MAPE 把超过 500% 的误差置零后仍计入平均

## 一句话标题

TimeMixer 的 MAPE 把超过 500% 的误差置零后仍计入平均

## 一分钟读懂

假设两个时点的真值都是 1，预测分别为 2、7。按论文公式，平均绝对百分比误差（MAPE）是 350%。固定函数却返回 0.5。它把第二项的误差清零后仍除以 2，输出也没有乘 100。即使事后换成百分数，也只得到 50%。

## 原说法

论文 arXiv:2405.14616v1 第 13 页说明 PEMS 短期预测使用 MAE、MAPE、RMSE，并把 MAPE 定义为 100/F 乘以各时间点绝对百分比误差的总和。该页没有写裁剪规则。

## 动手核对

取真值 [1,1]、预测 [2,7]，先算两个相对误差。把大于 5 的项改成零后求平均，再试直接删去该项后求平均，最后将未裁剪的平均值换成百分数。另把 7 改成 6 检查边界。

## 核对结果

两项相对误差为 1、6。固定函数得到 (1+0)/2=0.5，删除超阈值项则得 1，保留原值并换成百分数得 350%。误差正好为 5 时保留，超过 5 才清零。

## 证据边界

代码定位到长预测入口的 PEMS 分支。论文表 3 讨论 PEMS 短期任务，缺少将这段代码与表格对应起来的运行记录，不能据此改写表 3。

## 来源定位

https://arxiv.org/pdf/2405.14616v1 第 1 页版本标记和第 13 页 Metric details。 https://github.com/kwuking/TimeMixer/blob/d6acc2017a8b04b2c3d7e612d459c6c8bac20739/utils/metrics.py#L26-L29 固定提交第 26–29 行。 https://github.com/kwuking/TimeMixer/blob/d6acc2017a8b04b2c3d7e612d459c6c8bac20739/exp/exp_long_term_forecasting.py#L333-L350 第 333–350 行。

## 调查记录

### 对照与复跑

见证对两个元素一次调用固定函数，均值由上游第 29 行触发。第 343 行计算指标，第 349–350 行在 PEMS 条件下写出结果。这里只确认长预测脚本的路径。论文表 3 的短期任务没有同版调用证据。同论文的 #462 讨论制图，不作本主张的独立复算依据。

从对应固定提交取得外部文件后，在投稿目录运行 `PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py --upstream metrics.py`。

### 版本和复核范围

论文固定为 arXiv:2405.14616v1，PDF SHA-256 为 `a599b338e44af70d8e9c87be3c5417bde7864b2c92074e1346703f3e2b641e3d`。代码固定为提交 `d6acc2017a8b04b2c3d7e612d459c6c8bac20739`，`utils/metrics.py` 原始字节 SHA-256 为 `09e243e50baa6373286d3fe9954ab99075fa254e310b99769318b666ab92806a`。第 13 页用 `pdftotext -f 13 -l 13` 单页核对，确认百分比因子 100 和真实值绝对值分母。固定代码的 PEMS 测试入口在第 333–350 行调用 `metric` 并写出 `mape` 字段。

### 最小反例和替代解释

见证脚本通过标准库 `ast` 提取真实上游 `MAPE` 函数，先校验 SHA-256，再在无 NumPy 的小型数值替身上执行原函数。正常对照是精确命中，边界对照是相对误差等于 5，反例只把误差改为 6。结果分别为 0、5、0，而论文百分比口径对应 0、500、600。负真实值仍显示代码按绝对误差比例计算，零真实值在论文分母下没有定义，代码却将非零预测静默成 0。若另有未公开的后处理乘 100 或裁剪约定，需提供同一固定版本的配置、日志或作者更正才能改变判断。

### 四重查重

原稿核查时，候选关键词 `TimeMixer`、`2405.14616`、`kwuking`、`mape > 5`、`MAPE clipped` 和 `TimeMixer MAPE` 分别核对了本地 `paper-broadside/data/cases` 与 `paper-broadside/submissions`、实时 registry，以及 `gh api --paginate "repos/stlin256/paper-broadside/pulls?state=all&per_page=100" --jq '.[].title'` 的全部 PR 标题，均无命中。原样记录见 [evidence/dedup-proof.txt](evidence/dedup-proof.txt)。

### 互动与附件

本版复制卡和待测步骤见 [evidence/interactive-card-record.md](evidence/interactive-card-record.md) 与 [evidence/share-card.txt](evidence/share-card.txt)。固定来源 HTTP 状态见 [evidence/source-http-check.txt](evidence/source-http-check.txt)，页码摘要见 [evidence/paper-check.txt](evidence/paper-check.txt)，代码定位见 [evidence/code-check.txt](evidence/code-check.txt)，哈希见 [evidence/source-hashes.txt](evidence/source-hashes.txt)。

### 附件清单和许可

- [evidence/witness.py](evidence/witness.py) 是原创标准库 AST 见证脚本，读取外部固定文件并执行真实函数，MITNC-1.0（No Claude）。
- [evidence/witness-output.json](evidence/witness-output.json) 是本次实跑结果，原创结构化数据按 CC BY 4.0 提供。
- [evidence/word_count_check.py](evidence/word_count_check.py) 是原创校验脚本，MITNC-1.0（No Claude）。
- [evidence/word-counts.json](evidence/word-counts.json) 是原创结构化字数记录，按 CC BY 4.0 提供。
- [evidence/witness-run.txt](evidence/witness-run.txt)、[evidence/manifest.sha256](evidence/manifest.sha256)、[evidence/LICENSE.txt](evidence/LICENSE.txt) 及其余证据文本、分享文案和调查记录为原创文档，MITNC-1.0（No Claude）。
- 上游材料沿用原许可。上游代码许可为 Apache-2.0，论文按 arXiv 公开页面引用。

调查由 Codex GPT-6.3 Astra 完成，未使用 Claude。未向第三方发送邮件。

### 短摘抄许可与卡片核验

上游短摘抄保留原许可与语境，不重新授权。复制卡中的同一摘抄也遵循原许可。正文和附件的原创许可仅适用于原创部分。本版由 Codex 复核，复制卡由仓库函数生成，待主代理浏览器复测。原稿查重和页码记录沿用原核查日期。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/kwuking/TimeMixer/blob/d6acc2017a8b04b2c3d7e612d459c6c8bac20739/utils/metrics.py#L28-L29
定位 d6acc201，metrics.py 第 28–29 行
批注 超过 5 的相对误差变成零，数组长度不变，随后对整个数组取均值。
~~~
    mape = ⟦np.where(mape > 5, 0, mape)⟧
    return np.mean(mape)
~~~
