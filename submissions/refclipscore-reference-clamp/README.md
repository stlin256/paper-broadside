# 新主张 · RefCLIPScore 参考项的零下限

## 一句话标题

两条参考的相似度都为负，RefCLIPScore 会归零吗？

## 一分钟读懂

RefCLIPScore 给自动生成的图片描述打分：既看描述和图片合不合，也看它和人工参考描述合不合。假设一条描述的图文项是 0.5，两条参考的相似度都是负数，论文要求把较大的负数改成 0；作者公开脚本却带着负数继续算，能得出负分。下面可以用手算核对。这里用的是人工构造的数值，不是论文中的真实图片或描述。

## 原说法

CLIPScore 论文第 3 节规定：若有参考描述，RefCLIPScore 取两个量的调和平均：图文得分，以及候选与各参考描述的最高余弦相似度（相似度小于 0 时取 0）。附录 B 解释了设下限的原因。

## 动手核对

把图文得分 A 固定为 0.5，候选和两条参考的相似度分别设成 −0.50、−0.25。先取两数中较大的一个；论文把它和 0 再取较大值当作 B，代码直接把它当 B。分别代入 2×A×B÷(A+B)，两边各得多少？

## 核对结果

手算：论文取 B=0，得 0；代码取 B=−0.25，得 −1。用单位向量人为设定这些余弦（不经 CLIP 编码器）并运行原计分函数，实测 −1。第二条改为 +0.25 后两边均为 1/3（实测约 0.333333）。

## 证据边界

这只证明带参考描述的公开实现有一个边界差异，不涉及不带参考的 CLIPScore。作者在附录 B 报告，图 4 的四组数据没观测到负相似度；若最佳参考不为负，这里两种规则相同。未跑真实图片与模型，也未重算论文表格，不能判断原实验或排名是否受影响。

## 来源定位

https://aclanthology.org/2021.emnlp-main.595.pdf#page=3 EMNLP 2021 正式版 §3 第 7516 页；附录 B 第 7527–7528 页、图 4
https://github.com/jmhessel/clipscore/blob/1036465276513621f77f1c2208d742e4a430781f/clipscore.py#L135-L247 作者公开代码：图文计分、参考取最大值与最终计分

## 调查记录

### 问题、版本和预期

