# [新主张] arXiv:2503.14734 · GR00T DROID 训练历史帧负索引回绕到片尾

## 一句话标题

GR00T 默认训练把前 15 步历史帧读成片尾帧

## 一分钟读懂

GR00T N1.7 官方仓库用于 DROID 微调。其视频配置用 [-15,0] 表示 15 步前历史帧加当前帧。固定提交核对发现：默认 allow_padding=False 时，每回合前 15 步负索引直接交给 pandas iloc，读到的是回合末尾最后 15 帧，不是首帧；fast 也用了同样回绕公式。用 266 帧合成回合实测，第 0 步历史帧是 251，第 15 步才变回 0。这是脚本实测，未重训模型；DROID 前 15/227 步受影响，成绩影响未测。

## 原说法

论文 §2.3 说后训练在各单一体数据上微调；仓库 DROID README 指示以 OXE_DROID_RELATIVE_EEF_RELATIVE_JOINT 微调，配置把视频设为 delta_indices=[-15,0]，即每个训练步取 15 帧前历史画面与当前画面，历史窗口应来自本回合已发生的帧。

## 动手核对

打开固定提交的 embodiment_configs.py 第 28–32 行，看到视频窗口 [-15,0]；再看 sharded_single_step_dataset.py 第 40–45 行：不启用 allow_padding 时，负索引直接交给 iloc。构造 266 帧回合，在第 0、5、14、15 步各取一次视频帧，预测历史帧会落在哪些帧号？

## 核对结果

实测默认 allow_padding=False：第 0、5、14 步的历史/当前帧是 251/0、256/5、265/14，第 15 步才回到 0/15；即前 15 步把片尾帧当历史。266 帧回合动作视野 40，有效步 227，受影响 15/227（6.6%）。开启 allow_padding=True 对照后，这 15 步历史帧均夹到 0，其余不变。

## 证据边界

只读取并执行固定提交的数据提取函数，未加载视频或训练模型，也未重算论文指标，所以不能推断成绩下降多少。若维护者有意让负索引回绕，这属于设计选择；但参数文档写的是“填充到有效范围”，且推理端用重复首帧填历史，训练/推理不一致支持这是缺陷。

## 来源定位

https://arxiv.org/abs/2503.14734v2 第 2.3 节 Post-training；代码 https://github.com/NVIDIA/Isaac-GR00T/tree/83485ee431d67abd90f3d7032e917df368bef05f 下 gr00t/data/dataset/sharded_single_step_dataset.py 第 27–45 行、gr00t/configs/data/embodiment_configs.py 第 28–32 行、data_config.py 第 94 行、examples/DROID/README.md 第 82–92 行

## 调查记录

### 核查对象与固定版本

- 论文：GR00T N1: An Open Foundation Model for Generalist Humanoid Robots，arXiv:2503.14734v2；仓库 README 将其列为项目论文，当前代码为 GR00T N1.7 主线。§2.3 Post-training 写“we fine-tune our pre-trained model on datasets corresponding to each single embodiment”，并说明用动作分块（action chunking）与流匹配训练。
- 代码：NVIDIA/Isaac-GR00T 提交 `83485ee431d67abd90f3d7032e917df368bef05f`（2026-12-08，main）。本次实际下载固定提交的 raw 文件并逐一校验 SHA-256：`sharded_single_step_dataset.py` 为 `8d4cfeb4beee92a0d4b4a042b953ebbd1fb5e1e862a38c77f366ce5e37effb80`；`embodiment_configs.py` 为 `4c7626426cfd184034df772bca9f1ab5c2014c139c388f833012ca98ac6f948a`；`data_config.py` 为 `c0f0cb7f279fb30f527255acbccbc7d36cb9f7c6f4eaa48ed28351e52445b81f`；`fast_sharded_dataset.py` 为 `2f7816c441fae4e725a2a4040ad2c1e2d2eae5f740518ed0ccc5e128a2347122`。全部哈希与行号断言见附件 `audit.py`。
- 示例数据：仓库自带 `demo_data/droid_sample`，`meta/info.json` 标明 DROID、15 fps；`meta/episodes.jsonl` 三个回合长度依次为 167、266、411 帧。DROID README 的微调命令使用 `--embodiment-tag OXE_DROID_RELATIVE_EEF_RELATIVE_JOINT`。

