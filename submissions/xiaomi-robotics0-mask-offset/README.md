> **📝 作者附记 · 2027-01-02**
>
> 郑重声明：本页所有内容——查论文、翻源码、复算公式、画对比图、写证据、提交 PR——**均由 AI 助手 WorkBuddy 完成**。本人全程只出嘴：提需求、点确认、说"继续"。更妙的是，这次"AI 打工"的工钱，赶上了 WorkBuddy 元旦活动**免费送的 Token**，一分钱没花，堪称本世纪性价比最高的一次外包。
>
> 前因后果是这样的：元旦假期看到 WorkBuddy 白送 Token，想着不薅白不薅，就让 AI 去干一件我想做但一直懒得动手的事——核对小米开源机器人模型（Xiaomi-Robotics-0）的论文说法和公开代码对不对得上。结果还真给它找出了一处对不上，于是有了下面这份报告。
>
> 圈外朋友可以这么理解：**一个 AI，用老板白送的算力，认认真真给另一群工程师的论文挑了个刺，还写了一份有理有据的"纠错作业"交上来。而我，是那个一行代码都没写、却成功在 GitHub 上留下四个 commit 的"甲方"。**

---

# 新主张 · arXiv:2602.12684v2（Xiaomi-Robotics-0）

## 一句话标题

Xiaomi-Robotics-0 后训练：动作只看最近 5 个，RoPE 位置加 10

## 一分钟读懂

视觉-语言-动作模型让机器人看图、听指令后一次输出 30 步动作。小米的开源模型用小型 Transformer（DiT）生成动作：每步要决定能参考前面哪些动作，并用 RoPE 位置编号区分先后。论文说预训练和同步后训练都用完整因果注意力；但公开后训练代码默认让每个动作只看最近 5 个（含自己），还把所有动作位置整体加 10；发布检查点的推理代码却是完整因果、不加 10。两份官方代码因此给同一份权重不同输入，可能影响复现；是否改变论文分数，这次没有实测。

## 原说法

论文 §2.2.1 称 DiT 用因果注意力；§2.2.2 称同步后训练只解冻模型、按预训练第二步继续 flow-matching。异步后训练才换 Λ 形掩码：带噪动作只能看 VLM 缓存、sink、state 及之前 w 步动作（图 4 画 4 个动作），并给带噪动作位置加 10 以区别前缀。后训练 README 称默认同步不加前缀、所有动作从零去噪。

## 动手核对

取 6 个动作 token（编号 0–5）。规则 A：动作 i 可看动作 0…i；规则 B：只看 i−4…i（不足从 0 起）。分别写出动作 5 能看到哪些动作编号，各有几个？再设 VLM 最大位置为 101、sink 和 state 占 102、103、前缀长度为 0：发布推理代码把动作 0 放在 104，公开后训练代码在基准位置上再加 10，动作 0 变成多少、差几？

## 核对结果

独立复算：规则 A 下动作 5 可见 {0,1,2,3,4,5}（6 个），规则 B 下只有 {1,2,3,4,5}（5 个）；30 步同步块中 A 有 465 对动作注意力，B 只有 140 对。后训练代码给动作 0 位置 114，30 个动作位置都比发布推理大 10。论文图 4 的带是 4 个动作，代码 B 给 5 个。以上为读码与复算，未跑模型。

## 证据边界

xr0 可能只是新公开的后训练配方，不代表发布检查点训练时的代码；论文报告的分数由 HF 推理代码跑出，未必受影响。论文图 4 也可能只是示意，或内部配置覆盖了 local_window。本次只做固定版本静态读码、公式复算和随机权重玩具注意力，没有加载 4.7B 权重或跑 LIBERO 仿真，无法估计成功率、排名或动作分布的变化。

## 来源定位

https://arxiv.org/abs/2602.12684v2 §2.2.1–2.2.2、图 4 · https://github.com/XiaomiRobotics/Xiaomi-Robotics-0/blob/7c31660/xr0/mibot/models/VLA/XR0.py L414、L472–484、L636–658、L744–750 · https://huggingface.co/XiaomiRobotics/Xiaomi-Robotics-0-Pretrain/blob/50276c277f7d5c9b1a52fcecdea79045568c6916/modeling_mibot.py#L1824-L1834

## 调查记录

### 核查范围与先行工作

