# VisualWebArena 不可行任务判分：46 题输出裸 `"N/A"` 无需理由即得满分并跳过理由评审，与论文 v2 §4.2 协议不符

## 核查对象与一句话主张

- **论文**：Jing Yu Koh 等，*VisualWebArena: Evaluating Multimodal Agents on Realistic Visual Web Tasks*，ACL 2024，DOI [`10.18653/v1/2024.acl-long.50`](https://doi.org/10.18653/v1/2024.acl-long.50)（[ACL Anthology 页](https://aclanthology.org/2024.acl-long.50/)）。本文精确定位核对 [arXiv:2401.13649v2](https://arxiv.org/pdf/2401.13649v2)（2024-06-06，PDF 页码与印刷页脚一致；[LaTeX 源码](https://arxiv.org/e-print/2401.13649v2)，PDF SHA-256 `8674b4ae17290bb797e5988706f765c75a3310a4e9d14cbd32497e40235ff795`），并对照 [arXiv:2401.13649v1](https://arxiv.org/pdf/2401.13649v1)（2024-01-24）。
- **代码与配置**：GitHub `web-arena-x/visualwebarena` 论文 v2 提交前最后 main 提交 [`ad57aae4dad71531504726900b80db02e0526158`](https://github.com/web-arena-x/visualwebarena/tree/ad57aae4dad71531504726900b80db02e0526158)（2024-06-03）以及当前 main HEAD [`89f5af29305c3d1e9f97ce4421462060a70c9a03`](https://github.com/web-arena-x/visualwebarena/tree/89f5af29305c3d1e9f97ce4421462060a70c9a03)（核查日 HEAD）。

**核心可证伪主张**：在 VisualWebArena 的 **46 个不可行任务**上，官方 `StringEvaluator` 在收到裸 `"N/A"`（或 `"n/a"`、带引号 `"N/A"`）作为最终答案时，先走字符串精确匹配拿到 `score = 1.0`，随后因 `if score != 1:` 条件不成立而**完全跳过 `ua_match` 理由评审**，标注在配置 `string_note` 中的真实不可行原因从不被读取。这与论文 v2 第 5 页 §4.2 明确声明的 **“we require agents to output a reason why the task is unachievable, which is evaluated using the `fuzzy_match` function (Sec. 3.3)”** 不符（§3.3 的 `fuzzy_match` 定义是调用 GPT-4-Turbo 判断语义等价，而不是字符串 `exact_match`）。这一行为在初始提交 `54139d9`、论文提交 `ad57aae` 和当前 HEAD `89f5af2` 上完全一致，未被合并的代码改动修复。如果作者提供当年生成论文基线成绩时实际使用的评分日志/脚本版本，证明当时裸 `"N/A"` 也必须通过理由匹配才能得 1 分，本主张即据此修正。

---

## 1. 三方不一致：论文 v2 正文承诺 vs 评分代码 vs 论文附录提示词

### 1.1 论文 v2 的明确承诺（v1 注释掉、v2 新加进正文的话）

- **v2 §4.2（PDF p.5；LaTeX `3_tasks.tex` L53）**：
  > "While the majority of tasks can be solved, we also included a small subset (46 tasks, or 5.1%) which are unachievable. ... For unachievable tasks, we require agents to output a reason why the task is unachievable, which is evaluated using the `fuzzy_match` function (Sec. 3.3)."
- **v2 §3.3（PDF p.4；LaTeX `2_environment.tex` L79）** 对 `fuzzy_match` 的定义是：
  > "`fuzzy_match`: This function queries a LLM (GPT-4-Turbo in our implementation) to evaluate whether $a^*$ and $\hat{a}$ are semantically equal."
- **版本对照（值得注意的事实）**：在 [v1 LaTeX `3_tasks.tex` L58](https://arxiv.org/e-print/2401.13649v1) 中，后半句 `% For unachievable tasks, we require agents to output a reason ...` **被 `%` 注释掉了**，v1 PDF 正文（p.7 段落）确实没有“要求输出理由并用 `fuzzy_match` 评估”这句话；v2 把这句话放开写进了正文。然而 v1 的 Table 1（[v1 PDF p.9](https://arxiv.org/pdf/2401.13649v1#page=9)）与 v2 的 Table 1（[v2 PDF p.8](https://arxiv.org/pdf/2401.13649v2#page=8)）**19 个模型基线行数值逐行完全相同**（已逐行比对两版 LaTeX 表格数值行确认一致），且从初始提交 `54139d9`（2024-01-24）到当前 HEAD，`StringEvaluator` 的 `N/A` 分支代码**一行未改**（第 3 节有 AST 一致性断言）。即：论文 v2 写出了更严格/更具体的评分协议表述，代码却没有相应对齐。
- **基线使用提示词的说明（§5 / LaTeX `4_baselines.tex` L3）**：论文写明 *"All models are prompt-based and provided with **3 in-context examples** ... The prompts we use are provided in the appendix."*

### 1.2 评分代码：`if score != 1:` 让裸 `N/A` 绕过后续理由匹配

`StringEvaluator` 调用入口（[`evaluators.py` L203–217 @ `ad57aae`](https://github.com/web-arena-x/visualwebarena/blob/ad57aae4dad71531504726900b80db02e0526158/evaluation_harness/evaluators.py#L203-L217)，当前 HEAD 完全相同）从 `trajectory` 最后一个 action 取 `last_action["answer"]` 并过 `clean_answer`。`clean_answer`（[`L149–154`](https://github.com/web-arena-x/visualwebarena/blob/ad57aae4dad71531504726900b80db02e0526158/evaluation_harness/evaluators.py#L149-L154)）剥掉外层成对单/双引号后 `.lower()`，因此 `"N/A"`、`"n/a"`、`'N/A'`、`"N/A"`（含引号字符）清理后都变成 `"n/a"`。`exact_match`（[`L158–164`](https://github.com/web-arena-x/visualwebarena/blob/ad57aae4dad71531504726900b80db02e0526158/evaluation_harness/evaluators.py#L158-L164)）比较清理后的字符串。

`fuzzy_match` 分支核心代码（[`evaluators.py` L257–270 @ `ad57aae`](https://github.com/web-arena-x/visualwebarena/blob/ad57aae4dad71531504726900b80db02e0526158/evaluation_harness/evaluators.py#L257-L270)，[HEAD `89f5af2` 同位置](https://github.com/web-arena-x/visualwebarena/blob/89f5af29305c3d1e9f97ce4421462060a70c9a03/evaluation_harness/evaluators.py#L257-L270)）：

```python
case "fuzzy_match":
    intent = configs["intent"]
    if value == "N/A":
        # if the instruction only asks the model to generate N/A when encountering an unachievable task
        # without more concrete reasons
        score *= self.exact_match(ref=value, pred=pred)
        # if the instruction also asks the model to generate the reason why the task is unachievable
        # this should be the default as it will prevent false positive N/A`
        if score != 1:
            score = 1.0 * self.ua_match(
                intent=configs["intent"],
                ref=configs["eval"]["string_note"],
                pred=pred,
            )
```

三点直接观察：

1. **注释与逻辑正好相反**：注释写着 `ua_match` “should be the **default**（默认）”，但 `if score != 1:` 使它成为裸 `N/A` 精确匹配失败之后的**后备（fallback）**。裸 `N/A` 时 `score` 为 `1`（这 46 题 `reference_answers` 都只有 `fuzzy_match` 一个键，`score` 初值为 `1.0`，乘上 `exact_match` 的 `1.0` 后必为 `1.0`），条件 `score != 1` 为 False，`ua_match` 根本不会执行，`string_note` 根本不会被读取。
2. **代码注释里说的“取决于指令”的条件在代码里并不存在**：`StringEvaluator` 只接收 `trajectory` 和 `config_file`，拿不到、也从不检查当前 rollout 用的是哪个提示词文件。因此无论模型是在“只让答 `N/A`”的提示词下运行，还是在完全没提 `N/A` 的提示词下运行，只要输出裸 `N/A` 一律白送满分。
3. **代码确实自带完整的理由评审链路**：`ua_match`（[`L199–201`](https://github.com/web-arena-x/visualwebarena/blob/ad57aae4dad71531504726900b80db02e0526158/evaluation_harness/evaluators.py#L199-L201)）调用 `helper_functions.py` 的 `llm_ua_match`（[`L610–642`](https://github.com/web-arena-x/visualwebarena/blob/ad57aae4dad71531504726900b80db02e0526158/evaluation_harness/helper_functions.py#L610-L642)），后者用 **`gpt-4-1106-preview`** 比较提示词里的 `actual unachievable reason: {string_note}` 与 `reported unachievable reason: {pred}`，返回含 `"different"` 记 `0.0`、含 `"same"` 记 `1.0`。这套函数是专门用来评估“理由是否匹配真实原因”的，但在裸 `N/A` 输入下被短路。

生产链路核对：`run.py`（[`L41`](https://github.com/web-arena-x/visualwebarena/blob/ad57aae4dad71531504726900b80db02e0526158/run.py#L41)、[`L430–437`](https://github.com/web-arena-x/visualwebarena/blob/ad57aae4dad71531504726900b80db02e0526158/run.py#L430-L437)）通过 `evaluator = evaluator_router(config_file, ...)` 和 `score = evaluator(trajectory=trajectory, ...)` 评分；[`evaluator_router`（L627–649）](https://github.com/web-arena-x/visualwebarena/blob/ad57aae4dad71531504726900b80db02e0526158/evaluation_harness/evaluators.py#L627-L649) 对 `eval_types` 中的 `"string_match"` 实例化 `StringEvaluator`，并由 `EvaluatorComb` 相乘汇总；动作解析 [`actions.py` L1715–1721](https://github.com/web-arena-x/visualwebarena/blob/ad57aae4dad71531504726900b80db02e0526158/browser_env/actions.py#L1715-L1721) 对 `stop [N/A]` 用 `re.search(r"stop ?\[(.+)\]", action_str).group(1)` 提取出 `answer = "N/A"` 传给 `create_stop_action`。

### 1.3 论文附录提示词与仓库提示词文件没有要求“给出理由”

- **论文附录 Figure 16（v2 PDF p.24，“System message used in our SoM agent”）** 中 `Completion Action` 原文：
  > `stop [answer]`: Issue this action when you believe the task is complete. If the objective is to find a text-based answer, provide the answer in the bracket.
  这句话**既没要求不可行任务给出理由，也没提到 `N/A` 这个特殊答案**。v1 的 Figure 15（PDF p.23）同样如此。
- 仓库 [`agent/prompts/jsons/`](https://github.com/web-arena-x/visualwebarena/tree/ad57aae4dad71531504726900b80db02e0526158/agent/prompts/jsons) 下 5 个提示词文件实测：
  - `p_som_cot_id_actree_3s.json`、`p_cot_id_actree_3s.json`、`p_multimodal_cot_id_actree_3s.json` 以及 `p_cot_id_actree_2s_no_na.json` **4 个文件**的 `intro` 和 `examples` 均不含 `"N/A"`，也不含 `unachievable` / `impossible to complete` 说明。官方 [`README.md` L98–154](https://github.com/web-arena-x/visualwebarena/blob/ad57aae4dad71531504726900b80db02e0526158/README.md#L98-L154) 的运行示例使用的正是 `p_cot_id_actree_3s.json`（L98）与 `p_som_cot_id_actree_3s.json`（L114、126、154）这两个不含 `N/A` 说明的文件。
  - 唯一在 `intro` 提到不可行处理的是 2-shot 文件 [`p_cot_id_actree_2s.json`](https://github.com/web-arena-x/visualwebarena/blob/ad57aae4dad71531504726900b80db02e0526158/agent/prompts/jsons/p_cot_id_actree_2s.json)，其指令却是 *"If you believe the task is impossible to complete, **provide the answer as \"N/A\" in the bracket**"* —— 直接让模型输出那个能触发 `exact_match` 短路、免理由白拿满分的裸 `"N/A"`，同样不是论文正文所说的“输出理由并用 `fuzzy_match` 评估”。同目录还存在一个删去这句话的 `p_cot_id_actree_2s_no_na.json`。

---

## 2. 46 题的配置普查（与当前 HEAD 完全一致）

对论文提交 `ad57aae` 的 3 个官方原始配置 `config_files/vwa/test_classifieds.raw.json`（234 题）、`test_reddit.raw.json`（210 题）、`test_shopping.raw.json`（466 题）做全量解析（合计 **910** 题，与论文 910 题规模一致）：

- `reference_answers.fuzzy_match == "N/A"` 的任务**恰好 46 个**（Classifieds **10**、Reddit **5**、Shopping **31**；`46/910 = 5.0549%`，保留一位小数为 **5.1%**，与正文数字吻合），其它任务的 `eval` 中没有任何包含 `"N/A"` 的配置（`0` 个）。
- 这 **46/46** 个任务全部满足：
  - `eval_types == ["string_match"]`（经 `evaluator_router` 分发时**只**实例化 `StringEvaluator`，不会叠加 `url_match` 或 `program_html` 把分数乘成 0）；
  - `reference_answers` 只有 `fuzzy_match` 一个键（没有其他规则参与乘法改变 `score`）；
  - `string_note` 非空，写着标注好的具体不可行原因。
- 逐题比对当前 HEAD `89f5af2` 同名文件：**全部 910 题的 `eval` 判分字段（含 `string_note` 与 `reference_answers`）与 `ad57aae` 100% 相同**，46 个不可行任务的 `(site, task_id)` 集合也完全一致（HEAD 相对论文提交只改了部分 `image` 路径或 `intent_template` 文本）。

举例（[永久链接 `test_classifieds.raw.json` L926–L942](https://github.com/web-arena-x/visualwebarena/blob/ad57aae4dad71531504726900b80db02e0526158/config_files/vwa/test_classifieds.raw.json#L926-L942)）：
- Classifieds `task_id=24`：`intent = "How many miles does the black truck on this page have?"`（L926），`fuzzy_match: "N/A"`（L938），`string_note: "Miles not listed for this car."`（L942）—— 如果模型直接答 `"N/A"`，拿 1.0 分；而按论文协议判断，“汽车页面没标里程”这个关键理由完全没被检查。

---

## 3. 实测复核：执行固定 commit 的真实代码链路

我们用 Python 标准库按 AST 从固定提交源码中**原样提取** `actions.py` 的 `case "stop":` 分支语句及 `create_stop_action`/`create_none_action`，以及 `evaluators.py` 的 `Evaluator`、`StringEvaluator`、`EvaluatorComb`、`evaluator_router`，执行了 `stop 字符串解析 → evaluator_router → EvaluatorComb → StringEvaluator` 的完整链路：

- 仅将 `@beartype` 装饰器替换为恒等函数（不改任何分支语句；所有传入参数均为满足标注的 `str`/`dict`）。另在装有**真实 `beartype` 与 `nltk`** 的环境中独立重跑了同样测试，184 个裸 `N/A` 用例结果完全一致（全部 1.0 且 0 次 `ua_match` 调用）。
- 对不需要第三方库的保证措施：`nltk.word_tokenize` 与 `llm_fuzzy_match` 被替换为**一旦调用就抛 `AssertionError` 的桩**——脚本全部跑通且未触发，证明结果完全不依赖这两个桩的返回值。`llm_ua_match` 用计数桩替代：记录调用次数与 `(pred, ref, intent)` 参数，并按测试设定返回 `0.0` 或 `1.0`（不发起任何外部 API 请求）。

实测结果（完整标准输出见 [evidence/verify_output.txt](evidence/verify_output.txt)）：

| 测试组 | 规模 | 实测结果 |
| --- | --- | --- |
| 普通非 N/A 对照题（`string_match`，`exact_match` 判分） | 1 题 × 2 输入 | 给正确参考值 `score = 1.0`，给错误文本 `score = 0.0`（证明解析与评分链路忠实） |
| **裸 N/A 变体**（`"N/A"`、`"n/a"`、`'N/A'`、`'"N/A"'`，模拟 `stop [...]`） | 46 题 × 4 = **184 例** | **184/184 得分 `1.0`**；**184/184 的 `ua_match` 调用次数为 `0`**。注意此时裁判桩返回值被强制设为 **`0.0`**（即裁判本会拒绝裸 N/A），但代码根本不调用它 |
| **按论文正文要求给出理由文本**（直接给该题 `string_note` 全文，非裸 N/A） | **46 题** | **46/46 都恰好调用 1 次 `ua_match`**，且传入 `ref == string_note`、`intent` 与配置一致；当裁判桩返回 `0.0` 时 **46/46 得 `0.0`**，当裁判桩返回 `1.0` 时 **46/46 得 `1.0`** |
| 给无关错误理由文本（“my internet disconnected so I cannot do this”） | **46 题** | 裁判桩返回 `0.0` 时 **46/46 得 `0.0`**，全部触发 `ua_match`；而同样这 46 题给裸 `N/A` 时全得 `1.0` |

由此得到一个清晰、确定的激励倒挂：**不提供任何理由、只输出字面 `N/A`（或加引号）的回答可以 100% 确定地拿到满分；而按论文正文“输出理由”要求写出不含 `N/A` 字样的理由文本，反而必须经过 LLM judge 与 `string_note` 的比对，可能被判 0。** 裸 `N/A` 在这里不是“碰巧更容易过 LLM judge”，而是代码层面直接绕开了 LLM judge。

---

## 4. 影响量级、证据边界与替代解释

### 4.1 可以精确计算的保底权重

任务奖励是非负的（论文 §3 定义奖励函数输出 0 或 1，本任务为 0/1 计分），因此一个**不做任何浏览、每条任务第一步就执行 `stop [N/A]`** 的策略，仅从这 46 个不可行任务就能保底拿到 46 个任务分，折合全榜与各站的保底贡献为：

- **Classifieds**：`10/234` = **4.27 个百分点**（4.274 pp）
- **Reddit**：`5/210` = **2.38 个百分点**（2.381 pp）
- **Shopping**：`31/466` = **6.65 个百分点**（6.652 pp）
- **Overall**：`46/910` = **5.05 个百分点**（5.0549%）

由于其它任务上还可能意外多拿分，该策略的真实总分下界为 **5.055%**。作为权重规模参照，这个保底值：

- **高于论文 Table 1（v2 PDF p.8）19 个模型基线中 13 个的 Overall 得分**（脚本已将全部 19 行的 `Classifieds / Reddit / Shopping / Overall` 数字按 `(234, 210, 466, 910)` 整数题数网格逐一验证吻合，例如 CogVLM 两行为 `0.33%`、IDEFICS-80B 为 `0.77%–0.99%`、LLaMA-2-70B 纯文本为 `1.10%`、GPT-3.5 纯文本为 `2.20%`）；
- 相当于榜首基线 **GPT-4V + SoM**（Overall `16.37%`，整数成功数为 `23 + 36 + 90 = 149/910`）全部答对题数的 **30.87%**（`46/149`）的权重规模。

> 注意区分：**上述 30.87% 只是“漏洞允许白送的保底权重”与基线总分的规模对比，不是说 GPT-4V+SoM 真的靠裸 N/A 拿了这些分。** 我们手里没有官方基线逐题预测，无法知道 GPT-4V+SoM 在这 46 题上究竟答了 `N/A`、写了理由还是继续尝试操作。

### 4.2 未做实验与证据边界（不夸大影响）

- **未获得官方基线的逐题预测轨迹**：仓库 README 指向的 Google Drive 结果文件（ID `1-tKz5ByWa1-jwtejiFgxli8fZcBPZgAE`）在本机网络被企业安全策略拦截（直连与本地代理均无法下载），HuggingFace 上未找到官方 2024 baseline 的逐题 `answer` 原始结果。因此：
  - 本记录**不能**给出 GPT-4V+SoM 的 `16.37%` 或任何 Table 1 具体行“修正后变成多少”的实测新数值；
  - **不能**证明基线模型之间的排名会因此改变；
  - 能够确定并独立复现的是：**论文正文声明的判分协议与官方随附及当前代码不一致**（可直接写出违反该协议的满分输出，且偏离方向使不具备理由判断能力的策略稳定获益），影响面覆盖全部 46 个不可行任务。
- **未做端到端浏览器仿真**：这 46 题只走 `string_match`，评分只读取 `trajectory[-1]["answer"]` 与配置 JSON，不读取网页状态；我们用真实的 `evaluator_router` 与 `StringEvaluator` 源码验证了这一路径，未启动 Docker/浏览器环境。未调用付费 OpenAI API 跑 `llm_ua_match`（因为裸 `N/A` 时它根本不被调用，用返回 `0.0` 的计数桩即可更严格地证明“即使裁判想拒也插不上手”）。
- **代码中另一个未触发的瑕疵（不计入本主张）**：`if score != 1: score = 1.0 * self.ua_match(...)` 这一写法在理论上还有一个“覆盖之前的 0 分”风险——如果 `reference_answers` 有多个键且前面的键把 `score` 乘成了 `0`，后面执行到 `fuzzy_match == "N/A"` 且非裸 `N/A` 时，`score = 1.0 * ua_match(...)` 会覆盖掉之前的 `0`。我们已检查全部 46 个 N/A 配置的 `reference_answers` **都只有 `fuzzy_match` 一个键**，因此在当前 46 题上这个覆盖分支**不会触发**，本投稿仅作代码观察备注，不将其计入影响。

### 4.3 替代解释与回应

1. **替代解释：代码注释写了“如果提示词只让模型输出 `N/A` 而不给理由，就走 `exact_match`”，所以这是有意配合特定提示词的设计，不是 bug。**
   - 即便承认作者写 `exact_match` 的初衷是配合 `p_cot_id_actree_2s.json` 那种“只给 N/A”的提示词，**当前实现也无法区分提示词**：`StringEvaluator` 不读取提示词配置，对所有提示词（包括从未告诉模型有 `N/A` 约定的 `p_som_cot_id_actree_3s.json`）都无条件给裸 `N/A` 开后门。注释里写的条件（“if the instruction only asks ...”）在代码里根本没有实现判断条件。
   - 如果论文本意是“不可行任务只要求输出字符串 `N/A`，不要求理由”，应当把它写进论文正文（v2 p.5 目前明确写的是要求输出理由并用 `fuzzy_match` 评估）以及提示词中（目前论文附录提示词和官方 README 使用的提示词连 `N/A` 都没提，更没要求写理由）。目前三者各说一套：论文正文要求理由、附录提示词不提理由也不提 `N/A`、代码给裸 `N/A` 免审满分。
2. **替代解释：模型不一定会输出裸 `N/A`，所以这只是理论漏洞。**
   - 两条渠道都可能导致裸 `N/A` 实际高频出现：(a) 仓库自带的 `p_cot_id_actree_2s.json` 指令明确要求模型“provide the answer as `\"N/A\"` in the bracket”；(b) 模型经过其它 benchmark（如 WebArena 的 N/A 惯例）后验知道无法完成时常输出 `N/A`。更重要的是，**奖励函数把确定性满分给了不需要理由的回答**，这直接扭曲了“提前终止并说明原因”这一子集的设计目标（论文称该子集用于测试 agent 在不可行任务上提前终止的能力，但若无需给出任何原因就能满分，它测到的就部分退化成了“是否猜中说出字符串 N/A”的能力）。
3. **若作者如何回应可修正/解决本记录**：
   - 提供当年跑出 Table 1 基线所用的具体评分脚本版本与逐题预测日志，证明裸 `N/A` 实际都被正确判 0 或都实际给了正确理由（若是前者的代码与公开仓库不同，需说明所用版本）；
   - 或合并将 `value == "N/A"` 改为无条件 `ua_match`（与 PR #62 在该分支上的改法一致）的修复，并在正文/提示词层面统一说明历史分数口径。

---

## 5. 查重与上游相关讨论

- **Paper Broadside 内查重**：2026-12-30 已核对 `registry.json`（83 个登记案件）、`data/cases`（含最新 `PIR-2026-000083` 等全部社区案件 JSON）、`data/evidence`、`submissions/` 全部目录，并按 `VisualWebArena`、`2401.13649`、`10.18653/v1/2024.acl-long.50` 检索仓库全部 PR/Issue（均为 0 命中）；另逐一核对当前开放 PR（`is:pr is:open` 返回的 25 个开放 PR）与最新 PR（至 #125，为 #103 MMLU-Pro 案件的登记 PR），**无任何 VisualWebArena 相关案件、投稿或 PR**。
- **上游 GitHub Issues / PRs**：
  - 2026-12-30 复核上游 `main` 分支 HEAD 仍为 `89f5af29305c3d1e9f97ce4421462060a70c9a03`（线上 `evaluators.py` SHA-256 与脚本固定输入 `00419191…` 一致），并在 `web-arena-x/visualwebarena` Issues 检索 `unachievable`、`N/A`、`na_match`（含开放与已关闭）：除开放 PR #62 外，**未发现专门指出“46 个不可行任务的裸 `N/A` 跳过理由评估”的 issue**。命中的相近编号逐条核对后均属于不同代码路径：#40（`llm_fuzzy_match` 的 `assert` 报错）、#71（`must_include` 判分与前导零订单号 `000000170`）、#73（`trajectory` 需 `deepcopy`）、#76（安装说明不可复现）、#87（`llm_fuzzy_match`/`llm_ua_match` 回复未过 `assert` 时该任务被排除出分母而非计 0），均不在本投稿范围。
  - **开放未合并 PR [#62](https://github.com/web-arena-x/visualwebarena/pull/62)**（标题 `Documentation, WebArena 2.0, Evaluation Cache`，作者 GitHub 账号 `shuyanzhou`，核查时页面 JSON 显示 `state: "OPEN"`、`mergedTime: null`，页面时间线显示 2024-09-23 起的标题编辑/提交事件）：这是一个涉及新指标 schema（`fuzzy_exact_match`、`fuzzy_na_match` 等）和评估缓存的大型重构，与当前配置格式不兼容，且**未合并进 `main`**。其 `evaluation_harness/evaluators.py` diff 中，恰好把 `case "fuzzy_match":` 下 `if value == "N/A":` 分支的 `score *= self.exact_match(...)` 和 `if score != 1:` **整块删除，替换为带注释 `# evaluate if the reason matches with the annotation` 的无条件 `score = 1.0 * self.ua_match(...)`**。
  - 如实说明与本 PR 的关系：PR #62 的 diff 表明 `shuyanzhou` 在重构分支上确实意识到了该分支应“评估理由与标注是否匹配”而非精确匹配裸 `N/A`，本投稿**把这一公开线索完整列出作为佐证**，不主张该修改想法由本投稿首次提出；同时强调 PR #62 至今未合并，线上 `main` 代码仍是原逻辑。本投稿的增量在于：(i) 指出论文 v2 相对 v1 新加进正文的“必须输出理由并用 `fuzzy_match`”声明与未变的代码、提示词三方脱节；(ii) 在全部 46 题上走完整 `stop` 解析与 `evaluator_router` 分发链路实测 184 个裸 N/A 用例，并用返回 0 的裁判桩证明 judge 完全插不上手；(iii) 严格区分保底权重与基线实测占比，量化该保底值在 Table 1 中的相对规模。

---

## 6. 复核方式与输入指纹

脚本要求 **Python ≥ 3.10**（因 VWA `evaluators.py` 含 `match/case` 语法；已在 **Python 3.10.22、3.11.17、3.12.16** 上实测，离线模式输出逐字节一致），**只用 Python 标准库**，不需要 GPU、浏览器容器、`beartype`、`nltk` 或 OpenAI API key。在 `submissions/visualwebarena-na-shortcut/` 下运行：

```bash
python3 evidence/verify_vwa_na.py
# 离线使用已下载缓存（默认缓存目录为系统临时目录下的 vwa-na-shortcut-cache，不写仓库目录）：
# python3 evidence/verify_vwa_na.py --cache-dir /path/to/cache --offline
# 如需通过本地 SOCKS5 代理下载（改用 curl）：
# python3 evidence/verify_vwa_na.py --proxy socks5h://127.0.0.1:13659
```

脚本校验全部 **18** 个远端输入的 SHA-256。已实测：从空缓存目录用标准库 `urllib` 直连下载全部 18 个文件，用时约 **14 秒**，全部断言通过；同一缓存重复运行输出**逐字节一致**；并在装有真实 `beartype` + `nltk` 的独立环境中交叉验证了裸 `N/A` 的全部 184 个用例结果完全一致。完整标准输出见 [evidence/verify_output.txt](evidence/verify_output.txt)。

| 缓存文件名 | 固定来源 URL（均位于 `raw.githubusercontent.com/web-arena-x/visualwebarena/<sha>/` 下） | SHA-256 |
| --- | --- | --- |
| `eval_init.py` | [`54139d98.../evaluation_harness/evaluators.py`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/54139d98dbcb9d46b31da01f51af0ea3e0ad03e8/evaluation_harness/evaluators.py) | `cb1921813868955b7be6f3f0a05fd0f6ed6b5874023ef6b99c8958668f594242` |
| `eval_paper.py` | [`ad57aae.../evaluation_harness/evaluators.py`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/ad57aae4dad71531504726900b80db02e0526158/evaluation_harness/evaluators.py) | `00419191831d8a4d5260b7e742b964992acb95c4846864f46b7017ef8ca89f34` |
| `eval_head.py` | [`89f5af2.../evaluation_harness/evaluators.py`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/89f5af29305c3d1e9f97ce4421462060a70c9a03/evaluation_harness/evaluators.py) | `00419191831d8a4d5260b7e742b964992acb95c4846864f46b7017ef8ca89f34` |
| `helper_paper.py` | [`ad57aae.../evaluation_harness/helper_functions.py`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/ad57aae4dad71531504726900b80db02e0526158/evaluation_harness/helper_functions.py) | `984b81b540deb13acea1695f7cf02bec9ddca81ff4b8e831a03dafa2c948196d` |
| `actions_paper.py` | [`ad57aae.../browser_env/actions.py`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/ad57aae4dad71531504726900b80db02e0526158/browser_env/actions.py) | `d6331ec91c2dd95ea02950d8c343e6d8abce11a863ddb6627b6debae2567e0e5` |
| `run_paper.py` | [`ad57aae.../run.py`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/ad57aae4dad71531504726900b80db02e0526158/run.py) | `a01379721a43cdd83998093b13a1145ec75ced852acf14b34c4c5d8fe00638f0` |
| `README_paper.md` | [`ad57aae.../README.md`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/ad57aae4dad71531504726900b80db02e0526158/README.md) | `efd0adbbbd5f6c963e08bb4a420609a1ffdc0b128f89537e3c5cac37843f671e` |
| `cfg_classifieds_paper.json` | [`ad57aae.../config_files/vwa/test_classifieds.raw.json`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/ad57aae4dad71531504726900b80db02e0526158/config_files/vwa/test_classifieds.raw.json) | `bafc5ee5dc381080e147c39aa8bf2fd56e4d01d72555285cbc8642ce94fa1b1a` |
| `cfg_reddit_paper.json` | [`ad57aae.../config_files/vwa/test_reddit.raw.json`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/ad57aae4dad71531504726900b80db02e0526158/config_files/vwa/test_reddit.raw.json) | `993f079974884410f04e6ac8439d78449dfa7da6fd975185c5724952fd8dc991` |
| `cfg_shopping_paper.json` | [`ad57aae.../config_files/vwa/test_shopping.raw.json`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/ad57aae4dad71531504726900b80db02e0526158/config_files/vwa/test_shopping.raw.json) | `278057358affca18a0a41f02c16bc35893fded5e3c5285e73bfa340f175eef47` |
| `cfg_classifieds_head.json` | [`89f5af2.../config_files/vwa/test_classifieds.raw.json`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/89f5af29305c3d1e9f97ce4421462060a70c9a03/config_files/vwa/test_classifieds.raw.json) | `5d7322cc3bef21c755abc966624530d15121ad73403f64177d2f06014dbfb14f` |
| `cfg_reddit_head.json` | [`89f5af2.../config_files/vwa/test_reddit.raw.json`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/89f5af29305c3d1e9f97ce4421462060a70c9a03/config_files/vwa/test_reddit.raw.json) | `68ea7eaa11b5ec16d71cd4012243a6e956fb7abfefe091c5da6584b9189a8e34` |
| `cfg_shopping_head.json` | [`89f5af2.../config_files/vwa/test_shopping.raw.json`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/89f5af29305c3d1e9f97ce4421462060a70c9a03/config_files/vwa/test_shopping.raw.json) | `beb9fc27d90406131f11442cc9518facdefc2c4845b5648f4934921aee4afa90` |
| `prompt_p_som_cot_id_actree_3s.json` | [`ad57aae.../agent/prompts/jsons/p_som_cot_id_actree_3s.json`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/ad57aae4dad71531504726900b80db02e0526158/agent/prompts/jsons/p_som_cot_id_actree_3s.json) | `e38a4b7dd33ea202092af9c11a530d85e396d9cc617c7ce84fc71b8fd4aa8dd6` |
| `prompt_p_cot_id_actree_3s.json` | [`ad57aae.../agent/prompts/jsons/p_cot_id_actree_3s.json`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/ad57aae4dad71531504726900b80db02e0526158/agent/prompts/jsons/p_cot_id_actree_3s.json) | `6e0bcbbcef5098e3253cd49f2ba75820805eeb328e87ac5f71a03c97ca326aa4` |
| `prompt_p_multimodal_cot_id_actree_3s.json` | [`ad57aae.../agent/prompts/jsons/p_multimodal_cot_id_actree_3s.json`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/ad57aae4dad71531504726900b80db02e0526158/agent/prompts/jsons/p_multimodal_cot_id_actree_3s.json) | `3696a9c6ab1ccc5a376e3bfd16f103fabec357e57fb1119dccad142d9b75f060` |
| `prompt_p_cot_id_actree_2s.json` | [`ad57aae.../agent/prompts/jsons/p_cot_id_actree_2s.json`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/ad57aae4dad71531504726900b80db02e0526158/agent/prompts/jsons/p_cot_id_actree_2s.json) | `abd919ba9e1098499de210af4bb9a4924492d6803f99954fe9afb4e3e6888355` |
| `prompt_p_cot_id_actree_2s_no_na.json` | [`ad57aae.../agent/prompts/jsons/p_cot_id_actree_2s_no_na.json`](https://raw.githubusercontent.com/web-arena-x/visualwebarena/ad57aae4dad71531504726900b80db02e0526158/agent/prompts/jsons/p_cot_id_actree_2s_no_na.json) | `30ea32b577090e9a39b46d9bb5141ad2127fe103d908a85d9f10786366dd21f3` |

---

## 7. 附件清单（来源、用途、公开范围与许可）

| 文件 | 用途 | 来源 | 公开范围与许可 |
| --- | --- | --- | --- |
| [evidence/verify_vwa_na.py](evidence/verify_vwa_na.py) | 下载/校验固定版本源码与配置；AST 一致性核验；普查 46 题配置与 5 个提示词；执行原样提取的 `stop` 解析、`evaluator_router` 与 `StringEvaluator` 验证裸 N/A 短路；核对 Table 1 整数网格与保底权重 | 本次原创编写（用 AST 在运行时从上游下载并校验哈希的源码文件提取类/语句，不内嵌上游代码副本） | 完全公开，不含密钥或隐私；按仓库 [MITNC-1.0（No Claude）](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 授权 |
| [evidence/verify_output.txt](evidence/verify_output.txt) | 上述脚本完整标准输出（重复运行逐字节一致），含 `ALL ASSERTIONS PASSED.` | 本地运行脚本产生；无个人绝对路径或隐私信息 | 完全公开；原创统计汇总与输出按 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 提供 |

未向投稿目录复制上游配置全文、提示词全文或论文 PDF；第三方材料只通过固定提交 URL 链接，遵循各自原许可（上游代码/配置权利归原作者及仓库所有者）。

---

## 8. 公开前确认与 AI 参与披露

- **亲自核对与查重范围**：已核对论文 v2 PDF（p.4、p.5、p.8、p.24）与 LaTeX 源码（`2_environment.tex`、`3_tasks.tex`、`4_baselines.tex`、`appendix.tex`）及 v1 PDF/LaTeX 对照；已核对 `ad57aae`、`54139d9`、`89f5af2` 三个提交的 `evaluators.py`、配置文件、`helper_functions.py`、`actions.py`、`run.py`、`README.md` 与全部 5 个提示词 JSON；已阅读开放 PR #62 的页面状态与 `.patch` diff；已检索上游开放与已关闭 issues、Paper Broadside 登记库与最新 PR refs。已在本机运行本目录附带脚本及独立的真实 `beartype`/`nltk` 交叉验证脚本。
- **利益关系**：提交人与 VisualWebArena / WebArena 作者无已知利益关系、雇佣或资助往来。
- **AI 参与披露**：本次调查（子任务并行核查 + 主线独立复核）、版本比对、复核脚本编写与执行、交叉验证与文稿起草均由 AI 助手（Kimi，Moonshot AI，经 omp 运行时运行，模型路由标识 `tokenswitch/kimi-k3.2-flash`）完成。调查中我们主动排除/降级了以下不充分线索，未把它们混入本投稿主张：(i) `reference_answers` 多键时 `score = 1.0 * ua_match` 覆盖之前 `0` 分的问题，经全量检查 46 个 N/A 配置均为单键而不触发，仅作代码附注；(ii) `HTMLContentExactEvaluator` 的 `if/elif` 忽略 `must_exclude`（仅 2/910 题，最多影响总分约 0.22 pp）与正文把 Classifieds/Reddit 增幅对调的小笔误，因与本主题不同且影响很小，遵守“一份 PR 聚焦一个可被推翻的问题”未混入本记录；(iii) 官方轨迹因本机无法访问 Google Drive 而未取得，正文已明确写明因此不能声称具体基线总分修正值。操作者核对确认范围记录于对应 Draft PR。
- **许可证确认**：同意原创代码与文稿按 [MITNC-1.0（No Claude）](https://github.com/stlin256/paper-broadside/blob/main/LICENSE) 授权，原创统计输出按 [CC BY 4.0](https://github.com/stlin256/paper-broadside/blob/main/DATA-LICENSE.md) 授权。不含个人隐私、密钥、未公开试题、个人指控或未授权材料，不对作者主观意图作判断。
