# 新主张 · robosuite TwoArmPegInHole（固定提交 5ce6643）

## 一句话标题

TwoArmPegInHole 判定不读 peg 长度，尖端未真正插入也判成功

## 一分钟读懂

robosuite 的 TwoArmPegInHole 是双臂插销入孔任务。默认 peg 半长 0.13 米。peg 竖直、中心在孔中面上方 0.1399 米时，尖端仅入上表面 0.1 毫米，真实成功函数仍为 True；高 0.145 米 False。把半长改成 0.05 米、中心仍在 h=0.1399 米时，尖端悬空 8 厘米仍 True。判定不读 peg 长度。只运行真实函数与桩位姿，未跑 MuJoCo/策略，影响未测。

## 原说法

robosuite 文档把 TwoArmPegInHole 的目标写成“insert the peg into the hole”，即把 peg 插入孔中；reward 说明称 peg 在孔内才给 5.0 稀疏奖励；_check_success 说明称检查 peg 是否已对齐并放入孔内。固定提交的该文件第488–497行实现了该判定。

## 动手核对

默认 peg_length=0.13 是圆柱 geom 的 size[1]（半长），所以 peg 总长 0.26 米；孔板厚 0.02 米，中面到上表面 0.01 米。让 peg 竖直、轴线穿过孔心（代码参考点偏 1 厘米，d≈0.01），中心在孔中面上方 0.1399 米。先算尖端相对上表面的位置，再判第 497 行的 t、d、cos 是否成立，以及 _check_success() 的返回值。

## 核对结果

实测真实 _check_success 与 _compute_orientation（桩）：已插入 True；中心高 0.1399 米、尖端仅入上表面 0.1 毫米时 True；高 0.14 米、尖端贴板面（零插入）True；高 0.145 米 False；上界约 0.14 米。半长 0.05 米、h=0.1399 米时 True，尖端高出板面 8 厘米。

## 证据边界

本次只从固定提交加载并运行两个真实函数，sim 位姿是手工构造的桩；未运行 MuJoCo、机器人或策略，因此不知道真实回合中该状态出现多频繁，也不能推算某个模型或批次成功率的变化。若作者把成功定义为 peg 尖端到达板面即可，上限可解释为容差；但判定完全不读 peg_length，短 peg 在板上方近 8 厘米仍成功，这一点难以用该解释涵盖。

## 来源定位

https://github.com/ARISE-Initiative/robosuite/blob/5ce6643f3092639d08f7b0f90ed1c6a84f50552c/robosuite/environments/manipulation/two_arm_peg_in_hole.py#L488-L497 提交 5ce6643（v1.5.2）；_check_success 第488–497行、_compute_orientation 第499–533行；peg_length 默认第176行、传参第348–356行、挂载第374行；半长定义见 primitive/cylinder.py 第12行；孔板见 plate-with-hole.xml 第9–12行；目标见 docs/modules/environments.md 第251–257行。访问 2026-12-31。

## 调查记录

### 固定版本、访问日期与材料

- 仓库：ARISE-Initiative/robosuite，默认分支 master，固定提交 `5ce6643f3092639d08f7b0f90ed1c6a84f50552c`（committer date 2026-07-11T23:45:44Z）；`robosuite/__init__.py` 第44行 `__version__ = "1.5.2"`。访问日期 **2026-12-31**。
- 2026-12-31 用 `gh api 'repos/ARISE-Initiative/robosuite/commits?sha=master&per_page=5'` 复查，master 最新仍是 5ce6643；按路径查提交历史，本文件最近一次改动是 `bd14c5e09d75`（2025-06-18，run pre commit），此后无修改。故本问题在固定提交和当时上游 master 上都存在。
- 文件 `robosuite/environments/manipulation/two_arm_peg_in_hole.py` 的 git blob SHA-256 为 `597d7359136128529b18612d682190593b73293bc7cf3d8bbb7347ca4da569a3`。证据脚本运行时用 `git show` 读取固定提交的 blob，只在内存中编译 `_check_success` 与 `_compute_orientation` 两个函数，不改写、不导入 robosuite 或 MuJoCo，也不内嵌上游源码。
- 本稿脚本在旧候选版基础上增加了一行 `h=0.140`（尖端贴板面、零插入）的直接实测及对应断言，其余相同。以提交中 LF 字节计，脚本 SHA-256 为 `1fb8a67e3c9840928a1ac6fed530b8b62c8a90bd3243a22dc2b77b49c3f1211e`，输出 SHA-256 为 `557bd222c5bdf3a0a3152c59ad4a06861210396615f66de9023cac3d9a98d8a9`。

