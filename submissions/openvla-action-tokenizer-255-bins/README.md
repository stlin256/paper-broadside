# 纠错或更新 · OpenVLA（arXiv:2406.09246v3）§3.2 动作离散化

## 一句话标题

OpenVLA 说动作分 256 个等宽箱，代码实际只有 255 个可区分输出

## 一分钟读懂

OpenVLA 是一个让机器人听指令干活的模型：把摄像头画面和一句话变成 7 个数字（手臂往哪移、夹爪开合）。语言模型只会输出词表里的符号，所以作者先把每个数字压成 256 档之一，再用 256 个符号表示，论文说这 256 档等宽。我按公开代码实测：256 个符号里有 2 个解码成同一个数，实际只有 255 个不同输出，最大只能解到 0.9961 而不是 1。差别很小，未评测对成功率的影响，但复现或比对量化精度时要知道。

## 原说法

论文第 3.2 节：把机器人动作的每一维分别离散成 256 个等宽箱（bin），箱宽均匀划分训练数据第 1 到第 99 分位之间的区间，由此得到属于 0 到 255 的整数；再用词表里最不常用的 256 个符号来表示这些整数。

## 动手核对

固定提交的 action_tokenizer.py：第 31 行 np.linspace(-1,1,256) 给 256 个边界；第 41 行 np.digitize 返回落在第几个边界之后。手算：0.995 在最后一个区间 [0.9922,1)，索引是多少？1.0（含被裁剪到上界者）索引是多少？再按第 66 行减 1、裁到 254 后查 bin_centers。两符号解码相同吗？

## 核对结果

实测（原始 ActionTokenizer 类，分词器用 32000 词表桩替代）：0.995 → 索引 255、符号 31745；1.0 → 索引 256、符号 31744。符号不同，但 255 裁到 254，解码都是 0.996078。遍历 256 个符号，可区分输出只有 255 个；最大误差 1/255≈0.00392，而非 1/256≈0.0039。

## 证据边界

另一种解释：按边界点计数，256 个边界也叫"256 个箱"，代码注释写明只有 255 个区间，torchrl 文档也照此描述，所以这是公开的实现细节而非隐藏错误。量化精度只差 0.4%，未评测成功率或排名影响。我没运行 TensorFlow 归一化代码，也没有真实数据集统计，不知道是否有维度第 1 分位等于第 99 分位；若有，该维度会被压成两档。

## 来源定位

https://arxiv.org/html/2406.09246v3 v3（2024-09-05）§3.2 OpenVLA Training Procedure 第 1 段 https://github.com/openvla/openvla/blob/c8f03f48af692657d3060c19588038c7220e9af9/prismatic/vla/action_tokenizer.py 第 31–32、40–41、65–68 行（该文件自 2024-06-13 初始提交 9423e9c 起未改动） https://github.com/openvla/openvla/blob/c8f03f48af692657d3060c19588038c7220e9af9/prismatic/vla/datasets/rlds/utils/data_utils.py 第 76–98 行

## 调查记录

### 固定版本

- 论文：Kim 等，OpenVLA: An Open-Source Vision-Language-Action Model，arXiv:2406.09246，v1 2024-06-13，v3 2024-09-05（当前最新版）。全文经 arXiv HTML 版读取，访问日期 2026-12-31。
- 代码：仓库原为 moojink/openvla，现迁至 openvla/openvla。固定提交 c8f03f48af692657d3060c19588038c7220e9af9（main，2025-03-23）。文件历史显示 prismatic/vla/action_tokenizer.py 只有 1 次提交 9423e9cee3c82628603e2521b4122a642a07ff3a（2024-06-13），两版逐字节一致（已比对）。data_utils.py 两版只在 `save_dataset_statistics` 的类型判断处不同，归一化函数第 61–100 行未变。
- 查重：登记库 registry.json（168 案）无 OpenVLA；未合并 PR 经站内搜索补查，仅 #161 涉及摘要 rollout 加权，无同题。

### 可检验的预期

主张：论文 §3.2 "discretize each dimension … into one of 256 bins … bin width to uniformly divide the interval between the 1st and 99th quantile … N discrete integers ∈ [0…255]"，并"overwriting the 256 least used tokens"。若代码确实产生 256 个等宽区间和 256 个可区分的解码值，质疑被推翻。

### 公式与代码路径（静态推断）

1. 归一化：`data_utils.py` `normalize_action_and_proprio`（BOUNDS_Q99 分支，L81–L98）实现 â = clip(2·(a−q01)/(q99−q01+1e-8) − 1, −1, 1)，随后把 min==max 的维度置 0。q01/q99 由 `get_dataset_statistics` L247–248 用 `np.quantile(actions, 0.01/0.99, axis=0)` 计算。论文未提裁剪、`+1e-8`、置零。
2. 训练调用链：`prismatic/vla/materialize.py` L36 `action_tokenizer = ActionTokenizer(tokenizer)` → `prismatic/vla/datasets/datasets.py` L48/L215 `self.action_tokenizer(action)` → `ActionTokenizer.__call__` L40–47。
3. 离散化：`np.linspace(-1, 1, 256)` 给出 256 个边界、255 个区间，`bin_centers` 长 255；`np.digitize(x, bins)`（默认 right=False）返回 [1, 256]，x==1 时为 256。
4. 解码：`decode_token_ids_to_actions` L65–68 `clip(idx−1, 0, 254)` 后取 `bin_centers`，所以 idx 255 与 256 合并到同一个中心；解码值域为 ±(1−1/255)=±0.996078。代码注释 L53–63 自述"only (# bins − 1) bin intervals""i==255 … subtract 1"。
5. 推理端调用：`prismatic/models/load.py` L211 `action_tokenizer = ActionTokenizer(llm_backbone.get_tokenizer())`；HF 模型仓库中的处理代码未能访问（代理 502），未逐行核对其解码实现是否与此相同。

