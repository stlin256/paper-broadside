# 新主张 · MGSM 单整数评分核查

## 一句话标题

MGSM 单整数回答用孟加拉数字写 42 时未通过字符串比较

## 一分钟读懂

同一道数学题，答案只写一个整数。固定版 simple-evals 能从孟加拉语回答中提取“৪২”，却因它与金标“42”的字符不同而判为不匹配。保留同一前缀，只改成 ASCII 数字“42”就能通过。这里只比较这两个写法，没有重算全套成绩。

## 原说法
论文第 2 页第 2 节说，MGSM 的每道题答案都写成阿拉伯数字，并在各语言间保持一致。公开评分代码的提示只要求在本地化答案前缀后给出整数。

## 动手核对

金标设为 `42`，回答中只放一个整数。先用 `উত্তর: ৪২`，再用 `উত্তর: 42`。保持前缀相同，对照提取结果和得分。第 92 行注释说取第一个数，第 94 行实际取最后一个，单整数能排除该差异。

## 核对结果

两次都只提取出一个整数，数值都为 42。孟加拉数字“৪২”与 ASCII 金标“42”逐字符比较不相等，得分为假。ASCII 对照得分为真。

## 证据边界

只核对单整数回答，不推断含多个数的回答会怎样判分。核对页未见模型输出必须用 ASCII 的规则，如有额外格式限制，需按相应规则解释。本例不能估计全量成绩变化。

## 来源定位
https://arxiv.org/abs/2210.03057v1 论文 v1 第 2 页第 2 节和第 3 页表 1；https://github.com/openai/simple-evals/blob/652c89d0ca9df547706735883097e9537d40dc47/mgsm_eval.py#L83-L104 固定提交的 parse_answer 与 score_mgsm；https://github.com/openai/simple-evals/pull/145 Unicode 数字修正线索

## 调查记录

### 补充对照

第 92 行的注释与第 94 行的选择顺序不同。脚本先断言每条回答恰含一个整数，并独立核对整数值等于 42。传给原评分函数的仍是原始提取字符串，未把整数转换当作上游行为。

固定论文为 arXiv 2210.03057v1，PDF SHA-256 为 `bbc7d094a65af2ac51c19daa01222ed33b3d8b9e016ffb6a016ce16b32452ad1`。逐页核对第 2 页第 2 节的金标说明和第 3 页表 1 的答案格式，临时 PDF 已删除。固定代码提交为 `652c89d0ca9df547706735883097e9537d40dc47`，`mgsm_eval.py` SHA-256 为 `97297bb6d61d7353012eed610fa5830fe6028b7794afb7e8783d4a7a97ac30d3`。第 83–94 行的 `parse_answer` 使用 Python 正则 `\d`，它会提取孟加拉数字。第 97–104 行的 `score_mgsm` 只去逗号和小数尾零，然后直接比较字符串，因此“৪২”和“42”不相等。见证脚本仅依赖 Python 标准库，在线拉取固定文件并校验哈希后直接执行两个真实上游函数。实测控制组 `উত্তর: 42` 得分为真，反例 `উত্তর: ৪২` 得分为假。当前只核对最小输入，没有声称改变论文报告的完整分数。上游 PR 145 提出了数字归一化和回归测试，但尚未合并，本稿不把它当作已发布修复。四重查重对本候选的论文名、arXiv 编号、文件名和缺陷关键词均为零命中。本版分享卡由站点函数生成。调查、脚本和文字由 OpenAI Codex GPT-6.3 Astra 完成，未使用 Claude，也未向外部提交或发送消息。原创文档和脚本按 MITNC-1.0（No Claude）提供，原创结构化输出按 CC BY 4.0 提供。

### 附件清单
- [witness.py](evidence/witness.py)　标准库见证脚本。默认在线获取固定提交，也支持一个本地文件参数。只执行 AST 选出的两个上游函数，不保存第三方源码。
- [witness-output.txt](evidence/witness-output.txt)　在线实跑原始 JSON 输出，包含控制组和 Bengali 数字反例。
- [source-check.txt](evidence/source-check.txt)　论文页码、代码行号、固定提交、PDF 与源码 SHA-256 及链接状态。
- [dedup-proof.txt](evidence/dedup-proof.txt)　本地两处、在线 registry.json 和全量 GitHub PR 标题正文的四重查重记录。
- [length-check.txt](evidence/length-check.txt)　Python 实测的七段字数、代码围栏和通过结果。
- [share-card.txt](evidence/share-card.txt)　站点函数生成的分享卡原文。
- [interactive-card-record.md](evidence/interactive-card-record.md)　分享卡校验与互动复测状态。

### 摘抄许可与人工核对范围

上游短摘抄及分享卡中的同一摘抄保留原许可与语境，仅用于定位和核查，不重新授权。本版正文、摘抄、全部 7 份附件、互动步骤及分享卡的本人核对范围和利益关系声明均待投稿人确认。浏览器三步切换与复制回读待主代理复测。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/openai/simple-evals/blob/652c89d0ca9df547706735883097e9537d40dc47/mgsm_eval.py#L101-L104
定位 652c89d0，mgsm_eval.py 第 101–104 行
批注 去掉逗号后的字符串直接比较，没有统一数字字符。
~~~
    target = target.replace(",", "")
    prediction = prediction.replace(",", "")

    return ⟦target == prediction⟧
~~~