### 代码路径与最小实测

1. `gr00t/configs/data/embodiment_configs.py` 第 28–39 行把 `oxe_droid_relative_eef_relative_joint` 的 `video.delta_indices` 设为 `[-15, 0]`，`action.delta_indices` 设为 `list(range(40))`；即每个训练样本包含 15 步前视频历史帧、当前视频帧和未来 40 步动作。
2. `gr00t/data/dataset/sharded_single_step_dataset.py` 第 40–45 行先算 `indices_to_load = [step_index + delta_index ...]`，只有 `allow_padding=True` 才把索引夹到 `[0, len-1]`；默认第 32 行 `allow_padding=False`，随后 `episode_data[..].iloc[indices_to_load]`。pandas `.iloc` 对负位置按 Python 序列语义从末尾计数，所以第 0 步的 `-15` 取到第 251 行（长度 266 时），第 14 步的 `-1` 取到第 265 行。
3. 默认路径确实不启用填充：`data_config.py` 第 94 行 `allow_padding: bool = False`；`factory.py` 第 88 行把该值传给数据集构造器。默认 `loader="fast"`，`fast_sharded_dataset.py` 第 73–84 行的 `frame_indices` 在 `allow_padding=False` 时明确写 `rows = np.where(rows < 0, rows + length, rows)`，注释说“Matches pandas .iloc, which reads negative rows from the episode end”，与实测的回绕一致。
4. `ShardedSingleStepDataset` 第 149–150 行以动作索引算出 `action_horizon=40`，第 233–236 行有效步长为 `original_length - action_horizon + 1 = 266 - 40 + 1 = 227`，因此前 15 步没有被调度器排除，都会进入训练。
5. 附件 `audit.py` 下载并校验上述固定提交文件，用占位模块替代未使用的 `interfaces` 和 `lerobot_episode_loader` 导入，加载原 `extract_step_data` 和原 DROID 配置；用 266 行合成回合（视频列存 `ext_i`/`wrist_i` 标记帧号，状态/动作列为数值）调用原函数，既不读视频也不加载模型。实测表：

| 步号 | allow_padding=False 历史/当前帧 | allow_padding=True 历史/当前帧 | 说明 |
| --- | --- | --- | --- |
| 0 | 251 / 0 | 0 / 0 | 默认从片尾取“历史” |
| 5 | 256 / 5 | 0 / 5 | 同上 |
| 14 | 265 / 14 | 0 / 14 | 同上 |
| 15 | 0 / 15 | 0 / 15 | 首个正常历史帧 |
| 226 | 211 / 226 | 211 / 226 | 最后一个有效步（40 步动作到 265） |

6. 全量扫描 0–226 共 227 步：默认 `allow_padding=False` 下只有第 0–14 步错误，历史帧依次为 251–265，共 15 步（15/227≈6.6%）；开启 `allow_padding=True` 后这 15 步历史帧全部为 0，第 15 步以后两套设置完全一致。状态与语言配置的 `delta_indices` 为 `[0]`，不受影响；动作索引始终向前，也不受影响。

### 反证、替代解释与未做项

- 最强替代解释：也许作者有意让负索引按 pandas 语义回绕，认为历史帧可以取片尾。但 `allow_padding=True` 的文档写“padding of indices to valid range”，且同一仓库推理侧 `gr00t/eval/sim/wrapper/multistep_wrapper.py` 第 285 行在 reset 时用 `deque([obs] * (max_steps_needed + 1))` 把历史重复为当前/首帧；`examples/DROID/main_gr00t.py` 第 293 行在缓冲区未满时也取 `frame_buffer[0]`。训练若从片尾取历史、推理却重复首帧，会造成训练/推理不一致，因此“有意回绕”解释较弱。
- 公开处理查询：NVIDIA/Isaac-GR00T 仓库 issue #771（2026-09-05 打开，2027-01-03 检查时仍 OPEN）已报告同一回绕现象；对应修复 PR #772（同日打开，未合并）标题为“clamp history delta_indices at episode start instead of wrapping to the episode tail”。本次固定提交 `83485ee…` 不包含该修复。本稿是对该问题的独立复核、最小实测与行号证据化，不声称首次发现，也未联系作者或维护者。
- 未做：没有加载真实 DROID 视频或模型，没有跑完整训练/评估，也没有测量历史帧错误对损失、成功率或论文榜单的影响；因此不能据此推断论文成绩下降多少，也不把合成回合的 6.6% 比例外推到完整 DROID 数据集（不同回合长度比例会不同，但每回合前 15 步受影响是确定的）。
- 未覆盖 `fast_sharded_dataset.py` 的完整运行路径（其导入链依赖更多模块），只核对了固定源码行并对 `frame_indices` 的同一行号公式做数值复算；主路径已直接调用 `extract_step_data` 实测。

