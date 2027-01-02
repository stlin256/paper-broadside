# RoboCasa 公共包含判定 `obj_inside_of` 对未归一化边向量加减阈值 `th`，使实际容差按 $\mathrm{th}/L$ 放大（顶层抽屉垂向达 42.37 cm）

在 **RoboCasa**（RSS 2024，[arXiv:2406.02523v1](https://arxiv.org/abs/2406.02523v1)）及后续 **RoboCasa365**（[arXiv:2603.04356v1](https://arxiv.org/abs/2603.04356v1)）的官方公开代码库 [`robocasa/robocasa`](https://github.com/robocasa/robocasa) 中，共有任务成功判定工具函数 `robocasa/utils/object_utils.py::obj_inside_of` 在默认分支（`partial_check=False`，`th=0.05`）将标量阈值 `th` 直接加减在**未归一化**的内部包围盒边向量点积 `np.dot(u, obj_p)`、`np.dot(v, obj_p)`、`np.dot(w, obj_p)` 上。由于点积具有 $\mathrm{m}^2$ 量纲，该不等式沿各局部轴的实际外扩距离为 $\mathrm{th}/L$（$L$ 为该轴内部边长，单位米），而非固定的 $\mathrm{th}$ 米。

**按官方布局 YAML 与柜体/抽屉生成公式精确复算：**
- 在 RoboCasa `v0.2` 的 10 个官方基准厨房布局中，全部 **147/147** 个抽屉三轴实际容差均超过标称 `0.05 m`；其中 **81/86** 个顶层抽屉（外高 `0.21 m`、内部净高 $L_z = 0.118\text{ m}$）的垂向实际容差被放大至 **`0.4237 m`（42.37 cm，标称值的 8.47×）**，使垂向接受区间由 `11.8 cm` 膨胀至 **`96.55 cm`**，覆盖其正上方 `z = 0.920 m` 台面以上 `36.27 cm` 及下方两层抽屉。在 43 个显式尺寸的单/双门柜中，标准吊柜（深 `0.40 m`、净深 $L_y = 0.34\text{ m}$）前后容差达 **`14.71 cm`**，超出闭合柜门外表面 **`11.71 cm`**。
- 该实现自 2024-05-30 首次公开提交（`be5d99c`）起历经 `v0.2`（`756598a`）、`v1.0`（`8f3c96e`）至 `main`（`8471065`）核心公式未变；AST 全量扫描显示，它被 **`v0.2` 中 32 个任务类（51 处调用）**（含核心原子任务 `PnPCounterToCab` 及 §V-B 实测 5 项复合任务中的 3 项：`MicrowaveThawing`、`RestockPantry`、`PreSoakPan`）以及 **`main` 中 67 个去重任务类（107 处调用，含 3 项原子任务与 64 项复合任务）** 直接用于 `_check_success()`。

---

## 论文主张与核查范围

1. **RoboCasa（RSS 2024）**：[arXiv:2406.02523v1](https://arxiv.org/abs/2406.02523v1)（2024-06-04；RSS 2024 Proceedings）。
   - §IV-A 与附录 VIII-A 定义了 24 项核心原子任务（其中 `PickPlaceCounterToCabinet`，代码中为 `PnPCounterToCab`，描述为 *"Pick an object from the counter and place it inside the cabinet"*）；§IV-B 与附录 VIII-B 定义了 76 项复合任务（含 `PantryMishap`、*Sort the canned and packaged foods into a drawer while placing the vegetables on a nearby counter*，以及 `RestockPantry`、`MicrowaveThawing`、`PreSoakPan` 等）。
   - §V-A 报告了 24 项原子任务每任务 50 次 rollout 的成功率（人类数据 `28.8%`、生成数据 `47.6%`）；§V-B 报告了 5 项代表性复合任务（`ArrangeVegetables`、`MicrowaveThawing`、`RestockPantry`、`PreSoakPan`、`PrepareCoffee`）的成功率。
2. **RoboCasa365（预印本）**：[arXiv:2603.04356v1](https://arxiv.org/abs/2603.04356v1)（2026-03-04）。
   - §3.3 与附录 E 将任务扩展至 365 项（65 项原子任务含 `PickPlaceCounterToCabinet`、`PickPlaceCounterToDrawer`、`PickPlaceCounterToBlender`，300 项复合任务）与 60 套厨房布局（10 test + 50 train）；附录 G.2 说明每项评测任务运行 30 次试验，以二值任务成功条件（`_check_success()`）计算成功率。

---

## 缺陷定位与数学推导

核查 [`robocasa/utils/object_utils.py`](https://github.com/robocasa/robocasa/blob/756598a5be52e052339bb2d957426e39015c2afb/robocasa/utils/object_utils.py#L12-L60)（`v0.2` 提交 `756598a5be52e052339bb2d957426e39015c2afb`，SHA-256 `744f8429d88cee5f47b21ed6c89a103141c475ac4f887b6ee27439a1648a28f1`）与 [`main` 同文件](https://github.com/robocasa/robocasa/blob/8471065f52d088a0070d310c0d6ed599d099089e/robocasa/utils/object_utils.py#L14-L64)（提交 `8471065f52d088a0070d310c0d6ed599d099089e`，与 `v1.0` 提交 `8f3c96ec8d1bfcd8126cad2bca887da98d30e997` 逐字节相同，SHA-256 `3a7ddb8ba503c5f397baa1513b7b5f370c3c3b2a6a67fa723e83c9472c58af4a`；亦见 2024-05-30 首次公开提交 [`be5d99ceae`](https://github.com/robocasa/robocasa/blob/be5d99ceae/robocasa/utils/object_utils.py#L12-L51)）：

```python
u = fixtr_px - fixtr_p0
v = fixtr_py - fixtr_p0
w = fixtr_pz - fixtr_p0
...
if partial_check:
    obj_points_to_check = [obj_pos]
    th = 0.0
else:
    obj_points_to_check = obj.get_bbox_points(trans=obj_pos, rot=obj_quat)
    # (v0.2 注释: threshold to mitigate false negatives; main 中默认为函数参数 th=0.05)

for obj_p in obj_points_to_check:
    check1 = np.dot(u, fixtr_p0) - th <= np.dot(u, obj_p) <= np.dot(u, fixtr_px) + th
    check2 = np.dot(v, fixtr_p0) - th <= np.dot(v, obj_p) <= np.dot(v, fixtr_py) + th
    check3 = np.dot(w, fixtr_p0) - th <= np.dot(w, obj_p) <= np.dot(w, fixtr_pz) + th
```

在 [`Fixture`](https://github.com/robocasa/robocasa/blob/8471065f52d088a0070d310c0d6ed599d099089e/robocasa/models/fixtures/fixture.py#L155-L160) 与 [`get_int_sites`](https://github.com/robocasa/robocasa/blob/8471065f52d088a0070d310c0d6ed599d099089e/robocasa/models/fixtures/fixture.py#L596-L634) 中，`p0, px, py, pz` 为轴对齐内部长方体经绕 $z$ 轴刚体旋转后的顶点，因此 $\mathbf{u} = L_x \hat{\mathbf{u}}$、$\mathbf{v} = L_y \hat{\mathbf{v}}$、$\mathbf{w} = L_z \hat{\mathbf{w}}$ 两两正交，长度 $L_x, L_y, L_z > 0$（单位：米）。令点 $\mathbf{p}$ 沿单位轴 $\hat{\mathbf{u}}$ 相对于 $\mathbf{p}_0$ 的投影坐标为 $s_x(\mathbf{p}) = \hat{\mathbf{u}}\cdot(\mathbf{p}-\mathbf{p}_0)$，将 `check1` 三侧同时减去 $\mathbf{u}\cdot\mathbf{p}_0$ 并除以 $L_x$，即可得到精确等价形式：

$$-\frac{\mathrm{th}}{L_x} \;\le\; s_x(\mathbf{p}) \;\le\; L_x + \frac{\mathrm{th}}{L_x}$$

同理，沿 $y, z$ 轴的实际容差分别为 $\Delta_y = \mathrm{th}/L_y$、$\Delta_z = \mathrm{th}/L_z$。
- **与期望行为的对照**：若先对 `u, v, w` 归一化（或等价地使用 `th * np.linalg.norm(u)`），单侧容差在各轴上均为恒定 $\mathrm{th}$ 米（默认 `0.05 m`）。未归一化时，只要内部边长 $L < 1\text{ m}$，容差即被放大 $1/L$ 倍；而若 $L > 1\text{ m}$（如少数宽抽屉/宽柜），容差反而被缩小至不足 `0.05 m`。
- **阴性对照**：`partial_check=True` 分支将 `th` 强制置为 `0.0`（如 `PnPCounterToSink` / `PickPlaceCounterToSink`），以及 `point_in_fixture`（`th = 0.00`）与 `obj_in_region`（无 `th`），由于零阈值不受正标量缩放影响，**均不受此缺陷影响**。

---

## 官方厨房布局下的精确几何膨胀统计

依据仓库内 `Drawer._create_cab`（[`v0.2`](https://github.com/robocasa/robocasa/blob/756598a5be52e052339bb2d957426e39015c2afb/robocasa/models/fixtures/cabinets.py#L728-L806)、[`main`](https://github.com/robocasa/robocasa/blob/8471065f52d088a0070d310c0d6ed599d099089e/robocasa/models/fixtures/cabinets.py#L913-L1002)）、`SingleCabinet` / `HingeCabinet`（[`v0.2`](https://github.com/robocasa/robocasa/blob/756598a5be52e052339bb2d957426e39015c2afb/robocasa/models/fixtures/cabinets.py#L322-L333)、[`main` `_add_levels`](https://github.com/robocasa/robocasa/blob/8471065f52d088a0070d310c0d6ed599d099089e/robocasa/models/fixtures/cabinets.py#L281-L363)）、默认壁厚 `thickness = 0.03 m`（经核对 `fixture_registry/cabinet.yaml` 无覆写）及 `FixtureStack._create_stack`（[`v0.2`](https://github.com/robocasa/robocasa/blob/756598a5be52e052339bb2d957426e39015c2afb/robocasa/models/fixtures/fixture_stack.py#L72-L175)），我们对 `v0.2` 全部 10 个官方基准布局（排除 `playground.yaml`）和 `main` 全部 60 个布局（10 test + 50 train）的程序化抽屉与显式尺寸橱柜做了逐一复算，完整明细见 [layout_margins_v02.csv](evidence/layout_margins_v02.csv) 与 [layout_margins_main.csv](evidence/layout_margins_main.csv)：

| 代码版本与布局范围 | 构件类别（数量） | 内部边长范围 $(L_x, L_y, L_z)$（m） | `th=0.05` 实际容差范围 $(\Delta_x, \Delta_y, \Delta_z)$（m） | 相对 `0.05 m` 最大倍率 | 最大三维接受体积比 $V_{\text{code}}/V_{\text{int}}$ |
| --- | --- | --- | --- | ---: | ---: |
| `v0.2` 10 套基准布局 | 全部栈抽屉（147，含顶层 86） | $L_x \in [0.303, 0.878]$，$L_y \in [0.510, 0.690]$，$L_z \in [0.118, 0.208]$ | $\Delta_x \in [0.057, 0.165]$，$\Delta_y \in [0.072, 0.098]$，$\Delta_z \in [0.240, \mathbf{0.424}]$ | **8.47×**（$z$ 轴） | **23.67×** |
| `v0.2` 10 套基准布局 | 显式尺寸单/双门柜（43） | $L_x \in [0.290, 0.940]$，$L_y \in [0.340, 0.540]$，$L_z \in [0.540, 0.860]$ | $\Delta_x \in [0.053, 0.172]$，$\Delta_y \in [0.093, \mathbf{0.147}]$，$\Delta_z \in [0.058, 0.093]$ | **3.45×**（$x$ 轴） | — |
| `main` 60 套布局 | 全部栈抽屉（740，含顶层 447） | $L_x \in [0.178, 1.261]$，$L_y \in [0.446, 0.710]$，$L_z \in [0.118, 0.328]$ | $\Delta_x \in [0.040, \mathbf{0.281}]$，$\Delta_y \in [0.070, 0.112]$，$\Delta_z \in [0.152, \mathbf{0.424}]$ | **8.47×**（$z$ 轴） | **34.31×** |
| `main` 60 套布局 | 显式尺寸单/双门柜隔层（345） | $L_x \in [0.265, 1.440]$，$L_y \in [0.221, 0.740]$，$L_z \in [0.240, 0.540]$ | $\Delta_x \in [0.035, 0.189]$，$\Delta_y \in [0.068, \mathbf{0.226}]$，$\Delta_z \in [0.093, \mathbf{0.208}]$ | **4.53×**（$y$ 轴） | — |

**关于作者在 `DrawerUtensilSort` 中的注释核对**：在 `v0.2` [`drawer_utensil_sort.py#L82-L89`](https://github.com/robocasa/robocasa/blob/756598a5be52e052339bb2d957426e39015c2afb/robocasa/environments/kitchen/multi_stage/tidying_cabinets_and_drawers/drawer_utensil_sort.py#L82-L89) 中，作者注意到放在台面上的餐具会被 `obj_inside_of(..., self.drawer)` 误判为在抽屉内，并注释认为原因在于“顶层抽屉关闭时离台面太近导致包围盒重叠”，因而在该任务中额外增加了 `and not OU.check_obj_fixture_contact(..., self.counter)` 补丁。但精确坐标复算表明（以 `L_shaped_large.yaml` / `G_shaped_large.yaml` 中 `stack_1` 为例：`size=[1, 0.6, 0.84]`、`pos=[1.2, -0.3, 0.47]`，上方台面顶高 `0.920 m`）：
- 顶层抽屉中心 $z = 0.785\text{ m}$、外高 `0.210 m`，其内部区域 `reg_int` 实际为 $z \in [0.741, 0.859]\text{ m}$；
- 距台面 `0.920 m` 有 **`6.1 cm` 物理净距**，即使采用真正的 `0.05 m` 度量容差，上界也仅为 `0.909 m < 0.920 m`，台面物体**不会**触发误判；
- 真正导致台面误判的原因是未归一化点积将上界推至 $0.859 + 0.05/0.118 = \mathbf{1.2827\text{ m}}$（超出台面 **`36.27 cm`**），同时将下界推至 $0.741 - 0.4237 = \mathbf{0.3173\text{ m}}$，一并吞入下方两层抽屉（第 3 层净高 `[0.531, 0.649] m`、第 2 层净高 `[0.321, 0.439] m`）。

---

## 受影响任务清单与确定性几何反例

对 `v0.2` 全部 95 个厨房任务文件与 `main` 全部 316 个厨房任务文件进行 AST 全量扫描（明细见 [task_callers_v02.csv](evidence/task_callers_v02.csv) 与 [task_callers_main.csv](evidence/task_callers_main.csv)）：
- **RoboCasa `v0.2`（`756598a`）**：共 **33** 个任务类调用 `obj_inside_of`。除 `PnPCounterToSink` 使用 `partial_check=True`（不受影响）外，其余 **32 个任务类（1 项原子任务 `PnPCounterToCab` + 31 项复合任务，共 51 处调用）** 均受影响；其中包括论文 §V-B 评测的 5 项复合任务中的 3 项（`MicrowaveThawing`、`RestockPantry`、`PreSoakPan`）及 2 处取反调用 `not OU.obj_inside_of(...)`（`ShakerShuffle`、`ClearClutter`）。
- **RoboCasa365 `main`（`8471065`）**：共 **68** 个去重任务类调用 `obj_inside_of`。除 `PickPlaceCounterToSink` 使用 `partial_check=True` 外，其余 **67 个任务类（3 项原子任务：`PickPlaceCounterToCabinet`、`PickPlaceCounterToDrawer`、`PickPlaceCounterToBlender`；64 项复合任务；共 107 处调用，其中 91 处默认 `th=0.05`、15 处搅拌机调用已手动调低至 `th=0.01`、1 处沥水架为 `th=0.02`）** 均受影响。其中 55 个任务类登记于 `dataset_registry.py`（53 项在 `pretrain`，6 项在 `target`：`PickPlaceCounterToCabinet`、`CategorizeCondiments`、`StackBowlsCabinet`、`WaffleReheat`、`SteamInMicrowave`、`PreSoakPan`）；另有 5 处取反调用 `not OU.obj_inside_of(...)`（`ChooseRipeFruit`、`PlaceMicrowaveSafeItem`、`RecycleBottlesBySize`、`UtensilShuffle`、`ClearClutter`）。

下表汇总在官方布局真实尺寸上构造的 7 组确定性几何反例（及 3 组绕 $z$ 轴旋转 90°/180°/−90° 的旋转不变性对照，完整数值见 [counterexamples.csv](evidence/counterexamples.csv)）。所有反例均用上游逐字不等式、归一化 `0.05 m` 度量判定及 `partial_check=True` 阴性对照同场比对：

| 编号 | 对应任务与版本 | 构造状态（均完全位于目标内部区域之外） | 角点最大越界距离 | 上游 `th=0.05` | 归一化 `0.05 m` | `partial_check=True` 对照 | 影响类型 |
| --- | --- | --- | ---: | :---: | :---: | :---: | --- |
| `C1` | [`PantryMishap`](https://github.com/robocasa/robocasa/blob/756598a5be52e052339bb2d957426e39015c2afb/robocasa/environments/kitchen/multi_stage/tidying_cabinets_and_drawers/pantry_mishap.py#L73-L88) / [`ShakerShuffle`](https://github.com/robocasa/robocasa/blob/756598a5be52e052339bb2d957426e39015c2afb/robocasa/environments/kitchen/multi_stage/tidying_cabinets_and_drawers/shaker_shuffle.py#L78-L95)（`v0.2`，未排除台面接触） | `8×8×10 cm` 罐头/调味瓶平放于关闭顶层抽屉正上方 `z=0.92 m` 台面（$z \in [0.92, 1.02]\text{ m}$） | `16.10 cm` | **`True`** | `False` | `False` | 假阳性 |
| `C2` | `PantryMishap` / `ShakerShuffle`（`v0.2`，抽屉全开 `open_frac=1.0`） | 同上物体放于台面前半区（$y=-0.50\text{ m}, z \in [0.92, 1.02]\text{ m}$），完全未入抽屉 | `16.10 cm` | **`True`** | `False` | `False` | 假阳性 |
| `C3` | `ShakerShuffle`（`v0.2`） / [`UtensilShuffle`](https://github.com/robocasa/robocasa/blob/8471065f52d088a0070d310c0d6ed599d099089e/robocasa/environments/kitchen/composite/tidying_cabinets_and_drawers/utensil_shuffle.py#L80-L91)（`main`） | `6×6×20 cm` 调味瓶按要求留在抽屉外、放于台面（$z \in [0.92, 1.12]\text{ m}$），触发 `not obj_inside_of` | `26.10 cm` | **`True`**（取反后判失败） | `False`（取反后判通过） | `False` | **假阴性** |
| `C4` | [`PickPlaceCounterToDrawer`](https://github.com/robocasa/robocasa/blob/8471065f52d088a0070d310c0d6ed599d099089e/robocasa/environments/kitchen/atomic/kitchen_pick_place.py#L1525-L1529) / `DrawerUtensilSort`（已排除台面接触） | `15×4×3 cm` 餐具放于顶层抽屉下方**第 3 层抽屉**内（$z \in [0.545, 0.575]\text{ m}$），与台面无接触 | `19.60 cm` | **`True`** | `False` | `False` | 假阳性 |
| `C5` | `PickPlaceCounterToDrawer` / `DrawerUtensilSort` | 同上餐具放于**第 2 层抽屉**内（$z \in [0.335, 0.365]\text{ m}$），与台面无接触 | `40.60 cm` | **`True`** | `False` | `False` | 假阳性 |
| `C6` | [`PnPCounterToCab`](https://github.com/robocasa/robocasa/blob/756598a5be52e052339bb2d957426e39015c2afb/robocasa/environments/kitchen/single_stage/kitchen_pnp.py#L127-L139)（`v0.2` 核心原子任务） | `8×8×10 cm` 物体位于标准吊柜（`0.5×0.4×0.92 m`）关闭门外前方 `1 cm` 处（$y \in [-0.49, -0.41]\text{ m}$，柜体外表面在 $y=-0.40\text{ m}$） | `12.00 cm` | **`True`** | `False` | `False` | 假阳性 |
| `C7` | [`PickPlaceCounterToCabinet`](https://github.com/robocasa/robocasa/blob/8471065f52d088a0070d310c0d6ed599d099089e/robocasa/environments/kitchen/atomic/kitchen_pick_place.py#L124-L137)（`main`，3 层隔板） | `8×8×12 cm` 物体平放于吊柜**外部柜顶**（$z \in [2.31, 2.43]\text{ m}$，柜体外顶在 $z=2.31\text{ m}$） | `15.00 cm` | **`True`** | `False` | `False` | 假阳性 |
| `C8–C10` | `C6` 绕 $z$ 轴旋转 `+90°`、`180°`、`-90°` | 检验 4 种厨房墙面朝向下的旋转不变性 | `12.00 cm` | **`True`** | `False` | `False` | 旋转对照 |

另需指出，在 `main` 的 [`OrganizeMetallicUtensils`](https://github.com/robocasa/robocasa/blob/8471065f52d088a0070d310c0d6ed599d099089e/robocasa/environments/kitchen/composite/organizing_utensils/organize_metalic_utensils.py#L148-L174) 中，`_check_success()` 仅排除了物体与 `self.dining_counter` 的接触，未排除抽屉正上方普通台面（`Counter`）的接触，因此同样存在将金属餐具放于抽屉上方普通台面即可通过 `obj_inside_of` 的路径。

---

## 复核方法与附件清单

在本投稿目录下运行以下命令即可离线完成全部复算与断言核验，仅依赖 Python 3 标准库，无需下载 MuJoCo 资产或安装第三方库：

```sh
python evidence/check.py
```

脚本会逐行复算 `layout_margins_v02.csv`（190 行）与 `layout_margins_main.csv`（1,085 行）的内部尺寸、有效容差与体积比，核对 `task_callers_v02.csv` 与 `task_callers_main.csv` 的统计口径，并在上游逐字不等式、归一化度量判定与 `partial_check=True` 对照下重跑 `counterexamples.csv` 全部 10 组反例。

| 附件 | 来源、用途与可公开范围 |
| --- | --- |
| [check.py](evidence/check.py) | 本次编写的纯 Python 标准库离线复算与反例核验脚本。原创代码按 [MITNC-1.0（No Claude）](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 公开。 |
| [counterexamples.csv](evidence/counterexamples.csv) | 10 组确定性几何反例与 4 朝向旋转对照表（含坐标、最大越界距离及三种判定结果）。原创衍生数据按 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 公开。 |
| [layout_margins_v02.csv](evidence/layout_margins_v02.csv) | 从 RoboCasa `v0.2`（`756598a`）10 套基准布局 YAML 与 `cabinets.py` / `fixture_stack.py` 公式提取复算的 147 个抽屉与 43 个橱柜几何与容差明细。原创衍生数据按 CC BY 4.0 公开。 |
| [layout_margins_main.csv](evidence/layout_margins_main.csv) | 从 RoboCasa365 `main`（`8471065`）60 套布局 YAML 复算的 740 个抽屉与 345 个橱柜隔层几何与容差明细。原创衍生数据按 CC BY 4.0 公开。 |
| [task_callers_v02.csv](evidence/task_callers_v02.csv) | RoboCasa `v0.2`（`756598a`）中全部 33 个调用 `obj_inside_of` 的任务类与 52 处调用点 AST 清单。原创衍生数据按 CC BY 4.0 公开。 |
| [task_callers_main.csv](evidence/task_callers_main.csv) | RoboCasa365 `main`（`8471065`）中全部 68 个调用 `obj_inside_of` 的任务类与 108 处调用点 AST 清单及 `dataset_registry.py` 归属。原创衍生数据按 CC BY 4.0 公开。 |

关键上游文件摘要（均经本次亲自拉取核对，不随本投稿附带原文件）：
- `robocasa/utils/object_utils.py`（`be5d99c`）：`e06bed3cddcc3c0fc49a587c4f2cf99bb0d7a5466b8598c31a8a3128fc10b850`
- `robocasa/utils/object_utils.py`（`v0.2` `756598a`）：`744f8429d88cee5f47b21ed6c89a103141c475ac4f887b6ee27439a1648a28f1`
- `robocasa/utils/object_utils.py`（`v1.0` `8f3c96e` / `main` `8471065`）：`3a7ddb8ba503c5f397baa1513b7b5f370c3c3b2a6a67fa723e83c9472c58af4a`
- `robocasa/models/fixtures/cabinets.py`（`v0.2` `756598a`）：`5ac82dc8b8dbcc0753011a72b55f29ee5598d2156055dd7eec2347ce51479f68`
- `robocasa/models/fixtures/cabinets.py`（`main` `8471065`）：`5c49fa3fb08f64263879fae2b51beb47cfe54951ff5ba3259aaff63c0b1d5661`

---

## 证据边界、替代解释与待核实事项

1. **已核对与未执行的实验**：本次亲自核对了 RoboCasa 论文（`arXiv:2406.02523v1` 与 `arXiv:2603.04356v1`）、上游核心源码提交历史（`be5d99c`、`756598a`、`8f3c96e`、`8471065`）、全部 `v0.2`/`main` 任务源码与全部 70 份布局 YAML，并完成了离线精确几何复算。本次**未**下载外部 3D 资产包运行完整 MuJoCo/robosuite 物理仿真，**未**重跑论文中的模仿学习或 VLA 策略模型，也**未**测量外部网格资产（水槽、微波炉、搅拌机、沥水架）的 `reg_int` 精确尺寸（尽管同一 $\mathrm{th}/L$ 公式同样适用于所有内部边长小于 `1 m` 的外部网格器具，例如搅拌机杯口即使在 `main` 将 `th` 调低为 `0.01`，当内径约 `0.10–0.15 m` 时有效外扩仍约 `6.7–10 cm`）。
2. **对已发表分数的定量影响尚待实测**：本观察仅证明公开评测器的几何接受域存在量纲错误与显著外扩（以及取反路径上的假阴性风险），**不能**据此直接推算 RoboCasa RSS 2024 表格或 RoboCasa365 排行榜中具体策略的成功率变化幅度。真实策略在执行过程中是否频繁落入该容差外扩区（例如把物体留在台面、柜门外或误放至下层抽屉，或按指令移出物体后仍停留在扩展区内导致假阴性），需通过回放公开演示/策略 rollout 轨迹对比归一化修复前后的判定差异才能定量回答。
3. **关于其它辅助条件与可证伪条件**：
   - 在部分任务中（如 `PickPlaceCounterToDrawer`、`DrawerUtensilSort`、`UtensilShuffle`），作者额外叠加了 `not OU.check_obj_any_counter_contact` 与 `gripper_obj_far`，从而排除了“直接接触台面”这一子类假阳性，但并未消除放入下层抽屉（`C4`、`C5`）、置于台面垫物/盘子上或柜门外/柜顶等越界状态，也未解决 `not obj_inside_of` 取反带来的假阴性（`C3`）。
   - 如果论文原始实验所用的未公开内部版本在 `obj_inside_of` 中实际对 `u, v, w` 做了归一化，或未来核查发现某具体任务的物理约束/初始布局使所有反例区域均不可达，则本观察对对应版本或任务的适用范围应相应收窄。

---

## 查重、独立性与披露

- **查重**：按 `RoboCasa`、`2406.02523`、`2603.04356`、`obj_inside_of` 检索 Paper Broadside [登记库](https://stlin256.github.io/paper-broadside/registry.json)（79 条案件）及[全部 PR](https://github.com/stlin256/paper-broadside/pulls)（#1–#101），均无重复记录。查阅上游 [`robocasa/robocasa` 全部 Issue 与 PR](https://github.com/robocasa/robocasa/issues)（截至 #253），可见关于特定任务成功检查的讨论（如 #215、#216 `ArrangeDrinkware`、#248/#249 `StackCans`、#252 `GetToastedBread`、#253 `ClusterUtensilsInDrawer`），但未发现针对 `obj_inside_of` 未归一化点积容差缺陷的报告或修复。
- **AI 参与与独立性披露**：本次调查由人类操作者发起并核对，Google Antigravity（Gemini 模型）协助完成候选筛选、源码与 AST 扫描、布局几何复算、离线校验脚本编写及文稿起草。本投稿中的代码分析、布局复算与反例检验均基于同一公开上游仓库，不构成彼此独立的复现。
- **利益关系与许可**：投稿人与 RoboCasa 作者团队及涉事机构无利益关系。本投稿原创文档与校验脚本按 [MITNC-1.0（No Claude）](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 授权，原创衍生数据表按 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 授权；所引用上游代码与论文保留各自原许可。
