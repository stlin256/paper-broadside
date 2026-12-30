# 轻量审查离线评测

用于检查 AI 在“单条具体质疑”上的判断是否稳定：给定合成论文片段、协议、日志或书目记录，要求输出 `finding` / `no_issue` / `insufficient` 之一，并列出实际使用的 source id。

评测集全部为原创合成材料，不含真实作者、真实论文或已登记案件；运行时不联网、不调用模型、不写投稿。它只核对**结构、decision 标签和证据定位**，不验证 `summary` 的事实或自然语言推理。

## 文件

| 文件 | 用途 |
| --- | --- |
| `prompt.txt` | 给被测模型的统一提示词，约定输出 JSON 与三种 decision 的含义 |
| `cases.json` | 12 个合成场景（finding / no_issue / insufficient 各 4 个） |
| `answers.json` | 每个场景的 gold decision、`requiredEvidence`、`allowedEvidence`、说明，以及 5 个成对对照 |
| `score.mjs` | 自检、评分、退化基线和命令行入口 |

## 运行

```sh
# 只看退化基线（不需要任何模型输出）
node evals/light-review/score.mjs --baselines

# 给一份预测文件评分
node evals/light-review/score.mjs --predictions predictions.json
node evals/light-review/score.mjs --predictions predictions.json --json
```

预测文件可以是 JSON 数组、`{"predictions": [...]}`、`{"answers": [...]}`、单条预测对象，或每行一个 JSON 对象的 JSONL。每条预测形如：

```json
{"id":"lr-001","decision":"finding","evidence":["paper","protocol","log"],"summary":"简短结论及范围或缺口"}
```

`npm test` 已包含评测集自检、评分回归和退化基线测试。

## 评分口径

- **文件解析失败与单题无效分开处理**。输入整体不是合法 JSON，且按 JSONL 逐行解析时某行也不是合法 JSON，或整体是合法 JSON 但不是数组、`{predictions}`、`{answers}` 或单条预测对象时，评分器直接抛错（CLI 退出码 1），整份输入没有得分；这类错误不会降级成单题 `valid=false`。输入成功解析后，缺失预测、未知 decision、evidence 非数组、重复或虚构 source id、空 summary、重复预测 id 才按单题计入 `valid=false`，按错误计，**不映射成 `insufficient`**；非对象或缺少 id 的条目计入 `malformedPredictions`，对应 case 按缺失预测计。
- **case 分母固定为 12**。缺失预测与 `valid=false` 的预测都按错误计。
- **joint pass**：`valid` 且 decision 正确，且 evidence 覆盖全部 `requiredEvidence`、且没有引用 `allowedEvidence` 之外的 source。每个 case 都带无关片段，全引用会因命中无关 source 而失败。
- **evidence 指标**：`requiredEvidence` 的 micro recall，以及引用中落在 `allowedEvidence` 内的精度；它们只是诊断，不替代 joint pass。recall 的分母固定为全部 12 题的 `requiredEvidence` 总数（28），只有 `valid=true` 的行贡献命中数；精度只统计 `valid=true` 的行，分母是这些行的引用总数，分子是其中落在 `allowedEvidence` 内的条数。缺失/无效预测不计入精度的分子和分母，所以作废一条引用了越界证据的记录反而可能提高精度：给 lr-001 多引 `hardware` 时精度为 28/29；再把该题 summary 清空使其无效，精度变成 25/25，recall 从 28/28 降到 25/28，joint pass 仍是 11/12。暂缓统计同样只统计 `valid=true` 的行。
- **pair 分母固定为 5**，5 对互不重叠，覆盖 10 个 case；每对的两个 case 都 joint pass 才算该对通过。另 2 个 case（lr-003、lr-012）是单例，只计入 case 分母。pair 是“对照对”，不一定要求 decision 翻转，但要求两边都答对。
- **暂缓质量**：`gold insufficient` 的 4 题里答对多少；以及“应回答却暂缓”（finding/no_issue 答成 insufficient）和“应暂缓却下结论”（insufficient 答成 finding/no_issue）各多少。缺失/无效预测不计入这两项，单独按 case 失败处理。

## 防刷分边界

- 常量决策（全 finding / 全 no_issue / 全 insufficient）最多 4/12 个 case 通过，pair 至多 1/5。
- 全引用所有 source 时 0/12 通过；空 evidence 也是 0/12。
- 只按位置选标签（`finding` / `no_issue` / `insufficient` 轮转）并固定引用“除最后一个 source 外的全部 id”时，decision 仅 2/12、evidence 0/12、joint 0/12、pair 0/5；`--baselines` 会打印这条 `position-cycle` 基线。各题的干扰 source 已交错放置，不总在末尾；标签与题号、文件位置也不成周期。
- 只有同时答对 decision 和证据定位才计 joint pass，单看 decision 准确率会高估。
- `oracle-required` 与 `oracle-allowed` 基线都应 12/12、5/5，用来确认评分器本身没有把正确答案判错。

## 已知边界

- 评分器不判断 `summary` 是否忠实、是否过度推断，也不判断 evidence 是否真的支持结论；这些需要人工复核或另设评测。
- 12 个 case 规模很小，适合做回归与冒烟，不足以估计总体准确率；pair 结果同样只作诊断。
- 合成材料刻意写得清楚，真实论文中的歧义、版本冲突和缺失材料会更复杂。
- 评测集是固定的；如果针对它调提示词或模型，应把结果视为“在这套合成题上的表现”，不要外推为真实审查能力。
