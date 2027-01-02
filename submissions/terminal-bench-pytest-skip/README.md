# [新主张] arXiv:2601.11868 · Terminal-Bench 旧版解析器把 1 项通过、4 项跳过读成 5 项通过

## 一句话标题

Terminal-Bench 旧任务把跳过测试计为通过，按 2.0 标准不合格

## 一分钟读懂

Terminal-Bench 用终端任务和自动测试评估智能体。论文 §2.3 要求测试当且仅当状态可接受时通过；以此标准回看旧任务 get-bitcoin-nodes。解析器实测：1 项通过、4 项跳过的 pytest 摘要被 PytestParser 判成 5 项通过，_is_resolved 为 True。按源码推演，启动空转 bitcoin_service.py 进程、4 项接口测试因服务未就绪跳过后，整题可判解决。该题不在 2.0 的 89 题中，不是复核主表成绩。

## 原说法

论文 §2.3 用 Specificity 与 Integrity 要求测试当且仅当容器状态可接受时通过、且不得走捷径。我们用这把尺回看 registry 登记的旧任务 get-bitcoin-nodes；它不在论文 2.0 的 89 题中，共 5 项 pytest 检查，harness 以 all(PASSED) 判解决。

## 动手核对

打开 terminal_bench/parsers/pytest_parser.py 与 harness/harness.py，运行附件 audit.py；或把一次真实 pytest 摘要（1 passed, 4 skipped）交给 PytestParser.parse，再用 harness 的 _is_resolved 看结果。猜一猜：解析器和判定函数会认为任务解决了吗？

## 核对结果

实测：1 passed, 4 skipped 输出被 PytestParser 解析为 5 个 PASSED，_is_resolved=True；全通过=True，4 项失败=False，空摘要 {} 的 all([])=True。任务推演：空转 bitcoin_service.py 过检查，4 个 fixture 测试端口失败后 skip；未跑原容器。

## 证据边界

解析器摘要实测，未跑 Docker/原题 harness；任务判分仅为源码推演，未跑原容器。这是用 2.0 标准回看 0.1.x 旧任务，该题不在 89 题中，不能据此说 2.0 成绩有误；0.1.0 限<0.2.4，固定提交 0.2.18。作者或视 skipped 为非失败；登记配置写 60 秒，10 次等待共 50 秒，另加请求/准备耗时，也可能先超时。

## 来源定位

https://arxiv.org/abs/2601.11868v1 论文 §2.3、附录 H；registry https://github.com/laude-institute/terminal-bench/blob/d28711d0da2675d0bb1d56de45ae5df6082438a3/registry.json：0.1.1→91e10457 的 tasks/get-bitcoin-nodes/task.yaml，0.1.0→5540a731 的 dataset 同路径；测试同归档 test_outputs.py（10–45 行，023b0ab7…），配置均 60 秒，run-tests.sh 异于归档 180 秒版；解析器见 pytest_parser.py 19–35、71–97 行与 harness.py 536–542 行。

## 调查记录

### 核查对象与版本

