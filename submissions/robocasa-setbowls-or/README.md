# 新主张 · RoboCasa（RSS 2024，arXiv:2406.02523v1；代码 v0.2）

## 一句话标题

RoboCasa v0.2 摆汤碗：两碗同放一盘也算成功

## 一分钟读懂

RoboCasa 用模拟厨房评测机器人做家务。摆汤碗任务要求把柜中两只碗分别放到餐桌的两只盘里。若两碗都放在第一只盘、第二只盘空着，你会判成功吗？实测 v0.2 的判分函数返回成功：交换配对写成了“或”，只要第二只碗在第一盘就过关。九种摆放中判成功 6 种，按任务意图只该 2 种。这里只调用真实函数配假状态，没跑 MuJoCo；论文 5 项复合任务实验不含本任务，未影响其报告数字。

## 原说法

RoboCasa（arXiv:2406.02523v1）称评测集共 100 个任务，其中 75 个复合任务。v0.2 的 SetBowlsForSoup 任务说明要求把两只碗从柜子移到餐桌的两只盘上（“Move the bowls ... to the plates ...”）。论文 §V-B 的复合任务实验只报告 5 个代表性任务，不含本任务。

## 动手核对

在固定提交 756598a 打开 set_bowls_for_soup.py 第117–129行。_check_success 先要求夹爪远离两碗；设已远离，只看摆放。判断哪种摆放会返回 True：A. 两碗各占一盘；B. 两碗都在 plate1、plate2 空着；C. 两碗都在柜中。把第125–127行逐项代入，再对照结果。

## 核对结果

实测：仅桩掉导入与仿真状态，加载固定提交的真实任务类与 object_utils。A 返回 True，B 返回 True，C 返回 False；按两碗分占两盘的意图，B 应为 False。穷举每只碗在柜、plate1、plate2 的 9 种摆放，真实函数判成功 6 种，意图 2 种；多出 4 个假阳性、0 个假阴性。固定 main 重跑：0 个不一致。

## 证据边界

没有运行 MuJoCo、资产、机器人或策略，仿真状态为桩；真实轨迹有多常落入这些状态、会让哪个模型或榜单变化多少，均未测。论文 §V-B 的 5 项复合任务实验不含本任务，不能推得已发表分数变化。v1.0 与 main 已把 or 改为 and，这是 v0.2 旧版的版本特定问题，不代表当前 main 仍有缺陷。

## 来源定位

https://github.com/robocasa/robocasa/blob/756598a5be52e052339bb2d957426e39015c2afb/robocasa/environments/kitchen/multi_stage/setting_the_table/set_bowls_for_soup.py#L117-L129 v0.2 标签提交 756598a5（2025-12-18），第117–129行 _check_success、第125–127行条件，第8–11、37–42行任务说明。论文 arXiv:2406.02523v1（2024-06-04）§IV-B、§V-B；修复见提交 0c81ff9c（2026-02-17）。

## 调查记录

### 主张与适用范围

RoboCasa v0.2 的 `SetBowlsForSoup._check_success` 把两只碗与两只盘的两种合法分配写成：

```python
bowls_set = (bowl1_on_plate1 and bowl2_on_plate2) or (
    bowl1_on_plate2 or bowl2_on_plate1
)
```

第一个分支 `bowl1_on_plate1 and bowl2_on_plate2` 正确要求两碗分占两盘；第二个分支本应是交换配对 `bowl1_on_plate2 and bowl2_on_plate1`，但括号内用了 `or`。因此只要 `bowl1` 在 `plate2` **或** `bowl2` 在 `plate1`，第二个分支就成立，不要求另一只碗在盘上。这是**状态级判分条件**的差异；本稿不评价任何模型、策略或已发表分数。

### 固定版本与来源