### 主张、预期与推翻条件

- **主张**：默认几何下，若 peg 竖直对准孔（d<0.06、cos>0.95），peg 中心位于孔中面上方 h=0.1399 m，则 peg 尖端只在孔板上表面内 0.1 mm，真实 `_check_success()` 仍返回 `True`；h=0.1399 与 h=0.14 都通过，其中 h=0.14 时尖端停在板面、插入深度为零。判定不读取 peg 实际长度：把半长换成 0.05 m，同一 h 仍返回 `True`，此时尖端高出板面 7.99 cm。即轴向区间写死，不随 `peg_length` 改变。
- **从文档推出的预期**：任务目标是 "insert the peg into the hole"，reward 的 docstring 要求 "if the peg is inside the plate's hole"，`_check_success` 的 docstring 要求 "aligned and placed within the hole"。按这些说法，零插入或仅接触上表面、短 peg 悬空都应为 `False`。
- **哪些结果会推翻我们**：(a) 若 peg 的根 body 不在圆柱中心，或实际半长不是 0.13 m，则尖端位置要重算；(b) 若任务定义明确把“peg 尖端到达板面”算作成功，那么默认上限是定义选择而非缺陷（但短 peg 悬空仍是问题）；(c) 若“孔中面”不是代码 t 的参考平面。下面逐条核对 (a)(c)；(b) 单列为最强替代解释。

### 判分函数、几何与姿态推导

`_check_success`（第488–497行）：

```python
t, d, cos = self._compute_orientation()

return d < 0.06 and -0.12 <= t <= 0.14 and cos > 0.95
```

`_compute_orientation`（第499–533行）：

- `v = peg_mat @ [0,0,1]`，再归一化（第521–522行）：peg 根 body 局部 +z 轴在世界系的方向；
- `center = hole_pos + hole_mat @ [0.1, 0, 0]`（第523行）：代码取的孔参考点；
- `t = (center - peg_pos) @ v / ||v||^2`（第525行）；
- `d = ||cross(v, peg_pos - center)|| / ||v||`（第526行）；
- `cos = |dot(hole_normal, v)| / (||hole_normal|| ||v||)`（第528–533行），`hole_normal = hole_mat @ [0,0,1]`。

**peg 的几何。** 构造参数默认 `peg_length=0.13`（第176行）。`_load_model` 第348–356行把它传给 `CylinderObject(name="peg", size_min=(self.peg_radius[0], self.peg_length), size_max=(self.peg_radius[1], self.peg_length), ...)`。`CylinderObject` 的文档写明 `size` 是 `(radius, half-length)`（`robosuite/models/objects/primitive/cylinder.py` 第12行）；`PrimitiveObject._get_object_subtree_` 把 `self.size` 原样写入 geom 的 `size`（`robosuite/models/objects/generated_objects.py` 第741行）；MuJoCo cylinder 的第二项也是半高。因此实际 peg 半长 0.13 m、总长 0.26 m。构造函数 docstring 写的是 "length of the peg"（第92行），但生效的是几何半长；本稿只用物理几何。

**peg 根 body 与中心。** `CylinderObject` 由 `PrimitiveObject._get_object_subtree_` 生成 `<body name="main">`，geom 未设 `pos`（默认 0）且 size 为 `(radius, 0.13)`（`generated_objects.py` 第736–772行）；`MujocoObject._get_object_properties` 把该唯一根 body 记为 `root_body`（`robosuite/models/objects/objects.py` 第161–171行）。环境第374行 `peg_obj.set("pos", ...)` 设置的是这个根 body 的位姿；`_setup_references` 第409–410行用 `root_body` 取 `peg_body_id`/`hole_body_id`。所以 `body_xpos[peg_body_id]` 是圆柱中心，`body_xmat[peg_body_id]` 是圆柱姿态。

