# 新主张 · https://arxiv.org/abs/2604.05014

## 一句话标题

StarVLA v1 表3 π₀-FAST 均值差16.2 pp，v2 已改为 32.1

## 一分钟读懂

StarVLA 是面向机器人控制的开源框架。在仿真基准 WidowX（桌面抓取任务）的历史表格中，论文 v1 与 2026-12-30 抓取的官网把基线 π₀-FAST 四项成功率（29.1、21.9、10.8、66.6）的均值印成 48.3，比算术均值 32.1 高 16.2 pp；v2 已改为 32.1，未在所核查的论文正文及版本说明中找到对应解释。另在调查记录中核查了 OFT 公开权重与 #424 的对应关系缺口。

## 原说法

arXiv:2604.05014v1 Table 3（WidowX）中，π₀-FAST 行四项分值列为 29.1、21.9、10.8、66.6，表尾 Average 列印为 48.3；2026-12-30 实时抓取的项目官网 simplerenv 页面亦显示同一行 48.3。

## 动手核对

打开 arXiv:2604.05014v1 Table 3 的 π₀-FAST 行，取出四项分数 29.1、21.9、10.8、66.6，计算算术平均 (29.1 + 21.9 + 10.8 + 66.6) / 4；再对比 v1、v2 Table 3 及官网 simplerenv 页该行印出的 Average。

## 核对结果

复算：(29.1+21.9+10.8+66.6)/4 = 32.1%，比 v1 与 2026-12-30 抓取官网所印 48.3% 低 16.2 pp；v2 已更新为 32.1%，未在所核查的论文正文及版本说明中找到对应解释。此项属 π₀-FAST 基线历史表格问题，不能直接归因于 StarVLA-OFT 自身成绩虚高。

## 证据边界

48.3 与 π₀-FAST 在其他文献中常见的 8 列汇总口径接近，可能源自历史转录混列；官网 2026-12-30 所见旧值可能受缓存时序影响。本卡片仅复算该基线表格均值，不能据此推断核心实验有误或存在不端；公开 OFT 检查点可追溯性缺口与非 OFT 反证见下方调查记录。

## 来源定位

https://arxiv.org/abs/2604.05014v1 Table 3（WidowX，π₀-FAST 行，2026-04-06，CC BY 4.0）；同表 v2（2026-12-27，CC BY-NC-ND 4.0）；官网 https://starvla.github.io/docs/benchmarks/simplerenv/（2026-12-30 抓取）。完整来源与 OFT/Issue #424 记录见调查记录及 evidence/sources.md。

## 调查记录

> **状态与定性说明**：本稿为待人工复核的投稿草稿，**未分配**任何 `PIR` / `EVID` / `EVT` 编号（由维护者在入账时统一分配）。核心结论聚焦于**公开 OFT 检查点与报告结果之间的可追溯性缺口，以及 `v2` 数值修订的变更说明缺口与官网同步情况**；本稿**不**主张论文核心实验有误，亦**不**构成对任何个人或机构的学术不端指控或动机推断。

### 一、基本信息与上游许可边界

| 项目 | 信息 |
|---|---|
| 论文 | *StarVLA: A Lego-like Codebase for Vision-Language-Action Model Developing*（`abs` 作者栏：`StarVLA Community`；`v2` HTML `Authors` 栏增补 `Jiehui Huang`、`Zihan Wang`、`Manling Li` 并将 `Yuxing Chen` 修正为 `Yuxin Chen`）<br>• `arXiv:2604.05014v1`：`2026-04-06T17:59:21Z`（许可：**`CC BY 4.0`**）<br>• `arXiv:2604.05014v2`：**`2026-12-27T17:10:19Z`**（最新，无 `v3`；许可变更为 **`CC BY-NC-ND 4.0`**） |
| 独立关联论文（非修订版） | *StarVLA-α: Reducing Complexity in Vision-Language-Action Systems*（Jinhui Ye 等 10 人；ECCV 2026；**独立论文**）<br>• `arXiv:2604.11757v1`：`2026-04-13T17:30:01Z`<br>• `arXiv:2604.11757v2`：`2026-09-16T18:33:08Z`（许可：**`CC BY 4.0`**）<br>• `arXiv:2604.11757v3`：**`2026-12-27T16:59:57Z`**（最新；许可变更为 **`CC BY-NC-ND 4.0`**） |
| 官方代码仓库 | `starVLA/starVLA`，默认分支 `starVLA_dev`（`main` 返回 404），固定 SHA `14a6ef9b3042b50285867fab07300a51643b9ece`（`2026-12-26T10:17:07Z`；许可：`MIT License`） |
| Hugging Face 仓库 | `StarVLA/Qwen3VL-OFT-Bridge-RT-1`（HEAD `1c814bc494cd95c844535fffed2a890838651dd6`）<br>`StarVLA/Qwen-OFT-Bridge-RT-1`（HEAD `fd4fffb40684c2b1b9d8f66672b3ba691bc137a1`）<br>（两仓库均**无**独立 `LICENSE` 文件或 `cardData` 许可字段） |
| 官方公开 Issue | `starVLA/starVLA#424`（截至 `2026-12-30` 仍为 **`OPEN`**，开立于 `2026-07-21T18:33:27Z`，`updatedAt: 2026-09-04T16:22:39Z`） |
| 实时核验日期 | `2026-12-30`（UTC） |
| 关联附件 | [`./evidence/artifact_manifest.csv`](./evidence/artifact_manifest.csv)、[`./evidence/recomputation.py`](./evidence/recomputation.py)、[`./evidence/sources.md`](./evidence/sources.md) |