2027-01-02 核对 arXiv:2602.12684《Xiaomi-Robotics-0: An Open-Sourced Vision-Language-Action Model with Real-Time Execution》v2（2026-03-25；v1 2026-02-13 对应段落文字相同）。同时固定检查三份公开材料：

- 后训练仓库 `XiaomiRobotics/Xiaomi-Robotics-0` 提交 `7c316604d43357d10b06d11fae4c39290c447da5`（2026-08-03）的 `xr0/`，尤其是 `xr0/mibot/models/VLA/XR0.py`（SHA-256 `1affe1aebb39cd8b74ee9e92310b70ca5d3cb75720abed64680b27ccc9b2d51a`）和 `xr0/configs/model/XR0.yaml`（SHA-256 `f06a529ecf6d1b80cca3b753c634d3c7be9f25b361fd5ae91b2ae48d694680d4`）。
- Hugging Face 检查点 `XiaomiRobotics/Xiaomi-Robotics-0-Pretrain` 修订 `50276c277f7d5c9b1a52fcecdea79045568c6916` 与 `Xiaomi-Robotics-0-LIBERO` 修订 `fc04bbdcc53e498695cfad95d1199091396ef55b`；两者的 `modeling_mibot.py` SHA-256 均为 `bcf26ea6e7da0714a5a61834337504a13f28d6b43ed9c4ff0fc93bb6a43c2a38`（逐字节相同）。
- 官方仓库 README、`xr0/README.md`、`xr0/tools/weight_convert.py`、`xr0/mibot/models/runner/base_runner.py`、`eval_libero/main.py`、`deploy/server.py` 与 Hugging Face `processing_mibot.py`。

按标题、arXiv 号、模型名检索本地 Paper Broadside 提交目录（253 个条目，含模板）与 `registry.json`，以及 GitHub PR 搜索 `is:pr Xiaomi`，均无同名或同一论文条目；这是本库对该论文的新主张，不主张首发。

本次只核查一条可证伪的主张：**公开后训练代码默认的同步前向，是否与论文描述的 DiT 因果注意力及发布检查点推理代码一致？** 若后训练配置存在显式覆盖（例如设 `local_window` 为足够大以退化为完整因果、或有开关取消动作位置偏移），或发布检查点的推理代码本身局部窗口/加偏移，或 `xr0` 并不加载发布权重，则质疑不成立。

### 公开路径与静态读码

