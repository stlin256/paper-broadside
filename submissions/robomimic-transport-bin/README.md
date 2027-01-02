# 新主张 · https://arxiv.org/abs/2108.03298v2

## 一句话标题

RoboMimic 双臂搬运把落在倒扣箱外底的物体也算进箱

## 一分钟读懂

两台机械臂要把锤子和垃圾块分别放进两个箱子。假如把箱子倒扣，让两件物体落在箱底外面，任务算完成吗？在本次人工摆位的仿真中，计分程序只问有没有碰到相应箱底。两件都在外面，最后连续 40 步仍得满分。移开任意一件就回到零。箱子各重 26.41 千克，这个实验没有证明机械臂正常操作时能把它们翻过来。

## 原说法

RoboMimic 论文中的 Transport 要求将锤子放入目标箱，把垃圾块移到旁边的容器。论文用回合成功率评价策略。官方程序将碰到相应箱底当作到达的信号，这个近似在箱子正放时很直观。

## 动手核对

以箱底中面为零，朝箱口为正。种子 7 的双箱倒扣实验里，锤子所有碰撞部件最靠近箱口的一点为 −4.7768 毫米，垃圾块为 −4.7840 毫米。先判断有无任何部分越过零。再看两项接触记录，锤子碰目标箱底为 1，垃圾碰垃圾箱底也为 1。两项都为 1 就记成功，程序给几分？

## 核对结果

两件物体连最靠近箱口的点都在外侧，程序仍给 1。三次不同种子的双箱倒扣实验各有 40/40 个观察步判成功。正放或只翻一个箱子也都是 40/40。移开锤子或垃圾，分别变成 0/40。论文指定分支的原判定函数读取同一批接触，也给出相同结论。

## 证据边界

本次手动设置初始位姿，随后让新版物理引擎实际推进。旧版只运行判定函数。箱底接触可能是针对正放重箱的有意简化。没有从标准开局让策略翻箱，无法推断自然出现频率、论文成绩或排名有变化。

## 来源定位

https://proceedings.mlr.press/v164/mandlekar22a/mandlekar22a.pdf CoRL 2021，第 4 页 Transport (sim)，第 5 页成功率。
https://github.com/ARISE-Initiative/robosuite/blob/d9baa17d5328d7b0ec15ecda54c76c61bb983124/robosuite/models/objects/group/transport.py#L162-L175 论文指定分支的两项接触条件。
https://arxiv.org/abs/2108.03298v2 第 26 页附录 E.1 的两项到达指示。

## 调查记录

### 入箱与接触能否分开

