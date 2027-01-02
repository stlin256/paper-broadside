# 新主张 · https://arxiv.org/abs/2408.00714v2

## 一句话标题

SAM 2 视频评测中，遮挡时多报一次物体，分数反而能从 0 升到 33.3

## 一分钟读懂

给出视频第一帧的物体轮廓，接下来要逐帧标出它在哪里。假设物体消失两帧再出现。两组预测都漏掉了它的再次出现，其中一组还在遮挡时多报一次。SAM 2 的公开评测器却给多报的一组更高分。因为这次误报让程序提前开始计分，下一帧的正确空白也跟着得了分。两组视频和帧都交齐了。这里用自造的黑白标记验证计分方法，未测论文模型。

## 原说法

SAM 2 论文用第一帧的标记提示模型，再按区域重叠和边界吻合度评分。官方 SA-V 视频评测说明跳过首尾标注帧。要核对的是，在同一目标的相同中间帧上，额外增加一次误报，会不会改变参与计分的帧数。

## 动手核对

用 1 表示画着同一方块，0 表示空白。五帧真值为 10011，甲报 10001，乙报 11001。划掉首尾，得到真值 001、甲 000、乙 100。逐位相同得 1，不同得 0。先算三位平均。再试从真值或预测第一次出现 1 的位置开始算，两种算法各选谁？

## 核对结果

固定三帧，甲得 66.7，乙得 33.3。原程序只给甲计最后一帧，得到 0。乙多报一次，反而三帧都计，得到 33.3。默认和严格模式一致。另穷举五个计分帧的 1200 对构造输入，增加一次误报后有 39 对得分上升。

## 证据边界

程序可能想从物体首次出现时起算。但第一帧本来已经给出了物体，跳过首帧后，计分起点又会受预测影响。真实视频若在首个计分帧仍见到目标，就不会触发此例。没有测真实发生率或重算论文表格。

## 来源定位

https://arxiv.org/abs/2408.00714v2 第 11 页 SA-V 首帧提示评测。
https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/sav_dataset/README.md#L146 评测帧范围。
https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/sav_dataset/utils/sav_benchmark.py#L237-L266 目标何时参与计分。

## 调查记录

### 从视频分割任务到可检验的预期