> **上游许可边界提醒**：`arXiv:2604.05014v2` 与独立论文 `arXiv:2604.11757v3` 已由 `CC BY 4.0` 变更为 **`CC BY-NC-ND 4.0`**（在法定例外之外限制商业使用与改编作品的公开传播），且两个 Hugging Face 仓库无独立许可文件。为降低版权风险，本稿已将此前摘录的论文与 Issue 评论英文原句改为简短中文转述并附固定定位链接（仅保留路径、键名、错误码等必要技术标识）。短引文或转述**不构成**一揽子法律保证，最终公开前须由操作者确认合规边界。

### 二、`v2`（`2026-12-27`）已改变 vs 仍持续存在一览

| 发现项 | `arXiv:2604.05014v1` / 早期快照 | `2604.05014v2`（`2026-12-27`）与 `2026-12-30` 实时状态 | 当前状态 |
|---|---|---|---|
| Issue `#424`、HF 仍可见 `2025-10` `.pt`、缺 `65K` ckpt、`model_zoo.md` 无警告 | 已记录 | `#424` 仍 `OPEN`（`updatedAt: 2026-09-04`）；两 HF 仓库 HEAD 与 `starVLA_dev` HEAD 未变；`v2` 零提及 `#424` | **持续存在（移除对应关系未明）** |
| `Qwen-OFT` `2/16` Vulkan 短截日志与 `Qwen3VL-OFT` 未绑定哈希 `164/384` | 已记录 | 两 HF 仓库无新提交；`v2` 零提及 | **持续存在** |
| `freeze_modules: true`（配置类型容错及可诊断性问题） | 次要问题 | §3.1.1、§5.2 与 `trainer_tools.py` 未变（训练路径未执行） | **持续存在（次要）** |
| §5.1 LIBERO 检查点选择披露边界 | 需明确是否共用评估样本/种子 | `v2` 未补充说明选点与最终报告是否独立 | **持续存在（信息披露缺口）** |
| 可由分项均值核验的算术修正（Table 3 `π₀-FAST`/`Magma`、Table 4 VM `SpatialVLA`/`StarVLA-OFT`、Table 9 LIBERO） | `v1` 存在均值错配 | **`v2` 已修正（未在所核查的论文正文及版本说明中找到对应解释）**；`2026-12-30` 抓到的官网仍显示 `48.3`/`35.8`/`75.1`/`76.0` | **`v2` 已修订（官网待再快照确认）** |
| 单项/实验数值更新（Table 6 `StarVLA-π` `70.0→60.0`、Table 9 RoboCasa 等） | `v1` 旧值 | **`v2` 已更新（未见对应变更说明；仅凭算术无法判定成因）** | **`v2` 已修订（成因未知）** |
| 跨论文 `Generalist` SimplerEnv 行（`2604.05014v2` Table 9 vs `2604.11757v3`） | `v1` Table 9 为 `70.2/73.8/79.3`；`2604.11757v2` 附录 D 亦留旧值 | `2604.05014v2` 仍为 `70.2/73.8/79.3`；`2604.11757v3` 附录 D 已改为 `65.2/69.8/74.3` | **数值不同（可比性未确立）** |
| 论文许可 | `v1` 与 `2604.11757v2`：`CC BY 4.0` | `v2` 与 `2604.11757v3`：**`CC BY-NC-ND 4.0`** | **已收紧** |

### 三、详细观察与核验分析

#### 3.1 严格区分论文声称、`docs/model_zoo.md` 与独立论文 `StarVLA-α`

