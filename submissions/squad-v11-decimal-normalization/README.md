# 新主张 · SQuAD v1.1（arXiv 1606.05250）官方评测脚本归一化口径

## 一句话标题

SQuAD v1.1 官方评分脚本删去小数点，99.4 与 994 被判同一答案

## 一分钟读懂

做阅读理解的 AI 常靠 SQuAD 数据集打分：系统给出答案，与标准答案比对。官方评分脚本先把答案中的标点全部删掉再比对，本意是宽容写法差异。实测发现：标准答案是 99.4 时，系统若答 994，脚本删去小数点后两边都变成 994，判完全正确。复算全部题目：标准答案为纯小数的共 14 题，即使全被翻转为满分，总分最多移动 0.132 个百分点。当年系统只能从原文截取片段作答，输出不了 994，历史分数不受影响。这是「删标点减少漏判」设计的副作用，不是评分错误。

## 原说法

SQuAD v1.1 官方评测脚本用 exact match 与 F1 给答案打分。比对前先归一化：转小写、删标点、去冠词、合并空白，脚本注释写明「Lower text and remove punctuation, articles and extra whitespace」。论文（EMNLP 2016）与官方排行榜均以该脚本分数为准。

## 动手核对

打开官方脚本第 19–21 行：remove_punc 用 string.punctuation 删除全部 ASCII 标点，小数点正在其中。亲手算一步：把标准答案 99.4 和预测答案 994 分别按该函数处理，两边都得到 994，exact match 判 True。运行附件 verify_eval_v11.py 可复现四组对照：994 得满分、99.5 得零分。

## 核对结果

实测官方 evaluate()：标准答案 99.4、预测 994（去点数字串），exact match 与 F1 均为 100；预测 99.5 则为 0。复算全部开发集：纯小数标准答案共 14 题，含数字标点的答案家族共 28 题。实测多答案取最高分机制：gold 含 99.4 时 994 仍满分。均为实跑输出，见 verify_output.txt。

## 证据边界

更可能的解释是：删标点为减少漏判（句尾句点、千分位逗号都靠它），全库 1,517 题存在良性归一化碰撞，99.4 是窄带代价而非设计错误。当年系统从原文截取答案，输出不了 994，历史分数未受影响；风险只在生成式评测复用该脚本时存在，已有公开记录在他处实例化。未重跑模型，论文分数变化未知；超出这些证据的定性均不成立。

## 来源定位

https://github.com/allenai/bi-att-flow/blob/49004549e9a88b78c359b31481afa7792dbb3f4a/squad/evaluate-v1.1.py 固定提交，19–21 行 remove_punc、42–51 行 EM 与 max。数据 https://rajpurkar.github.io/SQuAD-explorer/dataset/dev-v1.1.json，version 1.1。论文 https://arxiv.org/abs/1606.05250v3。同类 https://github.com/xzx34/RewardAudit findings.md D1（2026-11）。社区 https://zenodo.org/records/14880124。

## 调查记录

### 固定版本与哈希

| 项目 | 固定值 |
| --- | --- |
| 评测脚本 | allenai/bi-att-flow master `squad/evaluate-v1.1.py`，commit `49004549e9a88b78c359b31481afa7792dbb3f4a`（2018-01-25），3,419 字节，SHA-256 `f5a673dbbd173e29e9ea38f1b2091d883583b77b3a4c17144b223fb0f2f9bd09` |
| 数据集 | `https://rajpurkar.github.io/SQuAD-explorer/dataset/dev-v1.1.json`，4,854,279 字节，SHA-256 `95aa6a52d5d6a735563366753ca50492a658031da74f301ac5238b03966972c9`，`version` 字段 `1.1` |
| 论文 | arXiv 1606.05250（最新 v3），EMNLP 2016，DOI 10.18653/v1/D16-1264 |
| 访问与核查日期 | 2027-01-02 |

### 机制推导与代码路径

`normalize_answer`（第 11–26 行）依次执行 `lower → remove_punc → remove_articles → white_space_fix`。其中 `remove_punc`（第 19–21 行）用 `set(string.punctuation)` 删除全部 32 个 ASCII 标点，`.` 在其中，故 `99.4` 归一化为 `994`。`exact_match_score`（第 42–43 行）比较归一化后字符串是否相等；`f1_score`（第 29–39 行）基于归一化后的词集合；`metric_max_over_ground_truths`（第 46–51 行）对多个标准答案取最大值。

### 四组对照（实测，真实题目迷你数据集）

| 情形 | gold | prediction | exact_match | f1 |
| --- | --- | --- | --- | --- |
| A 千分位等价 | `3,837`（题 56d6f2960d65d21400198288） | `3837` | 100.0 | 100.0 |
| B 数值改变 | `99.4`（题 56bf6b303aeaaa14008c960c） | `994` | 100.0 | 100.0 |
| C 对照 | `99.4` | `99.5` | 0.0 | 0.0 |
| D 原答案 | `99.4` | `99.4` | 100.0 | 100.0 |

max 逻辑实测：gold 为 `["100","99.4","95"]`、prediction 为 `994` 时 EM 判 True（F1 为 1.0）——任一 gold 归一化后命中即满分。独立重写的归一化/EM/F1（仅标准库）与官方函数在 8 个探针与 5 个输入对上全部一致。

### 全量统计（复算，非抽样，遍历官方 dev-v1.1.json）

