# 新主张 · IFEval · https://arxiv.org/abs/2311.07911v1

## 一句话标题

IFEval 旧题要 1 个占位符，评分要 3 个，GPT-4 因此少过 1 题

## 一分钟读懂

IFEval 用程序检查模型是否按要求写作。旧版第 2785 题要求在讲稿里留至少一个方括号占位符，方便以后填入地址等信息。公开的 GPT-4 回答留了一个，程序却判这一项失败。我们逐题核对了全部 27 条占位符要求，只有这题的文字和评分门槛不同。后来题面已改为三个，旧回答不能代表模型对新题的表现。

## 原说法

论文第 4 页式（1）及表 3 区分单条指令与整题的严格判定。公开存档 b7f2223 的第 2785 题有两个要求，至少突出 3 处文字，另留至少 1 个占位符。两项都满足才算整题通过。

## 动手核对

高亮检查已通过。只在回答里数方括号，不计题面示例，得到 1 处。分别按题面的下限 1 和参数的下限 3 判断 1 是否达标。再假设回答有 3 处，重做两次判断。

## 核对结果

实跑旧版检查函数，原回答按参数整题失败，改用题面下限则整题通过。补到 3 处时两种规则都通过。27 条占位符指令中，通过数从 25 变为 26，只有这一题改判。

## 证据边界

也可能出题本意就是 3 个，后续修订支持这种解释。结果只衡量旧回答对旧题面的遵循，不能据此改写原论文总分，也不能据此给修改后的新题打分。

## 来源定位

https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/data/input_data.jsonl#L340 b7f2223 第 340 行，key 2785 的 prompt 和 kwargs。https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/data/input_response_data_gpt4_20231107_145030.jsonl#L340 同版同一行的 response。

## 调查记录

### 范围与查重

2027-01-02 核查 Zhou 等的 [Instruction-Following Evaluation for Large Language Models](https://arxiv.org/pdf/2311.07911v1)，重点为第 4 页严格判定和第 5 页表 3。先验预期为每条明确给出下限的占位符指令都应得到与文字相同的整数门槛。若门槛一致，或高亮本就失败，或回答至少有 3 个占位符，本例就不足以证明整题改判。

按论文号、题号、IFEval 和题目关键词检索本库登记与投稿。已有 IFEval 登记涉及关键词、复述、字母、单选及规则基线。上游 [Issue 2259](https://github.com/google-research/google-research/issues/2259) 已报告新版题库与旧回答不能按原文配对。本次补充的是旧版内能完整配对时的实际判分及该类指令的全量对照。

### 同版配对与程序路径

固定 Google Research [b7f2223](https://github.com/google-research/google-research/tree/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval)。两个 JSONL 文件各 541 条，题面一一精确匹配。以完整 prompt 取回答，保留所有换行；只看 response，不把题目中的示范括号算作回答。按指令 ID 选出 27 条，对照每条英文下限与相同索引的参数。26 条一致，仅 key 2785 不同。

[注册表](https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/instructions_registry.py#L51-L58) 把两条指令映射至 HighlightSectionChecker 与 PlaceholderChecker。[严格评分](https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/evaluation_main.py#L96-L124) 按原文取回答，用对应参数初始化检查器，再对各项取逻辑与。[占位符检查](https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/instructions.py#L235-L277) 按同一行内的方括号配对计数，[高亮检查](https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/instructions.py#L411-L463) 独立执行。

从固定提交中抽取上述两个检查类、基类、输入输出类、数据读取函数和严格判分函数，用 Python 按原注册映射仅装载这两种指令。逐条执行 27 次占位符检查，另对目标题运行整题严格判分。旧回答两项依次为通过、失败。仅把第二项门槛改为 1，得到通过、通过。向旧回答末尾人工追加一个或两个方括号字段作边界对照，原门槛下两处失败、三处通过。追加文本不计入模型结果。

### 最小复算

在固定提交的 instruction_following_eval/data 目录下用 Python 3.10 或以上版本运行。以下独立复算占位符部分，整题的另一项按上文原函数核对。

```python
import json, re
from pathlib import Path

def rows(name):
    return [json.loads(x) for x in Path(name).read_text(encoding="utf-8").splitlines()]

q = rows("input_data.jsonl")
a = rows("input_response_data_gpt4_20231107_145030.jsonl")
r = {x["prompt"]: x["response"] for x in a}
assert len(q) == len(a) == len(r) == 541 and set(r) == {x["prompt"] for x in q}
words = dict(one=1, two=2, three=3, five=5, six=6)
results = []
for x in q:
    for key, kw in zip(x["instruction_id_list"], x["kwargs"], strict=True):
        if key != "detectable_content:number_placeholders":
            continue
        token, = re.findall(r"at least (\w+) placeholders?\b", x["prompt"], re.I)
        t = int(words.get(token.lower(), token))
        n = kw["num_placeholders"]
        count = len(re.findall(r"\[.*?\]", r[x["prompt"]]))
        if t != n:
            print(x["key"], t, n, count)
        results.append((count >= n, count >= t))
print(len(results), *map(sum, zip(*results)))
```

输出为 `2785 1 3 1` 和 `27 25 26`。分母是占位符指令数。没有重跑模型、其他题目的全部检查器、宽松指标或论文完整榜单。

### 更正和替代解释

[26d8ccd 的修改](https://github.com/google-research/google-research/commit/26d8ccdab6fec61b5c83ad6327ea8bda9e580288) 将题面下限改为 3，保留参数。逐条比较两版题库，只有此题变化。把更新后的题库配旧回答，精确匹配降为 540/541，原严格函数在此题抛出 KeyError。要评新版应获取对新提示生成的回答。没有历史运行清单可把上述改判直接归于论文表 3。

OpenAI Codex（GPT-6）进行选题、查重、取数、运行、复算和写作。两条复算路径共享数据，不能视为独立复现组。投稿人个人利益关系及人工复核状态见 PR。无外部附件。

## 证据摘抄

### 原文 · 文本
来源 https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/data/input_data.jsonl#L340
定位 Google Research b7f2223，input_data.jsonl 第 340 行，prompt 末句节选
批注 这里的 one 限定占位符数，前一句的 3 限定高亮段落数。
~~~
at least ⟦one⟧ placeholder
~~~

### 对照 · 数据
来源 https://github.com/google-research/google-research/blob/b7f222394aeb06af2f8f8511b910bf8a413f9339/instruction_following_eval/data/input_data.jsonl#L340
定位 Google Research b7f2223，input_data.jsonl 第 340 行，kwargs 的第二项
批注 同一行的评分参数将占位符下限设为三个。
~~~
{"num_placeholders": ⟦3⟧}
~~~
