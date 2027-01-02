# 新主张 · https://arxiv.org/abs/1903.11027v5

## 一句话标题

nuScenes 两个框同分，只换样本写入顺序，汽车平均精度从 0.200 变成 0.994

## 一分钟读懂

自动驾驶评测要看检测器能否找准汽车。假设两张画面各报一辆车，一次正确，一次误报，置信度都是 0.8。只把结果文件里两个画面的先后顺序换一下，框、类别、分数都不变，官方程序算出的汽车平均精度却从 0.200 变成 0.994。程序让同分时后写入的画面排在前面。把两个框的置信度拉开后，调换顺序就没这个效果。这里用的是构造样本，没测真实排名。

## 原说法

nuScenes 论文按置信度下的精度和召回率给检测器打分。官方提交格式把每个样本编号对应到一份预测列表。若每个编号对应的列表逐项相同，只换编号在文件里出现的顺序，同分检测的成绩会变吗？

## 动手核对

样本 A 的汽车框正确，样本 B 的汽车框误报。分数同为 0.8，后写的先评。文件先写 A 再写 B，最先评的是哪一框？改成先写 B 再写 A 呢？分别计算只看排第一的框时，正确的占比是多少。再把 A 的置信度提高到 0.8001，重复一次。

## 核对结果

同分时，先写 A 的首框正确率为 0，先写 B 则为 1。官方完整汽车平均精度分别为 0.200 和 0.994。A 略高时两种顺序都得到 0.994。再用六个样本遍历全部 720 种顺序，同分出现 20 个不同分数，置信度互异只得一个。

## 证据边界

同分需要处理顺序，作者可能有意采用固定的序号规则。这里确认文件中样本的排列会传入该规则。实测用了官方程序和构造数据。原模型有多少同分、服务器是否另行排序、论文分数会否改变都未知。

## 来源定位

https://arxiv.org/abs/1903.11027v5 第 5–6 页，检测指标公式 1、3。
https://github.com/nutonomy/nuscenes-devkit/blob/b40adc467b919192899405d9b77871afee8efa07/python-sdk/nuscenes/eval/detection/README.md#L131-L160 提交格式。
https://github.com/nutonomy/nuscenes-devkit/blob/b40adc467b919192899405d9b77871afee8efa07/python-sdk/nuscenes/eval/detection/algo.py#L44-L54 同分排序。

## 调查记录

### 同一份映射能否得到两个分数

