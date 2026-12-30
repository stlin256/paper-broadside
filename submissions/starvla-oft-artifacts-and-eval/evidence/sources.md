# 一手来源与核验命令索引

所有核验均基于 `2026-12-30`（UTC）可公开访问的实时快照。为控制版权边界，本文件不转载 Hugging Face 仓库完整 `README.md` 或配置文件原文，也**不再**摘录 `arXiv` 论文或 Issue `#424` 评论的长段英文原句，仅保留原创结构化元数据、简短中文转述、必要技术标识（路径、错误码、键名、哈希）与固定定位链接。

## 1. 论文（arXiv，注意 `2026-12-27` 修订伴随许可变更）

> **上游许可边界提示**：`arXiv:2604.05014` 在 `v1 → v2`（`2026-12-27`）、独立论文 `arXiv:2604.11757`（*StarVLA-α*）在 `v2 → v3`（`2026-12-27`）均由 **`CC BY 4.0`** 变更为 **`CC BY-NC-ND 4.0`**（http://creativecommons.org/licenses/by-nc-nd/4.0/ ）。`CC BY-NC-ND 4.0` 在法定例外之外限制商业使用与改编作品的公开传播；简短引文或转述**不构成**一揽子法律保证，公开前须由操作者自行确认合规边界。

| 标识 | 标题与版本关系 | 提交/修订时间（UTC） | 固定链接 | 许可 | 核验要点（中文概述） |
|---|---|---|---|---|---|
| `arXiv:2604.05014v1` | *StarVLA: A Lego-like Codebase for Vision-Language-Action Model Developing*（`StarVLA Community`；历史版本 `v1`） | `2026-04-06T17:59:21Z` | https://arxiv.org/abs/2604.05014v1 <br> https://arxiv.org/html/2604.05014v1 | **`CC BY 4.0`** | 摘要与 §5/§5.1 宣称提供可复现单基准训练配方与完整 LIBERO 训练脚本。Table 3：`StarVLA-OFT`（65K）=`64.6`、`π₀-FAST`=`48.3`（四项均值 `32.1`）、`Magma`=`35.8`（均值 `35.425`）；Table 4 VM：`SpatialVLA`=`75.1`（3 项均值 `73.767`）、`StarVLA-OFT`=`76.0`（四项均值 `76.3`）；VA：`StarVLA-OFT`=`70.2`；Table 3/4 中的 `42.7` 与 `41.8` 属 `SpatialVLA Qu et al. (2025)`；Table 9 `StarVLA-OFT` LIBERO=`98.8`、RoboCasa=`53.8`。 |
| `arXiv:2604.05014v2` | 同上（**最新 `v2`**，无 `v3`；HTML `Authors` 栏增补 `Jiehui Huang`、`Zihan Wang`、`Manling Li`，并将 `Yuxing Chen` 修正为 `Yuxin Chen`；`abs` 元数据仍标 `StarVLA Community`） | `2026-12-27T17:10:19Z` | https://arxiv.org/abs/2604.05014v2 <br> https://arxiv.org/html/2604.05014v2 | **`CC BY-NC-ND 4.0`** | **版本间数值修订（未在所核查的论文正文及版本说明中找到对应解释）**：（a）可由分项均值核验的算术修正：Table 3 `π₀-FAST` `48.3→32.1`、`Magma` `35.8→35.4`；Table 4 VM `SpatialVLA` `75.1→73.8`、`StarVLA-OFT` `76.0→76.3`；Table 9 `StarVLA-OFT` LIBERO `98.8→97.9`（`97.850`）。（b）仅凭算术无法判定成因的单项/实验数值更新：Table 6 `StarVLA-π` `PnPNovelFromCuttingboardToPan` `70.0→60.0`；Table 9 `GR00T-N1.6` LIBERO `94.1→97.0`、`StarVLA-π` `98.1→97.3`/`48.9→43.9`、`StarVLA-GR00T` `98.7→98.1`/`52.8→47.8`、`StarVLA-OFT` VM `76.0→76.3`、RoboCasa `53.8→48.8`。§5.1 定期检查点评估（默认每 10K 步，取平均成功率最高的最早检查点，每套件 10×50=500 次试验），**未明确说明**选点与最终报告是否共用评估样本或种子；§5.2 描述 16×A100 全参微调；Table 9 `Generalist StarVLA` SimplerEnv 仍为 `70.2 / 73.8 / 79.3`。词边界检索：`#424`/`incorrect`/`removed`/`Vulkan`/`errat*`/`changelog`/`model_zoo`/`retrain*` 均为 **0 次**（`mismatch` 1 次，指训练/测试分布）。 |
| `arXiv:2604.11757v2` | **独立论文**：*StarVLA-α: Reducing Complexity in Vision-Language-Action Systems*（Jinhui Ye 等 10 人；ECCV 2026；非 `2604.05014` 修订版；`v1` 为 `2026-04-13T17:30:01Z`） | `2026-09-16T18:33:08Z` | https://arxiv.org/abs/2604.11757v2 <br> https://arxiv.org/html/2604.11757v2 | **`CC BY 4.0`** | 修订于 `#424` Aug 7 UTC 与 Sep 4 回复之后，未提及 `#424`；正文 Tables 1/5 `Generalist` SimplerEnv 为 `65.2 / 69.8 / 74.3`，而附录 D（`Qwen3-VL` / `4B`）当时仍留 `70.2 / 73.8 / 79.3`。 |
| `arXiv:2604.11757v3` | 同上（**最新 `v3`**） | `2026-12-27T16:59:57Z` | https://arxiv.org/abs/2604.11757v3 <br> https://arxiv.org/html/2604.11757v3 | **`CC BY-NC-ND 4.0`** | 同步多处表格数值（含 `StarVLA-α` Google VM Specialist `76.0→76.3`，并将附录 D `Qwen3-VL` / `4B` 行改为 `65.2 / 69.8 / 74.3`）；Google VM `StarVLA-α (Generalist)` 四项 `(90.1, 82.6, 56.3, 68.7)` 均值 `74.425`，与印出 `74.3` 的舍入区间不交叠。词边界检索：`#424`/`incorrect`/`removed`/`Vulkan`/`errat*`/`changelog`/`model_zoo`/`retrain*`/`mismatch` 均为 **0 次**。 |