- 论文：Terminal-Bench: Benchmarking Agents on Hard, Realistic Tasks in Command Line Interfaces，arXiv:2601.11868v1（2026-01-17；ICLR 2026 会议论文）。§2.3 的验收标准写明：任务“well-specified”要求 unit tests 当且仅当容器最终状态可接受时通过，并要求 Integrity，不能让智能体靠不存在的真实工作捷径“cheat”。本稿是**用 2.0 的验收标准回看 registry 登记的旧任务**，不是复核论文主表。
- 代码：laude-institute/terminal-bench 主分支提交 d28711d0da2675d0bb1d56de45ae5df6082438a3（2026-07-10，`pyproject.toml` 版本 0.2.18）。核对文件：`terminal_bench/parsers/pytest_parser.py`（SHA-256 1f2ce1f5…）、`terminal_bench/harness/harness.py`（8e66294f…）、`original-tasks/get-bitcoin-nodes/tests/test_outputs.py`（023b0ab7…）、`original-tasks/get-bitcoin-nodes/task.yaml`（cb87979a…）、`original-tasks/get-bitcoin-nodes/run-tests.sh`（bf593802…）、`registry.json`（c485cf43…）。复核脚本逐个下载并核对完整 SHA-256；完整哈希见脚本。
- 数据集版本与对应关系：`registry.json` 的 `terminal-bench-core` 0.1.0 与 0.1.1 的 `task_id_subset` 都包含 `get-bitcoin-nodes`，且分别指向不同的历史提交：
  - **0.1.1**：指向提交 `91e10457b5410f16c44364da1a34cb6de8c488a5` 的 `tasks/get-bitcoin-nodes/task.yaml`（SHA-256 `cb5f3974…`）。配置 `max_test_timeout_sec: 60.0`，要求 `terminal_bench_version: >=0.2.4`；`tests/test_outputs.py` 为 `023b0ab7…`，与归档副本相同；`run-tests.sh` 为 `00a02749…`，与归档版 `bf593802…` 不同（registry 版只 `pip install pytest requests psutil` 后运行 `pytest $TEST_DIR/test_outputs.py -v -rA`，归档版用 uv 安装固定版本）。
  - **0.1.0**：指向提交 `5540a73173a3ab90bf9fc7f8106fddb4fba6bd5e` 的 `dataset/tasks/get-bitcoin-nodes/task.yaml`（SHA-256 `e7d8de4f…`）。配置同样写 60 秒，要求 `terminal_bench_version: >=0.2.1,<0.2.4`；测试同为 `023b0ab7…`，运行脚本同为 `00a02749…`。
  - **归档原任务**：固定提交 d28711d0… 的 `original-tasks/get-bitcoin-nodes/task.yaml`（SHA-256 `cb87979a…`）写 `max_test_timeout_sec: 180.0`，运行脚本 `bf593802…` 用 uv 加固定依赖。
- 版本含义：附录 H 的 Terminal-Bench 2.0 89 题列表不含 `get-bitcoin-nodes`；本稿不把影响外推到 2.0 主表。固定提交 d28711d0… 的 `pyproject.toml` 版本是 **0.2.18**，不满足 0.1.0 的 `<0.2.4` 限制，因此不能直接说这份当前代码复现了 0.1.0 的完整评测环境；0.1.1 的 `>=0.2.4` 则与 0.2.18 相容。本稿实际运行的是固定提交的解析器与 `_is_resolved`，不是任何版本的完整容器评分。

### 代码路径与最小样例

1. **解析器把 SKIPPED 当 PASSED**
   - `pytest_parser.py` 第 19–35 行：`PytestTestStatus.to_test_status()` 将 `PASSED`、`XFAIL`、`SKIPPED` 一律返回 `UnitTestStatus.PASSED`。
   - 第 42–80 行：解析 `short test summary info` 后的每一行；`status = parts[0]` 命中枚举后，`test_name = test_path.split("::", maxsplit=1)[-1]`，遇到 SKIPPED 时 `test_path` 是类似 `[1] test_outputs.py:10: 原因` 的文本，仍被当作一个键写入结果字典，值为 `PASSED`。
   - 第 82–97 行：按 `=+\s*short test summary info\s*=+` 截取摘要；若摘要存在但没有任何状态行，返回空字典 `{}`。

2. **harness 用全称判断，空字典也为真**
   - `harness.py` 第 536–542 行：`_is_resolved(parser_results)` 先检查 `parser_results is None`，随后返回 `all(result == UnitTestStatus.PASSED for result in parser_results.values())`。对非空字典，只要有任意 FAILED 就是 False；对空字典 `{}`，`all([])` 为 True；对全为 PASSED 的字典也为 True。
   - 复核脚本用 `ast` 从固定提交的 `harness.py` 中提取 `_is_resolved` 原函数并执行，没有改写逻辑。

