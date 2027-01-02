# 新主张 · VLABench（arXiv:2412.18194v1）

## 一句话标题

VLABench 顺序条件只罚一个方向，餐具悬空半米也判成功

## 一分钟读懂

布置餐桌是家庭机器人任务。VLABench 用顺序条件要求盘子与餐具按左右顺序摆放，同时用 0.1 米容差限制上下、前后偏差。固定提交的代码只检查“前一个减后一个小于 0.1 米”，不取绝对值：叉子比盘子高 0.5 米仍通过，低 0.5 米却失败。实测真实条件函数：把叉子抬到盘子上方 0.5 米返回成功；在 set_dining_chopstick 配置中，501/1000 个初始种子还没动手就已满足唯一成功条件。测试只用配置坐标和桩物理，未跑 MuJoCo，也未重算榜单。

## 原说法

VLABench 论文表 6 把 Set Dining Table 列为餐具摆放任务。固定提交 condition.py 第 23 行称 offset 为“其他轴上实体间可接受的偏移”，第 39 行用于非排序轴；set_dining_table 与 set_dining_chopstick 配置都设 axis=[0]、offset=0.1。

## 动手核对

打开固定提交 condition.py 第 30–41 行。设刀、盘、叉的 x 坐标分别为 −0.2、0、0.2 米，三点等高、y 都为 0；再把叉子的高度从 0.84 改成 1.34 米。按文档，0.5 米应超过 0.1 米容差。先判断第 39 行在“叉子高 0.5 米”和“叉子低 0.5 米”时各返回什么。

## 核对结果

执行真实 OrderCondition（坐标为桩）：等高 True；叉子高 0.5 米仍 True，低 0.5 米 False；靠后 0.5 米 True，靠前 0.5 米 False。set_dining_chopstick 配置的 1000 个种子中，501 个初始 order 已为 True；set_dining_table 为 0/1000。

## 证据边界

set_dining_chopstick 的“初始即成功”按配置坐标算，未让物体在 MuJoCo 中落定；实际静置后是否仍成立未测。示例的刀叉坐标是假设。若作者认为 offset 只限制一个方向，代码可自洽，但与“可接受偏移”的文档不符；该配置是否进入论文主表未核实，不能推算分数或排名。

## 来源定位

https://github.com/OpenMOSS/VLABench/blob/cf588fe60c0c7282174fe979f5913170cfe69017/VLABench/tasks/condition.py#L30-L41 固定提交 cf588fe（2025-11-10）：OrderCondition 第 19–41 行；同提交 set_dining_table_series.py 第 33–45、67–81、99–125 行；论文 arXiv:2412.18194v1 附录表 6 第 33 页 Set Dining Table。

## 调查记录

### 固定版本与范围

- 论文：VLABench，arXiv:2412.18194v1（2024-12-24）。附录表 6 第 33 页列出 Set Dining Table（按菜单）与 Set Dining Table Left-Handed，描述餐具由餐食语义决定（例如中餐用筷子、西餐用刀叉）。仓库内 `docs/pdf/paper.pdf` 与 `paper_text.txt` 都已核对。
- 代码：OpenMOSS/VLABench，固定提交 `cf588fe60c0c7282174fe979f5913170cfe69017`（2025-11-10；2026-12-31 查询 main 仍同此）。访问日期 2026-12-31。仓库 MIT License。
- 范围：固定提交的 `VLABench/tasks/condition.py`、`set_dining_table_series.py`、`rearrange_book_series.py`、`play_math_game.py` 及配置生成器。未运行 MuJoCo、SAPIEN、任务资产或策略。
- 运行：`python evidence/verify_ordercondition.py --repo <VLABench checkout> --n 1000`，退出码 0，输出见 [evidence/verify_output.txt](evidence/verify_output.txt)。
- 输出中的 `sha256` 是本地工作树字节。`condition.py` 的上游 LF blob 为 `6055c5ab3f7b8a11cca7de6c12346e8a5a5824d4e3fa4b2ff9d4c1b72c164927`；Windows 检出的 CRLF 工作树为 `cefcb2e4a06ba636c1c252529b1af8753aa3f1c4039c251f1aee906a8634d877`，本次日志记录的是后者。两版本文件内容只差行尾。