**peg 的轴向。** peg 被挂到右臂 eef body（第384–387行），其根 body 位于 eef 局部 +z 0.13 m（第374行，默认机器人没有额外偏移，`_OBJECT_POS_OFFSET_FN` 第21–35行只对 GR1/G1 翻符号）。peg 的局部 +z 与 eef 的 +z 同向，且从中心指向 peg 尖端。对默认 Panda，证据脚本读取固定提交的 `panda/robot.xml` 真实链和 `panda_robot.py` 的 `init_qpos` 做静态 FK（仅 NumPy），得到 `right_hand`（与 eef 同姿态；`panda_gripper.xml` 第20–21行的 eef body 只加 +z 0.097 的平移和单位四元数）的局部 +z 在世界系为 `[0.126906, 0.0, -0.991915]`，即朝下。竖直对准孔的位姿因此有 `v≈(0,0,-1)`，指向尖端。

**孔板的几何与根 body。** `PlateWithHoleObject` 加载 `models/assets/objects/plate-with-hole.xml`（`robosuite/models/objects/xml_objects.py` 第221–233行）；`MujocoXMLObject._get_object_subtree` 取 `./body/body[@name='object']` 作为根 body（`objects.py` 第395–401行）。环境第360、366行设置该根 body 的 `quat` 为 `0 0 0.707 0.707`（绕 z 轴 90°）、`pos` 为机器人相关的 `[0.11, 0, 0.17]`。孔板四个 box geom 的 `pos` 都在局部 z=0、`size` 的 z 分量都是 0.01（XML 第9–12行），所以板中面就是 `hole_pos` 所在、法向为 `hole_mat @ [0,0,1]` 的平面；板厚 0.02 m，上表面在中面上方 0.01 m，板面在局部 z 上关于中面对称。

**t 的几何含义。** 令孔中面为 z=0，peg 中心在其上方 h 处，peg 竖直（v 向下）。则 `center - peg_pos` 沿 v 的分量为 h，`t=h`；d 是 peg 轴线到代码参考点的垂距，cos=1。尖端在中心下方 0.13 m，所以尖端高度为 `h-0.13`；相对板上表面为 `h-0.13-0.01 = h-0.14`。`_check_success` 允许 `t≤0.14`，即 `h≤0.14`，此时尖端最高恰停在板上表面（插入深度 0）；要真正进入板上表面以下需要 `h<0.14`，要穿过整块板需要 `h≤0.12`。下界 `t≥-0.12` 对应中心在中面下方 0.12 m，此时 peg 上端在中面上方 0.01 m（恰好在上表面），整根 peg 已穿过板。对默认几何，窗口 `[-0.12,0.14]` 恰好等于 `[0.01-0.13, 0.01+0.13]`，也就是“peg（长 0.26 m）轴向覆盖板上表面平面”（含端点接触）；宽度 0.26 m 正好等于默认 peg 全长。**该窗口的常数来自默认半长与板半厚，而函数没有读取 `peg_length`，所以它不是按被测 peg 的真实几何算出的。**

**关于代码参考点 0.10 与孔口几何中心 0.11（辅助观察，不计入本稿结论）。** 第523行用 `hole_mat @ [0.1,0,0]` 作 `center`；XML 第9–12行的开口跨局部 x∈[0.06,0.16]、y∈[-0.05,0.05]，几何中心在 x=0.11，二者相差 0.01 m。证据脚本让 peg 轴线穿过几何中心 x=0.11，所以测得 `d=0.0100` 而不是 0；`d<0.06` 仍成立。若让 peg 轴线穿过代码的 0.10，d=0、t 与 cos 不变，本稿的成功/失败结论不变。这处偏差不单独主张、未展开查重或影响评估，只作为辅助观察记录。

### 正常对照、最小反例与实测输出

证据脚本 [evidence/verify_peginhole_success.py](evidence/verify_peginhole_success.py) 从固定提交的 git blob 提取并原样编译两个真实函数，对桩状态运行；没有导入 robosuite 或 MuJoCo。桩状态：body 0 为 peg（`body_xmat` 绕 x 转 180°，局部 +z 在世界系指向 -z，竖直），body 1 为孔板（位于 (0,0,0.8)，绕 z 转 90°，与 `_load_model` 的 quat 一致）；peg 轴线穿过**几何**孔心 `hole_pos + R_hole@[0.11,0,0]`。完整输出见 [evidence/verify_output.txt](evidence/verify_output.txt)。