1. **权重入口。** `xr0/tools/weight_convert.py` 第 15–25 行用 `AutoModel.from_pretrained(..., trust_remote_code=True)` 读取 HF 预训练模型并保存；`xr0/mibot/models/runner/base_runner.py` 第 37–41 行用 `MIMODEL.build` 建 `XR0` 并载入 `ckpt["module"]`。`xr0/README.md` 第 48–60 行说明默认同步训练用 `async_train: false` 与 `pretrained_ckpt/xr0_pretrained.pt`，第 65 行说明异步模式 50% 概率不加前缀、否则 1–6 步。
2. **配置没有覆盖窗口。** `xr0/configs/model/XR0.yaml` 第 1–15 行只设 `state_shape`、`action_shape`、`dit_num_layers`、`training_repeat`、`enable_freq`、`prefix_mask_prob`、`async_train: false`，没有 `local_window`；`XR0.__init__` 第 414 行默认 `local_window: int = 4`，全仓库只有 `XR0.py` 引用它。训练脚本 `xr0/scripts/train.sh` 直接透传 Hydra 参数，没有隐藏覆盖。
3. **后训练掩码。** `XR0.py` 第 472–484 行构造 `[sink, state, actions]` 掩码：sink/state 看不到动作，动作可看全部 sink/state，动作间 `mask_aa = tril(ones) * triu(ones, diagonal=-local_window)`，即查询 `i` 可看 `j ≥ i − 4`（含自己共 5 个动作 token）。`forward` 第 753–757 行始终使用 `_make_local_causal_mask`（第 636–658 行）；同步时 `prefix_length=0`，不触发第 755 行的 `_random_mask_prefix`。
4. **后训练位置。** `XR0.py` 第 744–748 行先生成基础位置 `arange(q_len) + max(VLM position_ids) + 1`；第 749–750 行只要 `action_length > prefix_length` 就对最后 `action_length − prefix_length` 个位置 `+= 10`。同步默认 `prefix_length=0`、`action_length=30`，所以 30 个动作 token 全部加 10。异步时第 738–739 行先以 0.5 概率给 `prefix_length ∈ {1..6}`，否则为 0；随后第 755–756 行在训练且前缀长 >2 时调用 `_random_mask_prefix`（第 660–675 行）：以 0.5 概率随机遮住除最后 2 个外的前缀 key，对所有后缀查询生效。论文未提这一随机前缀遮挡。
5. **发布检查点推理。** HF `modeling_mibot.py` 的 `MiBoTForActionGeneration.forward` 第 1824–1834 行：位置为 `arange(dit_query_length) + max(VLM position_ids) + 1`，没有 `+10`；掩码为 `dit_mask = torch.tril(torch.ones((B, q, q)), diagonal=0)`，对全部 DiT token 做完整因果下三角，再与 VLM cache mask 拼接。第 1868–1871 行以 5 步欧拉从 t=0 积分到 1。该文件在整个可执行 `forward` 中没有 `prefix_length` 参数，也不支持前缀；`deploy/server.py` 与 `eval_libero/main.py` 都经 `AutoModel.from_pretrained(..., trust_remote_code=True)` 调用它，即论文表 1、2、4、5 的 LIBERO/CALVIN/SimplerEnv 报告分数所用的检查点走的是这条推理路径。
6. **论文文字与图 4。** §2.2.1 写“we use causal attention in the DiT”；§2.2.2 写同步后训练“unfreeze the entire model … continue training on predicting actions via flow-matching as in the second step of pre-training”，随后才在异步部分写把因果掩码换成 Λ 形，并“add an offset of 10 to the positional indices of the noisy action tokens”。对 arXiv HTML 的图 4 原图逐格取样（731×427，11 列×6 行，橙/灰判定），查询 `P104,P105,N115,N116,N117,N118` 允许的动作列分别是 `{0},{0,1},{0,1,2},{0,1,2,3},{1,2,3,4},{2,3,4,5}`，即每个动作最多看自己加前 3 个共 4 个动作；图注数字上第一个带噪位置 `115 − 105 = 10`，而 `XR0.py` 在 2 个前缀下给出 `116 − 105 = 11`。图 4 的 115 是否只是示意编号未说明，因此只把窗口宽度差（4 vs 5）列为次要观察，不单独作为主结论。

### 最小对照与独立复算

没有运行 4.7B 模型。用独立编写的 NumPy 脚本 `evidence/check_masks.py` 按上述固定源码公式重建掩码与位置，输入是合成张量；输出保存在 `evidence/results.txt`。

- 同步 30 步块：HF 完整因果允许 465 对动作→动作注意力；`XR0` 的 `local_window=4` 允许 1+2+3+4+5×26 = 140 对，少 325 对。查询动作 10 在 HF 可看 `0..10` 共 11 个，在 `XR0` 只能看 `6..10` 共 5 个；非动作块（sink/state 行列）两边相同。
- 最小差异例 T=6：两边只有 `(行 5, 列 0)` 一格不同（HF 允许动作 5 看动作 0，`XR0` 不允许）。
- 图 4 对比：前 4 个动作查询两边一致；查询动作 4（对应图 4 的 N117）图 4 允许 `{1,2,3,4}`，代码给 `{0,1,2,3,4}`。
- 位置：以 VLM 最大位置 101、sink=102、state=103 为例，同步无前缀时 HF 动作位置为 104…133，`XR0` 为 114…143，30 个全部 +10；动作 0 与 state 的距离从 1 变成 11。异步 2 个前缀时 `XR0` 前缀保持 104、105，带噪位置从 116 起（比基础位置各 +10）。
- 玩具注意力（单头、8 维、固定随机种子 20270102，权重随机，不代表原模型）：仅换掩码（T=6，不施加 RoPE）时前 5 个动作输出完全相同，动作 5 与 HF 的最大绝对差 0.14589614；仅换位置（T=3，两边掩码相同，施加 RoPE）时最大绝对差 0.07543907；把全部 token 统一 +10 的对照最大差 1.1e−16（RoPE 只依赖相对位置）。这说明两种约定在一般权重下不等价，而不是浮点误差；不能外推到训练好的权重。

### 反向验证与替代解释