## 2. GitHub 仓库与 Issue（仓库许可：MIT License）

- 默认分支：`starVLA_dev`（`main` 返回 HTTP 404）。
- 固定 HEAD SHA：`14a6ef9b3042b50285867fab07300a51643b9ece`（`2026-12-26T10:17:07Z`，`fix(lambda0): sync upstream SIMPLE evaluation protocol (#555)`）。
- 仓库许可：`MIT License`（`Copyright (c) StarVLA Team.`，`LICENSE` L1–L3）。

| 对象 | 固定链接 | 行号/时间 | 核验要点（中文概述） |
|---|---|---|---|
| `LICENSE` | https://github.com/starVLA/starVLA/blob/14a6ef9b3042b50285867fab07300a51643b9ece/LICENSE | L1–L3 | MIT 许可声明。 |
| `docs/model_zoo.md` | https://github.com/starVLA/starVLA/blob/14a6ef9b3042b50285867fab07300a51643b9ece/docs/model_zoo.md | L31–L42 | L36 `QWen2.5-OFT-Bridge-RT-1`=`41.8`、L40 `QWen3VL-OFT-Bridge-RT-1`=`42.7`，均无警告；次要命名上下文：L37 `QWen2.5-PI-Bridge-RT-1` 链至 `StarVLA/Qwen-FM-Bridge-RT-1`，L38 `QWen2.5-GR00T-Bridge-RT-1` 链至 `StarVLA/Qwen-PI-Bridge-RT-1`。 |
| `trainer_tools.py` | https://github.com/starVLA/starVLA/blob/14a6ef9b3042b50285867fab07300a51643b9ece/starVLA/training/trainer_utils/trainer_tools.py | L108–L111, L211（共 551 行） | 配置类型容错及可诊断性问题：非 `str` 的 `freeze_modules` 被静默回落为空字符串 `""`，无日志警告（未实际执行训练路径）。 |
| `starvla_cotrain_oxe.yaml` | https://github.com/starVLA/starVLA/blob/14a6ef9b3042b50285867fab07300a51643b9ece/examples/simBenchmarks/SimplerEnv/train_files/starvla_cotrain_oxe.yaml | L80 | `freeze_modules: ''`，与 §5.2 全参微调表述一致。 |
| `start_simpler_env.sh` | https://github.com/starVLA/starVLA/blob/14a6ef9b3042b50285867fab07300a51643b9ece/examples/simBenchmarks/SimplerEnv/eval_files/start_simpler_env.sh | L12, L69, L112 | 已包含 `seed="${seed:-0}"` 并传递 `--seed ${seed}` 给 `start_simpler_env.py`（未审查 Python 端 RNG 初始化完整性）。 |
| Issue `#424`（`OPEN`） | https://github.com/starVLA/starVLA/issues/424 | 开立 `2026-07-21T18:33:27Z` | 截至 `2026-12-30` 仍为 `OPEN`（`updatedAt: 2026-09-04T16:22:39Z`）。`@jzndd` 报告第三方复现结果（WidowX OFT 10K `9.38%` / 5K `26.04%`，Google VM 5K `34.91%`；非 OFT `PI`/`GR00T` 接近标称值）。 |
| Comment `#5041611106` | https://github.com/starVLA/starVLA/issues/424#issuecomment-5041611106 | `2026-07-22T03:45:54Z` | `@JinhuiYE` 认同性能差距可能源于公开 OFT 检查点与报告结果所用模型不匹配。 |
| Comment `#5211412761` | https://github.com/starVLA/starVLA/issues/424#issuecomment-5211412761 | `2026-08-07T02:29:26Z`（UTC；`2026-08-06` PDT） | `@JinhuiYE` 称早期上传检查点有误、已移除原始文件并正在重新训练；**未**列出被移除文件的完整路径、仓库 ID 或内容哈希。 |
| Comment `#5543419942` | https://github.com/starVLA/starVLA/issues/424#issuecomment-5543419942 | `2026-09-04T16:22:39Z` | `@JinhuiYE` 明确区分边界：相关改进提升了可复现性与报告透明度，但未解决或验证公开 OFT 检查点不匹配问题，该制品问题仍单独保留在本 Issue 中。 |

