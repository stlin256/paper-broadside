# [新主张] arXiv:2601.11868 · Terminal-Bench 把跳过的测试计为通过，空壳 Bitcoin 服务也能过关

## 一句话标题

Terminal-Bench 跳过的测试算通过，空壳 Bitcoin 服务也能过关

## 一分钟读懂

Terminal-Bench 用终端任务和自动测试评估智能体。terminal-bench-core 0.1.1 的 get-bitcoin-nodes 题要求写一个真实的比特币查询服务；若只启动名为 bitcoin_service.py 的空转 Python 进程，进程检查会通过，4 项接口测试等待约 50 秒后跳过。仓库解析器把 skipped 当 passed，整题会被判解决。这说明该题测试分不清空壳与真服务；不能据此说 2.0 的 89 题成绩已受影响。

## 原说法

论文 §2.3 要求任务满足 Specificity 与 Integrity：测试应“当且仅当”容器状态可接受时通过，且不得靠捷径作弊。registry.json 把 get-bitcoin-nodes 列入 terminal-bench-core 0.1.0/0.1.1；共 5 项 pytest 检查，harness 以 all(PASSED) 判解决。

## 动手核对

打开 terminal_bench/parsers/pytest_parser.py 与 harness/harness.py，运行附件 audit.py；或把一次真实 pytest 输出（1 项 PASSED、4 项 SKIPPED）交给 PytestParser.parse，再用 harness 的 _is_resolved 判据检查。猜一猜：任务会被判解决吗？

## 核对结果

解析器实测：PytestParser 把 4 条 SKIPPED 都映射为 PASSED，5 个结果全为 PASSED，_is_resolved 返回 True。按任务源码，空转的 bitcoin_service.py 进程能让进程检查通过，而端口请求失败后，依赖 fixture 的 4 个测试 pytest.skip；整题可被判成功。

## 证据边界

解析器实测用本机 pytest 输出和固定提交的 PytestParser；未构建 Docker 或运行原题 harness。get-bitcoin-nodes 属于 terminal-bench-core 0.1.0/0.1.1，不在论文附录 H 的 89 个 2.0 任务中，不能据此说 2.0 成绩有误；也不知历史评测是否出现空壳进程。

## 来源定位

https://arxiv.org/abs/2601.11868v1 论文 §2.3（Specificity、Integrity）与附录 H；代码 https://github.com/laude-institute/terminal-bench/tree/d28711d0da2675d0bb1d56de45ae5df6082438a3 的 terminal_bench/parsers/pytest_parser.py 第 19–35、71–97 行，harness/harness.py 第 536–542 行，original-tasks/get-bitcoin-nodes/tests/test_outputs.py 第 10–45 行、task.yaml 与 registry.json。

## 调查记录

### 核查对象与版本

- 论文：Terminal-Bench: Benchmarking Agents on Hard, Realistic Tasks in Command Line Interfaces，arXiv:2601.11868v1（2026-01-17；ICLR 2026 会议论文）。§2.3 的验收标准写明：任务“well-specified”要求 unit tests 当且仅当容器最终状态可接受时通过；并要求 Integrity，不能让智能体靠不存在的真实工作捷径“cheat”。
- 代码：laude-institute/terminal-bench 主分支提交 d28711d0da2675d0bb1d56de45ae5df6082438a3（2026-07-10）。核对文件：`terminal_bench/parsers/pytest_parser.py`（SHA-256 1f2ce1f5…）、`terminal_bench/harness/harness.py`（8e66294f…）、`original-tasks/get-bitcoin-nodes/tests/test_outputs.py`（023b0ab7…）、`task.yaml`（cb87979a…）、`registry.json`（c485cf43…）。复核脚本逐个下载并核对完整 SHA-256；完整哈希见脚本。
- 数据集版本：`registry.json` 的 `terminal-bench-core` 0.1.0 与 0.1.1 的 `task_id_subset` 都包含 `get-bitcoin-nodes`。论文附录 H 的 Terminal-Bench 2.0 89 题列表不含 `get-bitcoin-nodes`；本稿将其明确限定为仓库保留并在 registry 登记的 core 0.1.x 任务，不把影响外推到 2.0 主表。

### 代码路径与最小样例

1. **解析器把 SKIPPED 当 PASSED**
   - `pytest_parser.py` 第 19–35 行：`PytestTestStatus.to_test_status()` 将 `PASSED`、`XFAIL`、`SKIPPED` 一律返回 `UnitTestStatus.PASSED`。
   - 第 42–80 行：解析 `short test summary info` 后的每一行；`status = parts[0]` 命中枚举后，`test_name = test_path.split("::", maxsplit=1)[-1]`，遇到 SKIPPED 时 `test_path` 是类似 `[1] test_outputs.py:10: 原因` 的文本，仍被当作一个键写入结果字典，值为 `PASSED`。
   - 第 82–97 行：按 `=+\s*short test summary info\s*=+` 截取摘要；若摘要存在但没有任何状态行，返回空字典 `{}`。

2. **harness 用全称判断，空字典也为真**
   - `harness.py` 第 536–542 行：`_is_resolved(parser_results)` 先检查 `parser_results is None`，随后返回 `all(result == UnitTestStatus.PASSED for result in parser_results.values())`。对非空字典，只要有任意 FAILED 就是 False；对空字典 `{}`，`all([])` 为 True；对全为 PASSED 的字典也为 True。
   - 复核脚本用 `ast` 从固定提交的 `harness.py` 中提取 `_is_resolved` 原函数并执行，没有改写逻辑。