### 判据与独立推导

`condition.py` 第 30–41 行：

```python
for axis in [0, 1, 2]:
    if axis in self.axis:
        if not all([entity_points[i][axis] < entity_points[i+1][axis] for i in range(len(entity_points)-1)]):
            return False
    else:
        if not all([(entity_points[i][axis] - entity_points[i+1][axis]) < self.offset for i in range(len(entity_points)-1)]):
            return False
```

排序轴要求严格递增（`axis=[0]` 即 x 从左到右）。其余两轴本意是“偏差不超过 offset”，但代码只要求 `p_i - p_{i+1} < offset`，等价于 `p_{i+1} > p_i - offset`：后一个实体可以比前一个高/靠后任意多，而反过来只要高于 offset 就失败。若要求绝对偏差，应检查 `abs(p_i - p_{i+1}) < offset`。

对 set_dining_table 的刀、盘、叉，设 x=(-0.2, 0, 0.2)、y=z=0.84。按文档只有 y、z 都不超过 0.1 米才该成功；代码在 y、z 相等时满足，所以等高布局通过。把叉子 z 改为 1.34（高 0.5 米），`plate.z - fork.z = -0.5 < 0.1`，仍通过；改为 0.34（低 0.5 米）时 `0.5 > 0.1`，失败。y 轴同理：靠后 0.5 米通过，靠前 0.5 米失败。

### 实际执行与正常对照

脚本 [evidence/verify_ordercondition.py](evidence/verify_ordercondition.py) 从固定提交读取真实 `condition.py` 与真实配置管理器，只把渲染、物理对象等重依赖换成桩，再调用真实 `OrderCondition.is_met`。坐标来自 `set_dining_table_series.py` 的真实配置生成器（`extract_set_dining_positions` 按组件坐标加子实体坐标），随机种子由 `random.seed(seed)` 控制。

实测结果（完整输出见链接）：

- 文档意图下的等高对照：刀(-0.2, 0, 0.84)、盘(0, 0, 0.84)、叉(0.2, 0, 0.84) → `success=True`。
- 最小反例（只改一个条件）：把叉子抬到 z=1.34，x、y 不变 → 仍 `True`；把叉子降到 z=0.34 → `False`。y 轴把叉子移到 0.5 米后 → `True`，移到 −0.5 米前 → `False`。
- 正常方向对照：把叉子向右移 0.5 米，x 顺序仍对 → `True`；向左移则破坏 x 顺序 → `False`。
- 真实 set_dining_chopstick 配置的 1000 个初始布局：`order` 唯一条件为 True 的有 501 个（50.10%），其余 499 个为 False。种子 0 的位置为盘(-0.0482, -0.0489, 0.84)、筷架上的筷子(0, 0.2652, 0.95)，此时盘 x 在筷子左侧，y/z 的“前减后”均为负，条件成立。
- 对照 set_dining_table 配置：1000 个初始布局的 order 都为 False（其 knife/plate/fork 的初始 x 是 −0.3、随机盘位、−0.15，未形成递增），所以不是所有配置都会开局成功。
- 相关任务静态检查：`rearrange_book_series.py` 与 `play_math_game.py` 的 order 与 contain 同时存在；二者只测 order 时初始成立数分别为 162/1000 与 515/1000，但 contain 依赖未下载的资产，不能据此说完整目标已满足。

### 反向检查、替代解释与影响

