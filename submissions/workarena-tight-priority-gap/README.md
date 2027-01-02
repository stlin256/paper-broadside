# 新主张 · WorkArena++（arXiv:2407.05291v2；代码 main@e885130）

## 一句话标题

WorkArena 的「紧凑优先级」排程任务把 1 小时间隔判定成 24 小时

## 一分钟读懂

WorkArena 是 ServiceNow 上的网页智能体基准。一类任务要排变更请求日程：相邻两条最多隔 1 小时。默认生成器给两条请求抽风险 2、3（各持续 3、2 天），任务说明和协议都要求 1 小时；代码却只对 goal_type 恰为 tight 时按 1 小时查，tight priority 按 24 小时。种子 0 默认风险实测：隔 1 小时 1 秒，tight priority 通过、tight 拒绝；8 类可生成 48 组风险序列，均如此。未连实例或跑模型。

## 原说法

WorkArena++（arXiv:2407.05291v2）用多步企业工作流评测网页智能体。论文图 25（第 29 页）和仓库协议规定 tight 日程相邻请求不超过 1 小时；任务文案也约束 tight priority。代码第 98–105 行以 `"tight" in goal_type` 声明该变体采用 tight 设置。

## 动手核对

用默认生成器种子 0 得到两条变更请求：风险 2、3，各持续 3 天、2 天，影响均 2。将第二条开始设为第一条结束后 1 小时 1 秒；调用固定提交的 validate，再把同一数据 goal_type 改为 tight。还可试 24 小时、多 1 秒。脚本枚举 8 个类可生成的全部 48 组风险序列。猜哪组通过？

## 核对结果

实测种子 0 默认风险 [2,3]：tight priority 对 1 小时 1 秒返回 reward=1、stop=True，改 tight 返回 0。24 小时仍返回 1，多 1 秒才 0；48 组类—风险序列中同样 48/48。该比较在 2024-10-02 提交 d79032d 已存在。

## 证据边界

替代解释是 24 小时上限本就为 tight priority 设计；但同一输入仅改成 tight 就拒绝，且图 25、协议和文案都要求 1 小时，故难成立。实测是固定提交的函数级、未连服务、浏览器或模型；风险 4 不在默认类，影响幅度未测。

## 来源定位

https://github.com/ServiceNow/WorkArena/blob/e885130962f61fb64ac305497996a46cfc7d18f0/src/browsergym/workarena/tasks/compositional/manage_change_request_schedule.py#L195-L260 提交 e885130（main，2026-09-28）第 195、252 行；同提交 form.py 第 1575–1576 行、protocols.json 协议；论文 arXiv:2407.05291v2 图 25 第 29 页；2024-10-02 提交 d79032d 第 195 行。

## 调查记录

### 固定版本与材料

