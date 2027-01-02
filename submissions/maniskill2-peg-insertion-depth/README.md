# 新主张 · https://arxiv.org/abs/2302.04659v1

## 一句话标题

ManiSkill2 插销示范中，995 条在全部记录时刻都未插到一半，却被标为成功

## 一分钟读懂

机器人把一根方销插进孔里，多深才算成功？ManiSkill2 论文写的是半根。作者公开的 1000 条成功示范中，有 995 条在每个记录时刻，连销子中截面最靠里的部分都还在孔外。公开程序允许销头离孔中心还差 15 毫米就通过。即使额外留出 5 毫米余量，仍有 972 条符合这个观察。容差可能是有意设置，统计只覆盖公开示范，不能据此重算论文里的模型成绩。

## 原说法

ManiSkill2 论文第 4 页把“插入半根”列为侧向插销任务成功的必要条件。第 19 页再次写明深度要求，并列出 1000 条成功示范。这里用作者公开的同名任务轨迹核对这一几何条件。

## 动手核对

看第 0 条示范的最后一个状态。沿孔向内为正，用毫米计。孔入口在 −102.441，销子中心在 −111.269。计入倾斜，中截面最靠里的一点比中心再向内 0.272。把后两个数相加，再与入口比较。后半根碰到入口了吗？还差多少毫米？

## 核对结果

−111.269 + 0.272 = −110.997，离入口还差约 8.56 毫米。程序判成功，因为销头距孔中心只差 8.83 毫米，落在允许的 15 毫米内。全部 1000 条示范都被标成成功，其中 995 条的后半根在全部记录时刻都在孔外。

## 证据边界

复算的是公开示范的离散位姿，不能排除两次记录之间短暂插得更深。15 毫米可能是工程容差。其余 5 条不据此判定。没有重跑策略，也未确认作者制表时的数据与评测配置，不能把示范比例当作模型成功率误差。

## 来源定位

https://arxiv.org/abs/2302.04659v1 第 4 页和第 19 页 PegInsertionSide。
https://github.com/mani-skill/ManiSkill/blob/475c3725c7f3fc4f2266b5de583313bba0a37fdf/mani_skill2/envs/assembly/peg_insertion_side.py#L162-L179 轴向阈值。
https://huggingface.co/datasets/haosulab/ManiSkill2/tree/a1988e0918a9a1f2a9cb46ad7984efc3d422ac63/demos/v0/rigid_body/PegInsertionSide-v0 第 0 至 999 条公开示范。

## 调查记录

### 核查对象和可以推翻结论的证据

