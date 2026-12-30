# MoDE 在 SIMPLER 上的平均成功率与平均名次如何汇总？

**按表 6 的 20 行等权复算，MoDE 的平均成功率为 27.1525%，比论文所列 26.30% 高 0.8525 个百分点。** 同样的计算能还原两组基线的成功率，却还原不了三组平均名次。两项指标上，三种模型的先后顺序均未改变。

## 核对对象

*Efficient Diffusion Transformer Policies with Mixture of Expert Denoisers for Multitask Learning*，ICLR 2025。正文[第 5 页 §3.4](https://proceedings.iclr.cc/paper_files/paper/2025/file/2bfc4acb2e5c4af1576d14b0df9a664c-Paper-Conference.pdf#page=5) 报告了三组成功率。[第 20 页附录 A.2.1 表 6 及表后首段](https://proceedings.iclr.cc/paper_files/paper/2025/file/2bfc4acb2e5c4af1576d14b0df9a664c-Paper-Conference.pdf#page=20) 同时给出逐行结果和汇总值，表注提到 2,952 次评测。表底的六个数字能否从上方各列直接取平均得到？

## 按列核算

从第一行 Drawer Open 起编号，至最后一行 Put Eggplant in Basket 止。保留前 12 行中两次出现的六个任务名所对应的全部记录和四个 Partial 行，排除 Average 行。每行权重为 1/20。直接读取 Rank 列，保留原表并列名次。

| 模型 | 表列成功率 | 成功率列求和再除以 20 | 表列平均名次 | 名次列求和再除以 20 |
| --- | ---: | ---: | ---: | ---: |
| OpenVLA | 23.70% | 474% ÷ 20 = 23.70% | 1.95 | 40 ÷ 20 = 2.00 |
| Octo Base | 17.75% | 355% ÷ 20 = 17.75% | 2.1 | 44 ÷ 20 = 2.20 |
| MoDE | 26.30% | 543.05% ÷ 20 = 27.1525% | 1.65 | 34 ÷ 20 = 1.70 |

手算时，可把 MoDE 成功率一列分成三段。第 1–6、7–12、13–20 行分别合计 169.15%、240.57%、133.33%。MoDE 相对 OpenVLA 的成功率差距由表列的 2.60 个百分点变为等权下的 3.4525 个百分点。

**舍入能否解释？** 假设每行按显示的末位四舍五入。MoDE 有 5 行整数、2 行一位小数、13 行两位小数，均值误差至多为 (5 × 0.5 + 2 × 0.05 + 13 × 0.005) ÷ 20 = 0.13325 个百分点。即使再为汇总值留出 0.005 个百分点，也小于观察到的 0.8525 个百分点。

## 哪些加权方式仍有可能？

若三列名次采用相同的非负行权重，且权重和为 1，可直接从每行的名次和约束权重。

- 第 14、16 行（放勺子、放胡萝卜的完整任务）名次均为 3、1、1，和为 5。其余 18 行名次和均为 6，包括三者并列第 2 的第 18 行。
- 令第 14、16 行的合计权重为 w，三个平均名次之和就等于 6 − w。按印出的 1.95 + 2.1 + 1.65 = 5.70 反推，w 为 30%。按各自显示位数四舍五入，名次和至多为 5.70 + 0.005 + 0.05 + 0.005 = 5.76，故 w 至少为 24%。等权时只有 10%。
- 若再要求第 13 行与第 14 行同权、第 15 行与第 16 行同权（同一任务的 Partial 与完整成功指标配对），这四行的总权重至少为 48%。Octo 在这四行均列第 1，其他行最差第 3，所以平均名次最多为 0.48 × 1 + 0.52 × 3 = 2.04，无法四舍五入为 2.1。这个推论只在上述同权条件下成立。

**反例。** 放宽配对同权条件后，下方程序给出一组事后构造的正权重。六列共用它们，依次得到 23.70%、1.95、17.75%、2.1、26.2981%、1.65，按表中精度显示时全部吻合。这组权重用整数规划拟合汇总值，仅说明数学上存在解，不能据此认定作者实际采用了这些权重。

## 可复核程序

从上文的会议论文链接下载 PDF，保存为 `iclr.pdf`。可另外下载 [arXiv:2412.12953v1，第 20 页](https://arxiv.org/pdf/2412.12953v1#page=20)（2024-12-17），保存为 `v1.pdf`。将下列代码存为 `check.py`，运行 `python3 check.py iclr.pdf v1.pdf` 即可核对两份表并复算。只检查一份时可省略第二个 PDF。实测环境为 Python 3.12.16 和 Poppler pdftotext 25.03.0。程序离线读取本地 PDF，输出按表中从左至右的顺序排列。

```python
from decimal import Decimal as D
import subprocess
import sys

def table(pdf):
    page = subprocess.check_output(
        ["pdftotext", "-layout", "-f", "20", "-l", "20", pdf, "-"],
        text=True, encoding="utf-8")
    rows = [s.split() for s in page.splitlines() if s.count("%") == 3]
    if len(rows) != 21 or rows[-1][0] != "Average":
        raise ValueError("请检查 PDF 版本和第 20 页的分栏")
    return [[D(v.rstrip("%")) for v in row[-6:]] for row in rows]

t = table(sys.argv[1])
if len(sys.argv) > 2 and table(sys.argv[2]) != t:
    raise ValueError("两份表的数字不同，请分开复核")
rows, reported = t[:-1], t[-1]
cols = list(zip(*rows))
def show(label, values):
    print(label, *(format(x, "f") for x in values))

show("论文", reported)
show("合计", map(sum, cols))
show("等权", [sum(c) / len(c) for c in cols])
special = [i for i, r in enumerate(rows, 1) if sum(r[1::2]) != 6]
print("名次和不等于 6 的行", special)
err = sum(D(1).scaleb(x.as_tuple().exponent) / 2 for x in cols[4])
print("MoDE 均值的舍入误差上界（百分点）", err / len(rows))

# 事后构造的整数百分比权重，仅用于检验另一种解释
w = [1, 1, 1, 1, 3, 5, 2, 8, 20, 1, 1, 11, 2, 3, 7, 27, 2, 1, 1, 2]
assert len(w) == len(rows) and sum(w) == 100
weighted = [sum(a*b for a, b in zip(w, c)) / 100 for c in cols]
show("构造例", weighted)
assert [x.quantize(y) for x, y in zip(weighted, reported)] == reported
```

## 证据边界和待澄清事项

两份 PDF 的 20 × 6 个分项和 6 个汇总数字逐项一致。[项目页的 SIMPLER 部分](https://intuitive-robots.github.io/MoDE_Diffusion_Policy/) 也列出同一组均值。[作者仓库的评测协议讨论](https://github.com/intuitive-robots/MoDE_Diffusion_Policy/issues/3) 说明了预训练检查点等设置。上述材料中未见表 6 的逐行权重或针对此差异的更正。论文两版和项目页同源，不能算作多次独立实验。

表注中的 2,952 次评测不足以确定每行分母，部分成功与完整成功也可能来自同一批试验。按试验汇总、先按环境分组、使用另一版分项或排版转录，都需原始计数或计算过程来区分。希望补充纳入的行、每行分母、两项指标各自的权重和并列规则。若公开计算能还原汇总行，应按实际口径解释，不能把这里的等权结果当成应替换的实验成绩。

OpenAI Codex（GPT-6）完成了选题、检索、PDF 核对、程序编写和运行、加权反例构造及初稿撰写。反例通过 SciPy 的 `milp` 搜索，验证它只需上面的程序。未取得逐次评测日志，未运行机器人仿真或重训模型。本核查仅涉及表内汇总，不推断研究者意图。

无独立附件。复算代码和构造例均为本次核查所写。第三方论文、网页及讨论仅列出处，权利归原权利人。