## 3. 项目文档网站（GitHub Pages，实时抓取结果）

- 链接：https://starvla.github.io/docs/benchmarks/simplerenv/ （实时 HTTP 200，抓取时间：`2026-12-30` UTC）
- **缓存与快照提醒**：页面返回内容可能受 CDN/浏览器缓存时序影响；建议操作者在正式提交 PR 前另行抓取并保存带时间戳的新快照（含 HTTP 响应头或网页存档链接）。
- `2026-12-30` 抓取观测（仍显示 `v1` 旧值，未与 `2026-12-27` `v2` 同步）：
  - WidowX 表：`π₀-FAST` 印 `48.3`（四项 `29.1, 21.9, 10.8, 66.6`）；`Magma` 印 `35.8`（四项 `37.5, 31.0, 12.7, 60.5`）；`StarVLA-OFT (Qwen3-VL)` `65K` = `64.6`；`SpatialVLA` = `42.7`。
  - Google Robot VM 表：`SpatialVLA` 印 `75.1`（3 项 `86.0, 77.9, 57.4`）；`StarVLA-OFT` 印 `76.0`（四项 `95.3, 75.0, 68.8, 66.1`）。
  - Google Robot VA 表：`SpatialVLA` `Open/Close Drawer` = `41.8`；`StarVLA-OFT` = `70.2`。

## 4. Hugging Face 模型仓库（均无独立 `LICENSE` 文件或 `cardData` 许可字段）

> **许可提醒**：两个仓库均未提供独立许可文件（`Qwen3VL-OFT-Bridge-RT-1` 的 `README.md` L133–L137 亦注明权重许可待维护者确认，且底座模型与数据集条款仍适用）。本投稿仅收录原创结构化元数据（[`./artifact_manifest.csv`](./artifact_manifest.csv)）及简短中文转述，未转载完整 `README.md` 或配置文件。

### 4.1 `StarVLA/Qwen3VL-OFT-Bridge-RT-1`
- 固定 HEAD：`https://huggingface.co/StarVLA/Qwen3VL-OFT-Bridge-RT-1/tree/1c814bc494cd95c844535fffed2a890838651dd6`（`2026-09-04T08:28:59.000Z`，`Jinhuiye`，`docs: add reviewed model card`；截至 `2026-12-30` 无新提交）
- 历史共 3 次提交：
  1. `fca868fef2aa5a165a96b4673ec9509e23e5f3a9`（`2025-10-16T10:53:28.000Z`，`initial commit`）
  2. `c3fc8f028429ba14819bf3b16e098776b670c889`（`2025-10-16T13:20:51.000Z`，`Add files using upload-large-folder tool`）
  3. `1c814bc494cd95c844535fffed2a890838651dd6`（`2026-09-04T08:28:59.000Z`，`docs: add reviewed model card`）
- 关键文件元数据：`checkpoints/steps_5000_pytorch_model.pt`（`9785060316` B，LFS SHA-256 `371cb744227687bb99bcad7f9ff2250cf06da75631359ad3eba4c6bc52570607`）；`summary.jsonl`（`118` B，7 行 `5000`–`35000`，无 `65000` 权重）；`config.yaml`（`3207` B，含 L90 `freeze_modules: true`）；16 个 `.log.run{1..4}` 文件大小处于相近范围（`1,020,240–1,028,341` B），未观察到明显短截现象，完整执行状态仍需结合终止标记与 episode 记录确认。
- 模型卡要点（`README.md` L20–25、L89）：警告提示将当前权重视为待替换研究制品而非可复现 `42.7%` 标称结果的检查点；L89 报告微平均 `164 / 384 = 42.71%`（未与 `.pt` 字节做哈希绑定）。