3. **get-bitcoin-nodes 的跳过路径**
   - `task.yaml` 第 2–61 行要求创建 `/app/bitcoin_service.py`，实现 `/block/<hash>`、`/transaction/<txid>`、`/status` 等 Flask 接口，并在后台运行；`parser_name: pytest`，`max_test_timeout_sec: 180.0`。
   - `tests/test_outputs.py` 第 10–28 行：模块级 fixture `service_ready` 对 `http://localhost:5000/status` 最多尝试 10 次，每次失败后 `time.sleep(5)`；10 次后 `pytest.skip("Bitcoin service does not appear to be running")`。最多等待约 50 秒。
   - 第 31–45 行：`test_service_process_running` 只遍历进程，检查是否有 `python` 进程的命令行包含 `bitcoin_service.py`，命中即 `assert True` 并 return。
   - 第 48 行起：`test_service_responding`、`test_block_endpoint`、`test_transaction_endpoint`、`test_error_handling` 四个测试都依赖 `service_ready` fixture；fixture 跳过时它们全部 skipped。
   - 于是只需让 `/app/bitcoin_service.py` 是一个后台 sleep 进程（不监听 5000 端口），进程检查通过，其余 4 项因 fixture 跳过；解析器返回 5 个 PASSED，`_is_resolved` 返回 True。没有实现任何接口也能判解决。

4. **最小实测**
   - 本机用 pytest 9.2.0 构造 5 个测试的最小文件：1 个直接 pass，4 个依赖一个会 `pytest.skip` 的 module fixture；运行 `python -m pytest -v -rA`，摘要行是 `1 passed, 4 skipped`。
   - 把这段真实 pytest 输出交给固定提交的 `PytestParser.parse`：得到 5 个键，值全部为 `UnitTestStatus.PASSED`（第 1 个为规范测试名，另外 4 个为带 `[1] ...原因` 的跳过行键）。
   - 把该字典交给从 `harness.py` 提取的 `_is_resolved(None, results)`：返回 `True`。同一个函数对空摘要 `=== short test summary info ===\n` 的解析结果 `{}` 也返回 `True`（`all([])`）。
   - 未构建 Docker，也未启动原题容器与真实 harness；任务测试中的进程检查和 fixture 跳过路径是根据固定提交源码逐行推演，解析器与 `_is_resolved` 为实际运行。

### 反证、替代解释与未做实验

- 反证检查：若任一测试为 FAILED / ERROR / XPASS，解析器返回 FAILED，`_is_resolved` 为 False；若没有 `short test summary info` 标记，`PytestParser.parse` 抛 ValueError 并被 harness 记为解析失败（不判解决）。因此不是所有输入都通过。
- 替代解释：作者可能认为 skipped/xfail 在 pytest 语义下不算失败，按“全部通过”即无失败处理；但任务文档把 5 个检查列为验证服务可用性的测试，fixture 跳过发生在服务未启动时，与“测试通过当且仅当状态可接受”直接冲突。也可能运行环境超时（apt/uv 安装加 50 秒等待超过 180 秒）会先记为 TEST_TIMEOUT，从而掩盖该路径；本次未实测容器总耗时。
- 影响范围：core 0.1.0/0.1.1 中包含该任务；论文主表 89 题不含该任务，故不能推算论文 2.0 表格或排名变化，也未发现公开逐题日志能说明历史评测是否触发。仓库另有旧任务 `word2vec-from-scratch` 含 `pytest.skip`（第 270 行附近），但同文件还有多项不跳过的检查，未把它计入本发现。
- 公开处理查询：`registry.json`、`submissions/` 与 205 条当前开放 PR 标题中检索 Terminal-Bench / arXiv:2601.11868 未命中；用 gh 检索 laude-institute/terminal-bench Issues 的 skip pytest、is_resolved、PytestsParser、skipped、bitcoin、all([])，均未返回结果；未联系作者或维护者。

### 附件与许可

- [audit.py](evidence/audit.py)：本次编写并实际运行的复核脚本。它从固定提交下载并校验 6 个文件，生成最小 pytest 输出，调用仓库原 `PytestParser`，提取并执行原 `_is_resolved`，检查任务源码与 registry 命中情况。唯一第三方依赖 pytest（生成输出；不可用时使用脚本内保存的 pytest 9.2.0 输出）。来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- [interaction-record.md](evidence/interaction-record.md)：本地预览互动卡、逐步切换与复制证据卡的实际记录，由 AI 助手在本地浏览器操作并记录；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- [copied-evidence-card.txt](evidence/copied-evidence-card.txt)：本地预览卡点击“复制证据卡”得到的纯文本，用于脱离正文检查；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- 第三方材料（论文、Terminal-Bench 源码、任务测试、registry.json）未打包，仅通过固定提交链接引用并保留各自原权利。论文引文仅限 §2.3 的验收标准短句与任务名称。

### AI 参与与利益关系

本稿由 AI 助手辅助检索论文和仓库、定位代码路径、构造最小 pytest 样例、编写并运行复核脚本、在本地浏览器操作互动卡并起草全文。AI 不是作者、未联系论文作者或维护者、无利益关系。操作者在收到核对包前已指示继续选一篇并提交 PR；本稿将保持 Draft，待操作者核对后在 PR 中确认。
