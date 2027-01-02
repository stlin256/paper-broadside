# 新主张 · https://arxiv.org/abs/2211.03726v2

## 一句话标题

TAP-Vid 附录说计入给定的点，公开评测却跳过它

## 一分钟读懂

TAP-Vid 测试电脑能否在视频里持续追踪一个点。输入已经告诉它某一帧的点在哪里，这一帧还算不算成绩？论文介绍 Kubric-VFS-Like 基线时说算，公开评估入口却排除它。假设只有三帧，给定位置的第一帧答对，后两帧一对一错，位置准确率按两种规则分别为三分之二和二分之一。原实验可能另有计算流程。缺少当时的预测和配置，不能确定表格实际用了哪种规则。

## 原说法

论文 v2 附录 I 第 29 页介绍 Kubric-VFS-Like，明确写评测包含查询点。NeurIPS 2022 正式补充材料第 10 节第 14 页也有同样表述。这里核对的是某个点在它自己的查询时刻是否计分。

## 动手核对

设一条三帧轨迹始终可见，第一帧是查询。预测前两帧准确，第三帧偏差 32 像素，超过全部五个评分阈值。请分别把查询帧计入、排除，计算位置准确率。再只把查询帧的预测改错，判断公开评分会不会变化。

## 核对结果

实际执行固定的 2022 与当前公开评分函数，位置准确率均为 1/2。包含查询帧应为 2/3。只改错查询帧，公开分数保持 1/2。2022 的真实评估方法接入合成推理输出后，也得到 1/2。六帧对照中，程序仅跳过各自查询点，保留同帧的其他预测。

## 证据边界

实测对象是公开代码与合成输入，未运行模型。附录可能保留了过时说明，基线原实验也可能使用另一个内部流程。作者后来说明，二维任务可以直接照抄已知的查询位置。没有原始预测与实验记录，不能重算论文分数、断言排名变化或归因于造假。

## 来源定位

https://arxiv.org/abs/2211.03726v2 附录 I，第29页，Kubric-VFS-Like

https://github.com/google-deepmind/tapnet/blob/10ffedb1ca8ed752321b6e6691482e2e66e580f0/evaluation_datasets.py 第106—112行

https://github.com/google-deepmind/tapnet/issues/113#issuecomment-2278651978 2024年8月作者解释

## 调查记录

### 主张、版本与查重

本稿核查论文对 Kubric-VFS-Like 评测是否包含查询点的说明，与公开通用评估入口不一致。实际运行记录未公开，下面的构造结果只用于区分两种评测规则。