Ravi 等的 [SAM 2: Segment Anything in Images and Videos](https://proceedings.iclr.cc/paper_files/paper/2025/file/45c1f6a8cbf2da59ebf2c802b4f742cd-Paper-Conference.pdf#page=10)（ICLR 2025）表 6 比较给定首帧真值的跟踪表现。[第 7 页](https://proceedings.iclr.cc/paper_files/paper/2025/file/45c1f6a8cbf2da59ebf2c802b4f742cd-Paper-Conference.pdf#page=7) 提到验证和测试时特意选择有遮挡、消失和重现的目标。另核对了 [2024-10-28 的预印本 v2](https://arxiv.org/pdf/2408.00714v2#page=11)。本文只讨论项目公开发布的 SA-V 评测器，对论文表 6 的实际运行版本不作假设。

区域分数 J 衡量预测与真值的交并比，边界分数 F 衡量轮廓吻合程度。下述黑白标记只有空白与固定实心方块两种。两者相同则原程序的 J、F 都是 1，只有一边非空则都是 0。因此不必选择两项指标的权重就能复算。问题在于用于取平均的帧是否固定。

如果目标在第一帧已经指定，之后给两个方法相同的真值和相同的帧范围，仅把一次正确的空白改成错误的前景，两项指标都不应提高。若始终对同一组帧取平均，或判断起点完全由真值决定，下述反例便不会发生。

### 先排除目录缺失

[官方命令](https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/sav_dataset/README.md#L104-L125) 调用 [sav_evaluator.py](https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/sav_dataset/sav_evaluator.py#L55-L89)。默认允许对预测目录和真值目录的交集计分，[源码](https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/sav_dataset/utils/sav_benchmark.py#L326-L335) 说明这种选择适用于只预测验证子集的情况。本次两套预测均包含同一个视频、同一个对象、同样五个有明确文件名的标注帧。没有缺文件、删视频或换数据划分。开启 `--strict` 后结果不变。

[官方说明第 146 行](https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/sav_dataset/README.md#L146) 明确首尾标注帧不参加评测。[VideoEvaluator](https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/sav_dataset/utils/sav_benchmark.py#L45-L71) 先裁掉首尾，然后新建计分器。帧按文件名排序，每个目标有独立的标记目录，但计分器从空集合开始，尚未把目录对应的目标登记进去。

### 哪一帧开始取平均

[feed_frame](https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/sav_dataset/utils/sav_benchmark.py#L237-L266) 逐帧收集到目前为止在真值或预测里出现过的非零标记，只对这两个集合的并集追加分数。[空白对空白的 J](https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/sav_dataset/utils/sav_benchmark.py#L214-L221) 和 [F](https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/sav_dataset/utils/sav_benchmark.py#L284-L313) 都是满分，但目标尚未登记时不会形成这条记录。一旦出现，以后就一直计。最后只为在真值中出现过的物体计算均值。

五帧示例中，首帧已给出目标，最后一帧两种方法也都正确。原程序对中间三帧的记录如下。表中破折号表示这帧根本没有进入该目标的分母。

| 中间帧 | 真值 | 甲预测 | 甲计分 | 乙预测 | 乙计分 |
| --- | --- | --- | --- | --- | --- |
| 第 1 帧 | 空 | 空 | — | 方块 | 0 |
| 第 2 帧 | 空 | 空 | — | 空 | 1 |
| 第 3 帧 | 方块 | 空 | 0 | 空 | 0 |
| 均值乘 100 | | | 0/1 = 0 | | 1/3 ≈ 33.3 |

即使设计意图是略过初次出现之前的空帧，若以首次真值出现为准，两组在此例也都只计最后一帧，得分相同。公开程序中仅改变预测就能改变计分起点，导致两套预测的优劣关系反转。

### 官方入口与反向对照

[原创程序](evidence/audit.py) 实际生成五组 32×32 的单通道 PNG 数组。非空部分均为同一块 12×12 正方形。对每套预测分别运行原命令行的默认范围、严格检查目录、严格检查并保留首尾三种设置。每次都核对终端和官方生成的 CSV，没有另写总体汇总器替代官方实现。

| 同一个五帧输入 | 甲 | 乙 |
| --- | ---: | ---: |
| 官方默认 | 0.0 | 33.3 |
| 官方严格模式 | 0.0 | 33.3 |
| 保留首尾且严格检查 | 80.0 | 60.0 |
| 预先登记目标，只算中间三帧 | 66.7 | 33.3 |

保留首尾会改变协议，仅作为方向检查。预先登记目标则保持原三帧范围。后者同时用逐帧手算和下述公开改动核对。

2026-12-31 核查时固定 [官方主分支](https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/sav_dataset/utils/sav_benchmark.py) 及 [首次发布版](https://github.com/facebookresearch/sam2/blob/0c5f8c54321b08c451d7680e12892f8017f819ca/sav_dataset/utils/sav_benchmark.py)。两版的 VideoEvaluator 在同一组文件上都给甲 0、乙 33.3。两份计分文件只差一处断言文字。

相关的[上游 PR #784](https://github.com/facebookresearch/sam2/pull/784) 由 raman118 提交，已关闭且未合并。它讨论了去掉首尾后真值全空导致汇总失败的情况。[提案版本](https://github.com/raman118/sam2/blob/19598a317bc452301c82eafc6be03d57d06cd39d/sav_dataset/utils/sav_benchmark.py) 会先登记目标，另有目录和边界处理变更。本次用它的 VideoEvaluator 复算得到 66.7 和 33.3。这里只把该提案作为对照，不视为官方更正。本稿的中间帧真值始终至少出现一次，两个方法都能正常出分，考察的是多一次误报反而能获益。

### 五个计分帧的穷举

这项另用五个中间计分帧，不含首尾。每帧仍只允许空白或固定方块。真值除全零外有 31 种，预测 32 种。对 992 种搭配运行原 Evaluator，逐条对照开始计分的帧及其后每个得分。每次只选一处原本真值和预测都为空的位置，把预测改成方块，共有 5 × 15 × 16 = 1200 个有方向的配对。

| 条件 | 对数 | 增加误报后升分 | 持平 | 降分 |
| --- | ---: | ---: | ---: | ---: |
| 首个计分帧目标可见 | 512 | 0 | 0 | 512 |
| 首个计分帧目标不可见 | 688 | 39 | 31 | 618 |
| 合计 | 1200 | 39 | 31 | 1130 |

只给同一个原计分器预先加入目标编号，其他逻辑不动，1200 对全部下降 20 分。这项单独改变初始集合的对照排除了 #784 中其他改动的影响。39/1200 是构造空间内的计数，不能当成视频数据集上的比例。

### 复算和公开范围

[实跑汇总](evidence/results.json) 含文件哈希、版本、逐帧得分及计数。以下在本稿目录使用全新的实验目录，不需要权重、原视频或原始标注。第二次重做请另选新目录。官方脚本会在两套自建预测目录里写各自的 results.csv，程序提取每次结果后再运行下一组。

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python numpy==1.26.4 scipy==1.15.3 opencv-python-headless==4.11.0.86 scikit-image==0.25.2 pillow==11.3.0 tqdm==4.67.1
mkdir -p source/utils
curl --retry 2 -fsSL https://raw.githubusercontent.com/facebookresearch/sam2/2b90b9f5ceec907a1c18123530e92e794ad901a4/sav_dataset/sav_evaluator.py -o source/sav_evaluator.py
curl --retry 2 -fsSL https://raw.githubusercontent.com/facebookresearch/sam2/2b90b9f5ceec907a1c18123530e92e794ad901a4/sav_dataset/utils/sav_benchmark.py -o source/utils/sav_benchmark.py
curl --retry 2 -fsSL https://raw.githubusercontent.com/facebookresearch/sam2/0c5f8c54321b08c451d7680e12892f8017f819ca/sav_dataset/utils/sav_benchmark.py -o source/initial.py
curl --retry 2 -fsSL https://raw.githubusercontent.com/raman118/sam2/19598a317bc452301c82eafc6be03d57d06cd39d/sav_dataset/utils/sav_benchmark.py -o source/pr784.py
for n in 0 1 2 3 4
do
  .venv/bin/python -B evidence/audit.py --work inputs --frame "$n"
done
.venv/bin/python -B evidence/audit.py --work inputs --source source > rerun.json
```

按论文名、编号、视频评测器和计分机制核对本站登记、投稿、作者仓库历史和公开讨论。没有找到同一项本站登记。只验证了公开代码在指定输入上的行为，没有运行 SAM 2、统计真实序列或重新计算任何论文排名。不同版本和辅助检查共享代码来源。

本文与原创程序按 MITNC-1.0 提供，原创输入设计和统计按 CC BY 4.0 提供。官方评测软件及其引用的实现保留[原有许可](https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/sav_dataset/LICENSE)。没有随稿分发第三方代码、图片或数据。OpenAI Codex（GPT-6、gpt-6.1-terra）参与检索、复算、写作和网页核对。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/sav_dataset/utils/sav_benchmark.py#L250-L253
定位 2b90b9f5，sav_benchmark.py 第 250–253 行（facebookresearch/sam2，Apache-2.0）
批注 真值和预测出现过的对象都会累积。一次提前的误报可以使后面的空帧也参与这个对象的计分。
~~~
self.objects_in_gt.update(set(gt_objects))
self.objects_in_masks.update(set(mask_objects))

all_objects = ⟦self.objects_in_gt.union(self.objects_in_masks)⟧
~~~