| 场景 | h (m) | t | d | cos | 尖端相对板上表面 (m) | 真实 `_check_success()` |
| --- | --- | --- | --- | --- | --- | --- |
| 已插入（对照） | 0.050 | 0.050000 | 0.0100 | 1.0 | −0.09000 | True |
| 已插入（对照） | 0.100 | 0.100000 | 0.0100 | 1.0 | −0.04000 | True |
| 仅入 0.1 mm | 0.1399 | 0.139900 | 0.0100 | 1.0 | −0.00010 | True |
| **零插入（尖端贴板面）** | **0.140** | **0.140000** | **0.0100** | **1.0** | **0.00000** | **True** |
| 上表面上方 5 mm | 0.145 | 0.145000 | 0.0100 | 1.0 | +0.00500 | False |
| 上方 6 cm | 0.200 | 0.200000 | 0.0100 | 1.0 | +0.06000 | False |

- 反例行：`h=0.1399` 时 `t=0.1399` 满足 `-0.12<=t<=0.14`，`d=0.01<0.06`，`cos=1>0.95`，返回 `True`，尖端仅在上表面内 0.1 mm。`h=0.14` 时 `t=0.14`，尖端相对上表面为 `+8.67e-18 m`（浮点意义上的 0），返回 `True`，即零插入也被接受。
- 对 h 二分（调用真实 `_check_success`）得到成功上界约 0.14 m；输出按 15 位小数打印“最大成功 h”和“首个失败 h”均为 0.140000000000000 m，此时 t=0.140000000000、d=0.010000、cos=1.000000、success=True，尖端相对板面为 0.000000000000 m、插入深度为 0。已插入对照（h=0.05、0.10）均 True；h=0.145 与 0.200 均 False。
- 同一真实函数，把桩里的几何注为 `peg_length=0.05`（半长 0.05 m、总长 0.10 m）后，`h=0.1399` 仍返回 `True`，但此时尖端高出板上表面 0.0799 m。静态检查 `_check_success` 的 AST：只读取属性 `_compute_orientation`，引用的名字只有 `cos, d, self, t`，完全没有 `peg_length`；`_compute_orientation` 也只读 `peg_length` 之外的位姿字段。因此轴向判据不是按 peg 长度算出的。
- 脚本最后的静态 FK 符号核对（真实 `panda/robot.xml` + `panda_robot.py` 的 `init_qpos`）打印 `right_hand` 局部 +z 在世界系为 `[0.126906, 0.0, -0.991915]`，支持“竖直对准时 v 指向尖端（向下），t=h”的符号约定。

### 调用路径与影响

- `TwoArmPegInHole.reward` 第264–265行：成功时 `reward = 1.0`；默认 `reward_shaping=False` 分支第285行乘 5.0，第288行再乘 `reward_scale/5.0`，所以成功时稀疏 reward 等于 `reward_scale`（默认 1.0）。上述零插入位姿会把稀疏奖励给满。
- `DataCollectionWrapper.step`（`robosuite/wrappers/data_collection_wrapper.py` 第199–201行）在 `self.env._check_success()` 为真时把 `self.successful` 置 True。
- `collect_human_demonstrations.py` 第100–107行为连续成功计数状态机：成功时倒计数、失败时重置，计数归零后在第97–98行退出示范循环；零插入状态计入成功。
- 因此，按这些路径，一个对准孔、尖端停在板面或仅探入 0.1 mm 的状态可以被计为成功（或成功示范）；至少成功函数本身在这些状态下返回 `True`。影响幅度取决于策略/操作者到达该状态的概率，本稿没有测量。

### 反证、替代解释与上游状态