### 最小对照样例与实测

- 正常对照：x=0 → digitize=128 → 符号 31872 → 解码 0.000000；x=0.5 → 192 → 31808 → 0.501961。两种理解一致。
- 最小反例：只改变一个条件，把 x 从 0.995（最后一个区间内）移到 1.0（等于上界，含所有被裁剪到上界、即超过 q99 的动作）。符号 31745 对 31744 不同，解码都是 0.996078。
- 实测范围：直接导入固定提交的原始 `action_tokenizer.py`，`ActionTokenizer` 类未改动；仅把 `transformers.PreTrainedTokenizerBase`（只作类型注解）和 Llama 分词器替换为 vocab_size=32000 的桩，因为数值逻辑只依赖 vocab_size。环境：Python 3.12，numpy 2.5.4，Windows。结果：256 个符号 id 的可区分解码值 255 个；共享解码值的 id 为 [31744, 31745]；均匀网格 200001 点的最大量化误差 0.003922（256 等宽方案 0.003906）。
- 归一化部分为独立验算（TF 代码未运行）：q01=0、q99=1 时，x=q99 归一化为 0.99999998 → 符号 31745；x=1.5（>q99）裁剪为 1 → 符号 31744；二者解码相同。q01==q99==0 且 min≠max 时，x=0 得 −1、x=0.3 得 +1，维度被二值化（静态推断 + 独立验算，未在真实统计上确认发生）。

### 反证与替代解释

- 边界计数解释：256 个边界点在口头上也叫"256 个 bins"；代码注释与 torchrl 的 `VocabTailActionTokenizer` 文档（"num_bins uniform bins … there are num_bins − 1 centers"）都按此口径描述。因此本条属于论文表述与实现的精确差异，而非隐藏错误或结果变化。
- 影响评估：bin 宽 2/255 对 2/256，最大量化误差相对差 0.4%；符号 31744 与 31745 解码相同意味着训练时 x=+1（含裁剪到上界的动作）被单独编码为一个解码后与相邻区间无区别的符号。未重跑训练与评测，不声称论文成功率表、排名或定性结论改变。
- 未发现反驳实测的材料；OpenVLA issue #290 仅询问解码逻辑，未提及 255。未能核对后续 OpenVLA-OFT 是否修改此实现。

### 局限、未做项与 AI 参与

- 未执行：TensorFlow 归一化原代码、真实数据集统计（HF 不可达）、模型推理与评测、OpenVLA-OFT 代码核对。
- GenUI：2027-01-02 在站点投稿工作台（https://stlin256.github.io/paper-broadside/contribute/）填入本稿八段并生成草稿，用站点渲染的 GenUI 证据卡实际操作：依次点击「原说法」「动手核对」「揭晓结果」，三步显示的文字与本文对应段落逐字一致，其余两步的文字在当前步不可见；标题、一分钟读懂、证据边界（卡片中标为"能说明什么？"）和来源定位始终可见；点击「复制证据卡」得到 1351 字文案，脱离正文复读后含对象、条件、发现、影响、可能解释、局限与来源（草稿阶段无案件回链）。本次操作由 DuMate 按操作者指示完成，操作者本人未独立复做。现有 genui.json 组件目录无匹配公式，未附额外数值实验。
- AI 参与：DuMate（百度搭子）选题、检索、阅读代码、编写并运行复算脚本、撰稿；操作者尚未独立人工复核。
- 附件：evidence/check_openvla_bins.py（复算脚本，原创，MIT）；evidence/check_output.txt（脚本输出）。被核查的原文件不随附件转载（原文件 MIT 许可，版权归原作者），请自行下载固定提交版 https://github.com/openvla/openvla/blob/c8f03f48af692657d3060c19588038c7220e9af9/prismatic/vla/action_tokenizer.py 并核对 SHA-256：fdc98fcbf5b0926ef2181db71946d23ffbfa052cf8443dc933d52c42a191352c；脚本运行时会打印该摘要并比对。
- 利益关系：操作者声明与论文作者、OpenVLA 团队及本仓库维护者无雇佣、资助或合作关系。

### 修订记录

- 2027-01-01 按维护者意见修订：① 删除附件中的原文件副本，改为固定提交链接加 SHA-256 摘要，脚本增加摘要核对；② 证据边界、一分钟读懂及复制文案中“不改变成功率/排名”的表述改为“未评测成功率或排名影响”，理由是量化误差差距不足以证明下游表现不变；③ 补充利益关系声明。复算结果未变。
