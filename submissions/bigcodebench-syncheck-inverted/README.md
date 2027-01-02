# 新主张 · BigCodeBench（arXiv:2406.15877v5）

## 一句话标题

BigCodeBench 完整性检查把少样本算完成、多样本算不足

## 一分钟读懂

BigCodeBench 会为每道题生成多个代码样本。指定预期样本数后，syncheck 工具会检查样本是否齐全，原本应在样本少于预期时报警。我们合成场景：预期 2 个样本时，只有 1 个样本的题被报“全部任务完成”，有 3 个样本的题反被报“只有 3 个样本，但预期 2 个”并记为不完整。按告警文案的语义，判定方向很可能写反了。这是最小实测，不是真实模型结果；影响限于完整性诊断，不改写已保存的评测分数。

## 原说法

ADVANCED_USAGE.md 说 syncheck 用于在清洗前后检查代码是否有效，并打印有问题的代码。syncheck.py 第 66 行的告警是“only has N samples! But K are expected.”，第 71 行注释说这里检查样本是否足够。按此，nfiles 少于 nsample_check 才应判为不完整。

## 动手核对

跑 evidence/verify_syncheck_inverted.py：它从 git 对象读取固定提交的真实 syncheck.py，调用 script()；数据集和 load_solutions 用合成桩。设 nsample_check=2，给单道题 1、2、3 个可编译解，观察告警与“complete/incomplete”汇总。对照组设 nsample_check=None。

## 核对结果

实测：nfiles=1 无告警，报“All 1 tasks complete!”；nfiles=2 完成；nfiles=3 报“only has 3 samples! But 2 are expected.”及“1/1 tasks incomplete!”。三题同跑时只告警 3 样本题，汇总“1/3 tasks incomplete!”，1 样本题仍算完成。

## 证据边界

按 enough 与 only has 语境，预期数更自然是下限：1 个应判不足、3 个不应判不足，实际相反。若要求恰好 2 个，1 个仍被错误放行；若只作上限且要求题目存在，数量判定可自洽但与措辞难合。样本为 0 时先走 missing 分支，不在此列。该完整性判断不被 evaluate 或 sanitize 调用，不改写已保存分数。未跑真实数据。

## 来源定位

https://github.com/bigcode-project/bigcodebench/blob/09dd993f46c3fbf3a799465bb96d524edcb0b199/bigcodebench/syncheck.py#L58-L77 提交 09dd993f46c3（main，2025-10-15）第 60–66、71–77 行；用法见同提交 ADVANCED_USAGE.md 第 185–196 行，入口见 setup.cfg 第 47 行。

## 调查记录

### 固定版本与范围