3. **get-bitcoin-nodes 的跳过路径**
   - 归档 `original-tasks/get-bitcoin-nodes/task.yaml` 第 2–61 行要求创建 `/app/bitcoin_service.py`，实现 `/block/<hash>`、`/transaction/<txid>`、`/status` 等 Flask 接口，并在后台运行；`parser_name: pytest`。归档配置写 `max_test_timeout_sec: 180.0`，但 registry 0.1.0/0.1.1 指向的两份配置均写 `60.0`，且其中的运行脚本与归档版不同。
   - `tests/test_outputs.py` 第 10–28 行：模块级 fixture `service_ready` 对 `http://localhost:5000/status` 最多尝试 10 次，每次失败后 `time.sleep(5)`；10 次后 `pytest.skip("Bitcoin service does not appear to be running")`。10 次休眠共约 50 秒，另有 HTTP 请求失败等待与环境准备耗时；这已接近 60 秒的 registry 配置，是否先触发超时本次未实测。
   - 第 31–45 行：`test_service_process_running` 只遍历进程，检查是否有 `python` 进程的命令行包含 `bitcoin_service.py`，命中即 `assert True` 并 return。
   - 第 48 行起：`test_service_responding`、`test_block_endpoint`、`test_transaction_endpoint`、`test_error_handling` 四个测试都依赖 `service_ready` fixture；fixture 跳过时它们全部 skipped。
   - 源码推演：在不先触发 60 秒超时的前提下，让 `/app/bitcoin_service.py` 是一个后台 sleep 进程（不监听 5000 端口），进程检查通过，其余 4 项因 fixture 跳过；解析器返回 5 个 PASSED，`_is_resolved` 返回 True。没有实现任何接口也能判解决。

4. **最小实测（摘要层）与任务判分推演**
   - 本机用 pytest 9.2.0 构造 5 个测试的最小文件：1 个直接 pass，4 个依赖一个会 `pytest.skip` 的 module fixture；运行 `python -m pytest -v -rA`，摘要行是 `1 passed, 4 skipped`。脚本先解析输入计数，确认 `passed=1, skipped=4`。
   - 把这段真实 pytest 摘要交给固定提交的 `PytestParser.parse`：解析结果长度为 5，5 个值全部为 `UnitTestStatus.PASSED`（第 1 个为规范测试名，另外 4 个为带 `[1] ...原因` 的跳过行键）。把该字典交给从 `harness.py` 提取的 `_is_resolved(None, results)`：返回 `True`。
   - 边界：5 项全通过摘要解析为 5 项全 PASSED，`_is_resolved` 返回 `True`；1 项通过加 4 项失败的摘要解析为 5 项、含 FAILED，`_is_resolved` 返回 `False`；空摘要 `=== short test summary info ===\n` 的解析结果是空集合 `{}`，`all([])` 为 `True`，`_is_resolved` 也返回 `True`。以上均写入 `audit.py` 的断言并在本次运行中通过。
   - **区分**：解析器、输入计数、结果数量与 `_is_resolved` 为实际运行；任务层面的“空转进程通过进程检查、4 个 fixture 跳过”仅是依据固定提交 `test_outputs.py` 与 `task.yaml` 的源码推演，本次没有构建 Docker、启动原题容器或运行完整 harness。

### 反证、替代解释与未做实验

- 反证检查：若任一测试为 FAILED / ERROR / XPASS，解析器返回 FAILED，`_is_resolved` 为 False；若没有 `short test summary info` 标记，`PytestParser.parse` 抛 ValueError 并被 harness 记为解析失败（不判解决）。因此不是所有输入都通过。
- 替代解释：作者可能认为 skipped/xfail 在 pytest 语义下不算失败，按“全部通过”即无失败处理；但任务文档把 5 个检查列为验证服务可用性的测试，fixture 跳过发生在服务未启动时，与“测试通过当且仅当状态可接受”直接冲突。运行环境也可能先超时：登记配置的 `max_test_timeout_sec` 只有 60 秒，而 10 次休眠已共 50 秒，尚未计 HTTP 请求失败等待与安装/环境准备；若超时先发生会记为 TEST_TIMEOUT，从而掩盖该路径。归档版写 180 秒，但 0.1.0/0.1.1 的配置都是 60 秒；本次未实测容器总耗时。另有版本限制：0.1.0 要求 `terminal_bench_version <0.2.4`，固定提交是 0.2.18，不能把当前解析器的实测结果直接当作 0.1.0 完整评测环境的复现。
- 影响范围：core 0.1.0/0.1.1 中包含该任务；论文主表 89 题不含该任务，故不能推算论文 2.0 表格或排名变化，也未发现公开逐题日志能说明历史评测是否触发。仓库另有旧任务 `word2vec-from-scratch` 含 `pytest.skip`（第 270 行附近），但同文件还有多项不跳过的检查，未把它计入本发现。
- 公开处理查询：`registry.json`、`submissions/` 与 205 条当前开放 PR 标题中检索 Terminal-Bench / arXiv:2601.11868 未命中；用 gh 检索 laude-institute/terminal-bench Issues 的 skip pytest、is_resolved、PytestsParser、skipped、bitcoin、all([])，均未返回结果；未联系作者或维护者。

