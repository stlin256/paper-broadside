# 支持或独立复现 · ManiSkill3（RSS 2025，arXiv:2410.00425v2）

## 一句话标题

ManiSkill LiftPegUpright-v1：竖直姿态判失败，水平偏航却判成功？

## 一分钟读懂

ManiSkill 是机器人操作基准，LiftPegUpright 要机器人把平放的销立起来，成功判错会直接改变该项得分。固定提交的 evaluate() 把姿态转成 XYZ 欧拉角后只查 Z 角是否接近 90°。复算中，标准竖直姿态 Ry(π/2)、中心高 0.12 m 被判失败；水平偏航 90° 抬到同样高度反被判成功。50 万个均匀随机姿态里，代码判成功 5.089%，真正长轴竖直仅 0.321%。本稿只做姿态级复算，未跑模拟器或模型，不能改写已发表分数。

## 原说法

ManiSkill3（arXiv:2410.00425v2）的 LiftPegUpright-v1 任务卡与 docstring 写明：把平放的 peg 移到任意竖直位置；成功条件为 peg 的 |y 欧拉角| 与 π/2 相差 <0.08，且中心高 z=0.12±0.005 m。同文件 evaluate() 实际读取 euler[:,2]，即 Z 角。

## 动手核对

打开固定提交的 lift_peg_upright.py 第89–99行。取两个中心高均为 0.12 m 的姿态：A 为 R=Ry(π/2)，长轴指向 ±z，竖直；B 为 R=Rz(π/2)，长轴在桌面内，水平。用同提交 rotation_conversions 按 XYZ 求欧拉角，套第93–96行判定。先判断：A、B 的 success 各是什么？

## 核对结果

实测固定提交的 evaluate()：A（Ry(π/2)）判 False，B（Rz(π/2)）判 True；两者中心高 0.12 m，稠密旋转奖励为 1.0 与 0.0。50 万个均匀随机姿态中，代码判成功 25,445 个（5.089%），按长轴竖直（倾角 ≤0.08 弧度）仅 1,606 个（0.321%）；其中 24,319 个并不竖直。

## 证据边界

只调用了固定提交的 evaluate() 和旋转函数，未运行 SAPIEN、策略或模型，不能据此估计具体模型或榜单分数变化。判定严格按代码的 XYZ 欧拉角执行；若作者本意是某一特定欧拉分支，任务卡写 y、代码取 z 仍不一致，且稠密奖励直接按长轴与 z 轴点积。上游 issue #1544 已公开报告同类问题，本稿是独立复核，不是首次发现。

## 来源定位

https://github.com/mani-skill/ManiSkill/blob/62ff3a5896b4d5b4cf0ac4c8d79afe600c9404a3/mani_skill/envs/tasks/tabletop/lift_peg_upright.py#L89-L99 固定提交62ff3a5（2026-08-02；2026-12-30查询main仍为此提交）第89–99行evaluate()、第111–121行稠密奖励、第31行Success Conditions；同提交docs/source/tasks/table_top_gripper/index.md第235–242行；论文arXiv:2410.00425v2（2025-05-30）；上游issue #1544。

## 调查记录

### 固定版本与公开讨论