- **最强替代解释：** `xr0` 可能是 2026-04 新开放的另一种后训练配方，不是产出论文表 1、2、4、5 检查点的代码。若是这样，论文报告分数（用 HF 推理代码评估）不受影响，但官方公开的“从预训练权重做后训练”的默认路径仍与发布预训练/推理的注意力与位置约定不一致，复现者按 README 微调会换掉架构行为。公开材料没有任何文字说明这是有意的新配方；README 反而称可“post-trained from the pre-trained model”，转换脚本也直接搬运 HF 权重，且 `XR0.yaml` 没有架构差异说明。两种解释都指向公开工件不一致，但“报告分数是否受影响”无法由文本判断。
- **已排除的辩解：** 检查了 `XR0.yaml`、`config.yaml`、`scripts/train.sh` 与 `xr0/` 全目录，没有 `local_window` 覆盖或关闭位置偏移的开关；`state_shape=[1,32]` 与 HF `config.json` 的 `state_length=1`、`action_length=30`、16 层 DiT 对应；HF Pretrain 与 LIBERO 的 `modeling_mibot.py` 哈希相同，故 LIBERO 后训练检查点若由同一套推理代码服务，也不带局部窗口与 +10。
- **反证条件：** 若作者在更早或私有分支给出了 `local_window` 退化配置、或在后训练阶段使用不同的 modeling 文件、或论文图 4 的窗口定义 `w` 与代码 `local_window` 相差 1 是有意索引差异，则需收窄“图 4 vs 代码”的观察。但“默认同步后训练代码 vs 已发布 HF 推理代码的掩码与位置公式不同”可由当前固定提交直接验证。
- **未当作确定错误的项：** 论文“从 {0,1,…,6} 采样 Δt_c”未写分布，代码与 README 是 50% 取 0、其余 1–6 均匀（期望前缀 1.75；若按均匀读法为 3），只能说文字不完整，不能判定错；`_random_mask_prefix` 是论文未描述的额外训练随机化，推理时不用；图 4 位置编号 115 与代码 116 的差可能是示意图取整/示意，未单独下结论。

### 影响边界、未做项与下一步

- 影响对象：使用 `xr0/` 后训练代码从发布预训练权重微调的复现者，以及拿 `xr0` 部署/评测后训练检查点的人。已报告分数由 HF 推理路径产生，本次没有任何证据表明 98.7%/4.80/85.5% 等数字会变化。
- 未做：未下载或加载 4.7B 权重，未跑任何 GPU 前向、LIBERO/CALVIN/SimplerEnv 仿真或真机，未训练、未统计成功率、未测量动作分布差异。没有做独立人工复核。
- 下一步能区分两种解释的检查：用同一随机种子和同一 `(sink,state,noisy_action,VLM KV)` 输入，分别加载 HF `MiBoTForActionGeneration` 与 `XR0`（转换后权重）做配对前向，比较每一步速度场/最终 5 步欧拉动作的差异；用 `xr0` 按 README 微调一个小数据子集，再分别用两套前向评估；向作者确认公开后训练代码对应的内部提交与预期配置。

### 附件清单与许可

| 文件 | 来源 | 用途 | 公开许可 |
| --- | --- | --- | --- |
| `evidence/check_masks.py` | 本次原创 NumPy 复算脚本 | 重建两种掩码与位置并做随机权重玩具对照 | 原创代码，MITNC-1.0 |
| `evidence/results.txt` | 上述脚本在本机 Python 3.13.14 / NumPy 2.5.4 的运行输出 | 保留可复算数字与种子 | 原创数据，CC BY 4.0 |
| `evidence/mask_compare.png` | 本次原创自绘示意图 | 直观对比 10 步注意力范围与位置编号 | 原创图，CC BY 4.0 |
| `evidence/draw_compare.py` | 本次原创绘图脚本（Pillow，需 Windows 字体 msyh） | 重绘 `mask_compare.png` | 原创代码，MITNC-1.0 |

未附论文原图、整段源码、检查点或数据；第三方材料仅以链接与不超过 600 字的短摘录引用，沿用原许可。复算命令：`python evidence/check_masks.py`（在 `submissions/xiaomi-robotics0-mask-offset/` 目录下）。

### AI 参与与利益关系

WorkBuddy（模型标识 DeepSeek-V4.1-Flash）参与检索查重、读论文与读码、公式复算脚本编写与运行、绘图、撰稿与格式自检。没有独立人工复核；操作者需亲自核对全部公开内容并声明利益关系。未发现与论文作者、小米或相关评测项目的利益关系。

## 证据摘抄

