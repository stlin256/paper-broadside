# 新主张 · InfiniteBench（ACL 2024，arXiv:2402.13718v3）

## 一句话标题

InfiniteBench：README 表 14 格中为何只有 1 格能由当前评分器复现？

## 一分钟读懂

InfiniteBench 用超长上下文考模型，README 表报告 7 个模型成绩。评测代码 2024-08-23 改过选项提取，表值未更新。用固定提交评分器重算预测：README 的 En.MC、Code.Debug 14 格只有 1 格相符；如 GPT-4 Code.Debug 从 37.06% 变 52.28%，Claude 2 从 <5% 变 33.25%。退回父提交评分器，13/14 格恢复表值。读者用当前公开代码无法复现这张表；本稿只重算公开预测，未重跑模型。

## 原说法

InfiniteBench（arXiv:2402.13718v3）README 第74–84行列 7 模型成绩：En.MC GPT-4 67.25%、Kimi-Chat 72.49%、Claude 2 62.88%；Code.Debug GPT-4 37.06%、Kimi-Chat 17.77%、Claude 2 <5%。表注称两项按 accuracy 计。

## 动手核对

看固定提交 results/gpt4/preds_longbook_choice_eng.jsonl 中 id=87：prediction 是 D. A dagger，ground_truth 是 ["A side Morgana bacon","A"]。父提交评分器先看首字符 D，判错；当前评分器先用正则取最后一个独立 A–D 字母。先判断它取到哪个字母、这条会被判对还是判错？

## 核对结果

id=87 的 D. A dagger 取到选项里的 A，判 True（父版 False）。重算 7 模型：README 的 En.MC、Code.Debug 14 格仅 1 格相符；GPT-4 由 37.06% 变 52.28%，Claude 2 由 <5% 变 33.25%。父版复现 13/14 格，例外是 YaRN（表 <5%，父版 15.48%）。

## 证据边界

本稿只对公开 predictions 重新计分，未重跑模型，不能说明哪版判定更正确或模型真实能力。表值与父提交评分器高度一致，较可能是表未随 2024-08-23 的评分器修改更新，而非模型输出变化。当前评分器选项提取已有上游 #37/#39 报告；本稿补充的是表级影响。Code.Debug 的 YaRN 例外原因未查明。

## 来源定位

https://github.com/OpenBMB/InfiniteBench/blob/51d9b37b0f1790ead936df2243abbf7f0420e439/README.md#L74-L84 固定提交51d9b37（main，2024-09-26）README第74–84行；同提交src/compute_scores.py第179–219、253–298行；父提交1bcc19f的评分器；修改提交ae0cdc5（2024-08-23）；论文ACL 2024，arXiv:2402.13718v3 Table 3；上游issue #37/#39。

## 调查记录

### 固定版本与公开讨论