- **论文**：Soroush Nasiriany 等，*RoboCasa: Large-Scale Simulation of Everyday Tasks for Generalist Robots*，RSS 2024，[arXiv:2406.02523v1](https://arxiv.org/abs/2406.02523v1)（版本页眉 `arXiv:2406.02523v1 [cs.RO] 04 Jun 2024`），页面标注 License: CC BY 4.0。摘要与 §IV-B/§IV-C 称任务集为 25 个原子任务与 75 个复合任务（共 100 个）。§V-B *Imitation Learning for Composite Tasks* 明确“independently train models for the following five tasks”：ArrangeVegetables、MicrowaveThawing、RestockPantry、PreSoakPan、PrepareCoffee；不含 SetBowlsForSoup。对本地保存的 v1 HTML 全文文本检索 `SetBowlsForSoup`，出现 0 次；§VIII-B 是附录复合任务说明，但本稿不声称论文逐项列出了本任务。
- **仓库与许可**：`robocasa/robocasa`，`LICENSE` 第1–3行为 MIT License（Copyright (c) 2024 the RoboCasa Team）。本稿只链接并按固定提交读取公开源码，不转载源码或资产。
- **v0.2**：标签指向提交 `756598a5be52e052339bb2d957426e39015c2afb`（提交时间 2025-12-18 08:27:51 -0800）。GitHub Release “v0.2 (Original RoboCasa Release)” created 2025-12-18T16:27:51Z、published 2026-02-17T22:13:06Z（`gh api repos/robocasa/robocasa/releases`）。
- **首次公开提交**：`be5d99ceae2b9ba4e0511e6edbae87b481b86ae9`（“public release”，2024-05-30T04:14:55Z）中同一路径已存在 `bowl1_on_plate2 or bowl2_on_plate1`；该版本任务文件 SHA-256 为 `7f3cd3666db2a073375a28c912a6714a154a8b8541c2d9ee0d8058a99c68994c`。
- **main**：`8471065f52d088a0070d310c0d6ed599d099089e`（2026-12-03T14:44:04-05:00，“update readme”），访问日期 2026-12-31。
- **v1.0**：标签 `8f3c96ec8d1bfcd8126cad2bca887da98d30e997`，Release “v1.0 (RoboCasa365 Release)” published 2026-02-18T18:13:50Z；任务路径已为 `composite/…`，表达式为 `and`。
- **修复提交**：`0c81ff9c39b771afc330349cbbe50be9776a74fa`（“RoboCasa365 release”，2026-02-17T09:39:56Z，父提交 `3f5723029b0ecc8dc9793562c6fa129aa74d6e76`）。对父提交与修复提交直接 diff：文件由 `multi_stage/setting_the_table/` 重命名为 `composite/setting_the_table/`，且只有条件行 `- bowl1_on_plate2 or bowl2_on_plate1` → `+ bowl1_on_plate2 and bowl2_on_plate1`。因此“已修复”有提交级证据，而不是只看当前文件。

### 任务位置与相邻实现

v0.2 文件 `robocasa/environments/kitchen/multi_stage/setting_the_table/set_bowls_for_soup.py`（共129行）：

- 第10–11行 docstring：`Move the bowls from the cabinet to the plates on the dining table.`
- 第37–42行 `get_ep_meta` 的 `lang` 写同一句。
- 第117–129行 `_check_success`；第118–119行要求 `OU.gripper_obj_far(self, obj_name="bowl1")` 与 `"bowl2"` 都为真；第120–123行调用 `OU.check_obj_in_receptacle` 四次；第125–127行是上面的 `bowls_set` 表达式；第129行返回 `gripper_bowl1_far and gripper_bowl2_far and bowls_set`。
- 同版本 `docs/tasks_scenes_assets/composite_tasks.md` 第153行列出 `SetBowlsForSoup` 及同一句任务说明；`robocasa/__init__.py` 第180行登记类名。

真实辅助函数（v0.2 `robocasa/utils/object_utils.py`）：

- 第323–337行 `check_obj_in_receptacle`：要求 `env.check_contact(obj, recep)` 为真，且物体与盛具中心水平距离 `< recep.horizontal_radius * 0.7`（`th` 缺省时）。
- 第349–356行 `gripper_obj_far`：夹爪末端 site 到物体 body 的距离 `> 0.25`。

同版本其他配对任务作为正常对照：`multi_stage/serving_food/place_food_in_bowls.py` 第143–145行为 `(food1_in_receptacle1 and food2_in_receptacle2) or (food1_in_receptacle2 and food2_in_receptacle1)`；`multi_stage/baking/pastry_display.py` 第132–134行同样用 `and` 写交换配对。任务文字的复数“bowls→plates”、第一个分支与两个相邻任务共同支持“两碗分占两盘”是预期规则。

### 实跑与结果

证据脚本 [evidence/verify_setbowls.py](evidence/verify_setbowls.py)（从候选目录原样复制到本目录后重跑；只依赖 Python 3.10+、git、NumPy）：

1. 用 `git -C <repo> rev-parse HEAD` 确认 v0.2 与 main 克隆分别处于 `756598a5…` 与 `8471065f…`；用 `git show <commit>:<path>` 以字节读出任务文件与 `object_utils.py` 并核对 SHA-256，摘要为：v0.2 任务 `dac7bc323fa2600c91b52584eb2a0da564aa7bfc5e732e6af1383584770b3506`、v0.2 `object_utils.py` `744f8429d88cee5f47b21ed6c89a103141c475ac4f887b6ee27439a1648a28f1`；main 任务 `a4bb8f848ea4975253c7bb5eb881c6778261e75e79c5912c48abc5dfa52ec4e0`、main `object_utils.py` `3a7ddb8ba503c5f397baa1513b7b5f370c3c3b2a6a67fa723e83c9472c58af4a`。
2. 只桩掉 `robosuite`、`mujoco`、`robocasa` 包及其子模块的导入，以及 `Kitchen`、`FixtureType` 占位类；把真实 `object_utils.py`（原样从固定提交加载）挂到 kitchen 桩模块的 `OU`；任务模块也从固定提交原样加载。`SetBowlsForSoup._check_success` 是真实源码编译出的方法，未改写。
3. `FakeEnv` 提供假状态：`objects` 为 `plate1/plate2/bowl1/bowl2`（盘 `horizontal_radius=0.15`，碗 0.05）；`plate1`、`plate2` 中心分别固定在 `(1,0,0.8)`、`(-1,0,0.8)`，柜内位置 `(0,3,0.8)`；某碗记为在盘上时，其 body 位置等于该盘中心，且 `check_contact` 仅对该碗–盘对返回真；夹爪末端固定在 `(5,5,5)`，使两个 `gripper_obj_far` 恒为真。真实 `check_obj_in_receptacle` 因此对“在盘上”/“不在盘上”给出布尔值，真实 `_check_success` 再组合它们。
4. 对每只碗取 `cab`、`plate1`、`plate2` 的 9 种组合，调用真实 `_check_success()`；预期值用同样真实的四个 `check_obj_in_receptacle` 结果计算 `(b1p1 and b2p2) or (b1p2 and b2p1)`。

运行命令与退出码（2026-12-31，Windows，Python 3.11.9，NumPy 2.4.2）：

```text
python evidence/verify_setbowls.py --repo <v0.2 克隆> --fixed-repo <main 克隆>
exit code: 0
```

完整输出见 [evidence/verify_output.txt](evidence/verify_output.txt)，真值表：

| bowl1 | bowl2 | actual | intended |
| --- | --- | --- | --- |
| cab | cab | False | False |
| cab | plate1 | **True** | False |
| cab | plate2 | False | False |
| plate1 | cab | False | False |
| plate1 | plate1 | **True** | False |
| plate1 | plate2 | True | True |
| plate2 | cab | **True** | False |
| plate2 | plate1 | True | True |
| plate2 | plate2 | **True** | False |

合计：真实函数 6/9 为 True，意图 2/9；假阳性 4 个（`cab/plate1`、`plate1/plate1`、`plate2/cab`、`plate2/plate2`），假阴性 0 个。两只碗都在 `plate1`、`plate2` 空着时真实函数为 True（`bowl2_on_plate1` 为真），按任务要求应为 False。还能看到只有“两碗都在盘上”才反映意图；单独一只碗时结果不对称：`bowl1` 单独在 `plate1` 为 False，单独在 `plate2` 为 True；`bowl2` 单独在 `plate1` 为 True，单独在 `plate2` 为 False。同一脚本在 main（`--fixed-repo`）上：表达式已是 `(b1p1 and b2p2) or (b1p2 and b2p1)`，9 种摆放与意图 0 个不一致，2/9 为 True。

关于“真实加载”的边界：脚本或 Python 解释器没有安装/未安装 MuJoCo 与 robosuite 运行时，没有下载资产；`Kitchen` 基类被占位类替换，仅影响类定义（任务文件从 `kitchen` 模块 `import *` 取 `Kitchen`、`FixtureType`、`OU` 等名字）。被测方法本身只访问 `OU.gripper_obj_far`、`OU.check_obj_in_receptacle` 与 `env` 状态，这些均来自真实代码或 `FakeEnv` 的假状态。因此结论是“真实判分函数在给定的理想状态上返回什么”，不是“真实机器人能到达这些状态”。

### 反证、替代解释与影响边界

- **“任意一只碗放到一只盘就算”会不会是有意设计？** 任务说明用复数 `bowls` 与 `plates`，第一个分支明确要求两只碗分别就位，同版本 `PlaceFoodInBowls`、`PastryDisplay` 的交换配对用 `and`；更关键的是 `or` 造成的不对称（`bowl1` 单独在 `plate1` 失败、单独在 `plate2` 成功；`bowl2` 单独在 `plate1` 成功、单独在 `plate2` 失败）无法用任何连贯的“任意一只”规则解释。最直接的解释是第二个分支把 `and` 误写成 `or`。后来上游提交 `0c81ff9c` 正好只改这一处为 `and`，也支持这是笔误。
- **真实物理下这些状态能否出现？** 未运行 MuJoCo，无法知道真实策略轨迹中有多少比例落入假阳性状态；也未评估任何模型、榜单或论文数字。本稿只证明状态级判分在这些理想摆放上与任务说明不符。
- **对论文已发表结果的影响？** 论文 v1 的 §V-B 复合任务实验只报告五个任务，不含 SetBowlsForSoup；本稿没有发现论文 v1 对该任务的逐任务分数或排行榜数字。因而“论文某项分数被抬高”不在证据范围内，也不应被写成已发生。
- **版本**：v1.0 与 main 已修复，故本稿描述的是 **v0.2（以及首次公开提交 `be5d99ce`）** 的版本特定问题；它不是当前 main 的未修复缺陷。v0.2 的 Release 页面直到 2026-02-17 才发布，而 v0.2 标签指向的提交早于修复；按标签/提交看，v0.2 是旧版快照。
- **未做项**：未运行 MuJoCo/资产/策略，未在真实 robosuite 环境中构造场景，未检查 v0.2 中其他任务是否有同类 `or` 笔误，未核对论文后续版本（v2+）是否更改本任务描述或实验表，未提交上游 issue/PR。以上均超出本稿的证据边界。

### 查重与上游讨论（2026-12-31）

- **paper-broadside 最新 PR**：`gh pr list -R stlin256/paper-broadside --state all --limit 25` 返回 #418–#442（截至查询时）。`--search RoboCasa` 只命中：
  - #117 [OPEN]「RoboCasa (RSS 2024, arXiv:2406.02523v1) · obj_inside_of 对未归一化边向量加减阈值 th 致有效容差按 th/L 放大……」——对象是 `obj_inside_of`/`th`，与本任务的 `SetBowlsForSoup` 判分分支不同；
  - #272 [MERGED]「RoboCasa365 · PackFoodByTemp 的夹爪远离检查被优先级跳过，贴近食物也判成功」——对象是 RoboCasa365 的 `PackFoodByTemp`，不同任务、不同原因。
- 搜索 `SetBowlsForSoup`、`set_bowls_for_soup`、`Set Bowls`、`bowls` 在 paper-broadside 的 PR 与 issue 中均为 0 条；本地 `_paper_broadside/data`、`submissions` 仅有 `robocasa-packfood-temperature-far`（#272）与一处其他投稿对 RoboCasa 分数的提及，无本任务条目。
- 明确排除且与本稿无关：#117、#272、#432（AgentBoard 续跑题值替换）、#433（WorkArena 排程）、#434（BigCodeBench 子集缓存）、#435（LiveCodeBench 续跑过滤）、#436（BigCodeBench syncheck）、#437（Deformable DETR 采样偏移）、#438（Lion inplace 参数）、#439（SegRNN drop_last）、#440（仓库文档）。
- **上游 robocasa/robocasa**：`gh issue list`/`gh pr list -R robocasa/robocasa --state all --search <q>` 搜索 `SetBowlsForSoup`、`set_bowls_for_soup`、`bowls_set`、`check_obj_in_receptacle` 均为 0 条；`gripper_obj_far` 只命中已关闭 issue #57（“Easiest way to avoid rendering objects”，渲染问题，与本任务无关）；`"set bowls"`、`bowls success` 均无结果。相关但不同：#215 [CLOSED] “Task success checks are often wrong”（一般性反馈）、#216 [CLOSED] “ArrangeDrinkware can score success at reset, before any action”（不同任务，已修复）。未发现上游已有人报告 SetBowlsForSoup 的 `or` 问题。
- 未完成项：在线 registry.json（`https://stlin256.github.io/paper-broadside/registry.json`）在本机网络拉取失败（`curl` exit 35，TLS 连接错误），因此本次没有重新验证在线登记库的字节数与出现次数；查重结论基于上述 gh 查询（2026-12-31）与本地仓库快照。搜索可能遗漏未用这些关键词表述的条目。

### 复核方式

```bash
git clone --depth 1 --branch v0.2 https://github.com/robocasa/robocasa.git robocasa-v02
git clone --filter=blob:none https://github.com/robocasa/robocasa.git robocasa-main
git -C robocasa-main checkout 8471065f52d088a0070d310c0d6ed599d099089e
git -C robocasa-v02 rev-parse HEAD   # 756598a5be52e052339bb2d957426e39015c2afb
python evidence/verify_setbowls.py --repo robocasa-v02 --fixed-repo robocasa-main
```

脚本要求传入克隆的 `HEAD` 精确等于上述两个提交；main 若前进，需要按上面的 `checkout` 固定到 `8471065f`（或省略 `--fixed-repo` 只跑 v0.2）。本机 Windows 上 `git clone` 遇到 schannel 凭证错误，改用 `git -c http.sslBackend=openssl clone …` 成功；这只是本机网络/TLS 环境问题，不影响仓库内容。

### 附件清单

| 文件 | 用途 | 来源与许可 | 可公开范围 |
| --- | --- | --- | --- |
| [evidence/verify_setbowls.py](evidence/verify_setbowls.py) | 核对固定提交与 blob SHA-256；原样加载真实 `object_utils` 与任务类；在桩仿真状态上调用真实 `_check_success()`，输出 9 种摆放真值表，并验证 main 已修复 | 本次独立编写的原创脚本（Python 标准库 + NumPy），按 paper-broadside 规则以 MITNC-1.0 提供；不内嵌或再分发 RoboCasa 源码 | 完全公开，无隐私、密钥或受限内容 |
| [evidence/verify_output.txt](evidence/verify_output.txt) | v0.2 与 main 的完整运行输出，含提交、SHA-256、真值表与断言结果 | 本次运行生成（1705 字节，UTF-8/ASCII，与候选输出逐字节一致），按 CC BY 4.0 提供 | 完全公开 |
| [evidence/version_checks.txt](evidence/version_checks.txt) | 远端引用、克隆 HEAD、Release 时间、首次公开提交、修复提交 diff、v0.2/main 哈希、行号、相邻任务写法与论文 v1 摘录的核查日志 | 本次调查生成，按 CC BY 4.0 提供 | 完全公开 |
| [evidence/interactive-card-record.md](evidence/interactive-card-record.md) | 在站点投稿页实际生成证据卡、依次切换“原说法／动手核对／揭晓结果”、反向检查并读回剪贴板的记录 | 本次运行生成（2026-12-31 UTC），按 CC BY 4.0 提供 | 完全公开，无敏感内容 |
| [evidence/share-card.txt](evidence/share-card.txt) | 点击“复制证据卡”后从系统剪贴板读回的 7 行独立分享文案 | 本次运行生成，按 CC BY 4.0 提供 | 完全公开 |
| [evidence/ui-step-1.png](evidence/ui-step-1.png)、[evidence/ui-step-2.png](evidence/ui-step-2.png)、[evidence/ui-step-3.png](evidence/ui-step-3.png)、[evidence/ui-full-page.png](evidence/ui-full-page.png) | 三步与整页预览截图，用于核对实际交互与显示 | 本次运行生成，按 CC BY 4.0 提供 | 完全公开 |

### AI 参与与利益关系

本调查由 AI 助手（DeepSeek）完成初查、重跑与复核；核查包括重新克隆 v0.2 与 main、重跑脚本、核对论文 v1 文本、直接用 `gh api`/`git diff` 核对提交与修复、用 `gh` 检索查重。与 RoboCasa 作者、维护者或论文作者无利益关系；尚未经过独立第三方人工科学复核。RoboCasa 仓库代码为 MIT（`LICENSE`），论文为 CC BY 4.0；本稿只链接并按固定提交读取公开源码，不再分发源码或资产。