### 4.2 `StarVLA/Qwen-OFT-Bridge-RT-1`
- 固定 HEAD：`https://huggingface.co/StarVLA/Qwen-OFT-Bridge-RT-1/tree/fd4fffb40684c2b1b9d8f66672b3ba691bc137a1`（`2026-09-04T08:28:56.000Z`，`Jinhuiye`，`docs: add reviewed model card`；截至 `2026-12-30` 无新提交）
- 历史共 3 次提交：
  1. `bf9c888ec72bdc60f4a210da664931d4f5afdc0a`（`2025-10-11T15:42:09.000Z`，`initial commit`）
  2. `11fa6440835ba3e912de43cfe8521043360ffc02`（`2025-10-11T15:49:02.000Z`，`Add files using upload-large-folder tool`）
  3. `fd4fffb40684c2b1b9d8f66672b3ba691bc137a1`（`2026-09-04T08:28:56.000Z`，`docs: add reviewed model card`）
- 关键文件元数据：`checkpoints/steps_10000_pytorch_model.pt`（`8215912766` B，LFS SHA-256 `51fe8d22c8d57116c2f59c5fdb24323fa3411149e888b807edba99b8354e0861`）；`summary.jsonl`（`33` B，2 行 `10000`–`20000`）；`config.yaml`（`2876` B，含 L78 `freeze_modules: true`）；2 个短截日志 `PutCarrotOnPlateInScene-v0.log.run3`（`48608` B）与 `PutSpoonOnTableClothInScene-v0.log.run3`（`4857` B），其余 14 个文件位于 `1,016,532–1,026,036` B 区间。
- 模型卡要点（`README.md` L65–84）：记载 Carrot run 3 与 Spoon run 3 在评测前触发 `vk::PhysicalDevice::createDeviceUnique: ErrorInitializationFailed` 退出；报告 `14 / 16` 已完成日志均值 `0.4256`，并提醒不应与完整 4 次运行条目直接比较。

## 5. 独立复核命令示例

```bash
# 1. 重算 v1/v2 修订前后均值、区间验证、跨论文 Generalist 差异、Issue #424 与模型卡汇总（仅依赖 Python 3 标准库）
python3 ./evidence/recomputation.py

# 2. 通过 arXiv API 与页面核验最新版本与许可（CC BY 4.0 vs CC BY-NC-ND 4.0）
curl -sSL 'https://export.arxiv.org/api/query?id_list=2604.05014,2604.11757' | grep -E '<id>|<updated>'
curl -sSL 'https://arxiv.org/abs/2604.05014v2' | grep -oE 'creativecommons\.org/licenses/[^"'\'']+' | sort -u
curl -sSL 'https://arxiv.org/abs/2604.11757v3' | grep -oE 'creativecommons\.org/licenses/[^"'\'']+' | sort -u

# 3. 核验官网响应内容（建议同时保存 HTTP Date 响应头快照）
curl -sSLi 'https://starvla.github.io/docs/benchmarks/simplerenv/' | grep -E '^(HTTP/|date:|last-modified:|etag:)|48\.3|35\.8|75\.1|76\.0|32\.1|35\.4|73\.8|76\.3'

# 4. 检查固定 commit 的 GitHub 源码（MIT）
curl -sSL https://raw.githubusercontent.com/starVLA/starVLA/14a6ef9b3042b50285867fab07300a51643b9ece/docs/model_zoo.md | nl -ba | sed -n '31,42p'
curl -sSL https://raw.githubusercontent.com/starVLA/starVLA/14a6ef9b3042b50285867fab07300a51643b9ece/starVLA/training/trainer_utils/trainer_tools.py | nl -ba | sed -n '106,115p;209,215p'
curl -sSL https://raw.githubusercontent.com/starVLA/starVLA/14a6ef9b3042b50285867fab07300a51643b9ece/examples/simBenchmarks/SimplerEnv/eval_files/start_simpler_env.sh | nl -ba | sed -n '10,15p;66,72p;109,115p'

# 5. 检查 Hugging Face 仓库当前文件列表、LFS SHA-256 与提交历史
curl -sSL 'https://huggingface.co/api/models/StarVLA/Qwen3VL-OFT-Bridge-RT-1/tree/main?recursive=true' | jq '.[] | {path, size, oid: .lfs.oid}'
curl -sSL 'https://huggingface.co/api/models/StarVLA/Qwen3VL-OFT-Bridge-RT-1/commits/main' | jq '.[] | {id, date, author: .authors[0].user, title}'
curl -sSL 'https://huggingface.co/api/models/StarVLA/Qwen-OFT-Bridge-RT-1/tree/main?recursive=true' | jq '.[] | {path, size, oid: .lfs.oid}'
curl -sSL 'https://huggingface.co/api/models/StarVLA/Qwen-OFT-Bridge-RT-1/commits/main' | jq '.[] | {id, date, author: .authors[0].user, title}'
```