- 文章 48、段落 2,067、问题 10,570、答案 34,726。
- 含任一 ASCII 标点的答案 6,119 条（涉 2,666 题），互斥三分：纯小数 62 条（涉 28 题）、纯千分位 304 条（涉 121 题）、其他 5,753 条（62+304+5,753=6,119 自洽）。
- 经证伪收紧：28 题中仅 14 题全部 gold 为纯小数（或同值尾点形态），另 14 题混有 `7.8%`、`265.7 nautical miles` 等 gold，命中同时归因于 `%`/单位词删除。严格小数点归因上限 14/10,570 = 0.132 个百分点；28 题/0.265 个百分点为家族理论上限。
- 影响上限按题计 EM：0.132 个百分点（纯小数子集），复算脚本 evidence/audit_squad_v11.py，统计 evidence/stats_v11.json。

### 反证与替代解释（按强度排序，均已核验）

1. 抽取式不可达性（最强，新证据）：28 题中去点数字串出现在 context 的仅 1 题且为长数内部子串，v1.1 时代 span 抽取系统无法触发 B 情形，历史实际影响为 0。
2. 同类缺陷已公开记录：RewardAudit（2026-11）在 LongBench/MuSiQue 派生脚本记录「200.6≡2006」「196.4≡1964」；squad-normalize-hazards 披露同一归一化器三类其他危害。本案为源头脚本与官方 dev 集的首次全量量化，非现象首现。
3. 归一化碰撞是普遍设计：全库 1,517 题（14.4%）存在同题 gold 归一化碰撞（含 188 题数字类；口径为每题去重 gold 集合与归一化后去重集合基数之差，已写入 audit_squad_v11.py 可复算），多为尾句点、冠词等良性情形。
4. 千分位 304 条全部数值等价（`3,837`→`3837`），为合理归一化。
5. dev 集含 3 条 `99.4.` 型带尾随句点答案，删句点确有必要。
6. 跨版本沿用：SQuAD v2.0 `evaluate.py` 与 HuggingFace `evaluate` 的 squad 指标，`remove_punc` 均用 `string.punctuation`（v2.0 改 `re.UNICODE`，非逐字相同），6 个探针语义行为一致。
7. 社区方向（Zenodo 14880124）：主张加强归一化减少假阴性，本案是反方向的少数派证据。

### 附带发现（数据标注噪声，与脚本缺陷分开记录）

- 题 `57338007d058e614000b5bdc` 问天主教徒百分比，gold 含 `35.7`（实为犹太人百分比，正确值应为另一 gold `56.2%`）。
- 题 `573403394776f419006616dd` gold `3,60` 为 `3,600` 的截断笔误（context 为 "3,600 Frenchmen"）。

### 未做项与局限

- 未重跑任何模型，未估计任何论文分数的实际变化；v1.1 时代抽取式系统经可达性检验无法触发本情形。
- 未找到可核验的公开生成式模型逐题预测文件，证据等级维持 E2，未推进 E3。
- 统计口径为官方 dev 集；train 集未在本次核查范围。

### AI 参与披露

本次核查主要工作由 Kimi-K3 模型的 WorkBuddy agent 完成（规则、查重、数据、代码、证伪、评估、汇总七个角色，其中数据、代码、证伪为相互独立并行的复核流程，汇总角色复跑交叉核验）；人类操作者提供运行环境与授权（token），未参与实质内容生产。投稿人已亲自核对当前版本并同意公开（确认记录见本 PR 正文「投稿人本人确认记录」）。

### 附件

| 附件 | 来源 | 用途 | 许可 |
| --- | --- | --- | --- |
| `evidence/audit_squad_v11.py` | 本次原创 | 全量统计复算 | MITNC-1.0 |
| `evidence/verify_eval_v11.py` | 本次原创 | 四组对照与探针复跑 | MITNC-1.0 |
| `evidence/stats_v11.json` | 本次原创（派生自 SQuAD dev-v1.1） | 统计结果与涉题清单（仅含 id 与答案文本） | CC BY 4.0；派生内容遵守 CC BY-SA 4.0 |
| `evidence/verify_output.txt` | 本次原创 | 实跑输出存档 | CC BY 4.0 |
| `evidence/share-card.txt` | 本次原创 | 证据卡分享文案 | CC BY 4.0 |
| `evidence/LICENSE-NOTES.md` | 本次原创 | 附件清单与许可说明 | CC BY 4.0 |

## 证据摘抄

### 原文 · 代码
来源 https://github.com/allenai/bi-att-flow/blob/49004549e9a88b78c359b31481afa7792dbb3f4a/squad/evaluate-v1.1.py
定位 commit 49004549 第 19–21 行
批注 删除集合含小数点，归一化后 99.4 与 994 相同。
~~~
def remove_punc(text):
    exclude = ⟦set(string.punctuation)⟧
    return ''.join(ch for ch in text if ch not in exclude)
~~~

### 原文 · 数据
来源 https://rajpurkar.github.io/SQuAD-explorer/dataset/dev-v1.1.json
定位 version 1.1，题 56bf6b303aeaaa14008c960c 的 answers
批注 标准答案含带尾随句点的 99.4.，说明删句点为设计所需；同题 99.4 归一化为 994。
~~~
⟦"text": "99.4", "text": "99.4", "text": "99.4."⟧
~~~