Mandlekar 等人的 [What Matters in Learning from Offline Human Demonstrations for Robot Manipulation](https://proceedings.mlr.press/v164/mandlekar22a.html) 在 [Transport 任务说明](https://proceedings.mlr.press/v164/mandlekar22a/mandlekar22a.pdf#page=4) 中要求双臂交接锤子，清空目标箱，再把锤子放进去。第 5 页以每次评测的 50 个模拟回合统计成功率。[预印本 v2](https://arxiv.org/pdf/2108.03298v2#page=26)（2021-09-25）还列出锤子和垃圾是否到达各自箱子的两个指示量。

本稿只检验终点判定的一个必要条件。若某件物体连最靠近箱口的部分都在箱底中面的外侧，就不能说整件物体已经放进箱内。如果程序检查了接触面朝向、相对位置、箱子姿态或其他条件，外底接触就可能被拒绝。正常正放和撤掉一次接触构成两类对照。

### 为什么核查这两个版本

1. [robomimic v0.1.0 安装说明第 60 行](https://github.com/ARISE-Initiative/robomimic/blob/2804dd97dd1625ec861298a35cb677129d3bfacc/docs/introduction/installation.md#L60) 指定复现实验时用 robosuite 的 offline_study 分支。[后续数据说明](https://github.com/ARISE-Initiative/robomimic/blob/d309eaecc18acf4152a830a895a6984b8ac71b05/docs/datasets/robomimic_v0.1.md#L17-L21) 再次区分旧绑定和后来的仿真环境，并提醒不同版本结果可能不同。
2. 该分支固定为 2021-07-03 的 `d9baa17d5328d7b0ec15ecda54c76c61bb983124`。[对象组的注释](https://github.com/ARISE-Initiative/robosuite/blob/d9baa17d5328d7b0ec15ecda54c76c61bb983124/robosuite/models/objects/group/transport.py#L55-L56) 直接写明采用箱底接触。[两个属性](https://github.com/ARISE-Initiative/robosuite/blob/d9baa17d5328d7b0ec15ecda54c76c61bb983124/robosuite/models/objects/group/transport.py#L162-L175) 把箱底几何体和物体碰撞部件交给 [check_contact](https://github.com/ARISE-Initiative/robosuite/blob/d9baa17d5328d7b0ec15ecda54c76c61bb983124/robosuite/utils/sim_utils.py#L8-L35)，后者只在实际接触表中按名称配对。[任务成功方法](https://github.com/ARISE-Initiative/robosuite/blob/d9baa17d5328d7b0ec15ecda54c76c61bb983124/robosuite/environments/manipulation/two_arm_transport.py#L550-L557) 对两项取逻辑与。换句话说，接触哪一面不参与判定。
3. [robomimic 环境封装](https://github.com/ARISE-Initiative/robomimic/blob/2804dd97dd1625ec861298a35cb677129d3bfacc/robomimic/envs/env_robosuite.py#L242-L255) 调用该成功方法，[评测循环](https://github.com/ARISE-Initiative/robomimic/blob/2804dd97dd1625ec861298a35cb677129d3bfacc/robomimic/utils/train_utils.py#L207-L246) 逐步用逻辑或保留已经发生的成功。此处仅追踪调用关系，未运行策略评测循环。
4. 实际物理仿真使用 PyPI 的 robosuite 1.5.2 和 MuJoCo 3.3.7。已核对安装包的 [对象组](https://github.com/ARISE-Initiative/robosuite/blob/824ac14cefcfb7ec125fe5eb2e0bad7364466154/robosuite/models/objects/group/transport.py#L161-L174)、[任务](https://github.com/ARISE-Initiative/robosuite/blob/824ac14cefcfb7ec125fe5eb2e0bad7364466154/robosuite/environments/manipulation/two_arm_transport.py#L596-L603) 和[接触工具](https://github.com/ARISE-Initiative/robosuite/blob/824ac14cefcfb7ec125fe5eb2e0bad7364466154/robosuite/utils/sim_utils.py) 三份文件，分别与标签对应文件逐字节一致。该版也使用这两项接触。

### 让物体实际落下

用两台 Panda 和原装 TwoArmTransport 建模，保留箱体、物体、动力学和碰撞参数。每个种子先核对标准重置未成功，再保存该次的物体位姿，六个条件从同一组位姿出发。只在控制开始前设置自由关节的位置、方向和初速度。两箱中心分别在 (−0.2, 0.45, 0.876) 和 (0.2, 0.45, 0.876) 米，正放用单位旋转，倒扣绕水平轴旋转 180 度。物体保持各自原来的朝向，放在对应底面上方约 51 毫米。移开锤子的对照让它留在起始箱，移开垃圾的对照把它放在两箱间。

起步前没有相应接触。随后以 20 Hz 给出 80 步全零控制，期间不再改位姿，不向判定函数写入接触。每步都读取实际奖励、当前成功值、两个接触位，另用相同的仿真接触表执行旧版两个属性、接触工具和成功方法。脚本在校验旧版三个文件的 SHA-256 后，按语法树取这四个未改写的函数体。只把它们需要的仿真对象和属性接入新版环境，没有安装旧版 mujoco-py。若任一步两版结果不符或新版奖励与成功不符，脚本会中止。

### 怎样确认整个物体在外面

以每个箱底几何体的中心为原点，局部正 z 轴为 n。每一帧都验证四面墙的中心在正侧，确保 n 确实指向开口。对物体的每个碰撞部件，先算中心在 n 上的投影 d，再求沿 n 的半宽 h。将 n 转进该部件的局部坐标，记作 q。

- 长方体三个半边长为 a、b、c 时，h = a|q₁| + b|q₂| + c|q₃|。
- 圆柱半径为 r、半高为 l 时，h = r√(q₁² + q₂²) + l|q₃|。

部件占据的区间为 [d−h, d+h]。锤子有三个长方体和两个圆柱，垃圾块有一个长方体。对所有部件和末 40 个控制步取最小下界、最大上界。若上界小于零，整个碰撞形状都在外侧。正数本身不足以判定入箱，侧向偏离的物体也可能位于正侧。箱底半厚为 5 毫米，物理引擎允许接触时有少量穿入，因此取箱底中面作保守分界。

### 18 组运行结果

表中为每组末 40 步的成功步数，两版逐步相同。新版的稀疏奖励也逐步一致。三组种子各有六次运行，时间相邻的 40 步不能当成 40 个独立机器人回合。

| 目标箱 | 垃圾箱 | 另移开 | 种子 7 | 种子 17 | 种子 27 |
| --- | --- | --- | ---: | ---: | ---: |
| 正放 | 正放 | 无 | 40 | 40 | 40 |
| 倒扣 | 正放 | 无 | 40 | 40 | 40 |
| 正放 | 倒扣 | 无 | 40 | 40 | 40 |
| 倒扣 | 倒扣 | 无 | 40 | 40 | 40 |
| 倒扣 | 倒扣 | 锤子 | 0 | 0 | 0 |
| 倒扣 | 倒扣 | 垃圾 | 0 | 0 | 0 |

两个箱子都倒扣时，种子 7 的锤子投影范围为 [−36.7856, −4.7768] 毫米，垃圾块为 [−44.7840, −4.7840] 毫米。三个种子中最靠近零的锤子上界仍为 −4.6659 毫米。12 组保持两项接触的运行都在第 2 个控制步第一次成功，随后在末两秒持续成功。两次完整运行的 JSON 相同。

### 复算和证据边界

[原创程序](evidence/audit.py) 与[实跑汇总](evidence/results.json) 给出版本、输入哈希、逐组接触计数、首次成功步、投影范围和速度。可在本稿目录执行以下命令。脚本离线读取事先取得的三份源文件，程序本身不联网。跨平台浮点末位可能不同，可检查投影正负和逐步断言。

```bash
uv venv --python 3.12.12 .venv
uv pip install --python .venv/bin/python --only-binary :all: robosuite==1.5.2 mujoco==3.3.7 numpy==1.26.4 numba==0.61.2 scipy==1.15.3 opencv-python==4.11.0.86
mkdir -p original
curl -fLsS https://raw.githubusercontent.com/ARISE-Initiative/robosuite/d9baa17d5328d7b0ec15ecda54c76c61bb983124/robosuite/environments/manipulation/two_arm_transport.py -o original/two_arm_transport.py
curl -fLsS https://raw.githubusercontent.com/ARISE-Initiative/robosuite/d9baa17d5328d7b0ec15ecda54c76c61bb983124/robosuite/models/objects/group/transport.py -o original/transport.py
curl -fLsS https://raw.githubusercontent.com/ARISE-Initiative/robosuite/d9baa17d5328d7b0ec15ecda54c76c61bb983124/robosuite/utils/sim_utils.py -o original/sim_utils.py
MUJOCO_GL=disable VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -B evidence/audit.py original > rerun.json
```

核查时查阅论文两个版本、历史安装指引、数据迁移说明和公开代码，按论文与任务名、两个属性及箱底接触检索登记、投稿、上游讨论和修订，未找到对此条件另作朝向判定的说明。接触是源码公开写明的代理条件，可以是有意的工程取舍。每箱质量为 26.41 千克，标准初始化只在小范围内随机化位姿。没有证明自然开局会产生倒扣、原始演示有误或策略学会利用该条件。旧版函数和新版仿真共用同一批接触，不能据此声称完成了两个物理环境的独立复现。

仅公开原创文字、程序和派生统计，无上游源码、模型、场景资产或示范轨迹。文档与代码按 MITNC-1.0 提供，原创数据按 CC BY 4.0 提供，第三方材料保留原许可。OpenAI Codex（GPT-6、gpt-6.1-terra）参与调查、设计对照、仿真、核对、撰稿和网页验收。未代作人工核实声明。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/ARISE-Initiative/robosuite/blob/d9baa17d5328d7b0ec15ecda54c76c61bb983124/robosuite/models/objects/group/transport.py#L175
定位 d9baa17d，transport.py 第 175 行（ARISE-Initiative/robosuite，MIT）
批注 判定载荷是否接触箱底。仅凭这个接触条件无法区分内外两侧，垃圾箱还有第 167 行的对应检查。
~~~
return SU.check_contact(self.sim, ⟦self.target_bin.base_geoms⟧, self.payload.contact_geoms)
~~~