- **论文与表**：Xinrong Zhang et al., *∞Bench: Extending Long Context Evaluation Beyond 100K Tokens*，ACL 2024（Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics, Volume 1: Long Papers, pp. 15262–15277），[arXiv:2402.13718v3](https://arxiv.org/abs/2402.13718v3)（2024-02-24）。论文 Table 3 报告 En.MC、Code.Debug 等任务；仓库 [README](https://github.com/OpenBMB/InfiniteBench/blob/51d9b37b0f1790ead936df2243abbf7f0420e439/README.md#L74-L84) 第74–84行的 Evaluation Result 表给出 7 个模型（GPT-4、YaRN-Mistral-7B、Kimi-Chat、Claude 2、Yi-6B-200K、Yi-34B-200K、ChatGLM-3-6B-128K）的 12 项结果，表注说 Code.Debug、En.MC 等按 accuracy 计分（第94行）。本稿的“表值”均指固定提交 README 第74–84行；论文 Table 3 与 README 表在 En.MC 的 4 个共有模型上一致，在 Code.Debug 上也有差异（论文为 39.59/0.76/18.02/2.28，README 为 37.06/<5/17.77/<5），这个差异不在本稿主主张内。
- **代码版本**：`OpenBMB/InfiniteBench` 固定提交 [`51d9b37b0f1790ead936df2243abbf7f0420e439`](https://github.com/OpenBMB/InfiniteBench/tree/51d9b37b0f1790ead936df2243abbf7f0420e439)（`main`，提交时间 2024-09-25T20:06:30Z，即北京时间 2024-09-26；2026-12-30 通过 GitHub API 查询 `main` 仍为此提交）。该提交的 `README.md` Git blob SHA-256 为 `ae3bfd502be4afc97f77f7adfdd30115c6243fc9e1390fa6eba7a3bafb69f97d`；`src/compute_scores.py` 为 `ef4b3d6144b41271866071b0d7da2073166b71ac74fac4deafcb6c26515f5d6b`。仓库许可为 MIT；本稿只链接并按固定提交读取公开文件，不再分发其源码或完整预测文件。
- **评分器修改**：提交 [`ae0cdc5ef8`](https://github.com/OpenBMB/InfiniteBench/commit/ae0cdc5ef8)（2024-08-23，标题 `fix code_debug task score computing (#22)`）同时修改了 `get_score_one_code_debug` 和 `get_score_one_longbook_choice_eng`，加入“最后一个独立的选项字母”正则，并改变回退逻辑。其父提交为 [`1bcc19fed13028375bd134ce28c8363dba579111`](https://github.com/OpenBMB/InfiniteBench/tree/1bcc19fed13028375bd134ce28c8363dba579111)（2024-08-21）。之后 README 的 3 次修改（2024-08-28、2024-08-29、2024-09-25）分别只改数据集加载示例、引用格式和标题/说明，没有改 Evaluation Result 表的数值。父提交的 `compute_scores.py` 可由 `.git` 的父提交对象取得；证据脚本把这两个函数的父版行为独立重写用于归因对照。
- **公开讨论与定位**：上游 [Issue #37](https://github.com/OpenBMB/InfiniteBench/issues/37)（2026-09-30，shaurya416）指出当前 `longbook_choice_eng`/`code_debug` 在一句话的回答以 A/B/C/D 开头、但末尾明确选错字母时仍可能计对；[Issue #39](https://github.com/OpenBMB/InfiniteBench/issues/39)（2026-11-02，damienen）指出正则取“最后一个独立选项字母”，会把“My answer is A. It is certainly not D.”判成选 D；[Issue #31](https://github.com/OpenBMB/InfiniteBench/issues/31)（2025-01-09）只是询问 Code.Debug 低分。**本稿不把当前评分器的这些机制当作首次发现；本稿新增的是固定提交 README 表、公开预测与当前/父提交评分器的逐格对照，说明表值与当前公开评分器不一致、而高度对应旧评分器。** 截至 2026-12-30，`README table`、`37.06`、`52.28`、`reproduce` 等词在仓库 issue 中未检索到同题报告。
- **查重**：2026-12-30 在 paper-broadside 本地 83 案登记库、可见 PR 标题与 `origin/main` 的 `data/`、`submissions/` 中检索 `InfiniteBench`、`∞Bench`、`longbook_choice`、`Code.Debug`，均无匹配；`gh search prs` 对该仓库也无结果。

### 评分器路径与最小反例

固定提交的 `src/compute_scores.py` 中，两个任务共用同样的结构：先从回答中提取选项字母，匹配就直接返回，否则再用开头字符或“answer is:”等前缀二次判断。

- `get_score_one_code_debug`（第179–219行）：当前版本先用 `pattern = r"\b[A-J]\b(?!.*\b[A-J]\b)"` 取最后一个独立的 A–J 字母；若等于 `label[1]` 就返回 True。否则继续做前缀/开头判断，包括 `pred.startswith(label_c) or pred.startswith(fn_name)`。父提交版本第177–212行没有正则，只先看 `pred[:2] in [f"{label_c}.", f"{label_c}:"]`，再进行“answer is:”等前缀判断。
- `get_score_one_longbook_choice_eng`（第253–298行）：当前版本先用 `pattern = r"\b[A-D]\b(?!.*\b[A-D]\b)"` 取最后一个独立的 A–D 字母，若在 `label` 中就返回 True；否则 `pred[0] in "ABCD"` 的旧回退仍在。父提交版本第246–284行没有正则，直接看 `pred[0] in "ABCD"`，再走前缀和 `word in "ABCD"` 回退。
- `get_answer`（`src/eval_utils.py` 第354–369行）把 `longbook_choice_eng`、`code_debug` 的标签构造成 `[answer_text, letter]`，所以 `label[0]` 是选项文字/函数名，`label[1]` 是正确字母；上述两种判分都把它当二分类正确/错误。

**最小反例（阅读时可直接核对的公开预测）**：`results/gpt4/preds_longbook_choice_eng.jsonl` 中 `id=87` 的记录：

```json
{"id": 87, "prediction": "D. A dagger", "ground_truth": ["A side Morgana bacon", "A"]}
```

模型的预测明确选择了 `D`，正确字母是 `A`。父提交评分器取首字符 `D`，返回 False。当前评分器的正则寻找最后一个独立的 A–D 字母：`D` 后面的文章 `A dagger` 里有一个独立的 `A`（选项文字的开头），它匹配 `label` 中的 `A`，于是返回 True。这条不是孤例，下面给出全部 7 个模型的汇总。

另一个方向的例子是 `gpt4` 的 `code_debug` `id=2`：预测以 `After inspecting...` 开头，父提交评分器为 False，当前评分器为 True；它同样由正则/回退造成，不依赖模型重跑。

### 数值复算

证据脚本 [evidence/verify_readme_scores.py](evidence/verify_readme_scores.py) 只使用 Python 标准库与 `git`：从固定提交的 git 对象读取 `README.md`、`src/compute_scores.py` 和 7×2 个公开 predictions 文件，核对两个源文件的 SHA-256；用 AST 从当前 `compute_scores.py` 中取出上述两个函数并原样执行（只提供 `re`），不修改也不导入整个模块。父提交版本由脚本中两个独立重写的函数（`pre_change_choice`、`pre_change_code_debug`）代表，行为逐行对应父提交的这两个函数；它只用于说明差异来源，主观察是“固定提交当前代码 vs 固定提交 README 表”。完整输出见 [evidence/verify_output.txt](evidence/verify_output.txt)。

当前评分器对公开 predictions 的逐行结果：

| README 表行 | 模型 | README | 当前评分器 | 父提交评分器 | 当前=README | 父版=README |
| --- | --- | ---: | ---: | ---: | --- | --- |
| En.MC | GPT-4 | 67.25% | 68.12% | 67.25% | 否 | 是 |
| En.MC | YaRN-Mistral-7B | 27.95% | 28.82% | 27.95% | 否 | 是 |
| En.MC | Kimi-Chat | 72.49% | 73.36% | 72.49% | 否 | 是 |
| En.MC | Claude 2 | 62.88% | 67.25% | 62.88% | 否 | 是 |
| En.MC | Yi-6B-200K | 36.68% | 36.68% | 36.68% | 是 | 是 |
| En.MC | Yi-34B-200K | 38.43% | 46.29% | 38.43% | 否 | 是 |
| En.MC | ChatGLM-3-6B-128K | 10.48% | 12.23% | 10.48% | 否 | 是 |
| Code.Debug | GPT-4 | 37.06% | 52.28% | 37.06% | 否 | 是 |
| Code.Debug | YaRN-Mistral-7B | <5% | 23.60% | 15.48% | 否 | 否 |
| Code.Debug | Kimi-Chat | 17.77% | 38.07% | 17.77% | 否 | 是 |
| Code.Debug | Claude 2 | <5% | 33.25% | 2.28% | 否 | 是 |
| Code.Debug | Yi-6B-200K | 9.14% | 18.78% | 9.14% | 否 | 是 |
| Code.Debug | Yi-34B-200K | 13.96% | 21.32% | 13.96% | 否 | 是 |
| Code.Debug | ChatGLM-3-6B-128K | 7.36% | 11.68% | 7.36% | 否 | 是 |

样本量：En.MC 每个模型 229 条，Code.Debug 每个模型 394 条（7 个模型共 4,361 条，覆盖 14 个表值）。汇总：**当前评分器复现 README 表 1/14 格（仅 En.MC 的 Yi-6B-200K），父提交评分器复现 13/14 格；唯一例外是 Code.Debug 的 YaRN-Mistral-7B（表 <5%，父版 15.48%）**。在当前评分器下，Code.Debug 的七个模型顺序从 README 的 `GPT-4 > Kimi-Chat > Yi-34B-200K > Yi-6B-200K > ChatGLM-3-6B-128K > [YaRN-Mistral-7B, Claude 2 均 <5%]` 变为 `GPT-4 > Kimi-Chat > Claude 2 > YaRN-Mistral-7B > Yi-34B-200K > Yi-6B-200K > ChatGLM-3-6B-128K`；这只是同一张 README 表内的重算，不代表任何外部榜单的正式排名变化。

En.MC 的 6 个非平凡增量（+0.87、+0.87、+0.87、+4.37、+7.86、+1.75 个百分点；Yi-6B 不变）与 Code.Debug 的全部 7 个增量均来自上述修改后的评分路径，没有改变预测文本或标签。

### 解释、影响边界与未做项

- **最可能的解释**：README 表值来自评分器修改前的行为（或早期内部运行），2024-08-23 的 `ae0cdc5` 之后没有重算/更新表。证据是父版可逐格复现 13/14，而当前版只复现 1/14；README 之后三次提交都没有改动表格数值。另一种解释是表值来自另一份未发布的 predictions；但公开目录只有这 7 个模型的预测文件，且父版对其的逐格匹配很难用巧合解释，因此“旧评分器/旧运行”比“当前代码+当前预测”更符合数据。
- **能说明什么**：按固定提交的公开代码和公开预测复算，读者无法得到 README 的 En.MC/Code.Debug 表值；这两个任务在当前代码下会得到更高数值，且 Code.Debug 的表内排序也会改变。对复现该 bench 结果、比较模型或引用第74–84行表格的人，这是一个需要作者说明/更正的公开材料不一致。
- **不能说明什么**：本稿没有重跑任何模型、没有改变公开 predictions，也不能判断哪一版评分器更接近“模型真实能力”。当前版本的选项提取缺陷已由 #37/#39 指出（开头词误当选项、最后一个字母被当答案等）；父版“取首字符”的启发式同样可能误判。因此本稿不声称当前 52.28% 等数值是真实能力，也不声称论文表值一定错误；只主张公开表、公开预测与固定提交代码之间存在可复算的不一致，需要维护者明确基准口径并更新表或固定旧代码。
- **未做**：只核对了 En.MC 与 Code.Debug 两行；未对 12 个任务逐项重算，未检查模型输出的语义、未重跑推理；未追查论文 Table 3 与 README 表在 Code.Debug 上也不相同的原因（例如 4 模型版本 vs README 的 7 模型版本）；未对其它模型/任务或下游榜单做推断。没有独立第三方人工复核。
- **建议**：(1) 在 README 中给表标注评分器提交/日期，或用当前 `compute_scores.py` 重算并更新 En.MC、Code.Debug 行；(2) 若要保留历史表，固定旧评分器并说明结果不可与当前 head 直接比较；(3) 先真值化选项字母解析（不要从解释文字里取任意 A–D/A–J），再重算全部基线并记录版本。上游 issues #37/#39 的讨论应一并纳入维护者决定。

### 复核方式

```bash
git clone https://github.com/OpenBMB/InfiniteBench.git
git -C InfiniteBench checkout 51d9b37b0f1790ead936df2243abbf7f0420e439
python evidence/verify_readme_scores.py --repo ../InfiniteBench
```

依赖 Python 3.10+ 与 `git`（脚本只用标准库；本次运行 Windows / Python 3.11.9）。脚本只读 git 对象，不修改检出、不联网、不下载数据；即使本地是只含固定提交的 shallow clone 也可运行。`--repo` 需能通过 `git show` 读取固定提交。输出中的 SHA-256 是 git blob 字节的哈希；在 Windows 工作区若发生 CRLF 转换，直接对工作区文件计算哈希可能不同。

### 附件清单

| 文件 | 用途 | 来源与许可 | 可公开范围 |
| --- | --- | --- | --- |
| [evidence/verify_readme_scores.py](evidence/verify_readme_scores.py) | 核对固定提交与两个源文件 SHA-256；解析 README 表；从 git 对象读取 7 个模型的两个预测文件；执行当前评分函数并与独立重写的父提交函数对照 | 本次独立编写的原创脚本（Python 标准库 + git），按仓库规则以 MITNC-1.0 提供；不内嵌或再分发 InfiniteBench 的源码/预测全文 | 完全公开，不含隐私、密钥或受限材料 |
| [evidence/verify_output.txt](evidence/verify_output.txt) | 固定提交上的完整运行输出，含版本、哈希、14 格逐项结果与 1/14、13/14 汇总 | 本次运行生成，按 CC BY 4.0 提供 | 完全公开，仅含公开表值、模型名和汇总数字 |

### AI 参与与利益关系

本调查的选题、源码与论文阅读、脚本编写、复算与草稿撰写由 AI 助手（DeepSeek）完成；与 InfiniteBench 作者、OpenBMB 或相关论文作者无利益关系。公开 PR 前由操作者核对正文、附件与预览并确认公开；尚未经过独立第三方人工科学复核。上游 `OpenBMB/InfiniteBench` 代码与预测为 MIT，论文为 arXiv 非独占许可（arXiv:2402.13718v3）；本稿只链接并按固定提交读取公开文件，不再分发。
