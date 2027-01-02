# 新主张 · BigCodeBench（arXiv:2406.15877v5）

## 一句话标题

BigCodeBench 先跑子集再跑全量，两项成绩被当成三项

## 一分钟读懂

BigCodeBench 用单元测试判断模型生成的代码能否通过，再对所有任务算平均通过率。命令行提供只评一部分任务的选项。我们合成 3 道题、每题 2 个解，只有第 1 题正确：先只评前 2 题得 0.500，再对同一份样本跑全量，程序直接复用上次结果，仍报 0.500 并标注 full，第 3 题始终没被评测；按全量应为 0.333。这是最小实测，不是真实模型成绩；已公布榜单是否受影响未查。

## 原说法

ADVANCED_USAGE.md 说 --selective_evaluate 只评指定子集，--subset full 指 BigCodeBench-Full 数据集；README 说评估在样本旁写 *_eval_results.json 和 *_pass_at_k.json。文档提醒结果会缓存、删除可重跑，没说子集结果能冒充全量，也未要求全量前删缓存。

## 动手核对

跑 evidence/verify_partial_eval_cache.py：它从 git 对象读取 evaluate.py，用 3 道合成题（每题 2 个样本，题 0 对、题 1/2 错）。先全量运行，应评 3 题、得 1/3。再带 --selective_evaluate 评题 0、1，然后对同一份样本取消该参数跑一次，记录两次实际题号集合与结果。

## 核对结果

实测：全量对照实际评 {0,1,2} 题，pass@1=0.333。反例首跑 {0,1}、0.500；取消参数后仍只有 {0,1}、标 full；按文档删结果文件重跑另报 KeyError。换全新结果与缓存路径后恢复 {0,1,2}、0.333。

## 证据边界

最强替代解释：结果缓存是文档写明的设计，删文件即可重跑。但删掉结果文件后全量重跑会因只含 2 题的真值缓存而 KeyError；不删则静默复用子集并打印 full。项目 analysis/get_results.py 汇总时会跳过题数不足的文件（82–83、207–208 行），已发表榜单可能不受影响；本实测未用真实 148/1140 题数据。

## 来源定位

https://github.com/bigcode-project/bigcodebench/blob/09dd993f46c3fbf3a799465bb96d524edcb0b199/bigcodebench/evaluate.py#L260-L265 提交 09dd993f46c3（main，2025-10-15）：evaluate.py 第 150–154、225–248、260–265、360–380 行；选项与缓存说明见同提交 ADVANCED_USAGE.md 第 83、278 行；论文 arXiv:2406.15877v5（2026-11-13）摘要报告 1,140 道任务。

## 调查记录

### 固定版本与范围