- “offset 本来只限制一个方向”：类文档写的是 “acceptable offset between the entities in other axis”，这通常指偏差量；同一函数对排序轴用严格递增，对其他轴用带符号比较，没有注释说明方向是故意的。即使作者有意只限一个方向，也无法说明为什么抬高 0.5 米可接受、降低 0.5 米不可接受；这仍会改变哪些摆法被判成功。
- “初始坐标只是配置值，物理落定后不会这样”：这是最强反证。未运行 MuJoCo，无法确认初始物体的最终 xpos；不过条件直接读取 `physics.bind(...).xpos`，且 set_dining_chopstick 仅用 order 条件，没有 contain 或高度门控。若物理落定使盘/筷子位置改变，初始通过率会不同；这需要仿真实测。
- “只影响边角任务”：set_dining_chopstick 已注册，属于 Set Dining Table 的配置系列；但论文表 6 只列 Set Dining Table 与 Left-Handed，没有单独列 Chopstick。不能说明该配置进入论文哪张成绩表，也不能推算榜单变化。`set_dining_table` 本身初始未通过，但它的 order 判定仍接受餐具上下/前后任意单向偏移。
- 查重（2026-12-31）：paper-broadside 全量 PR 中 VLABench 仅 #78（VLM 评分）与 #269（density_qa 按钮错配），搜索 `OrderCondition` 无结果；`git ls-tree -r origin/main submissions` 无本主题。上游 OpenMOSS/VLABench 搜索 `OrderCondition`、`chopstick` 无结果。未发现同一问题的报告或修复。

### 局限与未做项

- 未运行 MuJoCo/SAPIEN，未加载真实资产，也未测物体静置后的坐标；初始 501/1000 是配置坐标下的结果，不是完整物理仿真成功率。
- 示例中的刀/盘/叉坐标是自行设定的正常布局，不是论文样本；示例只用于展示条件函数的方向不对称。
- 未统计真实策略轨迹中有多少步会落入“0.5 米悬空/靠后”的状态，也未重算论文的 Q-score 或成功率。
- 未评估 `set_dining_table` 的 y/z 条件在实际抓取任务中的触发频率；该配置初始不通过，不能把 set_dining_chopstick 的开局通过率外推到它。
- 未测试 `rearrange_book_series`、`play_math_game` 的 contain 条件，因为资产未随仓库分发。

### 附件与 AI 参与

| 文件 | 用途、来源与许可 | 公开范围 |
| --- | --- | --- |
| [evidence/verify_ordercondition.py](evidence/verify_ordercondition.py) | 本次调查编写的原创脚本（仅标准库与 NumPy；运行时从固定提交读取 VLABench 源码，不在附件中再分发其代码）；按 MITNC-1.0 提供 | 可公开；无隐私、密钥或受限内容 |
| [evidence/verify_output.txt](evidence/verify_output.txt) | 上述脚本在固定提交、1000 个种子上的完整运行输出；按 CC BY 4.0 提供 | 可公开 |
| [evidence/interactive-card-record.md](evidence/interactive-card-record.md) | 在站点投稿页实际生成证据卡、依次切换“原说法／动手核对／揭晓结果”、反向检查并读回剪贴板的记录；本次运行生成，按 CC BY 4.0 提供 | 可公开 |
| [evidence/share-card.txt](evidence/share-card.txt) | 从系统剪贴板读回的 7 行独立分享文案；本次运行生成，按 CC BY 4.0 提供 | 可公开 |
| [evidence/ui-step-1.png](evidence/ui-step-1.png)、[evidence/ui-step-2.png](evidence/ui-step-2.png)、[evidence/ui-step-3.png](evidence/ui-step-3.png)、[evidence/ui-full-page.png](evidence/ui-full-page.png) | 三步与整页预览截图；本次运行生成，按 CC BY 4.0 提供 | 可公开 |
| README.md | 八段稿与调查记录；按 MITNC-1.0 提供 | 可公开 |

AI（DeepSeek 子代理）编写并运行脚本、核对源码与论文表 6，并起草本稿；未与 VLABench 作者联系，无利益关系。已实际操作本地互动卡并保存记录；本次未修改 VLABench 上游仓库。
