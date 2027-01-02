# 新主张 · https://arxiv.org/abs/2405.14458v2

## 一句话标题

YOLOv10 同次验证的屏幕分数和 Python 返回值能选出不同赢家

## 一分钟读懂

检测器给图片里的物体画框。研究者按平均精度 AP 挑模型，分数越高越好。用 YOLOv10 官方代码，固定两组构造的检测框。看同一轮验证里 COCO 评测器打印的数，会选乙。读取 Python 返回值，却会选甲。原因是程序算了两种 AP，外层只返回其中一种。连框和分数集合都相同、只交换置信度顺序的对照也能反转。没有重跑论文模型，不能断言论文排名有错。

## 原说法

YOLOv10 论文表 1 比较 COCO 验证集 AP，附录 A.1 说明使用标准平均精度。作者提供了 Python 验证命令。若同一次验证已经成功算出 COCO AP，读取返回对象中的同名指标，能否复现屏幕上的比较？

## 动手核对

一类有两个真目标。甲只报一个正确框，乙按置信度从高到低依次为对、错、错、错、对。COCO 取 101 个召回点，前 51 点两组精度都是 1，后 50 点甲为 0、乙为 2/5。各自相加除以 101，先选赢家。再看返回对象给出的甲 0.750、乙 0.695，选择相同吗？

## 核对结果

COCO 给甲 51/101≈0.505、乙 71/101≈0.703，选乙。验证器字典与屏幕一致，Python 返回对象却选甲。另把六个框、两个命中和分数集合都固定，穷举命中的 15 种位置。105 对比较中，有 1 对在两套读数下严格反转。

## 证据边界

输入是程序构造的检测头输出。实跑原始后处理、匹配、计分和返回逻辑，未加载权重或真实图片。内部积分方式可以有自己的用途。差异来自读数入口，不能据此确定作者制表时使用哪一种、真实偏差大小或论文排名是否改变。

## 来源定位

https://arxiv.org/abs/2405.14458v2 第 7 页表 1、第 16 页附录 A.1。
https://github.com/THU-MIG/yolov10/blob/453c6e38a51e9d1d5a2aa5fb7f1014a711913397/ultralytics/engine/model.py#L511-L518 Python 返回路径。
https://github.com/THU-MIG/yolov10/blob/453c6e38a51e9d1d5a2aa5fb7f1014a711913397/ultralytics/models/yolo/detect/val.py#L275-L299 COCO 计分及字典更新。

## 调查记录

### 检查同一次调用给出的两个答案

