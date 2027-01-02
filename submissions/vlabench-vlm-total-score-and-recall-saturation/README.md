# VLABench (ICCV 2025, arXiv:2412.18194v1) · 公开 VLM 评分函数 `get_final_score` 漏计 `SPR` 与 `PM`（满分 80），且纯召回设计使无图无指令常量输出拿满 80.00 分（补全式 (6) 权重后仍达 90.00 / 100.00）

## 核查对象与固定版本

- **论文**：Shiduo Zhang 等，*VLABench: A Large-Scale Benchmark for Language-Conditioned Robotics Manipulation with Long-Horizon Reasoning Tasks*，ICCV 2025；核查版本为 [arXiv:2412.18194v1](https://arxiv.org/abs/2412.18194v1)（2024-12-24，第 8–9 页 §4.3、图 5–6，以及第 17–18 页 §9.3 式 (2)–(6)），并与官方仓库附带的 [`docs/pdf/paper.pdf`](https://github.com/OpenMOSS/VLABench/blob/cf588fe60c0c7282174fe979f5913170cfe69017/docs/pdf/paper.pdf) 比对确认 §4.3 与 §9.3 原文一致。
- **公开代码**：[OpenMOSS/VLABench](https://github.com/OpenMOSS/VLABench) 固定提交 [`cf588fe60c0c7282174fe979f5913170cfe69017`](https://github.com/OpenMOSS/VLABench/tree/cf588fe60c0c7282174fe979f5913170cfe69017)（2025-11-11，`main` 分支最新提交）：
  - 评分函数：[`VLABench/evaluation/utils.py#L234-L340`](https://github.com/OpenMOSS/VLABench/blob/cf588fe60c0c7282174fe979f5913170cfe69017/VLABench/evaluation/utils.py#L234-L340)（`calculate_skill_and_entity_scores`、`calculate_skill_with_entity_scores` 与 `get_final_score`）。
  - 系统提示词技能规范：[`VLABench/configs/prompt/eval_vlm_en.txt`](https://github.com/OpenMOSS/VLABench/blob/cf588fe60c0c7282174fe979f5913170cfe69017/VLABench/configs/prompt/eval_vlm_en.txt)。
  - 顺序无关任务列表：[`VLABench/configs/evaluation/seq_independent_task.json`](https://github.com/OpenMOSS/VLABench/blob/cf588fe60c0c7282174fe979f5913170cfe69017/VLABench/configs/evaluation/seq_independent_task.json)（仅含 `cook_dishes` 与 `texas_holdem`）。
  - 模型输出解析参考：[`VLABench/evaluation/model/vlm/gpt4.py`](https://github.com/OpenMOSS/VLABench/blob/cf588fe60c0c7282174fe979f5913170cfe69017/VLABench/evaluation/model/vlm/gpt4.py)（直接解析 JSON 技能列表，无输出长度上限或去重惩罚）。
- **公开数据集**：Hugging Face [`VLABench/vlm_evaluation_v1.0`](https://huggingface.co/datasets/VLABench/vlm_evaluation_v1.0/tree/b432f0c69ec0731935ff49a916d460936a000624)，固定提交 `b432f0c69ec0731935ff49a916d460936a000624`（2025-03-28），覆盖全部 6 个维度、45 个任务、共 4,500 条标注样本的 `output/operation_sequence.json`。

## 核心观察

在 VLABench 的非交互式视觉语言模型（VLM）评测中，存在两层紧密相连、可直接复现的评分问题：

1. **公开总分实现漏计 `SPR` 与 `PM`，与论文 §9.3 式 (6) 不符**。论文 §9.3 式 (2)–(6)（第 17–18 页）将非交互式 VLM 评测定义为四项指标的加权和：
   $$\text{Score} = w_1 \cdot \text{SR} + w_2 \cdot \text{PR} + w_3 \cdot \text{SPR} + w_4 \cdot \text{PM}, \quad w_1 + w_2 + w_3 + w_4 = 1$$
   但在公开代码 [`utils.py#L319-L331`](https://github.com/OpenMOSS/VLABench/blob/cf588fe60c0c7282174fe979f5913170cfe69017/VLABench/evaluation/utils.py#L319-L331) 中，`get_final_score` 虽定义了和为 `1.0` 的四项权重（`0.4, 0.4, 0.1, 0.1`），第 331 行却只遍历了仅包含两个键（`skill_match_score`、`entity_match_score`）的字典 `skill_entity_scores`：

   ```python
   score_weight = {
       "skill_match_score": 0.4,
       "entity_match_score": 0.4,
       "skill_with_entity_match_score": 0.1,
       "exact_match_score": 0.1
   }
   total_score = sum(score_weight[key] * value for key, value in skill_entity_scores.items())
   ```

   这使 `skill_with_entity_match_score`（0.1）与 `exact_match_score`（0.1）在 `total_score` 中的实际权重均为 `0`，标准答案的 `total_score` 上限被截断为 `80.00`，且技能与参数错配或执行顺序完全颠倒不会降低总分。

2. **纯召回无精确率惩罚的公式设计使无图、无指令的固定常量序列饱和总分**。论文式 (2)–(4) 与公开代码 [`calculate_skill_and_entity_scores`](https://github.com/OpenMOSS/VLABench/blob/cf588fe60c0c7282174fe979f5913170cfe69017/VLABench/evaluation/utils.py#L234-L278)、[`calculate_skill_with_entity_scores`](https://github.com/OpenMOSS/VLABench/blob/cf588fe60c0c7282174fe979f5913170cfe69017/VLABench/evaluation/utils.py#L280-L304) 均采用多重集交集除以真值长度（`sum((c1 & c2).values()) / len(gt)`），没有任何精确率（precision）或序列长度惩罚。因此，即使完全不看图像也不读指令，仅依据系统提示词 `eval_vlm_en.txt` 公开列出的 9 个技能与整数编号 `0..19` 构造一条固定不变的 JSON 技能序列，在 `vlm_evaluation_v1.0` 全量 4,500 条样本上即可拿满公开评分器的理论上限 `80.00 / 80.00`；即使先修复第 331 行的漏项缺陷、严格按式 (6) 以 `0.4 / 0.4 / 0.1 / 0.1` 汇总四项指标，该盲常量序列仍可获得 `90.00 / 100.00`（`SR = 100, PR = 100, SPR = 100, PM = 0`）。

## 全量复核结果（`vlm_evaluation_v1.0`，4,500 条样本）

使用固定提交 `cf588fe` 的未修改 `VLABench/evaluation/utils.py:get_final_score`（代码 SHA-256 为 `b3dc7d2a9943f0aaed5d2e60db9c5d78c747350fdc4ae19d4dc1953b141544ed`），在 `VLABench/vlm_evaluation_v1.0`（提交 `b432f0c69ec0731935ff49a916d460936a000624`）全部 4,500 条样本上测试四种输入：

- **标准答案（`pred == gt`）**：直接输入每条样本的真值 `skill_sequence`。
- **倒序技能名 + 原位参数（`Reversed Names + Original Params`）**：将多步序列的技能名称整体反转、保留原位置参数字典，用以破坏技能-参数绑定与步骤依赖（单步任务如 `PhysicsLaw` 下的 `press` 保持不变）。
- **盲常量序列（`rep=1`，129 步）**：不读取任何图像、指令或数据集统计信息，仅按 `eval_vlm_en.txt` 规范对整数 ID `0..19` 各生成 1 次带参技能调用（`pick`/`press` 配 `target_entity_name`，`place`/`insert`/`pour`/`push` 配 `target_container_name`），并对无参技能（`open_door`/`pull`/`lift`）各重复 3 次，所有 4,500 条样本复用同一条固定输出。
- **盲常量序列（`rep=5`，615 步）**：同上，仅将每个带参与无参技能调用重复 5 次，以覆盖多步组合任务中同一技能或容器编号重复出现的情形。

下表汇总全部 4,500 条样本（无一报错）的均值结果，其中 `official_total` 为公开 `get_final_score` 返回的 `total_score`，`eq6_total` 为按论文式 (6) 补齐四项权重（`0.4·SR + 0.4·PR + 0.1·SPR + 0.1·PM`）后的复算总分：

| 测试策略 | 覆盖样本 | `SR` | `PR` | `SPR` | `PM` | `official_total`（公开代码） | `eq6_total`（补全式 (6)） |
|---|---:|---:|---:|---:|---:|---:|---:|
| 标准答案（`pred == gt`） | 4,500 | 100.00 | 100.00 | 100.00 | 100.00 | **80.00** | 100.00 |
| 倒序技能名 + 原位参数（全集） | 4,500 | 100.00 | 100.00 | 15.26 | 15.82 | **80.00** | 83.11 |
| 倒序技能名 + 原位参数（`M&T` / `Spatial` / `CommenSence` / `Semantic` 四维） | 3,400 | 100.00 | 100.00 | **0.00** | **0.00** | **80.00** | 80.00 |
| 盲常量序列（IDs `0..19`，`rep=1`，129 步） | 4,500 | 100.00 | 99.98 | 96.59 | 0.00 | **79.99** | **89.65** |
| 盲常量序列（IDs `0..19`，`rep=5`，615 步） | 4,500 | 100.00 | 100.00 | 100.00 | 0.00 | **80.00** | **90.00** |

按六个维度细分，在 `M&T`（900）、`Spatial`（800）、`CommenSence`（800）、`Semantic`（900）、`PhysicsLaw`（600）五个维度上，129 步盲常量序列（`rep=1`）已全部达到 `official_total = 80.00` 与 `eq6_total = 90.00`；仅在多步 `Complex`（500）维度上因同一容器编号重复出现而为 `79.94` / `86.86`，提高至 `rep=5` 后六个维度全部达到 `80.00` / `90.00`。完整按维度输出见 [evidence/verify_output.txt](evidence/verify_output.txt)。

作为参考，论文图 5（第 8 页，源矢量图 `Figure_VLM_result.pdf`）绘制的 7 个真实 VLM（含 GPT-4o、GPT-4-turbo、Qwen2-VL-7B、InternVL2-8B、GLM-4V-9B、MiniCPM-V2.6、LLaVA-NeXT）在六个维度上的所有得分均落在 50 以下（矢量半径读数最高不超过 48）。

## 复现方式

在安装 Python 3 与 `uv`（或已安装 `networkx`、`matplotlib` 的 Python 环境）后，运行 [evidence/verify_vlabench_vlm_scoring.py](evidence/verify_vlabench_vlm_scoring.py)：

```bash
# 1. 仅下载固定提交的 utils.py 与 seq_independent_task.json（自动校验 SHA-256），运行单样本最小复核
uv run --with networkx --with matplotlib python3 evidence/verify_vlabench_vlm_scoring.py

# 2. 对 VLABench/vlm_evaluation_v1.0 全部 4,500 条样本运行完整复核（跳过 LFS 图片以节省流量）
GIT_LFS_SKIP_SMUDGE=1 git clone --depth 1 https://huggingface.co/datasets/VLABench/vlm_evaluation_v1.0 /tmp/vlm_eval_v1
uv run --with networkx --with matplotlib python3 evidence/verify_vlabench_vlm_scoring.py \
    --dataset-git-dir /tmp/vlm_eval_v1
```

## 上游讨论与既有报告

核查 `OpenMOSS/VLABench` 仓库公开记录可见，已有社区用户先后指出 `get_final_score` 第 331 行漏计 `SPR` 与 `PM` 的问题：[Issue #77](https://github.com/OpenMOSS/VLABench/issues/77)（open）、[PR #71](https://github.com/OpenMOSS/VLABench/pull/71)（closed，未合入）与 [PR #96](https://github.com/OpenMOSS/VLABench/pull/96)（open）。截至固定提交 `cf588fe`（2025-11-11），`main` 分支尚未修复该行，上述 Issue/PR 下亦无作者公开回复。

本稿在记录上述上游背景的基础上，补充了两项此前未在仓库讨论中展开的核查：一是对照论文 §9.3 式 (2)–(6) 在 `vlm_evaluation_v1.0` 全量 4,500 条样本上量化了漏计与乱序/错配不变性；二是证明即便按 PR #71/#96 修复第 331 行，论文式 (2)–(4) 自身的纯召回定义仍占总分 90% 权重，使无图无指令的固定常量序列在全部 4,500 条样本上拿到 `90.00 / 100.00`。

## 证据边界、替代解释与待核实事项

- **论文图 5 / 图 16 / 图 17 的实际生成版本未知**：论文未公开 VLM 评测的原始模型输出日志或数值总表，且图 5 中各模型分数均低于 50，因此仅凭公开材料**不能**判定论文图表的原始计算究竟使用了含 80 分截断的 `utils.py` 还是作者内部已补齐权重的版本。若作者公开图 5 所用脚本版本与原始 JSON 输出，可明确该缺陷是否实际影响了论文已发表曲线与模型排序。
- **常量序列测试的性质**：无图无指令常量序列检验的是评分函数本身的抗退化与区分度缺陷，并非指称论文评测的 7 个真实 VLM 采取了刷分策略。真实模型在系统提示词引导下通常输出较短序列，受纯召回公式无惩罚放大的实际幅度需基于原始输出统计才能确定。
- **适用范围**：本核查仅针对 VLABench 的**非交互式 VLM 评测**（§4.3 与 §9.3）。论文中面向 VLA 策略的仿真评测（§4.1）、基于基础模型的工作流评测（§4.2）以及交互式 VLM 仿真评测使用仿真环境计算的 Progress Score，不受 `get_final_score` 影响。
- **出版版本核对限制**：本文核对了 `arXiv:2412.18194v1` 及官方仓库 `docs/pdf/paper.pdf`（两者在 §4.3 与 §9.3 完全一致）；CVF Open Access 站点对命令行抓取返回 HTTP 403，故未能直接核验 ICCV 2025 会议终稿 PDF 是否修订了式 (2)–(6) 或补充了精确率约束。如果会议终稿或作者新提交已更改评分公式，应据此更新本记录。

## 核查范围、附件清单与 AI 参与说明

- **亲自核对过的材料**：`arXiv:2412.18194v1` PDF 与 LaTeX 源码（§4.3、§9.3）、`OpenMOSS/VLABench@cf588fe` 的 `docs/pdf/paper.pdf`、`utils.py`、`vlm.py`、`gpt4.py`、`eval_vlm_en.txt`、`seq_independent_task.json` 与仓库 Issues/PRs，以及 `VLABench/vlm_evaluation_v1.0@b432f0c` 全部 4,500 条 `output/operation_sequence.json`。
- **未进行的实验**：未调用任何闭源或开源 VLM 进行推理，未运行 MuJoCo 仿真，未复现论文图 5 中的各模型具体分数。
- **AI 辅助与利益声明**：本调查由 AI 编程助手（Antigravity / Gemini）辅助检索论文与公开仓库、编写全量验证脚本并起草稿件；提交前由操作者亲自核对全部数据、脚本、输出日志及措辞并确认公开。与 VLABench 作者及所属机构无利益冲突。
- **附件清单**：
  - [`evidence/verify_vlabench_vlm_scoring.py`](evidence/verify_vlabench_vlm_scoring.py)：原创独立复现脚本（按 [MITNC-1.0](../../LICENSE) 授权），运行时自动拉取并校验固定版本上游 `utils.py` 与 `seq_independent_task.json` 的 SHA-256，不含任何上游代码副本或敏感信息。
  - [`evidence/verify_output.txt`](evidence/verify_output.txt)：上述脚本针对固定提交 `cf588fe` 与 `b432f0c` 的完整运行输出（按 [CC BY 4.0](../../DATA-LICENSE.md) 授权），已检查不含本地路径、个人信息或密钥。