### 附件与许可

- [audit.py](evidence/audit.py)：本次编写并实际运行的复核脚本，固定提交、校验哈希、直接调用原 `extract_step_data`，输出 JSON 断言表；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- [interaction-record.md](evidence/interaction-record.md)：本地 GenUI 卡片逐步切换与复制证据卡的实际操作记录；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- [copied-evidence-card.txt](evidence/copied-evidence-card.txt)：从本地预览卡复制的独立分享文案；来源：本稿原创；许可：随投稿按 MITNC-1.0 提供。
- 第三方材料（论文、GR00T 代码与仓库文档）未打包进附件，只引用固定提交/固定版本的必要短摘抄与原链接，保留原权利。

### AI 参与与利益关系

本稿由 AI 助手（豆包工作模式 / Doubao Work）检索论文与仓库、核对配置和数据加载代码、编写并运行复核脚本、在本地浏览器操作互动卡并起草全文；使用工具包括 GitHub CLI、Python 3（numpy/pandas）、Node/Astro 本地预览与 Chromium。AI 不是论文作者或项目成员，未联系论文作者或维护者，无利益关系。操作者本人已在 PR 评论区确认已亲自核对本稿、3 条证据摘抄、3 件附件、互动步骤与分享卡，确认无利益关系，并同意按 MITNC-1.0 授权原创代码和文档、按 CC BY 4.0 授权原创数据（确认评论：https://github.com/stlin256/paper-broadside/pull/680#issuecomment-8313343142）。

## 证据摘抄

### 原文 · 文本
来源 https://arxiv.org/abs/2503.14734v2
定位 v2 第 2.3 节 Post-training 第一段
批注 论文说明后训练在各单一体数据集上微调，但未给出历史帧索引的实现细节
~~~
Post-training ⟦In the post-training phase, we fine-tune our pre-trained model on datasets corresponding to each single embodiment.⟧ As in pretraining, we keep the language component of the VL backbone frozen and fine-tune the rest of the model.
~~~

### 差异 · 代码
来源 https://github.com/NVIDIA/Isaac-GR00T/blob/83485ee431d67abd90f3d7032e917df368bef05f/gr00t/configs/data/embodiment_configs.py#L28-L32
定位 提交 83485ee… 的 embodiment_configs.py 第 28–32 行，DROID 视频配置
批注 视频取 15 步前历史帧和当前帧，历史窗口按语义应来自本回合已发生的画面
~~~
"oxe_droid_relative_eef_relative_joint": {
    "video": ModalityConfig(
        ⟦delta_indices=[-15, 0],⟧
        modality_keys=["exterior_image_1_left", "wrist_image_left"],
    ),
~~~

### 差异 · 代码
来源 https://github.com/NVIDIA/Isaac-GR00T/blob/83485ee431d67abd90f3d7032e917df368bef05f/gr00t/data/dataset/sharded_single_step_dataset.py#L39-L45
定位 提交 83485ee… 的 sharded_single_step_dataset.py 第 39–45 行，extract_step_data
批注 默认 allow_padding=False 时负索引不夹取，直接交给 pandas iloc 从回合末尾回绕
~~~
# Sample timesteps according to delta indices configuration
indices_to_load = [step_index + delta_index for delta_index in config.delta_indices]
if allow_padding:
    indices_to_load = [max(0, min(idx, len(episode_data) - 1)) for idx in indices_to_load]
for key in config.modality_keys:
    if f"{modality}.{key}" in episode_data.columns:
        modality_data = episode_data[f"{modality}.{key}"].⟦iloc[indices_to_load]⟧
~~~