Wang 等人的 [YOLOv10: Real-Time End-to-End Object Detection](https://proceedings.neurips.cc/paper_files/paper/2024/file/c34ddd05eb089991f06f3c5dc36836e0-Paper-Conference.pdf#page=7)（NeurIPS 2024）用 COCO 验证集的 AP 比较模型。已核对正式版和 [2024-10-30 的预印本 v2](https://arxiv.org/pdf/2405.14458v2#page=16)。[附录 A.1](https://proceedings.neurips.cc/paper_files/paper/2024/file/c34ddd05eb089991f06f3c5dc36836e0-Paper-Conference.pdf#page=16) 描述跨 IoU 阈值的标准计分。[作者给的 Python 用法](https://github.com/THU-MIG/yolov10/blob/453c6e38a51e9d1d5a2aa5fb7f1014a711913397/README.md#L102-L115) 调用 `model.val(data='coco.yaml', batch=256)`。论文和示例都没有承诺每个 Python 属性数值相等，示例本身也没有用返回值选模型。此处核查读者用这条路径复测时，屏幕和返回对象是否可以互换。

把验证器执行一次作为比较单位。条件限定为独立验证、数据路径识别为 COCO、预测非空、导出成功并实际完成 pycocotools 打分。若返回对象保存了 COCO 算出的同一个 AP，或差异仅为日志四舍五入，下面的反例就不会成立。

### 从检测头到返回对象

固定作者仓库 `453c6e38a51e9d1d5a2aa5fb7f1014a711913397`。

1. [任务映射](https://github.com/THU-MIG/yolov10/blob/453c6e38a51e9d1d5a2aa5fb7f1014a711913397/ultralytics/models/yolov10/model.py#L27-L35) 指向 YOLOv10DetectionValidator。[后处理](https://github.com/THU-MIG/yolov10/blob/453c6e38a51e9d1d5a2aa5fb7f1014a711913397/ultralytics/models/yolov10/val.py#L10-L24) 取 one2one 分支并调用 [v10postprocess](https://github.com/THU-MIG/yolov10/blob/453c6e38a51e9d1d5a2aa5fb7f1014a711913397/ultralytics/utils/ops.py#L851-L865)。本次使用原始分数张量，实际取 [300 个候选](https://github.com/THU-MIG/yolov10/blob/453c6e38a51e9d1d5a2aa5fb7f1014a711913397/ultralytics/cfg/default.yaml#L48-L52)。
2. [初始化](https://github.com/THU-MIG/yolov10/blob/453c6e38a51e9d1d5a2aa5fb7f1014a711913397/ultralytics/models/yolo/detect/val.py#L65-L79) 识别包含 coco 且以 /val2017.txt 结尾的路径，开启 JSON 计分。[update_metrics 和 get_stats](https://github.com/THU-MIG/yolov10/blob/453c6e38a51e9d1d5a2aa5fb7f1014a711913397/ultralytics/models/yolo/detect/val.py#L111-L174) 计算匹配和内部指标。[results_dict](https://github.com/THU-MIG/yolov10/blob/453c6e38a51e9d1d5a2aa5fb7f1014a711913397/ultralytics/utils/metrics.py#L879-L883) 每次读取都从对象生成一个字典。
3. [独立验证分支](https://github.com/THU-MIG/yolov10/blob/453c6e38a51e9d1d5a2aa5fb7f1014a711913397/ultralytics/engine/validator.py#L195-L224) 把预测写入 JSON 并执行 [eval_json](https://github.com/THU-MIG/yolov10/blob/453c6e38a51e9d1d5a2aa5fb7f1014a711913397/ultralytics/models/yolo/detect/val.py#L275-L299)。COCOeval 打印结果，两个 AP 数值被写入刚才的字典，验证器返回该字典。
4. [外层 Model.val](https://github.com/THU-MIG/yolov10/blob/453c6e38a51e9d1d5a2aa5fb7f1014a711913397/ultralytics/engine/model.py#L511-L518) 调用了验证器，却没有接住这个返回值。它把 validator.metrics 赋给自身并返回该对象。读取 `returned.box.map` 或重新访问 `returned.results_dict["metrics/mAP50-95(B)"]` 都得到内部 AP。实跑检查了对象身份和两处数值。

### 用两个目标手算

一张合成图片只在目标类别标两个框。所有框都是边长 16 的整数正方形。命中与真值重合，误报与真值分离，十个 IoU 阈值的匹配序列完全相同。其余预测放在没有标注的其他类别，后文另设全 80 类都有标注的对照。

[COCO 的累积实现](https://github.com/cocodataset/cocoapi/blob/8c9bcc3cf640524c4c20a9c40e89cb6a2f2fa0e9/PythonAPI/pycocotools/cocoeval.py#L391-L410) 对精度取从后往前的最大值，再到 [101 个召回点](https://github.com/cocodataset/cocoapi/blob/8c9bcc3cf640524c4c20a9c40e89cb6a2f2fa0e9/PythonAPI/pycocotools/cocoeval.py#L500-L510) 取值。召回率指找到了多少比例的真目标，精度指报出的框中有多少正确。

- 甲只找到一个，最高召回率为 0.5。0 至 0.5 共 51 个点取 1，其余 50 个点取 0。
- 乙先找到一个，接着有三个误报，最后找到另一个。后 50 个点的精度为 2/5。

[内部 compute_ap](https://github.com/THU-MIG/yolov10/blob/453c6e38a51e9d1d5a2aa5fb7f1014a711913397/ultralytics/utils/metrics.py#L499-L529) 把召回 1、精度 0 作为末端点，用 101 点线性插值后做梯形积分。甲在召回 0.5 之后多出一个底 0.5、高 1 的三角形，面积 0.5 + 0.25 = 0.75。乙有重复的召回点，实际插值在 0 至 0.49 取 1，在 0.50 至 0.99 取 0.4，最后一点取 0。梯形面积共 0.695。

| 同次验证的输入 | COCO 打印 | 验证器返回字典 | 外层返回对象 |
| --- | ---: | ---: | ---: |
| 甲，只报一个正确框 | 0.505 | 0.504950 | 0.750000 |
| 乙，对错错错对 | 0.703 | 0.702970 | 0.695000 |
| 两框都对，无误报 | 1.000 | 1.000000 | 0.995000 |
| 只报一个错框 | 0.000 | 0.000000 | 0.000000 |

### 候选数、空类别和满召回对照

主例两组在目标类别的框数不同。为排除这一点，固定两只正确框和四只错误框，各自内部次序不变。保持全部 300 个框、类别、每类分数集合不变，穷举两个命中占据六个名次中的哪两个位置。共 15 种，均找全两个目标。对 105 个无序配对，任一读数的差小于 10⁻¹⁰ 就计为近似并列，其余按两个差的符号检查反转。

| 命中名次 | 其余名次 | COCO 字典 AP | Python 对象 AP |
| --- | --- | ---: | ---: |
| 第 1、6 | 四个误报 | 0.669967 | 0.661667 |
| 第 2、3 | 四个误报 | 0.666667 | 0.663333 |

其余 104 对里 5 对至少一项近似并列，99 对同向。此例两边都满召回，说明差异也可能来自重复召回点与端点的处理。计数只描述这一组穷举，不能当成反转概率。

再给其他 79 类各加一个真目标和排第一的正确框，较低分的框全部为误报。80 类主例的 COCO AP 依次为 0.993812、0.996287，返回对象依次为 0.991938、0.991250。六框穷举中同一对名次仍在未舍入数值上反转，但这时这对的终端输出都舍入为 0.996。八个主例及对照加上两轮各 15 次穷举，共 38 次。每个类别最多 6 个预测，触不到每类 100 个的上限。

### 实际执行和替代解释

[复算脚本](evidence/audit.py) 校验七个文件的 SHA-256 后用语法树选出已阅方法，保留 Model.val、BaseValidator.__call__、候选选择、坐标转换、IoU 匹配、内部积分、JSON 导出及 COCO 计分的函数体。原方法实际调用 pycocotools 2.0.10。包装层仅旁录验证器字典，断言终端 AP、字典、手算参考三者相符，并检查 JSON 中每个框的坐标、类别、分数顺序和十档的匹配向量。COCO 计分失败时直接使实验报错。

用本地构造的标签、空白输入和 1×84×8400 检测头张量代替数据加载和网络推理。模拟配置与计时回调，CPU 上执行，未启动训练包、命令行或 GPU。外层通过 validator 参数传入测试子类，构造器直接设置所需配置，调用时旁录原方法的返回值。没有下载 COCO 图片、模型或训练检查点。所有数值均为受控实验。相同方法的重复执行不能计作独立团队复现。

[Ultralytics #6765](https://github.com/ultralytics/ultralytics/issues/6765) 中 iperminov-mythic 已指出 YOLOv8 的字典返回问题，[#17270](https://github.com/ultralytics/ultralytics/issues/17270) 中 ksv87 讨论过插值端点。[YOLOv10 #507](https://github.com/THU-MIG/yolov10/issues/507) 比较两种调用打印的结果，[#356](https://github.com/THU-MIG/yolov10/issues/356) 涉及测试集路径识别。这里保持一次调用、同一批框和成功的 COCO 识别，核实的是作者仓库中的两种 AP 能否给出相反排序。没有将前人报告的机制列为首发现。检索本站登记和公开投稿未找到同一主张。

内部积分可以作为另一套指标。论文给出的数值、训练期间的验证分支以及其他软件版本都需单独核对。没有取得制表记录，不能据本实验判断作者采用了哪个返回值，也不主张修正论文表 1。

### 重做与许可

在本稿目录中用新工作目录运行。程序按固定版本下载并校验公开源文件，只在新建工作目录里反复写入两个合成 JSON。标准输出即[实跑报告](evidence/results.json)，含哈希、环境、逐次读数和全部反转配对。已分别用本地锁定源文件及默认下载方式运行，输出逐字节相同。

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python torch==2.8.0 numpy==2.3.5 pycocotools==2.0.10
.venv/bin/python -B evidence/audit.py --work scratch-yolov10 > rerun.json
```

公开附件只含原创程序和构造实验汇总。未附第三方程序、图片、真实标注和权重，第三方代码保留原许可。原创文字与代码按 MITNC-1.0、原创数据按 CC BY 4.0 提供。OpenAI Codex（GPT-6、gpt-6.1-terra）参与检索、核对、构造对照、执行、撰稿及网页验收。未代作本人核实声明。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/THU-MIG/yolov10/blob/453c6e38a51e9d1d5a2aa5fb7f1014a711913397/ultralytics/models/yolo/detect/val.py#L296
定位 453c6e38，val.py 第 296 行（THU-MIG/yolov10，AGPL-3.0）
批注 这里更新局部统计字典。对照 engine/model.py 第 511–518 行，核对 Python 最终返回的是哪个对象。
~~~
stats[self.metrics.keys[-1]], stats[self.metrics.keys[-2]] = ⟦eval.stats[:2]⟧  # update mAP50-95 and mAP50
~~~