- 论文：Léo Boisvert 等，*WorkArena++: Towards Compositional Planning and Reasoning-based Common Knowledge Work Tasks*，[arXiv:2407.05291v2](https://arxiv.org/abs/2407.05291)（2025-02-05），CC BY 4.0；摘要称基准含 682 个真实知识工作流程任务，供网页智能体评测。本稿核查的是该仓库中的排程任务说明、协议与成功判定，不引用论文的实验分数。
- 仓库：ServiceNow/WorkArena，固定提交 `e885130962f61fb64ac305497996a46cfc7d18f0`（2026-09-28，main）。2026-12-31 用 GitHub API 查 main，HEAD 仍是该提交；另取公开提交 `d79032d28fa843e4a71c40c7f5fdebfe54a67d32`（2024-10-02）核对历史文件中已有同一比较。
- 脚本从 git 对象读取四个文件：manage_change_request_schedule.py（sha256 534a3f95…）、form.py（01c6a487…）、protocols.json（682d9391…）、curriculum.py（6659cf2e…），完整值见 evidence/verify_output.txt。脚本不内嵌、不转载第三方源码或受限数据。
- 没有使用 ServiceNow 账号、实例、浏览器或模型 API。

### 查重

- 检索 2026-12-31 收集的 386 条 paper-broadside PR 标题（编号最高 #392）：WorkArena/ServiceNow/BrowserGym 仅命中 WebArena 的三条记录（涉及 PR 142、131 等），无 WorkArena。
- gh pr list -R stlin256/paper-broadside --state all --search WorkArena / ServiceNow / BrowserGym：均为空。
- 当时最新 `origin/main`（d77b775dc3eeb3617988e9bf4e5c6a0451c5bc3a，2026-12-31）的 `submissions` 与 `data` 中，按 `workarena|servicenow|browsergym` 检索只命中 `submissions/webarena-url-exact/README.md`（其中提到 ServiceNow/webarena-verified，不是 WorkArena）。
- 线上 registry.json 抓取被截断，截断部分未见 WorkArena/ServiceNow；仅作补充，不作为穷尽证据。
- 上游 ServiceNow/WorkArena：gh issue list --state all 搜索 tight schedule、change request、validation、schedule、tight priority、spacing、max_difference、one hour、change request schedule，未找到本问题；可见相关项是 #94（mode 计算）与 #155（DeleteRecordTask 接受删除无关记录）等，不是本路径。开放 PR #157、#156、#153、#152、#148、#104、#96、#85、#83、#80、#36、#32 的文件清单均不含 manage_change_request_schedule.py；#148 是新增动态任务，未改这个验证器。检索结果不保证穷尽。

### 代码路径与行号（均为固定提交）

- 任务目标：form.py 第 1563–1583 行 EditChangeRequestScheduleTask.get_pretty_printed_description；第 1575–1576 行 tight priority 分支写明 “There should not be more than one hour between conescutive change requests in the schedule and the higher impact change requests should be tackled first.”（原文拼写如此）。manage_change_request_schedule.py 第 98–105 行用 `"tight" in self.goal_type` 判定并追加 tight 说明。
- 协议：protocols.json 的 “Scheduling Your Change Requests” 第 3 条写明，要求 tight 日程时相邻请求之间不得超过一小时。
- 判定：manage_change_request_schedule.py 第 183–272 行 ManageChangeRequestScheduleTask.validate。第 195 行：`max_difference = 1 if self.goal_type == "tight" else 24`。第 252 行：`if difference > timedelta(hours=max_difference) or difference < timedelta(0)`。其余检查依次为 199–209 行起止日期存在、211–228 行日程边界、230–243 行时长 ±5%、248–260 行间隔与重叠、262–268 行影响排序，最后 271 行调 super().validate。
- 调用路径：setup_goal → FilterAndDoTask._get_config 生成子任务（这些子任务的 is_validated 均为 False）→ validate 先做数据库检查 → super().validate。L2 下 CompositionalTask.validate（compositional/base.py 第 217–264 行）会跳过所有非验证子任务直接返回 1；L3 下只再校验最后私有任务的关闭状态，与日程间隔无关。因此这条间隔检查是这些任务对日程的唯一判定。
- 任务注册：goal_type 传 "tight priority" 的具体任务类共 8 个（名称见 verify_output.txt）；SMALL_TIGHT_SCHEDULING_TASKS 16 项中 4 个（均为 TwoChanges），LARGE_TIGHT_SCHEDULING_TASKS 16 项中 4 个（均为 ThreeChanges）。`curriculum.py` 的 AGENT_CURRICULUM（第 63–64 行）同时纳入两个桶，因此覆盖全部 8 类；HUMAN_CURRICULUM（第 137 行）只纳入 SMALL_TIGHT，因此只覆盖这 4 个 TwoChanges 类。`compositional/__init__.py` 再派生 L2/L3 版本。AGENT_CURRICULUM 的 planning_and_problem_solving 桶权重为 [9, 3, 6, 1, 1, 1, 1]，两个 tight 桶各占权重 1；HUMAN_CURRICULUM 的 planning_and_problem_solving 桶共含 5 个桶，其中 tight 排程仅纳入 SMALL_TIGHT_SCHEDULING_TASKS（不含 LARGE_TIGHT）。
- 默认风险来源：8 个类的构造器均传 `uniform_risk=False`（AST 核对，见输出）；基类第 91–94 行在该条件下用 `self.random.randint(2, 4, num_change_requests)`。`ServiceNow/BrowserGym@2706238` 的 `task.py:18–20` 设置 `self.random = np.random.RandomState(seed)`；本脚本用 `RandomState(0)` 得两条 `[2,3]`、三条 `[2,3,3]`，并枚举 8 类：两个请求取 4 种风险序列、三个请求取 8 种，共 48 组。`risk=4` 只属于 `uniform_risk=True`，不用于本稿反例。

### 实测方法

- 脚本：evidence/verify_tight_priority_schedule.py。运行：python verify_tight_priority_schedule.py --repo <clone> --out verify_output.txt（本次 Python 3.11.9、git 2.55.0）。
- 脚本从 git 对象读取源码后 exec。依赖桩：table_api_call 返回合成的 change_request 行（impact、risk、start_date、end_date）；父类 CompositionalTask.validate 用桩返回成功，以隔离间隔检查；faker、playwright、api、config、instance 等均为空桩。被调用的 validate 函数本身未改动。
- 合成日程：日程窗口 2030-01-01 00:00:00 至 2030-02-01 00:00:00；起始 2030-01-02 09:00:00；风险只取默认生成器可出的 2、3，每条持续时长取自原类 `risk_to_duration`（2→3 天、3→2 天），impact 均为 2，与真实任务一致。输出把本机仓库路径规范为 `<repo>`，保留提交和相对文件名。

### 正常对照、最小反例与输出

| 用例 | goal_type | 间隔 | 按目标要求 | 实际 reward |
|---|---|---|---|---|
| A1 | tight | 30 分钟 | 通过 | 1 |
| A2 | tight | 60 分钟 | 通过 | 1 |
| A3 | tight | 60 分 1 秒 | 失败 | 0 |
| A4 | tight | 2 小时 | 失败 | 0 |
| B1 | priority | 24 小时 | 通过 | 1 |
| B2 | priority | 24 小时 1 秒 | 失败 | 0 |
| C1 | tight priority | 30 分钟 | 通过 | 1 |
| C2 | tight priority | 60 分钟 | 通过 | 1 |
| C3 | tight priority | 60 分 1 秒 | 失败 | 1（最小反例） |
| C4 | tight priority | 2 小时 | 失败 | 1（反例） |
| C5 | tight priority | 24 小时 | 失败 | 1（反例） |
| C6 | tight priority | 24 小时 1 秒 | 失败 | 0 |
| C7 | tight priority | 3 条，各隔 2 小时 | 失败 | 1（反例） |
| C8 | tight priority | 3 条，各隔 24 小时 | 失败 | 1（反例） |
| C9 | tight priority | 3 条，各隔 24 小时 1 秒 | 失败 | 0 |

- 主对照全部采用默认生成器的风险序列：A/B/C 组多数用种子 0 的两条 `[2,3]`（时长 3 天、2 天），C7–C9 用种子 0 的三条 `[2,3,3]`。最小反例 C3 为两条持续 3 天、2 天的请求，间隔 1 小时 1 秒，goal_type 为 tight priority，目标明确要求不超过 1 小时，实际却返回 reward=1、stop=True。
- 最接近的正常对照 A3：同一数据只把 goal_type 改成 tight，1 小时 1 秒返回 reward=0、stop=False，消息为 “Change requests are overlapping or not respecting the maximum spacing.”。C5/C6 表明有效上限是 24 小时；B1/B2 表明 24 小时上限对 priority 任务正确，排除“24 小时是统一上限”的解释。
- **完整枚举**：AST 确认 8 个 tight-priority 类的 `uniform_risk=False`；4 个两条请求类各遍历 2²=4 种风险序列，4 个三条请求类各遍历 2³=8 种，共 48 组。每组风险在一小时 1 秒间隔下都是 `tight priority=1、tight=0`（48/48）；24 小时组 48/48 通过，24 小时 1 秒组 48/48 拒绝。脚本逐组断言并输出汇总，不是只列一个手造风险样例。
- 完整输出见 evidence/verify_output.txt，含四个文件 sha256、`RandomState(0)` 的风险序列、8 个类的 AST 核对、15 个有标号的边界用例，以及 48 组风险序列的全量枚举。脚本另读取 2024-10-02 提交 d79032d，确认第 195 行已有同一比较。

### 反证与替代解释

- “tight priority 只是优先级变体，不含 tight”：任务类名、form.py 第 1575–1576 行的目标文案、manage_change_request_schedule.py 第 104–105 行对 `"tight" in self.goal_type` 的使用、协议第 3 条都指向 tight 约束，不成立。
- “反例使用了默认配置生成不出来的风险”：原稿的 risk=4 确实只属 `uniform_risk=True`；修订后所有主对照与 48 组枚举都使用 `uniform_risk=False` 下生成器能产生的 2、3，并由脚本核对风险取值与默认随机源。
- “可能由别的校验兜底”：这些任务的子任务 is_validated=False，L2 的 CompositionalTask.validate 不校验它们；L3 只额外要求关闭私有任务，不检查间隔。因此 L2 下只靠本函数，L3 多一项与间隔无关的关闭检查。
- “也许上游已修或已知”：2026-12-31 查 main 仍是第 195 行；issues 与开放 PR 中未找到相关记录，但检索非穷尽。
- 额外静态观察（未纳入本次主张）：第 82 行 change_request_impacts 固定为全 2，所以这些 priority/tight priority 任务实际上没有不同影响值；第 262 行在 current > previous 时判失败，而 api/change_request.py 的说明是 impact 1=high、3=low，与“higher impact first”方向相反。因为全为 2，该分支在当前任务中不会触发，不影响上面的实测结论。

### 局限与未做项

- 只对基类 ManageChangeRequestScheduleTask.validate 跑了合成数据；未实例化 8 个具体任务类（需要 ServiceNow 实例），它们传入 goal_type="tight priority" 由 AST 静态确认。
- 未连 ServiceNow、未跑 Playwright 浏览器、未运行 cheat/oracle、未跑模型或历史轨迹、未跑仓库测试套件。
- 未重建论文正式发表版本的完整运行流水线；历史核对限于公开提交 d79032d 的同一行以及当前 main e885130。未连接 ServiceNow，不能据此恢复真实历史榜单。
- 结论边界：验证器会给 1 小时 < 间隔 ≤ 24 小时的 tight priority 排程返回 reward=1。这只说明这些任务的成功判定与任务要求不一致，不量化对任何已发表分数的具体影响。

### 公开状态、AI 参与与许可

- 操作者已于 2026-12-31 审阅完整稿、附件与互动记录后明确同意公开并提交 Draft PR；调查阶段未修改任何上游内容，未提交 issue。
- AI：DeepSeek Harness（deepseek-v4.1-flash）在 lead 代理下完成代码审计、脚本编写与运行、草稿撰写；无资助或利益关系。
### 附件与本地互动实测

| 文件 | 用途 | 来源、许可与公开范围 |
| --- | --- | --- |
| [evidence/verify_tight_priority_schedule.py](evidence/verify_tight_priority_schedule.py) | 从 git 对象核对并执行真实排程验证器；用默认风险、正常对照、边界和 48 组枚举区分两种 goal_type | 本次原创（Python、NumPy、Git）；MITNC-1.0；运行时不内嵌第三方源码；可公开 |
| [evidence/verify_output.txt](evidence/verify_output.txt) | 完整实测输出，含四文件哈希、历史提交核对、默认风险、15 个边界用例、48 组枚举汇总 | 本次运行生成；CC BY 4.0；仅含公开路径与合成数据；可公开 |
| [evidence/LICENSE.txt](evidence/LICENSE.txt) | 本次原创附件许可说明 | 本次编写；可公开 |
| [evidence/interactive-card-record.md](evidence/interactive-card-record.md) | 在本地 Astro 投稿页实际填表、切换三步、反向回切及读取剪贴板的记录 | 本地实测记录；CC BY 4.0；无个人信息；可公开 |
| [evidence/share-card.txt](evidence/share-card.txt) | 点击“复制证据卡”后从系统剪贴板读回的独立分享文案 | 本地实测输出；CC BY 4.0；可脱离正文阅读；可公开 |
| [evidence/ui-step-1.png](evidence/ui-step-1.png)、[evidence/ui-step-2.png](evidence/ui-step-2.png)、[evidence/ui-step-3.png](evidence/ui-step-3.png)、[evidence/ui-full-page.png](evidence/ui-full-page.png) | 三步状态及整页的本地预览截图 | 本地预览生成；CC BY 4.0；无个人信息或密钥；可公开 |

已在本地无头 Chromium 中实际操作投稿页，逐字核对原说法、动手步骤与揭晓结果（含反向回切和互斥状态），点击复制后读回 7 行独立文案；记录与截图见上表。该操作不等于独立科学复核。
