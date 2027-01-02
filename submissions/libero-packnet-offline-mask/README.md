# 新主张 · https://arxiv.org/abs/2306.03310v2

## 一句话标题

LIBERO 单独复测 PackNet 旧任务时，后学的权重又生效了

## 一分钟读懂

假设机器人先学开抽屉，再学摆碗。回头考开抽屉时，PackNet 应当关掉只为摆碗学到的那部分参数。LIBERO 既能在训练中复测，也能读档后单独复测。用同一份构造存档，单独复测时读档把刚清零的参数写回了。即使考题相同，两个入口用到的参数也可能不同。

## 原说法

LIBERO 用复测旧任务的成功率衡量机器人学新任务后忘了多少。作者提供两种评测入口。在训练中复测第一个任务时，程序会把第二个任务新增的权重清零。

## 动手核对

存档中有两个非零权重，旧任务用 2，新任务新增 −3。两个输入都是 1，输出就是权重之和。甲先读档，再把新任务的权重清零。乙先把新建网络的两个权重都清零，再读回整份存档。请写下两条路径最后的权重，分别求和。

## 核对结果

用构造存档运行公开代码，甲是训练中复测，留下 2 和 0，输出 2。乙是单独复测，读回 2 和 −3，输出 −1。改考第二个任务时，两边都输出 −1。

## 证据边界

差异需要存档里有后学的有效权重。作者可能只用训练中的评测，也可能另有脚本。这里只验证评测代码和构造输入，没跑机器人，不能据此推算论文成功率或排名变化。

## 来源定位

https://arxiv.org/pdf/2306.03310v2#page=6 LIBERO v2 第 6 页式（3）
https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/lifelong/evaluate.py#L164-L179 作者代码 8f1084e 的单独评测入口，对照同版本 algos/packnet.py 第 267–284 行。

## 调查记录

### 核查对象与可推翻的判断