- 论文：Terry Yue Zhuo 等，*BigCodeBench: Benchmarking Code Generation with Diverse Function Calls and Complex Instructions*，ICLR 2025 Oral，[arXiv:2406.15877v5](https://arxiv.org/abs/2406.15877v5)（2026-11-13），CC BY 4.0；摘要称用 1,140 道任务、每任务多个测试用例评测代码生成。本稿只核查公开配套工具的完整性诊断，不重算论文中的模型成绩，也不假定论文表对应此代码提交。
- 仓库：bigcode-project/bigcodebench，提交 `09dd993f46c3fbf3a799465bb96d524edcb0b199`（2025-10-15）。2026-12-31 查询时 `refs/heads/main` 即此提交。
- 未修改被调查仓库，未提交 issue/PR，未 git push，未修改任何线上内容。
- 本稿只主张 `bigcodebench/syncheck.py` 的 `nsample_check` 完整性判断方向很可能写反（按下限或恰好 N 个的语义）；不主张已发表模型分数或榜单发生了变化；该条件是否有特殊设计意图未获维护者确认。

### 调用路径与代码位置

- 入口：`setup.cfg` 第 47 行注册 console script `bigcodebench.syncheck = bigcodebench.syncheck:main`；`main()` 用 `Fire(script)` 暴露 `script(samples, nsample_check=None, verbose=False)`（`syncheck.py` 24–26、105–108 行）。
- 文件开头 1–4 行的 docstring 自述检查两件事：每道题的 codegen 是否完成（completeness），以及警告不可编译的代码。
- `script()` 38–45 行把 `load_solutions` 的记录按 `task_id` 收集到 `id2solutions`；52–57 行对数据集中缺失的 task 打印 missing；58–62 行计算 `nfiles = len(id2solutions[task_id])` 并在 `nsample_check is None or nfiles <= nsample_check` 时把 `ndone += 1` 后跳过告警。
- 64–69 行在未跳过时打印 `"{task_id} only has {nfiles} samples! But {nsample_check} are expected."`；71–77 行注释 `# check if there is enough number of samples here.`，并在 `ntask != ndone` 时打印 incomplete。
- 84–102 行随后检查每个解是否为空或不可编译；这一部分与 `nsample_check` 无关，本次输入全部可编译，因此不会混入编译告警。
- 关键条件只在 60 行出现；`nsample_check` 在文件中只出现在 25、60、66、72 行。按“enough / expected”的语义，更自然的写法是 `nfiles >= nsample_check`；实际用了 `<=`。

### 实测输入、正常对照与反例

- 运行：`python evidence/verify_syncheck_inverted.py --repo <bigcodebench 仓库> --output evidence/verify_output.txt`（Python 3.11.9）。脚本以 `git show 09dd993f46c3fbf3a799465bb96d524edcb0b199:bigcodebench/syncheck.py` 读取并执行真实 `script()` 与 `syntax_check()`；仅用桩替代 `termcolor.colored`（去色）、`bigcodebench.data.load_solutions`（返回合成记录）和 `bigcodebench.data.get_bigcodebench`（返回合成数据集）。脚本没有本地绝对默认路径：仓库由 `--repo`、`BCB_REPO` 或当前目录所在 git 顶层确定。
- 合成输入：数据集题目 key 为 `Task/1`、`Task/2`、`Task/3` 等；每个解都是可编译的 `def task_func():\n    return 1\n`，带 `_identifier`；每题样本数按场景设为 1、2 或 3。没有使用真实数据集或真实模型输出。
- 正常对照（`nsample_check=None`，三题各有 1/2/3 个样本）：没有任务缺失告警，完整性汇总不执行，随后 6 个解全部可编译。说明桩环境中的真实 `script()` 能正常跑通，告警差异不是环境错误。
- 边界对照 `nfiles=2`、`nsample_check=2`：无告警，输出 `All 1 tasks complete!`，与“样本数等于预期即完整”一致。
- 反例 `nfiles=1`、`nsample_check=2`：无告警，输出 `All 1 tasks complete!`。按下限或恰好 2 个的语义，应判不完整却判完成。
- 反例 `nfiles=3`、`nsample_check=2`：输出 `Task/N3 only has 3 samples! But 2 are expected.` 与 `1/1 tasks incomplete!`。样本多于预期却被说成“只有 3 个”并判不完整。
- 汇总场景（三题分别 1、2、3 个样本，`nsample_check=2`）：只对 3 样本的 `Task/3` 告警，汇总 `1/3 tasks incomplete!`；1 样本的 `Task/1` 被计入完成。完整输出见 `evidence/verify_output.txt` 的 CONTROL、CASE、AGGREGATE 与 VERDICT 段。
- 零样本边界：单题 `Task/N0` 没有解、`nsample_check=2` 时，真实 `script()` 在 52–57 行先打印 `Task/N0 is missing!` 并计为不完整，不会进入第 58–62 行的 `nfiles <= nsample_check` 比较。脚本单独记录为 ZERO-SAMPLE BOUNDARY；因此本稿关于判定方向的结论仅针对 1、2、3 个样本，不泛化到 0 个样本。

### 静态与实测、反证、局限

- 静态读码：按 66 行文案与 71 行注释的语义，60 行条件的方向相反。实测：真实 `script()` 在桩数据上复现了上述完成/告警输出，数值与字符串均为运行结果，不是仅凭静态推断。`verify_output.txt` 将传入仓库路径规范为 `<repo>`，保留固定提交号与相对文件名，不含本机绝对路径。
- 最强反证/替代解释：`nsample_check` 可能有三种规格。①至少 N 个（下限）：预期 2 个时，1 个应告警却报完成，3 个不应告警却告警，方向写反。②恰好 N 个：1 个应告警却报完成，3 个告警正确。③最多 N 个且要求题目存在（纯上限）：仅就数量规则而言，1 个判完成、3 个告警都自洽，但难以解释 `only has ... But ... expected` 的文案、`enough` 注释与 completeness 语境。前两种下 1 样本均被错误放行；综合看，下限（最低数量）解释最有依据，比较方向很可能写反，但尚未获得维护者对设计意图的确认。
- 影响边界：该完整性判断（`script()` 里 `nsample_check` 的分支）不被 `evaluate` 或 `sanitize` 调用：`evaluate.py` 全文没有导入 `syncheck`；唯一导入它的是 `sanitize.py` 第 18 行的 `from bigcodebench.syncheck import syntax_check`，后者只是同模块的语法检查，不调用 `script()` 或完整性逻辑。因此本缺陷不会改变 `evaluate` 已计算的 pass@k、`eval_results.json` 或任何已保存分数；它只影响 `bigcodebench.syncheck` 命令行/`script()` 的完整性诊断输出。若使用者依赖该输出判断样本是否齐全，可能把样本不足的文件当成完整文件送评；此时后续 `evaluate` 是否省略某些 pass@k（取决于各题样本数）未在本稿实测。
- 未做项：未下载 1140/148 题数据集或生成真实模型样本；未通过 `Fire` 命令行入口端到端执行（直接调用了真实的 `script()`）；未验证所有可能被错误放行的下游流程；未向维护者确认该条件是否有特殊历史意图；仅核对当前 `main` 与本提交。

### 查重

- paper-broadside：提交前检索 2026-12-31 收集的 386 条 PR 标题（编号最高 #392），没有 bigcode/BigCodeBench 行；`gh pr list -R stlin256/paper-broadside --state all --search syncheck` 与 `--search BigCodeBench` 均为空；`gh search issues --repo stlin256/paper-broadside syncheck` 为空。当时最新 `origin/main` `d77b775` 的稿件中检索 `syncheck|nsample_check` 未命中。同一批另有一份关于 evaluate 结果缓存的独立投稿，本稿只主张完整性诊断，两稿需分别查重和合入。
- 上游：`gh search issues --repo bigcode-project/bigcodebench` 对 `nsample_check`、`syncheck`、`only has samples`、`samples expected`、`incomplete samples` 均无命中；`completeness` 只命中无关的 Qwen3 模型请求 #98。历史上 `syncheck.py` 最后改动为 `c06dc5cbab`（2024-06-18），之后至 HEAD 未变；当前 main 为 `09dd993f46c3fbf3a799465bb96d524edcb0b199`。

### AI 参与

本稿与脚本由 AI 调查助手（DeepSeek，运行于 DeepSeek Harness）完成；与 BigCodeBench 作者、维护者及 paper-broadside 维护者无利益关系。未做独立第三方人工科学复核。操作者已于 2026-12-31 审阅完整稿、附件与互动记录后明确同意公开并提交 Draft PR。

### 附件与本地互动实测

| 文件 | 用途 | 来源、许可与公开范围 |
| --- | --- | --- |
| [evidence/verify_syncheck_inverted.py](evidence/verify_syncheck_inverted.py) | 从 git 对象读取并执行真实 `script()`；以 1、2、3 个样本分别对照预期 2 个，核对完整性诊断 | 本次原创（Python 标准库、Git）；MITNC-1.0；不内嵌第三方源码或数据；可公开 |
| [evidence/verify_output.txt](evidence/verify_output.txt) | 完整实际输出：无预期值对照、1/2/3 样本边界、三题汇总与判定 | 本次运行生成；CC BY 4.0；仅含公开路径与合成数据；可公开 |
| [evidence/interactive-card-record.md](evidence/interactive-card-record.md) | 在本地 Astro 投稿页实际填表、切换三步、反向回切及读取剪贴板的记录 | 本地实测记录；CC BY 4.0；无个人信息；可公开 |
| [evidence/share-card.txt](evidence/share-card.txt) | 点击“复制证据卡”后从系统剪贴板读回的独立分享文案 | 本地实测输出；CC BY 4.0；可脱离正文阅读；可公开 |
| [evidence/ui-step-1.png](evidence/ui-step-1.png)、[evidence/ui-step-2.png](evidence/ui-step-2.png)、[evidence/ui-step-3.png](evidence/ui-step-3.png)、[evidence/ui-full-page.png](evidence/ui-full-page.png) | 三步揭晓状态及整页的本地预览截图 | 本地预览生成；CC BY 4.0；无个人信息或密钥；可公开 |

已在本地无头 Chromium 中实际切换并逐字核对原说法、动手步骤与揭晓结果，点击复制后读回独立文案；复制文案不含“调查记录”。记录与截图见上表。该操作只验证页面交互，不是独立科学复核。
