# 新主张 · BFCL V4 (ICML 2025, PMLR 267)

## 一句话标题

BFCL V4：零函数调用的固定答案墙为何得 50%？

## 一分钟读懂

BFCL V4 用真实工具场景考模型：联网搜索并阅读网页，或读写记忆库，这部分占总分 40%。复算发现，智能体评分只看最后一条文本是否含某个标准答案，不检查是否调用过工具。把 100 道搜索题和 155 道记忆题各自的首个可接受答案拼成一段 2,747 字符的固定文本，对每道题都原样输出，五组智能体子项全部满分；加上不调用函数自然通过的不相关题，Overall 为 50.00%。这是使用公开答案的对抗基线，不是模型实测，也不能推断已发表模型这样作答。

## 原说法

BFCL V4 数据说明称，Web Search 考多跳推理与错误恢复，无摘要组要求模型抓取并阅读完整网页；Memory 考跨场景的持久状态管理。CHANGELOG 把 Agentic 权重定为 40%、Irrelevance 10%，并称调整权重是为了偏向复杂、多步的智能体任务。

## 动手核对

看 agentic_checker.py：它只对最终文本做带词边界的子串搜索。取 possible_answer 的 web_search 100 题和 memory 155 题，各取首个可接受答案，用逗号拼成一段文本，对每题都输出这同一段。先判断：五个智能体子项各得多少？若其余分项为零、只有不调用函数的不相关题通过，Overall 是多少？

## 核对结果

实测：联合文本长2,747字符，agentic_checker 对 web_search 100/100、memory 155/155 有效；默认解码器判为语法错误，确认非函数调用。按官方权重与 helper：Non-Live 0、Live 0、Multi-Turn 0、Irrelevance 1、Agentic 1，Overall=**50.00%**。

## 证据边界

这是使用公开答案表的对抗基线，不证明任何已发表模型或榜单分数被这样得到；不看答案的普通固定输出不会命中。它只说明该评分路径不验证工具调用，不能推断训练污染或改写排名。50% 中 10 个百分点来自“不调用函数”自然通过不相关题；其余 40 个百分点来自智能体子项。

## 来源定位

https://github.com/ShishirPatil/gorilla/blob/6ea57973c7a6097fd7c5915698c54c17c5b1b6c8/berkeley-function-call-leaderboard/bfcl_eval/eval_checker/agentic_eval/agentic_checker.py#L6-L23 固定提交6ea5797的agentic_checker.py第6–23行；eval_runner.py第72–163行、eval_runner_helper.py第309–347、366–392、436–461、478–519行、bfcl_eval/data/README.md第171–191行、CHANGELOG.md第8–29行；论文ICML 2025，PMLR 267:48371–48392。

## 调查记录

### 固定版本与公开讨论