Liu 等，[LIBERO，NeurIPS 2023](https://proceedings.neurips.cc/paper_files/paper/2023/file/8c3c666820ea055a77726d66fc7d447f-Paper-Datasets_and_Benchmarks.pdf#page=6) 第 6 页 §5.1 式（3）用学完任务 i 后在旧任务 j 上的成功率计算遗忘和整体表现。第 8 页表 2 包含 PackNet。[会议附录](https://proceedings.neurips.cc/paper_files/paper/2023/file/8c3c666820ea055a77726d66fc7d447f-Supplemental-Datasets_and_Benchmarks.zip) 中 libero_supp.pdf 的第 3–4 页（印刷页 18–19）说明每一轮保留一部分参数给当前任务。另见 [arXiv v2 第 20 页](https://arxiv.org/pdf/2306.03310v2#page=20)。[作者的使用说明](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/README.md#L135-L166)列出 packnet，提供训练时评测和资源有限时单独运行评测的两种方式。

本稿核查一个可直接验证的预期。学完第二项后，以相同的存档复测第一项，两条路径对线性层和卷积层应启用相同的权重。若单独入口在完整读档后重新应用正确的旧任务掩码，或这版程序禁止用后一任务的存档复测前一任务，则下文质疑不成立。本文只比较参数选择，不要求两个随机策略采样出完全相同的动作。

### 两条路径在哪里分开

以下代码固定在 [8f1084e](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/README.md)。任务从 0 编号。掩码给每个权重标上归属，0 表示空位，1 表示第一项任务，2 表示第二项任务。复测编号 j 时，应保留标签 1 至 j+1。上述标签来自[分配与剪枝方法](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/lifelong/algos/packnet.py#L23-L125)。微调阶段保存的[任务文件](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/lifelong/algos/packnet.py#L171-L189)含参数和掩码，[读取方法](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/lifelong/utils.py#L47-L65)分别返回二者。

1. **训练中复测。** [主循环](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/lifelong/main.py#L214-L239)逐次评测已经见过的任务。[评测入口](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/lifelong/metric.py#L52-L66)调用 [get_eval_algo](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/lifelong/algos/packnet.py#L250-L288)。第 267 行先载入参数，第 269 行转交训练时的掩码，第 283–284 行再清零空位和晚于被测任务的权重。
2. **单独复测。** [命令行参数](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/lifelong/evaluate.py#L75-L114)允许同时指定 `--algo packnet --load_task 1 --task_id 0`，分别选算法、存档和考题。[第 151–179 行](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/lifelong/evaluate.py#L151-L179)把读出的掩码放在 `algo.policy.previous_mask`，实际筛选时读的是新对象的 `algo.previous_masks`。后者由[构造函数](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/lifelong/algos/packnet.py#L19-L29)初始化为全零。随后第 179 行的 `load_state_dict(sd)` 又写回整份参数。
3. **后面还有没有补做？** 在该版本的[后续动作调用](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/lifelong/evaluate.py#L213-L273)中未再应用任务掩码。[BCTransformerPolicy](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/lifelong/models/bc_transformer_policy.py#L289-L304)重置的是历史特征队列，输出动作时从策略头的分布采样。下文分别改动这两处，检查哪一步影响结果。

对任一受控权重，记存档值为 w、归属标签为 m。训练中复测第一个任务时，只有 m 等于 1 的项保留 w，其余置零。单独入口载入后的值为 w。只要某个后来分配的权重非零，这两个有效权重张量就不同。输出是否改变还取决于输入及后续网络。

### 固定同一份存档，分开改两处

[复算程序](evidence/check.py)固定上游 10 个文件的 SHA-256。它抽取并运行原有的分配、剪枝、存取和旧任务筛选方法，以及 `metric.py` 第 62–65 行和 `evaluate.py` 第 164–179 行的实际代码块。用 CPU、替代策略外壳和内存文件隔离模拟器、命令行初始化和磁盘。只读写本次构造的检查点，未加载外部模型。下表是实测代码输出。

先为没有偏置的四输入线性层指定权重 [2, 0.5, 0.3, 0.1]。按[公开设置](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/configs/lifelong/packnet.yaml)剪去当前可用权重的 75%，留下 2。第二轮仅在三个空位写入 [−3, 0.2, 0.1]，再用原程序剪枝。得到权重 [2, −3, 0, 0]，归属 [1, 2, 0, 0]。固定输入 [1, 1, 0, 0]，用同样的四个系数另测一个 1×1 卷积层。

| 用第二轮存档复测第一项 | 线性层 | 卷积层 |
|---|---:|---:|
| 训练中复测 | 2 | 2 |
| 单独复测，保留原代码 | −1 | −1 |
| 只改为使用存档掩码，仍在筛选后读档 | −1 | −1 |
| 只改为先读档，仍从新对象读取全零掩码 | 0 | 0 |
| 先读档，再用存档掩码筛选 | 2 | 2 |

后面三行是本次在内存中修改的对照。考第二项时，两条原路径都得到 −1。只用第一轮存档考第一项，或把输入换为 [1, 0, 0, 0]，两侧都得到 2。输出相同有时只是因为后学权重没有被输入激活。

### 差异能否传到动作输出头

再测试作者的 [GMMHead](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/lifelong/models/policy_head.py#L28-L98)。按 [BCTransformer 配置](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/configs/policy/bc_transformer_policy.yaml)和[输出头配置](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/configs/policy/policy_head/gmm_head.yaml)使用 64 维输入、1024 维隐藏层、5 个混合分量，输出设为 7 维。三次分别设种子 100、200、300。第一轮从随机初始化开始，第二轮只给空位填入另一份初始化值，两轮都运行原剪枝方法，不做训练。

为了隔离动作采样的随机波动，取 64 个单位基向量，比较动作分布的期望。每个向量有任一坐标的绝对差大于 0.000001 即计入。每次旧任务都有 419,904 个权重不同，分母为输出头中 2,239,488 个线性层权重，不含偏置。最新任务的权重差异为零。

| 种子 | 旧任务有差异的输入 | 旧任务 448 个坐标的平均绝对差 | 最新任务有差异的输入 |
|---|---:|---:|---:|
| 100 | 64/64 | 0.00330196 | 0/64 |
| 200 | 64/64 | 0.00400928 | 0/64 |
| 300 | 64/64 | 0.00476444 | 0/64 |

两处一起调整后，各组的动作期望都与训练中复测逐项相同。这里使用的是构造特征，64 个向量不能当作 64 条机器人轨迹，权重计数也不能换算成成功率差。

### 版本、更正和复算范围

2026-12-30 核对[首发代码](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/4f0dd188960c25b608babc7de34e1e20a9d1306f/libero/lifelong/evaluate.py#L164-L179)与[当月修订](https://github.com/Lifelong-Robot-Learning/LIBERO/commit/acc19c849795ba56a444127881613921d8710919)。该修订把层类型检查从 nn 改为 torch.nn，未调整载入顺序。修订后的文件与本次固定版本逐字节相同。首发版这里只作静态比较。

项目[讨论 #33](https://github.com/Lifelong-Robot-Learning/LIBERO/issues/33#issuecomment-2336026415)提到可另外评测保存的检查点，未说明表 2 用哪个入口。[讨论 #97](https://github.com/Lifelong-Robot-Learning/LIBERO/issues/97)涉及构造评测对象时报错，未见针对本次权重差异的更正。两入口的差异也可能来自单独脚本的适用范围比说明书窄。若只评最新任务、检查点已为旧任务预先裁剪，或者整项实验只使用训练中的路径，本例不支持推断其分数受影响。

在本文目录执行以下命令。默认只联网读取固定源文件。已有对应版本的 LIBERO 仓库时，可把 `--root` 指向其根目录离线运行。程序先核对文件摘要，再运行上述代码片段。

~~~bash
python3.12 -m venv .venv
.venv/bin/python -m pip install torch==2.8.0 numpy==2.3.5
.venv/bin/python -B evidence/check.py
~~~

本机为 macOS arm64、CPython 3.12.16、PyTorch 2.8.0，CPU 单线程。两个进程分别通过网络和本地缓存重放，[汇总 JSON](evidence/result.json)逐字节一致。不同数值库可能影响末位和剪枝并列。未运行完整训练、真实检查点或机器人仿真，未独立核对表 2 的原始逐次得分。

OpenAI Codex（GPT-6）检索、阅读原文和代码、设计实验、编写执行脚本并起草。OpenAI Codex（gpt-6.1-terra）协助核对表单预览。使用同一作者项目的不同路径作对照。人工核对及利益关系见 PR 中的实际声明。仅附原创核查程序和构造实验汇总，不附第三方代码、模型或数据。原创文档和程序按 MITNC-1.0、原创汇总按 CC BY 4.0 提供，第三方材料保留原许可。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/lifelong/evaluate.py#L179
定位 8f1084e3，evaluate.py 第 179 行（Lifelong-Robot-Learning/LIBERO，MIT）
批注 第 174 行先把后续任务的权重清零，这里再读入存档。若存档仍有这些权重，构造例的输出就从 2 变为 −1。
~~~
algo.policy.⟦load_state_dict(sd)⟧
~~~