### 附件与许可

- [audit.py](evidence/audit.py)：本次编写并实际运行的复核脚本。它从固定提交下载并校验文件，生成最小 pytest 输出，核对输入计数与结果数量，调用仓库原 `PytestParser`，提取并执行原 `_is_resolved`，并验证 5 项全通过、4 项失败、空摘要 `all([])` 的边界；同时拉取 registry 0.1.0/0.1.1 指向的配置、测试和运行脚本，核对版本对应与 60/180 秒差异。唯一第三方依赖 pytest（生成输出；不可用时使用脚本内保存的 pytest 9.2.0 输出）；另用 packaging 检查版本约束。来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- [interaction-record.md](evidence/interaction-record.md)：本地预览互动卡、逐步切换与复制证据卡的实际记录，由 AI 助手在本地浏览器操作并记录；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- [copied-evidence-card.txt](evidence/copied-evidence-card.txt)：本地预览卡点击“复制证据卡”得到的纯文本，用于脱离正文检查；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- 第三方材料（论文、Terminal-Bench 源码、任务测试、registry.json）未打包，仅通过固定提交链接引用并保留各自原权利。论文引文仅限 §2.3 的验收标准短句与任务名称。

### AI 参与与利益关系

本稿由 AI 助手（豆包工作模式 / Doubao Work 当前会话模型）辅助检索论文和仓库、定位代码路径、构造最小 pytest 样例、编写并运行复核脚本、在本地浏览器操作互动卡并起草全文；实际使用的工具包括 GitHub CLI、Python 3.12、pytest 9.x、Node/Astro 本地预览与 Playwright 驱动的 Chromium。底层模型版本号未在本环境提供。AI 不是作者、未联系论文作者或维护者、无利益关系。操作者在收到核对包前已指示继续选一篇并提交 PR；本稿将保持 Draft，待操作者核对后在 PR 中确认。

### 修订记录（维护者反馈后）

2027-01-01 根据维护者意见修订：标题、导读和结论收窄为“用 2.0 标准回看 registry 登记的 0.1.x 旧任务”，明确不是复核 2.0 主表；区分解析器摘要实测与任务判分源码推演，补上 5 项全通过、4 项失败、空摘要 `all([])` 的显式断言与输入/结果计数；补齐 registry 0.1.0/0.1.1 的提交与文件对应（60 秒配置、相同测试、不同运行脚本、0.1.0 要求 `<0.2.4` 而固定提交为 0.2.18）；把 60 秒超时替代解释同步写入证据边界；补充 AI 工具与模型。解析器与 `_is_resolved` 的复核实测沿用固定提交 d28711d0…；未运行原题容器。新提交 SHA 与本人确认记录见 PR 正文。

2027-01-01 第二轮按维护者意见：PR 标题和 README 首行统一收窄为“旧版解析器把 1 项通过、4 项跳过读成 5 项通过”；任务层面仍保留“60 秒内未超时”才可能走到判定的条件（见证据边界与调查记录），未把空壳服务推演写成已实测过关。三件附件与互动卡未改，沿用上一版的确认。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/laude-institute/terminal-bench/blob/d28711d0da2675d0bb1d56de45ae5df6082438a3/terminal_bench/parsers/pytest_parser.py#L19-L26
定位 v0.2.18（提交 d28711d0…）pytest_parser.py 第 19–26 行，to_test_status
批注 同一 case 分支把 PASSED、XFAIL、SKIPPED 都返回为 UnitTestStatus.PASSED；未改返回值和固定版本。
~~~
    def to_test_status(self) -> UnitTestStatus:
        match self:
            case (
                PytestTestStatus.PASSED
                | PytestTestStatus.XFAIL
                | ⟦PytestTestStatus.SKIPPED⟧
            ):
                return UnitTestStatus.PASSED
~~~