- `arXiv:2604.05014v1/v2` 的摘要与第 5 节（§5、§5.1）宣称提供透明、可复现的单基准训练配方及完整 LIBERO 训练脚本。Table 3（WidowX，`VL = Qwen3-VL-4B`）中 `StarVLA-OFT`（`65K` 步）四项 `90.3, 38.5, 29.7, 100.0` 均值为 `64.6`；Table 4（Google Robot）中 `StarVLA-OFT` VA 四项 `91.3, 75.1, 55.0, 59.4` 均值为 `70.2`；VM 四项 `95.3, 75.0, 68.8, 66.1` 在 `v1` 印 `76.0`、在 `v2` 改为 `76.3`。
- 论文 Table 3 中出现的 `42.7` 与 Table 4 中出现的 `41.8` 均专属于 `SpatialVLA Qu et al. (2025)`，**并非** `StarVLA-OFT` 的论文成绩。
- 代码仓库 `docs/model_zoo.md`（`starVLA_dev` @ `14a6ef9b3042b50285867fab07300a51643b9ece`）L36 标称 `QWen2.5-OFT-Bridge-RT-1` = `41.8`，L40 标称 `QWen3VL-OFT-Bridge-RT-1` = `42.7`，两行均未附警告说明。次要上下文：L37 `QWen2.5-PI-Bridge-RT-1` 链接至 `StarVLA/Qwen-FM-Bridge-RT-1`，L38 `QWen2.5-GR00T-Bridge-RT-1` 链接至 `StarVLA/Qwen-PI-Bridge-RT-1`（疑似历史仓库命名）。
- `StarVLA-α`（`arXiv:2604.11757v1/v2/v3`，ECCV 2026）是**独立论文**，并非 `2604.05014` 的修订版。

#### 3.2 Issue `#424` 所述移除操作与当前 Hugging Face 可见制品之间的对应关系尚未厘清