1. **根 body 是否在中心？** 是。生成的圆柱 geom 无 `pos` 偏移，根 body 即 `<body name="main">`，`body_xpos[peg_body_id]` 是圆柱中心；`peg_obj.set("pos", ...)` 改的是该 body 的 pos。见上节静态核对。
2. **`peg_length` 是否为全长的误称？** 构造 docstring 写 "length of the peg"，但该值直接进入 `CylinderObject` 的 `size[1]`，`CylinderObject` 文档和 MuJoCo 都把这项解释为半长；物理半长就是 0.13 m（总长 0.26 m）。计算只用物理几何。
3. **0.14 是不是有意的“尖端到达板面”容差？** 这是最强替代解释。对默认几何，成功窗口 `[0.01-0.13, 0.01+0.13]` 恰好表示“peg 轴向覆盖板上表面”，上界 h=0.14 对应尖端停在板面、下界 h=-0.12 对应整根穿出；常数看起来是按默认半长 0.13 和板半厚 0.01 调的。若作者本意就是“尖端到板面即可”，那么默认几何下的上界可以解释为定义选择；但该区间硬编码且不随 `peg_length` 变化：半长为 0.05 m 时，同样的 h=0.1399 会让尖端高出上表面 7.99 cm 仍判成功。这一点不能用“尖端到板面”的容差解释，至少说明判据与构造参数脱钩。本稿把两层分开：默认几何下零插入（h=0.14）被接受；非默认长度下成功区与几何脱钩。批评可落在“上限来自默认半长而不读实际长度”，而非单纯“阈值应更小”。
4. **是否只是桩的坐标系选错？** 已逐项核对：peg 局部 +z 由生成 geom 与挂接方向确定为指向尖端；Panda 默认 init_qpos 的 eef +z 朝下（静态 FK）；孔板中面与上表面相差 0.01 m；`t` 的参考点是 `hole_pos + R_hole@[0.10,0,0]`，竖直位姿下只影响 d，不影响 t。把 peg 轴线改穿代码的 0.10，d 变为 0，t、cos、成功与否不变。
5. **上游是否已覆盖？** 2026-12-31 检索：上游 master HEAD 仍为 5ce6643；本文件最近改动 2025-06-18。`gh search issues --repo ARISE-Initiative/robosuite` 用 `TwoArmPegInHole` 命中 #835（未设种子 RNG 致物体尺寸不可复现，OPEN）、#458/#422/#123/#139（已关闭，均无关）；用 `peg_length`、`peg length`、`insertion depth`、`PlateWithHole`、`hole center` 无命中；用 `_check_success` 命中的 #830、#883、#354、#657、#526、#454 都是其他任务或提问。`gh search prs` 用 `TwoArmPegInHole` 命中 #890（Fix friction of the wooden peg and plate in TwoArmPegInHole，OPEN；只改 `two_arm_peg_in_hole.py` 的摩擦参数 1 行和 `plate-with-hole.xml` 的摩擦 4 行，不动判分函数）、#878（Franka 惯量）、#96（放置初始化）；用 `peg`、`success` 检索命中的 #884（NutAssembly）、#886（ToolHang）、#888（摩擦）、#838（RNG）、#901/#822（Wipe）、#840/#830（PickPlace）等均为其他任务，未见成功上限报告或修复。
6. **另一处相关偏差（不计入本稿主张）**：代码参考点 0.10 与几何孔心 0.11 的 1 cm 偏差见上节辅助观察；不单列主张、未核对其对奖励/观测的数值影响、未查重。

### 查重（paper-broadside）

- 2026-12-31 用 `gh pr list -R stlin256/paper-broadside --state all --limit 1000 --json number,title,state,headRefName,createdAt,mergedAt,url` 拉到 **435 个 PR**（OPEN 153、MERGED 273、CLOSED 9，最高编号 **#442**）。对标题/分支名筛 `robosuite|PegInHole|peg.in.hole|TwoArmPeg|peg` 只命中 #364（MERGED，CaP-X 的 7 个 Robosuite 任务种子未传，`submission/capx-robosuite-seed-dropped`）、#318（OPEN，ManiSkill2 插销示范深度）、#239（MERGED，ManiSkill3 LiftPegUpright），后两者是别的仓库和任务，均与本问题无关。
- 指定排除项已逐个核对，均不是本问题：#207（RoboMimic Transport 物体入箱判定）、#364（CaP-X 种子）、#432–#436（上一批 AgentBoard/WorkArena/BigCodeBench×2/LiveCodeBench）、#437–#439（Deformable DETR/Lion/SegRNN）、#440（docs 前置确认）、#441（π³ PRoPE）、#442（ARES 汇总）。
- `gh search prs --repo stlin256/paper-broadside` 检索 `TwoArmPegInHole`、`PegInHole`、`peg in hole`、`peg_length`、`zero insertion`、`insertion depth` 均无结果；`robosuite` 只返回 #207、#364。`gh search issues` 同词无结果。
- `gh api repos/stlin256/paper-broadside/commits/main`：main 为 `f61d96eae0bd669c6e2419e11bd9416f493b86dd`（2026-12-31T08:02:53Z，docs 前置确认 #440）。用 `gh api 'repos/stlin256/paper-broadside/git/trees/main?recursive=1'` 取整棵树（1423 项，未截断），路径含 `robosuite` 的只有 `submissions/capx-robosuite-seed-dropped/` 下的 4 项（README、脚本、输出、目录），无 peg-in-hole 相关目录或文件。

