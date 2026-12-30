# 支持或独立复现 · AndroidWorld (ICLR 2025, arXiv:2405.14573v5)

## 一句话标题

AndroidWorld 信息检索：重复一个正确标题为何仍得满分？

## 一分钟读懂

AndroidWorld 用 116 个手机任务考智能体。以信息检索为例：题目问日历里有哪些活动，正确答案有 A、B、C 三个标题。评分代码先看回答项数对不对，再检查每个回答能否匹配某个正确标题，却不划掉已经匹配的项。于是回答“A、A、A”也能通过，模型是否真的找全三项被掩盖。本次复算只检查评分函数，不是模型实测。

## 原说法

论文 §1 把奖励定义为任务目标是否达成，§3.4 说奖励来自系统状态检查，§D.3 说信息检索题按题面格式和由初始状态生成的期望答案验证。题面要求列出全部标题，多个标题用逗号分隔；任务定义还写明列表按无序列表匹配。

## 动手核对

看固定提交的 proto_utils.py 第176–180行。设一道两标题题，期望是“Meet with Sam”和“Dentist appointment”；模型答“Meet with Sam, Meet with Sam”。先数回答项数，再逐项问：每个回答能否匹配某个期望标题？长度检查和这两次匹配都通过时，函数会返回什么？先记下答案再揭晓。

## 核对结果

用固定提交编译后的真实 proto、真实 check_agent_answer 复算：25 道信息检索题中 13 道要求逗号列表，6 道会生成 2–3 个互异期望项。这 6 道把首项重复到相同长度时均返回 True；正确列表也返回 True，漏一项并换成错误项返回 False。6/116 个任务受影响，7 道单答案列表题不受影响。

## 证据边界

可能解释是评分器只要求每项在期望集中有匹配、允许重复，但题面要求列出全部标题，任务定义又写明列表按无序列表匹配。只做了评分函数复算，未跑模拟器或模型，未查公开轨迹是否已触发，不能改写分数或排名；模糊匹配和未来参数化仍是变量。

## 来源定位

https://github.com/google-research/android_world/blob/55ddaf5edc6f6c25673aed343907d5b9dca66f84/android_world/task_evals/information_retrieval/proto_utils.py#L147-L180 固定提交55ddaf5的check_agent_answer第147–180行；同提交proto_utils.py第176–180行、task.proto第124–126行、information_retrieval.py第109–117行、tasks.textproto及task_metadata.json；论文arXiv:2405.14573v5 §3.4、§D.3。

## 调查记录

### 固定版本与公开讨论

