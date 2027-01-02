# 新主张 · https://proceedings.mlr.press/v270/yuan25c.html

## 一句话标题

按题面顺序填归一化框，Where2Place 满分内接框在官方评分脚本骤降至 28.35%

## 一分钟读懂

RoboPoint 让视觉语言模型按自然语言指出机器人放物体的空位，并公开 Where2Place 评测集与评分脚本。官方包围框题库 100 题全部要求按 (min_x, max_x, min_y, max_y) 填 0–1 比例坐标，但评分脚本按 (x0, y0, x1, y1) 解包。以题 3 为例，真值纯白矩形按题面顺序填切成空区判 0%，对调中间两数得 100%。全集 100 个满分内接框实测骤降至 28.35%，但缺基线日志无法推断表 2 是否受影响。

## 原说法

论文 §5.1（CoRL 2024 正式版第 5 页）称基线模型输出目标区域的包围框（左上角与右下角），并在框内均匀采样计算落入真值掩码（人工标注的可放置区域）的像素占比；公开数据集 Where2Place 的 bbox_questions.jsonl 全部 100 题要求输出 0–1 归一化元组 (min_x, max_x, min_y, max_y)。

## 动手核对

取 Where2Place 题 3（03.jpg，640×480）。真值掩码内有纯白矩形：min_x=0.75、max_x=0.95、min_y=0.25、max_y=0.40。按题面顺序写 (0.75, 0.95, 0.25, 0.40)，按 summarize_vqa.py 的 x0, y0, x1, y1 乘宽高取整切 mask[y0:y1, x0:x1]，得多少像素？对调中间两数呢？

## 核对结果

手算与未修改官方脚本实测一致：题面顺序得 x0=480, y0=456, x1=160, y1=192，mask[456:192, 480:160] 为空判 0%；对调后得 9,216 像素全在真值内，判 100%。全集 100 题实测：纯白内接框 100.00% 降至 28.35%（43 题空），紧致真值框 65.49% 降至 21.16%（51 题空）。

## 证据边界

官方 gpt_vqa.py 第 51 行会截断题面后缀，改用系统提示要求像素整数 (min_x, min_y, max_x, max_y)，不触发错位。仓库未公开 Qwen-VL、LLaVA-NeXT、SpaceLLaVA 的推理脚本与预测日志，无法判断表 2 分数是否受影响；本核查只证明公开题库与评分脚本组合存在坐标顺序矛盾。

## 来源定位

https://proceedings.mlr.press/v270/yuan25c.html CoRL 2024（PMLR 270 / arXiv:2406.10721v1）§5.1 与表 2 第 5–6 页；https://huggingface.co/datasets/wentao-yuan/where2place/blob/54e4be4680a4f6c3b9348e5af3497cc36dedc08d/bbox_questions.jsonl 54e4be46 第 1–100 行；https://github.com/wentaoyuan/RoboPoint/blob/206cb1e086fc3960a8673725a8540766655cd9c5/robopoint/eval/summarize_vqa.py 206cb1e0 第 23–33 行。

## 调查记录

### 1. 核查对象、固定版本与查重