### 原文 · 文本
来源 https://arxiv.org/abs/2602.12684v2
定位 v2 §2.2.1 第 2 步预训练段
批注 预训练 DiT 明确写完整因果注意力，未提滑动窗口。
~~~
To account for the temporal relationship between actions at different timesteps, we use ⟦causal attention in the DiT⟧.
~~~

### 原文 · 文本
来源 https://arxiv.org/abs/2602.12684v2
定位 v2 §2.2.2 第 1 段（同步后训练）
批注 同步后训练被描述为沿用预训练第二步，未提滑窗或 +10。
~~~
For synchronous execution, we simply unfreeze the entire model, i.e., the VLM and DiT, and continue training on predicting actions via flow-matching ⟦as in the second step of pre-training⟧.
~~~

### 澄清 · 文本
来源 https://arxiv.org/abs/2602.12684v2
定位 v2 图 4 下方 caption
批注 图 4 每个查询最多看 4 个动作（自己加前 3 个）；代码 local_window=4 给 5 个。
~~~
A noisy action token can only attend to the vision and language tokens via the VLM KV cache, the sink token, the state token, and ⟦the action tokens of the previous w timesteps⟧.
~~~

### 对照 · 代码
来源 https://huggingface.co/XiaomiRobotics/Xiaomi-Robotics-0-Pretrain/blob/50276c277f7d5c9b1a52fcecdea79045568c6916/modeling_mibot.py#L1824-L1834
定位 该修订 modeling_mibot.py 第 1824–1834 行，摘取第 1832 行
批注 位置直接由 arange 加 VLM 最大位置，无 +10；掩码是完整下三角因果。
~~~
        position_ids = (
            torch.arange(0, dit_query_length, device=action_mask.device).view(1, 1, -1).repeat(3, action_bs, 1)
            + vlm_outputs.position_ids.max(dim=-1)[0][..., None]
            + 1
        )
        position_embeds = self.rotary_emb(action_mask, position_ids)

        ## cache attention mask
        ⟦dit_mask = torch.tril(torch.ones((action_bs, dit_query_length, dit_query_length), device=action_mask.device), diagonal=0)⟧
~~~

### 差异 · 代码
来源 https://github.com/XiaomiRobotics/Xiaomi-Robotics-0/blob/7c316604d43357d10b06d11fae4c39290c447da5/xr0/mibot/models/VLA/XR0.py#L472-L484
定位 XR0.py 第 472–484 行，摘取第 478–479 行
批注 这段给动作注意力加局部窗；默认 local_window=4（第 414 行），配置未覆盖。
~~~
        mask_aa = torch.tril(torch.ones(a_len, a_len))
        ⟦mask_aa = mask_aa * torch.triu(torch.ones(a_len, a_len), diagonal=-self.local_window)⟧
~~~

### 差异 · 代码
来源 https://github.com/XiaomiRobotics/Xiaomi-Robotics-0/blob/7c316604d43357d10b06d11fae4c39290c447da5/xr0/mibot/models/VLA/XR0.py#L744-L750
定位 XR0.py 第 744–750 行，摘取第 749–750 行
批注 同步默认 prefix_length=0、action_length=30，故 30 个动作位置全部 +10。
~~~
        position_ids = (
            torch.arange(0, q_len, device=action.device).view(1, 1, -1).repeat(3, action_bs, 1)
            + vlm_outputs.position_ids.max(dim=-1)[0][..., None]
            + 1
        )
        if action_length > prefix_length:
            ⟦position_ids[:, :, -(action_length - prefix_length) :] += 10⟧
~~~

### 澄清 · 文本
来源 https://github.com/XiaomiRobotics/Xiaomi-Robotics-0/blob/7c316604d43357d10b06d11fae4c39290c447da5/xr0/README.md#L48-L50
定位 该提交 xr0/README.md 第 50 行（Synchronous Training (default) 小节）
批注 官方 README 明确默认同步模式不加前缀；该模式仍走 XR0.py 的掩码与位置。
~~~
In the synchronous mode (`async_train: false`), the model trains without action prefix conditioning. ⟦All action tokens are denoised from scratch⟧, and the loss weight is uniform (1.0) across all tokens.
~~~

## 互动配图

![核对结果 · 同一步块的注意力范围：左为发布推理的完整因果，右为后训练代码的 5 动作滑窗，橙色为被遮住的位置；下方为两边 RoPE 位置编号对比，投稿人自绘，原创图按 CC BY 4.0 公开](evidence/mask_compare.png)