- **论文**：Christopher Rawles et al., *AndroidWorld: A Dynamic Benchmarking Environment for Autonomous Agents*，[arXiv:2405.14573v5](https://arxiv.org/abs/2405.14573v5)（2025-04-06）。论文摘要称覆盖 116 个任务、20 个真实 Android 应用；§3.4 强调奖励来自系统状态，§D.3 说明信息检索题的初始化与验证由 protobuf 定义。
- **代码**：[google-research/android_world](https://github.com/google-research/android_world) 固定提交 [`55ddaf5edc6f6c25673aed343907d5b9dca66f84`](https://github.com/google-research/android_world/tree/55ddaf5edc6f6c25673aed343907d5b9dca66f84)（2026-10-23）。2026-12-30 通过 GitHub API 复查，仓库远端 main 已到 [`2482603`](https://github.com/google-research/android_world/commit/2482603679e6e0f021b71885a39cd22fb4676550)（2026-12-30），其 `proto_utils.py` 第 147–180 行仍是同一实现；本稿复算的固定提交 `55ddaf5` 仍受影响。
- **公开讨论**：代码库已有 [Issue #380](https://github.com/google-research/android_world/issues/380)（2026-09-23，作者 shaurya416），标题和正文报告同一成员匹配缺陷；截至 2026-12-30 该 issue 仍为 open、0 条评论。已有公开修复 PR：[PR #382](https://github.com/google-research/android_world/pull/382)（当前开放、未合并，关联上游问题 380）。本稿与该 PR 共享同一问题，当前固定提交 `55ddaf5` 仍受影响。**本投稿是对该公开问题的独立复核与登记，不是首次发现。** 本稿用编译后的真实 proto 与真实评分函数重新运行，而不是复制一份函数文本。
- **查重**：2026-12-30 在 `stlin256/paper-broadside` 的登记库 `registry.json` 和全部 PR 标题中检索 AndroidWorld、android_world、2405.14573，均无匹配；因此提交到 `kakaisjr/paper-broadside` 的新分支 `submission/androidworld-ir-duplicate-answer`。

### 评分器如何放行重复答案

[`proto_utils.check_agent_answer`](https://github.com/google-research/android_world/blob/55ddaf5edc6f6c25673aed343907d5b9dca66f84/android_world/task_evals/information_retrieval/proto_utils.py#L147-L180) 先把智能体回答按英文逗号切开并逐项 `strip`。第176–177行只检查回答项数是否等于期望项数，第178–180行随后返回：

```python
return all(
    any(comparator(x, y) for y in expected_answers) for x in type_cast_answers
)
```

内层 `any` 只问“这个回答能否匹配某个期望项”，外层 `all` 只问“每个回答都能匹配”。循环从不消费或划掉已经用过的期望项，也没有做二分图匹配或集合计数。因此，期望项为 2–3 个互异值时，同一个正确项重复 N 次会通过长度检查，并让每个回答都找到同一个匹配。

这不符合任务文件的约定。[`task.proto`](https://github.com/google-research/android_world/blob/55ddaf5edc6f6c25673aed343907d5b9dca66f84/android_world/task_evals/information_retrieval/proto/task.proto#L124-L126) 标明：期望答案是列表时，按**无序列表**做匹配。题面又要求“Answer with the titles only. If there are multiple titles, format your answer as a comma separated list.” 无序列表的相等应允许换序，但不允许把一个元素重复 N 次来替代 N 个互异元素。长度检查也说明评分器不是把回答当作普通集合（集合大小会变成 1）。

[`InformationRetrieval.is_successful`](https://github.com/google-research/android_world/blob/55ddaf5edc6f6c25673aed343907d5b9dca66f84/android_world/task_evals/information_retrieval/information_retrieval.py#L109-L117) 在 `check_agent_answer` 返回 `True` 时直接给该题 1.0，所以这是任务层可得满分的误判，不是只在调试函数中出现。

### 受影响任务与复算

证据脚本 [evidence/verify_ir_duplicate.py](evidence/verify_ir_duplicate.py) 在临时副本中编译 `state.proto`、`task.proto`，按 `InformationRetrievalRegistry` 的方法从 `tasks.textproto` 生成参数并调用真实 `proto_utils.initialize_proto`，随后直接调用真实 `proto_utils.check_agent_answer`。完整输出见 [evidence/verify_output.txt](evidence/verify_output.txt)。

- 固定提交的 `task_metadata.json` 有 **116** 个任务；`tasks.textproto` 有 **25** 个信息检索任务。
- 其中 **13** 道题面要求逗号分隔列表；按实际生成后的期望答案，**6** 道有多个答案，**7** 道只有 1 个答案。
- 6 道多答案题的期望数量分别为 3、2、3、3、3、2：`SimpleCalendarAnyEventsOnDate`、`SimpleCalendarEventsInNextWeek`、`TasksDueOnDate`、`TasksCompletedTasksForDate`、`TasksIncompleteTasksOnDate`、`SportsTrackerActivitiesOnDate`。这些任务的标题/活动类型字段使用 `_without_replacement`；脚本在 100 个种子下实际生成 600 组期望列表，未出现一个重复期望项，也没有改变期望数量。
- 对上述 6 道题逐一测试：完整正确列表 → `True`；把首项重复到相同长度 → `True`；把其中一个期望项换成不在期望集中的错误项 → `False`；只给一个答案 → `False`。7 道单答案列表题若重复成两项，因长度不符返回 `False`。

样例（种子 20261230 起顺次生成；完整值见输出）：

| 任务 | 期望项数 | 正确列表 | 首项重复 N 次 | 漏项换成错误项 | 只给首项 |
| --- | ---: | --- | --- | --- | --- |
| `SimpleCalendarAnyEventsOnDate` | 3 | `True` | **`True`** | `False` | `False` |
| `SimpleCalendarEventsInNextWeek` | 2 | `True` | **`True`** | `False` | `False` |
| `TasksDueOnDate` | 3 | `True` | **`True`** | `False` | `False` |
| `TasksCompletedTasksForDate` | 3 | `True` | **`True`** | `False` | `False` |
| `TasksIncompleteTasksOnDate` | 3 | `True` | **`True`** | `False` | `False` |
| `SportsTrackerActivitiesOnDate` | 2 | `True` | **`True`** | `False` | `False` |

例如脚本的样例输出中，`TasksDueOnDate` 实际生成期望 `['Plan team outing', 'Prepare agenda for weekly meeting', 'Participate in brainstorming session']`；回答“Plan team outing, Plan team outing, Plan team outing”被真实函数判 `True`，尽管后两个期望项从未出现。

### 影响范围、替代解释与修正条件

- **已确认**：上述 6 道信息检索题的真实评分函数会对“长度相同、只重复一个正确项”的回答返回 `True`，对应任务记 1.0；`True` 在 100 个种子 × 6 道题上共复现 600/600 次。
- **影响**：任何在这些题中输出“一个正确项重复 N 次”而不是完整列表的模型都会得到该题满分；错误被完整列表的占位长度掩盖。按静态规模计算，最多涉及 6/116 个任务（5.17%）；本稿没有重跑模型，因此**不知道已发表的模型运行是否触发、触发几次，也不能声称排行榜或论文分数发生变化**。
- **替代解释**：可以设想评分器有意只检查“每个输出都能在期望集中找到”，而不在意是否漏项。但任务文件明确称列表按无序列表匹配，题面要求列出全部标题，且长度检查并不把回答当集合；在期望项互异时，重复项必然对应至少一个漏项，因此“成员资格即可”的解释与公开约定不一致。若作者说明该题只要求返回正确项、允许重复并认可这种判法，则本记录应改为“题面与评分口径不一致”，而不是断言答案错误。
- **不适用范围**：单答案的 7 道逗号列表题受长度检查保护；其他非信息检索任务、其他域和 100 个种子以外的参数化未逐项验证。这里的 `True` 是评分函数结果，不是安卓模拟器上的整题运行结果。
- **修正方向**：把内层 `any` 改为消费式的一对一匹配（或在期望项互异时直接比较无序集合/多重集），并增加“`A, A` 对 `[A, B]` 应判错”的回归测试；现有 `proto_utils_test.py::test_check_agent_answer` 覆盖了正确列表、项数不符等，没有覆盖重复项。

### 复核方式

```bash
git clone https://github.com/google-research/android_world.git
git -C android_world checkout 55ddaf5edc6f6c25673aed343907d5b9dca66f84
python evidence/verify_ir_duplicate.py --repo ../android_world
```

依赖 Python 3.10+ 与 `protobuf==5.29.5`、`grpcio-tools==1.68.1`、`absl-py==2.1.0`。脚本会核对固定提交，复制到临时目录并在副本中编译 proto，再导入真实的上游函数；不改动传入的检出。若系统临时目录不可用，可加 `--work-dir` 指定一个已存在的可写目录。本次运行环境为 Windows / Python 3.11.14；未使用安卓模拟器、模型权重或 API 密钥。

### 附件清单

| 文件 | 用途 | 来源与许可 | 可公开范围 |
| --- | --- | --- | --- |
| [evidence/verify_ir_duplicate.py](evidence/verify_ir_duplicate.py) | 核对固定提交；编译真实 proto，生成 25 道信息检索题的参数，调用真实 `check_agent_answer` 复核重复答案、对照组与 100 个种子 | 本次独立编写的原创脚本（Python 标准库 + protobuf/grpcio-tools/absl），按仓库规则以 MITNC-1.0 提供；不内嵌或再分发 AndroidWorld 源码 | 完全公开，不含隐私、密钥或受限题目 |
| [evidence/verify_output.txt](evidence/verify_output.txt) | 在 commit `55ddaf5` 上运行脚本的完整输出（含文件 SHA-256、任务计数与复算结果） | 本次运行生成；按 CC BY 4.0 提供 | 完全公开，仅含公开任务名、公开标题样例与评分结果 |

### AI 参与与利益关系

本调查的选题、源码阅读、脚本编写、复算与草稿撰写由 AI 助手（DeepSeek）完成；与论文作者、AndroidWorld 维护者无利益关系。公开 PR 前由操作者核对正文、附件与预览并确认公开；尚未经过独立第三方人工科学复核。本投稿仅链接并动态读取公开源码，不再分发 AndroidWorld 源码副本；上游仓库为 Apache-2.0，论文为 CC BY 4.0。