- **第三方报告（`@jzndd`，`2026-07-21T18:33:27Z`，本稿未复跑）**：在 WidowX 上测得 `Qwen2.5-OFT` 10K 为 **`9.38%`**（`4.17, 16.67, 0.00, 16.67`）vs `model_zoo` `41.8%`（`-32.42 pp`）；`Qwen3VL-OFT` 5K 为 **`26.04%`**（`20.83, 12.50, 8.33, 62.50`）vs `model_zoo` `42.7%`（`-16.66 pp`）及论文 65K `64.6%`（`-38.56 pp`）。在 Google Robot VM 上测得 `Qwen3VL-OFT` 5K 为 **`34.91%`**（Pick Coke Can `62.00%`、Move Near `51.25%`、Open/Close Drawer `26.39%`、Open Top Drawer and Place Apple `0.00%`）vs 论文 `v1` `76.0%`（`-41.09 pp`）/ `v2` `76.3%`（`-41.39 pp`）。
- **维护者回复概述（`@JinhuiYE`，`starVLA/starVLA#424`）**：
  - `2026-07-22T03:45:54Z`（[`#issuecomment-5041611106`](https://github.com/starVLA/starVLA/issues/424#issuecomment-5041611106)）：认同差距可能源于公开 OFT 检查点与报告结果所用模型不匹配。
  - `2026-08-07T02:29:26Z` UTC / `2026-08-06` PDT（[`#issuecomment-5211412761`](https://github.com/starVLA/starVLA/issues/424#issuecomment-5211412761)）：称早期上传的检查点有误、已移除原始文件并正在重新训练；**该回复未列出被移除文件的完整路径、仓库 ID 或内容哈希**。
  - `2026-09-04T16:22:39Z`（[`#issuecomment-5543419942`](https://github.com/starVLA/starVLA/issues/424#issuecomment-5543419942)）：明确说明相关文档/流程改进未解决或验证公开 OFT 检查点不匹配问题，该制品问题仍单独保留在 `#424` 中。
- **当前 Hugging Face 可见制品（`2026-12-30` 核验）**：
  - `StarVLA/Qwen3VL-OFT-Bridge-RT-1`（HEAD `1c814bc494cd95c844535fffed2a890838651dd6`，共 3 次提交）仍可见 `2025-10-16T13:20:51Z` 上传的 `checkpoints/steps_5000_pytorch_model.pt`（`9,785,060,316` B，LFS SHA-256 `371cb744227687bb99bcad7f9ff2250cf06da75631359ad3eba4c6bc52570607`）。`summary.jsonl`（`118` B，7 行）涵盖 `5000`–`35000`，仓内无 `35K` 亦无 `65K` `.pt`。其 `README.md` L20–25（由 `Jinhuiye` 于 `2026-09-04` 提交，commit 说明为 `docs: add reviewed model card`）已提示该权重视为待替换研究制品而非可复现 `42.7%` 标称结果的检查点。
  - `StarVLA/Qwen-OFT-Bridge-RT-1`（HEAD `fd4fffb40684c2b1b9d8f66672b3ba691bc137a1`，共 3 次提交）仍可见 `2025-10-11T15:49:02Z` 上传的 `checkpoints/steps_10000_pytorch_model.pt`（`8,215,912,766` B，LFS SHA-256 `51fe8d22c8d57116c2f59c5fdb24323fa3411149e888b807edba99b8354e0861`）。`summary.jsonl`（`33` B，2 行）涵盖 `10000`–`20000`。
- **归因边界**：因 `#5211412761` 未给出被移除文件的路径、仓库 ID 或哈希，现有公开证据**无法证明**其所称“被移除的原始文件”与当前两个 Hugging Face 仓库仍可见的 `2025-10` `.pt` 文件为同一对象。删除后恢复、重新上传、其他镜像站（如 ModelScope）或其他检查点均属不同可能路径。目前可以确定的是：公开状态说明与现存制品之间尚缺乏可追溯闭环，且 `docs/model_zoo.md` L36/L40 未同步任何警告。

#### 3.3 评测日志短截、聚合口径差异与哈希绑定缺失

- `StarVLA/Qwen-OFT-Bridge-RT-1`：`16` 个 `.log.run{1..4}` 文件中，`PutCarrotOnPlateInScene-v0.log.run3`（`48,608` B）与 `PutSpoonOnTableClothInScene-v0.log.run3`（`4,857` B）明显短截（其余 14 个文件处于 `1,016,532–1,026,036` B 区间）。模型卡 L65–84 记载二者在评测前触发 `vk::PhysicalDevice::createDeviceUnique: ErrorInitializationFailed` 退出，并在 `14/16` 已完成日志上报告均值 `0.4256`（Carrot `3/4` `0.3333`、Eggplant `4/4` `0.8750`、Spoon `3/4` `0.3750`、Stack `4/4` `0.0833`），同时声明不应与完整 4 次运行条目直接比较。
- **舍入政策与聚合口径差异（详见 [`./evidence/recomputation.py`](./evidence/recomputation.py)）**：
  - 按完成日志数加权（基于模型卡 4 位小数均值）：`0.425579`（`42.56%`，四位小数为 `0.4256`）；若假设每份完成日志恰含 `24` 个有效 episode，精确分数为 `143/336 = 42.5595%`（`42.56%`）。
  - 按 4 任务等权平均（基于模型卡 4 位小数 `0.3333, 0.8750, 0.3750, 0.0833`，精确值 `0.41665`）：`ROUND_HALF_UP` 为 **`41.67%`**，`ROUND_HALF_EVEN` 为 **`41.66%`**；若假设每份完成日志恰含 `24` 个有效 episode（即 `1/3, 7/8, 3/8, 1/12`），精确分数为 `5/12 = 41.6667%`（`41.67%`）。
  - 上述两种规则的**聚合口径差异**为 `+0.89 pp`（未舍入 `+0.8929 pp`）。注意：现有证据不能假定 2 次 Vulkan 崩溃会导致系统性向上偏差，亦未查到规定必须采用 4 任务等权平均的官方规则。
- `StarVLA/Qwen3VL-OFT-Bridge-RT-1`：全部 `16/16` 个 `.log.run{1..4}` 文件大小均处于相近范围（`1,020,240–1,028,341` B），未观察到类似前述两份文件的明显短截现象；完整执行状态仍需结合终止标记与 episode 记录确认。模型卡 L89 报告微平均 `164 / 384 = 41/96 = 42.71%`（vs `model_zoo` `42.7` 差 `+0.01 pp`，vs 论文 65K `64.6` 差 `-21.89 pp`），但日志**未**与所托管 `.pt` 文件做字节哈希绑定。

#### 3.4 `freeze_modules: true`：次要的配置类型容错及可诊断性问题

- 两份 HF `config.yaml`（`Qwen3VL-OFT` L90、`Qwen2.5-OFT` L78）均设 `freeze_modules: true`。在 `starVLA_dev` 固定 commit 的 `starVLA/training/trainer_utils/trainer_tools.py` 中，L108–111 在 `not isinstance(freeze_modules, str)` 时将其静默改写为空字符串 `""`，L211 仅在 `type(freeze_modules) == str` 时执行冻结，全程无警告日志。
- **边界界定（次要问题）**：论文 §5.2 述明所有模型采用 16×A100 全参微调，官方配置 `starvla_cotrain_oxe.yaml` L80 亦写为 `freeze_modules: ''`，故回落至 `""` 与该表述并不矛盾。本稿仅将其列为**配置类型容错及可诊断性问题**；且本稿未实际执行训练代码路径，亦无证据证明该特定配置文件曾在真实训练中改变模块冻结状态。
- **避误报核实**：`examples/simBenchmarks/SimplerEnv/eval_files/start_simpler_env.sh` L12（`seed="${seed:-0}"`）与 L69/L112 已向 `start_simpler_env.py` 传递 `--seed ${seed}`（未审查 Python 端 RNG 初始化完整性）。

#### 3.5 `arXiv:2604.05014v1/v2` §5.1 LIBERO 检查点选择披露边界

- `v1` 与 `v2` 的 §5.1 均披露定期评估检查点（默认每 10K 步）、选取平均成功率最高的最早检查点，以及每个套件 10 个任务 × 50 回合（共 500 次试验），**但未明确说明检查点选择阶段与最终报告阶段是否使用相互独立的评估样本或随机种子**。
- **审慎推断**：*如果*选点与最终报告复用了同一组随机评估结果，则可能引入向上的乐观选择偏差风险；其实际幅度根据现有公开信息无法确定。

#### 3.6 `v2`（`2026-12-27`）版本间数值修订、变更说明缺口与官网文档同步情况

- **`arXiv:2604.05014v2`（`2026-12-27T17:10:19Z`）未在所核查的论文正文及版本说明中找到对应解释，包含两类数值变动**：
  - **（a）可由分项均值直接复算核验的算术修正**：
    - Table 3（WidowX）：`π₀-FAST` `48.3 → 32.1`（四项 `29.1, 21.9, 10.8, 66.6` 均值 `32.100`）；`Magma` `35.8 → 35.4`（四项 `37.5, 31.0, 12.7, 60.5` 均值 `35.425`）。
    - Table 4（Google Robot VM）：`StarVLA-OFT` `76.0 → 76.3`（四项均值 `76.300`）；`SpatialVLA` `75.1 → 73.8`（三项 `86.0, 77.9, 57.4` 均值 `73.767`）。
    - Table 9（§7 跨基准表）：`StarVLA-OFT` LIBERO `98.8 → 97.9`（四项 `99.0, 99.8, 98.5, 94.1` 精确均值 `97.850`；`ROUND_HALF_UP` 为 `97.9`，`ROUND_HALF_EVEN` 为 `97.8`），Google VM `76.0 → 76.3`。
  - **（b）仅凭算术无法判定成因的单项/实验数值更新**：
    - Table 6（RoboCasa-GR1）：`StarVLA-π` `PnPNovelFromCuttingboardToPan` `70.0 → 60.0`（`-10.0 pp`）。
    - Table 9 其他基准项更新：`GR00T-N1.6` LIBERO `94.1 → 97.0`；`StarVLA-π` LIBERO `98.1 → 97.3`、RoboCasa `48.9 → 43.9`；`StarVLA-GR00T` LIBERO `98.7 → 98.1`、RoboCasa `52.8 → 47.8`；`StarVLA-OFT` RoboCasa `53.8 → 48.8`。
- **官网同步情况（含缓存提醒）**：`2026-12-30`（UTC）实时抓取 `https://starvla.github.io/docs/benchmarks/simplerenv/` 返回 `HTTP 200`，页面仍显示 `v1` 旧值（`π₀-FAST` `48.3`、`Magma` `35.8`、`SpatialVLA` VM `75.1`、`StarVLA-OFT` VM `76.0`）。因静态站点与 CDN 可能存在缓存时序，建议正式提交前再次抓取带 HTTP `Date` 响应头的新快照。
- **两篇修订版均零提及 `#424`**：词边界检索显示 `2604.05014v2` 与独立论文 `2604.11757v3` 均 `0` 次提及 `#424`、`incorrect`、`removed`、`Vulkan`、`errat*`、`changelog`、`model_zoo` 或 `retrain*`（`2604.05014v2` 的 `mismatch` 出现 1 次，语境为训练/测试分布）。

#### 3.7 跨论文 `Generalist` SimplerEnv 数值对照与舍入区间验证

| 指标列 | `2604.05014v2` Table 9 (`Generalist StarVLA`) | 独立论文 `2604.11757v3` Tables 1/5 & 附录 D (`StarVLA-α Generalist`) | 差值（`2604.05014v2 − 2604.11757v3`） |
|---|---:|---:|---:|
| WidowX | `70.2` | `65.2` | **`+5.0 pp`** |
| Google VA | `73.8` | `69.8` | **`+4.0 pp`** |
| Google VM | `79.3` | `74.3` | **`+5.0 pp`** |

> **可比性警告（紧邻上表）**：上述对照**仅表明两篇论文刊载数字存在差异**。现有公开资料**尚未**证实二者对应相同的检查点、训练配置、数据版本、随机种子、模型结构与评测协议，因此**不能**据此判定其中任何一篇论文的数字有误。（另：`2604.11757v2` 正文表 1/5 当时已为 `65.2/69.8/74.3` 而附录 D 仍留 `70.2/73.8/79.3`，`v3` 将附录 D 同步为 `65.2/69.8/74.3`。）

- **`2604.11757v3` Google VM `StarVLA-α (Generalist)` 舍入区间检验**：该行四项为 `(90.1, 82.6, 56.3, 68.7)`，印出均值 `74.3`，算术均值为 `74.425`（差 `+0.125 pp`）。若假设四项分值均为真实值四舍五入至 1 位小数所得（各自误差 `±0.05`），则真实等权四项均值落在区间 **`[74.375, 74.475]`**；而会舍入为 `74.3` 的数值落在区间 **`[74.25, 74.35]`**。两区间之间存在 **`0.025 pp` 间隙（互不相交）**，故**仅靠显示舍入无法解释** `74.3`。可能解释仍包括不等权聚合、各任务试验次数不同、不同层级的统计口径或转录差异。

### 四、反证与最强善意解释

#### 4.1 反证：同一 Issue `#424` 中非 OFT 模型接近标称值（`@jzndd` 单一报告来源，本稿未复跑）

| 模型（WidowX） | 步数 | `model_zoo` 标称 | `#424` 报告值 | 差值（报告 − 标称） |
|---|---:|---:|---:|---:|
| `Qwen2.5-PI` | 30K | `62.5%` | `63.54%` | `+1.04 pp` |
| `Qwen2.5-GR00T` | 30K | `63.6%` | `59.11%` | `-4.49 pp` |
| `Qwen3VL-PI_v3` | 50K | `69.8%` | `69.53%` | `-0.27 pp` |
| `Qwen3VL-GR00T` | 20K | `65.3%` | `60.16%` | `-5.14 pp` |

#### 4.2 最强善意解释（与什么条件会推翻本稿判断）

1. **发布打包与文档同步失误**：非 OFT 模型可基本复现，说明框架主体可用；OFT 差异集中于早期 5K/10K 检查点与未对齐历史记录，不足以否定未公开的 65K 实验。
2. **移除范围未指明平台**：`#5211412761` 未写明路径与哈希，维护者可能清理了其他镜像站或另有待执行的仓库同步；`Qwen3VL-OFT` 模型卡已于 `2026-09-04` 增加待替换警告。
3. **`v2` 修订反映了事后校准**：多项表格算术错配已在 `2026-12-27` 修正；官网滞后可能仅源于文档站未重新构建或缓存未刷新。
4. **跨论文差异与 `74.3` 聚合差异**：可能源自不同训练轮次、数据版本、任务权重或统计口径。
5. **可推翻条件**：若维护者公开 `65K` 检查点及带哈希绑定的原始日志并在独立评估下复现论文结果，或公开说明被移除文件与现存 HF 权重的确切关系及 `v2` 修订原因，相关可追溯性缺口即获解决。

### 五、已核实与未执行事项

- **已直接核实**：通过 `export.arxiv.org` API、`arxiv.org/abs/*` 与 `arxiv.org/html/*` 核验 `2604.05014v1/v2` 与 `2604.11757v2/v3` 时间戳、许可变更、`v1→v2` diff 及词边界检索；实时抓取 `starvla.github.io/docs/benchmarks/simplerenv/`；固定核验 `starVLA/starVLA` @ `14a6ef9b...` 与 `#424` 元数据及回复；核验两个 HF 仓库的 3 次提交历史、`.pt` 大小、LFS SHA-256 与日志字节范围；运行 [`./evidence/recomputation.py`](./evidence/recomputation.py) 通过全部断言（退出码 `0`）。
- **未执行 / 核查缺口**：未下载 `.pt` 权重或运行 SimplerEnv / LIBERO / GPU 复现；未解析原始 `.log.run{1..4}` 逐回合记录或细读 `config.json`（`3920` B）；未查看 `docs/model_zoo.md` 提交历史（此前 GitHub 返回 HTTP 429）；未审查 `start_simpler_env.py` 内部 Python 端 RNG 初始化；未检查 ModelScope 等其他镜像站；未核验 `2604.05014v2` Table 6 全部 24 任务列均值或 `2604.11757v3` 全量 370 行 diff 的全部正文措辞。

### 六、确定性重算输出（`./evidence/recomputation.py`）

执行命令：`python3 ./evidence/recomputation.py`（仅依赖 Python 3 标准库，采用 `Decimal` 与 `Fraction`，退出码 `0`）：

```text
=== 1. arXiv:2604.05014 v1 vs v2 (2026-12-27) & Live Website (2026-12-30) ===
- Table 3 | WidowX | StarVLA-OFT (65K): computed=64.625 (half-up=64.6, half-even=64.6) | v1=64.6 (comp-v1=+0.025 pp) | v2=64.6 (comp-v2=+0.025 pp) | site=64.6 | [unchanged] rounded 1dp matches 64.6
- Table 3 | WidowX | pi0-FAST (-): computed=32.100 (half-up=32.1, half-even=32.1) | v1=48.3 (comp-v1=-16.200 pp) | v2=32.1 (comp-v2=+0.000 pp) | site=48.3 | [arithmetic-verifiable] revised in v2; no matching explanation found in checked paper/version notes; live fetch 2026-12-30 showed 48.3
- Table 3 | WidowX | Magma (-): computed=35.425 (half-up=35.4, half-even=35.4) | v1=35.8 (comp-v1=-0.375 pp) | v2=35.4 (comp-v2=+0.025 pp) | site=35.8 | [arithmetic-verifiable] revised in v2; no matching explanation found in checked paper/version notes; live fetch 2026-12-30 showed 35.8
- Table 4 | Google VM | SpatialVLA (3 tasks): computed=73.767 (half-up=73.8, half-even=73.8) | v1=75.1 (comp-v1=-1.333 pp) | v2=73.8 (comp-v2=-0.033 pp) | site=75.1 | [arithmetic-verifiable] revised in v2; no matching explanation found in checked paper/version notes; live fetch 2026-12-30 showed 75.1
- Table 4 | Google VM | StarVLA-OFT: computed=76.300 (half-up=76.3, half-even=76.3) | v1=76.0 (comp-v1=+0.300 pp) | v2=76.3 (comp-v2=+0.000 pp) | site=76.0 | [arithmetic-verifiable] revised in v2; no matching explanation found in checked paper/version notes; live fetch 2026-12-30 showed 76.0
- Table 4 | Google VA | StarVLA-OFT: computed=70.200 (half-up=70.2, half-even=70.2) | v1=70.2 (comp-v1=+0.000 pp) | v2=70.2 (comp-v2=+0.000 pp) | site=70.2 | [unchanged] exact match
- Table 9 | LIBERO avg | StarVLA-OFT: computed=97.850 (half-up=97.9, half-even=97.8) | v1=98.8 (comp-v1=-0.950 pp) | v2=97.9 (comp-v2=-0.050 pp) | site=n/a | [arithmetic-verifiable] exact 97.850 (half-up 97.9 / half-even 97.8); revised in v2; no matching explanation found in checked paper/version notes
- Table 6 | RoboCasa-GR1 | StarVLA-pi | PnPNovelFromCuttingboardToPan: v1=70.0 | v2=60.0 | delta=-10.0 pp | [single-cell/non-arithmetic-only] cause cannot be determined from arithmetic alone

=== 1b. Cross-Paper Generalist SimplerEnv & Interval Check (2604.05014v2 vs 2604.11757v3) ===
- WidowX: 2604.05014v2 Table 9=70.2 | 2604.11757v3 Tables 1/5 & App D=65.2 | diff=+5.0 pp (comparability not established)
- Google VA: 2604.05014v2 Table 9=73.8 | 2604.11757v3 Tables 1/5 & App D=69.8 | diff=+4.0 pp (comparability not established)
- Google VM: 2604.05014v2 Table 9=79.3 | 2604.11757v3 Tables 1/5 & App D=74.3 | diff=+5.0 pp (comparability not established)
- 2604.11757v3 Google VM StarVLA-alpha (Generalist): values=('90.1', '82.6', '56.3', '68.7') | computed=74.425 (1dp=74.4) | printed=74.3 | comp-printed=+0.125 pp
  Rounding-interval check (+/-0.05 per 1dp entry): true unweighted mean in [74.375, 74.475] vs values rounding to 74.3 in [74.25, 74.35] | gap=0.025 pp (DISJOINT)

=== 2. Issue #424 (@jzndd Third-Party Reports) Arithmetic ===
- WidowX | Qwen2.5-OFT (10K): values=('4.17', '16.67', '0.00', '16.67') | computed=9.3775% (half-up 2dp=9.38%) | reported=9.38% | vs docs/model_zoo.md L36 = 41.8%
- WidowX | Qwen3VL-OFT (5K): values=('20.83', '12.50', '8.33', '62.50') | computed=26.0400% (half-up 2dp=26.04%) | reported=26.04% | vs docs/model_zoo.md L40 = 42.7% & paper 65K = 64.6%
- Google Robot VM | Qwen3VL-OFT (5K): values=('62.00', '51.25', '26.39', '0.00') | computed=34.9100% (half-up 2dp=34.91%) | reported=34.91% | vs paper Table 4 VM v1=76.0% / v2=76.3%
- Gap summary (issue #424 vs reference): Qwen2.5-OFT vs model_zoo 41.8 = -32.42 pp; Qwen3VL-OFT 5K vs model_zoo 42.7 = -16.66 pp; Qwen3VL-OFT 5K vs paper 65K 64.6 = -38.56 pp; Google VM 5K vs paper v1 76.0 = -41.09 pp; Google VM 5K vs paper v2 76.3 = -41.39 pp

=== 3. Non-OFT Counterevidence (Issue #424 @jzndd vs model_zoo) ===
- Qwen2.5-PI (30K): reported=63.54% | ref=62.5% | diff=+1.04 pp
- Qwen2.5-GR00T (30K): reported=59.11% | ref=63.6% | diff=-4.49 pp
- Qwen3VL-PI_v3 (50K): reported=69.53% | ref=69.8% | diff=-0.27 pp
- Qwen3VL-GR00T (20K): reported=60.16% | ref=65.3% | diff=-5.14 pp

=== 4. Hugging Face Model-Card Reported Aggregate Checks ===
- StarVLA/Qwen3VL-OFT-Bridge-RT-1 micro-avg (card L89): 164/384 = 41/96 = 42.7083% (half-up 2dp=42.71%) | vs model_zoo 42.7 = +0.01 pp | vs paper 65K 64.6 = -21.89 pp
- StarVLA/Qwen-OFT-Bridge-RT-1 completed logs: 14/16
  * log-weighted mean (from card 4dp values) = 0.425579 (4dp=0.4256, half-up=42.56%, card=0.4256)
  * equal-weight 4-task mean (from card 4dp values) = exact 0.41665: ROUND_HALF_UP=41.67% | ROUND_HALF_EVEN=41.66%
  * equal-weight 4-task exact Fraction (assuming 24 valid ep/run: 1/3, 7/8, 3/8, 1/12) = 5/12 = 41.6667% (half-up=41.67%)
  * log-weighted exact Fraction (assuming 24 valid ep/run: 143/336) = 143/336 = 42.5595% (half-up=42.56%)
  * aggregation-method difference (log-weighted minus equal-weight, 4dp): +0.89 pp (unrounded: +0.8929 pp; vs model_zoo 41.8%: +0.76 pp)

ALL ASSERTIONS PASSED.
```

### 七、附件来源与许可说明表

| 附件（相对路径） | 来源 | 用途 | 许可与公开范围 | 核验方法 |
|---|---|---|---|---|
| [`./evidence/artifact_manifest.csv`](./evidence/artifact_manifest.csv) | 原创整理，元数据取自 `arXiv` API/页面、GitHub、官网及 Hugging Face API | 固化版本、许可变化、40 位 SHA、LFS SHA-256 与日志范围；不含完整 HF 文件原文 | 原创结构化数据（拟按 `CC BY 4.0` 贡献）；上游保留原许可（`2604.05014v1`/`2604.11757v2` `CC BY 4.0`；`2604.05014v2`/`2604.11757v3` `CC BY-NC-ND 4.0`；GitHub `MIT`；两 HF 仓无独立许可文件） | `python3 -c "import csv; r=list(csv.DictReader(open('evidence/artifact_manifest.csv'))); print(len(r), set(len(x) for x in r))"` |
| [`./evidence/recomputation.py`](./evidence/recomputation.py) | 原创 Python 脚本（`Decimal`/`Fraction`） | 确定性重算 `v1→v2` 表格、区间检验、跨论文差值、Issue `#424`、非 OFT 反证与 HF 聚合 | 原创配套代码（拟按 `MITNC-1.0 (No Claude)` 贡献）；引用的第三方数值本身不设专有权 | `python3 ./evidence/recomputation.py` |
| [`./evidence/sources.md`](./evidence/sources.md) | 原创索引与简短中文转述 | 固定 URL、UTC 时间戳、许可边界说明与复核命令 | 原创说明文档（拟按 `MITNC-1.0 (No Claude)` 贡献）；未全文转载无独立许可的 HF 文件或 `CC BY-NC-ND 4.0` 论文 | 逐条执行 `./evidence/sources.md` 第 5 节命令 |

### 八、AI 参与披露、独立性边界与利益冲突声明

- **多阶段 AI 辅助与复核披露**：
  - **Multi-agent Gemini Helium XHigh workflow**：`repo-scout` 梳理目标仓库规范、更新后的八段模板与 PR 模板、开放 PR 与解析规则；`verifier-embodied` 执行独立反向核验、SHA 固定、`v1→v2`/`v2→v3` 全量 diff 核查；`author` 撰写并修订本文与附件。
  - **GPT/Codex 对抗性预审复核**：对照最新仓库模板、哈希、`artifact_manifest.csv`、`recomputation.py`、`v1`/`v2` diff、关键上游评论、`Qwen3VL-OFT` 模型卡及证据边界完成两轮审阅：首轮提出 `R1`–`R5`、`S1`–`S7` 及版权收紧意见，第二轮给出 Accept with Minor Revisions 并促成卡片聚焦、表述收紧与结案条件增补。
  - **过程纠错**：初稿曾因缓存快照及 HTML 标签正则漏匹配误判“无 `v2`”，后通过直接抓取 `export.arxiv.org` 与实时 `abs`/`html` 页面修正；多次 AI 审查**不等同于**独立实验复现，均未运行仿真或训练。
- **证据独立性声明**：本稿采用元数据核查、源代码静态检查、版本差异比较及确定性算术复算等多种核验方式。其中部分核验共享上游数据来源，不应重复计为独立实验复现。关于 OFT 实测低表现与非 OFT 复现对照的数字均源自单一外部报告 `starVLA/starVLA#424`（`@jzndd`），维护者入账时可按 `parents`/`group` 标注共享依赖。
- **人工复核与查重记录**：提交前已通过 `gh` 与完整仓库克隆实时检索 `stlin256/paper-broadside`（共 225 条 PR、4 条 Issue 及全库 `data/`、`submissions/`，含 `PIR-2026-000081..000084`）：检索 `2604.05014`、`2604.11757`、`StarVLA`、`Qwen3VL-OFT`、`Qwen-OFT` 均为 0 命中。操作者已亲自在 `/contribute/` 操作 GenUI 三步卡片并脱离正文核对复制的证据卡，确认同意公开。
- **利益冲突披露**：无已知利益冲突（操作者提交前已本人确认）。

### 九、结案与更新条件

若后续公开了与论文报告结果对应的检查点、训练配置及可核查评测记录，或提供了能够确定现有制品与报告结果对应关系的说明，应据此更新本记录。已由后续版本修订的数值仅作为历史版本差异保留。