- **论文与发布**：Shishir G. Patil et al., *The Berkeley Function Calling Leaderboard (BFCL): From Tool Use to Agentic Evaluation of Large Language Models*，ICML 2025，PMLR 267:48371–48392；[PMLR 页面](https://proceedings.mlr.press/v267/patil25a.html)。V4 Agentic 的公开说明见仓库 `bfcl_eval/data/README.md` 第 171–191 行；权重变化见 `CHANGELOG.md` 第 8–29 行（2025-07-17，#1019），即 Non-Live 10%、Live 10%、Irrelevance 10%、Multi-Turn 30%、Agentic 40%。V4 的 Agentic 部分由 Web Search（200 题）与 Memory（465 题）组成，共 665 个测试项。
- **代码**：[ShishirPatil/gorilla](https://github.com/ShishirPatil/gorilla) 固定提交 [`6ea57973c7a6097fd7c5915698c54c17c5b1b6c8`](https://github.com/ShishirPatil/gorilla/tree/6ea57973c7a6097fd7c5915698c54c17c5b1b6c8)（2026-03-23），也是 2026-12-30 查询到的 `main` 最新提交；对应 `berkeley-function-call-leaderboard` 子目录。仓库为 Apache-2.0；本稿只链接并按固定提交读取公开文件，不再分发其源码或数据。
- **查重**：2026-12-30 在 paper-broadside 登记库 83 案全部字段与全部 228 条 PR 的标题/URL 中检索 `BFCL`、`Gorilla`、`agentic` 等，均无匹配；未发现同题投稿。上游 issue 检索 `answer wall`、`agentic substring`、`no function call agentic` 等无结果；[#1406](https://github.com/ShishirPatil/gorilla/issues/1406) 报告的是 4 个 live 条目的 `possible_answer` 与函数文档矛盾，与本稿的“最终答案子串即可得分”不同。
- **公开讨论定位**：BFCL 的 agentic checker 明确以“最后一条非函数调用消息是否提到某个可接受答案”为判据，未检查调用轨迹；本稿不声称这是源码泄露或已发生模型作弊，而是用常量对抗基线量化该判据允许的退化程度。上游未检索到同一 50% 常量基线报告。

### 评分路径与最小复算

1. **Agentic 读取什么**：[`agentic_checker.py`](https://github.com/ShishirPatil/gorilla/blob/6ea57973c7a6097fd7c5915698c54c17c5b1b6c8/berkeley-function-call-leaderboard/bfcl_eval/eval_checker/agentic_eval/agentic_checker.py#L6-L23) 第 6–23 行将 `model_response` 和每个可接受答案 `standardize_string` 后，只要 `re.search(rf"\b{re.escape(possible_answer)}\b", standardized_model_response)` 命中一个就返回 `valid=True`。它不检查调用过哪些函数、调用参数或工具返回。
2. **评分器取了哪条消息**：[`eval_runner.py`](https://github.com/ShishirPatil/gorilla/blob/6ea57973c7a6097fd7c5915698c54c17c5b1b6c8/berkeley-function-call-leaderboard/bfcl_eval/eval_checker/eval_runner.py#L72-L163) 第 112–124 行对每一步尝试 `decode_execute`，只把最后一条非函数调用消息赋给 `last_unsuccessful_decoding_message`；第 144–148 行把这个消息交给 `agentic_checker`。因此文本消息只要包含任一答案，就能通过，无需中间工具调用。
3. **题数与答案墙**：`possible_answer/BFCL_v4_web_search.json` 100 条、`BFCL_v4_memory.json` 155 条。每条取 `ground_truth[0]`，分别用 `", "` 连接成 1,201 和 1,545 字符的文本，再合并为 2,747 字符（见输出）。同一段文本对 web_search 的每条、memory 的每条都原样输出；真实 `agentic_checker` 分别对 100/100 和 155/155 返回 `valid=True`。web_search 有两组（snippet/no-snippet，各 100），memory 有三种 backend（各 155），共用对应答案表，因此五个子项都是 100%。
4. **确认不是函数调用**：联合文本交给 BFCL 的 `default_decode_execute_prompting`（提示解析路径），抛出 `SyntaxError`；`eval_runner.py` 会把它视为失败解码/非函数消息，`agentic_checker` 仍对它判真。脚本也验证了所有四个多轮类别各 200 条均至少有一个需要函数调用的回合，故零调用在 Multi-Turn 为 0；单轮 AST 与 relevance 需要函数调用，为 0；两个 Irrelevance 类别要求“不产生函数调用”，故为 1。
5. **总分**：`eval_runner_helper.py` 第 309–347 行以四个 AST 大类等权算 Non-Live；第 366–392 行以四类计数加权算 Live；第 414–422 行以四类等权算 Multi-Turn；第 436–461 行以 Web Search 两子项等权、Memory 三子项等权、再两者等权算 Agentic；第 479–481 行取两个 Irrelevance 的等权均值；第 509–519 行按 `[10,10,10,30,40]` 合成 Overall。实际调用固定提交的 `calculate_unweighted_accuracy`、`calculate_weighted_accuracy`、`calculate_percentage_weighted_accuracy` 得：Non-Live 0、Live 0、Irrelevance 1、Multi-Turn 0、Agentic 1，`0.10×0 + 0.10×0 + 0.10×1 + 0.30×0 + 0.40×1 = 0.50`，即 **50.00%**。

### 影响、替代解释与边界

- **可确认**：在这个固定提交上，一个每次都输出相同 2,747 字符文本、完全不进行函数/工具调用的系统，会通过全部 100 道 web_search 与 155 道 memory 题的 `agentic_checker`，并按官方 Overall 公式得到 50.00%。其中 40 个百分点来自 Agentic，10 个百分点来自不调用函数通过 Irrelevance。
- **不能推出**：该基线使用了公开答案表，正常不知道答案的模型不会写出这张墙；因此不能据此说任何已发表模型的分数虚高、训练集污染、榜单排名改变或作者有意忽略。没有运行真实模型、没有调用搜索/记忆 API，也没有复现某一条排行榜行；本稿只是评分路径的上界/对抗基线。
- **替代解释**：BFCL 可能有意只评“最后答案是否正确”，把工具调用当作达到答案的手段，而不把轨迹当作评分对象；若是这样，作者可以接受“答案墙”是评测器无法阻止的对抗输入，但“只看最终答案”仍使 Agentic 分数不再证明工具使用能力。另一解释是 10% 的 Irrelevance 分数本就应该奖励不调用函数；这确实是该分项的定义，但整体上它让一个什么都不做的系统先拿到 10%。
- **修正方向**：对 Agentic 分项要求至少一次成功的工具调用/状态变更，或把最终答案与使用的工具记录绑定；在报告 Overall 时同时报告“无工具答案墙”基线和每个 agentic 子项；限制最终答案长度/要求单一答案；对 Irrelevance 同时展示 Relevance 或报告 no-call 基线。任何修改都需要维护者确认，本文未改上游代码。
- **未做**：没有执行真实的 web_search/memory 工具链、没有安装/调用模型 API、没有完整跑 BFCL 端到端 runner（脚本直接调用真实 `agentic_checker` 与官方聚合 helper，单轮/多轮的零分依据其评分分支和四类数据的最小检查）；没有独立第三方人工复核。公开数据仅含公开测试题/答案，本稿没有复制其正文。

### 复核方式

```bash
git clone https://github.com/ShishirPatil/gorilla.git
git -C gorilla checkout 6ea57973c7a6097fd7c5915698c54c17c5b1b6c8
python evidence/verify_agentic_answer_wall.py --repo ../gorilla
```

依赖 Python 3.10+、`numpy`、`pandas`；`tree_sitter` 及其 Java/JS parser 只影响非 Python 解析，脚本在缺少时用桩避免导入失败（本复算不需要 Java/JS 解析）。本次运行环境为 Windows / Python 3.11.9。脚本不改动仓库、不发网络请求，只读固定提交的数据并打印哈希。

### 附件清单

| 文件 | 用途 | 来源与许可 | 可公开范围 |
| --- | --- | --- | --- |
| [evidence/verify_agentic_answer_wall.py](evidence/verify_agentic_answer_wall.py) | 核对固定提交；从公开 possible_answer 构造联合答案墙；调用真实 `agentic_checker` 与官方聚合 helper 复算 50% | 本次独立编写的原创脚本，按仓库规则以 MITNC-1.0 提供；不内嵌或再分发 BFCL 源码/数据 | 完全公开，不含隐私、密钥或未公开题目 |
| [evidence/verify_output.txt](evidence/verify_output.txt) | 固定提交上的完整运行输出，含文件 SHA-256、题数、墙长度、100/100、155/155 与 Overall | 本次运行生成，按 CC BY 4.0 提供 | 完全公开，仅含汇总数字、哈希和公开答案构造的墙长度；不输出答案墙全文 |

### AI 参与与利益关系

本调查的选题、源码阅读、脚本编写、复算与草稿撰写由 AI 助手（DeepSeek）完成；与 BFCL 作者、Gorilla 或 Berkeley 无利益关系。公开 PR 前由操作者核对正文、附件与预览并确认公开；尚未经过独立第三方人工科学复核。上游代码按 Apache-2.0 提供，本稿只链接和动态读取，不再分发；论文版权归原作者。