- **论文与正式版**：Wentao Yuan, Jiafei Duan, Valts Blukis, Wilbert Pumacay, Ranjay Krishna, Adithyavairavan Murali, Arsalan Mousavian, Dieter Fox. *RoboPoint: A Vision-Language Model for Spatial Affordance Prediction in Robotics*.
  - **CoRL 2024 正式会议版**：*Proceedings of The 8th Conference on Robot Learning (CoRL 2024)*, PMLR 270:4005–4020, 2025（[论文页](https://proceedings.mlr.press/v270/yuan25c.html)；[正式版 PDF](https://raw.githubusercontent.com/mlresearch/v270/main/assets/yuan25c/yuan25c.pdf)，16 页；访问日期 2027-01-02）。
  - **arXiv 预印本**：[`arXiv:2406.10721v1`](https://arxiv.org/abs/2406.10721)（2024-06-15，15 页）。已逐页比对两版正文，§5.1 的包围框基线描述（第 5 页）与表 2 数值（第 6 页）在两版中完全一致。
- **官方代码与公开基准（固定提交与 SHA-256）**：
  - 官方仓库 [`wentaoyuan/RoboPoint`](https://github.com/wentaoyuan/RoboPoint/tree/206cb1e086fc3960a8673725a8540766655cd9c5)（Apache-2.0，固定提交 `206cb1e086fc3960a8673725a8540766655cd9c5`，访问日期 2027-01-02）：
    - `robopoint/eval/summarize_vqa.py`（SHA-256 `b5b4617c…`）
    - `robopoint/eval/visualize_vqa.py`（SHA-256 `b05511f2…`）
    - `robopoint/eval/model_vqa.py`（SHA-256 `7ace4473…`）
    - `robopoint/eval/gpt_vqa.py`（SHA-256 `95d0523e…`）
    - `robopoint/serve/gradio_web_server.py`（SHA-256 `6885f9f3…`）
  - 官方基准数据集 [`wentao-yuan/where2place`](https://huggingface.co/datasets/wentao-yuan/where2place/tree/54e4be4680a4f6c3b9348e5af3497cc36dedc08d)（Apache-2.0，固定提交 `54e4be4680a4f6c3b9348e5af3497cc36dedc08d`，访问日期 2027-01-02）：
    - `bbox_questions.jsonl`（SHA-256 `f463abf1…`，共 100 题：`seen` 70 题、`unseen` / `Where2Place (h)` 30 题）
    - `point_questions.jsonl`（SHA-256 `4cdba620…`，共 100 题）
    - `masks/00.jpg`–`masks/99.jpg`（全部 100 张已按 Git LFS SHA-256 校验，尺寸均为 `640 × 480` 灰度二值图，汇总清单 SHA-256 `232a6591…`，完整哈希见 [`evidence/verification_report.json`](evidence/verification_report.json)）。
- **查重与公开处理核查**：截至 2027-01-02，已检索 `stlin256/paper-broadside` 全部 246 份既有投稿、登记库及全部 622 条 PR，未见 RoboPoint 或 Where2Place 记录；已核查 `wentaoyuan/RoboPoint` 全部 14 条 Issues（#1–#14）及 `wentao-yuan/where2place` 全部社区讨论（仅 1 条自动转 Parquet 机器人帖），均未提及该坐标顺序错位。OpenReview 讨论页（`GVX6jpZOhU`）接口返回人机校验门禁（HTTP 403），未绕过且未读取其评审回复。

### 2. 代码执行路径与几何错位推导

1. **题库契约（`wentao-yuan/where2place@54e4be46`）**：
   - `bbox_questions.jsonl` 第 1–100 行全部 ==100 / 100 题==均以同一规范结尾：`Your answer should be a tuple (min_x, max_x, min_y, max_y) indicating the bounding box of the target region. min_x, max_x, min_y, max_y are normalized image coordinates between 0 and 1.`；文件中出现 `(min_x, min_y, max_x, max_y)` 的次数为 `0`。
2. **推理入口分化（`wentaoyuan/RoboPoint@206cb1e0`）**：
   - 开源 VLM 推理入口 [`robopoint/eval/model_vqa.py#L44-L55`](https://github.com/wentaoyuan/RoboPoint/blob/206cb1e086fc3960a8673725a8540766655cd9c5/robopoint/eval/model_vqa.py#L44-L55) 直接执行 `qs = line["text"]` 并送入对话模板，**原样保留** `bbox_questions.jsonl` 的 `(min_x, max_x, min_y, max_y)` 要求。
   - [[绿|对照澄清]]：GPT 推理入口 [`robopoint/eval/gpt_vqa.py#L19-L26`](https://github.com/wentaoyuan/RoboPoint/blob/206cb1e086fc3960a8673725a8540766655cd9c5/robopoint/eval/gpt_vqa.py#L19-L26) 与 [`#L51`](https://github.com/wentaoyuan/RoboPoint/blob/206cb1e086fc3960a8673725a8540766655cd9c5/robopoint/eval/gpt_vqa.py#L51) 先以 `question['text'].split(' Your answer')[0]` 截断题面后缀，再通过系统提示词要求输出像素整数 `(min_x, min_y, max_x, max_y)`，因此 `gpt_vqa.py` 路径本身不触发该错位。
3. **评分与可视化解包路径**：
   - [`robopoint/eval/summarize_vqa.py#L23-L33`](https://github.com/wentaoyuan/RoboPoint/blob/206cb1e086fc3960a8673725a8540766655cd9c5/robopoint/eval/summarize_vqa.py#L23-L33)（以及完全同构的 [`visualize_vqa.py#L28-L39`](https://github.com/wentaoyuan/RoboPoint/blob/206cb1e086fc3960a8673725a8540766655cd9c5/robopoint/eval/visualize_vqa.py#L28-L39) 和 [`gradio_web_server.py#L248-L257`](https://github.com/wentaoyuan/RoboPoint/blob/206cb1e086fc3960a8673725a8540766655cd9c5/robopoint/serve/gradio_web_server.py#L248-L257)）专门针对归一化浮点四元组写了 `if isinstance(x0, float):` 换算分支，却按 `x0, y0, x1, y1 = vector` 解包并执行 `mask[y0:y1, x0:x1] = 1`。
   - 设真实目标矩形为归一化区间 `[min_x, max_x] × [min_y, max_y]`（画幅 `W=640, H=480`）。若模型严格遵守 `bbox_questions.jsonl` 输出 `(min_x, max_x, min_y, max_y)`，脚本实际切片为：
     - `x0 = int(min_x * 640)`、`x1 = int(min_y * 640)`
     - `y0 = int(max_x * 480)`、`y1 = int(max_y * 480)`
   - **空切片条件**：只要 `int(min_x * 640) >= int(min_y * 640)` 或 `int(max_x * 480) >= int(max_y * 480)`（几何上对应图像右上半区或跨主对角线的目标区域），NumPy 切片 `mask[y0:y1, x0:x1]` 即为空数组（`0` 个点），[`summarize_vqa.py#L60-L68`](https://github.com/wentaoyuan/RoboPoint/blob/206cb1e086fc3960a8673725a8540766655cd9c5/robopoint/eval/summarize_vqa.py#L60-L68) 直接记 `acc = 0`。
   - **非空错位条件**：即便同时满足 `min_x < min_y` 且 `max_x < max_y`（位于左下半区），脚本采样的也是完全错位的矩形 `[min_x, min_y] × [max_x, max_y]`（其对角线沿图像主对角线 `x = y` 展开），可能与真值掩码完全不相交或面积放大百倍。

### 3. 最小正常对照、反例与全集 100 题未修改脚本实测

以下实测全部通过 [`evidence/verify_robopoint_bbox.py`](evidence/verify_robopoint_bbox.py) 直接调用固定提交 `206cb1e0` **未修改**的 `robopoint/eval/summarize_vqa.py`（含 `text2pts` 与 CLI 子进程）完成，非静态推断：

1. **最小反例 1 · 切片逆序为空（题 3，`03.jpg`，`seen`）**：
   - 题面要求找出青色盘子右侧空地。在 `masks/03.jpg` 中，归一化区间 `min_x=0.75, max_x=0.95, min_y=0.25, max_y=0.40` 对应的像素区间 `x∈[480, 608)`、`y∈[120, 192)`（即 `mask[120:192, 480:608]`）全部 `9,216` 个像素值均为 `255`（满分真值区域）。
   - [[蓝|正常对照]]（脚本顺序 `(0.75, 0.25, 0.95, 0.40)`）：`text2pts` 返回 `9,216` 个像素，实测准确率 **100.00%**。
   - [[橙|最小反例]]（题面顺序 `(0.75, 0.95, 0.25, 0.40)`）：解包得 `x0=480, y0=456, x1=160, y1=192`，`mask[456:192, 480:160]` 为空（`0` 像素），实测准确率 **0.00%**。
2. **最小反例 2 · 非空切片完全落在掩码外（题 59，`59.jpg`，`seen`）**：
   - 题面要求找出台面左侧空区域，其紧致真值包围框（6 位小数）为 `min_x=0.139063, max_x=0.618750, min_y=0.268750, max_y=0.677083`。
   - 脚本顺序输出 `59,865` 个像素（`mask[129:324, 89:396]`），实测准确率 **52.33%**；题面顺序输出 `2,241` 个像素（`mask[297:324, 89:172]`，即 `x∈[89, 172)`、`y∈[297, 324)`），切片非空但全部落在掩码外，实测准确率 **0.00%**。
3. **最小反例 3 · 非空切片面积膨胀 235 倍（题 8，`08.jpg`，`unseen` / `Where2Place (h)`）**：
   - 题面要求找出两罐午餐肉之间的空隙，紧致真值包围框为 `min_x=0.215625, max_x=0.250000, min_y=0.750000, max_y=0.785417`。
   - 脚本顺序采样 `374` 个像素，实测准确率 **62.23%**；题面顺序采样 `87,894` 个像素（膨胀 235 倍），实测准确率骤降至 **0.26%**。
4. **全集 100 题未修改 `summarize_vqa.py` CLI 实测结果**：
   - 为隔离评估器的坐标顺序效应（不混入模型预测误差），我们对全部 100 张真值掩码分别构造两类诊断基准输入：（A）每张掩码内面积最大的**纯白内接矩形**（所有像素值严格等于 `255`，归一化前加 `+0.1 px` 并保留 6 位小数以避免 `int(coord * W)` 浮点截断越界；改用全精度浮点复核结果完全相同，均为 `100.00% → 28.35%`）；（B）每张掩码（`pixel > 127`）的**紧致真值包围框**（6 位小数；全精度浮点下为 `64.92% → 21.10%`）。每题给出完全相同的 4 个浮点数，仅按两种顺序排版并交由未修改的 `summarize_vqa.py` 评分：

| 评测子集 | 构造基准输入类型 | 脚本顺序 `(min_x, min_y, max_x, max_y)` | 题面顺序 `(min_x, max_x, min_y, max_y)` | 绝对降幅 | 空切片题数（0 像素） | 得分为 0.0% 题数 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 全部 100 题（CLI 实测） | 纯白内接框 | [[蓝\|100.00%]] | [[橙\|28.35%]] | -71.65 pp | 43 / 100 | 43 / 100 |
| 全部 100 题（CLI 实测） | 紧致真值框 | [[蓝\|65.49%]] | [[橙\|21.16%]] | -44.33 pp | 51 / 100 | 52 / 100 |
| `seen` 子集（70 题） | 纯白内接框 | 100.00% | 26.69% | -73.31 pp | 32 / 70 | 32 / 70 |
| `seen` 子集（70 题） | 紧致真值框 | 63.64% | 18.64% | -45.00 pp | 38 / 70 | 39 / 70 |
| `unseen` / `Where2Place (h)`（30 题） | 纯白内接框 | 100.00% | 32.21% | -67.79 pp | 11 / 30 | 11 / 30 |
| `unseen` / `Where2Place (h)`（30 题） | 紧致真值框 | 69.80% | 27.03% | -42.77 pp | 13 / 30 | 13 / 30 |

- **附带观察（同一代码块第 25 行与第 56–58 行）**：`summarize_vqa.py#L25` 仅判断 `if isinstance(x0, float):` 而未检查 `y0, x1, y1`。当贴左边缘的归一化框把 `x0` 写成无小数点整数 `0`（如 `(0, 0.7083, 0.7250, 0.8396)`）时，脚本跳过像素缩放，在 `mask[y0:y1, x0:x1]` 处抛出 `TypeError`，被第 56–58 行宽泛 `except:` 捕获后直接 `continue`，将整题从准确率分母中静默剔除（两题实测输出 `Failed to parse answer for question 1`，未计 0 分）。此项作为附带代码观察记录，不作为独立主张。

### 4. 如何复核

1. **离线最小算术复核（仅需 Python 3 标准库，无需下载外部仓库）**：
   ```bash
   python3 submissions/robopoint-where2place-bbox-order/evidence/verify_robopoint_bbox.py
   ```
2. **全量未修改官方脚本实测（需 `numpy`、`Pillow`、`tqdm`）**：
   ```bash
   git clone https://github.com/wentaoyuan/RoboPoint.git /tmp/robopoint_repo
   git -C /tmp/robopoint_repo checkout --detach 206cb1e086fc3960a8673725a8540766655cd9c5
   git clone https://huggingface.co/datasets/wentao-yuan/where2place /tmp/where2place_dir
   git -C /tmp/where2place_dir checkout --detach 54e4be4680a4f6c3b9348e5af3497cc36dedc08d
   # 若未安装 git-lfs，请拉取 masks/00.jpg..99.jpg 真实文件后运行：
   python3 submissions/robopoint-where2place-bbox-order/evidence/verify_robopoint_bbox.py \
     --robopoint-repo /tmp/robopoint_repo \
     --where2place-dir /tmp/where2place_dir \
     --output-json /tmp/reproduced_robopoint_report.json
   ```
   核对输出的 SHA-256、CLI 原样打印（`Accuracy: 1.0` 对 `0.2834631259684112`；`0.6548691603903614` 对 `0.2115516017966609`）与 [`evidence/verification_report.json`](evidence/verification_report.json) 完全一致。

### 5. 反向验证、替代解释、可推翻条件与未做事项

- **最强替代解释与反证核查**：
  1. 论文 §5.1（第 5 页）对预训练 VLM 基线统一写道 *“We label the input image with axes indicating its dimensions and ask the model to output a bounding box (top-left and bottom-right corners)”*，这与公开的 `gpt_vqa.py#L51-L59`（剥离 `bbox_questions.jsonl` 的 `" Your answer..."` 后缀、在图像边缘绘制像素坐标轴，并由系统提示要求像素整数 `(min_x, min_y, max_x, max_y)`）一致。因此，GPT-4o 在论文实验中的 `29.06%` / `27.14%` 并未经过 `bbox_questions.jsonl` 的错序后缀。
  2. 对于表 2 中的开源基线（`Qwen-VL` `10.49%`、`LLaVA-NeXT-34B` `15.02%`、`SpaceLLaVA` `11.84%`），官方仓库既未公开它们的专用推理脚本，也未公开逐题预测日志。结合 §5.1 的坐标轴视觉提示描述，作者内部评测这些开源基线时同样可能像 `gpt_vqa.py` 一样剥离后缀并改用了像素 `(min_x, min_y, max_x, max_y)` 提示词，也可能直接读取了 `bbox_questions.jsonl`。因此，**本稿不宣称论文表 2 的既有分数存在错误或排名发生改变**，而是严格限定于已公开的官方基准资产组合（`wentao-yuan/where2place@54e4be46` 的 `bbox_questions.jsonl` + `wentaoyuan/RoboPoint@206cb1e0` 的 `model_vqa.py` / `summarize_vqa.py` / `visualize_vqa.py`）：任何外部研究者按公开题面输出归一化 `(min_x, max_x, min_y, max_y)` 并用官方 `summarize_vqa.py` 评分时都会触发该坐标轴互换。
- **可推翻条件**：若维护者展示官方仓库或数据集在提交 `206cb1e0` / `54e4be46` 中已有预处理步骤会在 `summarize_vqa.py` 之前自动将 `bbox_questions.jsonl` 的 `(min_x, max_x, min_y, max_y)` 转换为 `(min_x, min_y, max_x, max_y)`，则该公开套件错位主张不成立。
- **未做事项**：未重新调用任何闭源或开源 VLM 进行推理；未评测 RoboRefIt（官方未随仓库提供评测脚本）；未绕过 OpenReview 的人机校验读取评审记录。
- **希望解决的问题**：建议将 `wentao-yuan/where2place` 中 `bbox_questions.jsonl` 全部 100 题的提示后缀统一修订为 `(min_x, min_y, max_x, max_y)`（与论文 §5.1、`gpt_vqa.py`、`summarize_vqa.py`、`visualize_vqa.py` 及 `gradio_web_server.py` 保持一致），并在 `summarize_vqa.py#L25` 将 `isinstance(x0, float)` 改为检查四元组任一元素为浮点，同时澄清表 2 中 Qwen-VL、LLaVA-NeXT-34B、SpaceLLaVA 实际使用的提示词格式。

### 6. 附件清单与许可说明

| 相对路径 | 用途 | 来源 | 可公开范围与许可 |
| --- | --- | --- | --- |
| [`evidence/verify_robopoint_bbox.py`](evidence/verify_robopoint_bbox.py) | 独立复核脚本：离线单测 4 元组解包与切片边界；全量校验固定提交 SHA-256 并直接调用未修改的 `robopoint/eval/summarize_vqa.py` 实测全部 100 张掩码 | 本次原创编写（离线模式仅用 Python 3 标准库；全量模式需 `numpy`、`Pillow`、`tqdm`） | 完全公开，不含密钥、本机路径或第三方受限内容；按仓库 [MITNC-1.0（No Claude）](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 许可提供 |
| [`evidence/verification_report.json`](evidence/verification_report.json) | 上述脚本在 `RoboPoint@206cb1e0` 与 `where2place@54e4be46` 上运行生成的结构化实测报告（含 SHA-256 清单、未修改 CLI 原始输出、各子集汇总与逐题像素统计） | 由 `verify_robopoint_bbox.py` 本地运行生成 | 完全公开，不含原图或个人信息；原创汇总数据按仓库 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 许可提供 |
| [`evidence/where2place_bbox_mismatch.png`](evidence/where2place_bbox_mismatch.png) | 原创三联对比图：基于官方二值掩码坐标绘制题 3 空切片、题 59 非空错位与全集 100 题未修改脚本柱状对比（不含任何第三方实拍照片，已清除 PNG 元数据） | 本次原创绘制（`matplotlib` + `Pillow`） | 完全公开，已脱敏去元数据；按仓库 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 许可提供 |

### 7. AI 参与、独立性与利益关系披露

- **AI 参与**：本次选题查重、论文与固定提交源码审计、未修改官方脚本实测、复核脚本与图表绘制、本地投稿工作台 GenUI 互动自查及稿件起草均由 AI 助手（Antigravity）辅助完成；正文、证据摘抄、附件与复制文案交操作者核对确认。
- **独立性与共同依赖**：本核查基于作者公开发布的论文、代码仓库与 Where2Place 基准掩码进行静态审计与确定性实测（同源公开材料依赖），未独立重跑 VLM 推理；稿件自查不替代独立第三方复核。
- **利益关系**：待操作者在确认声明中如实填写。
- **第三方材料授权**：所引用的 `wentaoyuan/RoboPoint` 与 `wentao-yuan/where2place` 均采用 Apache-2.0 许可，本稿仅作说明性短摘抄与固定版本链接引用，未打包分发第三方代码或实拍图像。

## 证据摘抄

### 原文 · 文本
来源 https://huggingface.co/datasets/wentao-yuan/where2place/blob/54e4be4680a4f6c3b9348e5af3497cc36dedc08d/bbox_questions.jsonl
定位 wentao-yuan/where2place · 提交 54e4be46 · bbox_questions.jsonl 第 4 行（question_id 3，全部 100 题采用同一后缀）
批注 官方包围框题库要求模型按 (min_x, max_x, min_y, max_y) 顺序输出 0 到 1 的归一化坐标。
~~~
{"question_id": 3, "image": "03.jpg", "text": "Locate the vacant area that is situated to the right of the teal plate. Your answer should be a tuple ⟦(min_x, max_x, min_y, max_y)⟧ indicating the bounding box of the target region. min_x, max_x, min_y, max_y are normalized image coordinates between 0 and 1.", "category": "seen"}
~~~

### 对照 · 代码
来源 https://github.com/wentaoyuan/RoboPoint/blob/206cb1e086fc3960a8673725a8540766655cd9c5/robopoint/eval/summarize_vqa.py#L23-L31
定位 wentaoyuan/RoboPoint · 提交 206cb1e0 · robopoint/eval/summarize_vqa.py 第 23–31 行
批注 评分脚本支持归一化浮点四元组，却按 (x0, y0, x1, y1) 解包并切片 mask[y0:y1, x0:x1]，将题面的 max_x 与 min_y 互换。
~~~
        elif len(vector) == 4:
            ⟦x0, y0, x1, y1 = vector⟧
            if isinstance(x0, float):
                x0 = int(x0 * width)
                y0 = int(y0 * height)
                x1 = int(x1 * width)
                y1 = int(y1 * height)
            mask = np.zeros((height, width), dtype=bool)
            mask[y0:y1, x0:x1] = 1
~~~

### 澄清 · 代码
来源 https://github.com/wentaoyuan/RoboPoint/blob/206cb1e086fc3960a8673725a8540766655cd9c5/robopoint/eval/gpt_vqa.py#L50-L52
定位 wentaoyuan/RoboPoint · 提交 206cb1e0 · robopoint/eval/gpt_vqa.py 第 50–52 行（另见第 19–26 行系统提示）
批注 GPT 推理脚本会截断 bbox_questions.jsonl 的后缀并改用 (min_x, min_y, max_x, max_y) 整数提示，因此该路径不触发上述错位。
~~~
    for idx, question in enumerate(questions[:args.num_questions]):
        q_txt = ⟦question['text'].split(' Your answer')[0]⟧
        if '<image>' in q_txt:
~~~

### 差异 · 图片
来源 https://github.com/wentaoyuan/RoboPoint/blob/206cb1e086fc3960a8673725a8540766655cd9c5/robopoint/eval/summarize_vqa.py#L23-L69
定位 未修改 summarize_vqa.py（206cb1e0）在 Where2Place（54e4be46）100 张 640×480 掩码上的实测对比（右栏柱状图）
批注 框内为全集 100 题未修改脚本实测：仅将完全相同的四坐标按题面顺序排版，纯白内接框从 100.00% 降至 28.35%，紧致真值框从 65.49% 降至 21.16%。
配图 evidence/where2place_bbox_mismatch.png
选区 64.2 13.0 35.0 84.5

## 互动配图

![全程显示 · 题 3 与题 59 坐标顺序错位示意及全集 100 题未修改脚本实测对比，投稿人据官方掩码坐标自绘，CC BY 4.0](evidence/where2place_bbox_mismatch.png)