- 论文：Terry Yue Zhuo 等，*BigCodeBench: Benchmarking Code Generation with Diverse Function Calls and Complex Instructions*，ICLR 2025 Oral，[arXiv:2406.15877v5](https://arxiv.org/abs/2406.15877v5)（2026-11-13），CC BY 4.0；摘要称用 1,140 道任务、每任务多个测试用例评测代码生成。本稿只核查公开评测工具的结果缓存与汇总，不重算该论文的模型成绩，也不假定论文表对应此代码提交。
- 仓库：bigcode-project/bigcodebench，提交 `09dd993f46c3fbf3a799465bb96d524edcb0b199`（2025-10-15）。2026-12-31 查询时 `refs/heads/main` 即此提交。
- 未修改被调查仓库，未提交 issue/PR，未 git push，未修改任何线上内容。
- 结论只针对 local 执行分支和 `--selective_evaluate` 的结果缓存复用，不代表真实模型分数或已发表榜单发生了变化。

### 调用路径与代码位置

- 入口：`bigcodebench.evaluate --execution local --split complete --subset full --samples samples.jsonl [--selective_evaluate ...]`。
- `evaluate.py` 150–154：`result_path` 只由 `samples` 路径决定，与 `selective_evaluate` 无关。
- `evaluate.py` 245–248：只保留 `selected_ids` 内的题（`if k in selected_ids`）；之后的 ground-truth 检查只针对这些入选题。
- `evaluate.py` 42–50、81–85：ground-truth 缓存文件名为 `CACHE_DIR/{dataset_hash}.pkl`，文件名只由数据集 hash 决定，不包含 `selected_ids`、资源限制或时间限制；没有现成缓存时，selective 运行只把选中题写入该文件。
- `evaluate.py` 260–265：一旦 `result_path` 存在就直接 `json.load`，跳过整个评测与第 326 行的 `len(completion_id) == len(problems)` 覆盖检查。
- `evaluate.py` 360–380：`total`/`base_correct` 只遍历 `results["eval"]` 中且属于 `problems` 的题；随后写 `split`、`subset`（这里写的是数据集子集 full/hard，不是 selective 范围）和 `gt_pass_rate`。

### 实测输入、正常对照与反例

- 运行：`python evidence/verify_partial_eval_cache.py --repo /path/to/bigcodebench --output evidence/verify_output.txt`（Python 3.11.9 + numpy 2.4.2）。
- 脚本以 `git show 09dd993f46c3fbf3a799465bb96d524edcb0b199:<path>` 读取 `bigcodebench/evaluate.py`、`bigcodebench/eval/__init__.py`、`bigcodebench/eval/utils.py`、`bigcodebench/data/utils.py` 并执行原代码；仅用占位模块替代缺失或不适合离线运行的重依赖（gradio_client、e2b、termcolor、tqdm、datasets、appdirs、tempdir、wget）。数据加载用 3 个合成 problem 替换 `get_bigcodebench`/`get_bigcodebench_hash`；`ProcessPoolExecutor` 换成进程内执行器；`untrusted_check`/`trusted_check` 用按标记返回 PASS/FAIL 和固定时间的函数替换。聚合、缓存、pass@k、文件读写均为仓库原逻辑。
- 合成数据：题 `BigCodeBench/0,1,2`，每题 2 个样本；按定义只有题 0 的解通过（c/n = 2/2），题 1、2 为 0/2。全量 pass@1 应为 (1+0+0)/3 = 0.333333。
- 正常对照（`evidence/verify_output.txt` 的 CONTROL）：全新结果文件与缓存，不传 selective：`eval_task_count=3`，实际题号集合 `{BigCodeBench/0, BigCodeBench/1, BigCodeBench/2}`，pass@1=0.333333，ground-truth 缓存 3 个 key，输出 `BigCodeBench-Complete (Full)`。
- 反例 CASE 1：`selective_evaluate="BigCodeBench/0,BigCodeBench/1"`，`eval_task_count=2`，实际题号集合 `{BigCodeBench/0, BigCodeBench/1}`，pass@1=0.5，`pass_at_k.json` 已写 `subset="full"`、`gt_pass_rate=1.0`，ground-truth 缓存只有题 0/1。
- 反例 CASE 2：同一 `samples.jsonl` 不传 selective。输出 `Load from ground-truth ...`、`Load from previous results ...`、`BigCodeBench-Complete (Full)`、`Groundtruth pass rate: 1.000`、`pass@1: 0.500`；`eval_results.json` 中实际返回的题号集合仍是 `{BigCodeBench/0, BigCodeBench/1}`，`pass_at_k.json` 的 `subset="full"`、`pass@1=0.5`、`gt_pass_rate=1.0`。题 2 从未被评测。
- 反例 CASE 3：先显式把模块缓存目录恢复为前两步使用的 `case_cache` 并断言 `evaluate_mod.CACHE_DIR == str(case_cache)`；按 ADVANCED_USAGE.md 278 行“删除结果文件即可重跑”，删掉 `samples_eval_results.json` 后全量重跑，抛出 `KeyError: 'BigCodeBench/2'`（`evaluate.py` 317 行访问只含 2 个 key 的 `expected_time`）。恢复断言与异常均在输出中打印。
- **缓存命中独立核对**：不依赖输出中的 Full 标签或平均值，直接列出 `eval_results.json` 的键。CASE 1 与 CASE 2 实际只返回 `BigCodeBench/0、BigCodeBench/1`；把同一份合成样本放到全新目录，同时使用全新结果文件与全新真值缓存重跑，实际返回 `BigCodeBench/0、BigCodeBench/1、BigCodeBench/2` 三题，pass@1 恢复 0.333333。两相对照说明第二次确实复用了第一次的缓存结果，而非全量评测。

### 静态与实测、反证、局限

- 静态读码结论：缓存路径/缓存键不含 selective 范围，结果缓存加载分支缺少覆盖检查，ground-truth 缓存只写入选的题。实测用实际题号集合确认了缓存命中，并确认全量题数、数值、输出标签和异常。
- 最强反证或替代解释：`ADVANCED_USAGE.md` 278 行明确说结果文件会缓存、删除可重跑，说明“复用旧结果”是设计行为；`analysis/get_results.py` 82–83、207–208 行也只在 `len(data["eval"]) >= len(tids)` 时汇总，残缺的 `eval_results.json` 不会进入该脚本生成的榜单表。因此不能据此推断已发表分数错误。
- 但替代解释不足以消除问题：selective 运行把 2 题结果写到与全量同名的文件，且 `pass_at_k.json` 标注 `subset=full` 而没有任何字段记录实际只评了 2 题；全量调用既不补齐也不警告；即使照文档删除结果文件，只含 2 题的 ground-truth 缓存仍会让全量重跑崩溃。也就是说，缓存本意即使是续跑，缺失题也无法续完。
- 未做项：未下载或运行 148/1140 题真实数据；未生成真实 LLM 样本；未跑 gradio/e2b 路径；未验证其他合法工作流是否触发同一问题；未向维护者确认该行为是否有意。
- 其它相关检查（不属于本稿主张）：`syncheck.py` 60–62 行 `nfiles <= nsample_check` 方向问题另见同批独立投稿 PR #436；`sanitize.py` 223 行在 `is_folder` 且代码变化时引用未定义的 `samples` 未展开实测。
- 日志脱敏：`verify_output.txt` 把本机临时目录规范为 `<tmp>`、传入仓库路径规范为 `<repo>`；保留提交号、相对文件名、实际题号集合、输出标签和错误类型，不包含本机路径。

### 查重

- paper-broadside：提交前检索 2026-12-31 收集的 386 条 PR 标题（编号最高 #392），没有 bigcode/BigCodeBench 行；`origin/main` `d77b775` 的既有稿件与数据中检索无命中；`gh pr list -R stlin256/paper-broadside --state all --search BigCodeBench`、`--search codebench` 均为空；`gh search issues --repo stlin256/paper-broadside bigcodebench` 为空。
- 上游：`gh search issues --repo bigcode-project/bigcodebench` 对 selective_evaluate、partial results、eval_results cache、ground truth cache 等关键词无命中；completeness 只命中无关的 Qwen3 模型请求（#98）。开放 PR #116（环境变量类型）、#119（sanitize 的 None 输入）、#117 与本项无关；PR #104 / issue #103 是 pass_k 类型问题，也不覆盖本项。上游 main 仍为 `09dd993`。

### 附件、许可与 AI 参与

- AI 参与：选题、源码阅读、脚本、实测和初稿由 AI 调查助手（DeepSeek，运行于 DeepSeek Harness）完成；与 BigCodeBench 作者、维护者及 paper-broadside 维护者无利益关系。没有独立第三方人工科学复核。操作者已于 2026-12-31 审阅完整稿、附件与互动记录后明确同意公开并提交 Draft PR；此前没有直接提交授权。

### 附件与本地互动实测

| 文件 | 用途 | 来源、许可与公开范围 |
| --- | --- | --- |
| [evidence/verify_partial_eval_cache.py](evidence/verify_partial_eval_cache.py) | 从 git 对象读取固定提交的评测、缓存与聚合代码，用三个合成任务运行全量和部分评测复用路径 | 本次原创（Python 标准库、NumPy、Git）；MITNC-1.0；运行时不内嵌第三方源码或数据；可公开 |
| [evidence/verify_output.txt](evidence/verify_output.txt) | 完整实际输出：正常对照、selective 首次运行、全量复用旧缓存、删除结果后重跑异常 | 本次运行生成；CC BY 4.0；仅含公开路径与合成数据；可公开 |
| [evidence/interactive-card-record.md](evidence/interactive-card-record.md) | 在本地 Astro 投稿页实际填表、切换三步、反向回切及读取剪贴板的记录 | 本地实测记录；CC BY 4.0；无个人信息；可公开 |
| [evidence/share-card.txt](evidence/share-card.txt) | 点击“复制证据卡”后从系统剪贴板读回的独立分享文案 | 本地实测输出；CC BY 4.0；可脱离正文阅读；可公开 |
| [evidence/ui-step-1.png](evidence/ui-step-1.png)、[evidence/ui-step-2.png](evidence/ui-step-2.png)、[evidence/ui-step-3.png](evidence/ui-step-3.png)、[evidence/ui-full-page.png](evidence/ui-full-page.png) | 三步揭晓状态及整页的本地预览截图 | 本地预览生成；CC BY 4.0；无个人信息或密钥；可公开 |

已在本地无头 Chromium 中实际切换并逐字核对原说法、动手步骤和揭晓结果，点击复制后读回独立文案；复制文案不包含“调查记录”。记录与截图见上表。该操作只验证页面交互，不是独立科学复核。