核查日期为 2026-12-31。论文固定为 arXiv:2211.03726v2（2023-03-31）。直接读取 PDF 第29页，并与 [NeurIPS 2022 正式补充材料](https://papers.nips.cc/paper_files/paper/2022/file/58168e8a92994655d6da3939e7cc0918-Supplemental-Datasets_and_Benchmarks.zip) 中 supplementary/TAP-Vid_supplementary.pdf 第14页第10节对照。两处均出现同一说明，排除了 HTML 转换或 PDF 文本提取造成反义的解释。

从[登记库](https://stlin256.github.io/paper-broadside/registry.json)和[现有 PR](https://github.com/stlin256/paper-broadside/pulls)按 TAP-Vid、TAPVid、Tracking Any Point、2211.03726 查重，未见本项。另检索官方仓库关于 metric、query frame、include、trackwise、NaN 的 issue。已知 [issue #34](https://github.com/google-deepmind/tapnet/issues/34) 是 query-first 的查询前帧掩码错误，已在 2023 年修复，不是本稿主张。

### 原文与最强替代解释

附录的表述位于 Kubric-VFS-Like 基线的推理与评测段落。作者先说明逐帧匹配和循环一致性遮挡估计，随后解释为何该基线的指标不完全匹配早先的 Kubric 论文，列举 ResNet-18 和包含查询点。它并未把这句话限定为训练损失，也没有另外定义查询点。本文不将这句话扩展成所有模型的协议声明。

2024-08-09 作者在 [issue #113 的答复](https://github.com/google-deepmind/tapnet/issues/113#issuecomment-2278651978) 中说明，原二维 TAP-Vid 模型可直接输出已知的查询点，三维版本还要估计深度，所以保留查询点。该答复支持公开二维代码的设计理由，是“附录说明过时或写反”的有力解释。它没有说明本文所查的 Kubric-VFS-Like 原表实验究竟使用何种流程。

### 实际代码路径和适用范围

2022 年代码固定为 `10ffedb1ca8ed752321b6e6691482e2e66e580f0`（2022-11-02）。

- [supervised_point_prediction.py](https://github.com/google-deepmind/tapnet/blob/10ffedb1ca8ed752321b6e6691482e2e66e580f0/supervised_point_prediction.py#L516-L687) 的 `_infer_batch` 包含 `cost_volume_cycle_consistency` 基线分支，通过特征匹配及循环一致性得到轨迹和遮挡。
- 同文件 [`_eval_batch` 第740—774行](https://github.com/google-deepmind/tapnet/blob/10ffedb1ca8ed752321b6e6691482e2e66e580f0/supervised_point_prediction.py#L740-L774) 接收推理输出，统一调用 `evaluation_datasets.compute_tapvid_metrics`，没有给该基线另设保留查询点的指标路径。`_eval_epoch` 再把每视频标量相加、除以视频数。
- [`evaluation_datasets.py` 第106—112行](https://github.com/google-deepmind/tapnet/blob/10ffedb1ca8ed752321b6e6691482e2e66e580f0/evaluation_datasets.py#L106-L112) 建立单位矩阵，以每条查询的时间索引取行，令该位置的评估掩码为假。注释也明确说不评估查询点。
- 当前核查快照 [`ceedd60bb9f6c9f7c74796e4445aff6c6ddf7c9b`](https://github.com/google-deepmind/tapnet/blob/ceedd60bb9f6c9f7c74796e4445aff6c6ddf7c9b/tapnet/tapvid/evaluation_datasets.py#L117-L133)（2026-11-02）在 strided 模式仍用 `1 - eye` 排除各自的查询帧。

这是已公开、支持该基线的统一代码路径证据，不能证明它就是生成历史表格的内部程序。未找到该基线原表实验的完整配置和逐例预测。因此不把路径核对升级成原实验运行结果复现。

### 如何计算和重做对照

使用 [2022 年原始等间隔采样方法](https://github.com/google-deepmind/tapnet/blob/10ffedb1ca8ed752321b6e6691482e2e66e580f0/evaluation_datasets.py#L216-L279) 默认步长 5，从第 0 帧开始，对每个可见点生成查询。固定为 `strided` 模式，避开已公开修复的 `first` 历史问题。所有合成轨迹始终可见，坐标以256像素图像为尺度。正常对照全部准确，两种口径和两个版本的公开函数均得1。

三帧主例在第 0 帧查询。预测第 0、1 帧准确，第 2 帧偏差 32 像素。五个阈值下的结果相同。

- 若把查询点计入，位置准确率是 `2/3`。两次命中，一次错报同时记为一次漏报，交并比为 `2/(2+1+1)=1/2`。
- 跳过自己的查询点后，位置准确率是 `1/2`。命中变为一次，交并比为 `1/3`。

2022与当前官方函数均等于第二种口径。只将第0帧预测改错，官方函数的两项指标保持不变。另给同一条六帧可见轨迹运行原始采样器，得到第 0、5 帧两次查询。给第 0 帧的查询在第 5 帧制造一次错误，反过来也一样。共 12 个点和时间的组合，只去掉各自的查询点后有 10 个，8 个正确，官方输出 `8/10`。若两张查询帧都整帧删除，会只剩 8 个且全部正确，结果应为 `1`。实测排除了这个解释。

脚本还实际执行2022版 `_eval_batch` 方法，只把神经推理和无关的 Huber 损失替换为可控的合成输出，保留原方法的阈值、模式选择和指标调用。结果与直接调用2022指标一致。这是入口联通检查，不是基线模型实验。

若原文中“查询点”另有所指，或能定位这个版本的基线专用评测路径确实保留了自身查询时刻，本稿就应缩小适用范围。若原始内部实验确实包含查询点，结论应收窄为公开代码未复现附录所述流程。若原始实验排除，则更接近附录说明需要更正。

### 复跑与附件

在本稿目录下使用 Python 3.12 和 NumPy。脚本默认通过 HTTPS 把3份固定官方源码读入内存，校验 SHA-256，只抽取必要函数，未附带第三方源码。论文与官方源文件哈希、函数行号、全部合成输入、计数和断言结果见 JSON。输出容差为 `1e-12`。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install numpy==2.3.5
.venv/bin/python -B evidence/audit.py --output rerun.json
```

- [evidence/audit.py](evidence/audit.py) 是本次原创脚本，可公开复算。没有模型、检查点或第三方数据。
- [evidence/results.json](evidence/results.json) 包含脚本生成的原创合成输入与复算结果。不是论文原始预测，不含视频标注。

### AI 参与与许可

OpenAI Codex（GPT-6、gpt-6.1-sol、gpt-6.1-terra）参与问题筛选、公开来源检索、代码路径追踪、原创脚本、合成对照、写作及网页验收。新旧代码来自同一个项目，重复运行不算独立外部印证。

本稿原创文字与脚本按 MITNC-1.0（No Claude）提供，原创合成输入和复算结果按 CC BY 4.0 提供。第三方论文与代码仅引用公开固定来源，保留各自权利和许可。附件不包含第三方源码、原始数据或论文资产。

## 证据摘抄

### 原文 · 代码
来源 https://github.com/google-deepmind/tapnet/blob/10ffedb1ca8ed752321b6e6691482e2e66e580f0/evaluation_datasets.py#L106-L107
定位 10ffedb1，evaluation_datasets.py 第 106–107 行（google-deepmind/tapnet，Apache-2.0）
批注 每个点排除自己的查询帧。三帧例子中分母从 3 变为 2，同一时刻的其他点仍可能计分。
~~~
query_frame = np.round(query_frame).astype(np.int32)
evaluation_points = ⟦one_hot_eye[query_frame] == 0⟧
~~~