Gu 等的 [ManiSkill2: A Unified Benchmark for Generalizable Manipulation Skills](https://openreview.net/forum?id=b_CQDy9vrD1)（ICLR 2023）在[正式版第 4 页](https://openreview.net/pdf?id=b_CQDy9vrD1#page=4) 将插到一半与只要求销头接近孔口的任务区分开来。[附录第 19 页](https://openreview.net/pdf?id=b_CQDy9vrD1#page=19) 同时列出成功标准、1000 条示范和另行评测的回合设置。另核对了 [2023-02-09 预印本 v1](https://arxiv.org/pdf/2302.04659v1#page=19)。

本次只查 PegInsertionSide-v0。若一根方销连后半段最前面的点都仍沿孔轴方向落在入口之外，便不可能已经插入半根。反过来，后半段有点越过入口也不足以说明对准了孔。因此下面只报告能证明未到一半的条件，其余情况保持未判定。若孔口位置、销子半长、坐标变换或轨迹身份取错，或官方另有几何定义，结论需相应调整。

### 公开示范从哪里来

[官方 v0.5.3 下载程序](https://github.com/mani-skill/ManiSkill/blob/493be36121a9dd06071a57172274babe617b789f/mani_skill2/utils/download_demo.py#L72-L79) 列出 PegInsertionSide-v0 的两个文件和版本号 0，[第 179–186 行](https://github.com/mani-skill/ManiSkill/blob/493be36121a9dd06071a57172274babe617b789f/mani_skill2/utils/download_demo.py#L179-L186) 给出存放方式。[固定数据版本](https://huggingface.co/datasets/haosulab/ManiSkill2/tree/a1988e0918a9a1f2a9cb46ad7984efc3d422ac63/demos/v0/rigid_body/PegInsertionSide-v0) 中的 trajectory.json 指向 2022-08-02 的环境提交 `475c3725c7f3fc4f2266b5de583313bba0a37fdf`，控制方式为 pd_joint_pos。按 episode_id 配对 trajectory.h5 中的每一组，双方各 1000 条且一一对应，没有按成绩筛选。

[录制程序](https://github.com/mani-skill/ManiSkill/blob/475c3725c7f3fc4f2266b5de583313bba0a37fdf/mani_skill2/utils/wrappers/record.py#L223-L236) 从每一步的成功标志写出 success，另把初始状态也纳入 env_states。因此 T 个动作对应 T 个标志和 T+1 个状态。汇总共 154419 个动作后状态，连同每条的初始状态共 155419 个离散位姿。末帧还逐条对照元数据中的成功标志与销头坐标。

本稿没有取得论文训练或制表时的归档副本，不把当前能下载的示范等同于论文各项实验的全部输入。论文对模型的另外评测不在分母里。

### 成功判据和物体几何

- [生成器第 22–50 行](https://github.com/mani-skill/ManiSkill/blob/475c3725c7f3fc4f2266b5de583313bba0a37fdf/mani_skill2/envs/assembly/peg_insertion_side.py#L22-L50) 用四个长方体围成沿局部 x 轴的方孔。四个碰撞体沿 x 的半深均为 L，中心 x 为 0，规定插入方向的入口就在 x = −L。
- [第 58–99 行](https://github.com/mani-skill/ManiSkill/blob/475c3725c7f3fc4f2266b5de583313bba0a37fdf/mani_skill2/envs/assembly/peg_insertion_side.py#L58-L99) 将名为 length 的量传给碰撞体的 half_size。故 L 是销子半长，取 75 至 125 毫米，销子全长为 2L。截面的半边长 r 为 15 至 25 毫米。销头中心相对销子中心为 (L, 0, 0)。孔在横向和竖向的半宽是 r 加 3 毫米。
- [第 162–179 行](https://github.com/mani-skill/ManiSkill/blob/475c3725c7f3fc4f2266b5de583313bba0a37fdf/mani_skill2/envs/assembly/peg_insertion_side.py#L162-L179) 只要销头中心在孔坐标系内满足 x ≥ −0.015 米，且 y、z 分别落在孔宽内，就返回成功。[环境入口](https://github.com/mani-skill/ManiSkill/blob/475c3725c7f3fc4f2266b5de583313bba0a37fdf/mani_skill2/envs/sapien_env.py#L425-L433) 读取的正是这个布尔量。横向的 3 毫米间隙和沿插入方向的 15 毫米是两个不同的量。
- 对照[会议期间的实现](https://github.com/mani-skill/ManiSkill/blob/38d9fdcb71d6803beafb64c8f656ecc2fb8c8c11/mani_skill2/envs/assembly/peg_insertion_side.py#L160-L177)和 [v0.5.3](https://github.com/mani-skill/ManiSkill/blob/493be36121a9dd06071a57172274babe617b789f/mani_skill2/envs/assembly/peg_insertion_side.py#L164-L181)，三版所用的孔位姿属性、插入判断和 evaluate 方法语法树一致。脚本校验文件哈希后提取原方法，给每个终态接入由 NumPy 实现的刚体位姿运算。没有导入或重跑 SAPIEN 物理引擎。

单独做一组正对孔口的控制。销子全长 200 毫米，孔入口 x = −100 毫米，y、z 均为 0。实际运行上述成功判定得到下表。

| 销头 x（毫米） | 进入深度（毫米） | 达到 100 毫米 | 官方方法 |
| ---: | ---: | --- | --- |
| −16 | 84 | 否 | 失败 |
| −14 | 86 | 否 | 成功 |
| 0 | 100 | 是 | 成功 |
| 5 | 105 | 是 | 成功 |

### 从记录状态重建后半根的位置

[状态打包顺序](https://github.com/mani-skill/ManiSkill/blob/475c3725c7f3fc4f2266b5de583313bba0a37fdf/mani_skill2/envs/sapien_env.py#L493-L507) 和 [单个物体的 13 个量](https://github.com/mani-skill/ManiSkill/blob/475c3725c7f3fc4f2266b5de583313bba0a37fdf/mani_skill2/utils/sapien_utils.py#L100-L108) 给出位置、四元数、线速度与角速度。在这里，地面之后是销子和孔箱。按从 0 开始、右端不含的切片，销子的位姿占 13:20，箱子占 26:33。按 w、x、y、z 顺序读取四元数。[重置过程](https://github.com/mani-skill/ManiSkill/blob/475c3725c7f3fc4f2266b5de583313bba0a37fdf/mani_skill2/envs/sapien_env.py#L328-L350) 会在初始化前恢复该条记录的随机种子。程序按每条种子重建 L、r 和孔偏移，再独立核对初始位置、箱体不动以及末态销头三轴坐标。

设销子中心在孔坐标系的轴向坐标为 c。把销子自身三个单位轴分别投影到孔的正 x 轴上，所得三个数记为 a、b、d。后半段在自身坐标系中占据 [−L, 0] × [−r, r] × [−r, r]。它在孔方向能到达的最大 x 坐标为

```text
x_max = c + L × max(0, −a) + r × (|b| + |d|)
gap   = −L − x_max
```

只要 gap 为正，整个后半段都还在入口外。此式也覆盖倾斜或方向相反的姿态。另外把该长方体八个顶点分别变换到世界坐标，再逐点投影取最大值，与上式逐帧比较，最大差约 2.22 × 10⁻¹⁶ 米。

以第 0 条为例，最后一次记录的销子半长 102.441 毫米，后半段最前沿仍差 8.556 毫米。这一整条轨迹记录的最小间距为 8.330 毫米。因此“最后又退出来了”无法解释这条轨迹的已记录状态。

### 全量结果与反向检查

初始位置各分量最大绝对误差约 1.49 × 10⁻⁸ 米，末态销头与元数据三轴坐标最大绝对差约 7.68 × 10⁻⁸ 米。原方法对 1000 个末态的判定均与记录一致。用重建的逐步坐标和公开三项阈值复算全部 154419 个动作后标志，差异为 0。以下按每条轨迹计一次。

| 后半段和入口的轴向间距 | 末态满足的条数 | 含初态的每次记录都满足的条数 |
| --- | ---: | ---: |
| 严格大于 0 | 995 | 995 |
| 大于 1 毫米 | 985 | 985 |
| 大于 5 毫米 | 972 | 972 |

末态间距中位数约 8.42 毫米。还直接读取了元数据中的销头 x，995 条为负。这个读数可作交叉检查，不能单独替代考虑旋转后的几何界限。上述 995 条只说明记录时刻达不到半根。其余 5 条也没有因此被重新判成几何成功。

再保留 y、z 和整条运动记录，只换 x 下界。这个对照用于显示读数对容差是否敏感，不能代替使用新奖励后重新训练或运行策略。

| 允许销头距孔中心还差 | 末态通过 | 至少一次动作后通过 |
| ---: | ---: | ---: |
| 15 毫米，原规则 | 1000 | 1000 |
| 10 毫米 | 992 | 993 |
| 5 毫米 | 28 | 28 |
| 1 毫米 | 15 | 15 |
| 0 毫米 | 5 | 5 |

### 解释和适用范围

容差可能是为了缓解控制步长、物理接触或示范生成的误差。公开标签确实符合实现。问题在于只按论文的半根标准理解这些成功标签，会把不同的插入深度当成等价。即便对照全部记录，仍不能排除物理子步间有未保存的短暂运动。没有检查相机图像、训练策略、竞赛服务器或原论文排名。

2026-12-31 按论文题名、编号、任务名、孔口深度和方法名检索本站登记与投稿，另核对官方历史任务文件和公开讨论。StoneT2000 已在 [ManiSkill #1391](https://github.com/mani-skill/ManiSkill/issues/1391) 提出要限制这个任务的 x 偏移上下界。该议题未给出本稿所用示范的轨迹统计。本次工作聚焦 ManiSkill2 的指定数据版本和重建后的半根几何条件，不主张首次提出阈值问题。

### 复算与许可

[原创脚本](evidence/audit.py) 和[实跑报告](evidence/results.json) 提供全部输入版本、哈希、控制组、逐项计数、最大误差和少量派生示例。以下从本稿目录运行，下载的数值源文件与任务实现仅作本地输入。两次完整运行生成逐字节相同的报告。初末态、顶点检查和布尔量复算共用同一公开数据，不能视为多份独立外部证据。

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python numpy==1.26.4 scipy==1.15.3 h5py==3.14.0
mkdir -p inputs
curl -fsSL --retry 2 'https://huggingface.co/datasets/haosulab/ManiSkill2/resolve/a1988e0918a9a1f2a9cb46ad7984efc3d422ac63/demos/v0/rigid_body/PegInsertionSide-v0/trajectory.json' -o inputs/trajectory.json
curl -fsSL --retry 2 'https://huggingface.co/datasets/haosulab/ManiSkill2/resolve/a1988e0918a9a1f2a9cb46ad7984efc3d422ac63/demos/v0/rigid_body/PegInsertionSide-v0/trajectory.h5' -o inputs/trajectory.h5
curl -fsSL --retry 2 'https://raw.githubusercontent.com/haosulab/ManiSkill/475c3725c7f3fc4f2266b5de583313bba0a37fdf/mani_skill2/envs/assembly/peg_insertion_side.py' -o inputs/peg-demo.py
curl -fsSL --retry 2 'https://raw.githubusercontent.com/haosulab/ManiSkill/38d9fdcb71d6803beafb64c8f656ecc2fb8c8c11/mani_skill2/envs/assembly/peg_insertion_side.py' -o inputs/peg-paper.py
curl -fsSL --retry 2 'https://raw.githubusercontent.com/haosulab/ManiSkill/493be36121a9dd06071a57172274babe617b789f/mani_skill2/envs/assembly/peg_insertion_side.py' -o inputs/peg-v053.py
.venv/bin/python -B evidence/audit.py inputs > rerun.json
```

只提交原创文档、程序与派生统计，未附上游源码、示范轨迹、权重或资产。第三方内容保留[代码许可](https://github.com/mani-skill/ManiSkill/blob/493be36121a9dd06071a57172274babe617b789f/LICENSE)和[数据集声明](https://huggingface.co/datasets/haosulab/ManiSkill2)。文档与代码按 MITNC-1.0、原创数据按 CC BY 4.0 提供。OpenAI Codex（GPT-6、gpt-6.1-sol、gpt-6.1-terra）参与选题、资料查验、几何复算、写作和网页验收。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/mani-skill/ManiSkill/blob/475c3725c7f3fc4f2266b5de583313bba0a37fdf/mani_skill2/envs/assembly/peg_insertion_side.py#L168
定位 475c3725，peg_insertion_side.py 第 168 行（mani-skill/ManiSkill，Apache-2.0）
批注 沿孔轴只检验销头坐标是否至少为 −0.015 米，横向另有两项判断。这一步没有检查后半根是否入孔。
~~~
x_flag = ⟦-0.015⟧ <= peg_head_pos_at_hole[0]
~~~