- **论文与任务**：Stone Tao et al., *ManiSkill3: GPU Parallelized Robotics Simulation and Rendering for Generalizable Embodied AI*，RSS 2025，[arXiv:2410.00425v2](https://arxiv.org/abs/2410.00425v2)（2025-05-30）。论文介绍 GPU 并行仿真与跨域任务集合；`LiftPegUpright-v1` 的具体成功条件由仓库任务卡和源码 docstring 定义，原文见 [task card](https://github.com/mani-skill/ManiSkill/blob/62ff3a5896b4d5b4cf0ac4c8d79afe600c9404a3/docs/source/tasks/table_top_gripper/index.md#L226-L243) 第235–242行、[lift_peg_upright.py](https://github.com/mani-skill/ManiSkill/blob/62ff3a5896b4d5b4cf0ac4c8d79afe600c9404a3/mani_skill/envs/tasks/tabletop/lift_peg_upright.py#L23-L32) 第23–32行。
- **代码版本**：`mani-skill/ManiSkill` 固定提交 [`62ff3a5896b4d5b4cf0ac4c8d79afe600c9404a3`](https://github.com/mani-skill/ManiSkill/tree/62ff3a5896b4d5b4cf0ac4c8d79afe600c9404a3)（2026-08-02）。2026-12-30 通过 GitHub API 查询，`main` 仍指向该提交，问题代码未变。本文引用的两个 Git blob 的 SHA-256：`lift_peg_upright.py` 为 `99b85c87e04acac1f1cc57d4438486588229e09ef50606ec30fc7feb443a7b0d`；`rotation_conversions.py` 为 `1a68afa09de99970954433ef651c5e97e44fd46febb0b2d16c561ad954c77eef`。仓库为 Apache-2.0；本稿只链接并按固定提交读取公开源码，不再分发其源码或数据。
- **公开讨论与定位**：上游 [Issue #1544](https://github.com/mani-skill/ManiSkill/issues/1544)（作者 oniani1，2026-12-21）标题和正文已经报告 LiftPegUpright 的 upright 判定只用了一个欧拉角，并同时报告 RollBall 示范与 PPO 检查点问题；截至 2026-12-30 该 issue 为 open、0 条评论，`gh search prs` 未找到关联修复 PR（仅见较早的 #641、#403、#441，分别涉及运动规划、稠密奖励和文档）。**本投稿只独立复核并登记 LiftPegUpright 的判据部分，不是首次发现。** 本稿的执行证据使用固定提交的真实 `evaluate()`，不依赖 issue 正文中的第三方运行数字；issue 中的 RollBall 与 PPO 结论本稿未复核。
- **查重**：2026-12-30 在 paper-broadside 本地 83 案登记库、全部可见 PR 标题（至 #237）与 `origin/main` 的 `data/`、`submissions/` 中检索 `LiftPegUpright`、`lift_peg_upright`，均无匹配；`ManiSkill` 仅见 PR #93（`StackPyramid-v1` 的 cubeB/垂直判定问题，任务与判据均不同）。上游 issue/PR 检索也未发现针对该判据的独立补证或修复 PR。

### 代码路径与最小反例

`evaluate()`（固定提交第89–99行）依次执行：

```python
qmat = rotation_conversions.quaternion_to_matrix(q)
euler = rotation_conversions.matrix_to_euler_angles(qmat, "XYZ")
is_peg_upright = (
    torch.abs(torch.abs(euler[:, 2]) - np.pi / 2) < 0.08
)  # 0.08 radians of difference permitted
close_to_table = torch.abs(self.peg.pose.p[:, 2] - self.peg_half_length) < 0.005
return {"success": is_peg_upright & close_to_table}
```

同一任务的稠密奖励（第111–121行）却直接比较长轴与世界竖直方向：它把 peg 的局部 x 轴 `(1,0,0)` 用旋转矩阵变换后与 `(0,0,1)` 点积并取绝对值，即 `rot_rew = |(R @ [1,0,0]) · [0,0,1]| = |R[2,0]|`。初始姿态是 `euler2quat(pi/2, 0, 0)`（第84行），即长轴沿世界 x、水平放置；要让它竖直，只需把局部 x 轴转到 ±z。因此“竖直程度”的自然量是 `|R[2,0]|`（或等价的长轴方向），而不是 XYZ 欧拉角中的某一个分量。

`matrix_to_euler_angles(qmat, "XYZ")` 在竖直姿态附近遇到万向节锁（Y 角接近 ±π/2），为了得到同一个旋转矩阵会在 X/Z 角之间选择分支；某一个欧拉角不再是“长轴离竖直多远”的稳定函数：

- A：`R = Ry(π/2)`，长轴为 `-z`，竖直；欧拉角约为 `(0, +π/2, 0)`，`euler[:,2]` 为 0，代码判 `False`。其稠密旋转奖励为 1.0。
- B：`R = Rz(π/2)`，长轴为 `+y`，水平；欧拉角约为 `(0, 0, +π/2)`，代码在中心高 0.12 m 时判 `True`。其稠密旋转奖励为 0.0。
- C：`R = Ry(π/2 - 0.04)`，长轴与竖直夹角 0.04 rad（小于文档的 0.08 容差），代码仍判 `False`。
- D：初始 `R = Rx(π/2)` 且中心高 0.025 m，代码判 `False`；这是任务真正开始时“平放”的状态。

任务卡/源码 docstring 写的是 **y** 欧拉角，代码用的是 **z** 欧拉角；但只把代码中的 `2` 改成 `1` 也不是稳健修复。在本稿的 50 万个均匀随机姿态里，按 `|long_axis_z| > cos(0.08)` 筛出的 1,606 个真正竖直姿态中，文档字面上的 `|euler_y|` 判据只通过 70 个；同一个“选哪个欧拉角”的奇异性仍存在。修复方向应与稠密奖励一致，直接检查长轴方向：例如 `up = torch.abs(qmat[:, 2, 0])`，再用 `up > math.cos(0.08)`（或等价地检查长轴与 ±z 的夹角），并保留中心高度条件。

### 数值复算

证据脚本 [evidence/verify_liftpeg_upright.py](evidence/verify_liftpeg_upright.py) 从本地仓库的 git 对象读取固定提交的两个源文件并核对 SHA-256；它为仅用于导入的仿真器依赖提供桩，然后加载源文件中的真实 `LiftPegUprightEnv` 类，构造带张量 `q`、`p` 的假 `peg.pose`，调用真实 `evaluate()` 方法。贡献的假环境继承了真实类以取得 `peg_half_length = 0.12`；`evaluate()` 本身没有改写。完整输出见 [evidence/verify_output.txt](evidence/verify_output.txt)。

具体姿态（中心高 0.12 m 时 `close_to_table` 均为 True）：

| 姿态 | 长轴 z 分量 | 稠密旋转奖励 | 按长轴竖直 | `evaluate().success` |
| --- | ---: | ---: | --- | --- |
| A `Ry(π/2)` | -1.000000 | 1.000000 | 是 | **False** |
| `Ry(π/2)Rx(0.7)`（竖直并有自转） | -1.000000 | 1.000000 | 是 | True |
| C `Ry(π/2-0.04)` | -0.999200 | 0.999200 | 是 | **False** |
| B `Rz(π/2)`（水平、偏航 90°） | 0.000000 | 0.000000 | 否 | **True** |
| 初始 `Rx(π/2)`，中心高 0.025 m | 0.000000 | 0.000000 | 否 | False（高度不满足） |

随机复算（seed 20261230，`float64`，中心高固定 0.12 m，使高度条件始终满足）：

- **Haar 均匀随机姿态**（仓库 `random_quaternions` 生成 500,000 个四元数）：真实 `evaluate().success=True` 有 **25,445/500,000 = 5.089%**；按长轴与竖直夹角 ≤0.08 rad（`abs(long_axis_z) > cos(0.08)`）真正竖直的有 **1,606/500,000 = 0.321%**。两者同时成立 1,126 个；只有代码判成功、实际不竖直 24,319 个（占代码成功 95.57%）；真正竖直但代码判失败 480 个（占真正竖直 29.89%）。精确率 1,126/25,445 = 0.0443，召回率 1,126/1,606 = 0.7011。这里的“均匀随机”只是几何分布对照，不是机器人策略实际访问的姿态分布，因此这些百分比不能当成模型误判率。
- **精确水平流形** `R = Rz(phi) Rx(chi)`（200,000 组随机 phi、chi）：长轴 z 分量绝对值的最大打印为 0.000e+00（数值上为 0），但 `evaluate().success=True` 有 **6,615/200,000 = 3.308%**。
- **精确竖直流形** `R = Rz(phi) Ry(±π/2) Rx(chi)`（400,000 组）：长轴 z 分量绝对值恒为 1，真实 `evaluate().success=True` 为 **400,000/400,000 = 100%**。这与 A 的失败并不矛盾：精确竖直且随机自转/偏航时，失败只出现在测度很小的分支对齐（例如 A 的纯绕 Y 转 90°）；随机采样几乎不会命中这些点。另一方面，一旦离开精确竖直曲面，判定区可能突然消失（见 C 与“纯俯仰扫描”）。因此实际成功集合是“精确竖直曲面上的大部分点”加“一些水平或倾斜姿态”，而不是以竖直方向为中心、半角 0.08 rad 的物理倾斜锥。

纯俯仰扫描 `R = Ry(π/2 - tilt)`（无自转，中心高 0.12 m）：tilt=0、0.01、0.04 rad 时按长轴都仍是竖直（后两者倾角小于 0.08 rad），`evaluate().success` 全为 False；tilt=0.08 rad 时已超出严格阈值，仍为 False。也就是说，成功集合不是一个以竖直方向为中心、半角 0.08 rad 的物理倾斜锥：精确竖直曲面上的很多姿态能通过，但稍离开该曲面的同一“竖直锥”内姿态反而通不过。

### 替代解释、影响边界与未做项

- **可能的意图解释**：作者可能有意只接受某一组欧拉角分支，而非“长轴竖直”的几何定义。但任务卡说“any upright position”，docstring 写 y 欧拉角，代码取 z 欧拉角，稠密奖励又直接使用长轴点积；水平偏航 90° 的姿态还能通过。因此“按某个特定欧拉分支筛选”无法同时解释这三处。更保守的结论是：公开任务卡、docstring、稀疏成功判据与稠密奖励对“竖直”的定义不一致，且代码的判据不是物理倾斜容差。
- **能说明什么**：在固定提交上，`LiftPegUpright-v1` 的稀疏 `success`（以及依赖它的 `success_once`、`success_at_end` 等统计）会对一部分真正竖直的姿态返回 0，对一部分水平姿态返回 1；这会影响任何用该标志计算该任务成功率的评测，而不只是日志或显示层。
- **不能说明什么**：本稿没有运行 SAPIEN 物理模拟、官方运动规划器、PPO 策略或任何已发表模型，因此不知道实际模型轨迹中有多少次落入 A/B/C 区域，不能给出已发表成功率或榜单排名的变化幅度，也不能推断作者或模型有不当行为。上游 issue 报告了“公开 PPO 检查点在 100 次中 `success_once` 96 次、`success_at_end` 12 次”的现象，但那是该 issue 作者的第三方运行，本稿未复现，不能作为本稿结论。
- **未做与替代验证**：只检查了 `LiftPegUpright-v1` 的 `evaluate()` 与相邻的稠密奖励/任务卡，没有逐项审计 ManiSkill 其他任务（PR #93 已另行讨论 `StackPyramid-v1`）。没有安装 SAPIEN 跑 CPU 物理环境，也没有测试 float32 物理栈下的数值边界；本稿用仓库自带的旋转函数做姿态级复算，固定版本、种子和全输出均可由附件复现。没有独立第三方人工复核。
- **建议的回归测试**：至少覆盖 A（纯绕 Y 的竖直）、带自转的竖直、C（小于容差的近竖直）、B（水平偏航 90° 且中心高 0.12 m 必须判 False），以及长轴任意方向的参数化竖直姿态；修好后应让这些姿态的 `success` 与 `|R[2,0]| > cos(0.08)` 加中心高度条件一致。

### 复核方式

```bash
git clone https://github.com/mani-skill/ManiSkill.git
git -C ManiSkill checkout 62ff3a5896b4d5b4cf0ac4c8d79afe600c9404a3
python evidence/verify_liftpeg_upright.py --repo ../ManiSkill --n 500000
```

依赖 Python 3.10+、`git`、`torch`（本次运行 Windows / Python 3.11.9 / torch 2.5.1+cu121，仅用 CPU）。脚本只读 git 对象，不修改检出，也不联网；不安装 SAPIEN、不依赖 GPU。输出中的 SHA-256 是 git blob 字节的哈希（同一文件在 Windows 工作区若被 CRLF 转换，文件哈希会不同）。

### 附件清单

| 文件 | 用途 | 来源与许可 | 可公开范围 |
| --- | --- | --- | --- |
| [evidence/verify_liftpeg_upright.py](evidence/verify_liftpeg_upright.py) | 核对固定提交与 blob SHA-256；加载固定提交的旋转函数与真实 `evaluate()`；复算具体姿态、Haar 随机姿态、精确水平/竖直流形与俯仰扫描 | 本次独立编写的原创脚本（Python 标准库 + torch），按仓库规则以 MITNC-1.0 提供；不内嵌或再分发 ManiSkill 源码 | 完全公开，不含隐私、密钥或受限题目 |
| [evidence/verify_output.txt](evidence/verify_output.txt) | 固定提交上的完整运行输出，含版本、哈希、具体姿态和全部复算数字 | 本次运行生成，按 CC BY 4.0 提供 | 完全公开，仅含公开代码行、数学姿态和汇总数字 |

### AI 参与与利益关系

本调查的选题、源码阅读、脚本编写、复算与草稿撰写由 AI 助手（DeepSeek）完成；与 ManiSkill 作者、维护者或相关论文作者无利益关系。公开 PR 前由操作者核对正文、附件与预览并确认公开；尚未经过独立第三方人工科学复核。上游 `mani-skill/ManiSkill` 代码为 Apache-2.0，论文为 CC BY 4.0；本稿只链接并按固定提交读取公开源码，不再分发。