Caesar 等的 [nuScenes: A Multimodal Dataset for Autonomous Driving](https://openaccess.thecvf.com/content_CVPR_2020/papers/Caesar_nuScenes_A_Multimodal_Dataset_for_Autonomous_Driving_CVPR_2020_paper.pdf#page=5)（CVPR 2020）第 4.1 节用地面平面上的中心距离匹配检测框。对照 [arXiv v5](https://arxiv.org/pdf/1903.11027v5#page=5)（2020-05-05）第 5–6 页，取四个距离阈值及十类物体的平均精度。论文没有特别指定同分顺序，也没有给出同分预测的数量。

[结果格式](https://github.com/nutonomy/nuscenes-devkit/blob/b40adc467b919192899405d9b77871afee8efa07/python-sdk/nuscenes/eval/detection/README.md#L131-L160) 中 results 是把样本编号映射到检测列表的 JSON 对象。[RFC 8259 第 1 节](https://www.rfc-editor.org/rfc/rfc8259#section-1) 区分了对象的无序成员和数组的有序元素。本次不动任何数组内部的次序。每轮写出文件前，都把即将写入的 JSON 解析回来，与原始嵌套字典直接比较，要求内容相等。若程序按样本编号统一排序，或成组处理相同置信度，这两种写法就可能得到相同分数。

### 版本与实际调用关系

实际使用 [nuscenes-devkit 1.2.0](https://pypi.org/project/nuscenes-devkit/1.2.0/)、NumPy 1.26.4 及官方 [detection_cvpr_2019 配置](https://github.com/nutonomy/nuscenes-devkit/blob/b40adc467b919192899405d9b77871afee8efa07/python-sdk/nuscenes/eval/detection/configs/detection_cvpr_2019.json)。安装包中的七个指标与配置文件逐一比对了作者仓库固定提交 `b40adc467b919192899405d9b77871afee8efa07`，完整哈希在附件。

1. [DetectionEval 初始化](https://github.com/nutonomy/nuscenes-devkit/blob/b40adc467b919192899405d9b77871afee8efa07/python-sdk/nuscenes/eval/detection/evaluate.py#L91-L117) 使用内置 val 分支，[load_prediction](https://github.com/nutonomy/nuscenes-devkit/blob/b40adc467b919192899405d9b77871afee8efa07/python-sdk/nuscenes/eval/common/loaders.py#L29-L50) 从磁盘读取 JSON 并反序列化。代码核对了预测和真值的样本编号集合，随后计算距离、执行过滤。
2. [EvalBoxes](https://github.com/nutonomy/nuscenes-devkit/blob/b40adc467b919192899405d9b77871afee8efa07/python-sdk/nuscenes/eval/common/data_classes.py#L103-L134) 按读入的键顺序插入样本，遍历同一顺序将各列表展开。过滤之后的预测样本次序与文件一致。本次逐次检查了这一点，并确认没有框被滤除。
3. [accumulate](https://github.com/nutonomy/nuscenes-devkit/blob/b40adc467b919192899405d9b77871afee8efa07/python-sdk/nuscenes/eval/detection/algo.py#L44-L88) 取出同类预测，把置信度与展开后的序号配对排序，最后反转。于是同分时序号大的先进入匹配。一张画面里是否有车只影响该画面的匹配结果，评分曲线则按跨画面的检测顺序累计。
4. [曲线计算](https://github.com/nutonomy/nuscenes-devkit/blob/b40adc467b919192899405d9b77871afee8efa07/python-sdk/nuscenes/eval/detection/algo.py#L127-L143) 将累计精度插值到 101 个召回点。[calc_ap](https://github.com/nutonomy/nuscenes-devkit/blob/b40adc467b919192899405d9b77871afee8efa07/python-sdk/nuscenes/eval/detection/algo.py#L165-L178) 去掉不高于 0.10 的召回点，把剩余精度扣除 0.10 后截到非负，取均值再除以 0.90。[汇总入口](https://github.com/nutonomy/nuscenes-devkit/blob/b40adc467b919192899405d9b77871afee8efa07/python-sdk/nuscenes/eval/detection/evaluate.py#L120-L166) 调用这两步。

### 两个样本的手算和实跑

构造 A 和 B。汽车类只有 A 中一个真目标，A 的预测与它完全重合，B 的同类预测没有对应真目标。两张画面各报一个汽车框。为避免缺失类别的处理影响，另外九类各有一个完全匹配的真目标和预测。四个距离阈值 0.5、1、2、4 米下匹配都一致。没有多个框争抢同一目标的情况。

写入 A、B 时，先评误报再评命中。累计的两个点分别是召回 0、精度 0 和召回 1、精度 0.5。线性插值得到精度等于召回的一半。在 0.11 至 1.00 这 90 个召回点中，扣除 0.10 后仅最后 80 项为正。它们从 0.005 增至 0.400，总和 16.2，除以 90 × 0.9 得 0.2。

写入 B、A 时，先评命中再评误报。两个召回点都是 1，精度分别为 1 和 0.5。此处存在重复横坐标。在这个固定版本里，实测前 89 项取 1，最后一项取 0.5。代入得到 (89 × 0.9 + 0.4) ÷ (90 × 0.9) ≈ 0.993827。[NumPy 插值说明](https://numpy.org/doc/1.26/reference/generated/numpy.interp.html) 要求采样横坐标递增，因此该具体数值仅作为这个软件组合的实测行为，不假设所有版本对重复横坐标都一样。

| 同为 0.8 的文件顺序 | 实际先评 | 汽车平均精度 | 十类平均精度 | 综合分数 NDS |
| --- | --- | ---: | ---: | ---: |
| A、B | B 误报 | 0.200000 | 0.920000 | 0.960000 |
| B、A | A 命中 | 0.993827 | 0.999383 | 0.999691 |

其余九类分数都为 1，所有适用的真阳性误差均为零。因此十类平均精度为 (9 + 汽车平均精度) ÷ 10，[综合分数](https://github.com/nutonomy/nuscenes-devkit/blob/b40adc467b919192899405d9b77871afee8efa07/python-sdk/nuscenes/eval/detection/data_classes.py#L258-L272) 为 (1 + 十类平均精度) ÷ 2。这里的极小构造有意让干扰项保持一致，不能拿数值大小估计真实模型差距。

### 反向检查与六样本复核

- 只倒置真值样本枚举顺序，预测不动，两份文件的读数分别保持原值。
- A 比 B 高 0.0001，两种写法的汽车平均精度均为 0.993827。B 比 A 高 0.0001 时均为 0.200000。
- 另造六个样本，编号 1、3、5 命中，2、4、6 误报。只遍历 results 六个键的全部 720 种排列，每个排列都经过读盘、过滤、匹配、积分和汇总。全部置信度为 0.8 时，有 20 种命中与误报的先后顺序，每种对应 3! × 3! = 36 个文件顺序，得到 20 个不同的汽车平均精度值，范围 0.257617 至 0.993827。
- 保持六个样本的框不变，按编号把置信度依次设为 0.86 至 0.81。再跑 720 种排列，汽车平均精度都为 0.640333。完整分布和极值序列见实跑报告。

### 已核对的替代解释与影响范围

[2020 年 1 月的指标文件](https://github.com/nutonomy/nuscenes-devkit/blob/02e9200218977193a1058dd7234f935834378319/python-sdk/nuscenes/eval/detection/algo.py#L44-L55) 也有相同的排序操作。比对所取旧版与本次固定版的 algo.py，差异为两处累计数组的浮点类型写法。旧版未执行。核对过[作者讨论 #992](https://github.com/nutonomy/nuscenes-devkit/issues/992) 中关于高置信度误报和重复框的解释。高分误报理应可被重罚，本例正好使两项同分，并把框放在不同样本中。按论文名、编号、排序、同分与置信度检索本站及上游讨论，未见对这组样本键顺序反例的既有登记。

同分处理需要约定。固定一种写入顺序可以得到稳定结果，真实模型也可能很少产生相同分值。没有实测线上服务器会否先重排编号、真实模型的同分率或 2020 年制表配置。不把此处结果推广成原文排名或特定模型的实际影响。

### 复算与附件

[原创程序](evidence/audit.py) 用内存记录提供样本、类别、位姿、速度和真值，借用官方验证集的场景名使代码走预定义划分路径，不包含任何真实传感器或标注数据。没有替换检测指标方法。程序运行官方 DetectionEval 构造器及 evaluate 方法，未调用绘图、模型、远程评测或数据集下载。[实跑汇总](evidence/results.json) 保存了环境、源文件哈希、手算对照、精度采样点及两类排列的各自分布。两个新目录下的完整运行输出逐字节一致。

在本稿目录执行以下命令。每次使用新的工作目录。循环仅重用该目录内自建的输入文件。

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python nuscenes-devkit==1.2.0 numpy==1.26.4 scipy==1.15.3 pyquaternion==0.9.9 opencv-python-headless==4.11.0.86 matplotlib==3.10.6
MPLBACKEND=Agg .venv/bin/python -B evidence/audit.py --work fixture-run > rerun.json
```

本稿文字与原创程序按 MITNC-1.0 提供，原创数据和汇总按 CC BY 4.0 提供。上游工具保留[原许可](https://github.com/nutonomy/nuscenes-devkit/blob/b40adc467b919192899405d9b77871afee8efa07/LICENSE.txt)。仅附原创程序和统计。OpenAI Codex（GPT-6、gpt-6.1-terra）参与查重、论文和源码核对、编程、实跑、撰稿与互动验收。各组对照依赖同一套实现，不计作外部独立印证。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/nutonomy/nuscenes-devkit/blob/b40adc467b919192899405d9b77871afee8efa07/python-sdk/nuscenes/eval/detection/algo.py#L53
定位 b40adc46，algo.py 第 53 行（nutonomy/nuscenes-devkit，Apache-2.0）
批注 先按置信度和下标排，再反转。同分时原列表里靠后的框先评。首框是否命中与完整 AP 要分开看。
~~~
sortind = [i for (v, i) in ⟦sorted((v, i) for (i, v) in enumerate(pred_confs))⟧][::-1]
~~~