### 局限与未做项

- **只做了桩实测**：没有运行 MuJoCo、没有 `robosuite.make`、没有加载机器人或资产；`_load_model` 的挂接、尺寸、根 body、Panda 姿态为静态阅读与静态 FK。未验证该姿态在真实动力学中可达或稳定，也未估计其在真实回合中出现的频率。
- 未运行任何策略或复现论文/榜单的成功率；不能给出某个模型、某张表或某个平均成功率的变化。影响幅度未测。
- 未检查下游 fork（如 CaP-X、robomimic）是否复制了同一成功函数；只针对固定提交的 robosuite。
- 未系统审计其他任务；0.10/0.11 的辅助观察未展开，也未查重。
- 只在固定提交与访问日检索范围内核对；访问日之后上游若有修复不在本稿范围。本次检索时未见相关 open/merged PR 修改此判分函数。
### 复核方式

```bash
git clone --filter=blob:none https://github.com/ARISE-Initiative/robosuite.git robosuite
git -C robosuite checkout 5ce6643f3092639d08f7b0f90ed1c6a84f50552c
python evidence/verify_peginhole_success.py --repo robosuite
```

脚本依赖 Python 3.10+、`git`、NumPy；不导入 robosuite 或 MuJoCo，不联网，不修改仓库。本次实际运行环境为 Windows、Python 3.11.9、NumPy 2.4.2、Git 2.55.0.windows.3；输入为固定提交 `5ce6643` 的 robosuite 克隆；命令退出码 **0**，输出末行 `ALL ASSERTIONS PASSED`。完整输出与脚本在 `evidence/`。

### 附件清单

| 文件 | 用途 | 来源与许可 | 可公开范围 |
| --- | --- | --- | --- |
| [evidence/verify_peginhole_success.py](evidence/verify_peginhole_success.py) | 核对 HEAD 与固定提交；从 git blob 提取真实的 `TwoArmPegInHole._check_success` 与 `._compute_orientation`；构造桩位姿、已插入对照、0.1 mm 反例、零插入边界、二分上界、短 peg 反例与静态 FK 符号核对 | 本次调查原创（Python 标准库 + NumPy），按 MITNC-1.0 提供；不内嵌或再分发 robosuite 源码 | 完全公开，无隐私、密钥或受限内容 |
| [evidence/verify_output.txt](evidence/verify_output.txt) | 固定提交上的完整运行输出，含 blob SHA-256、提取行号、6 个场景、二分、短 peg、AST 与 FK 核对、断言 | 本次运行生成，按 CC BY 4.0 提供 | 完全公开 |
| [evidence/interactive-card-record.md](evidence/interactive-card-record.md) | 在站点投稿页实际生成证据卡、依次切换“原说法／动手核对／揭晓结果”、反向检查并读回剪贴板的记录 | 本次运行生成（2026-12-31 UTC），按 CC BY 4.0 提供 | 完全公开，无敏感内容 |
| [evidence/share-card.txt](evidence/share-card.txt) | 点击“复制证据卡”后从系统剪贴板读回的 7 行独立分享文案 | 本次运行生成，按 CC BY 4.0 提供 | 完全公开 |
| [evidence/ui-step-1.png](evidence/ui-step-1.png)、[evidence/ui-step-2.png](evidence/ui-step-2.png)、[evidence/ui-step-3.png](evidence/ui-step-3.png)、[evidence/ui-full-page.png](evidence/ui-full-page.png) | 三步与整页预览截图，用于核对实际交互与显示 | 本次运行生成，按 CC BY 4.0 提供 | 完全公开 |

### AI 参与与公开状态

本调查的源码阅读、脚本运行、复核与草稿撰写由 AI 助手（DeepSeek）完成。与 robosuite 作者、维护者或相关论文作者无利益关系；未经独立第三方人工科学复核。未运行 MuJoCo 或策略，也未向 robosuite 上游提交 issue 或 PR。