核对 Hessel 等的 [_CLIPScore: A Reference-free Evaluation Metric for Image Captioning_](https://aclanthology.org/2021.emnlp-main.595/)（EMNLP 2021，DOI `10.18653/v1/2021.emnlp-main.595`）。只检查一条规则：图文得分已为正、参考集非空、所有参考余弦为负时，参考感知版本是否如 §3 所定义归零；不核查不带参考的 CLIPScore 是否准确，也不从合成输入估计真实样本频率。正式 PDF 的 SHA-256 为 `c571f3997c43657ae854e08c48d958c67648f7201114d5d8e89eb7353382561c`。2026-12-30 对照 [arXiv v1](https://arxiv.org/pdf/2104.08718v1)、[v2](https://arxiv.org/pdf/2104.08718v2)、[v3](https://arxiv.org/pdf/2104.08718v3) 和正式 PDF，§3 该式均给参考项设零下限。四份材料是同一工作不同版本，不是四份独立印证。

预期：只要 A>0，论文公式在参考余弦最大值小于 0 时输出恰好 0。若作者代码在调和平均前把该最大值截到 0、输出时把负分截到 0，或对下述固定向量实测输出 0，那么“指定计分路径漏掉下限”的判断应撤回或修订。若实验证明任务域保证每个候选至少有一条非负参考，只能排除该任务域受到本例影响，不能消除两个公式在一般向量上的差异。

### 独立推导（不是原作者实验）

设候选、图像、参考都对应非零向量，参考集有一条或更多描述。记 A=2.5×max(cos(候选, 图像), 0)，M=max(各参考与候选的余弦)，论文的参考项是 B=max(M, 0)。调和平均是 2AB/(A+B)（两个输入都正时由 `2/(1/A+1/B)` 得出；A>0、B=0 时取延拓值 0）。本检查保持 A=0.5，所以论文一侧分母始终大于 0；不处理两项都为 0 时如何定义分数。

候选是 512 维单位向量 e₁。要让与候选的余弦为 t，取单位向量 `(t, sqrt(1−t²), 0, …, 0)`，其与 e₁ 的点积即 t。取图像 t=0.20，故 A=0.5；固定第一条参考 t=−0.50，只改第二条。两条参考不能互相抵消：这里取最大值，不是取平均。手算在第二条为 +0.25 时两侧均为 `(2×0.5×0.25)/(0.5+0.25)=1/3`；为 0 时均为 0；为 −0.25 时论文先截断得到 0，而直接代入未截断值会得到 `−0.25/0.25=−1`。

### 公开代码的路径（静态核对）

- 固定作者仓库提交 [`1036465276513621f77f1c2208d742e4a430781f`](https://github.com/jmhessel/clipscore/tree/1036465276513621f77f1c2208d742e4a430781f)。[README 的 CLI 示例](https://github.com/jmhessel/clipscore/blob/1036465276513621f77f1c2208d742e4a430781f/README.md#L21-L47)用 `--references_json` 开启参考项。`clipscore.py:30–64` 解析参数；`206–234` 配对候选、图片与参考，准备 CLIP ViT-B/32；`239–247` 进入有参考的分支并计算每条分数。`--compute_other_ref_metrics 0` 只关闭旁路的 BLEU 等指标，不关闭 RefCLIPScore（`255–265`）；`--save_per_instance` 在 `267–269` 写结果。
- `get_clip_score`（`135–160`）归一化图像和候选向量并对图文点积截断，图文缩放因子默认 `2.5`。`get_refonlyclipscore`（`163–203`）独立归一化候选和参考，对同图参考取最大点积（`197–201`），不与 0 比较。`244` 直接代入调和平均的代数表达式，`265` 聚合时也没有下限。两个归一化分支（旧 NumPy 用 sklearn，新 NumPy 手动除以范数）本身不做适用于 M 的零截断，普通归一化对非零向量只乘正数。运行只覆盖新 NumPy 分支。
- [Flickr8K 复现入口](https://github.com/jmhessel/clipscore/blob/1036465276513621f77f1c2208d742e4a430781f/flickr8k_example/compute_metrics.py#L43-L62)也调用同一参考函数，直接将其输出代入调和平均后传给相关性函数。这一条仅静态核对，没有运行该入口，也不能据此确定论文的历史运行代码或数据与之相同。

### 最小运行与正常对照（实测环境和命令）

Linux x86_64、Python 3.11.2、NumPy 2.3.5、packaging 25.0，合成 float32 向量。脚本校验上游文件哈希，从其语法树原样载入 `parse_args`、`get_clip_score`、`get_refonlyclipscore` 和 `main`，不改函数体。只替换 CLIP 模型装载、CPU 标志、图文特征提取和进度条；图像文件仅作 ID，不解码。实际执行原命令行解析、参考 JSON 分支、归一化、参考配对与最大值、计分、逐条输出 JSON 及语料均值；论文侧使用分数独立验算。没有导入完整上游依赖、执行 CLIP 编码器或读取真实数据。绝对容差 `1e-6`。

从本投稿目录执行（先使 `numpy==2.3.5` 和 `packaging==25.0` 在当前 Python 环境可用）：

```sh
curl -fLsS https://raw.githubusercontent.com/jmhessel/clipscore/1036465276513621f77f1c2208d742e4a430781f/clipscore.py -o /tmp/refclipscore-upstream.py
python3 -B evidence/reproduce.py /tmp/refclipscore-upstream.py
```

| 第二条参考余弦    | 图文项（上游实测） | 论文式（独立验算） | 公布代码（实测） |
| ----------------- | -----------------: | -----------------: | ---------------: |
| +0.25（混合正负） |           0.500000 |           0.333333 |         0.333333 |
| 0（下限边界）     |           0.500000 |           0.000000 |         0.000000 |
| −0.25（两条都负） |           0.500000 |           0.000000 |        −1.000000 |

三条合成样本的脚本聚合均分另见 [output.txt](evidence/output.txt)，不能与论文表中相关性比较。上游打印关于 CPU 和新 NumPy 归一化的提示；这里旁路了 CLIP 编码，差值和静态分支一致，并非用两种精度相减得到。直接照上述路径运行 [reproduce.py](evidence/reproduce.py) 可重复。

### 反证、替代解释及未做项

- **最强替代解释：论文数据从未进入该分支。** 正式版附录 B 与图 4 给出的四组语料中作者报告未观察到负余弦；更弱的充分条件其实只是每个候选的最高参考余弦非负。只要满足后一条件，参考项 `max(M,0)` 等于 `M`，两种计分在本命题范围内等价。尚未核对四组语料的实际最小值，不能把作者观察外推到所有输入，也不能说作者实验一定出现负分。
- **精度和预处理。** 上游 README 记载论文用 GPU，CPU 精度、图片重压缩及提示词差异会轻微改变分数；这些都可能改变具体输入向量、从而影响进入条件的频率，但不是计分代码缺少 `max(M,0)` 的替代实现。本例的参考余弦离零足够远，且正常对照、边界、反例共享同一计分入口和精度。
- **更正与分支。** 查过 arXiv v1–v3、正式版、作者仓库公开 PR/Issues、`clipscore.py` 提交历史和 [`draft`](https://github.com/jmhessel/clipscore/blob/97d71c7f2675ceb134326c583ea2303dead95916/clipscore.py#L175-L223)。附录 A 披露的 Pascal-50S 版本调整涉及人工判断数量，不是参考相似度截断；`draft` 参考取最大后也直接代入。作者在 [#18](https://github.com/jmhessel/clipscore/issues/18#issuecomment-2512462973) 说明调和平均用意是图文和参考两项都要匹配，在 [#17](https://github.com/jmhessel/clipscore/issues/17#issuecomment-2568086911) 确认图文缩放用来改善可读性；两处并未说明修复参考下限。README 链接的 MSCOCO 适配仓库也仅静态核对：提交 `f76c47defb8eb646545147f913b7023bbfcfcabe` 的 [evaluate_clip.py:139–149](https://github.com/jmhessel/pycocoevalcap/blob/f76c47defb8eb646545147f913b7023bbfcfcabe/clipscore/evaluate_clip.py#L139-L149) 取最大值，[clipscore.py:101–115](https://github.com/jmhessel/pycocoevalcap/blob/f76c47defb8eb646545147f913b7023bbfcfcabe/clipscore/clipscore.py#L101-L115) 同样直接合并。未在这些来源中找到与所测分支相抵触的更正，不等于没有其他实现或未公开修订。
- **结果影响未知。** 未重跑 CLIP ViT-B/32 推理、Flickr8K 或其他评测，也没有原实验逐条特征和历史版本。尤其未判断表 1 的定量结果或方法排序是否受影响。若要落到表 1，先请作者确认历史代码和设置，再查每条样本的 M；仅当有负 M 且当时使用未截断实现时，才用同一批样本重算相关性。若只需复核公开 `main` 是否实现 §3，确认在构造 B 前有零下限、按上述三例作回归测试即可。

### 查重、附件与披露

以 `CLIPScore`、`RefCLIPScore`、`2104.08718`、`2021.emnlp-main.595` 查阅本地 `submissions/` 和 `data/`、[线上登记库](https://stlin256.github.io/paper-broadside/registry.json) 的 96 个案件和 [GitHub 开放 PR](https://github.com/stlin256/paper-broadside/pulls) 的 96 条标题和正文，未找到匹配投稿（查询时点 2026-12-30）。

- [复现脚本](evidence/reproduce.py)和[终端输出](evidence/output.txt)为本调查生成，用于重复三组对照。没有打包论文、上游源文件、权重、图片或受限数据。
- [预览：原说法](evidence/genui-claim.png)、[动手核对](evidence/genui-check.png)、[揭晓结果](evidence/genui-result.png)是本地投稿工作台生成的实际卡片截图，用于核对三种状态，不是论文图或计算实测。本稿附件拟随正文公开，无浏览器登录信息，公开前由操作者最终核权。

OpenAI GPT-6.2-Sol（Orca/Ark，`ark-connector/gpt-6.2-sol`，effort `high`）负责检索、推导、核对文件、编写和运行路径测试、起草与预览自查。这是同一调查的自查，不是第三方复核。操作者尚待亲自核对、确认利益关系、授权与公开范围。拟按 [MITNC-1.0](../../LICENSE) 提供原创代码与文档，按 [CC BY 4.0](../../DATA-LICENSE.md) 提供原创数据；第三方材料仅链接并保留原许可。
