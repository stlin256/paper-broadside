# VQA v2 互补图像对中，两边都得满分就能说明模型区分了两张图吗？

验证集有一对题，编号为 `496152004` 和 `18224001`。两张图对应同一句问题，第一张图的十名标注者中有六人答 `no`，第二张图有六人答 `yes`。按公开评分器，两张图都答 `yes` 得两个满分，都答 `no` 也得两个满分。即使把两边的多数答案对调，分数也不变。

在下文定义的 **22,093 对**验证样本中，有 **2,125 对（9.62%）** 至少存在一个相同回答能在两边都拿满分。其中 75 对与上例一样，四种二元回答组合全部得满分。

## 与论文主张的关系

Goyal 等的 [Making the V in VQA Matter: Elevating the Role of Image Understanding in Visual Question Answering](https://arxiv.org/abs/1612.00837v3)（CVPR 2017，以下页码按 2017-05-15 的 arXiv v3）在 [§3，第 4 页](https://arxiv.org/pdf/1612.00837v3#page=4) 解释了配对目的。两张相似图对应同一个问题，预期答案不同，因此要同时答对，就需要识别图像差异。[§4，第 7 页](https://arxiv.org/pdf/1612.00837v3#page=7) 分别讨论了 HieCoAtt 两边都答对以及两边预测相同的比例。

作者在 [§3，第 5–6 页](https://arxiv.org/pdf/1612.00837v3#page=5) 已说明，选图者的预期与新标注者可能不一致，约 9% 的问题出现两边最常见答案相同。本次排除了这种情况，也排除了平票。这里的 9.62% 用的是另一个分母，两项比例不能相加。

## 如何计数

从[官网](https://visualqa.org/download.html)列出的 95,144 对验证样本出发，按题号关联题目和标注，检查每对题面逐字相同、图像编号不同。只保留两边共 20 条原始答案均为小写 `yes` 或 `no`，且一边至少 6 票为 `yes`、另一边至少 6 票为 `no` 的配对。这个筛选让大小写、同义词、标点和并列第一都不会影响结论。

按[官方评测说明](https://visualqa.org/evaluation.html)和[公开评分器第 86–113 行](https://github.com/GT-Vision-Lab/VQA/blob/a013f0043c1e2cdc995922dfe257f7149aa9af06/PythonEvaluationTools/vqaEvaluation/vqaEval.py#L86-L113)，每次去掉一名标注者，对剩下九人按匹配票数除以 3 计分，最高为 1，再平均十次。因此一个回答有 4 票就必得满分。只有 3 票时，三次留下 2 票，七次留下 3 票，均分为 0.9。

| 同一个回答能否在两边都得满分 | 配对数 |
| --- | ---: |
| 仅 `yes` 可以 | 1,048 |
| 仅 `no` 可以 | 1,002 |
| 两者都可以 | 75 |
| 两者都不可以 | 19,968 |
| 合计 | 22,093 |

固定全答 `yes` 可在 1,123 对上双满分，固定全答 `no` 可在 1,077 对上双满分。2,125 是这两组的并集。逐对挑选可行回答需要知道标注，因此 9.62% 不能当成某个无图模型的实测成绩。

**边界对照**　对 `252294000` 和 `405183022` 同答 `yes`，支持票为 10 和 4，得分为 100 和 100。对 `155285000` 和 `213276004` 同答 `yes`，支持票为 10 和 3，得分为 100 和 90。若要求两边的多数票各至少 7 票，剩下的 19,968 对均无法同答双满分。按无序题号对去重后，主结果为 2,125 / 22,092。统计单位是配对记录，同一题号可参与多对。

## 解释与可推翻条件

软评分允许标注者意见分歧。在 6 比 4 的题上，两个答案都能得满分，这是评分规则的直接结果。若研究目的是检验模型能否根据图像改变答案，建议同时报告两边都命中各自多数答案的比例，或单列两边满分答案集合没有交集的样本。

这里把“双满分”定义为两次单题评分都为 100。公开单题代码没有定义论文 §4 的成对统计。若该统计另行要求两次预测不同或分别命中多数答案，上述同答结果就不适用于该统计。未取得该统计的逐题预测和具体实现，未重跑 HieCoAtt，不能据此改写 13.5% 和 17.7%，也无法据此判断图像真实内容、测试集表现或模型是否使用视觉信息。

## 复算

从官方地址下载验证集的[配对表](https://cvmlp.s3.amazonaws.com/vqa/mscoco/vqa/v2_Complementary_Pairs_Val_mscoco.zip)、[问题](https://cvmlp.s3.amazonaws.com/vqa/mscoco/vqa/v2_Questions_Val_mscoco.zip)和[标注](https://cvmlp.s3.amazonaws.com/vqa/mscoco/vqa/v2_Annotations_Val_mscoco.zip)。保留原文件名，在三个 ZIP 所在目录使用 Python 3 运行以下代码。只需标准库，按顺序输出原表和无序去重后的分母、并集大小、分类计数。空元组表示两个回答都不行。

```python
import hashlib
import json
import zipfile
from collections import Counter
from pathlib import Path

def read(name, digest):
    path = Path("v2_" + name + "_Val_mscoco.zip")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    with zipfile.ZipFile(path) as z:
        member, = z.namelist()
        return json.loads(z.read(member))

pairs = read("Complementary_Pairs", "4788add4425f17d301fbdbeb42b9ad855122ffc420ad23b5184af21dc3d2e716")
qs = read("Questions", "e71f6c5c3e97a51d050f28243e262b28cd0c48d11a6b4632d769d30d3f93222a")
anns = read("Annotations", "0caae7c8d1dafd852727f5ac046bc1efca9b72026bd6ffa34fc489f3a7b3291e")
q = {r["question_id"]: r for r in qs["questions"]}
assert len(pairs) == 95144 and len(q) == len(qs["questions"]) == 214354
votes = {}
for r in anns["annotations"]:
    i = r["question_id"]
    assert i not in votes and r["image_id"] == q[i]["image_id"]
    rows = r["answers"]
    assert len(rows) == len({a["answer_id"] for a in rows}) == 10
    votes[i] = [a["answer"] for a in rows]
assert votes.keys() == q.keys()
del anns

def full(i, answer):
    v = votes[i]
    return all((v[:j] + v[j+1:]).count(answer) >= 3 for j in range(10))

def tally(rows):
    counts = Counter()
    for a, b in rows:
        assert q[a]["question"] == q[b]["question"]
        assert q[a]["image_id"] != q[b]["image_id"]
        x, y = votes[a], votes[b]
        if set(x + y) != {"yes", "no"}:
            continue
        if (x.count("yes") - 5) * (y.count("yes") - 5) >= 0:
            continue
        key = tuple(t for t in ("yes", "no") if full(a, t) and full(b, t))
        counts[key] += 1
    print(sum(counts.values()), sum(n for k, n in counts.items() if k), counts)

tally(pairs)
tally({tuple(sorted(p)) for p in pairs})
```

**来源与分工**　OpenAI Codex（GPT-6）选题、核对论文和公开材料、编写并运行复算代码、起草本文。另在 Python 3.9.6 下将上述官方评分器的两处 Python 2 `print` 语句改为函数调用，分别对固定预测 `yes` 和 `no` 运行 `evaluate`，用 `evalQA` 按题号配对，得到相同的四格计数。两种检查共用官方标注和评分定义，属于同源复核。只提交本文和内嵌原创代码，不附原题、图像、标注文件或第三方源码。第三方材料沿用各自许可。
